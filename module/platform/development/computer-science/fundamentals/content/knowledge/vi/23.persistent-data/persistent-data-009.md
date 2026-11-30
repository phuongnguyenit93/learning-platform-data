# Giao dịch, ACID và ranh giới bảo đảm

> **Chương:** Dữ liệu bền vững  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối các khái niệm với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Một ứng dụng chuyển 300.000 đồng từ tài khoản A sang tài khoản B. Nếu chương trình trừ tiền ở A rồi bị dừng trước khi cộng tiền cho B, tiền đã đi đâu? Nếu hai người cùng rút tiền, làm sao tránh cả hai cùng nhìn thấy số dư cũ và cùng được chấp nhận? Nếu cơ sở dữ liệu trả lời “commit thành công” nhưng ngay sau đó máy mất điện, dữ liệu có còn không? Và nếu dữ liệu đã commit, nhưng kết nối mạng đứt trước khi client nhận phản hồi, client nên gửi lại yêu cầu hay không?

Những câu hỏi ấy là động lực của **giao dịch (transaction)**. Giao dịch cung cấp một ranh giới cho một nhóm thao tác trên dữ liệu, trong đó cơ sở dữ liệu thực thi những cam kết được quy định về **atomicity, consistency, isolation và durability (ACID)**. Nhưng ACID không phải một phép màu khiến mọi hoạt động của ứng dụng, mạng, hệ thống lưu trữ và các dịch vụ bên ngoài tự động trở nên nhất quán.

Một cách đọc đúng:

> **ACID nói về một tập cam kết cụ thể trong phạm vi một hệ thống giao dịch và cấu hình của nó.** Muốn biết một email, một HTTP request, một replica hay một hàng đợi đã ở cùng trạng thái hay chưa, phải kiểm tra **ranh giới nào thật sự được bao phủ**.

~~~mermaid
flowchart LR
    A["Client / ứng dụng"] --> T
    subgraph DB_SCOPE["Phạm vi một transaction trong DB"]
        T["BEGIN / COMMIT"] --> C["Bảng accounts"]
        T --> D["Bảng transfers"]
    end
    A --> E["Dịch vụ email: bên ngoài transaction"]
    A --> F["Message broker: bên ngoài transaction"]
~~~

Trong sơ đồ, khung **Phạm vi một transaction trong DB** cho thấy những bảng có thể được cập nhật cùng một local transaction. Các dịch vụ email và message broker nằm **bên ngoài ranh giới ấy**; một thao tác gửi email đặt giữa hai câu SQL **không mặc nhiên** trở thành một phần của cùng giao dịch DB.

Bài sử dụng mô hình cơ sở dữ liệu quan hệ, SQL và ví dụ **SQLite/Python** để minh họa thao tác cục bộ; đồng thời phân biệt những đặc tính **phụ thuộc PostgreSQL, MySQL/InnoDB, SQLite, hệ phân tán và cấu hình vận hành**. Các đoạn mã chỉ là ví dụ học tập, **không được thực thi khi biên soạn** và không thay cho kiểm thử trên phiên bản DB thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phát biểu **giao dịch** là gì, đâu là điểm bắt đầu, điểm commit và rollback.
2. Giải thích từng chữ trong **ACID**, chỉ rõ **điều được bảo đảm** và **điều không tự được bảo đảm**.
3. Phân tích một chuyển khoản thành các thay đổi phải xảy ra cùng nhau, xác định **bất biến (invariant)** nghiệp vụ.
4. Phân biệt **atomicity** với rollback tự động mọi tác dụng phụ ngoài DB.
5. Phân biệt **consistency** của ACID với **replica consistency**, **eventual consistency**, kết quả đọc từ cache và quy tắc nghiệp vụ chưa được mã hóa.
6. Nhận diện **dirty read, non-repeatable read, phantom, lost update, write skew**, và trường hợp chỉ cần giao dịch vẫn chưa đủ tránh lỗi.
7. Hiểu sự khác biệt giữa các **isolation levels** theo SQL và cách triển khai cụ thể bằng lock/MVCC.
8. Đọc một lịch thực thi (*schedule*) và giải thích vì sao một kết quả có hoặc không tương đương với thứ tự tuần tự hợp lệ.
9. Thiết kế các câu SQL **conditional update, constraints và transaction boundaries** tránh vi phạm bất biến.
10. Viết ví dụ Python sử dụng SQLite với **BEGIN, COMMIT, ROLLBACK**, kiểm thử rollback và xử lý lỗi.
11. Giải thích vai trò **WAL, log, fsync, crash recovery, checksums, replica, backup** trong durability; không coi các khái niệm này là đồng nghĩa.
12. Phân biệt giao dịch **một database** với **distributed transaction, 2PC, saga và transactional outbox**.
13. Xử lý trường hợp client **không biết kết quả COMMIT** do timeout/mất kết nối, tránh tạo giao dịch trùng.
14. Đánh giá **chi phí lock, contention, deadlock, transaction dài, retry**, và thiết kế kiểm thử khi có concurrency và crash.

## 2. Giao dịch giải quyết bài toán gì?

### 2.1. Một phép cập nhật nghiệp vụ có thể gồm nhiều câu lệnh

Xét bảng tài khoản:

| Tài khoản | Số dư trước chuyển (đồng) |
| --- | ---: |
| A | 1.000.000 |
| B | 500.000 |
| **Tổng** | **1.500.000** |

Muốn chuyển 300.000 đồng từ A tới B, ứng dụng phải thực hiện ít nhất hai thay đổi logic:

~~~sql
UPDATE accounts
SET balance = balance - 300000
WHERE account_id = 'A';

UPDATE accounts
SET balance = balance + 300000
WHERE account_id = 'B';
~~~

Nếu cả hai thành công với đúng điều kiện:

| Tài khoản | Số dư sau chuyển (đồng) |
| --- | ---: |
| A | 700.000 |
| B | 800.000 |
| **Tổng** | **1.500.000** |

Nếu chương trình ngừng sau câu thứ nhất nhưng trước câu thứ hai, trạng thái trung gian chỉ có A = 700.000, B = 500.000, tổng = 1.200.000. **Một thao tác nghiệp vụ** đã bị thực hiện dở dang.

### 2.2. Transaction tạo một ranh giới commit/rollback

Đặt hai cập nhật vào giao dịch:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 300000
WHERE account_id = 'A';

UPDATE accounts
SET balance = balance + 300000
WHERE account_id = 'B';

COMMIT;
~~~

Đây là cú pháp SQL khái quát; chi tiết `BEGIN` và autocommit có thể khác giữa DBMS. Khi một giao dịch được thực thi đúng trong phạm vi hỗ trợ của DB:

- **Commit thành công:** các thay đổi của transaction được công nhận như một kết quả giao dịch.
- **Rollback:** những thay đổi chưa commit thuộc transaction đó bị hủy theo cơ chế của DB.
- Các transaction khác nhìn thấy trạng thái ra sao **phụ thuộc isolation level**.
- Điều gì được lưu bền sau crash **phụ thuộc durability contract và cấu hình**.

Không được suy hai câu lệnh tự đúng chỉ vì có `BEGIN/COMMIT`: nếu tài khoản B **không tồn tại**, hoặc A không đủ tiền, câu `UPDATE` có thể sửa **0 hàng** mà **không báo lỗi SQL**. Ứng dụng phải xác minh hậu điều kiện và rollback khi nghiệp vụ không hợp lệ.

### 2.3. Một transaction là một đơn vị logic, không nhất thiết một SQL statement

Transaction có thể chứa:

- Nhiều lệnh `INSERT`, `UPDATE`, `DELETE`.
- Nhiều truy vấn `SELECT` có tác dụng kiểm tra điều kiện.
- Thay đổi nhiều bảng liên quan.
- Các thao tác DBMS-specific như savepoint, lock rows, câu lệnh DDL trong phạm vi được hỗ trợ.

Ngược lại, nhiều DB ở chế độ **autocommit** mặc định có thể coi **mỗi câu lệnh riêng lẻ** là một transaction. Khi đó hai `UPDATE` nối tiếp **không phải một nhóm nguyên tử** nếu ứng dụng không bắt đầu transaction tường minh.

### 2.4. Hai bất biến của ví dụ chuyển tiền

Giả sử nghiệp vụ cấm số dư âm và không tính phí trong ví dụ, ta có:

1. **Bất biến không âm:** \(\mathrm{balance}_i\ge0\) với mọi tài khoản i.
2. **Bất biến bảo toàn tổng:** \(\displaystyle\sum_i \mathrm{balance}_i = \text{hằng số}\) đối với các chuyển khoản nội bộ không có nạp/rút/thu phí.

Ngoài ra:

- Phải có tài khoản nguồn và đích hợp lệ.
- Số tiền chuyển \(m>0\).
- Một yêu cầu chuyển tiền có ID riêng để chống xử lý trùng.
- Sổ giao dịch và số dư phải khớp theo chính sách lưu trữ.

Đây là **đặc tả đúng** của bài toán. ACID giúp thực thi một số bất biến **nếu chúng được mã hóa bằng constraint, thao tác có điều kiện và phối hợp đúng**, chứ DB không thể tự suy ra nghiệp vụ từ tên bảng.

### 2.5. Transaction có điểm **linearization** không?

Với giao dịch **serializable** thành công, lịch giao dịch có thể được giải thích như một thứ tự tuần tự tương đương theo định nghĩa mà DB bảo đảm. Nhưng **serializability không tự đồng nghĩa external real-time order/strict serializability/linearizability** trong mọi hệ thống.

Ví dụ một hệ thống có replica bất đồng bộ có thể cho client đọc một bản sao chậm hơn primary sau commit; điều đó không nhất thiết vi phạm transaction ở primary, nhưng có thể vi phạm yêu cầu **read-your-writes** của ứng dụng nếu đọc không đúng nơi.

Vì vậy “một transaction nhìn như một thao tác” là trực giác hữu ích, nhưng cần hỏi: **nhìn từ observer nào, isolation nào, replica nào, tại thời điểm nào?**

### 2.6. Hệ thống không phải mọi lúc đều chỉ có một transaction

Trong môi trường nhiều request:

~~~text
T1: Chuyển A → B, 300.000 đồng.
T2: Rút từ A, 900.000 đồng.
T3: Đọc số dư A để hiển thị.
~~~

Nếu không có quy tắc isolation, T1 và T2 có thể cùng nhìn số dư A ban đầu = 1.000.000 và đưa ra quyết định **xung đột**. T3 có thể đọc một giá trị trung gian hoặc một snapshot cũ.

Transaction không chỉ giải quyết **crash giữa hai câu lệnh**, mà còn tổ chức cách các thao tác **đồng thời** tương tác với nhau.

### 2.7. Bảng phân biệt các điểm kết thúc

| Sự kiện | Ý nghĩa |
| --- | --- |
| Ứng dụng đã gửi lệnh `COMMIT` | Client **đã phát yêu cầu**, chưa chắc DB xử lý xong |
| DB đã nhận `COMMIT` | DB có thể đang kiểm tra và ghi log, chưa chắc trả kết quả |
| DB báo commit thành công | Transaction đã được công nhận theo **contract của DB/cấu hình** |
| Client nhận response commit | Client biết DB đã báo thành công; chưa bảo đảm các dịch vụ ngoài DB đã cập nhật |
| Một replica đã nhận dữ liệu | Phụ thuộc kiểu replication/ack; chưa chắc tất cả replica đã áp dụng |
| Dữ liệu đã xuất hiện trong backup | Phụ thuộc thời điểm backup và khả năng restore được xác minh |

Không có quyền suy từ một sự kiện ở cột trái sang mọi sự kiện phía dưới. **Ranh giới bằng chứng** quan trọng không kém cú pháp SQL.

## 3. ACID: bốn thuộc tính, bốn câu hỏi

### 3.1. A — Atomicity (tính nguyên tử)

**Câu hỏi:** nếu một transaction thực hiện nhiều thay đổi, hệ thống có để lại một tập thay đổi mới **chỉ được commit một phần** hay không?

Atomicity yêu cầu với những thay đổi nằm trong transaction, chúng được xem là **all-or-nothing ở ranh giới commit/abort được bảo đảm**. Nếu transaction bị rollback, các thay đổi thuộc phạm vi rollback đó không được trở thành kết quả đã commit.

Atomicity **không nói**:

- Mọi bước ứng dụng đều là một instruction CPU không thể bị ngắt.
- Các transaction khác không bao giờ thấy bất kỳ trạng thái trung gian nào: đó còn là **isolation**.
- Một email/HTTP POST đã gửi trong transaction sẽ tự bị rút lại khi SQL rollback.
- Mọi tệp/log bên ngoài DB được quay về trạng thái cũ.

### 3.2. C — Consistency (tính nhất quán với bất biến)

**Câu hỏi:** giao dịch hợp lệ có bảo toàn những quy tắc đúng của dữ liệu hay không?

Trong cách diễn giải ACID, consistency gắn với việc hệ thống **đưa dữ liệu từ một trạng thái thỏa invariant sang một trạng thái cũng thỏa invariant**, dưới tiền đề transaction hợp lệ và các constraint/logic đúng.

Ví dụ:

~~~sql
CREATE TABLE accounts (
    account_id TEXT PRIMARY KEY,
    balance INTEGER NOT NULL CHECK (balance >= 0)
);
~~~

`CHECK (balance >= 0)` giúp DB từ chối số dư âm theo contract. Nhưng `CHECK` này **không bảo đảm tổng số dư không đổi**, không phát hiện hai giao dịch trùng cùng business request, và không suy được ý nghĩa “chuyển tiền” nếu ứng dụng tự cộng/trừ sai.

**Consistency trong ACID không đồng nghĩa**:

- Mọi replica đồng bộ tức thì.
- Cache luôn mới như DB.
- Mọi endpoint có read-after-write nhất quán.
- Dữ liệu luôn đúng bất chấp bug nghiệp vụ.

### 3.3. I — Isolation (tính cô lập)

**Câu hỏi:** nếu nhiều transaction chạy chồng lấp, chúng có thể quan sát hoặc can thiệp nhau theo cách nào?

Isolation điều chỉnh **những trạng thái và hiện tượng concurrency** một transaction được phép thấy. Mức mạnh nhất thường được nói tới là **serializable**: kết quả của những transaction thành công tương đương với một thứ tự thực hiện tuần tự hợp lệ.

Các mức yếu hơn có thể cho phép một số hiện tượng như **non-repeatable read, phantom hoặc write skew**, tùy DBMS và implementation. Vì vậy **có transaction** không đủ để khẳng định mọi race nghiệp vụ đã bị ngăn chặn.

### 3.4. D — Durability (tính bền vững)

**Câu hỏi:** sau khi transaction được báo commit thành công, những thay đổi ấy sống sót qua loại sự cố nào theo bảo đảm đã công bố?

Durability thường mô tả việc **thay đổi đã commit không mất khi tiến trình/DB bị crash và khởi động lại** trong mô hình fault của DB và cấu hình. Một hệ thống thực có thể dùng log trước ghi dữ liệu, flush/fsync, replication hoặc cơ chế lưu trữ bền khác.

Durability **không tự** có nghĩa:

- Sống sót qua **mọi** dạng mất mát dữ liệu, cháy trung tâm dữ liệu, phá hủy vật lý và lỗi vận hành.
- Mọi replica đều đọc thấy commit ngay tức thì.
- Không cần backup/restore.
- Hết quyền truy cập DB thì vẫn có thể đọc dữ liệu.

### 3.5. Bảng tóm tắt ACID với lỗi tương ứng

| Chữ | Cam kết trọng tâm | Ví dụ vấn đề cần giải quyết | Không nên hiểu nhầm |
| --- | --- | --- | --- |
| A | Nhóm thay đổi DB được commit/abort nguyên tử | Trừ A nhưng không cộng B sau lỗi | Rollback mọi HTTP/email bên ngoài |
| C | Bảo toàn các ràng buộc/bất biến đã đặc tả đúng | Số dư âm, khóa ngoại mồ côi | DB tự hiểu toàn bộ quy tắc nghiệp vụ |
| I | Kiểm soát tương tác giữa giao dịch đồng thời | Hai lần rút cùng số dư, write skew | Mọi isolation level đều serializable |
| D | Commit tồn tại qua tập sự cố đã cam kết | DB process crash sau ACK commit | Không cần backup, mọi replica luôn cập nhật |

### 3.6. Một ví dụ cùng lúc cần cả bốn

Giả sử hai giao dịch T1 và T2 đồng thời rút tiền từ A, mỗi giao dịch 800.000 đồng khi A đang có 1.000.000 đồng:

- **A:** các bước của một lần rút phải được commit hoặc rollback cùng nhau.
- **C:** số dư không được âm, giao dịch rút phải có record theo nghiệp vụ.
- **I:** T1/T2 phải được phối hợp để không cùng “chi tiêu” số dư ban đầu.
- **D:** giao dịch đã được báo commit phải tồn tại sau crash phù hợp.

Chỉ dùng `BEGIN/COMMIT` mà **không kiểm tra số dư lúc cập nhật** có thể vẫn gây sai nghiệp vụ. Chỉ thêm constraint `CHECK` mà **ghi sổ giao dịch ở hệ thống khác** cũng chưa đủ tính nguyên tử xuyên hệ thống.

### 3.7. “ACID-compliant” phải kèm phạm vi

Khi đọc mô tả “DB hỗ trợ ACID”, cần hỏi:

1. **Storage engine/table** nào? Có loại bảng/nguồn dữ liệu nào không transaction không?
2. **Isolation level** thực tế đang dùng?
3. **Durability mode**: sync commit, fsync, WAL, battery-backed storage, replication?
4. Những câu lệnh nào có **implicit commit**?
5. Giao dịch bao trùm **một DB node, một shard, nhiều partitions hay nhiều participants**?
6. Những **external side effects** nào nằm ngoài phạm vi?
7. Transaction có timeout/size/lock limits nào?

Không có một bộ cam kết “ACID” chung đủ chi tiết để bỏ qua tài liệu DBMS, phiên bản và cấu hình.

## 4. Atomicity: từ rollback đến khôi phục sau crash

### 4.1. Rollback khi ứng dụng phát hiện lỗi

Ví dụ giả định:

~~~sql
BEGIN;
UPDATE accounts SET balance = balance - 300000
WHERE account_id = 'A';

-- Ứng dụng phát hiện tài khoản đích không hợp lệ.
ROLLBACK;
~~~

Theo ngữ nghĩa transaction đúng, thay đổi trừ tiền ở A **không trở thành thay đổi đã commit**. Khi mở một transaction khác sau đó để đọc, tài khoản A vẫn có giá trị phù hợp với lịch các transaction khác đã commit, chứ không giữ phần trừ dở dang của transaction vừa rollback.

