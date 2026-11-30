# Khóa, MVCC và góc nhìn dữ liệu theo phiên bản

## 1. Vì sao cơ sở dữ liệu cần kiểm soát đồng thời?

Một hệ quản trị dữ liệu thường phục vụ nhiều giao dịch cùng lúc. Một giao dịch có thể đọc số dư tài khoản, giao dịch khác cập nhật số dư; một giao dịch đang sửa đơn hàng trong khi giao dịch khác tính tổng tồn kho. Nếu các thao tác xen kẽ không được kiểm soát, kết quả có thể phụ thuộc vào thứ tự thực thi và làm vi phạm quy tắc nghiệp vụ.

**Kiểm soát đồng thời (concurrency control)** bảo đảm các giao dịch có thể chạy chồng lấp mà dữ liệu vẫn tuân theo những quy tắc nhất quán đã định nghĩa. Hai nhóm cơ chế phổ biến là:

- **Khóa (locking):** giao dịch xin quyền truy cập một tài nguyên. Giao dịch khác phải chờ hoặc bị từ chối nếu yêu cầu xung đột với khóa đang giữ.
- **MVCC (Multi-Version Concurrency Control):** cơ sở dữ liệu giữ nhiều phiên bản của một hàng dữ liệu. Giao dịch đọc phiên bản phù hợp với snapshot của nó, trong khi giao dịch khác có thể tạo phiên bản mới.

Hai cơ chế không loại trừ nhau. Nhiều hệ quản trị kết hợp MVCC cho consistent read với khóa cho thao tác ghi, locking read, DDL hoặc những trường hợp cần bảo vệ một điều kiện nghiệp vụ.

Cần phân biệt ba khái niệm:

- **Giao dịch (transaction):** một đơn vị công việc có ranh giới bắt đầu, commit hoặc rollback.
- **Khóa (lock):** quyền truy cập tạm thời vào dữ liệu hoặc phạm vi dữ liệu nhằm ngăn thao tác xung đột.
- **Snapshot/versioned view:** góc nhìn nhất quán về những phiên bản dữ liệu mà một giao dịch được phép nhìn thấy tại một thời điểm logic.

Bài học này giải thích cách khóa và MVCC phối hợp, các mức cô lập giao dịch, những bất thường khi truy cập đồng thời và cách lựa chọn cơ chế phù hợp.

## 2. Những bất thường khi nhiều giao dịch chạy đồng thời

### 2.1. Lost update

Hai giao dịch cùng đọc một giá trị rồi ghi kết quả dựa trên giá trị cũ. Một cập nhật có thể ghi đè cập nhật còn lại.

Giả sử số dư ban đầu là 1.000:

| Bước | Giao dịch T1 | Giao dịch T2 |
|---|---|---|
| 1 | Đọc 1.000 | |
| 2 | | Đọc 1.000 |
| 3 | Cộng 100, ghi 1.100 | |
| 4 | | Trừ 50, ghi 950 |
| 5 | Commit | Commit |

Kết quả cuối là 950, trong khi nếu hai thao tác được thực hiện tuần tự thì kết quả phải là 1.050. Cập nhật cộng 100 đã bị mất.

Có thể tránh lost update bằng cách dùng câu lệnh cập nhật nguyên tử như `UPDATE account SET balance = balance + 100`, khóa hàng trước khi đọc-sửa-ghi, hoặc dùng optimistic concurrency control với cột version và điều kiện so khớp.

### 2.2. Dirty read

Một giao dịch đọc dữ liệu mà giao dịch khác đã ghi nhưng chưa commit. Nếu giao dịch ghi sau đó rollback, giao dịch đọc đã sử dụng dữ liệu chưa từng trở thành trạng thái đã commit.

Ví dụ: T1 tạm ghi số dư 500; T2 đọc 500 và quyết định cho phép thanh toán; T1 rollback, số dư quay lại 900. T2 đã dựa trên một giá trị không được commit.

### 2.3. Non-repeatable read

Một giao dịch đọc cùng một hàng hai lần nhưng nhận kết quả khác nhau vì giao dịch khác đã commit cập nhật giữa hai lần đọc.

T1 đọc giá sản phẩm là 100. T2 đổi giá thành 120 rồi commit. T1 đọc lại và nhận 120. Nếu nghiệp vụ yêu cầu một góc nhìn ổn định trong toàn giao dịch, đây là vấn đề.

### 2.4. Phantom read

Một giao dịch chạy lại truy vấn theo điều kiện nhưng nhận thêm hoặc mất hàng vì giao dịch khác đã insert, delete hoặc thay đổi hàng khiến nó thỏa điều kiện.

Ví dụ, T1 đếm số đơn hàng có trạng thái `PENDING`. Trong lúc đó T2 thêm một đơn hàng mới thỏa điều kiện. Khi T1 chạy lại truy vấn, số lượng tăng dù các hàng cũ không đổi.

Phantom liên quan tới một **tập hàng theo predicate/range**, không chỉ một hàng đã được đọc trước đó.

### 2.5. Read skew và write skew

