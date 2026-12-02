# Giao dịch, tính nguyên tử, tính nhất quán và độ bền

Một ứng dụng ngân hàng cần chuyển 500.000 đồng từ tài khoản A sang tài khoản B. Hệ thống phải trừ tiền ở A và cộng tiền vào B. Nếu tiến trình dừng sau khi trừ A nhưng trước khi cộng B, dữ liệu sẽ sai: tiền biến mất khỏi tài khoản gửi nhưng chưa đến tài khoản nhận. Nếu hai giao dịch cùng đọc số dư A trước khi cập nhật, cả hai có thể cùng tiêu một khoản tiền. Nếu máy chủ báo thành công rồi mất điện trước khi dữ liệu được lưu bền vững, người dùng có thể thấy một giao dịch đã xác nhận nhưng dữ liệu biến mất sau khi khởi động lại.

Hệ quản trị dữ liệu dùng **giao dịch (transaction)** để nhóm các thao tác liên quan thành một đơn vị có quy tắc bắt đầu, hoàn tất hoặc hủy bỏ. Bốn thuộc tính ACID mô tả các bảo đảm cốt lõi:

- **Atomicity – Tính nguyên tử:** toàn bộ thay đổi của giao dịch được áp dụng hoặc không thay đổi nào được áp dụng.
- **Consistency – Tính nhất quán:** giao dịch hợp lệ đưa dữ liệu từ một trạng thái thỏa các quy tắc sang một trạng thái cũng thỏa các quy tắc.
- **Isolation – Tính cô lập:** các giao dịch đồng thời không quan sát hoặc ghi đè lẫn nhau theo cách vi phạm mức cô lập đã chọn.
- **Durability – Tính bền vững:** sau khi hệ quản trị xác nhận commit, kết quả được bảo vệ trước các loại sự cố nằm trong phạm vi bảo đảm của hệ thống.

ACID là nền tảng để hiểu cách ứng dụng lưu dữ liệu an toàn, cách cơ sở dữ liệu xử lý truy cập đồng thời và cách phục hồi sau crash. Các bảo đảm cụ thể phụ thuộc vào hệ quản trị, cấu hình, loại lưu trữ và cách triển khai giao dịch.

## 1. Giao dịch là gì?

**Giao dịch** là một chuỗi thao tác đọc hoặc ghi dữ liệu được hệ quản trị xem như một đơn vị logic. Giao dịch có thể gồm một câu lệnh SQL hoặc nhiều câu lệnh cần cùng thành công.

Ví dụ chuyển tiền gồm:

1. Kiểm tra tài khoản gửi và tài khoản nhận.
2. Kiểm tra số dư và trạng thái tài khoản.
3. Trừ tiền từ tài khoản gửi.
4. Cộng tiền vào tài khoản nhận.
5. Ghi lịch sử giao dịch.
6. Hoàn tất tất cả thay đổi cùng nhau.

Nếu bất kỳ bước bắt buộc nào thất bại, hệ thống phải hủy toàn bộ thay đổi chưa commit. Nếu mọi điều kiện đều đạt, hệ thống commit giao dịch.

### Vòng đời giao dịch

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: BEGIN
    ACTIVE --> ACTIVE: đọc / ghi dữ liệu
    ACTIVE --> COMMITTED: COMMIT thành công
    ACTIVE --> ABORTED: ROLLBACK hoặc lỗi
    ACTIVE --> ABORTED: crash / hủy giao dịch
    COMMITTED --> [*]
    ABORTED --> [*]
~~~

Một giao dịch thường đi qua các trạng thái:

- `ACTIVE`: các thao tác đang được thực hiện.
- `COMMITTED`: hệ quản trị đã chấp nhận và ghi nhận kết quả giao dịch.
- `ABORTED`: giao dịch bị hủy; các thay đổi chưa commit không được giữ lại như kết quả của giao dịch.

Ứng dụng không nên tự suy luận rằng một câu lệnh SQL thành công đồng nghĩa toàn bộ giao dịch đã commit. Chỉ khi commit thành công theo hợp đồng của hệ quản trị, giao dịch mới được xem là hoàn tất.

### BEGIN, COMMIT và ROLLBACK

Trong SQL, một transaction tường minh thường có dạng:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 500000
WHERE account_id = 'A';

UPDATE accounts
SET balance = balance + 500000
WHERE account_id = 'B';

COMMIT;
~~~

- `BEGIN` bắt đầu transaction tường minh.
- Các câu lệnh đọc/ghi tiếp theo thuộc transaction đó.
- `COMMIT` yêu cầu hệ quản trị xác nhận và hoàn tất thay đổi.
- `ROLLBACK` hủy các thay đổi chưa commit của transaction.

Nếu một câu lệnh thất bại, cách transaction phản ứng phụ thuộc hệ quản trị và loại lỗi. Một số hệ quản trị đánh dấu transaction ở trạng thái lỗi và yêu cầu rollback; ứng dụng phải kiểm tra kết quả từng câu lệnh và kết quả commit.

Ứng dụng cũng có thể mất kết nối ngay sau khi gửi `COMMIT` nhưng trước khi nhận được xác nhận. Khi đó, kết quả commit ở phía client là chưa biết: cơ sở dữ liệu có thể đã commit và chỉ bị mất phản hồi. Không được suy luận rằng mất kết nối đồng nghĩa transaction đã rollback. Với thao tác nghiệp vụ quan trọng, nên gắn mã giao dịch duy nhất để tra cứu trạng thái đã commit hoặc retry theo cách chống trùng.

### Autocommit

Nhiều công cụ và thư viện cơ sở dữ liệu bật chế độ **autocommit**: mỗi câu lệnh độc lập được tự động commit nếu thành công. Khi cần nhiều câu lệnh cùng thuộc một đơn vị nghiệp vụ, ứng dụng phải mở transaction tường minh hoặc dùng API transaction của thư viện.

Không nên giả định hai câu lệnh liên tiếp luôn thuộc cùng transaction. Hãy kiểm tra mặc định autocommit và cách driver quản lý connection.