**Rollback không luôn có nghĩa “thời gian chạy lệnh được trả lại”.** Các khóa đã giữ, log đã sinh, network round-trip, bộ nhớ đã cấp phát, CPU đã tiêu thụ và tài nguyên/side effects không thuộc DB vẫn có thể phát sinh trước khi transaction abort.

### 4.2. Lỗi SQL không nhất thiết tự rollback tất cả theo cùng cách

Các DBMS có quy tắc khác nhau khi một statement thất bại. Trong một số hệ, một lỗi có thể khiến **toàn transaction rơi vào trạng thái aborted** cho tới khi rollback. Ở hệ khác, transaction có thể tiếp tục chạy những câu lệnh còn lại theo chính sách và loại lỗi.

Vì vậy khi dùng API database:

~~~text
BEGIN
  ├─ statement 1: thành công
  ├─ statement 2: lỗi constraint
  └─ ?
~~~

Không viết code bỏ qua mọi exception rồi tiếp tục `COMMIT` mà không hiểu ngữ nghĩa DB. Quy tắc an toàn cấp ứng dụng: **nếu không thể chứng minh hậu điều kiện của transaction, rollback theo contract hoặc kết thúc transaction ở trạng thái lỗi được xác định**.

### 4.3. Transaction đang chạy khác transaction đã commit

Một lịch:

~~~text
T0: BEGIN
T1: UPDATE A
T2: UPDATE B
T3: COMMIT
T4: DB báo commit thành công
~~~

Nếu **process ứng dụng chết ở T2** khi transaction chưa commit, DB thường phải abort những thay đổi chưa commit thuộc transaction đó khi phát hiện session mất hoặc trong quá trình khôi phục, theo cấu hình/hợp đồng của DB.

Nếu **process ứng dụng chết sau T4**, transaction đã commit **không tự rollback** chỉ vì client biến mất. Phân biệt **lifetime của process client** và **lifetime kết quả giao dịch đã được xác nhận bởi DB** là nền tảng.

### 4.4. WAL và quy tắc write-ahead

Nhiều storage engines dùng **write-ahead logging (WAL)** hoặc một cơ chế journal tương đương để khôi phục atomicity/durability. Trực giác:

~~~mermaid
flowchart TD
    A["BEGIN transaction"] --> B["Thay đổi dữ liệu trong bộ nhớ / buffer"]
    B --> C["Ghi log mô tả các thay đổi và trạng thái transaction"]
    C --> D["Đảm bảo log đến tầng bền cần thiết trước các bước phụ thuộc"]
    D --> E["Công bố COMMIT theo durability contract"]
    E --> F["Ghi/checkpoint data pages sau hoặc theo chiến lược engine"]
~~~

Nguyên tắc quan trọng là thông tin cần để **redo/undo hoặc xác định transaction đã commit** phải có đủ tính bền và đúng thứ tự trước những thay đổi tương ứng trên storage theo thuật toán của engine. Không phải mọi DB dùng cùng một dạng WAL, cùng thứ tự flush hay cùng chiến lược ghi page.

### 4.5. Redo và undo có vai trò gì?

Hai loại thao tác logic trong recovery:

- **Redo:** tái áp dụng hoặc hoàn tất những thay đổi đã commit cần có mặt trên dữ liệu sau crash.
- **Undo:** loại bỏ/không công nhận những thay đổi chưa commit hoặc cần được đảo theo thuật toán khôi phục.

Một engine có thể dùng **MVCC**, redo log, undo log, immutable segments, copy-on-write hoặc kết hợp. Không được khẳng định “mọi DB có đúng hai tệp redo.log và undo.log”. Đây là **khái niệm về mục đích khôi phục**, còn cấu trúc dữ liệu và implementation thay đổi.

### 4.6. Crash ở những thời điểm khác nhau

| Điểm crash giả định | Tình trạng logic | Kỳ vọng theo contract transaction |
| --- | --- | --- |
| Trước `BEGIN` | Chưa tạo thay đổi | Không có kết quả mới |
| Sau UPDATE A, trước UPDATE B | Transaction chưa commit | Không để lại kết quả commit một nửa |
| Sau cả hai UPDATE, trước commit được quyết định | Vẫn có thể chưa commit | Recovery quyết định abort/commit theo log/protocol, không đoán từ số câu đã chạy |
| Sau commit được DB xác nhận theo durability contract | Đã commit | Thay đổi phải sống sót qua loại crash đã được bảo đảm |
| Sau khi DB commit nhưng trước khi client nhận response | DB có thể đã commit; client không biết | Client phải đối phó **kết quả không chắc chắn** |

Một chương trình không được tự dựa vào “đã gửi COMMIT qua socket” để biết chắc kết quả. Dữ liệu có thể đã commit **hoặc chưa** nếu kết nối lỗi ở ranh giới phản hồi.

### 4.7. Savepoint không phải giao dịch độc lập

Nhiều DB hỗ trợ **savepoint** để rollback một phần công việc bên trong một transaction:

~~~sql
BEGIN;
INSERT INTO audit_log(event) VALUES ('started');
SAVEPOINT before_optional_step;

-- Thao tác tùy chọn có lỗi và được rollback về savepoint.
ROLLBACK TO SAVEPOINT before_optional_step;

COMMIT;
~~~

`SAVEPOINT` hữu ích để quay lại trạng thái trước một bước, nhưng **không thường tạo durability độc lập** với transaction bao ngoài. Nếu transaction ngoài rollback, cả những thay đổi trước savepoint chưa commit cũng có thể bị hủy.

Các lệnh `ROLLBACK TO SAVEPOINT`, `RELEASE SAVEPOINT` và `COMMIT` có điều kiện/hành vi riêng theo DB; không suy một `RELEASE` luôn bền như top-level commit.

### 4.8. Không thể đặt network API tùy ý vào cùng atomicity DB

Pseudocode sai về giả định:

~~~text
BEGIN TRANSACTION ON DATABASE
UPDATE accounts
send_email("Transfer completed")
UPDATE transfers
ROLLBACK
~~~

Nếu `send_email` đã thành công, rollback SQL **không thể rút email trở lại hộp thư người nhận**. Tương tự, tạo tài nguyên ở cloud, gọi thanh toán ngoài và gửi HTTP request có thể đã phát sinh side effects.

Để đạt một nghiệp vụ end-to-end đáng tin phải chọn **outbox, idempotency, compensation/saga hoặc distributed transaction thật sự khi được các bên hỗ trợ**, không giả định transaction SQL bao cả thế giới.

## 5. Consistency: DB giữ ràng buộc, ứng dụng giữ ý nghĩa

### 5.1. Invariant là một phát biểu có thể kiểm tra

Một **bất biến dữ liệu** là tính chất phải đúng ở những trạng thái đã được công nhận trong phạm vi nghiệp vụ. Ví dụ:

\[
\forall a,\quad a.\mathrm{balance}\ge0,
\]

\[
\forall t,\quad t.\mathrm{amount}>0,
\]

\[
\mathrm{source}(t)\ne\mathrm{destination}(t)
\quad\text{nếu nghiệp vụ cấm tự chuyển}.
\]

Với hệ thống chuyển tiền nội bộ không phí/nạp/rút, tổng số dư được bảo toàn bởi các giao dịch hoàn chỉnh:

\[
\sum_a\mathrm{balance}_a^{(\mathrm{after})}
=\sum_a\mathrm{balance}_a^{(\mathrm{before})}.
\]

Một invariant có thể nằm ở DB constraint, logic giao dịch, hoặc cần một thiết kế tổng thể. Mức độ enforce mạnh nhất thường đạt được khi **đưa invariant càng gần nơi dữ liệu được commit càng tốt**.

### 5.2. Constraint có thể bảo vệ độc lập với đường code

~~~sql
CREATE TABLE accounts (
    account_id TEXT PRIMARY KEY,
    balance INTEGER NOT NULL CHECK (balance >= 0)
);

CREATE TABLE transfers (
    transfer_id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL REFERENCES accounts(account_id),
    target_id TEXT NOT NULL REFERENCES accounts(account_id),
    amount INTEGER NOT NULL CHECK (amount > 0),
    CHECK (source_id <> target_id)
);
~~~

Các constraint này bảo vệ một số invariant dù dữ liệu được ghi bởi **CLI, batch worker hay API server**, không chỉ một route của ứng dụng. Nhưng:

- `balance >= 0` không tự bảo toàn tổng số dư.
- FK có thể phải được **bật và thực thi** theo DBMS/cấu hình; ví dụ SQLite cần chú ý `PRAGMA foreign_keys=ON` trên mỗi connection khi phù hợp.
- DDL khác nhau giữa DBMS về deferred constraints, type handling và các giới hạn khác.
- Ràng buộc không phát hiện một **chuyển khoản nghiệp vụ được ghi hai lần** nếu cả hai lần mang ID khác nhau.

### 5.3. Không nhầm tính nhất quán với tính cập nhật

**ACID consistency:** một trạng thái transaction hợp lệ không vi phạm những constraint/invariant được đặt ra.

**Replica consistency:** mức độ các bản sao dữ liệu thấy cùng lịch cập nhật và khi nào.

**Read-your-writes:** sau một thao tác ghi thành công, client nhìn thấy chính thay đổi đó qua các lần đọc tiếp theo theo một phạm vi bảo đảm.

**Eventual consistency:** nếu không có cập nhật mới và hệ thống tiếp tục tiến triển theo giả định, các bản sao có thể hội tụ về cùng dữ liệu theo contract.

Một DB primary có thể giữ constraint `balance>=0` **hoàn hảo**, trong khi một read replica bất đồng bộ vẫn trả số dư cũ một thời gian. Đây là **hai chiều nhất quán khác nhau**.

### 5.4. Constraints không thay thế kiểm soát nghiệp vụ

Giả sử:

~~~sql
UPDATE accounts
SET balance = balance - 100
WHERE account_id = 'A';
~~~

Nếu tài khoản A có 1.000.000, câu này vẫn hợp lệ theo `CHECK(balance>=0)` dù **người gọi không được phép trừ tiền**. Cần:

- Authentication/authorization ở tầng API/dịch vụ.
- Kiểm tra yêu cầu nghiệp vụ.
- Idempotency khi request có thể được gửi lại.
- Audit log và quy trình phê duyệt nếu phù hợp.

Database constraints bảo vệ **tính hợp lệ của dữ liệu**, không phải mọi quyền và chính sách tổ chức.

### 5.5. Cross-row/cross-table invariant thường khó hơn một CHECK

Ví dụ “mỗi khoa phải luôn có ít nhất một bác sĩ trực”:

~~~text
on_call:
  Dr A: true
  Dr B: true
~~~

Một transaction đọc thấy B đang trực nên cho A nghỉ. Transaction khác đồng thời đọc thấy A đang trực nên cho B nghỉ. Nếu isolation không ngăn được **write skew**, cả hai có thể commit, để lại không ai trực.

Một `CHECK(on_call IN (0,1))` trên mỗi hàng **không mã hóa được invariant tổng số bác sĩ trực >= 1**. Muốn bảo vệ cần thiết kế transaction/locking/serializable, hoặc mô hình dữ liệu khác cho phép enforce invariant ở một điểm có xung đột rõ.

### 5.6. Consistency không tự chứng minh thuật toán của application đúng

Một transaction có thể ghi:

~~~sql
UPDATE accounts SET balance = balance + 300000
WHERE account_id = 'A';

UPDATE accounts SET balance = balance + 300000
WHERE account_id = 'B';
~~~

Các constraint balance không âm vẫn được thỏa, nhưng tổng tiền đã tăng 600.000. DB không thể biết đây là bug nếu không có **mô hình sổ cái/đặc tả** bảo toàn giá trị.

Hãy kiểm thử:

- Tính đúng của phép tính.
- Hậu điều kiện sau commit.
- Các trường hợp zero/negative/overflow.
- Các lịch đồng thời.
- Khả năng retry khi không biết transaction cũ đã commit chưa.

### 5.7. Lưu tiền bằng số nguyên hoặc decimal thích hợp

Ví dụ dùng **INTEGER đồng nguyên** để tránh sai số nhị phân của số thực khi cộng trừ tiền. Tùy hệ thống có thể dùng đơn vị nhỏ nhất (đồng, xu) hoặc kiểu **DECIMAL/NUMERIC chính xác** và quy định rounding rõ.

Không nên dùng `float` nhị phân không kiểm soát cho hệ thống yêu cầu số tiền phải chính xác tới đơn vị kế toán. ACID **không sửa lỗi làm tròn**, overflow, cấu trúc số không đủ precision hoặc sai đơn vị.

## 6. Isolation: nhận diện các lịch chạy gây sai

### 6.1. Ký hiệu lịch thực thi

Ta dùng:

- \(R_i(x)\): transaction \(T_i\) đọc x.
- \(W_i(x=v)\): transaction \(T_i\) ghi x = v.
- \(C_i\): \(T_i\) commit.
- \(A_i\): \(T_i\) abort/rollback.

Ví dụ:

~~~text
T1: R(A=100) -------- W(A=90) ---- C1
T2:       R(A=100) -------- W(A=80) ---- C2
~~~

Đây là lịch minh họa ở mức logic, **không mô tả chính xác mọi DB sẽ cho hai write cùng commit**. Các cơ chế lock/MVCC có thể chặn hoặc abort transaction thứ hai.

### 6.2. Dirty read: đọc thay đổi chưa commit

~~~text
T1: BEGIN → W(balance=50) ───────── ROLLBACK
T2:                     R(balance=50) → ra quyết định
~~~

Nếu T2 đọc được giá trị 50 dù T1 chưa commit, T2 có thể ra quyết định dựa trên dữ liệu **cuối cùng đã bị rollback**. Đây là **dirty read**.

Ở các DB phổ biến, một số mức isolation ngăn dirty read; ví dụ PostgreSQL xử lý yêu cầu `READ UNCOMMITTED` với hành vi thực tế tương ứng `READ COMMITTED`. Không được khẳng định mọi DB triển khai `READ UNCOMMITTED` giống nhau.

### 6.3. Non-repeatable read: cùng hàng, hai lần đọc khác nhau

~~~text
T1: BEGIN → R(A=100) ─────────── R(A=150) → COMMIT
T2:           BEGIN → W(A=150) → COMMIT
~~~

Trong transaction T1, hai lần đọc **cùng một hàng** trả giá trị khác nhau vì T2 commit ở giữa. Hiện tượng ấy gọi là **non-repeatable read**.

Nó khác dirty read: giá trị 150 của T2 **đã commit** trước lần đọc thứ hai.

### 6.4. Phantom read: truy vấn điều kiện trả tập hàng thay đổi

~~~text
T1: BEGIN → SELECT COUNT(*) WHERE status='open' → 5
T2:           INSERT hàng status='open' → COMMIT
T1: SELECT COUNT(*) WHERE status='open' → 6 → COMMIT
~~~

Nếu T1 thấy một hàng **mới xuất hiện** giữa hai lần đọc cùng điều kiện, đây là ví dụ **phantom** trong cách mô tả truyền thống. Một `REPEATABLE READ` dựa trên snapshot có thể không thấy phantom trong các truy vấn snapshot thường, dù mức isolation ấy **vẫn có thể không serializable** vì các bất thường khác.

### 6.5. Lost update: ghi đè kết quả cập nhật

Giả sử số lượt truy cập ban đầu 10:

~~~text
T1: R(counter=10)
T2: R(counter=10)
T1: W(counter=11) → COMMIT
T2: W(counter=11) → COMMIT
~~~

Hai request cùng tăng một đơn vị, kết quả mong muốn là 12 nhưng chỉ còn **11**. Cập nhật của một transaction bị **ghi đè** — lost update trong mô hình read-modify-write.

Đừng kết luận từ tên isolation level rằng DB nào cũng cho hoặc ngăn lost update theo cùng cách. Với một số DB, hai transaction cập nhật cùng row sẽ bị khóa, chờ hoặc abort; nhưng **logic đọc ngoài transaction rồi ghi giá trị tuyệt đối** vẫn có thể dẫn tới cập nhật sai.

Một cách tốt hơn cho tăng số nguyên đơn giản:

~~~sql
UPDATE counters
SET value = value + 1
WHERE counter_id = 'visits';
~~~

Đây là một **atomic update statement** theo DB transaction/locking phù hợp, thay vì hai bước ứng dụng `SELECT value` → tính → `UPDATE value = old + 1`. Nó giảm nguy cơ lost update cho phép cộng này, nhưng **không giải quyết mọi invariant liên bảng**.

### 6.6. Write skew: hai hàng khác nhau, một invariant chung

Ví dụ hai bác sĩ:

~~~text
Ban đầu: A_on_call=true, B_on_call=true.

T1 đọc A=true, B=true; quyết định A nghỉ.
T2 đọc A=true, B=true; quyết định B nghỉ.
T1 ghi A=false; T2 ghi B=false.
Hai transaction có thể commit trên isolation cho phép write skew.

Kết quả: A=false, B=false → vi phạm ít nhất 1 bác sĩ trực.
~~~

Điểm tinh tế: T1 và T2 **ghi vào các hàng khác nhau**, nên một cơ chế chỉ phát hiện **write–write conflict trên cùng hàng** có thể không nhận ra xung đột logic trên invariant chung.

Write skew là ví dụ kinh điển cho thấy **snapshot isolation không nhất thiết serializable**, dù tránh nhiều kiểu dirty/non-repeatable read và một số lost updates.

### 6.7. Read skew và kết quả đọc không đồng bộ

Giả sử cùng một giao dịch chuyển tiền chuyển 100 từ A sang B. Một client đọc A ở thời điểm sau khi một bản ghi mới đã hiển thị, nhưng đọc B từ một snapshot hoặc replica **không tương ứng**, có thể thấy tổng tạm thời không bảo toàn.

Một transaction có snapshot nhất quán theo DB có thể giúp đọc dữ liệu tại **cùng một mốc logic**; nhưng nếu ứng dụng ghép các kết quả từ **hai hệ thống hoặc hai replica khác nhau**, phạm vi isolation của từng DB không tự mở rộng để tạo một snapshot toàn cục.

### 6.8. Anomaly không phải một danh sách đóng

Các tên dirty read, non-repeatable read, phantom và lost update giúp nhập môn nhưng **không đủ đặc tả mọi lịch concurrency**. Các mô hình chuyên sâu còn phân tích **dependency cycles, write skew, read-only anomalies, predicate conflicts** và các điều kiện về real-time order.

Vì vậy để chọn isolation cho hệ thống tài chính/đặt chỗ, đừng chỉ tick bốn loại hiện tượng rồi mặc định “đã xử lý mọi race”. Cần xác định **invariants** và kiểm thử/thiết kế tương ứng.

## 7. Isolation levels: tên chuẩn và hợp đồng triển khai