- **Read skew:** một giao dịch đọc các phần dữ liệu liên quan ở những thời điểm logic khác nhau và nhận một tổ hợp không nhất quán. Ví dụ, đọc số dư tài khoản A trước khi chuyển tiền và tài khoản B sau khi chuyển tiền.
- **Write skew:** hai giao dịch đọc cùng một snapshot thỏa một quy tắc nghiệp vụ, sau đó cập nhật các hàng khác nhau. Mỗi giao dịch riêng lẻ không thấy xung đột ghi, nhưng kết quả kết hợp lại vi phạm quy tắc.

Write skew đặc biệt quan trọng khi dùng snapshot isolation: các giao dịch có thể ghi những hàng khác nhau mà vẫn phá vỡ một invariant phụ thuộc nhiều hàng.

## 3. Khóa là gì?

### 3.1. Mục tiêu của khóa

Khóa là cơ chế phối hợp giữa các giao dịch khi chúng truy cập cùng dữ liệu hoặc phạm vi dữ liệu. Nếu hai yêu cầu tương thích, chúng có thể cùng tồn tại. Nếu xung đột, một giao dịch phải chờ, bị hủy hoặc nhận lỗi theo chính sách của hệ quản trị.

Khóa có thể được áp dụng ở nhiều cấp:

- **Row lock:** khóa một hàng.
- **Page lock:** khóa một trang chứa nhiều hàng.
- **Table lock:** khóa cả bảng.
- **Range/predicate lock:** bảo vệ một khoảng khóa hoặc tập hàng được xác định bằng điều kiện.
- **Metadata/schema lock:** bảo vệ cấu trúc bảng hoặc metadata trong lúc DDL chạy.

Không phải mọi hệ quản trị đều triển khai mọi loại khóa giống nhau. Tên gọi và phạm vi khóa phụ thuộc engine.

### 3.2. Shared lock và exclusive lock

Hai chế độ khái niệm cơ bản:

- **Shared lock (S):** cho phép nhiều giao dịch cùng đọc theo giao thức khóa.
- **Exclusive lock (X):** dành quyền ghi độc quyền; thường xung đột với cả S và X khác trên cùng tài nguyên.

Ma trận tương thích đơn giản:

| Khóa đang giữ | Yêu cầu S | Yêu cầu X |
|---|---:|---:|
| Không có khóa | Cho phép | Cho phép |
| S | Cho phép | Chờ/xung đột |
| X | Chờ/xung đột | Chờ/xung đột |

Một số hệ quản trị có thêm update lock, key-share lock hoặc các mode khác. Bảng trên chỉ mô tả mô hình S/X cơ bản.

### 3.3. Intention lock

Khi hệ quản trị hỗ trợ khóa nhiều cấp, một giao dịch có thể khóa một số hàng nhưng hệ thống vẫn cần biết rằng bên dưới một bảng đang có khóa chi tiết. **Intention lock** biểu thị ý định lấy khóa ở cấp thấp hơn.

Các mode thường được mô tả gồm:

- **IS (Intention Shared):** có ý định lấy khóa đọc ở cấp thấp hơn.
- **IX (Intention Exclusive):** có ý định lấy khóa ghi ở cấp thấp hơn.
- **SIX (Shared with Intention Exclusive):** khóa đọc ở cấp hiện tại và có ý định lấy khóa ghi ở cấp thấp hơn.

Intention lock giúp hệ quản trị kiểm tra xung đột giữa khóa cấp bảng và khóa cấp hàng mà không cần duyệt mọi hàng.

### 3.4. Khóa đọc và khóa ghi trong thực tế

Một truy vấn đọc thông thường có thể không cần giữ shared lock lâu nếu engine dùng MVCC. Ngược lại, `SELECT ... FOR UPDATE` thường yêu cầu khóa hàng để bảo vệ thao tác đọc-sửa-ghi.

Một câu `UPDATE` thường phải lấy khóa phù hợp trên các hàng bị sửa. Nếu giao dịch khác đang giữ khóa xung đột, câu lệnh có thể chờ. Thời gian chờ, timeout và lỗi deadlock được xử lý theo cấu hình của hệ quản trị.

## 4. Phạm vi và độ hạt của khóa

### 4.1. Fine-grained và coarse-grained lock

**Fine-grained locking** khóa phạm vi nhỏ như từng hàng. Nhiều giao dịch có thể làm việc trên các hàng khác nhau đồng thời.

**Coarse-grained locking** khóa phạm vi lớn như trang hoặc bảng. Cách này có thể giảm chi phí quản lý hàng nghìn khóa nhỏ, nhưng cũng làm nhiều giao dịch không liên quan phải chờ nhau.

| Độ hạt | Ưu điểm | Đánh đổi |
|---|---|---|
| Hàng | Mức đồng thời cao khi giao dịch chạm các hàng khác nhau | Quản lý nhiều lock entry, overhead lớn |
| Trang | Cân bằng giữa số lượng khóa và phạm vi xung đột | Các hàng khác nhau trên cùng trang có thể chặn nhau |
| Bảng | Dễ quản lý, phù hợp thao tác phạm vi lớn | Giảm concurrency mạnh |
| Predicate/range | Bảo vệ điều kiện truy vấn hoặc khoảng khóa | Có thể khóa nhiều hàng/khoảng không trực tiếp được sửa |