## 2. Atomicity – Tính nguyên tử

Atomicity bảo đảm một giao dịch được xử lý theo nguyên tắc **tất cả hoặc không có gì**. Nếu giao dịch commit, toàn bộ thay đổi thuộc giao dịch được áp dụng. Nếu giao dịch abort hoặc rollback, các thay đổi chưa commit không được để lại một phần như kết quả hợp lệ của giao dịch.

### Ví dụ chuyển tiền

Giả sử tài khoản A có 1.000.000 đồng và tài khoản B có 200.000 đồng. Giao dịch chuyển 500.000 đồng cần đưa hệ thống đến trạng thái:

| Tài khoản | Trước giao dịch | Sau giao dịch nếu commit |
|---|---:|---:|
| A | 1.000.000 | 500.000 |
| B | 200.000 | 700.000 |
| Tổng | 1.200.000 | 1.200.000 |

Nếu cập nhật A thành công nhưng cập nhật B thất bại, rollback phải khôi phục A về 1.000.000 đồng. Hệ thống không được giữ trạng thái một nửa.

~~~mermaid
flowchart TD
    A["BEGIN transaction"] --> B["Trừ 500.000 từ A"]
    B --> C["Cộng 500.000 vào B"]
    C --> D{"Mọi bước hợp lệ?"}
    D -->|Có| E["COMMIT: giữ cả hai thay đổi"]
    D -->|Không| F["ROLLBACK: hủy cả hai thay đổi"]
~~~

### Ví dụ SQL có kiểm tra điều kiện

Ví dụ dưới đây minh họa logic chuyển tiền trong một transaction. Cú pháp kiểm tra số dòng bị ảnh hưởng và xử lý lỗi cụ thể cần điều chỉnh theo ngôn ngữ lập trình, driver và hệ quản trị.

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 500000
WHERE account_id = 'A'
  AND status = 'ACTIVE'
  AND balance >= 500000;

-- Ứng dụng phải xác nhận đúng một dòng đã được cập nhật.
-- Nếu không, ROLLBACK và báo số dư không đủ hoặc tài khoản không tồn tại.

UPDATE accounts
SET balance = balance + 500000
WHERE account_id = 'B'
  AND status = 'ACTIVE';

-- Ứng dụng phải xác nhận đúng một dòng đã được cập nhật.
-- Nếu không, ROLLBACK.

INSERT INTO transfers (from_account, to_account, amount, status)
VALUES ('A', 'B', 500000, 'COMPLETED');

COMMIT;
~~~

Điểm quan trọng là mọi thay đổi phải cùng nằm trong transaction: cập nhật hai số dư và ghi lịch sử chuyển tiền. Nếu ghi lịch sử ở ngoài transaction, có thể xuất hiện bản ghi lịch sử không tương ứng với số dư đã commit hoặc ngược lại.

### Rollback và savepoint

`ROLLBACK` hủy toàn bộ thay đổi chưa commit của transaction. Với một luồng nghiệp vụ có các bước tùy chọn, ứng dụng có thể tạo **savepoint** để quay lui một phần:

~~~sql
BEGIN;

UPDATE orders
SET status = 'PROCESSING'
WHERE order_id = 2048;

SAVEPOINT before_optional_discount;

-- Thử áp dụng một khoản giảm giá tùy chọn.
UPDATE orders
SET discount = 50000
WHERE order_id = 2048;

-- Nếu bước giảm giá không hợp lệ:
ROLLBACK TO SAVEPOINT before_optional_discount;

COMMIT;
~~~

Savepoint cho phép quay lại một điểm trong cùng transaction. Nó không phải transaction độc lập và không làm dữ liệu trở nên bền vững trước khi transaction ngoài cùng commit.

### Atomicity được triển khai thế nào?

Hệ quản trị có thể dùng log, bản sao trang, undo information, versioning hoặc kết hợp nhiều kỹ thuật. Ý tưởng chung là hệ thống phải biết thay đổi nào thuộc transaction nào và có đủ thông tin để giữ lại thay đổi đã commit, loại bỏ thay đổi chưa commit sau khi lỗi.

Atomicity không tự bảo đảm thao tác bên ngoài cơ sở dữ liệu cũng được hoàn tác. Nếu transaction ghi đơn hàng rồi gửi email, rollback cơ sở dữ liệu không thể thu hồi email đã gửi. Với side effect ngoài DB, cần thiết kế outbox, saga hoặc cơ chế bù trừ riêng.

## 3. Consistency – Tính nhất quán

Consistency trong ACID có nghĩa là một giao dịch hợp lệ phải giữ các **bất biến (invariants)** và ràng buộc dữ liệu đã được định nghĩa. Nếu trạng thái trước giao dịch hợp lệ, trạng thái sau commit cũng phải hợp lệ.

Ví dụ bất biến:

- Số dư tài khoản không được âm nếu nghiệp vụ không cho phép thấu chi.
- Mã khách hàng phải duy nhất.
- Mỗi đơn hàng phải tham chiếu đến một khách hàng tồn tại.
- Số lượng hàng tồn không được nhỏ hơn 0.
- Tổng tiền đơn hàng phải bằng tổng các dòng hàng cộng thuế và phí theo quy tắc tính toán.
- Một giao dịch chuyển tiền phải có tài khoản gửi, tài khoản nhận và số tiền hợp lệ.

### Ràng buộc ở cơ sở dữ liệu

Hệ quản trị có thể thực thi nhiều quy tắc bằng constraint:

~~~sql
CREATE TABLE accounts (
    account_id   VARCHAR(32) PRIMARY KEY,
    owner_id     BIGINT NOT NULL,
    balance      DECIMAL(18, 2) NOT NULL,
    status       VARCHAR(16) NOT NULL,
    CONSTRAINT chk_balance_nonnegative CHECK (balance >= 0),
    CONSTRAINT chk_account_status
        CHECK (status IN ('ACTIVE', 'FROZEN', 'CLOSED'))
);