### 7.1. Bốn tên mức cô lập thường gặp trong SQL

| Isolation level | Trực giác | Điểm cần thận trọng |
| --- | --- | --- |
| `READ UNCOMMITTED` | Mức rất yếu theo cách phân loại cổ điển | Một số DB không thật sự cho dirty read dù nhận tên này |
| `READ COMMITTED` | Mỗi lần đọc không thấy dữ liệu chưa commit theo contract | Hai lần SELECT có thể thấy hai trạng thái đã commit khác nhau |
| `REPEATABLE READ` | Các lần đọc nhất quán hơn trong một transaction | Cơ chế snapshot/range locks khác nhau giữa DB, chưa chắc serializable |
| `SERIALIZABLE` | Kết quả tương đương một lịch transaction tuần tự hợp lệ | Có thể abort do conflict; ứng dụng phải retry đúng cách |

Các tên trên là **giao diện phân loại**, không phải mô tả đủ chi tiết của một implementation. Phải tra hành vi của DBMS/engine/phiên bản, cách đọc thường (*plain SELECT*) và cách đọc có khóa (*locking read*).

### 7.2. Bảng hiện tượng theo mô hình SQL truyền thống

| Hiện tượng | READ UNCOMMITTED | READ COMMITTED | REPEATABLE READ | SERIALIZABLE |
| --- | --- | --- | --- | --- |
| Dirty read | Có thể cho phép | Không | Không | Không |
| Non-repeatable read | Có thể | Có thể | Không theo mô hình chuẩn | Không |
| Phantom theo phân loại cổ điển | Có thể | Có thể | Có thể theo mức tối thiểu chuẩn | Không |

**Chú ý:** bảng là cách phân loại tối thiểu/truyền thống theo các hiện tượng, **không phải dự báo chính xác** về mọi phiên bản PostgreSQL, MySQL, SQLite hay Oracle. Nó cũng **không liệt kê đủ lost update/write skew**, nên không thể dùng một mình để chứng minh một invariant quan trọng được bảo toàn.

### 7.3. READ COMMITTED thường có snapshot theo từng câu lệnh

Trong mô hình được dùng bởi nhiều hệ MVCC, mỗi lệnh SELECT ở `READ COMMITTED` có thể quan sát một snapshot các commit đã hoàn thành khi lệnh bắt đầu:

~~~text
T1: BEGIN
T1: SELECT balance FROM accounts WHERE id='A' → 100
T2: UPDATE A=150; COMMIT
T1: SELECT balance FROM accounts WHERE id='A' → 150
T1: COMMIT
~~~

Hai SELECT của T1 đều không đọc **giá trị chưa commit**, nhưng T1 có thể thấy thay đổi giữa các statement. Đây không phải bug của DB nếu mức isolation đã chọn cho phép non-repeatable read.

### 7.4. REPEATABLE READ không có một ý nghĩa thực thi duy nhất

Ví dụ:

- **PostgreSQL** triển khai `REPEATABLE READ` theo mô hình snapshot isolation với hành vi mạnh hơn bảng hiện tượng SQL truyền thống ở một số điểm, nhưng vẫn có thể gặp **write skew**.
- **MySQL InnoDB** có consistent reads dựa trên snapshot và các thao tác locking/current read với quy tắc riêng; gap/next-key locks có thể ảnh hưởng phantom và cạnh tranh.
- **SQLite** có mô hình một writer tại một thời điểm; với WAL, reader có thể giữ snapshot trong khi writer commit, và việc nâng một snapshot đã cũ lên write có thể dẫn tới lỗi kiểu `SQLITE_BUSY_SNAPSHOT`.

Không suy “REPEATABLE READ ở DB X” và “REPEATABLE READ ở DB Y” cho phép cùng lịch hoặc dùng cùng API lock.

### 7.5. Snapshot isolation không tự bằng serializable

Snapshot isolation thường cho các transaction đọc **một ảnh chụp logic nhất quán**, đồng thời có cơ chế phát hiện một số xung đột ghi. Nó hữu ích cho ứng dụng nhiều reader và ngăn nhiều hiện tượng đọc yếu.

Tuy nhiên write skew có thể xảy ra khi hai transaction đọc **cùng tập dữ liệu** nhưng ghi **những hàng khác nhau**:

~~~text
T1 và T2 cùng đọc snapshot: A=true, B=true.
T1 ghi A=false.
T2 ghi B=false.
Không có cùng-hàng write-write conflict.
Cả hai được phép commit ở một implementation snapshot isolation nhất định.
~~~

Kết quả vi phạm invariant “ít nhất một bác sĩ trực”. Do đó nếu nghiệp vụ cần **serializability**, không thể chỉ nói “đã có snapshot nên chắc an toàn”.

### 7.6. Serializable không nghĩa mọi transaction đều thành công

Một DB có thể thực hiện serializable bằng **locking**, **optimistic validation**, **serialization graph/conflict tracking** hoặc các kỹ thuật khác. Khi phát hiện lịch không thể tương đương tuần tự, DB có thể **abort một transaction** để giữ tính đúng.

Ví dụ PostgreSQL có thể trả lỗi `SQLSTATE 40001` (*serialization_failure*) trong những tình huống nhất định. Ứng dụng cần **retry lại toàn bộ transaction với dữ liệu mới**, không chỉ thử lại câu `COMMIT` hay một statement cuối.

Ngay cả ở serializable, transaction vẫn có thể lỗi do **deadlock, timeout, unique constraint hoặc mất kết nối**. Mỗi lỗi có chính sách xử lý khác; không tự động retry vô hạn.

### 7.7. Serializable không nhất thiết là strict serializable

**Serializability** yêu cầu kết quả có thể quy về một lịch tuần tự tương đương theo mô hình. **Strict serializability** thêm yêu cầu tôn trọng **thứ tự thực của những transaction không chồng lấp**, theo định nghĩa được sử dụng.

Nếu T1 đã hoàn tất và được client xác nhận trước khi T2 bắt đầu, một hệ có bảo đảm strict serializability toàn cục phải đặt T1 trước T2 trong thứ tự tương đương. Không được gán mặc định tính chất ấy cho mọi hệ quảng cáo `SERIALIZABLE` khi xét replication, read replicas, multi-region hoặc external observers.

### 7.8. Đặt isolation level ở đâu?

Trong một số DB như PostgreSQL, có cú pháp:

~~~sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
-- Những thao tác của transaction.
COMMIT;
~~~

Cú pháp/thời điểm có hiệu lực có thể khác với MySQL/InnoDB, SQLite và các driver. Một số DB yêu cầu đặt level **trước lệnh truy cập dữ liệu đầu tiên** trong transaction hoặc ở cấu hình session. Khi làm việc với pool, không được để một request vô tình **kế thừa isolation setting** của request trước nếu driver/pool không reset session.

### 7.9. Khi nào cần mức isolation mạnh?

Cân nhắc:

- **Đọc dashboard** không thay đổi dữ liệu: snapshot nhẹ có thể đủ tùy yêu cầu độ mới.
- **Tăng counter**: một câu `UPDATE value=value+1` thường phù hợp hơn tự SELECT rồi ghi giá trị.
- **Bán chỗ cuối cùng hoặc đặt lịch**: cần conditional update/unique constraint hoặc serializable để tránh double booking.
- **Bất biến liên nhiều hàng**: cần khóa đủ dữ liệu, biểu diễn invariant thành conflict rõ ràng hoặc serializable có retry.
- **Báo cáo kế toán snapshot nhất quán**: cần nhất quán toàn bộ tập dữ liệu đọc trong một phiên/transaction phù hợp.

Mức isolation càng mạnh **có thể** làm tăng contention/abort và chi phí; nhưng mức yếu kèm nhiều workarounds không chứng minh đúng có thể còn tốn kém hơn khi xảy ra lỗi nghiệp vụ.

## 8. DB thực thi isolation bằng cách nào?

### 8.1. Pessimistic locking

Trong mô hình **pessimistic**, DB dùng lock để ngăn những thao tác xung đột vào cùng thời điểm. Có các loại khóa/đơn vị áp dụng khác nhau:

- Row locks cho một hoặc nhiều hàng.
- Table locks.
- Range/gap/next-key/predicate-related locks theo engine.
- Metadata locks, schema locks.

Một transaction giữ row lock quá lâu có thể khiến nhiều transaction khác **chờ**, ngay cả khi chúng có câu SQL hợp lệ. Tính đúng và hiệu năng cần được đánh giá đồng thời.

### 8.2. SELECT FOR UPDATE không phải SQL phổ quát

Trong PostgreSQL và một số DBMS khác có thể dùng:

~~~sql
BEGIN;

SELECT balance
FROM accounts
WHERE account_id = 'A'
FOR UPDATE;

-- Kiểm tra tiền, ghi các thay đổi và COMMIT.
~~~

Đây là **locking read** theo contract DB cụ thể. Nó có thể khóa những hàng được chọn để transaction khác phải phối hợp khi sửa. Nhưng:

- **SQLite không hỗ trợ cú pháp `SELECT ... FOR UPDATE` này.**
- Khóa một hàng A không tự bảo vệ một invariant thuộc **toàn bộ tập hàng** hoặc một predicate.
- Cùng câu SELECT có thể lock khác nhau trong InnoDB tùy index, range, isolation.
- Nếu nhiều transaction khóa các tài khoản **theo thứ tự trái nhau**, có thể xảy ra deadlock.

### 8.3. MVCC: nhiều phiên bản hàng dữ liệu

**Multi-Version Concurrency Control (MVCC)** duy trì thông tin cho phép các reader nhìn thấy **những phiên bản dữ liệu thích hợp với snapshot** theo quy tắc của engine.

~~~text
Row A:
  Version 1: balance=100, visible to snapshot S1
  Version 2: balance=150, committed later, visible to S2

Reader R1 trên S1 → thấy 100.
Reader R2 trên S2 → thấy 150.
~~~

MVCC có thể giảm việc reader block writer trong những trường hợp nhất định, nhưng **không có nghĩa mọi transaction không bao giờ chờ/đụng nhau**. Writer–writer conflicts, locks, cleanup phiên bản cũ và giới hạn dung lượng vẫn tồn tại.

### 8.4. Snapshot cũ và version retention

Nếu một transaction đọc giữ snapshot rất lâu, một DB MVCC có thể phải giữ các phiên bản dữ liệu cũ mà đáng lẽ đã có thể thu gom. Hệ quả tùy engine:

- WAL hoặc undo history tích lũy.
- Vacuum/garbage collection bị hạn chế.
- Tốn đĩa, tăng I/O và latency.
- Transaction khác bị chờ khóa hoặc cần retry.

**Transaction dài** không phải lúc nào cũng bị chậm chỉ vì có nhiều câu lệnh; nó có thể giữ các **quyền sở hữu tài nguyên** và ràng buộc lifecycle của các phiên bản khác.

### 8.5. Optimistic concurrency control

Một mô hình **optimistic** cho các transaction đọc/làm việc trước, rồi kiểm tra ở thời điểm ghi/commit xem các dữ liệu liên quan đã bị thay đổi hay chưa. Nếu xung đột, một transaction có thể phải abort/retry.

Một mẫu ứng dụng phổ biến là **version column**:

~~~sql
UPDATE inventory
SET quantity = :new_quantity,
    version = version + 1
WHERE item_id = :item_id
  AND version = :previous_version;
~~~

Nếu affected rows = 0, dữ liệu có thể đã bị đổi hoặc item không tồn tại; ứng dụng cần **đọc lại và quyết định retry/fail**. Đây là cơ chế chống cập nhật từ snapshot cũ cho một hàng, **không tự ngăn write skew trên nhiều hàng** nếu không có validation bổ sung.

### 8.6. Deadlock

Hai transaction:

~~~text
T1: khóa account A
T2: khóa account B
T1: đợi B do T2 giữ
T2: đợi A do T1 giữ
~~~

Đây là **vòng chờ khóa**. DB có thể phát hiện deadlock và abort một bên, hoặc sử dụng timeout/thuật toán khác theo engine. Không được gọi mọi trường hợp chờ lâu là deadlock; có thể chỉ là **lock contention** một chiều.

Một biện pháp giảm rủi ro: nếu phải khóa hai tài khoản, hãy cố gắng khóa theo **thứ tự ổn định**, ví dụ account ID tăng dần. Điều này không thay được hệ thống phát hiện deadlock, nhưng có thể làm ít vòng chờ hơn.

### 8.7. Serialization failure và deadlock cần phân loại

Ví dụ chính sách xử lý:

| Lỗi | Hướng xử lý thông thường cần xét |
| --- | --- |
| Serialization conflict | Rollback và **retry toàn transaction** nếu operation an toàn |
| Deadlock victim | Rollback và retry với backoff/giới hạn |
| Lock timeout | Kiểm tra tải, deadline; retry nếu phù hợp |
| Unique constraint | Có thể là request trùng hợp lệ hoặc lỗi nghiệp vụ; đọc/so kết quả |
| Check constraint | Input/invariant không hợp lệ; thường **không retry y nguyên** |
| Connection lost khi commit | Kết quả có thể **không chắc chắn**; tra trạng thái bằng ID trước khi retry |

Không viết `except Exception: retry()` cho mọi lỗi SQL. Ví dụ một amount âm sẽ tiếp tục thất bại, còn một transfer đã commit nhưng mất response có thể bị **thực hiện hai lần** nếu không có idempotency.

### 8.8. Bất biến liên nhiều hàng cần xung đột thật

Trong bài toán bác sĩ trực, có thể tránh write skew bằng một trong các thiết kế phù hợp:

- Chạy transaction **serializable** và retry transaction bị abort theo DB.
- Khóa một bản ghi **guard/summary** chung đại diện cho invariant “ít nhất một trực” trước khi thay đổi.
- Thiết kế dữ liệu để thay đổi bắt buộc **xung đột trên một hàng hoặc một constraint**.
- Dùng locking read có phạm vi đủ rộng và ngữ nghĩa được DB bảo đảm.

Khóa hai hàng đang tồn tại đôi khi chưa đủ nếu invariant phụ thuộc **các hàng có thể được thêm/xóa theo predicate**; phải xét phantom/range conflicts.

### 8.9. Ví dụ đặt chỗ cuối cùng

Một bảng:

~~~sql
CREATE TABLE inventory (
    item_id TEXT PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);
~~~

Thay vì đọc `quantity` ở ứng dụng, rồi cập nhật bằng giá trị đã tính từ snapshot cũ, có thể dùng một statement:

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE item_id = :item_id
  AND quantity >= 1;
~~~

Sau đó kiểm tra **affected rows = 1**. Với DB transaction/locking hỗ trợ đúng semantics, hai lệnh đồng thời không thể cùng làm `quantity` từ 1 thành hai lượt bán hợp lệ chỉ bằng cách lách predicate; một bên sẽ không sửa được hàng hoặc phải retry tùy engine.

Tuy nhiên nếu phải **ghi cả orders, payments và gọi cổng thanh toán ngoài**, một conditional update đơn lẻ chưa hoàn tất toàn bộ quy trình.

### 8.10. Thuật toán có chi phí, transaction cũng có chi phí

Từ quan điểm khoa học máy tính:

- Một transaction cần **đọc** dữ liệu: query plan/index ảnh hưởng số trang/bản ghi phải truy cập.
- Cần **khóa/đối chiếu version**: số transaction đồng thời và vùng xung đột ảnh hưởng chờ/retry.
- Cần **ghi log và commit**: số flush và thiết bị storage ảnh hưởng latency.
- Cần **khôi phục**: retention, backup và checkpoint tiêu thụ tài nguyên nền.

Tối ưu đúng là giảm **công việc và vùng khóa không cần thiết** trong khi **giữ nguyên bất biến**, không phải bỏ transaction để đạt benchmark nhanh hơn rồi tạo dữ liệu sai.

## 9. Thiết kế một transaction chuyển tiền đúng hơn

### 9.1. Định nghĩa điều kiện trước và sau

Đặt bài toán chuyển \(m\) đồng từ A sang B với các tiền đề:

\[
m>0,\quad A\ne B,\quad A,B\text{ tồn tại},
\quad \mathrm{balance}_A\ge m.
\]

Hậu điều kiện nếu transaction được commit:

\[
\mathrm{balance}'_A=\mathrm{balance}_A-m,
\]

\[
\mathrm{balance}'_B=\mathrm{balance}_B+m.
\]

Với các tài khoản khác \(i\notin\{A,B\}\), số dư không bị thay đổi bởi transaction này, và tổng của A+B được bảo toàn khi bỏ qua phí/thuế/ngoại tệ.

Hậu điều kiện khi transaction **bị từ chối/rollback**: không có một chuyển khoản đã commit một phần, và không có bản ghi `transfer_id` mới được công nhận.

### 9.2. Mô hình bảng cần đủ constraints

Một schema SQL minh họa:

~~~sql
CREATE TABLE accounts (
    account_id TEXT PRIMARY KEY,
    balance BIGINT NOT NULL CHECK (balance >= 0)
);

CREATE TABLE transfers (
    transfer_id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL REFERENCES accounts(account_id),
    target_id TEXT NOT NULL REFERENCES accounts(account_id),
    amount BIGINT NOT NULL CHECK (amount > 0),
    CHECK (source_id <> target_id)
);
~~~

`BIGINT` minh họa cách lưu số tiền bằng **đơn vị nguyên**, nhưng có **giới hạn range**; cần validate amount và phép cộng tránh overflow. Với một hệ kế toán thật, mô hình **double-entry ledger** có thể phù hợp hơn việc chỉ giữ balances, vì có audit trail và quy tắc cân bằng được chứng minh ở mức transaction. Đoạn schema chưa phải core banking.

### 9.3. Vì sao `SELECT balance` rồi `UPDATE balance = old - amount` dễ sai?

Mẫu lỗi ở application:

~~~text
read account A balance=1000
if 1000 >= 700:
    ... làm việc khác ...
    UPDATE accounts SET balance=300 WHERE account_id='A'
~~~

Nếu transaction khác đã thay đổi A giữa lúc **đọc** và **ghi**, giá trị `300` được tính từ snapshot cũ. Với một số lịch/isolation, hành vi có thể là lost update, conflict/abort hoặc dữ liệu đầu vào đã hết hiệu lực.

Đưa điều kiện trực tiếp vào câu UPDATE giúp đặt **kiểm tra và sửa** trong cùng một statement:

~~~sql
UPDATE accounts
SET balance = balance - :amount
WHERE account_id = :source_id
  AND balance >= :amount;
~~~

Sau câu lệnh phải kiểm tra **affected rows**. Nếu bằng 0, không được vẫn tiếp tục cộng tiền cho người nhận. Với PostgreSQL có thể dùng `RETURNING` để lấy hàng được cập nhật; API rowcount/RETURNING phụ thuộc driver.