### 4.2. Lock escalation

Một số hệ quản trị có thể nâng nhiều khóa nhỏ thành khóa lớn hơn khi số lượng khóa tăng hoặc bộ nhớ quản lý khóa chịu áp lực. Quá trình này gọi là **lock escalation**.

Ví dụ, hàng nghìn row lock có thể được thay bằng table lock. Điều này giảm overhead quản lý nhưng có thể làm các giao dịch khác bị chặn nhiều hơn.

Lock escalation là hành vi phụ thuộc engine và cấu hình; không nên giả định mọi database đều tự động thực hiện.

### 4.3. Predicate lock, gap lock và next-key lock

Một truy vấn range cần bảo vệ tập hàng thỏa điều kiện, kể cả hàng chưa tồn tại. Có nhiều cách triển khai:

- **Predicate lock:** khóa logic một predicate hoặc phạm vi kết quả.
- **Gap lock:** khóa khoảng trống giữa các key trong index để ngăn insert vào khoảng đó.
- **Next-key lock:** kết hợp khóa một record với khoảng đứng trước record trong một số engine.

Các cơ chế này giúp ngăn một số phantom hoặc xung đột range, nhưng có thể làm insert/update ở vùng lân cận phải chờ. Hành vi cụ thể phụ thuộc isolation level, index và engine.

## 5. Two-Phase Locking (2PL)

### 5.1. Hai giai đoạn

Two-Phase Locking là giao thức kiểm soát đồng thời trong đó một giao dịch có hai giai đoạn:

1. **Growing phase:** giao dịch lấy thêm khóa, không giải phóng khóa đã lấy.
2. **Shrinking phase:** giao dịch giải phóng khóa và không lấy khóa mới.

Quy tắc này giúp bảo đảm conflict serializability trong mô hình áp dụng 2PL.

### 5.2. Strict 2PL

Trong **Strict 2PL**, khóa ghi (và trong biến thể rigorous 2PL, mọi khóa) được giữ tới khi transaction commit hoặc rollback. Việc giữ khóa lâu hơn làm giảm concurrency nhưng đơn giản hóa xử lý dữ liệu chưa commit và ngăn một số cascading abort.

Nhiều hệ quản trị quan hệ dùng các biến thể locking protocol phù hợp với engine của mình. Không nên suy luận rằng mọi truy vấn đều thực hiện đúng một dạng 2PL thuần túy; MVCC và các cơ chế khác có thể cùng tham gia.

### 5.3. Ví dụ khóa hàng tường minh

Câu lệnh sau minh họa cách đọc một hàng để cập nhật trong cùng transaction:

~~~sql
BEGIN;

SELECT balance
FROM account
WHERE account_id = 42
FOR UPDATE;

UPDATE account
SET balance = balance - 100
WHERE account_id = 42;

COMMIT;
~~~

`FOR UPDATE` thường yêu cầu khóa các hàng phù hợp để giao dịch khác không thể cập nhật chúng theo cách xung đột trước khi transaction kết thúc. Cú pháp và semantics chính xác có thể khác giữa hệ quản trị.

Không nên giữ transaction mở trong lúc chờ người dùng nhập dữ liệu hoặc thực hiện một cuộc gọi mạng chậm. Thời gian giữ khóa dài làm tăng lock wait và nguy cơ deadlock.

## 6. Deadlock và cách xử lý

### 6.1. Deadlock là gì?

Deadlock xảy ra khi các giao dịch chờ lẫn nhau theo một chu trình, khiến không giao dịch nào có thể tiếp tục nếu không có can thiệp.

Ví dụ:

| Thời điểm | T1 | T2 |
|---|---|---|
| 1 | Khóa hàng A | |
| 2 | | Khóa hàng B |
| 3 | Yêu cầu khóa B, phải chờ T2 | |
| 4 | | Yêu cầu khóa A, phải chờ T1 |

T1 giữ A và chờ B; T2 giữ B và chờ A. Hai giao dịch tạo thành chu trình chờ.

### 6.2. Wait-for graph

Hệ quản trị có thể biểu diễn quan hệ chờ bằng **wait-for graph**:

- Mỗi node là một transaction.
- Cạnh T1 → T2 nghĩa là T1 đang chờ tài nguyên do T2 giữ.
- Một chu trình trong graph cho thấy deadlock trong mô hình khóa tương ứng.

Ví dụ:

    T1 ---- waits for ----> T2
     ^                       |
     |                       |
     +------ waits for ------+

Khi phát hiện deadlock, database thường chọn một transaction làm victim, rollback nó để giải phóng khóa và cho transaction còn lại tiếp tục. Việc chọn victim tùy engine và chi phí rollback.

### 6.3. Phòng ngừa deadlock

Một số cách giảm nguy cơ:

- Lấy khóa theo cùng một thứ tự toàn hệ thống, ví dụ luôn khóa tài khoản có ID nhỏ trước.
- Giữ transaction ngắn.
- Chỉ khóa các hàng cần thiết.
- Tạo index phù hợp để truy vấn không quét và khóa phạm vi lớn ngoài dự kiến.
- Tránh chờ I/O bên ngoài khi đang giữ khóa.
- Dùng timeout cho lock wait theo chính sách.
- Thiết kế retry có giới hạn cho lỗi deadlock hoặc serialization failure.

Không thể chỉ dựa vào việc “đã có deadlock detector”. Ứng dụng vẫn cần xử lý transaction bị rollback và chạy lại toàn bộ đơn vị công việc nếu thao tác có thể retry an toàn.

### 6.4. Retry đúng cách

Nếu database trả lỗi deadlock, transaction victim đã bị rollback hoặc không thể tiếp tục. Ứng dụng nên:

1. Nhận diện mã lỗi có thể retry.
2. Rollback và giải phóng tài nguyên phía ứng dụng.
3. Chờ ngẫu nhiên một khoảng ngắn (backoff).
4. Mở transaction mới và chạy lại toàn bộ thao tác.
5. Giới hạn số lần retry.
6. Bảo đảm side effect bên ngoài có tính idempotent hoặc được thực hiện sau commit.

Không chỉ chạy lại câu SQL cuối cùng nếu các bước trước đó của transaction đã bị rollback.

## 7. MVCC: nhiều phiên bản của cùng một hàng

### 7.1. Ý tưởng cốt lõi

**Multi-Version Concurrency Control (MVCC)** cho phép cơ sở dữ liệu giữ nhiều phiên bản của một hàng thay vì ghi đè ngay phiên bản cũ theo cách khiến mọi reader phải chờ writer.

Khi một transaction cập nhật hàng, engine tạo hoặc duy trì một phiên bản mới. Giao dịch đọc chọn phiên bản phù hợp với snapshot và quy tắc visibility của nó.

Ví dụ, một hàng có thể có các phiên bản:

| Phiên bản | Giá trị | Bắt đầu có hiệu lực | Kết thúc có hiệu lực |
|---|---|---|---|
| V1 | `balance = 1000` | Trước T1 | Khi T1 commit phiên bản mới |
| V2 | `balance = 900` | Khi T1 commit | Khi T2 commit phiên bản mới |
| V3 | `balance = 950` | Khi T2 commit | Hiện tại |

Transaction có snapshot cũ có thể tiếp tục đọc V1, trong khi transaction bắt đầu sau đó đọc V2 hoặc V3 theo trạng thái commit và visibility.

Bảng chỉ minh họa ý tưởng version interval. Engine thực tế có thể lưu transaction ID, commit sequence, undo record hoặc metadata khác thay vì hai timestamp tường minh.

### 7.2. Snapshot và quy tắc visibility

Một **snapshot/read view** xác định những transaction hoặc phiên bản nào được xem là đã commit và có thể nhìn thấy tại thời điểm logic của snapshot.

Quy tắc visibility thường phải xét:

- Phiên bản được tạo bởi transaction nào.
- Transaction tạo phiên bản đã commit hay chưa.
- Transaction đọc bắt đầu snapshot khi nào.
- Phiên bản đã bị thay thế trước hay sau snapshot.
- Các thay đổi do chính transaction đọc thực hiện.

Một transaction thường nhìn thấy thay đổi của chính nó theo quy tắc của engine, nhưng không nhìn thấy thay đổi chưa commit của transaction khác trong các isolation mode loại trừ dirty read.

Snapshot không đơn giản là bản sao vật lý toàn bộ database. Nó là góc nhìn logic được tạo từ metadata phiên bản và trạng thái transaction.

### 7.3. MVCC giảm chặn giữa reader và writer

Trong nhiều engine MVCC, một consistent read có thể đọc phiên bản cũ trong khi writer tạo phiên bản mới. Reader không cần chờ writer commit chỉ để đọc giá trị nhất quán tại snapshot của nó.

Điều này cải thiện concurrency cho workload đọc nhiều. Tuy nhiên:

- Hai writer sửa cùng hàng vẫn có thể xung đột.
- Locking read như `SELECT ... FOR UPDATE` vẫn có thể phải chờ.
- DDL và thao tác metadata có thể cần khóa.
- Giao dịch có thể bị serialization failure hoặc deadlock.
- MVCC không tự bảo vệ mọi invariant nghiệp vụ qua nhiều hàng.

MVCC giảm một số loại blocking; nó không làm database trở thành hệ thống không cần khóa.

## 8. Cách lưu phiên bản và thu hồi phiên bản cũ

### 8.1. Version chain và undo log

Các engine có thể lưu lịch sử phiên bản theo nhiều cách:

- **Tuple versioning:** tạo tuple/row version mới và giữ phiên bản cũ cho snapshot còn cần.
- **Undo log:** lưu thông tin đủ để tái dựng phiên bản trước khi hàng bị cập nhật.
- **Kết hợp:** dùng record hiện tại cùng undo history để phục vụ consistent read.