CREATE TABLE transfers (
    transfer_id  BIGINT PRIMARY KEY,
    from_account VARCHAR(32) NOT NULL REFERENCES accounts(account_id),
    to_account   VARCHAR(32) NOT NULL REFERENCES accounts(account_id),
    amount       DECIMAL(18, 2) NOT NULL CHECK (amount > 0),
    status       VARCHAR(16) NOT NULL,
    CONSTRAINT chk_transfer_accounts_differ
        CHECK (from_account <> to_account)
);
~~~

Các loại constraint thường gặp:

| Constraint | Bảo đảm |
|---|---|
| `PRIMARY KEY` | Mỗi hàng có định danh duy nhất và không NULL. |
| `UNIQUE` | Giá trị hoặc tổ hợp giá trị không bị trùng theo quy tắc của hệ quản trị. |
| `FOREIGN KEY` | Giá trị tham chiếu tuân theo quan hệ giữa các bảng. |
| `NOT NULL` | Cột bắt buộc phải có giá trị. |
| `CHECK` | Giá trị phải thỏa biểu thức điều kiện. |

Constraint giúp bảo vệ dữ liệu ngay cả khi nhiều ứng dụng cùng ghi vào cơ sở dữ liệu. Kiểm tra ở giao diện hoặc trong code ứng dụng vẫn cần thiết để đưa ra thông báo thân thiện, nhưng không nên là lớp bảo vệ duy nhất cho bất biến quan trọng.

### Consistency không tự động biết mọi quy tắc nghiệp vụ

Hệ quản trị chỉ kiểm tra những quy tắc được biểu diễn và cấu hình. Ví dụ, constraint `balance >= 0` không tự bảo đảm tổng tiền hai tài khoản sau chuyển khoản được bảo toàn nếu ứng dụng chỉ trừ tiền mà quên cộng tiền. Quy tắc nhiều hàng hoặc nhiều bảng có thể cần transaction, constraint phù hợp, trigger hoặc logic ứng dụng được thiết kế cẩn thận.

Vì vậy, consistency là kết quả phối hợp giữa:

- Constraint và kiểu dữ liệu ở cơ sở dữ liệu.
- Logic nghiệp vụ trong ứng dụng hoặc stored procedure.
- Transaction bảo đảm các bước thay đổi cùng hoàn tất.
- Kiểm tra và giám sát để phát hiện dữ liệu bất thường.

### Consistency trong ACID không phải consistency của CAP

Hai thuật ngữ cùng dịch là “nhất quán” nhưng nói về hai vấn đề khác nhau:

- **Consistency của ACID:** giao dịch giữ các bất biến và ràng buộc của dữ liệu.
- **Consistency trong CAP hoặc mô hình phân tán:** các bản sao hoặc node quan sát thứ tự và giá trị dữ liệu theo một mô hình nhất quán cụ thể.

Không nên dùng hai khái niệm này thay thế cho nhau. Một cơ sở dữ liệu có thể bảo vệ constraint bằng ACID nhưng vẫn có bản sao đọc trễ nếu cấu hình replication bất đồng bộ.

## 4. Isolation – Tính cô lập

Isolation xử lý tình huống nhiều giao dịch chạy đồng thời. Mục tiêu là ngăn các thao tác xen kẽ làm dữ liệu sai hoặc tạo kết quả mà ứng dụng không mong đợi.

Nếu chỉ chạy từng giao dịch lần lượt, hệ thống dễ suy luận nhưng hiệu năng thấp. Cơ sở dữ liệu cho phép thực hiện đồng thời để tăng throughput. Isolation xác định những gì một giao dịch có thể nhìn thấy từ các giao dịch khác và cách giải quyết xung đột.

### Lịch thực thi (schedule)

Một lịch thực thi mô tả thứ tự các thao tác đọc/ghi của nhiều transaction. Hai transaction có thể xen kẽ:

~~~text
Transaction T1       Transaction T2
---------------      ---------------
BEGIN
READ balance(A)
                     BEGIN
                     READ balance(A)
UPDATE balance(A)
                     UPDATE balance(A)
COMMIT
                     COMMIT
~~~

Nếu không có cơ chế cô lập phù hợp, T2 có thể ghi dựa trên giá trị cũ và ghi đè thay đổi của T1.

### Các bất thường khi chạy đồng thời

**Dirty read (đọc dữ liệu chưa commit):** T1 sửa một giá trị nhưng chưa commit; T2 đọc giá trị đó. Sau đó T1 rollback. T2 đã sử dụng một giá trị chưa bao giờ trở thành dữ liệu được commit.

**Non-repeatable read (đọc lại cho kết quả khác):** T1 đọc một hàng; T2 cập nhật và commit hàng đó; T1 đọc lại cùng hàng nhưng thấy giá trị mới.

**Phantom read (đọc thấy hàng mới hoặc mất hàng):** T1 truy vấn một tập hàng theo điều kiện; T2 chèn hoặc xóa hàng làm thỏa điều kiện rồi commit; T1 chạy lại cùng truy vấn và thấy tập kết quả khác.

**Lost update (mất cập nhật):** hai transaction cùng đọc giá trị cũ, mỗi bên tính giá trị mới rồi ghi; thao tác ghi sau có thể ghi đè kết quả của thao tác trước.

**Write skew (lệch do ghi):** hai transaction đọc cùng một snapshot và mỗi bên cập nhật một hàng khác nhau. Mỗi transaction riêng lẻ thấy điều kiện nghiệp vụ vẫn đúng, nhưng khi cả hai cùng commit, bất biến tổng thể bị vi phạm.

Ví dụ write skew: một ca trực phải luôn có ít nhất một bác sĩ đang trực. Hai bác sĩ A và B đều đang trực. Hai transaction đồng thời đọc thấy có hai người trực; T1 cho A nghỉ, T2 cho B nghỉ. Vì mỗi transaction cập nhật hàng khác nhau, cả hai có thể commit và cuối cùng không còn ai trực nếu hệ thống không dùng mức cô lập hoặc ràng buộc thích hợp.