### 9.4. Phác thảo một transaction có kiểm tra đầy đủ

~~~text
INPUT: transfer_id, source_id, target_id, amount

Validate amount > 0, source != target, loại tiền/giới hạn.

BEGIN TRANSACTION
    Claim transfer_id bằng UNIQUE/PRIMARY KEY.
    Nếu ID trùng:
        ROLLBACK transaction mới;
        tra trạng thái/kết quả của ID cũ;
        xác minh tham số cũ khớp tham số mới.

    Debit nguồn bằng UPDATE có điều kiện balance >= amount.
    Nếu affected_rows != 1: ROLLBACK; báo không đủ tiền hoặc nguồn không có.

    Credit đích bằng UPDATE đúng account_id.
    Nếu affected_rows != 1: ROLLBACK; báo đích không tồn tại.

    Ghi/audit transfer và trạng thái theo schema đã chọn.
COMMIT

Nếu COMMIT được xác nhận: trả kết quả theo transfer_id.
Nếu mất kết nối khi COMMIT: tra transfer_id để giải quyết trạng thái không chắc chắn.
~~~

Đây là **pseudocode thuật toán**, không phải một đoạn SQL có thể chạy nguyên văn. Trong triển khai thật, việc **claim ID và ghi audit** có thể hợp nhất vào cùng một bản ghi `transfers` được INSERT ở đầu transaction; không được INSERT hai lần với cùng khóa.

### 9.5. Một dạng claim ID trong PostgreSQL

Ví dụ riêng cho **PostgreSQL**, giả sử schema `transfers` như trên:

~~~sql
BEGIN;

INSERT INTO transfers (
    transfer_id, source_id, target_id, amount
)
VALUES (
    :transfer_id, :source_id, :target_id, :amount
)
ON CONFLICT (transfer_id) DO NOTHING
RETURNING transfer_id;

-- Ứng dụng phải xác minh trả đúng một hàng mới:
-- Nếu không có hàng, ROLLBACK và tra request cũ;
-- không thực hiện debit/credit lần nữa.

UPDATE accounts
SET balance = balance - :amount
WHERE account_id = :source_id
  AND balance >= :amount
RETURNING balance;

-- Ứng dụng xác minh đúng một hàng, nếu 0 thì ROLLBACK.

UPDATE accounts
SET balance = balance + :amount
WHERE account_id = :target_id
RETURNING balance;

-- Ứng dụng xác minh đúng một hàng, nếu 0 thì ROLLBACK.
COMMIT;
~~~

**Lưu ý bắt buộc:** các placeholder `:transfer_id`, `:amount` ở đây là **ký hiệu tham số hóa trong tài liệu**, không phải cú pháp trực tiếp mà mọi PostgreSQL client chấp nhận. Trong code thực, dùng placeholders và bind API của driver (ví dụ `$1`, `%s`, hoặc cú pháp phù hợp) thay vì nối chuỗi SQL.

Đoạn trên được viết để **thảo luận các điểm kiểm tra sau mỗi statement**. Nếu chỉ copy một script rồi bỏ qua kết quả `RETURNING`, bạn đã **làm mất một phần điều kiện đúng**. Một implementation cần lồng điều kiện abort vào driver code hoặc một stored procedure được thiết kế cẩn thận.

### 9.6. Chống trùng ID phải xác minh cả payload

Nếu `transfer_id=TX-001` đã commit từ A tới B 100.000 đồng, client gửi lại đúng ID với amount = 200.000 thì đó **không phải retry hợp lệ của cùng một giao dịch**.

Server nên lưu hoặc tính một **đại diện ổn định của tham số yêu cầu** rồi kiểm tra:

| ID | Tham số | Phản ứng |
| --- | --- | --- |
| Chưa có | A→B, 100.000 | Xử lý lần đầu và ghi trạng thái bền |
| Đã có | A→B, 100.000 | Trả kết quả trước đó, không xử lý lại |
| Đã có | A→B, 200.000 | Báo **ID reuse với payload khác** |

Idempotency không phải “mọi request trùng số ID đều được trả success”. Phải xác minh **cùng thao tác logic** và thời hạn/lifetime của kết quả được lưu theo hợp đồng.

### 9.7. Unique constraint là một điểm đồng bộ hữu ích

Nếu hai client đồng thời gửi cùng `transfer_id`, unique constraint ở DB cung cấp một **xung đột chung**. Một transaction sẽ claim thành công; transaction khác có thể chờ, gặp conflict hoặc được báo không có row mới tùy cách viết và lịch. Nhờ vậy idempotency không chỉ dựa vào:

~~~text
SELECT COUNT(*) FROM transfers WHERE transfer_id = ?
if count == 0:
    INSERT ...
~~~

Mẫu SELECT trước INSERT **không tự nguyên tử**: hai request có thể cùng thấy count=0. **Database-enforced unique key** là công cụ mạnh hơn để ngăn hai bản ghi cùng ID được commit.

### 9.8. Double-entry ledger và tính bảo toàn

Trong một **sổ cái hai bút toán**, mỗi transfer có thể sinh:

~~~text
transfer TX-001:
  account A: -300000
  account B: +300000
  sum = 0
~~~

Hậu điều kiện:

\[
\sum_{\mathrm{entry}\in\mathrm{TX}} \mathrm{amount}=0.
\]

Một hệ kế toán thật phải xét **tài khoản đối ứng, ngoại tệ, tỷ giá, rounding, phí, hoàn tiền, trạng thái pending** và cách enforce tổng bút toán. Dùng ledger không tự biến mọi việc thành đúng; nhưng nó cho phép audit/reconciliation rõ hơn một bảng balance mutable đơn lẻ.

### 9.9. Kết quả của transaction có thể gồm nhiều bảng

Trong hệ thống đơn giản:

~~~text
Transaction:
    1. Debit A.
    2. Credit B.
    3. Insert transfer record.
    4. Insert outbox event: "TransferCommitted".
COMMIT.
~~~

Nếu **outbox table** nằm trong cùng DB và transaction, record outbox và các thay đổi tài khoản có thể được commit **cùng nhau**. Nhưng việc event đã được publish tới broker và email đã gửi vẫn là **bước khác** sau commit.

### 9.10. Không đặt request HTTP chậm trong transaction nếu tránh được

Ví dụ:

~~~text
BEGIN
lock account A
call external risk API (mất 8 giây)
update account B
COMMIT
~~~

Trong 8 giây chờ API, transaction có thể giữ lock, snapshot và tài nguyên DB làm các request khác chậm. Nên cân nhắc **thu thập dữ liệu/đánh giá trước transaction**, rồi transaction ngắn xác minh lại những điều kiện có thể thay đổi, với idempotency và quy tắc xử lý thay đổi kết quả. Không đơn giản đẩy kiểm tra ra ngoài transaction rồi **tin snapshot cũ vĩnh viễn**.

## 10. Thực hành Python/SQLite: commit, rollback và idempotency

### 10.1. Vì sao chọn SQLite cho minh họa?

SQLite là database nhúng trong file, có transaction, constraint và cơ chế journal/WAL, phù hợp để quan sát **commit/rollback trong một process** mà không cần server DB riêng. Nhưng nó **không có cùng mô hình concurrency/row locking** như PostgreSQL hoặc MySQL InnoDB.

Trong demo này:

- Số tiền lưu bằng **đồng nguyên**.
- Database lưu trong file `demo_transfers.sqlite3` nếu người học tự chạy mã bên ngoài workspace bài học.
- Mỗi transaction ghi sử dụng **`BEGIN IMMEDIATE`** của SQLite, giúp lấy quyền bắt đầu transaction ghi theo quy tắc SQLite và tránh một số xung đột upgrade từ transaction đọc.
- Dùng `isolation_level=None` trong chế độ transaction control tương thích của `sqlite3` để **tự điều khiển BEGIN/COMMIT/ROLLBACK**; Python 3.12+ còn có tham số `autocommit` với quy tắc cần tra theo phiên bản.
- Bật `PRAGMA foreign_keys=ON` theo mỗi connection.

**Không dùng đoạn demo như một hệ thống ngân hàng thật**: thiếu xác thực, ledger kế toán đầy đủ, kiểm soát tiền tệ, audit/permission, xử lý retry phân tán và chính sách lưu trữ.

### 10.2. Chương trình SQLite tự chứa

~~~python
# transaction_demo.py — chạy riêng trong môi trường học tập nếu muốn.
# Nếu chạy, sẽ tạo/cập nhật file demo_transfers.sqlite3
# trong working directory của người học.
from contextlib import closing
from pathlib import Path
import sqlite3

DB_PATH = Path("demo_transfers.sqlite3")