Ví dụ khái niệm:

    Current row: balance = 950
          |
          v
    Previous version: balance = 900
          |
          v
    Older version: balance = 1000

Reader có snapshot cũ có thể lần theo version history để lấy giá trị phù hợp. Đây là sơ đồ logic; cấu trúc lưu trữ cụ thể phụ thuộc engine.

### 8.2. Garbage collection và vacuum

Phiên bản cũ chỉ có thể được xóa khi không còn transaction/snapshot nào cần nhìn thấy nó. Engine phải xác định thời điểm an toàn để thu hồi version history.

Trong một số hệ thống, quá trình này được gọi là vacuum, purge hoặc garbage collection. Nếu giữ quá nhiều phiên bản cũ, database có thể gặp:

- Table/index bloat hoặc undo history tăng.
- Tốn dung lượng đĩa và I/O.
- Chi phí scan cao hơn.
- Chậm quá trình cleanup.
- Tăng độ trễ cho backup, replication hoặc recovery tùy engine.

### 8.3. Long-running transaction

Một transaction mở quá lâu có thể giữ snapshot cũ. Dù ứng dụng không liên tục đọc dữ liệu, snapshot cũ vẫn có thể khiến engine không thu hồi được các phiên bản mà transaction đó còn có khả năng cần.

Các nguyên nhân phổ biến:

- Mở transaction trước khi gọi API bên ngoài rồi chờ lâu.
- Một báo cáo chạy hàng giờ dùng snapshot nhất quán.
- Connection pool giữ transaction ở trạng thái idle-in-transaction.
- Consumer quên commit/rollback sau khi xử lý lỗi.

Cần theo dõi transaction age, idle-in-transaction, lượng version/undo history và hoạt động cleanup. Đóng transaction ngay khi đơn vị công việc hoàn tất.

## 9. Snapshot isolation và các mức cô lập giao dịch

### 9.1. Isolation level

Isolation level mô tả mức độ một transaction được tách khỏi thay đổi đồng thời của transaction khác. SQL định nghĩa các mức phổ biến:

- Read Uncommitted.
- Read Committed.
- Repeatable Read.
- Serializable.

Tên isolation level không đảm bảo mọi engine có cùng implementation hoặc cùng chi tiết hành vi. Cần đọc tài liệu của hệ quản trị đang dùng và kiểm thử các anomaly quan trọng với workload thực tế.

### 9.2. Read Uncommitted

Read Uncommitted cho phép đọc dữ liệu chưa commit theo mô hình SQL. Đây là mức yếu nhất và có thể cho dirty read.

Một số engine MVCC không thực sự cung cấp dirty read ngay cả khi yêu cầu mức này; chúng có thể triển khai tương đương Read Committed. Không nên dựa vào tên mức cô lập mà không kiểm tra semantics của engine.

### 9.3. Read Committed

Read Committed bảo đảm transaction chỉ đọc dữ liệu đã commit. Trong nhiều hệ thống, mỗi statement có snapshot riêng tại thời điểm statement bắt đầu.

Do snapshot thay đổi giữa các statement, cùng một transaction có thể đọc lại một hàng và thấy giá trị mới đã commit, tức non-repeatable read vẫn có thể xảy ra. Truy vấn range cũng có thể thấy thêm hàng mới ở statement sau.

### 9.4. Repeatable Read

Repeatable Read thường nhằm giữ góc nhìn ổn định hơn cho những lần đọc lặp lại trong một transaction. Trong engine MVCC, điều này thường dựa trên snapshot ở cấp transaction.

Tuy nhiên, semantics phantom và write skew khác nhau giữa hệ quản trị. Một số engine dùng khóa range/predicate; một số engine cung cấp snapshot isolation nhưng vẫn có thể cho write skew. Cần phân biệt tên isolation level của SQL với mô hình snapshot isolation cụ thể.

### 9.5. Serializable

Serializable hướng tới kết quả tương đương với một thứ tự tuần tự nào đó của các transaction, như thể từng transaction chạy lần lượt.

Engine có thể đạt mục tiêu này bằng khóa, predicate locking, Serializable Snapshot Isolation (SSI) hoặc cơ chế khác. Một transaction có thể bị hủy với serialization failure nếu hệ thống không thể chứng minh lịch thực thi an toàn.

Ứng dụng phải có logic retry toàn bộ transaction cho các lỗi serialization có thể phục hồi.

### 9.6. Bảng tổng hợp anomaly

Bảng sau mô tả xu hướng khái niệm theo chuẩn SQL; mức bảo đảm thực tế cần kiểm tra theo engine:

| Isolation level | Dirty read | Non-repeatable read | Phantom read |
|---|---|---|---|
| Read Uncommitted | Có thể | Có thể | Có thể |
| Read Committed | Không | Có thể | Có thể |
| Repeatable Read | Không | Không theo mục tiêu chuẩn | Theo chuẩn có thể còn; engine có thể mạnh hơn |
| Serializable | Không | Không | Không theo mục tiêu tuần tự hóa |