### Mức cô lập giao dịch

SQL định nghĩa các mức cô lập phổ biến. Hành vi cụ thể và cách triển khai có thể khác giữa các hệ quản trị.

| Mức cô lập | Dirty read | Non-repeatable read | Phantom read | Ghi chú |
|---|---|---|---|---|
| Read Uncommitted | Có thể | Có thể | Có thể | Mức yếu nhất; một số hệ quản trị triển khai gần như Read Committed. |
| Read Committed | Không | Có thể | Có thể | Mỗi câu lệnh thường đọc dữ liệu đã commit tại thời điểm phù hợp. |
| Repeatable Read | Không | Không theo chuẩn | Có thể theo chuẩn | Cách xử lý phantom và snapshot phụ thuộc hệ quản trị. |
| Serializable | Không | Không | Không | Mục tiêu tương đương một thứ tự tuần tự hợp lệ; có thể phải chờ hoặc abort transaction. |

Không nên giả định tên isolation level bảo đảm mọi hệ quản trị có cùng hành vi nội bộ. Hãy đọc tài liệu của hệ quản trị và kiểm tra cách nó triển khai snapshot, locking và serialization failure.

### Serializable

Serializable là mức cô lập mạnh nhất trong các mức SQL phổ biến. Kết quả của các transaction đồng thời phải tương đương với một thứ tự thực thi tuần tự nào đó.

Hệ quản trị có thể đạt điều này bằng khóa, kiểm tra xung đột, phát hiện phụ thuộc hoặc kết hợp nhiều kỹ thuật. Một transaction có thể bị từ chối khi hệ quản trị phát hiện lịch thực thi không thể tuần tự hóa. Ứng dụng cần sẵn sàng retry toàn bộ transaction bị abort do serialization failure.

Serializable không có nghĩa mọi transaction thực sự chạy lần lượt từ đầu đến cuối. Hệ quản trị có thể vẫn chạy đồng thời miễn kết quả tương đương một thứ tự tuần tự hợp lệ.

### Snapshot isolation và MVCC

Nhiều hệ quản trị dùng **Multi-Version Concurrency Control (MVCC)**. Thay vì buộc mọi reader chờ writer, hệ quản trị giữ nhiều phiên bản hàng và cho transaction đọc phiên bản phù hợp với snapshot của nó.

Ưu điểm thường gặp:

- Reader ít chặn writer hơn.
- Writer ít chặn reader hơn.
- Transaction có thể đọc một ảnh dữ liệu nhất quán theo thời điểm hoặc snapshot.

Tuy nhiên, snapshot isolation không đồng nghĩa serializable. Hai transaction có thể đọc cùng snapshot rồi cập nhật các hàng khác nhau, tạo write skew. Một số hệ quản trị cung cấp Serializable Snapshot Isolation hoặc cơ chế phát hiện xung đột để ngăn trường hợp này.

~~~mermaid
flowchart TD
    A["Transaction bắt đầu"] --> B["Chụp snapshot / xác định phiên bản đọc"]
    B --> C["Đọc phiên bản phù hợp"]
    C --> D["Tạo phiên bản ghi mới"]
    D --> E{"Có xung đột ghi?"}
    E -->|Không| F["Commit phiên bản mới"]
    E -->|Có| G["Chờ, kiểm tra hoặc abort"]
~~~

### Locking và hai pha khóa

Một cách triển khai isolation là dùng khóa:

- **Shared lock (S):** cho phép nhiều transaction cùng đọc tài nguyên.
- **Exclusive lock (X):** dành quyền ghi; thường ngăn transaction khác đọc/ghi theo quy tắc khóa.

Trong giao thức **Two-Phase Locking (2PL)**, transaction có giai đoạn lấy khóa và giai đoạn giải phóng khóa. Strict 2PL giữ các khóa ghi đến khi commit hoặc rollback, giúp tránh một số lịch đọc dữ liệu chưa commit và đơn giản hóa phục hồi.

Khóa tăng mức cô lập nhưng có thể gây chờ, deadlock và giảm concurrency. Hệ quản trị cần phát hiện deadlock và hủy một transaction để phá vòng chờ.

### Deadlock

Deadlock xảy ra khi các transaction chờ nhau theo chu trình:

~~~mermaid
flowchart LR
    T1["T1 giữ khóa A"] --> W1["T1 chờ khóa B"]
    T2["T2 giữ khóa B"] --> W2["T2 chờ khóa A"]
    W1 --> T2
    W2 --> T1
~~~

Ví dụ T1 khóa hàng A rồi chờ B, trong khi T2 khóa B rồi chờ A. Không transaction nào tiến triển được nếu không có can thiệp.

Hệ quản trị thường phát hiện chu trình trong wait-for graph, chọn một transaction làm nạn nhân và rollback nó. Ứng dụng cần xử lý lỗi deadlock bằng cách retry transaction sau một khoảng chờ ngắn có giới hạn.

Có thể giảm deadlock bằng cách:

- Truy cập tài nguyên theo cùng một thứ tự trong mọi transaction.
- Giữ transaction ngắn.
- Chỉ khóa những hàng cần thiết.
- Tránh chờ người dùng hoặc dịch vụ mạng trong khi đang giữ khóa.
- Xử lý retry với giới hạn và jitter.

## 5. Durability – Tính bền vững

Durability bảo đảm rằng khi hệ quản trị đã xác nhận transaction commit, kết quả sẽ tồn tại qua các loại sự cố mà cấu hình hệ thống cam kết chịu được.

Ví dụ, sau khi ngân hàng xác nhận chuyển tiền thành công, mất điện hoặc tiến trình cơ sở dữ liệu bị crash không được làm giao dịch đã commit biến mất khỏi dữ liệu phục hồi.

### Write-Ahead Logging (WAL)