def open_db(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path, isolation_level=None, timeout=5.0)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def initialize(path: Path) -> None:
    with closing(open_db(path)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS accounts (
                    account_id TEXT PRIMARY KEY,
                    balance INTEGER NOT NULL CHECK (balance >= 0)
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS transfers (
                    transfer_id TEXT PRIMARY KEY,
                    source_id TEXT NOT NULL REFERENCES accounts(account_id),
                    target_id TEXT NOT NULL REFERENCES accounts(account_id),
                    amount INTEGER NOT NULL CHECK (amount > 0),
                    CHECK (source_id <> target_id)
                )
            """)
            conn.execute(
                "INSERT OR IGNORE INTO accounts VALUES (?, ?)",
                ("A", 1_000_000),
            )
            conn.execute(
                "INSERT OR IGNORE INTO accounts VALUES (?, ?)",
                ("B", 500_000),
            )
            conn.commit()
        except BaseException:
            conn.rollback()
            raise


def transfer(
    path: Path,
    transfer_id: str,
    source: str,
    target: str,
    amount: int,
) -> str:
    if (not transfer_id or not source or not target or
            source == target or type(amount) is not int or amount <= 0):
        raise ValueError("Yêu cầu chuyển tiền không hợp lệ")

    with closing(open_db(path)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            previous = conn.execute(
                """SELECT source_id, target_id, amount
                   FROM transfers WHERE transfer_id = ?""",
                (transfer_id,),
            ).fetchone()

            if previous is not None:
                if previous != (source, target, amount):
                    raise ValueError("ID trùng nhưng tham số khác")
                conn.commit()
                return "already_applied"

            debit = conn.execute(
                """UPDATE accounts
                   SET balance = balance - ?
                   WHERE account_id = ? AND balance >= ?""",
                (amount, source, amount),
            )
            if debit.rowcount != 1:
                raise ValueError("Nguồn không tồn tại hoặc không đủ tiền")

            credit = conn.execute(
                """UPDATE accounts
                   SET balance = balance + ?
                   WHERE account_id = ?""",
                (amount, target),
            )
            if credit.rowcount != 1:
                raise ValueError("Tài khoản đích không tồn tại")

            conn.execute(
                """INSERT INTO transfers
                   (transfer_id, source_id, target_id, amount)
                   VALUES (?, ?, ?, ?)""",
                (transfer_id, source, target, amount),
            )
            conn.commit()
            return "applied"

        except BaseException:
            conn.rollback()
            raise


def balances(path: Path) -> dict[str, int]:
    with closing(open_db(path)) as conn:
        rows = conn.execute(
            "SELECT account_id, balance FROM accounts"
        ).fetchall()
        return dict(rows)


if __name__ == "__main__":
    initialize(DB_PATH)
    print("Before:", balances(DB_PATH))
    print(transfer(DB_PATH, "TX-001", "A", "B", 300_000))
    print(transfer(DB_PATH, "TX-001", "A", "B", 300_000))
    print("After:", balances(DB_PATH))
~~~

**Kết quả mong đợi nếu database mới được tạo lần đầu:**

~~~text
Before: {'A': 1000000, 'B': 500000}  # Thứ tự hiển thị có thể khác
applied
already_applied
After: {'A': 700000, 'B': 800000}
~~~

Nếu file DB đã có từ lần chạy trước, `INSERT OR IGNORE` giữ dữ liệu hiện có và `TX-001` có thể đã được xử lý; kết quả **không nhất thiết giống bảng lần đầu**. Để học, dùng **database thử nghiệm riêng** và không trỏ code vào dữ liệu thật.

### 10.3. Vì sao code có `closing`?

Trong Python sqlite3, context manager của `Connection` được dùng để quản lý **commit/rollback** theo những điều kiện và chế độ giao dịch, nhưng không nên mặc định nó **tự đóng connection** chỉ vì thoát một block `with conn:`.

`contextlib.closing` giúp gọi `conn.close()` ở cuối block. Trong code này việc **commit/rollback được gọi tường minh**, còn `closing` quản lý vòng đời handle; không nhầm trách nhiệm của hai API.

### 10.4. Vì sao `BEGIN IMMEDIATE`?

SQLite cho phép nhiều reader và có những quy tắc độc quyền đối với write transactions. `BEGIN IMMEDIATE` chủ động bắt đầu một **write transaction** và tranh quyền theo quy tắc của SQLite, khiến hai lời gọi `transfer` đồng thời trên cùng file không cùng tự ý sửa dữ liệu như hai transactions ghi độc lập.

Điều này **không có nghĩa SQLite khóa từng hàng như PostgreSQL**, và cũng **không có nghĩa SQLite cho nhiều writers đồng thời trên cùng DB file**. Kiểu concurrency, journaling mode và lỗi `database is locked` phải được xét theo SQLite.

### 10.5. Kiểm tra affected rows

Đoạn:

~~~python
debit = conn.execute(
    """UPDATE accounts SET balance = balance - ?
       WHERE account_id = ? AND balance >= ?""",
    (amount, source, amount),
)
if debit.rowcount != 1:
    raise ValueError("Nguồn không tồn tại hoặc không đủ tiền")
~~~

đảm bảo giao dịch **không chạy tiếp tới commit** nếu câu debit không sửa đúng một hàng. Cú pháp `UPDATE` thành công **không tự có nghĩa tìm thấy một hàng**. Với một bảng có `account_id` PRIMARY KEY, nhiều nhất có một hàng phù hợp, nhưng vẫn phải kiểm tra 0 hàng.

### 10.6. Vì sao credit sau debit vẫn an toàn nếu đích thiếu?

Nếu debit đã trừ A nhưng credit không tìm thấy B, hàm ném `ValueError` và nhánh `except` gọi `rollback`. Kỳ vọng sau rollback là A trở lại trạng thái phù hợp trước transaction ấy (có xét các transaction khác theo serialization), và không có record transfer mới.

Một test trên database thử nghiệm mới:

~~~python
before = balances(DB_PATH)
try:
    transfer(DB_PATH, "TX-BAD", "A", "DOES-NOT-EXIST", 100)
except ValueError:
    pass
else:
    raise AssertionError("Phải báo tài khoản đích thiếu")

assert balances(DB_PATH) == before
~~~

Đây là **đoạn test minh họa**, cần chạy trong môi trường đã có hàm và database thử nghiệm. Nếu các process khác đồng thời sửa số dư, so sánh snapshot toàn bảng trước/sau có thể **không phù hợp**; test nên cô lập dữ liệu/actors hoặc kiểm tra invariant với lịch chạy được kiểm soát.

### 10.7. Vì sao kiểm tra `type(amount) is int`?

Trong Python, `bool` là subclass của `int`, vì vậy `isinstance(True, int)` trả `True`. Một API tiền tệ không nên âm thầm diễn giải `True` là **một đồng**.

`type(amount) is int` trong demo loại bool và các loại khác. Trong sản phẩm thật phải còn kiểm tra **range 64-bit/DB integer, đơn vị tiền, giới hạn nghiệp vụ** và phân quyền, không chỉ kiểm tra kiểu ở Python.

### 10.8. Bài toán overflow

SQLite integer thông thường có giới hạn số nguyên 64-bit trong tình huống liên quan; các DBMS khác có kiểu số và quy tắc overflow riêng. Nếu B đang gần giá trị tối đa của kiểu, `balance + amount` có thể gây lỗi, thay đổi kiểu hoặc hành vi khác theo DB/biểu thức.

Atomicity đảm bảo **rollback các thay đổi đã thực hiện trong transaction khi abort**, nhưng không tự bảo đảm tính toán không overflow. Cần **kiểm soát miền giá trị** theo tiền tệ, mức tiền tối đa và kiểu lưu trữ phù hợp.

### 10.9. Tại sao file SQLite không thay cho hệ DB phân tán?

Trong demo, hai bảng được cập nhật **trong một DB file** với một transaction SQLite. Nếu tài khoản A nằm trong DB khác, tài khoản B trong dịch vụ khác và có queue gửi thông báo, một transaction `BEGIN IMMEDIATE` **không bao phủ** các tài nguyên ấy.

Đó là ranh giới của ví dụ: nó chứng minh thao tác **một database cục bộ**, không chứng minh tính nguyên tử giữa hai database/network services.

### 10.10. Kiểm thử đúng cần thêm concurrency

Sau khi thử success/rollback/duplicate ID, nên xây test kiểm soát nhiều actors:

1. Hai requests rút cùng số dư cuối cùng.
2. Nhiều transfers A→B/B→A và tổng tiền.
3. Hai requests cùng `transfer_id`.
4. Retry với ID cũ nhưng amount mới.
5. Crash trước/sau commit ở các thời điểm đã chọn.
6. Lock timeout, DB busy, connection lost và sự cố storage theo môi trường test.

Với SQLite, các writers trên cùng DB file có thể bị **serialize hoặc báo busy**, nên test không trực tiếp chứng minh hành vi MVCC/write skew của PostgreSQL hay MySQL. Muốn kiểm định isolation của DB đích phải chạy **integration test trên DB đích**.

## 11. Durability: commit, log, ổ đĩa và khôi phục

### 11.1. Bộ nhớ chương trình không phải bộ nhớ bền

Một chương trình ghi:

~~~python
balance = 700_000
~~~

chỉ thay đổi trạng thái trong bộ nhớ của process. Khi process kết thúc, vùng nhớ riêng được OS thu hồi. Muốn duy trì số dư qua restart, ứng dụng cần lưu nó trong một hệ thống **có hợp đồng persistence**, ví dụ DB hoặc file với quy trình ghi/khôi phục đúng.

Ngay cả khi dữ liệu đã đến **kernel page cache**, điều đó chưa chắc tương đương **nội dung bền trên thiết bị sau mất nguồn**. Tầng memory/disk/OS/storage controller có thể đệm dữ liệu.

### 11.2. Cần phân biệt các loại crash

| Sự cố | Điều gì có thể còn hoạt động? | Câu hỏi durability cần đặt |
| --- | --- | --- |
| App/client process crash | DB server vẫn sống | Giao dịch đã commit chưa? Kết nối bị đóng tác động gì? |
| DB server process crash | OS/storage có thể còn hoạt động | Recovery từ WAL/journal có khôi phục những commit đã xác nhận không? |
| OS/kernel crash | RAM kernel có thể mất | Log/data đã đến persistent storage theo contract chưa? |
| Mất điện toàn máy | Cache/bộ điều khiển có thể mất dữ liệu chưa bền | Thiết bị và fsync/order có được bảo đảm không? |
| Mất một disk | Không chắc còn media lưu được dữ liệu | Có redundancy/replica/backup và cách restore không? |
| Cả vùng trung tâm dữ liệu gặp sự cố | Hệ thống tại chỗ không còn sẵn sàng | Có bản sao tại failure domain độc lập không? |
| Xóa nhầm/bug nghiệp vụ | Storage hoạt động bình thường | Có backup, point-in-time recovery và audit để phục hồi không? |

Một DB có durability tốt trước **process crash** có thể không có cam kết tương tự trước **mất điện hoặc phá hủy toàn bộ storage** nếu cấu hình phần cứng/flush khác. Phải nêu **fault model**.

### 11.3. Vì sao WAL giúp recovery?

Thay vì đợi ghi toàn bộ data pages tại đúng thời điểm commit, một DB có thể lưu **log đủ thông tin** về thay đổi, rồi ghi các page khi thuận lợi. Khi crash:

~~~mermaid
flowchart TD
    A["DB khởi động lại"] --> B["Đọc checkpoint + log/journal"]
    B --> C["Xác định transaction committed/aborted"]
    C --> D["Redo các thay đổi committed cần thiết"]
    C --> E["Undo/loại bỏ hiệu lực thay đổi chưa committed"]
    D --> F["Tạo trạng thái DB hợp lệ theo recovery algorithm"]
    E --> F
~~~

WAL không có một cấu trúc duy nhất trên mọi engine. Ví dụ một số engine dùng **append-only/immutable storage**, undo logs, shadow paging hoặc manifest để đạt các thuộc tính tương tự mà không tổ chức page updates như hình trên.

### 11.4. Write-ahead rule và thứ tự bền

Một nguyên tắc recovery phổ biến: trước khi **data page đã sửa** được coi là bền, thông tin log cần để khôi phục nó phải được ghi bền theo thứ tự thích hợp. Khi commit được xác nhận theo chế độ synchronous durability, log/commit record và các điều kiện tương ứng phải đạt mức bền đã hứa.

Nhưng **cơ chế commit group** có thể gộp nhiều giao dịch vào một lần flush, và nhiều loại database còn phụ thuộc vào replication acknowledgments. Vì vậy:

> “WAL enabled” **không tự có nghĩa** “mỗi câu COMMIT luôn thực hiện đúng một lệnh fsync và luôn bền trong mọi loại mất điện”.

Giới hạn nằm ở **cấu hình, thuật toán engine, OS filesystem và bộ lưu trữ**.

### 11.5. `flush`, `fsync` và durable storage

Trong một chương trình ghi file:

~~~text
Application buffer
  ↓ flush ở thư viện/runtime
Kernel page cache
  ↓ fsync / đồng bộ phù hợp khi được gọi
Filesystem + block layer
  ↓ controller / storage media
Persistent storage theo contract thiết bị
~~~

- `flush` của stream thường đưa bytes từ **buffer user-space** tới tầng thấp hơn, không tự bảo đảm bền sau mất điện.
- `fsync`/tương đương yêu cầu OS đồng bộ dữ liệu/metadata phù hợp theo API, nhưng việc bảo đảm cuối cùng còn dựa vào **filesystem, driver, thiết bị và việc chúng tôn trọng flush/barriers**.
- **Atomic rename** có thể bảo đảm người đọc thấy tên cũ hoặc tên mới theo điều kiện OS/filesystem, nhưng không nhất thiết bảo đảm đổi tên **vẫn tồn tại sau mất điện** nếu chưa xử lý durability của directory metadata theo contract.

Một hệ thống storage khai báo flush thành công sai hoặc mất dữ liệu vật lý có thể phá giả định của DB; ACID **không thể thắng mọi lỗi phần cứng** chỉ bằng phần mềm.

### 11.6. Các chế độ durability là đánh đổi, không chỉ một công tắc

Ví dụ những cấu hình thường gặp cần xem theo **tài liệu phiên bản/engine thực tế**:

- **PostgreSQL:** các tham số như `synchronous_commit` điều chỉnh thời điểm báo commit so với việc WAL được xác nhận ở cấp phù hợp; khi dùng replication còn có những chế độ xác nhận khác nhau.
- **MySQL/InnoDB:** `innodb_flush_log_at_trx_commit` và `sync_binlog` tác động tới log flushing/binlog và các cửa sổ rủi ro; chỉ đọc một tham số là chưa đủ khi binlog/replication quan trọng.
- **SQLite:** `journal_mode` (rollback journal hoặc WAL) và `synchronous` (như `FULL`/`NORMAL`) ảnh hưởng hiệu năng và mức bảo đảm khi crash/mất điện theo hệ thống file.

**Không thể trộn các tên cấu hình giữa DBMS.** Ví dụ `PRAGMA synchronous=FULL` của SQLite không phải một câu lệnh PostgreSQL. Khi cấu hình chế độ yếu hơn để tăng throughput, phải hiểu **mức dữ liệu có thể mất** trong fault model đã chọn.

### 11.7. SQLite WAL mode có nghĩa gì?

SQLite khi dùng **WAL journaling mode** có thể cho một writer và nhiều readers theo các quy tắc snapshot, với file WAL và checkpoint. Nhưng:

- WAL mode không biến SQLite thành multi-writer row-locking DB như PostgreSQL.
- Không phải mọi storage/filesystem/network filesystem đều có cùng hành vi hỗ trợ.
- Readers quá dài có thể gây khó cho checkpoint và làm WAL tăng.
- Mode synchronous quyết định một số bảo đảm durability khi mất điện.

Với cấu hình phù hợp, SQLite có transaction atomic và crash recovery đáng tin trong phạm vi mà SQLite hứa. Không nên suy từ việc thấy tệp `-wal` rằng **toàn bộ cluster có đồng bộ replication**.

### 11.8. Commit ACK và “có thể mất vài transaction cuối”

Nếu DB được cấu hình để **xác nhận commit trước khi dữ liệu/log đạt mức bền chống mất nguồn**, ứng dụng có thể đã nhận success nhưng trong một sự cố nhất định **mất những transaction gần nhất**.

Đây không phải “DB nói dối” nếu cấu hình đã mô tả rõ tradeoff, nhưng ứng dụng phải biết **loại sự cố và cửa sổ mất dữ liệu**. Nếu nghiệp vụ tiền tệ yêu cầu mất tối đa **0 giao dịch đã xác nhận** trong phạm vi fault model cụ thể, phải thiết kế **durability/replication/monitoring** phù hợp; không được lấy benchmark commit latency thấp ở chế độ asynchronous rồi suy độ bền như synchronous.

### 11.9. Crash consistency không thay backup

DB có thể recover tốt sau process crash và vẫn mất toàn bộ dữ liệu do:

- Ổ đĩa hỏng vật lý.
- Ransomware/xóa nhầm.
- Migration chạy câu `DELETE` sai nhưng **đã commit**.
- Bug logic ghi những giá trị **hợp lệ theo constraint nhưng sai nghiệp vụ**.
- Toàn bộ storage của một failure domain bị mất.

Recovery log giúp DB trở về **trạng thái transaction nhất quán** sau crash; nó không tự đưa dữ liệu về **trước một lệnh DELETE đã commit hợp lệ**. Backup và point-in-time recovery giải quyết các lớp sự cố khác.

### 11.10. Đừng tự đo durability bằng cách chỉ tắt chương trình

Thử kill một client rồi thấy dữ liệu vẫn còn không chứng minh DB chịu được **mất điện ngay sau commit**. Muốn đánh giá đúng cần một chiến lược kiểm thử fault injection được phép, cô lập dữ liệu và có thể phục hồi, hoặc dựa trên **hợp đồng và test suite của DB/thiết bị**.

**Không thực hiện power-cut hoặc fault injection trên dữ liệu thật** chỉ để học ACID; loại thử nghiệm ấy phải có môi trường chuyên dụng và kế hoạch phục hồi.

## 12. Replica, backup, RPO và ranh giới của độ bền

### 12.1. Primary và read replica có thể lệch thời gian

Một kiến trúc:

~~~mermaid
flowchart LR
    A["Client ghi"] --> P["Primary DB"]
    P --> R1["Replica 1"]
    P --> R2["Replica 2"]
    Q["Client đọc"] --> R1
~~~

Nếu replication **bất đồng bộ**, primary có thể báo commit thành công trước khi replica nhận/áp dụng thay đổi. Một client đọc replica ngay sau commit có thể thấy dữ liệu cũ.

Đây là vấn đề **replication/read consistency**, không chứng minh primary đã vi phạm invariant của transaction. Muốn `read-your-writes`, cần chọn routing/causal tokens/đợi replica bắt kịp hoặc cơ chế đã được hệ thống hỗ trợ.

### 12.2. Replication synchronous có nhiều biến thể

Khi hệ thống nói “synchronous replication”, vẫn cần hỏi:

- Replica xác nhận đã **nhận bytes**, đã **ghi log bền**, hay đã **áp dụng** thay đổi?
- Cần **bao nhiêu replica** xác nhận trước khi primary báo success?
- Nếu một replica mất kết nối, primary **chờ, từ chối ghi hay giảm mức bảo đảm**?
- Read transactions ở replica có tôn trọng thứ tự thực của client không?

Hai hệ thống cùng dùng từ “sync” nhưng trả lời khác nhau có thể có **RPO/latency/availability** rất khác. Phải đọc thuật ngữ cụ thể của hệ thống, không suy từ tên.

### 12.3. Failover có thể tạo kết quả bất ngờ

Giả sử primary nhận commit rồi chết trước khi replica bất đồng bộ nhận thay đổi. Nếu replica chậm được **promote thành primary mới**, commit cuối trên primary cũ có thể không có trên primary mới.

~~~text
Client → Primary P: COMMIT T1
P → Client: success
P -X- crash trước khi Replica R nhận T1
R được promote → không chứa T1
~~~

Đây là kịch bản về **failover contract và RPO**, không phải lời khẳng định mọi DB với replica đều có thể mất dữ liệu y hệt. Hệ thống có quorum/consensus/sync failover khác có thể ngăn hoặc giảm cửa sổ đó theo thiết kế, đổi lại là availability/latency.

### 12.4. RPO và RTO

**Recovery Point Objective (RPO):** mức mất dữ liệu theo thời gian/điểm khôi phục mà tổ chức chấp nhận khi xảy ra thảm họa.

**Recovery Time Objective (RTO):** khoảng thời gian mục tiêu để dịch vụ có thể được khôi phục sau sự cố.

Ví dụ:

| Hệ thống | Mục tiêu giả định | Hệ quả thiết kế |
| --- | --- | --- |
| Blog thử nghiệm | RPO 24 giờ, RTO 4 giờ | Backup hằng ngày có thể phù hợp nếu restore được kiểm chứng |
| Đơn hàng thương mại | RPO 5 phút, RTO 30 phút | Cần chiến lược log/replica/backup có độ hạt phù hợp |
| Sổ giao dịch quan trọng | RPO gần 0 trong fault model quy định | Cần protocol commit/replication và monitoring nghiêm ngặt |

Đây là **mục tiêu giả định**, không phải ngưỡng chuẩn của ngành. RPO 0 cho một fault model **không có nghĩa chịu được mọi kiểu đồng thời phá hủy tất cả các bản sao**.

### 12.5. Backup tốt cần restore được

Một chiến lược backup cần biết:

1. Dữ liệu được snapshot/backup ở **điểm nhất quán transaction** thế nào?
2. Backup có chứa đủ **schema, indexes, metadata, keys và log** cần cho restore?
3. Tần suất sao lưu và thời gian giữ bản?
4. Lưu ở **failure domain riêng**, có quyền và mã hóa phù hợp không?
5. Có **kiểm tra restore định kỳ** trên môi trường thử nghiệm?
6. RPO/RTO thực đo sau restore là bao nhiêu?

Một tệp backup tồn tại trên disk **không chứng minh** có thể restore thành công. Một bản copy file của DB đang được ghi không dùng API backup/snapshot phù hợp có thể chứa **trạng thái vật lý không nhất quán**, tùy DBMS.

### 12.6. Snapshot DB khác snapshot của toàn hệ thống

Nếu đơn hàng nằm trong DB, ảnh ở object storage và thanh toán ở dịch vụ ngoài, một snapshot đúng của **DB riêng** có thể không chứa trạng thái đồng thời của hai hệ kia.

Khôi phục DB về hôm qua nhưng giữ object storage ở hôm nay có thể tạo **tham chiếu tới file không còn phù hợp**. Cần quy trình **cross-service backup consistency**, reconciliation, versioned objects, event replay hoặc chiến lược khác tùy nghiệp vụ.

### 12.7. Consistency và availability trong failure domain

Một dịch vụ phân tán cần quyết định sẽ làm gì khi một số node không liên lạc được: tiếp tục nhận ghi hay chờ đủ đối tác để bảo đảm tính nhất quán đã hứa. Điều này liên hệ các giới hạn hệ phân tán, nhưng **không thể rút gọn thành “ACID chống CAP”**:

- ACID mô tả thuộc tính giao dịch trong một phạm vi.
- Các mô hình consistency phân tán xác định **quan sát giữa nhiều node/client**.
- Availability và partition tolerance là các thuộc tính về hoạt động trong các tình huống lỗi mạng.

Một hệ có thể hỗ trợ transactions ACID trên một shard nhưng cung cấp replication consistency hoặc availability khác ở cấp toàn cluster.

### 12.8. Độ bền chưa đủ để duy trì tính đúng nghiệp vụ

Nếu ứng dụng ghi nhầm `balance = 10_000_000` thay vì `1_000_000` rồi transaction commit bền, DB có thể giữ **rất bền một kết quả sai**. Cần kết hợp:

- Input validation và invariant tests.
- Audit/reconciliation.
- Phân quyền và review migration.
- Monitoring dấu hiệu bất thường.
- Backups/restore/compensation.

**Dữ liệu bền** không đồng nghĩa **dữ liệu đúng**.

## 13. Giao dịch phân tán: nhiều nơi lưu dữ liệu, một nghiệp vụ

### 13.1. Một transaction cục bộ không bao phủ nhiều database tùy ý

Giả sử tài khoản A được lưu ở DB X và tài khoản B ở DB Y:

~~~text
Application
    ├── DB X: debit account A
    └── DB Y: credit account B
~~~

Nếu application làm:

~~~text
BEGIN tại DB X
BEGIN tại DB Y
debit A ở X
credit B ở Y
COMMIT tại X
crash trước COMMIT tại Y
~~~

DB X có thể đã commit còn DB Y chưa. Hai local transactions **không trở thành một global atomic transaction** chỉ vì được bao bởi cùng một khối try/finally trong ứng dụng.

### 13.2. Distributed atomic commit cần protocol giữa các participants

Một lớp bài toán là **atomic commit**: nhiều thành phần được yêu cầu cùng công nhận một quyết định commit hoặc abort theo những điều kiện/phạm vi fault nhất định. Một protocol kinh điển là **two-phase commit (2PC)**.

Các thành phần:

- **Coordinator:** điều phối quyết định commit/abort.
- **Participants/resource managers:** những hệ có trạng thái cần cùng quyết định, ví dụ hai DB có hỗ trợ prepare.
- **Durable records:** cần lưu đủ thông tin để có thể phục hồi quyết định và trạng thái transaction khi crash.

Không phải mọi DB hoặc HTTP service có API **prepare** và **commit prepared**; 2PC chỉ dùng được khi participants thực sự hỗ trợ giao thức phù hợp.

### 13.3. 2PC gồm hai pha

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant X as DB X
    participant Y as DB Y
    C->>X: PREPARE transaction
    C->>Y: PREPARE transaction
    X-->>C: YES, prepared durably
    Y-->>C: YES, prepared durably
    Note over C: Ghi quyết định COMMIT theo protocol
    C->>X: COMMIT prepared
    C->>Y: COMMIT prepared
    X-->>C: ACK
    Y-->>C: ACK
~~~

**Pha 1 — prepare/vote:** participants kiểm tra có thể commit không, giữ trạng thái cần thiết và trả YES/NO theo contract.

**Pha 2 — decision:** nếu tất cả vote YES và các điều kiện protocol được thỏa, coordinator quyết định COMMIT; ngược lại quyết định ABORT. Nó gửi quyết định và theo dõi việc hoàn tất.

Một mô hình 2PC đúng cần xử lý **log bền, crash và phục hồi coordinator/participant, timeout, các request trùng, quyền điều khiển prepared transactions**. Sơ đồ không phải một implementation production.

### 13.4. 2PC có thể block khi coordinator thất bại

Một participant đã vote YES và vào trạng thái **prepared** có thể đã khóa tài nguyên, chờ quyết định cuối. Nếu coordinator chết hoặc kết nối mạng bị chia cắt đúng lúc, participant **không luôn có quyền tự quyết định abort** mà vẫn giữ atomicity của global transaction.

~~~text
DB X: prepared, đang chờ quyết định.
DB Y: prepared, đang chờ quyết định.
Coordinator: không liên lạc được.
~~~

Đây là một trong những đánh đổi của 2PC cổ điển: có thể **blocking/in-doubt transactions**. Các hệ thực tế có cơ chế recovery, timeout, quản trị, replication của coordinator hoặc protocol khác; không được hứa 2PC luôn vừa atomic vừa nonblocking dưới mọi network partition.

### 13.5. Prepared transaction kéo dài có chi phí

Một prepared transaction chưa được giải quyết có thể:

- Giữ locks và cản trở writers.
- Giữ phiên bản dữ liệu/log hoặc metadata.
- Làm tăng storage và nguy cơ vận hành.
- Cần cơ chế theo dõi và quyết định commit/abort chắc chắn.

Vì vậy 2PC không phải “thêm một câu PREPARE không tốn gì”. Các DBMS như PostgreSQL có các tính năng prepared transaction theo cấu hình và yêu cầu quản trị chặt; không bật bừa nếu ứng dụng không có coordinator/recovery đúng.

### 13.6. 2PC không bao phủ email hoặc HTTP endpoint bất kỳ

Nếu participant là một dịch vụ email chỉ có API gửi email, nó không có giao thức **prepare email nhưng chưa gửi, rồi quyết định commit/abort nguyên tử**. Không thể coi một HTTP POST là participant 2PC chỉ vì gọi nó trong một vòng lặp.

Khi external side effects **không hỗ trợ transaction coordinator**, cần thiết kế quy trình có **bù trừ/idempotency/outbox**. Một số tác dụng phụ không thể đảo hoàn toàn: email đã đọc hoặc thông báo đã hiển thị không thể bị “rollback” theo nghĩa xóa ký ức của người dùng.

### 13.7. Saga: chuỗi giao dịch cục bộ và bước bù trừ

**Saga** là cách tổ chức một nghiệp vụ dài gồm nhiều **local transactions**, với các bước **compensating actions** nếu phần sau thất bại.

Ví dụ đặt chuyến du lịch:

~~~mermaid
flowchart TD
    A["Giữ phòng khách sạn"] --> B["Giữ vé máy bay"]
    B --> C["Thu tiền"]
    C --> D["Xác nhận đặt chỗ"]
    B -->|"Thất bại"| X["Hủy giữ phòng (compensation)"]
    C -->|"Thất bại"| Y["Hủy vé + hủy phòng theo khả năng"]
~~~

Saga **không tạo atomicity tức thì giữa mọi dịch vụ**: trong quá trình chạy có thể có trạng thái tạm **đã giữ phòng nhưng chưa có vé**. Bước hủy có thể thất bại, bị chậm hoặc không có tác dụng hoàn nguyên hoàn toàn. Ứng dụng cần **durable workflow state, retry, idempotency, timeout và reconciliation**.

### 13.8. Compensation khác rollback

| Tính chất | Rollback DB transaction | Compensation trong saga |
| --- | --- | --- |
| Phạm vi | Thay đổi chưa commit trong transaction phù hợp | Một hoặc nhiều nghiệp vụ đã được thực hiện/commit |
| Thực hiện bởi | DB storage/transaction engine | Ứng dụng/workflow và các dịch vụ tham gia |
| Có thể trả về trạng thái cũ đúng tuyệt đối? | Theo bảo đảm atomicity trong phạm vi transaction | **Không luôn**; có thể tạo bút toán đảo hoặc hành động bù |
| Cần retry/idempotency? | Theo contract transaction/driver | Gần như luôn cần khi qua mạng |
| Mức hiển thị tạm | Phụ thuộc isolation | Các trạng thái trung gian có thể nhìn thấy |

Ví dụ hoàn tiền là một **giao dịch nghiệp vụ mới**, không phải “xóa vết giao dịch thu tiền đã diễn ra”. Audit lịch sử cần lưu cả thu tiền và hoàn tiền.

### 13.9. TCC: Try–Confirm–Cancel

Một mẫu khác là **Try–Confirm–Cancel**:

1. **Try:** đặt giữ chỗ/quyền hoặc tài nguyên có hạn.
2. **Confirm:** công nhận/tiêu thụ phần đã giữ.
3. **Cancel:** giải phóng phần đã giữ nếu quy trình không thành công.

TCC có thể hữu ích khi hệ thống đích hỗ trợ **đặt giữ** có thời hạn và các thao tác confirm/cancel idempotent. Nó vẫn cần xử lý **lease hết hạn, request trùng, crash và bất nhất tạm thời**. Không phải “2PC miễn phí”; hệ thống phải thiết kế hẳn các API/ghi trạng thái cho ba bước.

### 13.10. Distributed database và consensus

Một số distributed databases cung cấp transaction atomic/serializable trên nhiều key/shards bằng cách phối hợp **replication consensus, timestamps, transaction coordinators hoặc protocol riêng**. Điều đó có thể đem lại contract mạnh hơn 2PC cổ điển đơn lẻ trong một fault model, nhưng vẫn phải xét:

- Phạm vi transaction có bao trùm mọi shard/region không?
- Mức isolation và external consistency được hứa thế nào?
- Có thể commit khi network partition không?
- Cần quorum nào và đánh đổi latency gì?
- Read replica hoặc API đọc khác có cùng bảo đảm không?

Không được suy “có consensus” là **mọi external email, cache, object storage đều cùng transaction**. Consensus cho một nhóm replica lưu state cũng có **ranh giới tài nguyên và API**.

### 13.11. Một sơ đồ chọn giải pháp

~~~text
Cần cập nhật nguyên tử những gì?
  |
  +-- Một database/engine hỗ trợ transaction
  |     → local ACID transaction + constraints + isolation.
  |
  +-- Nhiều resource managers hỗ trợ prepare/commit
  |     → cân nhắc 2PC hoặc distributed DB transaction,
  |       đánh giá blocking, logging, recovery.
  |
  +-- Các dịch vụ chỉ có API độc lập
        → saga/TCC/outbox/idempotency và reconciliation,
          chấp nhận hoặc xử lý trạng thái trung gian.
~~~

Chọn giải pháp sau khi đã xác định **bất biến cần bảo vệ**. Không dùng 2PC chỉ vì từ “atomic” nghe mạnh, cũng không dùng saga để né tính đúng của một transaction cục bộ lẽ ra có thể làm nguyên tử.

## 14. Transactional outbox: nối DB commit với thông điệp

### 14.1. Bài toán dual write

Một service cần:

1. Ghi đơn hàng vào DB.
2. Publish sự kiện `OrderCreated` tới broker để service khác xử lý.

Mẫu không an toàn:

~~~text
COMMIT đơn hàng vào DB
publish OrderCreated tới broker
~~~

Nếu process chết **giữa hai bước**, DB có đơn nhưng broker **không có event**.

Đảo thứ tự:

~~~text
publish OrderCreated
COMMIT đơn hàng vào DB
~~~

Nếu DB commit thất bại, broker có event cho **đơn chưa tồn tại**. Không có thứ tự gọi hai API độc lập nào tự tạo ra atomicity xuyên DB và broker.

### 14.2. Ghi outbox trong cùng transaction

Giải pháp **transactional outbox**:

~~~sql
BEGIN;

INSERT INTO orders(order_id, status)
VALUES (:order_id, 'created');

INSERT INTO outbox(
    event_id, event_type, aggregate_id, payload, published
)
VALUES (
    :event_id, 'OrderCreated', :order_id, :json_payload, FALSE
);

COMMIT;
~~~

Đây là **SQL giả định** với placeholders và schema phù hợp; không phải syntax portable hoàn chỉnh. Hai hàng **orders/outbox cùng nằm trong một DB transaction** nên nếu commit thành công, sự kiện cần publish đã được ghi bền cùng trạng thái đơn.

### 14.3. Dispatcher đọc outbox và gửi broker

~~~mermaid
sequenceDiagram
    participant A as API server
    participant D as Database
    participant W as Outbox worker
    participant B as Message broker
    A->>D: BEGIN; INSERT order + outbox; COMMIT
    D-->>A: Commit result
    W->>D: Đọc outbox chưa publish
    W->>B: Publish event_id + payload
    B-->>W: ACK theo broker contract
    W->>D: Đánh dấu published / cập nhật checkpoint
~~~

Nếu worker chết trước khi publish, record outbox **vẫn còn** để thử lại. Nếu worker chết **sau khi broker nhận** nhưng **trước khi cập nhật outbox**, nó có thể publish lại cùng `event_id`.

Vì vậy outbox giúp tránh **mất sự kiện do dual write** theo mô hình đã thiết kế, nhưng **không tự bảo đảm exactly-once delivery hay exactly-once side effect**. Consumer vẫn cần xử lý trùng.

### 14.4. Inbox/idempotent consumer

Một consumer có thể lưu một bảng:

~~~sql
CREATE TABLE processed_events (
    event_id TEXT PRIMARY KEY,
    processed_at TEXT NOT NULL
);
~~~

Trong **cùng transaction** với cập nhật nghiệp vụ của consumer, nó cố claim `event_id` bằng unique key; nếu ID đã có, coi là message được nhận lại và **không thực hiện tác dụng phụ trùng**.

~~~text
BEGIN consumer DB transaction
    claim event_id
    nếu mới: update business state
COMMIT
ACK broker theo contract
~~~

Nếu transaction commit nhưng ACK broker mất, broker giao lại message; consumer thấy `event_id` và bỏ qua thay đổi đã thực hiện. Nhưng nếu consumer còn gọi một **dịch vụ ngoài** ở giữa, chính dịch vụ đó cũng cần idempotency/reconciliation theo ranh giới mới.

### 14.5. Vì sao không ACK trước khi commit?

~~~text
receive event
ACK broker
write DB
process crash trước DB commit
~~~

Tùy broker delivery semantics, event có thể bị đánh dấu đã xử lý và **không giao lại**, trong khi DB chưa có kết quả. Nguyên tắc thường là **commit kết quả bền trước khi ACK** đối với at-least-once delivery, cùng cơ chế deduplication cho trường hợp **commit xong nhưng ACK không thành công**.

Không có một quy tắc broker duy nhất áp dụng cho mọi hệ; cần xác minh **visibility timeout, lease, redelivery và acknowledgement semantics** thực tế.

### 14.6. Outbox cũng cần vận hành

Một outbox production cần:

- Index để đọc batch chưa publish hiệu quả.
- Cơ chế **claim/lease** tránh nhiều dispatchers xử lý cùng record không kiểm soát.
- Retry/backoff, giới hạn kích thước batch và tải broker.
- Xử lý poison message/dead-letter hoặc trạng thái lỗi.
- Theo dõi **outbox lag, oldest unpublished event, error rate**.
- Cleanup/retention sau publish mà vẫn giữ audit cần thiết.
- Khả năng khôi phục khi dispatcher, DB hoặc broker restart.

Nếu outbox lớn dần do broker hỏng, **transaction producer vẫn có thể commit** nhưng hệ thống downstream chậm hoặc ngừng tiến triển. Cần quy định SLO về thời gian phát sự kiện và chính sách khi backlog vượt ngưỡng.

### 14.7. Eventual consistency là có chủ đích ở ranh giới này

Sau khi API ghi order + outbox trong DB và trả success, service email/search/indexing có thể **chưa nhận sự kiện**. Chênh lệch thời gian này là một phần của mô hình **eventual propagation**.

Ứng dụng cần thể hiện trạng thái đúng:

- Đơn hàng đã được ghi nhận trong **DB nguồn**.
- Chức năng thông báo/search/index có thể đang **pending**.
- Nếu cần trả lời khi email đã gửi, phải có **contract/ACK riêng**, thường là một bước workflow khác.

Đừng dùng nhãn “transaction ACID” để hứa email xuất hiện ngay sau commit DB.

### 14.8. Transactional outbox so với 2PC

| Tiêu chí | 2PC | Transactional outbox |
| --- | --- | --- |
| Mục tiêu | Atomic commit giữa participants hỗ trợ giao thức | Ghi durable intent gửi event cùng DB state |
| Cần broker/participant hỗ trợ prepare? | Có với các resource managers tham gia | Không nhất thiết; broker nhận publish sau commit |
| Trạng thái trung gian | Có trạng thái prepared/in-doubt | Có độ trễ từ DB commit tới broker publish |
| Rủi ro tiêu biểu | Blocking coordinator, prepared locks | Duplicate publish, outbox backlog |
| Consumer idempotency | Vẫn cần trong nhiều nghiệp vụ | Rất quan trọng do redelivery |
| Phù hợp | Các transaction resources có protocol hỗ trợ | Event-driven services dùng local DB + broker |

Đây là bảng **định hướng**, không tuyên bố một kỹ thuật luôn tốt hơn kỹ thuật còn lại. Chọn theo participants, fault model, throughput và ranh giới kết quả cần bảo đảm.

## 15. Commit không chắc chắn, API retry và idempotency

### 15.1. Timeout không phải bằng chứng rollback

Một cuộc trao đổi:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as API server
    participant D as Database
    C->>S: POST /transfers (ID=TX-123)
    S->>D: BEGIN, debit, credit, COMMIT
    D-->>S: Commit succeeded
    Note over S,C: Kết nối mất trước khi HTTP response tới client
    C--xS: Client thấy timeout/reset
~~~

Client không biết transaction đã commit, dù DB có thể đã commit. Nếu client gửi lại một request **với ID mới**, server có thể chuyển tiền **lần nữa**.

Điểm cốt lõi:

> **Không nhận được phản hồi ≠ giao dịch chắc chắn thất bại.** Một lỗi mạng ở thời điểm commit tạo trạng thái **kết quả chưa được xác minh**.

### 15.2. Ba loại kết quả cần phân biệt

| Kết quả quan sát | Ý nghĩa an toàn |
| --- | --- |
| DB trả commit success và client nhận được bằng chứng hợp lệ | Có thể coi transaction commit theo **DB durability contract** |
| DB trả rollback/transaction failure rõ ràng | Transaction đó không commit theo contract, nhưng cần phân biệt các external side effects |
| Kết nối đứt/timeout khi đang COMMIT | **Unknown outcome**: không tự suy success hoặc rollback |

Đối với unknown outcome, ứng dụng cần **truy vấn kết quả bằng ID ổn định**, hoặc một cơ chế server-side idempotency/deduplication có quy tắc lưu trạng thái bền.

### 15.3. Idempotency là thuộc tính của thao tác

Trong toán học, một phép biến đổi \(f\) là idempotent khi:

\[
f(f(x))=f(x).
\]

Trong API, trực giác là **thực hiện cùng yêu cầu logic nhiều lần** không làm tăng số lần tác dụng nghiệp vụ ngoài ý muốn, theo phạm vi và hợp đồng đã định.

Ví dụ:

- “Đặt trạng thái đơn hàng là PAID” có thể thiết kế để gọi lặp mà không đổi thêm.
- “Tăng số dư 100.000” **không idempotent** nếu mỗi lần gọi đều cộng thêm.
- “Chuyển 100.000 với transfer_id=TX-123” có thể idempotent **nếu DB enforce unique ID và lưu kết quả đúng**.

Idempotency ở đây không đồng nghĩa **tất cả lần gọi cho ra cùng HTTP status ngay lập tức**; request đầu có thể trả `processing`, lần sau trả `completed`. Điều quan trọng là **cùng tác dụng logic không nhân đôi**.

### 15.4. Thiết kế bảng deduplication

Một schema minh họa:

~~~sql
CREATE TABLE idempotency_requests (
    request_id TEXT PRIMARY KEY,
    request_hash TEXT NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN ('processing', 'completed', 'failed')
    ),
    result_json TEXT
);
~~~

Server phải quy định:

- **Đơn vị định danh**: request ID toàn cục hay ghép tenant/user + ID?
- **Trùng payload**: một ID với payload khác phải bị từ chối.
- **Trạng thái pending**: nếu transaction cũ đang xử lý, request mới chờ/trả status gì?
- **Trạng thái đã hoàn tất**: trả kết quả đã lưu.
- **Retention**: giữ ID trong bao lâu? Nếu xóa ID quá sớm, request cũ retry có thể bị coi là mới.
- **Tính nguyên tử**: trạng thái idempotency và tác dụng nghiệp vụ có được commit trong **cùng transaction** không?

Nếu chỉ lưu một ID vào cache không bền và cache bị xóa sau restart, thì **không đủ chứng minh idempotency qua crash**.

### 15.5. Request hash không nhất thiết là một chữ ký bảo mật

Một hash để so sánh payload có thể được xây từ một **biểu diễn canonical** của các tham số nghiệp vụ. Phải tránh sai khác không liên quan như thứ tự key JSON, whitespace hoặc biểu diễn số.

Nhưng hash không có khóa **không chứng minh người gửi có quyền**. Authentication/authorization là ranh giới riêng, phải gắn idempotency ID với đúng **tenant/identity** để một client không dùng ID của client khác truy vấn/chiếm kết quả.

### 15.6. Retry serialization failure khác retry unknown commit

Hai trường hợp:

**Serialization failure được DB xác nhận**: transaction bị abort theo cơ chế DB, nên có thể retry **toàn transaction** với dữ liệu mới, sau khi áp dụng policy backoff/giới hạn và xác minh external side effects không bị lặp.

**Mất kết nối khi COMMIT**: kết quả không chắc chắn; không nên tạo lại một transfer với ID mới. Cần **query trạng thái/duplicate-safe retry cùng ID**.

Đừng có một `except Exception: retry_transfer(new_uuid())` dùng cho mọi trường hợp.

### 15.7. Retry loop có ngân sách và backoff

Pseudocode:

~~~text
deadline = now_monotonic() + total_budget
request_id = stable_id_for_same_logical_operation

while now_monotonic() < deadline:
    try:
        outcome = submit_or_query(request_id, original_payload)
        if outcome is definitively completed: return outcome
        if outcome is definitively rejected: raise business_error
        # Processing/unknown: chờ theo protocol
    except transient_network_error:
        # Không suy giao dịch đã rollback.
        pass
    wait_with_bounded_exponential_backoff_and_jitter()

raise UnknownOutcome(request_id)
~~~

Đây là **pseudocode**. Khi deadline hết, API có thể cần trả một trạng thái **pending/unknown** kèm ID để client theo dõi, thay vì tuyên bố “giao dịch thất bại” khi không có bằng chứng.

### 15.8. Sử dụng transaction và network timeout

Giả sử request timeout phía client = 3 giây, nhưng server có một transaction có thể chạy 5 giây. Sau 3 giây, client rời đi; server có thể:

- Tiếp tục và commit.
- Nhận cancellation và rollback nếu chưa commit.
- Đã commit trước khi nhận cancellation.
- Mất kết nối trong lúc gửi kết quả.

Không có quy tắc “client timeout => DB tự rollback” đúng cho mọi framework. Phải xem **cancel propagation, transaction scope, connection pool và trạng thái server**, đồng thời giữ idempotency.

### 15.9. Side effects không thể rút lại phải có compensation

Một request tạo đơn hàng có thể:

~~~text
1. DB COMMIT order
2. Publish event
3. Send email
4. Charge payment provider
~~~

Nếu bước 4 thành công nhưng response mất, retry mù quáng có thể **charge lần nữa**. Cần dùng **idempotency key tại payment provider** nếu hỗ trợ, và lưu **payment intent/transaction reference** bền trong DB.

Nếu cần hoàn tiền, đó thường là **một giao dịch bù trừ mới**, không phải SQL rollback của payment đã xảy ra ở service khác.

### 15.10. “Exactly once” phải gắn với đối tượng quan sát

Cần hỏi exactly-once ở tầng nào:

- **Một lần append log record?**
- **Một lần broker phát message?**
- **Một lần consumer cập nhật DB?**
- **Một lần trừ tiền người dùng?**
- **Một lần gửi email?**

Một broker có thể hỗ trợ giao thức giao nhận đặc thù và vẫn không bảo đảm **tác dụng phụ tại một API ngoài DB/broker được thực hiện đúng một lần**. Các bảo đảm phải được nối bằng **transactional state, ID, protocol và khả năng khôi phục**.

### 15.11. Bảng xử lý lỗi theo nguồn

| Quan sát | Lớp lỗi | Phản ứng không nên làm | Hướng đúng cần xét |
| --- | --- | --- | --- |
| Input amount âm | Validation | Retry nguyên request vô hạn | Từ chối yêu cầu |
| Balance không đủ | Business invariant | Bỏ điều kiện rồi ghi âm | Báo lỗi nghiệp vụ |
| Unique transfer ID trùng | Idempotency/constraint | Tạo ID mới và chuyển lần nữa | So payload, trả kết quả cũ |
| Serializable transaction abort | Isolation conflict | Chỉ thử lại COMMIT | Retry **toàn transaction** trong giới hạn |
| Deadlock victim | Locking | Khóa vô hạn rồi giấu lỗi | Rollback, log, retry có backoff |
| DB connection lost khi commit | Unknown outcome | Giả định chưa commit | Tra request ID/stable state |
| Broker publish ACK mất | Dual-write delivery | Tạo event ID khác mỗi lần retry | Retry cùng event ID, consumer dedupe |
| Replica đọc số dư cũ | Replication lag | Kết luận primary không commit | Chọn consistency/route đúng |
| DB báo disk full | Storage | Bỏ lỗi và trả success | Rollback/khôi phục; kiểm tra durability |

### 15.12. Thiết kế response theo trạng thái thực

Một API có thể trả:

~~~json
{
  "request_id": "TX-123",
  "state": "completed",
  "source": "A",
  "target": "B",
  "amount": 300000
}
~~~

Hoặc nếu chưa có bằng chứng hoàn tất:

~~~json
{
  "request_id": "TX-123",
  "state": "processing"
}
~~~

Những đối tượng JSON này là **ví dụ giao thức**, không phải API được tiêu chuẩn SQL định nghĩa. Server cần quy định từng trạng thái phản ánh **sự kiện bền nào**, có được trả result trước commit không, và client sẽ kiểm tra trạng thái bằng ID ra sao.

## 16. Chi phí giao dịch, chẩn đoán và kiểm thử lỗi

### 16.1. Transaction là đơn vị đúng nhưng không miễn phí

Một transaction có thể tiêu thụ:

- CPU để parse, plan và thực thi SQL.
- I/O để đọc index/data pages.
- Bộ nhớ cho state, version và buffers.
- Lock/latch và metadata.
- Log records, flush và checkpoint.
- Network round trips giữa app và DB.
- Thời gian đợi **transaction khác** hoặc replication.

Vì vậy thời gian giao dịch không chỉ là thời gian chạy câu UPDATE. Một transaction có một câu SQL rất nhanh vẫn có thể bị **block ở commit hoặc lock**.

### 16.2. Phân biệt throughput và latency

**Transaction latency:** thời gian từ khi transaction bắt đầu hoặc yêu cầu đến khi kết quả được xác nhận theo ranh giới đo.

**Throughput:** số transaction hoàn thành mỗi giây, trong cùng workload.

Nhiều writers có thể làm throughput tăng đến một mức rồi giảm vì contention. Tăng số connection pool từ 20 lên 200 **không tự khiến DB làm nhiều gấp 10 lần**, nhất là khi chúng sửa cùng một hàng nóng.

### 16.3. Little's law và số transaction đang chờ

Trong hệ ổn định, với tốc độ hoàn thành trung bình \(\lambda\) transaction/giây và thời gian trung bình \(W\) giây trong phạm vi đo:

\[
L=\lambda W,
\]

với L là số transaction trung bình **đang trong hệ** ở ranh giới đo đó.

Ví dụ \(\lambda=100\) tx/s và \(W=0{,}2\) s:

\[
L=100\times0{,}2=20.
\]

Tức trung bình khoảng 20 transactions đang ở trong hệ; **không có nghĩa tất cả 20 đang dùng CPU**. Nhiều transaction có thể chờ lock, disk, network hoặc connection pool.

### 16.4. Transaction dài dễ giữ tài nguyên

Nếu ứng dụng:

~~~text
BEGIN
SELECT ... FOR UPDATE
gọi HTTP API mất 10 giây
UPDATE ...
COMMIT
~~~

thì một lock có thể được giữ khoảng thời gian dài hơn cần thiết. Cải thiện có thể:

1. Chuyển I/O ngoài DB ra khỏi transaction nếu **không phá invariant**.
2. Thu gọn các câu SQL và indexes cho những predicate quan trọng.
3. Giảm **số round trips** trong transaction.
4. Đặt **lock/statement/transaction timeouts** phù hợp.
5. Phân biệt request chậm do query scan hay chờ lock.

Đừng giải quyết lock contention chỉ bằng tăng timeout vô hạn; điều đó có thể làm hàng đợi lớn và P99 tệ hơn.

### 16.5. Hot row và contention

Một bảng counters có một hàng duy nhất mà hàng nghìn transactions cùng tăng có thể tạo **hot spot**. Dù SQL cực đơn giản, writers có thể bị tuần tự hóa trên khóa/hàng ấy.

Một kỹ thuật là **sharded counters** rồi tổng hợp, nhưng nó đổi mô hình nhất quán và phức tạp hóa đọc/tính tổng. Không áp dụng sharding một cách mù quáng cho số dư tài khoản nếu invariant cần cập nhật nguyên tử.

### 16.6. Batch commits và đánh đổi

Gom nhiều thao tác nhỏ vào một transaction có thể giảm overhead **mỗi commit/flush**, nhưng:

- Giữ lock/snapshot lâu hơn.
- Khi lỗi có thể rollback cả batch lớn.
- Tăng số công việc phải retry.
- Tốn log/memory và làm tail latency cao.

Chọn batch size dựa trên **workload, isolation, CPU/I/O, failure rate và mục tiêu latency**, không có một con số chuẩn đúng cho mọi hệ.

### 16.7. Cần đo gì khi transaction chậm?

| Chỉ số | Câu hỏi trả lời |
| --- | --- |
| Query execution time | Câu SQL nào thực sự tốn CPU/I/O? |
| Lock wait time | Có đang chờ transaction khác? |
| Deadlocks/serialization retries | Có xung đột lịch concurrency? |
| Commit/WAL flush latency | Có nút thắt ở log/storage hay sync replication? |
| Transactions per second | Throughput tại mức tải nào? |
| P50/P95/P99 | Phân phối latency có tail dài không? |
| Connection pool wait | Client có chờ lấy connection không? |
| Long-running snapshots | Có cản garbage collection/vacuum/checkpoint không? |
| Replica lag | Đọc replica có bị cũ so với primary không? |
| Backup/restore status | Có phục hồi được khi mất dữ liệu không? |
| Outbox lag | Downstream có bắt kịp sự kiện đã commit không? |

Không dựa một chỉ số CPU utilization để kết luận giao dịch chậm do CPU; **storage, lock, network và backlog** đều có thể là nút thắt.

### 16.8. Benchmark cần kiểm tra tính đúng

Một benchmark transaction tốt phải:

- Có cùng dataset/schema/index và ràng buộc.
- Thực thi **cùng công việc nghiệp vụ**.
- Xác minh **invariants sau nhiều lịch concurrent**.
- Ghi isolation level/durability mode/replication config.
- Dùng cùng số clients, cùng contention pattern và cùng tỷ lệ đọc/ghi.
- Báo throughput **cùng latency phân vị**, abort/retry rates.
- Không so DB chạy `synchronous_commit=off` với DB bật sync rồi khẳng định khác biệt thuần “engine nhanh hơn”.

Tối ưu bỏ `fsync`, bỏ constraint hoặc bỏ kiểm tra ID có thể tăng transactions/s, nhưng **đã đổi bài toán và ranh giới bảo đảm**.

### 16.9. Lịch lỗi cần được kiểm thử ở đúng vị trí

Với một transfer:

~~~text
T0 trước BEGIN
T1 sau debit, trước credit
T2 sau credit, trước COMMIT
T3 trong lúc COMMIT
T4 sau DB COMMIT, trước response client
T5 sau response, trước publish event
T6 sau publish, trước ACK broker
~~~

Mỗi điểm có **khác nhau về trạng thái durable và tính chắc chắn của client**. Một test suite đáng tin cần kiểm chứng:

- Sau T1/T2, không có **nửa transfer đã commit**.
- Tại T3, client xử lý **unknown outcome**.
- Sau T4, retry cùng ID không nhân đôi transfer.
- Tại T5, outbox giúp event không mất theo contract.
- Sau T6, event có thể được publish lại nhưng consumer không nhân đôi tác dụng.

Một số test fault injection cần môi trường DB riêng và công cụ kiểm soát; **không được kill DB production hoặc cắt điện máy thật** để chạy bài học.

### 16.10. Mô phỏng lịch interleaving bằng lập luận

Cho hai transaction đọc/ghi cùng biến:

~~~text
T1: read x=0
T2: read x=0
T1: write x=1
T2: write x=1
~~~

Nếu mục đích mỗi transaction là tăng x thêm 1, hậu điều kiện đúng là x=2. Lịch ghi ở trên cho x=1 trong mô hình không bảo vệ cập nhật. Việc nhận diện anomaly không cần chạy mã; có thể **lập bảng trạng thái và mô phỏng từng bước**.

Nhưng để kết luận một DB cụ thể có cho phép lịch ấy hay không, cần biết **isolation và cơ chế lock/MVCC/validation**, rồi kiểm thử đúng trên DB đó.

### 16.11. Review migration và DDL

Các DBMS khác nhau về **transactional DDL**. Có nơi nhiều câu DDL tham gia transaction như DML, có nơi một số lệnh tạo implicit commit hoặc không rollback theo mong đợi.

Vì vậy không viết:

~~~text
BEGIN
ALTER TABLE ...
UPDATE millions of rows
ROLLBACK chắc chắn quay lại schema cũ trên mọi DB
~~~

rồi coi đó là nguyên lý SQL chung. Khi migrate production cần:

- Kiểm tra DDL contract từng loại lệnh/DBMS.
- Đánh giá locks và thời gian triển khai.
- Có backup/rollback plan được thử nghiệm.
- Ưu tiên migration tương thích ngược và triển khai từng bước khi cần.
- Quan sát replication lag và storage space.

### 16.12. Connection pool và transaction boundary

Một nguy cơ phổ biến: code lấy connection từ pool, `BEGIN`, thực hiện một số queries rồi quên rollback khi exception. Nếu pool trả connection đang ở **transaction mở** cho request tiếp theo, hành vi có thể sai, giữ locks và gây dữ liệu bất ngờ.

Pool/driver cần **reset session/rollback khi trả connection**, và code nên dùng context manager hoặc `try/except/finally` phù hợp. Đồng thời kiểm tra isolation, timezone, session variables và temporary objects có bị **rò trạng thái** giữa requests không.

### 16.13. Logging không thay đổi transaction theo ý muốn

Nếu ghi log ở bên ngoài DB:

~~~text
log("transfer completed")
COMMIT
~~~

thì có thể log nói “completed” nhưng commit thất bại. Nếu:

~~~text
COMMIT
log("transfer completed")
~~~

thì commit có thể thành công nhưng process chết trước khi ghi log. Đây không nhất thiết là lỗi không thể sửa; điều quan trọng là **log có tính chất quan sát, không phải nguồn chân lý duy nhất** cho trạng thái giao dịch.

Một event cần dùng để cập nhật downstream nên được lưu qua **transactional outbox**, không chỉ dựa vào một câu log không bền được in sau commit.

### 16.14. Khi nào một transaction đơn giản là đủ?

Không phải bài toán nào cũng cần saga hoặc 2PC. Nếu chỉ thêm một hàng `notes` với primary key và ràng buộc đơn giản, một statement `INSERT` trong transaction implicit/autocommit đúng có thể đủ.

Chỉ tăng độ phức tạp khi có:

- Nhiều thay đổi phải commit cùng nhau.
- Invariants chịu ảnh hưởng concurrency.
- Side effects ở nhiều tài nguyên.
- Yêu cầu recovery qua crash hoặc replica.
- Deadline, audit và trách nhiệm nghiệp vụ rõ ràng.

Tư duy nền tảng là **bắt đầu từ invariant/fault model**, rồi chọn công cụ nhỏ nhất có thể chứng minh đúng, chứ không bắt đầu từ tên công nghệ phức tạp nhất.

## 17. Bài tập có hướng dẫn và lời giải

### Bài 1 — Một chuyển tiền bị cắt đôi

**Đề:** A có 900.000 đồng, B có 100.000 đồng. Một chương trình trừ A 200.000 rồi crash trước khi cộng B, hai UPDATE đã được chạy ở chế độ autocommit riêng biệt. Tổng số dư sau đó có thể là bao nhiêu?

**Giải:** nếu UPDATE đầu đã commit còn UPDATE thứ hai chưa thực thi, A = 700.000, B = 100.000, tổng chỉ còn **800.000 đồng**, giảm 200.000 so với ban đầu 1.000.000. Hai statement riêng lẻ không tạo một **transaction nguyên tử**. Cần bao hai thay đổi vào cùng transaction, kiểm tra cả hai thành công, rồi mới commit.

### Bài 2 — Phân loại A/C/I/D

**Đề:** Ghép từng mô tả với một chữ ACID:

1. Một giao dịch cập nhật nhiều bảng không được commit một nửa.
2. Dữ liệu đã commit sống qua DB process crash theo hợp đồng.
3. Hai transaction đồng thời không được tạo lịch vi phạm mức isolation đã chọn.
4. Giá trị balance không âm theo constraint.

**Đáp án:** (1) **A — atomicity**; (2) **D — durability**; (3) **I — isolation**; (4) **C — consistency**. Trong (4), ứng dụng và DB phải **định nghĩa/enforce đúng constraint**; ACID không tự suy “không âm” từ cột tên `balance`.

### Bài 3 — Constraint không tự tạo conservation

**Đề:** Bảng có `CHECK(balance >= 0)`. Hai câu `UPDATE accounts SET balance=balance+100` chạy cho A và B, rồi commit. DB có chắc ngăn việc tạo thêm 200 đơn vị tiền không?

**Đáp án:** không. Các balances vẫn không âm. Constraint đó chỉ bảo vệ **một invariant cục bộ**, không bảo vệ \(\sum balance\) của toàn hệ. Cần transaction algorithm/ledger/constraints bổ sung để bảo đảm tính bảo toàn.

### Bài 4 — Khi nào rollback không dọn mọi tác dụng phụ?

**Đề:** Trong transaction DB, ứng dụng cập nhật bảng order, gửi email, rồi phát hiện lỗi và ROLLBACK SQL. Người dùng đã nhận email chưa? Có thể khẳng định không?

**Đáp án:** không thể khẳng định email chưa gửi. Nếu mail provider đã chấp nhận và gửi, SQL ROLLBACK **không có quyền đảo tác dụng ở provider**. Giải pháp có thể là **outbox sau commit và consumer có idempotency**, không gọi email trực tiếp ở giữa transaction rồi coi nó atomic.

### Bài 5 — Dirty read

**Đề:** T1 ghi A=50 nhưng chưa commit. T2 đọc A=50 rồi T1 rollback. Hiện tượng là gì?

**Đáp án:** **dirty read**, vì T2 dùng trạng thái chưa commit của T1. Với mức isolation không cho dirty read, T2 phải quan sát một trạng thái đã commit theo contract thay vì giá trị 50 chưa commit.

### Bài 6 — Non-repeatable read

**Đề:** T1 đọc A=10. T2 cập nhật A=20 và commit. T1 đọc A lần nữa thấy 20. Đây có phải dirty read không?

**Đáp án:** không. T2 đã commit trước lần đọc thứ hai. Đây là **non-repeatable read**: cùng một hàng có giá trị khác giữa hai lần đọc trong T1. Nó có thể được phép ở `READ COMMITTED` tùy DB.

### Bài 7 — Phantom

**Đề:** T1 đếm hàng `status='open'` được 7; T2 thêm một hàng `status='open'` rồi commit; T1 đếm lại được 8. Hiện tượng gì?

**Đáp án:** **phantom read** theo phân loại truyền thống, vì tập hàng thỏa điều kiện thay đổi. Cần xét predicate/range/snapshot semantics của DB để biết isolation level nào ngăn lịch này.

### Bài 8 — Lost update

**Đề:** Counter ban đầu 10. T1 và T2 cùng đọc 10, mỗi bên tính 11 rồi ghi 11. Kết quả 11. Giá trị mong muốn và cách sửa cho phép tăng đơn giản?

**Đáp án:** mong muốn là **12**. Đây là mô hình lost update. Với một DB hỗ trợ transaction update đúng, có thể dùng:

~~~sql
UPDATE counters
SET value = value + 1
WHERE id = 'counter-1';
~~~

và kiểm tra affected rows. Đối với thao tác phụ thuộc dữ liệu phức tạp, còn cần version checks/locking/serializable phù hợp.

### Bài 9 — Write skew và lịch hai bác sĩ

**Đề:** Hai bác sĩ A/B đều đang trực. T1 đọc cả hai rồi cho A nghỉ; T2 đọc cả hai rồi cho B nghỉ. Hai transaction ghi vào hai hàng khác nhau và đều commit trên một isolation cho phép write skew. Invariant nào bị vi phạm?

**Đáp án:** \(\mathrm{oncall}(A)+\mathrm{oncall}(B)\ge1\). Sau commit tổng = 0. Để sửa, có thể dùng **serializable và retry khi conflict**, locking/guard row chung hoặc cấu trúc dữ liệu enforce invariant ở một điểm.

### Bài 10 — Snapshot isolation có bằng serializable không?

**Đề:** Một transaction luôn thấy cùng snapshot và không đọc dữ liệu chưa commit. Có đủ chứng minh mọi lịch thực thi tương đương tuần tự không?

**Đáp án:** **không**. Snapshot isolation có thể cho phép **write skew** dù đọc snapshot nhất quán. Cần kiểm tra full isolation contract, đặc biệt các invariant liên nhiều hàng.

### Bài 11 — SERIALIZABLE và retry

**Đề:** PostgreSQL báo serialization failure cho transaction chứa năm statement. Nên retry đúng câu statement cuối hay **toàn transaction**?

**Đáp án:** thường cần **rollback và retry toàn transaction**, bao gồm đọc lại những dữ liệu và tính toán quyết định. Retry phải có **giới hạn/backoff**, giữ request ID ổn định và tránh lặp các side effects bên ngoài transaction.

### Bài 12 — Conditional update bán vé cuối

**Đề:** Kho có một chỗ cuối. Hai requests đồng thời muốn mua. Viết một statement giảm `quantity` chỉ nếu còn chỗ, và nêu cách biết bên nào thành công.

**Đáp án:**

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE item_id = :item_id
  AND quantity >= 1;
~~~

Kiểm tra affected rows: **1** nghĩa request đã sửa hàng, **0** nghĩa không còn chỗ hoặc item không tồn tại. Statement phải ở transaction phù hợp với thao tác ghi booking/order, không chỉ return success sau khi SQL chạy mà chưa xét commit.

### Bài 13 — Unique ID và race

**Đề:** Hai requests cùng thực hiện `SELECT COUNT(*) WHERE transfer_id='T1'`, đều nhận 0 rồi INSERT bản ghi `T1`. Việc SELECT trước đã giải quyết race chưa?

**Đáp án:** chưa. Hai reads có thể cùng thấy 0. **Unique constraint/PRIMARY KEY** trên transfer ID ở DB bảo đảm không có hai hàng cùng khóa được commit; code cần xử lý conflict và đối chiếu payload cũ, không tạo ID mới rồi xử lý lại chuyển khoản.

### Bài 14 — Tính bất biến tổng số dư

**Đề:** A = 500, B = 300, C = 200. T1 chuyển 100 A→B; T2 chuyển 50 B→C. Giả sử cả hai commit đúng, không phí và không có hoạt động khác. Tính số dư và tổng cuối.

**Giải:** sau T1: A=400, B=400, C=200. Sau T2: A=400, B=350, C=250. Tổng:

\[
400+350+250=1000
=500+300+200.
\]

Hai transaction không nhất thiết hoàn thành **theo thứ tự ấy** trong thực tế; với những điều kiện cụ thể đã cho, các transfers cùng bảo toàn tổng. Nếu có số dư không đủ hoặc hoạt động ngoài mô hình, cần xét commit/rollback tương ứng.

### Bài 15 — Mã SQLite rollback khi đích thiếu

**Đề:** Trong hàm chuyển tiền SQLite của mục 10, debit A đã sửa đúng một hàng nhưng credit B sửa **0 hàng**. Nếu code ném exception và gọi rollback, điều gì phải xảy ra?

**Đáp án:** thay đổi debit chưa commit của transaction phải bị hủy, không có `transfer_id` mới được commit từ transaction ấy. Không được đặt câu `COMMIT` trong `finally` vô điều kiện vì có thể công nhận giao dịch sai.

### Bài 16 — `BEGIN IMMEDIATE` của SQLite

**Đề:** Có nên dùng `SELECT ... FOR UPDATE` để làm đúng nguyên mẫu locking PostgreSQL trong SQLite không?

**Đáp án:** không. SQLite **không hỗ trợ cú pháp FOR UPDATE ấy**. Nó có cơ chế transaction và quản lý writers riêng; `BEGIN IMMEDIATE` có ý nghĩa chủ động bắt đầu write transaction theo contract SQLite. Cần kiểm tra behavior/locking mode của SQLite, không giả định row locks giống PostgreSQL.

### Bài 17 — Durability và mất điện

**Đề:** Một ứng dụng Python ghi file rồi gọi `stream.flush()` và nhận success. Có đủ bảo đảm bytes đã bền qua mất điện trên mọi hệ thống không?

**Đáp án:** không. Flush của user-space stream không tự đồng nghĩa fsync/durable storage. Cần đánh giá **filesystem, OS, fsync/storage barriers, thiết bị và fault model**. Với DB, durability contract còn phụ thuộc journal/WAL, commit mode và cấu hình.

### Bài 18 — Tại sao WAL không thay backup?

**Đề:** Một DBA khẳng định “WAL ghi lại mọi giao dịch nên không cần backup khi một operator xóa nhầm bảng và commit”. Đúng không?

**Đáp án:** không. WAL giúp recovery/replication và các cơ chế log cụ thể, nhưng **một lệnh DELETE đã commit hợp lệ** có thể được hệ thống duy trì nhất quán. Muốn trở lại trước thời điểm xóa cần backup/point-in-time recovery phù hợp và đã thử restore. Không có snapshot/log history giữ đủ lâu thì có thể không lấy lại được trạng thái cũ.

### Bài 19 — RPO/RTO

**Đề:** Một dịch vụ chấp nhận mất tối đa 10 phút dữ liệu và phải phục hồi trong 2 giờ. Xác định RPO và RTO.

**Đáp án:** **RPO = 10 phút**, **RTO = 2 giờ**, theo fault model/scope đã đặt. Điều này không có nghĩa cứ sao lưu mỗi 10 phút thì **chắc** đáp ứng RTO: còn phụ thuộc thời gian restore, kích thước dữ liệu, kiểm tra consistency, DNS/traffic cutover và vận hành.

### Bài 20 — Primary/replica và read-your-writes

**Đề:** Client ghi đơn hàng vào primary, nhận commit success, rồi đọc từ asynchronous replica vẫn không thấy đơn. Có đủ dữ kiện kết luận primary vi phạm ACID không?

**Đáp án:** không. Replica có thể **chưa áp dụng** commit. Đây là vấn đề **replication lag/consistency của đường đọc**. Nếu API hứa read-your-writes, cần route về primary hoặc chờ replica đạt mốc tương ứng, không chỉ mong nó “nhanh lên”.

### Bài 21 — Commit kết quả không chắc chắn

**Đề:** Client gửi `COMMIT` rồi mất kết nối trước response. Nên coi transaction đã rollback và tạo transfer mới với UUID mới không?

**Đáp án:** **không**. Kết quả **unknown**: DB có thể đã commit. Client nên giữ **cùng stable transfer ID**, tra durable state/status hoặc gửi lại qua API idempotent đúng contract; tránh chuyển hai lần.

### Bài 22 — 2PC coordinator chết

**Đề:** Trong 2PC, DB X đã prepared và vote YES, nhưng coordinator bị network partition trước quyết định. X có thể tùy tiện abort ngay mà vẫn chắc chắn atomic với DB Y không?

**Đáp án:** không trong mô hình 2PC cổ điển. Nếu X tự abort trong khi coordinator đã quyết định commit và Y commit, atomicity bị phá. Có thể phải **chờ phục hồi/quyết định đáng tin**, dẫn tới prepared transaction blocking và locks.

### Bài 23 — Saga và bù trừ

**Đề:** Dịch vụ đặt khách sạn commit giữ phòng thành công, đặt vé máy bay thất bại, nên gọi API hủy giữ phòng. Có nên nói toàn bộ giao dịch đã “rollback nguyên tử” không?

**Đáp án:** không. Đây là **saga compensation**: giữ phòng đã là một hành động tại dịch vụ khác; hủy là một hành động mới có thể thất bại/chậm. Cần durable state, retry/idempotency và quan sát trạng thái **đang bù trừ**.

### Bài 24 — Dual write và outbox

**Đề:** Service commit order vào DB rồi crash trước khi publish event. Đề xuất thay đổi nhỏ nhất để không mất “ý định phát sự kiện” vì crash ở khoảng này.

**Đáp án:** insert **order và outbox event trong cùng local transaction**; dispatcher gửi event sau commit. Worker cần retry publish theo event ID; consumer cần **dedupe/idempotency** vì crash sau broker ACK nhưng trước khi đánh dấu outbox có thể gây duplicate.

### Bài 25 — ACK broker trước DB commit

**Đề:** Consumer nhận event, gửi ACK cho broker rồi mới ghi DB. Consumer crash trước commit. Vì sao cách này nguy hiểm?

**Đáp án:** broker có thể coi message đã xử lý và **không redeliver** theo delivery contract, dù DB chưa có kết quả. Với at-least-once processing, thường commit state/dedupe event ID trong DB trước, **sau đó ACK**; phải chấp nhận khả năng nhận trùng nếu ACK không thành công sau commit.

### Bài 26 — Retry serialization vs unknown outcome

**Đề:** Hai lỗi: (A) DB báo transaction abort vì serialization conflict; (B) kết nối mất khi đang commit. Chọn chiến lược cho từng trường hợp.

**Đáp án:** (A) **retry toàn transaction** với dữ liệu mới, bounded backoff và ID logic ổn định. (B) **kiểm tra trạng thái bằng ID/deduplication** trước khi quyết định xử lý thêm, vì kết quả có thể đã commit. Không xử lý hai trường hợp bằng cùng vòng lặp tạo UUID mới.

### Bài 27 — Transaction dài và lock

**Đề:** Transaction giữ lock tài khoản A rồi gọi một HTTP service mất 8 giây. Nếu 100 requests khác cũng cần sửa A, điều gì có thể xảy ra?

**Đáp án:** các requests có thể chờ lock, timeout hoặc tạo queue, làm tail latency/throughput xấu đi. Nên cân nhắc **gọi dịch vụ ngoài transaction**, rồi revalidate điều kiện trong transaction ngắn; hoặc dùng workflow khác khi yêu cầu tính nguyên tử xuyên dịch vụ.

### Bài 28 — Chọn giải pháp tổng thể

**Đề:** Một đơn hàng cần: (i) trừ inventory trong DB, (ii) tạo order trong cùng DB, (iii) thông báo cho dịch vụ vận chuyển qua broker, (iv) thu tiền qua API nhà cung cấp thanh toán. Hãy đề xuất ranh giới bảo đảm.

**Gợi ý lời giải:**

1. Dùng **local transaction** cho (i), (ii), constraint và **outbox event** nếu nghiệp vụ cho phép.
2. Cập nhật inventory bằng **conditional UPDATE** và kiểm tra affected rows.
3. Sử dụng order/request ID bền, unique constraint và lưu kết quả để chống duplicate.
4. Outbox dispatcher phát event tới broker; consumer có deduplication vì delivery có thể trùng.
5. Payment provider được gọi theo **workflow/saga**, dùng idempotency key provider nếu hỗ trợ.
6. Khi payment thất bại, có **compensation** hoặc trạng thái order/inventory reservation theo thiết kế.
7. Khi network timeout tại payment, **tra payment intent/result bằng ID**, không tự charge lại.
8. Có deadline, lease/TTL cho reservation, audit, reconciliation và metrics.
9. Không gọi toàn bộ quy trình là **một ACID transaction toàn cầu** nếu không có distributed transaction thực sự được các bên hỗ trợ.
10. Kiểm thử crash ở các ranh giới **commit/publish/payment/ACK** và xác nhận invariant.

### 17.1. Bài tự kiểm tra nhanh

**1. `COMMIT` thành công có nói email đã gửi?**  
Không, trừ khi có một cơ chế riêng chứng minh email là một phần đã được hoàn tất theo contract.

**2. `ROLLBACK` có làm một HTTP POST đã được xử lý biến mất không?**  
Không. Cần idempotency hoặc bù trừ ở dịch vụ nhận.

**3. Snapshot đọc nhất quán có chứng minh serializable?**  
Không; write skew có thể vẫn xảy ra.

**4. Một transaction có thể fail ở SERIALIZABLE dù SQL đúng không?**  
Có; DB có thể abort để giữ kết quả serializable, ứng dụng retry toàn transaction.

**5. Có nên coi mất kết nối khi COMMIT là rollback?**  
Không, kết quả có thể không chắc chắn.

**6. Primary durable có đồng nghĩa replica đã thấy commit ngay?**  
Không, tùy replication contract.

**7. WAL có xóa tác hại của DELETE đã commit?**  
Không tự động, cần backup/PITR nếu muốn khôi phục trạng thái trước đó.

**8. 2PC có miễn phí về availability không?**  
Không, prepared participants có thể bị block nếu thiếu quyết định cuối.

**9. Outbox có đảm bảo chỉ publish đúng một lần không?**  
Không tự động; có thể duplicate, cần consumer idempotency.

**10. Một unique constraint có tự xác minh payload trùng là giống nhau không?**  
Không, code phải so tham số và định nghĩa ý nghĩa của ID.

**11. `fsync` và `flush` của Python stream có như nhau không?**  
Không; chúng tác động tới các tầng khác và có contract khác.

**12. Một transaction dài có thể làm tốn tài nguyên dù chưa ghi gì không?**  
Có thể giữ snapshot, connection, locks hoặc cản garbage collection tùy DB.

## 18. Tổng kết: thiết kế giao dịch từ ranh giới bảo đảm

### 18.1. Mười kết luận cốt lõi

**Một — Transaction là một ranh giới logic.** Các lệnh nằm trong một local transaction có thể được commit hoặc abort cùng nhau theo contract của DB, nhưng không kéo theo những thao tác ở service ngoài DB.

**Hai — Atomicity không phải “không có tác dụng phụ nào từng xảy ra”.** Nó bảo vệ **kết quả transaction** trong phạm vi DB, không tự thu hồi email, HTTP POST hoặc tài nguyên cloud đã được tạo.

**Ba — Consistency cần một invariant được phát biểu và enforce.** DB bảo vệ những constraint cụ thể; application phải mã hóa đúng quy tắc tiền, quyền, trạng thái và tính toán.

**Bốn — Isolation liên quan mọi lịch chạy đồng thời.** `READ COMMITTED`, `REPEATABLE READ`, snapshot isolation và `SERIALIZABLE` có nghĩa/implementation khác nhau; write skew có thể xảy ra dù mỗi transaction đọc một snapshot nhất quán.

**Năm — Serializable không loại bỏ lỗi và retry.** Một DB có thể abort một transaction để giữ serializability; ứng dụng phải retry **toàn logic**, có giới hạn và idempotency.

**Sáu — Durability có fault model và cấu hình.** WAL, flush, fsync, storage và replication quyết định những commit nào sống qua loại crash nào. “Đã commit” không tự đồng nghĩa chịu được mọi thảm họa.

**Bảy — Backup/restore khác crash recovery.** DB có thể khởi động lại nhất quán nhưng vẫn cần khôi phục sau xóa nhầm, hỏng storage hoặc lỗi nghiệp vụ. RPO/RTO phải được kiểm thử.

**Tám — Cross-service atomicity phải được thiết kế.** 2PC chỉ áp dụng khi participants hỗ trợ protocol; saga có trạng thái trung gian và bước bù trừ; outbox ghi bền **ý định phát sự kiện** chứ không tự publish exactly once.

**Chín — Timeout không chứng minh transaction thất bại.** Nếu client mất response khi commit, cần **stable ID và tra cứu trạng thái**; retry bằng ID mới có thể tạo tác dụng kép.

**Mười — Tối ưu transaction không được đổi bài toán.** Giảm lock hold time, dùng conditional updates, index/queue phù hợp và benchmark trên cùng isolation/durability, không bỏ constraints hoặc tắt durability rồi so hiệu năng như các hệ tương đương.

### 18.2. Bảng chọn công cụ theo ranh giới

| Bài toán | Điểm bắt đầu có thể phù hợp | Điều cần xác minh |
| --- | --- | --- |
| Một thao tác DML độc lập | Statement transaction/autocommit | Constraint, affected rows, commit |
| Nhiều bảng trong cùng DB | Local transaction + rollback | Atomicity, isolation, DDL semantics |
| Trừ số lượng hàng cuối | Conditional UPDATE + affected rows | Conflict/lock và order insert cùng transaction |
| Một invariant liên nhiều hàng | Serializable, guard locks hoặc redesign | Write skew, phantom, retry |
| Chuyển tiền có retry qua HTTP | Transaction + stable transfer ID | Unique ID, payload check, unknown commit |
| DB và message broker | Transactional outbox + idempotent consumer | Duplicate publish, lag, retention |
| Nhiều DB hỗ trợ prepare | 2PC hoặc distributed DB transaction | Blocking/recovery, participants, coordinator |
| Nhiều external APIs không prepare | Saga/TCC/workflow | Intermediate state, compensation, lease, retry |
| Commit cần sống qua mất điện | Durability mode + storage contract | WAL/fsync/barriers, config, fault model |
| Dữ liệu cần phục hồi sau mất vùng | Replication + backup/PITR | RPO/RTO và restore drill |
| Đọc ngay sau ghi trên replica | Routing/consistency token/chờ replica | Read-your-writes theo hệ thống |
| Giao dịch chậm dưới tải | Profiling lock, WAL, query, pool | Throughput, P99, abort rate, queueing |

### 18.3. Checklist trước khi tuyên bố một nghiệp vụ “đảm bảo ACID”

1. **Định nghĩa invariant** và tiền/hậu điều kiện bằng lời hoặc công thức.
2. **Xác định phạm vi transaction**: DB, engine, bảng, shard và các participants.
3. **Kiểm tra schema constraints** và affected rows cho mỗi câu DML.
4. **Chọn isolation level** theo invariant, không chỉ theo tốc độ.
5. **Xử lý concurrency** với conditional updates, versioning/locks/serializable.
6. **Giữ transaction ngắn** và tránh chờ network không cần thiết khi giữ locks.
7. **Định nghĩa commit/rollback** trong mọi nhánh lỗi; không để transaction rò trong pool.
8. **Kiểm tra durability mode** cùng WAL/fsync/storage/replication contract.
9. **Thiết kế kết quả không chắc chắn** khi mất kết nối tại COMMIT.
10. **Có stable request ID và idempotency** cho thao tác có side effect.
11. **Không đưa external APIs vào ACID một cách tưởng tượng**; dùng outbox/saga/2PC khi phù hợp.
12. **Thiết kế crash recovery** cho các bước đã commit ở hệ thống khác.
13. **Có backup/restore và RPO/RTO** cho những sự cố local durability không giải quyết.
14. **Kiểm thử đồng thời và fault injection** trên môi trường riêng, gồm các khoảng trước/sau commit và ACK.
15. **Đo throughput, tail latency, lock waits, retries và outbox lag** theo đúng workload.
16. **Công bố giới hạn bảo đảm** theo phiên bản/configuration của DB và các hệ thống liên quan.

### 18.4. Kết luận

**Giao dịch và ACID** là nền tảng để chương trình thay đổi dữ liệu một cách có thể suy luận: **atomicity** gom những thay đổi trong một ranh giới commit/abort; **consistency** gắn trạng thái hợp lệ với các bất biến; **isolation** kiểm soát tương tác của những giao dịch chạy đồng thời; **durability** bảo vệ những commit đã được công nhận trước một tập sự cố được xác định.

Nhưng các chữ ACID không tự trả lời **tất cả câu hỏi của hệ thống thật**. Một transaction đúng trên primary DB không đảm bảo replica đã bắt kịp, email đã gửi, broker không nhận event trùng, bên cung cấp thanh toán đã hoàn tất đúng một lần hay dữ liệu sống sót khi toàn bộ storage bị phá hủy. Mỗi thứ có **ranh giới API, giao thức, thời gian và fault model** riêng.

Trong thực hành, hãy bắt đầu bằng **bất biến và điều kiện thành công có thể kiểm tra**; chọn transaction/isolation và constraints đủ mạnh; dùng log/storage contract để phục hồi; dùng **stable ID, transactional outbox, idempotency, saga hoặc distributed commit** khi phải đi qua nhiều hệ; rồi kiểm thử những trường hợp crash, race và mất phản hồi. Tư duy này kết nối **dữ liệu bền vững** với **logic, thuật toán, đồng thời, hệ điều hành, mạng, cơ sở dữ liệu và thiết kế phần mềm chịu lỗi**, giúp tạo hệ thống không chỉ chạy nhanh mà còn **giữ đúng kết quả khi mọi thứ không diễn ra theo thứ tự mong đợi**.