Bảng này không thể hiện mọi anomaly như lost update, read skew hay write skew. Một engine có thể ngăn một anomaly bằng cơ chế riêng dù isolation level không bắt buộc phải ngăn theo mô hình SQL tối thiểu.

## 10. Snapshot isolation và write skew

### 10.1. Ví dụ quy tắc nghiệp vụ nhiều hàng

Giả sử một phòng trực có hai bác sĩ A và B. Quy tắc là luôn phải có ít nhất một bác sĩ đang trực. Cả hai giao dịch cùng bắt đầu từ snapshot trong đó A và B đều đang trực.

- T1 đọc A=on, B=on rồi cập nhật A=off.
- T2 đọc A=on, B=on rồi cập nhật B=off.
- Hai transaction ghi hai hàng khác nhau.
- Nếu hệ thống chỉ kiểm tra xung đột ghi trên từng hàng, cả hai có thể commit.

Kết quả là A=off và B=off, vi phạm invariant “ít nhất một người trực”.

### 10.2. Vì sao MVCC không tự ngăn write skew?

Snapshot giúp mỗi transaction đọc một góc nhìn nhất quán. Nhưng hai transaction có thể cùng đọc điều kiện giống nhau rồi ghi các hàng khác nhau. Không có write-write conflict trực tiếp trên cùng một row để engine đơn giản phát hiện.

Đây là khác biệt giữa **snapshot consistency** và **serializability**. Một snapshot có thể nhất quán nhưng lịch thực thi tổng thể vẫn không tương đương với bất kỳ thứ tự tuần tự hợp lệ nào.

### 10.3. Cách xử lý

Một số lựa chọn:

- Dùng Serializable isolation và xử lý serialization failure bằng retry.
- Khóa một hàng đại diện/guard row trước khi kiểm tra invariant.
- Dùng khóa range/predicate phù hợp với engine.
- Chuyển invariant thành constraint có thể được database kiểm tra nguyên tử, nếu mô hình dữ liệu cho phép.

Không nên chỉ khóa các hàng sẽ được cập nhật nếu invariant phụ thuộc vào toàn bộ tập dữ liệu mà transaction đã đọc.

## 11. Locking read và consistent read

### 11.1. Consistent read

Consistent read là truy vấn đọc theo snapshot, thường không yêu cầu khóa ghi trên các hàng được đọc. Reader có thể nhìn thấy phiên bản đã commit phù hợp với read view của nó.

Ví dụ:

~~~sql
BEGIN;

SELECT balance
FROM account
WHERE account_id = 42;

-- Xử lý dữ liệu theo snapshot mà transaction đang sử dụng.

COMMIT;
~~~

Snapshot được chọn theo isolation level và engine. Ở Read Committed, hai statement có thể dùng hai snapshot khác nhau; ở transaction-level snapshot, các statement có thể dùng chung một read view.

### 11.2. Locking read

Locking read yêu cầu khóa trên hàng hoặc phạm vi được chọn, thường dùng khi kết quả đọc sẽ quyết định một cập nhật tiếp theo.

~~~sql
BEGIN;

SELECT inventory_count
FROM product
WHERE product_id = 7
FOR UPDATE;

UPDATE product
SET inventory_count = inventory_count - 1
WHERE product_id = 7
  AND inventory_count > 0;

COMMIT;
~~~

Ví dụ minh họa thao tác đọc-sửa-ghi. Ứng dụng vẫn cần kiểm tra số hàng được cập nhật để biết việc trừ tồn kho có thành công hay không. Nếu muốn thao tác nguyên tử đơn giản hơn, có thể đưa điều kiện vào một câu `UPDATE` và kiểm tra affected rows.

### 11.3. NOWAIT và SKIP LOCKED

Một số engine hỗ trợ tùy chọn:

- **NOWAIT:** nếu hàng cần khóa đang bị giao dịch khác giữ, trả lỗi ngay thay vì chờ.
- **SKIP LOCKED:** bỏ qua các hàng đang bị khóa và tiếp tục lấy hàng khác.

Ví dụ, `SKIP LOCKED` có thể hữu ích cho nhiều worker lấy công việc từ một bảng queue. Tuy nhiên, nó không bảo đảm thứ tự FIFO tuyệt đối; một hàng bị khóa lâu có thể bị bỏ qua nhiều lần. Cần có cơ chế retry, visibility timeout hoặc kiểm tra hàng tồn đọng.

Cú pháp và semantics cụ thể phụ thuộc hệ quản trị.

## 12. Optimistic concurrency control

### 12.1. Ý tưởng

Optimistic concurrency control giả định xung đột không thường xuyên. Thay vì giữ khóa trong suốt thời gian người dùng chỉnh sửa, ứng dụng đọc một phiên bản, thực hiện tính toán rồi chỉ ghi nếu phiên bản chưa thay đổi.

Một bảng có thể có cột `version` tăng sau mỗi lần cập nhật.

~~~sql
UPDATE document
SET body = 'Nội dung mới',
    version = version + 1
WHERE document_id = 10
  AND version = 7;
~~~

Nếu affected rows bằng 1, cập nhật thành công với version mong đợi. Nếu bằng 0, dữ liệu đã thay đổi hoặc bản ghi không tồn tại; ứng dụng cần tải lại, hợp nhất hoặc báo xung đột.