Nhiều hệ quản trị dùng **Write-Ahead Logging (WAL)**. Thay đổi được ghi vào log trước khi trang dữ liệu tương ứng được ghi xuống vị trí dữ liệu chính.

Quy tắc cốt lõi: log mô tả thay đổi cần thiết phải được lưu bền vững trước khi hệ quản trị ghi trang dữ liệu chứa thay đổi đó theo thứ tự cần thiết.

Một luồng khái quát:

1. Transaction sửa dữ liệu trong buffer/cache của hệ quản trị.
2. Hệ quản trị tạo log record mô tả thay đổi.
3. Khi commit, hệ quản trị ghi commit record vào log.
4. Log cần được flush xuống thiết bị lưu trữ bền vững theo cấu hình durability.
5. Trang dữ liệu có thể được ghi xuống sau đó; không nhất thiết phải ghi mọi trang dữ liệu ngay tại thời điểm commit.
6. Sau crash, hệ quản trị đọc log để redo thay đổi đã commit và loại bỏ hoặc undo thay đổi chưa commit theo cơ chế phục hồi của nó.

~~~mermaid
flowchart TD
    A["Transaction cập nhật dữ liệu trong buffer"] --> B["Tạo log record"]
    B --> C["Ghi log theo thứ tự WAL"]
    C --> D["Ghi commit record"]
    D --> E["Flush log bền vững"]
    E --> F["Xác nhận COMMIT"]
    F --> G["Ghi data page xuống sau"]
    H["Crash / restart"] --> I["Đọc log phục hồi"]
    I --> J["Redo giao dịch đã commit"]
    I --> K["Undo / loại bỏ giao dịch chưa commit"]
~~~

WAL giúp hệ quản trị phục hồi mà không cần ép mọi trang dữ liệu được ghi ngay trong mỗi commit. Điều này cải thiện hiệu năng nhưng vẫn giữ khả năng khôi phục theo log.

### Buffer cache và thiết bị lưu trữ

Hệ quản trị thường thay đổi trang dữ liệu trong bộ nhớ đệm trước. Một trang đã thay đổi nhưng chưa ghi xuống thiết bị được gọi là dirty page. WAL cho phép trì hoãn ghi dirty page, miễn log cần thiết đã được ghi bền vững theo thứ tự.

Durability cuối cùng phụ thuộc vào việc flush thực sự đến thiết bị lưu trữ và thiết bị tuân thủ lệnh flush. Bộ điều khiển hoặc ổ đĩa có cache volatile mà không bảo vệ nguồn điện có thể làm suy yếu bảo đảm nếu báo hoàn tất ghi trước khi dữ liệu thực sự bền vững.

### Commit acknowledgment và cấu hình

Không phải mọi cấu hình có cùng mức bảo đảm:

- Chế độ commit đồng bộ thường đợi log commit được flush trước khi trả thành công.
- Một số cấu hình cho phép commit bất đồng bộ để giảm latency; crash có thể làm mất một số transaction vừa được xác nhận.
- Cơ chế replication đồng bộ hoặc bất đồng bộ ảnh hưởng việc dữ liệu có tồn tại ở node dự phòng khi node chính hỏng.
- Cấu hình fsync, cache thiết bị, filesystem và hạ tầng lưu trữ đều có thể ảnh hưởng durability thực tế.

Vì vậy, cần hiểu chính xác hệ quản trị đang xác nhận điều gì khi trả về commit thành công. Không nên gọi một cấu hình asynchronous commit là bảo đảm bền vững tuyệt đối trước mọi sự cố.

### Durability không đồng nghĩa backup

WAL và crash recovery giúp phục hồi lỗi tiến trình hoặc máy chủ theo phạm vi hỗ trợ, nhưng không thay thế backup:

- Người dùng xóa nhầm dữ liệu rồi commit; transaction đó vẫn bền vững.
- Ứng dụng ghi dữ liệu sai nhưng hợp lệ về mặt constraint; hệ quản trị không tự biết ý định nghiệp vụ.
- Lỗi logic hoặc mã độc có thể sửa/xóa dữ liệu đã commit.
- Hỏng toàn bộ vùng lưu trữ hoặc thảm họa địa điểm cần backup/replication phù hợp.

Backup, point-in-time recovery, replication và kiểm thử phục hồi là các lớp bổ sung cho durability của transaction.

## 6. Ví dụ hoàn chỉnh: chuyển tiền trong một transaction

Một thiết kế cơ bản cần:

1. Xác thực người gọi và kiểm tra quyền thao tác trên tài khoản.
2. Kiểm tra số tiền dương, tài khoản gửi/nhận hợp lệ và khác nhau.
3. Mở transaction.
4. Trừ tiền có điều kiện để tránh số dư âm.
5. Cộng tiền vào tài khoản nhận.
6. Ghi lịch sử giao dịch.
7. Commit.
8. Chỉ trả thành công sau khi commit được xác nhận.

Ví dụ SQL minh họa:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 500000
WHERE account_id = 'A'
  AND status = 'ACTIVE'
  AND balance >= 500000;

-- Ứng dụng kiểm tra số hàng bị ảnh hưởng phải bằng 1.
-- Nếu bằng 0: ROLLBACK và trả lỗi phù hợp.

UPDATE accounts
SET balance = balance + 500000
WHERE account_id = 'B'
  AND status = 'ACTIVE';

-- Ứng dụng kiểm tra số hàng bị ảnh hưởng phải bằng 1.
-- Nếu bằng 0: ROLLBACK.

INSERT INTO transfers (
    transfer_id, from_account, to_account, amount, status
)
VALUES (
    90001, 'A', 'B', 500000, 'COMPLETED'
);

COMMIT;
~~~

Đây là ví dụ về cấu trúc transaction, chưa phải stored procedure hoàn chỉnh. Trong ứng dụng thật, phải xử lý nhánh rollback khi bất kỳ điều kiện nào không đạt, tránh tái sử dụng transfer_id, và kiểm tra lỗi commit. Dùng DECIMAL hoặc đơn vị tiền nhỏ nhất dạng số nguyên cho tiền; không dùng số dấu phẩy động nhị phân để lưu số tiền cần chính xác.