### 12.2. So sánh pessimistic và optimistic

| Cách tiếp cận | Pessimistic locking | Optimistic concurrency |
|---|---|---|
| Giả định | Xung đột có thể xảy ra, cần khóa trước | Xung đột ít xảy ra, kiểm tra lúc ghi |
| Cơ chế | Lấy lock trước khi đọc-sửa-ghi | Dùng version/timestamp hoặc compare-and-swap |
| Khi xung đột | Giao dịch khác chờ hoặc lỗi | Một cập nhật thất bại và cần xử lý lại |
| Phù hợp | Tài nguyên tranh chấp cao, thao tác ngắn | Nhiều lần đọc, ít ghi xung đột |
| Rủi ro | Lock wait, deadlock | Retry/conflict liên tục, ghi đè nếu thiếu điều kiện version |

Optimistic concurrency không có nghĩa không dùng transaction hoặc không có lock ở tầng database. Câu `UPDATE` vẫn phải được thực thi nguyên tử và tuân theo cơ chế khóa của engine.

## 13. MVCC và khóa phối hợp trong một transaction

Một engine MVCC có thể dùng snapshot cho câu đọc thông thường, nhưng vẫn dùng khóa trong các tình huống:

- Hai transaction cùng cập nhật một hàng.
- `SELECT ... FOR UPDATE` hoặc locking read tương đương.
- Kiểm tra unique constraint hoặc foreign key.
- Thao tác DDL và thay đổi metadata.
- Khóa predicate/range để đạt isolation mạnh hơn.
- Điều phối các cấu trúc nội bộ của storage engine.

Một transaction có thể vừa đọc phiên bản cũ theo snapshot, vừa xin khóa để cập nhật phiên bản hiện tại. Khi phiên bản hiện tại đã bị transaction khác thay đổi, engine cần áp dụng quy tắc riêng: chờ, đọc lại, báo lỗi hoặc abort transaction.

Do đó, khi phân tích hiệu năng, cần đo cả lock wait lẫn chi phí quản lý version history. Chỉ nhìn số lượng row lock không phản ánh toàn bộ chi phí MVCC.

## 14. Tình huống thực tế: chuyển tiền giữa hai tài khoản

Giả sử chuyển 100 từ tài khoản A sang B. Quy tắc là tổng số dư phải được bảo toàn và tài khoản nguồn không được âm.

Một transaction cần:

1. Bắt đầu transaction.
2. Khóa hai hàng theo cùng một thứ tự ID để giảm nguy cơ deadlock.
3. Kiểm tra số dư A.
4. Kiểm tra điều kiện nghiệp vụ.
5. Trừ 100 ở A và cộng 100 ở B.
6. Commit cả hai thay đổi cùng nhau.

Ví dụ SQL khái niệm:

~~~sql
BEGIN;

SELECT account_id, balance
FROM account
WHERE account_id IN (10, 20)
ORDER BY account_id
FOR UPDATE;

-- Ứng dụng kiểm tra balance của tài khoản nguồn.

UPDATE account
SET balance = balance - 100
WHERE account_id = 10
  AND balance >= 100;

-- Kiểm tra đúng một hàng đã được cập nhật.

UPDATE account
SET balance = balance + 100
WHERE account_id = 20;

COMMIT;
~~~

Ví dụ giả định account 10 là nguồn, account 20 là đích và ứng dụng kiểm tra số hàng cập nhật. Trong production, cần xử lý trường hợp tài khoản đích không tồn tại, lỗi giữa chừng, retry deadlock, idempotency cho yêu cầu chuyển tiền và audit trail. Nếu bất kỳ bước nào thất bại, rollback toàn transaction để tránh chỉ trừ mà không cộng.

## 15. Quan sát lock và MVCC trong vận hành

### 15.1. Chỉ số liên quan tới locking

Theo dõi:

- Số transaction đang chờ khóa.
- Lock wait time và lock timeout.
- Deadlock count và victim transaction.
- Transaction age và thời gian giữ khóa.
- Top query hoặc code path thường gây contention.
- Số hàng bị khóa và mức độ xung đột theo bảng/index.

Một lock wait kéo dài có thể do transaction quên commit, query quét phạm vi lớn, thiếu index hoặc một thao tác DDL. Cần tìm transaction đang giữ khóa và câu lệnh tạo ra nó.

### 15.2. Chỉ số liên quan tới MVCC

Theo dõi tùy engine:

- Số lượng version/undo record còn tồn.
- Tuổi snapshot hoặc transaction lâu nhất.
- Table/index bloat.
- Tốc độ vacuum/purge/garbage collection.
- Dung lượng transaction log và tốc độ cleanup.
- Serialization failure hoặc transaction retry rate.

Nếu version history tăng liên tục, cần kiểm tra long-running transaction, replica lag hoặc cleanup không theo kịp. Không nên xóa thủ công dữ liệu nội bộ của engine để giảm dung lượng.

### 15.3. Quy trình điều tra một truy vấn chậm

1. Xác định truy vấn đang chậm do CPU/I/O hay đang chờ lock.
2. Nếu chờ lock, tìm blocker và transaction giữ khóa.
3. Kiểm tra transaction có mở quá lâu hoặc chờ tác vụ ngoài database không.
4. Xem execution plan và index để phát hiện scan phạm vi lớn.
5. Kiểm tra isolation level và kiểu read (consistent hay locking).
6. Nếu liên quan MVCC, xem tuổi snapshot và áp lực cleanup.
7. Sửa transaction/query/index hoặc chính sách retry rồi đo lại.

## 16. Những nhầm lẫn thường gặp

**“MVCC nghĩa là không có khóa.”** Không. MVCC giảm một số xung đột reader-writer, nhưng writer, locking read, DDL và các constraint vẫn có thể cần khóa.

**“Mỗi transaction luôn thấy dữ liệu tại thời điểm BEGIN.”** Không nhất thiết. Read Committed thường tạo snapshot cho từng statement; cách chọn snapshot phụ thuộc isolation level và engine.

**“Repeatable Read luôn tương đương Serializable.”** Không. Snapshot isolation có thể vẫn cho write skew hoặc anomaly khác; Serializable cần bảo đảm lịch tương đương thực thi tuần tự.

**“SELECT thông thường luôn khóa hàng.”** Không. Trong engine MVCC, consistent read thường dùng snapshot mà không giữ row lock ghi trên hàng được đọc.

**“Khóa bảng luôn an toàn và nhanh hơn.”** Khóa phạm vi lớn có thể giảm overhead nhưng làm giảm concurrency và tăng thời gian chờ.

**“Deadlock detector ngăn mọi transaction thất bại.”** Detector thường chọn victim và rollback một transaction. Ứng dụng vẫn phải xử lý lỗi và retry đúng cách.

**“Snapshot là bản sao vật lý toàn bộ database.”** Không. Snapshot là quy tắc visibility trên các phiên bản và trạng thái transaction.

**“Có version column là đã giải quyết mọi xung đột.”** Không. Version column giúp phát hiện cập nhật cạnh tranh trên một bản ghi; invariant nhiều hàng vẫn có thể cần transaction, khóa hoặc Serializable.

**“Transaction ngắn chỉ là tối ưu hiệu năng.”** Transaction ngắn còn giảm thời gian giữ khóa, tuổi snapshot và lượng version cũ phải duy trì.

## 17. Nguyên tắc thiết kế giao dịch an toàn

Khi thiết kế một luồng ghi dữ liệu đồng thời:

1. Xác định invariant nghiệp vụ cần luôn đúng, kể cả khi nhiều giao dịch chạy cùng lúc.
2. Chọn isolation level theo anomaly cần ngăn và semantics của engine.
3. Dùng câu lệnh cập nhật nguyên tử khi có thể.
4. Nếu cần đọc-sửa-ghi, dùng locking read hoặc optimistic version check.
5. Lấy khóa theo thứ tự nhất quán và giữ transaction ngắn.
6. Xử lý deadlock, lock timeout và serialization failure bằng retry có giới hạn.
7. Không gọi dịch vụ bên ngoài khi đang giữ khóa nếu có thể tránh.
8. Theo dõi transaction age, lock wait và version cleanup.
9. Kiểm thử bằng nhiều transaction đồng thời, không chỉ test tuần tự.
10. Bảo đảm side effect ngoài database có idempotency hoặc chỉ phát sinh sau commit.

Không có một isolation level hay primitive khóa phù hợp cho mọi nghiệp vụ. Cần bắt đầu từ invariant, mô hình dữ liệu và kiểu xung đột có thể xảy ra, sau đó chọn cơ chế vừa đủ và xác minh bằng thử nghiệm đồng thời.

## 18. Kết nối với nền tảng hệ thống máy tính

Khóa và MVCC kết nối trực tiếp với nhiều lớp của hệ thống:

- **Bộ nhớ và lưu trữ:** version history, undo log, page, index và cache quyết định chi phí đọc/ghi.
- **Đồng thời:** lock manager, wait-for graph, scheduler và transaction lifecycle điều phối nhiều giao dịch.
- **Hệ điều hành:** thread có thể block khi chờ khóa; context switch và I/O wait ảnh hưởng latency.
- **Tính nhất quán dữ liệu:** ACID, isolation level, snapshot và serializability xác định kết quả có thể quan sát.
- **Mạng và hệ phân tán:** replication lag, transaction coordinator và retry có thể làm thay đổi góc nhìn dữ liệu giữa node.
- **Độ tin cậy:** commit/rollback, write-ahead log, recovery và idempotency giúp giữ trạng thái sau lỗi.

Khi đọc một truy vấn hoặc điều tra một giao dịch chậm, hãy xác định transaction đang nhìn phiên bản nào, đang giữ hoặc chờ khóa nào, snapshot còn được dùng tới khi nào và invariant nào cần bảo vệ. Bốn câu hỏi này giúp phân biệt vấn đề contention, visibility, version cleanup và logic nghiệp vụ.