### Hai giao dịch cùng rút tiền

Giả sử A có 600.000 đồng. Hai yêu cầu đồng thời muốn rút 400.000 đồng:

- T1 đọc số dư 600.000.
- T2 đọc số dư 600.000.
- T1 tính còn 200.000.
- T2 cũng tính còn 200.000.
- Cả hai cùng ghi 200.000.

Kết quả này là lost update nếu hệ thống không ngăn được thao tác dựa trên giá trị cũ. Tệ hơn, nếu hai giao dịch ghi các bản ghi rút tiền riêng, sổ giao dịch có thể ghi nhận tổng 800.000 đồng đã rút trong khi số dư chỉ giảm 400.000 đồng.

Một cách an toàn là dùng cập nhật có điều kiện:

~~~sql
UPDATE accounts
SET balance = balance - 400000
WHERE account_id = 'A'
  AND balance >= 400000;
~~~

Hệ quản trị khóa hoặc kiểm tra xung đột khi cập nhật hàng. Chỉ một giao dịch có thể thành công nếu số dư không đủ cho cả hai. Ứng dụng phải kiểm tra số hàng được cập nhật và thực hiện toàn bộ nghiệp vụ trong transaction. Tùy hệ quản trị và isolation level, có thể cần khóa hàng tường minh hoặc retry khi gặp serialization failure.

## 7. Transaction và các ràng buộc dữ liệu

Transaction giúp nhiều thao tác cùng thành công, nhưng bản thân COMMIT không tự chứng minh mọi quy tắc nghiệp vụ đã được tuân thủ. Cần kết hợp transaction với constraint và kiểm tra nghiệp vụ.

### Kiểm tra trước hay kiểm tra trong lúc ghi?

Một lỗi phổ biến là đọc rồi kiểm tra ở ứng dụng, sau đó ghi mà không khóa hoặc không dùng điều kiện:

~~~text
balance = SELECT balance
if balance >= amount:
    UPDATE balance = balance - amount
~~~

Hai request có thể cùng đọc một số dư và cùng vượt qua kiểm tra. Thay vào đó, hãy:

- Đưa điều kiện vào câu lệnh UPDATE.
- Dùng SELECT ... FOR UPDATE khi cần khóa hàng trước khi quyết định.
- Dùng optimistic concurrency với cột version và điều kiện WHERE version = ...
- Chọn isolation level đủ mạnh để bảo vệ bất biến.

### Optimistic concurrency control

Với dữ liệu ít xung đột, ứng dụng có thể dùng số phiên bản:

~~~sql
UPDATE documents
SET content = 'new content',
    version = version + 1
WHERE document_id = 42
  AND version = 7;
~~~

Nếu số hàng cập nhật bằng 1, ứng dụng đã ghi dựa trên phiên bản mong đợi. Nếu bằng 0, tài liệu đã được thay đổi bởi transaction khác hoặc không còn tồn tại; ứng dụng cần đọc lại, hợp nhất thay đổi hoặc báo xung đột.

### Deferred constraint

Một số hệ quản trị hỗ trợ trì hoãn kiểm tra một số constraint đến cuối transaction. Điều này hữu ích khi một chuỗi thay đổi tạm thời vi phạm ràng buộc nhưng trạng thái cuối cùng hợp lệ, chẳng hạn đổi hai giá trị có ràng buộc duy nhất. Khả năng và cú pháp phụ thuộc hệ quản trị; không phải mọi loại constraint đều có thể trì hoãn.

## 8. Chọn mức cô lập phù hợp

Mức cô lập cao hơn thường giảm các lịch thực thi bất ngờ nhưng có thể làm tăng chờ, abort và retry. Mức thấp hơn có thể tăng throughput nhưng yêu cầu ứng dụng hiểu rõ những bất thường được phép.

### Hướng dẫn lựa chọn

| Loại công việc | Cân nhắc |
|---|---|
| Đọc danh sách hoặc dashboard chấp nhận dữ liệu thay đổi giữa các câu lệnh | Read Committed có thể đủ. |
| Cập nhật một hàng bằng điều kiện trong cùng câu lệnh | Read Committed thường phù hợp, nhưng phải kiểm tra số hàng và quy tắc khóa của hệ quản trị. |
| Tính toán dựa trên nhiều hàng cần một snapshot ổn định | Repeatable Read hoặc snapshot isolation có thể phù hợp; kiểm tra nguy cơ write skew. |
| Duy trì bất biến phức tạp qua nhiều hàng | Serializable hoặc khóa tường minh/constraint phù hợp. |
| Tác vụ tài chính, tồn kho hoặc đặt chỗ | Thiết kế transaction và invariant cẩn thận; không chỉ chọn isolation level rồi giả định mọi lỗi đã được giải quyết. |

Không có một isolation level tốt nhất cho mọi truy vấn. Hãy bắt đầu từ bất biến cần bảo vệ, xác định các lịch đồng thời có thể vi phạm nó, sau đó chọn constraint, khóa, version check hoặc isolation phù hợp.

### Retry transaction bị abort

Ở mức Serializable hoặc trong hệ thống dùng optimistic concurrency, hệ quản trị có thể abort một transaction để bảo vệ tính đúng đắn. Ứng dụng cần:

1. Nhận diện lỗi có thể retry như deadlock victim hoặc serialization failure.
2. Rollback transaction hiện tại nếu nó chưa được hủy tự động.
3. Chờ một khoảng ngắn có jitter.
4. Chạy lại toàn bộ transaction từ đầu với dữ liệu mới.
5. Giới hạn số lần thử và ghi log khi vượt ngưỡng.

Không nên chỉ chạy lại câu lệnh cuối cùng nếu các bước trước đã dựa trên snapshot hoặc kết quả đọc cũ.

## 9. Ranh giới transaction và hiệu năng

Transaction quá ngắn có thể không bao trùm đủ các bước nghiệp vụ; transaction quá dài có thể giữ khóa, phiên bản dữ liệu và tài nguyên trong thời gian lâu, làm giảm throughput.

### Giữ transaction ngắn

- Chuẩn bị dữ liệu và xác thực đầu vào trước khi mở transaction nếu việc đó không phụ thuộc dữ liệu có thể thay đổi.
- Chỉ thực hiện các thao tác DB cần tính nguyên tử trong transaction.
- Không đợi người dùng xác nhận khi transaction đang mở.
- Tránh gọi HTTP, gửi email hoặc chờ message broker trong lúc giữ transaction/lock.
- Tạo chỉ mục phù hợp để giảm thời gian truy vấn và khóa.
- Commit hoặc rollback sớm khi đã xác định kết quả.

### Không chia transaction tùy tiện

Nếu chia một giao dịch chuyển tiền thành hai transaction riêng, hệ thống có thể commit phần trừ tiền rồi crash trước phần cộng tiền. Chỉ nên tách khi nghiệp vụ cho phép trạng thái trung gian và có cơ chế phục hồi, bù trừ hoặc workflow rõ ràng.

### Transaction dài và MVCC

Trong hệ quản trị dùng MVCC, transaction đọc snapshot cũ lâu có thể khiến phiên bản cũ chưa được dọn, làm tăng dung lượng lưu trữ và chi phí vacuum/cleanup. Transaction dài cũng có thể giữ khóa và làm các thao tác khác chờ. Theo dõi tuổi transaction, lock wait và dung lượng version là phần quan trọng của vận hành.

## 10. Transaction trong hệ thống phân tán

Transaction ACID truyền thống thường có phạm vi một cơ sở dữ liệu hoặc một transaction manager. Khi một nghiệp vụ đi qua nhiều dịch vụ và nhiều cơ sở dữ liệu độc lập, không thể mặc định một BEGIN/COMMIT cục bộ sẽ làm tất cả hệ thống cùng commit hoặc rollback.

### Two-Phase Commit (2PC)

Two-Phase Commit là giao thức phối hợp nhiều resource manager:

1. **Prepare phase:** coordinator yêu cầu các participant chuẩn bị commit và ghi đủ trạng thái cần thiết.
2. **Commit phase:** nếu tất cả participant báo sẵn sàng, coordinator ra lệnh commit; nếu có participant từ chối, coordinator ra lệnh abort.

2PC có thể cung cấp atomic commit giữa các participant hỗ trợ giao thức, nhưng cần coordinator và log bền vững. Trong một số lỗi mạng hoặc coordinator dừng, participant có thể phải chờ quyết định, giữ tài nguyên và làm giảm availability. 2PC không phải lựa chọn mặc định cho mọi kiến trúc microservice.

### Saga

Saga chia một quy trình dài thành các transaction cục bộ. Mỗi bước commit độc lập; nếu bước sau thất bại, hệ thống chạy các hành động bù trừ đã định nghĩa cho những bước trước.

Ví dụ:

1. Đặt giữ hàng.
2. Thu tiền.
3. Tạo vận đơn.
4. Nếu tạo vận đơn thất bại, hoàn tiền và giải phóng hàng theo quy tắc nghiệp vụ.

Saga không cung cấp rollback nguyên tử tức thời như transaction đơn cơ sở dữ liệu. Trong thời gian workflow chạy, các dịch vụ có thể quan sát trạng thái trung gian. Hành động bù trừ cũng có thể thất bại và cần retry/đối soát.

### Outbox và inbox

Transactional outbox ghi thay đổi nghiệp vụ và thông điệp cần phát vào cùng một transaction cục bộ. Dispatcher gửi thông điệp sau commit; nếu gửi lặp, consumer dùng inbox/deduplication để tránh áp dụng cùng một event nhiều lần.

Outbox/inbox giải quyết các cửa sổ lỗi giữa database và message broker, nhưng không tự biến mọi side effect bên ngoài thành một transaction ACID toàn cục.

## 11. Phục hồi sau crash

Khi tiến trình cơ sở dữ liệu dừng đột ngột, bộ nhớ đệm có thể chứa các trang đã thay đổi nhưng chưa ghi xuống đĩa. Khi khởi động lại, hệ quản trị cần xác định transaction nào đã commit và transaction nào chưa hoàn tất.

Với hệ thống dùng WAL, quá trình recovery thường:

- Đọc checkpoint gần nhất và log tiếp theo.
- Xác định transaction đã commit.
- Redo các thay đổi cần thiết của transaction đã commit nhưng data page chưa được ghi.
- Undo hoặc bỏ qua các thay đổi của transaction chưa commit theo cơ chế của hệ quản trị.
- Hoàn tất phục hồi trước khi cho phép workload bình thường theo chính sách.

### Checkpoint

Checkpoint ghi nhận một mốc phục hồi để hệ quản trị không phải quét toàn bộ log từ lúc hệ thống bắt đầu. Checkpoint không có nghĩa mọi transaction trước đó đều đã được ghi hết vào mọi data page; nó là mốc mà recovery có thể dùng cùng quy tắc WAL và log.

### Phân biệt crash recovery với backup

Crash recovery xử lý trạng thái nhất quán sau khi tiến trình hoặc máy chủ bị dừng. Backup và point-in-time recovery xử lý các tình huống như xóa nhầm, ghi sai đã commit, hỏng dữ liệu diện rộng hoặc cần khôi phục về thời điểm trước. Một hệ thống sản xuất cần cả hai.

## 12. Các hiểu lầm thường gặp

- **Cho rằng mỗi câu lệnh SQL là một transaction:** điều này chỉ đúng khi autocommit hoặc transaction được cấu hình như vậy; nhiều câu lệnh có thể thuộc một transaction tường minh.
- **Cho rằng atomicity tự bảo vệ mọi side effect:** email hoặc API bên ngoài không tự rollback cùng database.
- **Cho rằng consistency nghĩa là dữ liệu luôn giống nhau trên mọi replica:** consistency của ACID nói về bất biến giao dịch, không phải trực tiếp về replication.
- **Cho rằng constraint thay thế transaction:** constraint bảo vệ quy tắc cụ thể; transaction nhóm nhiều thay đổi thành một đơn vị.
- **Cho rằng Repeatable Read luôn giống nhau ở mọi hệ quản trị:** snapshot và phantom semantics có khác biệt triển khai.
- **Cho rằng MVCC loại bỏ mọi lock:** cập nhật, constraint, DDL và nhiều thao tác khác vẫn có thể cần khóa.
- **Cho rằng Serializable không bao giờ abort:** hệ quản trị có thể hủy transaction để duy trì lịch tuần tự hóa.
- **Cho rằng commit thành công đồng nghĩa dữ liệu được nhân bản đồng bộ:** durability và replication là hai cấu hình liên quan nhưng không đồng nhất.
- **Cho rằng WAL phải ghi mọi data page trước khi trả commit:** WAL cho phép ghi log bền vững trước, data page có thể được ghi sau.
- **Cho rằng backup thay thế WAL hoặc crash recovery:** backup phục vụ phục hồi dữ liệu ở phạm vi khác.
- **Cho rằng transaction phân tán luôn giống transaction trong một DB:** 2PC và saga có đặc tính, giới hạn và cách phục hồi khác nhau.

## 13. Quy trình thiết kế và kiểm tra một transaction

Khi thiết kế một nghiệp vụ có nhiều thao tác dữ liệu, hãy đi theo trình tự:

1. **Xác định bất biến:** dữ liệu phải đúng điều gì trước và sau giao dịch?
2. **Xác định ranh giới:** những thao tác nào bắt buộc cùng thành công?
3. **Đặt constraint:** dùng primary key, unique, foreign key, check và not null cho các quy tắc có thể thực thi ở DB.
4. **Chọn isolation:** xác định các transaction đồng thời có thể làm sai bất biến như thế nào.
5. **Xử lý xung đột:** dùng khóa, điều kiện update, version check hoặc serializable phù hợp.
6. **Xác định commit semantics:** ứng dụng chỉ báo thành công sau khi commit được xác nhận.
7. **Xử lý lỗi:** rollback khi có lỗi; retry toàn transaction với lỗi deadlock/serialization có thể retry.
8. **Xác định durability:** hiểu WAL, synchronous commit, replication và cấu hình lưu trữ.
9. **Kiểm thử sự cố:** dừng tiến trình giữa các bước, gây xung đột đồng thời và kiểm tra trạng thái sau recovery.
10. **Theo dõi vận hành:** giám sát transaction dài, lock wait, deadlock, rollback, log flush và lỗi commit.

Các bài kiểm thử quan trọng gồm:

- Cố ý làm bước thứ hai của giao dịch chuyển tiền thất bại; xác minh bước thứ nhất cũng không được giữ lại.
- Chạy hai giao dịch rút tiền đồng thời; xác minh số dư và lịch sử giao dịch không mâu thuẫn.
- Tạo deadlock có kiểm soát; xác minh hệ quản trị chọn nạn nhân và ứng dụng retry đúng.
- Dừng cơ sở dữ liệu trong lúc ghi; khởi động lại và kiểm tra transaction đã commit/chưa commit.
- Thử đọc từ replica sau commit; xác minh hành vi phù hợp với mô hình consistency của hệ thống.

## 14. Tự kiểm tra mức độ hiểu

1. Vì sao chuyển tiền cần nằm trong một transaction thay vì hai câu lệnh độc lập?
2. Atomicity khác consistency ở điểm nào?
3. Constraint nào phù hợp để bảo đảm số dư không âm?
4. Vì sao kiểm tra số dư trong ứng dụng rồi mới cập nhật có thể tạo race condition?
5. Dirty read và non-repeatable read khác nhau thế nào?
6. Lost update xảy ra trong lịch thực thi nào?
7. Write skew có thể vi phạm bất biến dù hai transaction ghi các hàng khác nhau ra sao?
8. Serializable bảo đảm điều gì và vì sao transaction vẫn có thể bị abort?
9. MVCC giúp reader và writer giảm chặn nhau như thế nào? Vì sao MVCC không tự bảo đảm serializable?
10. Deadlock hình thành từ chu trình chờ nào? Có thể giảm nguy cơ bằng cách nào?
11. Vì sao WAL phải được ghi bền vững trước khi data page được ghi theo thứ tự cần thiết?
12. Checkpoint có vai trò gì trong crash recovery?
13. Vì sao commit đồng bộ và commit bất đồng bộ có mức durability khác nhau?
14. Backup khác crash recovery ở mục tiêu nào?
15. 2PC và saga khác nhau ra sao về atomic commit và trạng thái trung gian?

Nếu có thể xác định bất biến, chọn ranh giới transaction, giải thích bốn thuộc tính ACID và dự đoán điều gì xảy ra khi có xung đột hoặc crash, bạn đã nắm được nền tảng để thiết kế thao tác dữ liệu an toàn.

## Kết luận

Transaction gom các thao tác dữ liệu liên quan thành một đơn vị có thể commit hoặc rollback. Atomicity ngăn trạng thái chỉ được cập nhật một phần; consistency giữ các bất biến và constraint; isolation kiểm soát ảnh hưởng giữa các giao dịch đồng thời; durability bảo vệ kết quả đã commit trước những sự cố nằm trong phạm vi cấu hình.

Các bảo đảm này được triển khai bằng transaction manager, constraint, khóa hoặc MVCC, log ghi trước và quy trình phục hồi. Ứng dụng cần chọn isolation level theo bất biến, giữ transaction ngắn, xử lý deadlock/serialization failure bằng retry toàn bộ transaction và hiểu rõ cấu hình commit/replication. Khi nghiệp vụ vượt qua nhiều dịch vụ, 2PC, saga và outbox có những đặc tính riêng; không thể giả định một transaction cục bộ sẽ tự bao trùm toàn hệ thống.
