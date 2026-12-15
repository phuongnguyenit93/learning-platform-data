# Chờ khóa, hết thời gian chờ và bế tắc (deadlock)

> **Chương:** Truy cập đồng thời  
> **Mô-đun:** DATABASE_FUNDAMENTALS

Trong một cửa hàng trực tuyến, hai nhân viên cùng xử lý đơn hàng có thể cần cập nhật một sản phẩm. Một giao dịch đang giữ khóa trên hàng tồn kho; giao dịch khác phải chờ. Nếu giao dịch đầu hoàn tất sớm, giao dịch thứ hai tiếp tục bình thường. Nhưng nếu giao dịch đầu mở quá lâu, yêu cầu phía sau có thể chờ đến mức ứng dụng hết thời gian cho phép. Một tình huống phức tạp hơn xảy ra khi giao dịch A giữ khóa mà B cần, đồng thời B giữ khóa mà A cần: cả hai chờ lẫn nhau và không thể tự tiếp tục. Đó là **bế tắc (deadlock)**.

Ba khái niệm cần phân biệt:

- **Chờ khóa (lock wait):** một giao dịch cần khóa đang được giao dịch khác giữ, nên phải đợi.
- **Hết thời gian chờ (timeout):** hệ thống hủy hoặc ngắt một thao tác vì đã chờ hoặc chạy quá giới hạn được cấu hình.
- **Bế tắc (deadlock):** tồn tại một vòng chờ khóa; không giao dịch nào trong vòng có thể tiến lên nếu không có một giao dịch bị hủy hoặc giải phóng khóa.

Không phải mọi lần chờ khóa đều là deadlock. Chờ ngắn có thể là hoạt động bình thường để bảo vệ dữ liệu. Timeout là **giới hạn thời gian**, còn deadlock là **quan hệ phụ thuộc khóa tạo thành chu trình**. Hiểu đúng sự khác nhau giúp người phát triển chọn cách xử lý, retry và thiết kế giao dịch an toàn.

Bài học sử dụng **PostgreSQL** làm ví dụ chính, đồng thời nêu khác biệt đáng chú ý ở MySQL/InnoDB, SQL Server, Oracle Database và SQLite. Nội dung thuộc mô-đun **DATABASE_FUNDAMENTALS**, liên hệ với giao dịch, ACID, khóa và ràng buộc toàn vẹn, SQL, chỉ mục, kết nối và vận hành DBMS.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao một giao dịch phải chờ khóa và phân biệt chờ khóa với deadlock.
2. Mô tả chu trình chờ bằng đồ thị và nhận diện điều kiện hình thành deadlock.
3. Tái hiện lock wait và deadlock bằng hai phiên SQL trong PostgreSQL.
4. Phân biệt `lock_timeout`, `statement_timeout`, `deadlock_timeout` và thời gian timeout ở client.
5. Nhận biết hậu quả của timeout hoặc deadlock đối với câu lệnh và toàn bộ giao dịch.
6. Dùng metadata như `pg_stat_activity`, `pg_locks` và `pg_blocking_pids()` để điều tra.
7. Giảm nguy cơ chờ lâu/deadlock bằng thứ tự khóa nhất quán, giao dịch ngắn và cập nhật có điều kiện.
8. Thiết kế retry có giới hạn, idempotency và ghi log phù hợp.
9. Nhận biết các khác biệt về timeout/deadlock giữa những DBMS phổ biến.

## 1. Khóa và chờ khóa là gì?

### 1.1. Tại sao DBMS cần khóa?

Nhiều giao dịch có thể cùng đọc và cập nhật dữ liệu. Nếu không có cơ chế phối hợp, hai phiên có thể ghi đè kết quả của nhau hoặc làm hỏng bất biến nghiệp vụ.

Ví dụ, một sản phẩm còn 1 chiếc. Hai khách cùng đặt chiếc cuối cùng. Nếu cả hai phiên đều đọc 1 trước khi phiên nào ghi, rồi cùng trừ 1 theo cách không được bảo vệ, hệ thống có nguy cơ ghi nhận hai đơn cho cùng một chiếc.

DBMS sử dụng **khóa (lock)** và những cơ chế đồng thời khác để điều phối truy cập. Tùy loại thao tác, hệ quản trị có thể khóa hàng, bảng, trang dữ liệu, metadata hoặc tài nguyên khác. Trong PostgreSQL, `UPDATE` lấy khóa trên hàng được cập nhật và các khóa ở mức quan hệ; nhiều thao tác đọc thông thường không chặn cập nhật hàng theo cách khóa đọc/ghi truyền thống vì PostgreSQL dùng MVCC.

Khóa bảo vệ dữ liệu trong thời gian cần thiết. Khi giao dịch commit hoặc rollback, nhiều khóa giao dịch được giải phóng.

### 1.2. Chờ khóa (lock wait)

Giả sử:

- Phiên A bắt đầu giao dịch và cập nhật hàng sản phẩm 101.
- Phiên B cũng muốn cập nhật hàng sản phẩm 101.
- A chưa commit/rollback nên vẫn giữ khóa xung đột với thao tác của B.

Khi đó B phải **chờ**. Nếu A kết thúc sau một thời gian ngắn, B được tiếp tục. Đây là chờ khóa bình thường, chưa phải deadlock.

```mermaid
sequenceDiagram
    participant A as Phiên A
    participant DB as DBMS
    participant B as Phiên B
    A->>DB: BEGIN
    A->>DB: UPDATE product 101
    DB-->>A: Cập nhật, giữ khóa hàng
    B->>DB: UPDATE product 101
    DB-->>B: Chờ khóa của A
    A->>DB: COMMIT
    DB-->>B: Được tiếp tục
    DB-->>B: UPDATE hoàn tất
```

Chờ khóa có thể do:

- Một giao dịch cập nhật cùng hàng chưa kết thúc.
- Một câu lệnh khóa bảng đang chạy.
- DDL cần khóa metadata hoặc khóa bảng mạnh.
- Một giao dịch giữ khóa lâu vì ứng dụng chưa commit/rollback.
- Nhiều giao dịch truy cập tài nguyên theo cách tạo tranh chấp.

**Không phải cứ có chờ là thiết kế sai.** Một chút chờ có thể là chi phí cần thiết để đảm bảo cập nhật đúng. Vấn đề xuất hiện khi thời gian chờ quá dài, số lượng giao dịch bị chặn tăng hoặc độ trễ vượt yêu cầu dịch vụ.

### 1.3. Chờ khóa khác với truy vấn chạy chậm

Một câu SQL chạy lâu có thể do nhiều nguyên nhân:

- Đọc quá nhiều hàng hoặc thiếu chỉ mục.
- JOIN, sắp xếp hoặc tổng hợp tốn CPU/bộ nhớ.
- Chờ I/O hoặc tài nguyên hệ thống.
- Chờ khóa từ giao dịch khác.
- Chờ kết nối hoặc tài nguyên bên ngoài ứng dụng.

**Lock wait** là một nguyên nhân cụ thể. Muốn xử lý đúng, phải xác định truy vấn đang chờ gì thay vì chỉ tăng timeout hoặc thêm chỉ mục một cách phỏng đoán.

## 2. Timeout: giới hạn thời gian chờ hoặc thực thi

**Timeout** là chính sách giới hạn thời gian. Khi vượt giới hạn, client, driver hoặc DBMS có thể hủy câu lệnh, hủy giao dịch hoặc đóng kết nối tùy loại timeout và sản phẩm.

Cần phân biệt các loại:

| Loại timeout | Giới hạn điều gì? | Ví dụ |
|---|---|---|
| **Lock wait timeout** | Thời gian chờ lấy khóa | Không chờ khóa hàng quá 2 giây |
| **Statement/query timeout** | Tổng thời gian một câu lệnh được phép chạy | Một truy vấn không chạy quá 10 giây |
| **Transaction timeout** | Thời gian một giao dịch được phép tồn tại | Không để transaction mở quá lâu |
| **Client/request timeout** | Thời gian ứng dụng chờ kết quả từ DBMS | API phải trả kết quả trong 5 giây |
| **Idle-in-transaction timeout** | Thời gian kết nối ở trong transaction nhưng không chạy câu lệnh | Ngắt phiên bỏ quên transaction |

Các giới hạn có thể chồng lấn. Ví dụ client đặt request timeout 5 giây, DBMS đặt statement timeout 8 giây và lock timeout 2 giây. Nếu câu lệnh bị chặn khóa quá 2 giây, lock timeout có thể xảy ra trước; nếu không chờ khóa nhưng chạy quá 5 giây, client có thể ngắt yêu cầu trước khi DBMS đạt statement timeout.

**Timeout ở client không đảm bảo DBMS đã dừng câu lệnh.** Driver cần gửi tín hiệu hủy và xử lý kết nối đúng cách; nếu kết nối mất, kết quả commit có thể không rõ.

## 3. PostgreSQL: các timeout thường gặp

PostgreSQL cung cấp một số tham số cấu hình liên quan đến chờ khóa và thời gian thực thi. Chúng có phạm vi và ý nghĩa khác nhau.

### 3.1. lock_timeout

`lock_timeout` giới hạn thời gian một câu lệnh được phép chờ để lấy khóa. Nếu thời gian chờ vượt ngưỡng, PostgreSQL hủy câu lệnh với lỗi timeout khóa.

Ví dụ đặt 2 giây cho phiên hiện tại:

```sql
SET lock_timeout = '2s';
SHOW lock_timeout;
```

Có thể đặt cục bộ cho một transaction:

```sql
BEGIN;
SET LOCAL lock_timeout = '2s';

UPDATE products
SET stock_qty = stock_qty - 1
WHERE product_id = 101;

COMMIT;
```

`SET LOCAL` chỉ có hiệu lực trong transaction hiện tại; sau khi transaction kết thúc, giá trị phiên trước đó được khôi phục.

Nếu `lock_timeout` xảy ra bên trong explicit transaction PostgreSQL, câu lệnh lỗi làm transaction chuyển sang trạng thái aborted. Ứng dụng cần rollback toàn bộ hoặc quay lại savepoint phù hợp trước khi tiếp tục. Không được bắt lỗi ở tầng ứng dụng rồi gửi câu SQL tiếp theo như thể transaction vẫn bình thường.

### 3.2. statement_timeout

`statement_timeout` giới hạn tổng thời gian thực thi một câu lệnh. Thời gian này bao gồm cả thời gian chờ khóa.

```sql
SET statement_timeout = '10s';
SHOW statement_timeout;
```

Nếu câu lệnh bị chờ khóa 3 giây rồi tiếp tục chạy thêm 8 giây, tổng thời gian vượt 10 giây và statement timeout có thể kích hoạt.

Trong PostgreSQL, nếu `statement_timeout` ngắn hơn hoặc bằng `lock_timeout`, timeout câu lệnh có thể xảy ra trước khi lock timeout có cơ hội phát huy. Đặt các ngưỡng cần có chủ đích để lỗi phản ánh nguyên nhân hữu ích.

### 3.3. deadlock_timeout

`deadlock_timeout` **không phải thời hạn tối đa một truy vấn được chờ khóa**. Đây là khoảng thời gian PostgreSQL chờ trước khi chạy kiểm tra deadlock sau khi một tiến trình bắt đầu chờ khóa.

Ví dụ xem cấu hình:

```sql
SHOW deadlock_timeout;
```

Giá trị mặc định thường là 1 giây trong PostgreSQL, nhưng có thể thay đổi theo cấu hình. Khi vượt thời gian này, PostgreSQL kiểm tra xem có chu trình chờ khóa hay không. Nếu phát hiện deadlock, nó hủy một giao dịch làm nạn nhân để phá chu trình.

Nếu không có deadlock, phiên tiếp tục chờ cho đến khi khóa được giải phóng hoặc một timeout khác kích hoạt.

**Không nên giảm `deadlock_timeout` chỉ để làm cho mọi lock wait hết nhanh hơn.** Việc kiểm tra deadlock thường xuyên hơn có thể tăng chi phí; tham số này không thay thế `lock_timeout` hay `statement_timeout`.

### 3.4. idle_in_transaction_session_timeout

Một ứng dụng có thể mở transaction, chạy một câu lệnh rồi chờ người dùng hoặc gọi dịch vụ mạng trước khi tiếp tục. Trong thời gian đó, transaction vẫn mở dù không chạy SQL và có thể giữ khóa/snapshot.

PostgreSQL có tham số:

```sql
SHOW idle_in_transaction_session_timeout;
SET idle_in_transaction_session_timeout = '60s';
```

Tham số này giới hạn thời gian một phiên ở trạng thái **idle trong transaction**. Nó giúp giảm tác hại của transaction bị bỏ quên, nhưng không thay thế thiết kế transaction ngắn và quản lý kết nối đúng cách.

### 3.5. Tóm tắt bốn tham số

| Tham số PostgreSQL | Ý nghĩa | Không nên nhầm với |
|---|---|---|
| `lock_timeout` | Giới hạn thời gian chờ lấy khóa | Tổng thời gian câu lệnh |
| `statement_timeout` | Giới hạn thời gian một câu lệnh | Thời gian sống của toàn transaction |
| `deadlock_timeout` | Chờ trước khi kiểm tra deadlock | Hạn cuối để hủy mọi lock wait |
| `idle_in_transaction_session_timeout` | Giới hạn thời gian idle trong transaction | Thời gian chạy SQL |

## 4. Deadlock: khi các giao dịch chờ lẫn nhau

**Deadlock** xảy ra khi một tập giao dịch tạo thành chu trình phụ thuộc khóa. Mỗi giao dịch giữ một tài nguyên mà giao dịch kế tiếp cần, và đang chờ tài nguyên do giao dịch trước giữ.

### 4.1. Ví dụ hai phiên khóa hai hàng theo thứ tự ngược

Có hai tài khoản:

```sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    balance NUMERIC(18,2) NOT NULL
        CHECK (balance >= 0)
);

INSERT INTO accounts (account_id, balance)
VALUES (1, 500000), (2, 300000);
```

Mở hai kết nối SQL riêng biệt.

**Phiên A:**

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 10000
WHERE account_id = 1;
-- A giữ khóa hàng account_id = 1.
```

**Phiên B:**

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 20000
WHERE account_id = 2;
-- B giữ khóa hàng account_id = 2.
```

Bây giờ A muốn cập nhật tài khoản 2:

**Phiên A:**

```sql
UPDATE accounts
SET balance = balance + 10000
WHERE account_id = 2;
-- A phải chờ khóa do B đang giữ.
```

Sau đó B muốn cập nhật tài khoản 1:

**Phiên B:**

```sql
UPDATE accounts
SET balance = balance + 20000
WHERE account_id = 1;
-- B phải chờ khóa do A đang giữ.
```

Lúc này:

- A giữ khóa hàng 1 và chờ hàng 2.
- B giữ khóa hàng 2 và chờ hàng 1.
- A không thể tiếp tục trước khi B giải phóng khóa.
- B không thể tiếp tục trước khi A giải phóng khóa.

Đây là deadlock.

### 4.2. Đồ thị chờ (wait-for graph)

```mermaid
flowchart LR
    A["Giao dịch A\nGiữ khóa hàng 1"]
    B["Giao dịch B\nGiữ khóa hàng 2"]
    A -->|"Chờ khóa hàng 2"| B
    B -->|"Chờ khóa hàng 1"| A
```

Mũi tên `A → B` nghĩa là A đang chờ tài nguyên do B giữ. Khi có chu trình `A → B → A`, ta có deadlock.

### 4.3. DBMS xử lý deadlock như thế nào?

DBMS có thể phát hiện chu trình bằng cách theo dõi quan hệ chờ khóa. Khi phát hiện deadlock, nó thường chọn một giao dịch làm **victim** (nạn nhân), hủy giao dịch đó để giải phóng khóa; giao dịch còn lại có thể tiếp tục sau khi khóa được giải phóng.

Trong PostgreSQL, một trong các phiên sẽ nhận lỗi deadlock, thường có SQLSTATE `40P01`. Transaction bị chọn làm nạn nhân không được commit các thay đổi đang mở. Ứng dụng cần rollback trạng thái kết nối nếu cần và quyết định có retry toàn bộ giao dịch hay trả lỗi nghiệp vụ.

**Không thể dự đoán chắc phiên nào sẽ bị chọn** chỉ từ thứ tự câu lệnh. Thiết kế phải xử lý lỗi ở cả hai phía.

### 4.4. Deadlock không giống lock wait timeout

| Tiêu chí | Lock wait | Deadlock |
|---|---|---|
| Quan hệ khóa | Một phiên chờ phiên khác | Có chu trình chờ |
| Có thể tự tiến lên? | Có, nếu phiên giữ khóa kết thúc | Không, nếu không có giao dịch bị hủy/giải phóng |
| DBMS cần phát hiện chu trình? | Không nhất thiết | Có |
| Hành động phổ biến | Chờ, hoặc hủy khi timeout | Chọn victim và hủy để phá chu trình |
| Mã lỗi PostgreSQL thường gặp | `55P03` với lock not available/lock timeout tùy ngữ cảnh | `40P01` |

Mã lỗi chính xác và phạm vi rollback cần được kiểm tra theo DBMS. Đừng chỉ nhìn thông báo “timeout” ở ứng dụng rồi kết luận đó là deadlock.

## 5. Tái hiện deadlock và phục hồi trong PostgreSQL

### 5.1. Thực hiện theo hai phiên

Để quan sát deadlock, cần hai kết nối độc lập đến cùng database. Chạy tuần tự toàn bộ lệnh A rồi toàn bộ lệnh B trong một cửa sổ duy nhất sẽ không tạo ra tình huống cạnh tranh như mong muốn.

Trình tự:

1. Phiên A chạy `BEGIN` và cập nhật tài khoản 1.
2. Phiên B chạy `BEGIN` và cập nhật tài khoản 2.
3. Phiên A chạy cập nhật tài khoản 2 và bắt đầu chờ.
4. Phiên B chạy cập nhật tài khoản 1.
5. PostgreSQL phát hiện chu trình và hủy một transaction.

Trong phiên bị hủy, thông báo có thể gần giống:

```text
ERROR: deadlock detected
SQLSTATE: 40P01
DETAIL: Process ... waits for ...
        Process ... waits for ...
HINT: See server log for query details.
```

Thông tin chi tiết phụ thuộc phiên bản, cấu hình log và truy vấn gây deadlock.

### 5.2. Sau deadlock, không tiếp tục transaction như bình thường

Trong PostgreSQL, transaction bị hủy do deadlock đi vào trạng thái lỗi. Ứng dụng cần rollback hoặc kết thúc transaction theo cách driver/DBMS yêu cầu trước khi dùng lại kết nối.

Ví dụ ở tầng SQL, sau khi nhận lỗi trong explicit transaction:

```sql
ROLLBACK;
```

Sau đó đọc lại số dư:

```sql
SELECT account_id, balance
FROM accounts
WHERE account_id IN (1, 2)
ORDER BY account_id;
```

Không giả định một phần thao tác trước deadlock đã được commit. Các thay đổi chưa commit của transaction bị hủy được rollback.

### 5.3. Retry phải là toàn bộ đơn vị nghiệp vụ

Nếu ứng dụng quyết định retry sau `40P01`, hãy retry **toàn bộ giao dịch** từ đầu, không chỉ câu lệnh cuối cùng. Các dữ liệu đọc trước đó có thể đã thay đổi trong lúc transaction cũ chạy.

Một chính sách retry an toàn thường có:

- Chỉ retry những lỗi có thể phục hồi, ví dụ deadlock hoặc serialization failure.
- Số lần retry giới hạn.
- Backoff có jitter để các phiên không lập tức va chạm lại.
- Mỗi lần retry mở transaction mới và đọc lại trạng thái nguồn.
- Idempotency key hoặc ràng buộc duy nhất để tránh thực hiện nghiệp vụ hai lần.
- Ghi log số lần retry, SQLSTATE, thời gian chờ và định danh giao dịch.

Không retry vô hạn; nếu deadlock lặp lại, cần sửa thiết kế truy cập khóa.

## 6. Nguyên nhân thường gặp của chờ khóa kéo dài

### 6.1. Transaction mở lâu

Một transaction cập nhật hàng rồi giữ kết nối mở trong lúc ứng dụng gọi API, chờ người dùng hoặc xử lý tệp lớn. Những giao dịch khác cần cùng hàng sẽ phải chờ.

**Cách xử lý:** chỉ mở transaction ngay trước nhóm thao tác cần nguyên tử; không giữ transaction trong lúc làm việc ngoài DBMS; đảm bảo mọi nhánh commit/rollback.

### 6.2. Cập nhật nhiều hàng theo thứ tự không nhất quán

Hai quy trình cùng cập nhật tài khoản 1 và 2 nhưng một quy trình khóa 1 trước, quy trình còn lại khóa 2 trước. Đây là mẫu dễ tạo deadlock.

**Cách xử lý:** chuẩn hóa thứ tự truy cập, ví dụ luôn xử lý theo `account_id` tăng dần. Nếu cần cập nhật nhiều hàng, truy vấn/lấy khóa theo cùng thứ tự ở mọi luồng.

### 6.3. Truy vấn cập nhật phạm vi quá rộng

Một câu `UPDATE` thiếu điều kiện chọn lọc hoặc quét nhiều hàng có thể khóa nhiều hàng hơn dự kiến, làm tăng xác suất chờ và deadlock.

**Cách xử lý:** kiểm tra điều kiện `WHERE`, dùng chỉ mục phù hợp, giới hạn phạm vi cập nhật và xem kế hoạch truy vấn. Chỉ mục có thể giảm thời gian tìm hàng nhưng không tự giải quyết mọi xung đột khóa.

### 6.4. Khóa bảng hoặc DDL

Một số lệnh DDL cần khóa mạnh trên bảng hoặc metadata. Ví dụ thêm cột, đổi cấu trúc, tạo/chỉnh chỉ mục có thể chặn hoặc bị chặn bởi truy vấn khác tùy DBMS và tùy lệnh.

**Cách xử lý:** triển khai migration trong cửa sổ phù hợp; kiểm tra chế độ khóa của lệnh cụ thể; đặt timeout bảo vệ; tránh chạy DDL nặng vào giờ cao điểm nếu có thể.

### 6.5. Khóa theo quan hệ phụ thuộc

Một thao tác trên bảng con có thể cần khóa/kiểm tra ở bảng cha do khóa ngoại, trigger hoặc logic nghiệp vụ. Nhìn riêng câu SQL có thể không thấy hết tài nguyên đang tranh chấp.

**Cách xử lý:** xem xét toàn bộ quan hệ FK, trigger, cascade và thứ tự truy cập khi phân tích deadlock. Không chỉ phân tích câu lệnh cuối cùng trong log.

### 6.6. Giao dịch đọc rồi ghi theo giả định cũ

Ứng dụng đọc số dư hoặc tồn kho, xử lý ở ngoài DBMS rồi ghi lại giá trị đã tính. Trong lúc đó, phiên khác có thể đã cập nhật. Nếu không dùng khóa, điều kiện phiên bản hoặc cập nhật nguyên tử, kết quả có thể ghi đè thay đổi mới.

**Cách xử lý:** dùng cập nhật có điều kiện như `UPDATE ... WHERE stock_qty >= requested_qty`, khóa hàng khi cần, version column/optimistic locking hoặc isolation level phù hợp.

## 7. Giảm deadlock bằng thứ tự khóa nhất quán

Một trong những biện pháp hiệu quả là mọi giao dịch truy cập cùng tập tài nguyên theo **một thứ tự toàn cục nhất quán**.

### 7.1. Cập nhật tài khoản theo ID tăng dần

Thay vì viết hai câu cập nhật với thứ tự thay đổi theo hướng chuyển tiền, ứng dụng có thể khóa hai hàng theo ID tăng dần trước:

```sql
BEGIN;

SELECT account_id, balance
FROM accounts
WHERE account_id IN (1, 2)
ORDER BY account_id
FOR UPDATE;

-- Sau khi khóa và kiểm tra đủ điều kiện,
-- thực hiện cập nhật cả hai tài khoản.

COMMIT;
```

Nếu tất cả luồng chuyển tiền đều khóa hàng theo thứ tự `account_id` tăng dần, chúng ít có khả năng tạo chu trình do lấy khóa ngược thứ tự.

**Lưu ý:** câu `SELECT ... FOR UPDATE` khóa các hàng được chọn. Cần kiểm tra đủ hàng đã tìm thấy và số dư trước khi cập nhật. Mọi luồng ghi khác cũng phải tôn trọng quy tắc thứ tự nếu muốn giảm deadlock hiệu quả.

### 7.2. Thứ tự khóa phải bao phủ mọi bảng liên quan

Nếu quy trình đặt đơn truy cập `orders`, `inventory`, `payments` và `customers`, hãy thống nhất thứ tự truy cập các nhóm tài nguyên đó. Nếu một quy trình khóa inventory trước order, còn quy trình khác khóa order trước inventory, vẫn có thể tạo chu trình dù từng bảng riêng đã có thứ tự.

Thứ tự khóa không nhất thiết là thứ tự bảng theo tên; nó phải được **định nghĩa, ghi lại và áp dụng nhất quán** ở mọi đường ghi.

### 7.3. Cập nhật nguyên tử thay cho đọc rồi ghi

Với tồn kho, câu lệnh:

```sql
UPDATE inventory
SET stock_qty = stock_qty - 2
WHERE product_id = 101
  AND stock_qty >= 2
RETURNING stock_qty;
```

thực hiện kiểm tra và giảm tồn kho trong một thao tác cập nhật có điều kiện. Nếu không có hàng trả về, ứng dụng biết không thể trừ theo điều kiện hiện tại (hoặc không tìm thấy sản phẩm). Cần phân biệt hai trường hợp nếu nghiệp vụ cần thông báo khác nhau.

Cách này tránh mẫu đọc tồn kho, tính ở ứng dụng rồi ghi đè một giá trị cũ. Nó không loại bỏ mọi deadlock nếu giao dịch còn cập nhật nhiều hàng/bảng khác, nhưng giảm một số cửa sổ tranh chấp.

## 8. Timeout trong PostgreSQL: thực hành và xử lý lỗi

### 8.1. Dùng SET LOCAL cho một giao dịch cụ thể

Ví dụ đặt giới hạn chờ khóa 1 giây cho một thao tác quan trọng:

```sql
BEGIN;

SET LOCAL lock_timeout = '1s';
SET LOCAL statement_timeout = '5s';

UPDATE inventory
SET stock_qty = stock_qty - 1
WHERE product_id = 101
  AND stock_qty > 0
RETURNING stock_qty;

COMMIT;
```

Ứng dụng phải kiểm tra số hàng trả về trước khi commit. Nếu lỗi timeout hoặc điều kiện không đạt, rollback theo trạng thái transaction; không commit một nghiệp vụ chưa hoàn chỉnh.

### 8.2. Quay lại savepoint sau lock timeout

Trong PostgreSQL, lỗi câu lệnh bên trong transaction block làm transaction aborted. Nếu muốn tiếp tục giao dịch sau lỗi có thể dự đoán, hãy đặt savepoint trước thao tác có rủi ro:

```sql
BEGIN;

SAVEPOINT before_inventory_lock;
SET LOCAL lock_timeout = '1s';

-- Giả sử câu lệnh sau bị lock timeout.
UPDATE inventory
SET stock_qty = stock_qty - 1
WHERE product_id = 101
  AND stock_qty > 0;

-- Ứng dụng bắt lỗi lock timeout rồi gửi:
ROLLBACK TO SAVEPOINT before_inventory_lock;

-- Sau khi rollback tới savepoint, transaction có thể tiếp tục
-- nếu không có lỗi khác.
ROLLBACK;
```

Đoạn này minh họa cấu trúc; ứng dụng cần **bắt lỗi ở driver**, không thể chạy tiếp các câu lệnh sau một câu SQL đã lỗi trong cùng transaction nếu chưa rollback về savepoint. Lệnh `SET LOCAL` sau savepoint cũng bị hoàn tác theo rollback tới savepoint, nên nếu muốn giữ timeout cục bộ cho phần tiếp theo, cần đặt lại sau khi rollback tới savepoint.

Trong nhiều nghiệp vụ, cách đơn giản và an toàn hơn là rollback toàn bộ transaction rồi retry với transaction mới.

### 8.3. Phân biệt timeout DBMS và timeout client

Giả sử:

- `lock_timeout = 2s`.
- `statement_timeout = 8s`.
- Client request timeout = 5s.

Nếu câu lệnh bị chặn khóa quá 2 giây, DBMS trả lỗi lock timeout trước. Nếu không bị khóa nhưng truy vấn chạy hơn 5 giây, client có thể ngắt yêu cầu trước khi DBMS chạm mốc 8 giây. Kết nối có thể cần kiểm tra trạng thái trước khi tái sử dụng.

Không đặt timeout client ngắn đến mức ứng dụng bỏ cuộc trong khi DBMS vẫn tiếp tục xử lý mà không có cơ chế cancel/cleanup đúng.

## 9. Điều tra lock wait và deadlock trong PostgreSQL

Khi hệ thống chậm, cần trả lời:

- Phiên nào đang chờ?
- Phiên nào đang chặn?
- Chúng đang chạy câu SQL nào?
- Transaction bắt đầu từ khi nào?
- Có vòng chờ hay chỉ một phiên giữ khóa lâu?
- Lỗi xuất hiện một lần hay lặp lại?

### 9.1. Tìm phiên đang chờ khóa

PostgreSQL cung cấp `pg_stat_activity` để xem hoạt động phiên:

```sql
SELECT
    pid,
    usename,
    application_name,
    state,
    wait_event_type,
    wait_event,
    now() - query_start AS query_age,
    now() - xact_start AS transaction_age,
    left(query, 300) AS query_text
FROM pg_stat_activity
WHERE wait_event_type = 'Lock'
ORDER BY xact_start NULLS LAST;
```

Các trường hữu ích:

- `pid`: mã tiến trình PostgreSQL.
- `state`: trạng thái phiên, ví dụ active hoặc idle in transaction.
- `wait_event_type` = `Lock`: đang chờ một loại khóa.
- `wait_event`: loại sự kiện chờ chi tiết.
- `query_age`: thời gian kể từ lúc câu lệnh bắt đầu.
- `transaction_age`: thời gian kể từ khi transaction bắt đầu.
- `query_text`: câu lệnh gần nhất/đang chạy theo ngữ cảnh phiên.

Quyền quan sát đầy đủ truy vấn của phiên khác phụ thuộc quyền như `pg_read_all_stats` hoặc quyền quản trị. Cần bảo vệ kết quả vì câu SQL có thể chứa dữ liệu nhạy cảm.

### 9.2. Tìm phiên đang chặn

PostgreSQL có hàm `pg_blocking_pids(pid)`:

```sql
SELECT
    a.pid AS waiting_pid,
    pg_blocking_pids(a.pid) AS blocking_pids,
    a.wait_event_type,
    a.wait_event,
    now() - a.query_start AS waiting_for,
    left(a.query, 200) AS waiting_query
FROM pg_stat_activity AS a
WHERE a.wait_event_type = 'Lock';
```

Hàm này trả về PID của các tiến trình đang chặn tiến trình được chỉ định theo trạng thái khóa tại thời điểm gọi. Có thể nối PID đó trở lại `pg_stat_activity` để xem câu lệnh và thời gian transaction của phiên chặn.

### 9.3. Xem các yêu cầu khóa

```sql
SELECT
    l.pid,
    l.locktype,
    l.mode,
    l.granted,
    l.relation::regclass AS relation_name,
    l.transactionid
FROM pg_locks AS l
ORDER BY l.granted, l.pid, l.locktype;
```

`pg_locks` cho biết khóa được giữ hoặc đang yêu cầu. Không phải mọi khóa đều có thể ánh xạ thành tên bảng đơn giản; `relation` có thể `NULL` với loại khóa không gắn trực tiếp một relation. Việc phân tích thường cần kết hợp `pg_stat_activity` và `pg_blocking_pids()`.

### 9.4. Tìm transaction idle trong khi vẫn mở

```sql
SELECT
    pid,
    usename,
    application_name,
    now() - xact_start AS transaction_age,
    state,
    left(query, 200) AS last_query
FROM pg_stat_activity
WHERE state = 'idle in transaction'
ORDER BY xact_start;
```

Một phiên `idle in transaction` có thể đang giữ khóa từ câu lệnh trước, dù hiện không chạy SQL. Đây là dấu hiệu cần điều tra code ứng dụng, connection pool và nhánh xử lý lỗi.

### 9.5. Log deadlock và lỗi timeout

Quản trị viên có thể cấu hình log để thu thập thông tin deadlock, thời lượng câu lệnh hoặc câu lệnh chờ lâu. Ví dụ, PostgreSQL có tham số `log_lock_waits` để ghi log khi một phiên chờ khóa lâu hơn `deadlock_timeout`.

```sql
SHOW log_lock_waits;
SHOW log_min_error_statement;
SHOW deadlock_timeout;
```

Các tham số ghi log và quyền xem log phụ thuộc cấu hình máy chủ. Không bật log toàn bộ câu SQL một cách thiếu kiểm soát vì log có thể chứa thông tin nhạy cảm và tạo tải/dung lượng lớn.

### 9.6. Cancel hay terminate một phiên?

PostgreSQL có hàm quản trị:

- `pg_cancel_backend(pid)` gửi yêu cầu hủy câu lệnh đang chạy.
- `pg_terminate_backend(pid)` kết thúc phiên backend.

Đây là hành động vận hành có tác động mạnh, cần quyền thích hợp và xác minh đúng PID. Hủy một câu lệnh trong explicit transaction có thể khiến transaction ở trạng thái lỗi; kết thúc phiên sẽ làm DBMS rollback transaction chưa commit. Không nên tự động terminate phiên chỉ vì nó đang giữ khóa mà chưa hiểu tác động nghiệp vụ.

## 10. Khác biệt giữa các hệ quản trị cơ sở dữ liệu

Tên tham số, cách phát hiện deadlock, phạm vi rollback và hành vi timeout khác nhau. Không sao chép một lệnh cấu hình từ DBMS này sang DBMS khác.

| DBMS | Cơ chế liên quan | Điểm cần chú ý |
|---|---|---|
| **PostgreSQL** | `lock_timeout`, `statement_timeout`, `deadlock_timeout`, `pg_locks`, `pg_stat_activity` | Deadlock thường trả SQLSTATE `40P01`; transaction bị lỗi cần rollback. |
| **MySQL / InnoDB** | `innodb_lock_wait_timeout`, deadlock detection của InnoDB, `SHOW ENGINE INNODB STATUS` | Lock wait timeout thường xử lý câu lệnh; deadlock victim thường rollback transaction. Có tùy chọn ảnh hưởng phạm vi rollback khi timeout. |
| **SQL Server** | `SET LOCK_TIMEOUT`, deadlock monitor, Extended Events, DMV | Lock timeout thường trả lỗi 1222; deadlock victim thường trả lỗi 1205 và transaction bị rollback. |
| **Oracle Database** | `DML_LOCK_TIMEOUT` cho một số chờ khóa DML, deadlock detection | Deadlock thường báo ORA-00060; phạm vi rollback mặc định khác PostgreSQL, thường là câu lệnh gây deadlock. |
| **SQLite** | `busy_timeout`, `sqlite3_busy_timeout()`, journal/WAL mode | Khả năng ghi đồng thời hạn chế; thường chỉ một writer tại một thời điểm, WAL cho phép reader và writer đồng thời trong giới hạn nhất định. |

### 10.1. MySQL/InnoDB

InnoDB dùng khóa hàng và khóa phạm vi chỉ mục (next-key/gap lock) tùy isolation level và truy vấn. Khi chờ khóa vượt `innodb_lock_wait_timeout`, MySQL thường rollback câu lệnh bị timeout; hành vi rollback toàn transaction có thể thay đổi theo cấu hình `innodb_rollback_on_timeout`. Khi deadlock được phát hiện, InnoDB thường rollback một transaction làm victim.

Có thể kiểm tra thông tin deadlock gần nhất bằng:

```sql
SHOW ENGINE INNODB STATUS;
```

Chi tiết lock wait phụ thuộc storage engine; không áp dụng cùng kỳ vọng cho mọi engine MySQL.

### 10.2. SQL Server

SQL Server hỗ trợ đặt thời gian chờ khóa ở phiên:

```sql
SET LOCK_TIMEOUT 2000;
```

Giá trị tính bằng mili giây; `-1` thường biểu thị chờ vô hạn. Lock timeout trả lỗi cho câu lệnh; trạng thái transaction sau lỗi cần kiểm tra, đặc biệt khi bật `XACT_ABORT` hoặc dùng TRY/CATCH.

Deadlock victim thường nhận lỗi 1205. Công cụ Extended Events và các dynamic management views (DMV) giúp điều tra chu trình chờ. Không nên chỉ tăng `LOCK_TIMEOUT` khi cần tìm và sửa thứ tự khóa gây deadlock.

### 10.3. Oracle Database

Oracle có cơ chế khóa hàng và phát hiện deadlock. `DML_LOCK_TIMEOUT` có thể đặt giới hạn chờ đối với một số yêu cầu khóa DML:

```sql
ALTER SESSION SET DML_LOCK_TIMEOUT = 5;
```

Giá trị được tính bằng giây. Deadlock thường phát sinh lỗi ORA-00060; Oracle thường rollback câu lệnh gây deadlock, không nhất thiết toàn bộ transaction như PostgreSQL. Ứng dụng phải xử lý lỗi và quyết định rollback/tiếp tục theo trạng thái nghiệp vụ.

### 10.4. SQLite

SQLite có mô hình khóa khác với các DBMS máy chủ nhiều writer. Một kết nối có thể gặp `SQLITE_BUSY` khi cần khóa mà kết nối khác đang giữ. Có thể đặt busy timeout ở API hoặc cấu hình kết nối, ví dụ:

```text
sqlite3_busy_timeout(connection, 5000)
```

Giá trị ví dụ là 5.000 mili giây. WAL mode cho phép reader và writer hoạt động đồng thời trong nhiều tình huống, nhưng SQLite vẫn chỉ có một writer tại một thời điểm cho một database file. Không thể dùng kinh nghiệm row-lock của PostgreSQL để suy ra hành vi SQLite.

## 11. Retry và xử lý lỗi an toàn

Retry là thử lại một thao tác sau khi lỗi có khả năng tạm thời. Nhưng retry sai có thể làm nghiệp vụ lặp, đặc biệt khi client không biết lần trước đã commit hay chưa.

### 11.1. Lỗi nào có thể retry?

| Loại lỗi | Hướng xử lý |
|---|---|
| Deadlock được DBMS phát hiện | Có thể retry toàn bộ transaction sau khi rollback |
| Serialization failure | Thường retry toàn bộ transaction từ đầu |
| Lock timeout | Đánh giá nguyên nhân, retry có giới hạn nếu nghiệp vụ còn hợp lệ |
| Statement timeout do truy vấn nặng | Thường cần tối ưu/truy vấn lại; retry liên tục có thể tăng tải |
| Client timeout hoặc mất kết nối khi commit | Kết quả có thể chưa rõ; tra cứu bằng mã idempotency trước khi thử lại |
| Vi phạm UNIQUE/FK/CHECK | Thường là lỗi dữ liệu/nghiệp vụ; không retry vô điều kiện |

Không phải mọi timeout đều là lỗi tạm thời. Nếu truy vấn luôn quét toàn bảng hoặc transaction luôn khóa ngược thứ tự, retry chỉ lặp lại vấn đề.

### 11.2. Mẫu retry có backoff

Một chính sách minh họa:

1. Bắt lỗi theo mã SQLSTATE hoặc mã lỗi có cấu trúc.
2. Rollback transaction hiện tại.
3. Chỉ retry các lỗi được xác định là có thể phục hồi.
4. Đợi một khoảng ngắn tăng dần có thêm jitter.
5. Bắt đầu transaction mới, đọc lại dữ liệu và kiểm tra điều kiện.
6. Giới hạn số lần thử, ví dụ tối đa 3 lần.
7. Nếu vẫn thất bại, trả lỗi có thể xử lý và ghi log.

Ví dụ giả mã:

```text
for attempt in 1..3:
    begin transaction
    try:
        perform complete business operation
        commit
        return success
    catch retryable_error:
        rollback
        if attempt == 3:
            return temporary_failure
        wait(backoff_with_jitter(attempt))
    catch non_retryable_error:
        rollback
        return business_or_data_error
```

Đây là **giả mã**, không phải cú pháp SQL. Việc phân loại lỗi và rollback phải được triển khai theo driver/DBMS.

### 11.3. Idempotency giúp retry an toàn

Một yêu cầu chuyển tiền có thể gửi lại do client timeout. Nếu mỗi lần gửi lại đều tạo giao dịch mới, tài khoản có thể bị trừ hai lần.

Có thể dùng `request_id` duy nhất và ràng buộc `UNIQUE` để nhận diện cùng một yêu cầu nghiệp vụ. Trong transaction, ứng dụng ghi nhận kết quả theo request ID; khi retry, nó tra cứu kết quả cũ thay vì thực hiện lại vô điều kiện.

**Idempotency không tự sửa deadlock**, nhưng giúp retry sau lỗi hoặc kết quả không rõ mà không nhân đôi tác động nghiệp vụ.

## 12. Thiết kế timeout hợp lý

Không có một giá trị timeout phù hợp cho mọi truy vấn. Hãy xác định từ yêu cầu dịch vụ và đo lường.

### 12.1. Phân tầng timeout

Ví dụ một API có ngân sách 5 giây:

| Lớp | Ví dụ giới hạn | Mục đích |
|---|---:|---|
| Client/request | 5 giây | Tổng thời gian API chờ |
| DB statement | 4 giây | Để DBMS có cơ hội trả lỗi trước client |
| Lock wait | 1 giây | Không để câu lệnh chờ khóa quá lâu |
| Retry budget | Trong ngân sách còn lại | Tránh retry khiến API vượt SLA |

Các giá trị chỉ để minh họa. Phải xét thời gian mạng, pool acquisition, xử lý ứng dụng và commit. Nếu client timeout trước DBMS, ứng dụng cần hủy câu lệnh và kiểm tra trạng thái kết nối.

### 12.2. Đặt timeout quá ngắn

Hậu quả có thể gồm:

- Hủy giao dịch hợp lệ trong thời điểm tải cao.
- Tăng số lần retry, làm tải hệ thống cao hơn.
- Tạo lỗi giả cho những thao tác bình thường nhưng có thời gian biến động.
- Làm người dùng gặp thông báo lỗi liên tục.

### 12.3. Đặt timeout quá dài hoặc vô hạn

Hậu quả có thể gồm:

- Request và connection pool bị giữ lâu.
- Các giao dịch phía sau xếp hàng.
- Khóa bị giữ lâu hơn, gây lan truyền độ trễ.
- Người dùng chờ quá lâu trước khi nhận lỗi.
- Deadlock hoặc truy vấn bất thường khó được phát hiện sớm.

Mục tiêu là **giới hạn đủ để bảo vệ dịch vụ nhưng không cắt bỏ các thao tác hợp lệ**, dựa trên phân bố độ trễ thực tế.

## 13. Kiểm thử lock wait, timeout và deadlock

Kiểm thử cần dùng ít nhất hai kết nối độc lập để tái hiện cạnh tranh.

| Trường hợp | Cách tạo | Kết quả cần xác minh |
|---|---|---|
| Chờ khóa rồi tiếp tục | A cập nhật hàng, B cập nhật cùng hàng, A commit | B tiếp tục sau khi A giải phóng khóa |
| Lock timeout | A giữ khóa, B đặt `lock_timeout` ngắn rồi cập nhật cùng hàng | B nhận lỗi timeout; transaction B được rollback/khôi phục đúng |
| Deadlock | A khóa hàng 1, B khóa hàng 2, rồi mỗi bên yêu cầu hàng còn lại | DBMS chọn victim; transaction lỗi không để lại thay đổi chưa commit |
| Transaction idle | A mở transaction rồi không commit, B cần khóa hàng A giữ | Monitoring phát hiện phiên idle và thời gian giữ khóa |
| Retry | Tạo deadlock hoặc serialization failure có kiểm soát | Retry toàn transaction, có giới hạn và log |
| Idempotency | Gửi cùng request ID hai lần | Nghiệp vụ không bị thực hiện hai lần |
| Tải đồng thời | Nhiều phiên cập nhật các hàng theo thứ tự khác nhau | Đo deadlock, lock wait, throughput và p95/p99 |

### 13.1. Tránh kiểm thử phá hoại dữ liệu

- Dùng database/schema thử nghiệm và dữ liệu giả.
- Không thử terminate backend trên phiên sản xuất khi chưa xác định chủ sở hữu và tác động.
- Đặt timeout nhỏ trong phiên thử nghiệm, không thay đổi cấu hình toàn máy chủ tùy tiện.
- Kết thúc cả hai phiên bằng commit/rollback rõ ràng.
- Khôi phục dữ liệu mẫu hoặc tạo bộ dữ liệu mới cho mỗi lần chạy.
- Ghi lại phiên bản DBMS, isolation level và cấu hình liên quan để kết quả có thể tái lập.

### 13.2. Chỉ số nên theo dõi trong vận hành

| Chỉ số | Ý nghĩa |
|---|---|
| Số deadlock theo khoảng thời gian | Tần suất chu trình khóa bị phát hiện |
| Số lock timeout | Tần suất câu lệnh không lấy được khóa trong giới hạn |
| Thời gian chờ khóa p95/p99 | Mức độ nghiêm trọng của tranh chấp |
| Transaction age | Giao dịch mở bao lâu |
| Idle-in-transaction sessions | Số phiên bỏ quên transaction |
| Số kết nối đang chờ pool | Áp lực lên tầng kết nối ứng dụng |
| Retry rate | Tỷ lệ giao dịch phải thử lại |
| Throughput và latency | Tác động cuối cùng tới dịch vụ |

Không chỉ theo dõi số deadlock. Lock wait dài nhưng không tạo deadlock vẫn có thể làm API chậm và cạn connection pool.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Có lock wait nghĩa là deadlock.” | Lock wait có thể kết thúc bình thường khi giao dịch giữ khóa commit/rollback; deadlock cần chu trình chờ. |
| “Deadlock chỉ xảy ra khi có hai phiên.” | Hai phiên là ví dụ đơn giản; chu trình có thể gồm nhiều giao dịch và nhiều tài nguyên. |
| “deadlock_timeout là thời gian chờ tối đa.” | PostgreSQL dùng nó để quyết định khi nào kiểm tra deadlock; nó không phải lock timeout. |
| “statement_timeout chỉ tính thời gian chạy CPU.” | Nó giới hạn thời gian câu lệnh, bao gồm cả thời gian chờ khóa. |
| “lock_timeout hủy toàn bộ transaction ở mọi DBMS.” | Phạm vi rollback khác nhau; trong PostgreSQL lỗi câu lệnh trong explicit transaction khiến transaction aborted cho tới rollback phù hợp. |
| “DBMS phát hiện deadlock thì mọi giao dịch đều rollback.” | Thường chỉ chọn một victim để phá chu trình; giao dịch còn lại có thể tiếp tục. |
| “Chỉ cần tăng timeout là hết deadlock.” | Tăng timeout không phá chu trình; có thể làm người dùng chờ lâu hơn. |
| “Retry câu lệnh cuối sau deadlock là đủ.” | Thường phải retry toàn bộ transaction vì các dữ liệu đã đọc trước đó có thể không còn hợp lệ. |
| “Thứ tự câu lệnh trong từng transaction không quan trọng.” | Thứ tự lấy khóa nhất quán là biện pháp quan trọng để giảm deadlock. |
| “Thêm index chắc chắn loại bỏ lock wait.” | Index có thể giảm phạm vi quét/thời gian tìm hàng nhưng không loại bỏ mọi tranh chấp khóa. |
| “Phiên idle không thể giữ khóa vì không chạy SQL.” | Transaction idle vẫn có thể giữ khóa đã lấy trước đó. |
| “Client timeout nghĩa là DBMS đã rollback.” | Client có thể không biết commit đã xảy ra hay chưa; cần xử lý kết nối và idempotency. |
| “pg_locks một mình luôn chỉ ra đầy đủ câu lệnh gây chặn.” | Cần kết hợp pg_stat_activity, pg_blocking_pids, log và bối cảnh giao dịch. |
| “Schema hoặc bảng khác nhau thì không thể deadlock.” | Các giao dịch vẫn có thể chờ khóa trên tài nguyên chung, FK, index, metadata hoặc bảng khác nhau theo chu trình. |

## 15. Quy trình xử lý sự cố

Khi nhận cảnh báo “database chậm do khóa”, có thể tiến hành theo thứ tự:

1. **Xác nhận phạm vi:** dịch vụ nào, thời gian nào, bao nhiêu request bị ảnh hưởng?
2. **Tìm phiên chờ:** truy vấn `pg_stat_activity` để nhận diện `wait_event_type = 'Lock'`.
3. **Tìm blocker:** dùng `pg_blocking_pids()`, xem transaction age và câu SQL của phiên giữ khóa.
4. **Phân loại:** chờ bình thường, transaction idle, lock timeout, deadlock hay truy vấn dài không liên quan khóa?
5. **Đánh giá tác động:** số phiên bị chặn, connection pool, p95/p99, công việc ghi quan trọng.
6. **Chọn hành động:** chờ giao dịch ngắn kết thúc, yêu cầu ứng dụng hủy thao tác, hoặc can thiệp phiên có thẩm quyền sau khi xác minh.
7. **Phục hồi:** đảm bảo transaction lỗi được rollback; xử lý retry theo mã lỗi và idempotency.
8. **Tìm nguyên nhân gốc:** thứ tự khóa, transaction dài, DDL, truy vấn phạm vi rộng, FK/trigger hoặc đường ghi không nhất quán.
9. **Ngăn tái diễn:** sửa code/lược đồ/chỉ mục/thứ tự khóa, đặt timeout phù hợp và thêm giám sát.
10. **Đối soát dữ liệu:** kiểm tra bất biến nghiệp vụ sau sự cố, đặc biệt với chuyển tiền, tồn kho, đặt chỗ và các thao tác nhiều bảng.

Không terminate phiên chỉ để “xóa chờ” nếu chưa xác định nó đang thực hiện nghiệp vụ nào. Hủy nhầm một giao dịch có thể làm phát sinh lỗi người dùng hoặc rollback công việc quan trọng; xử lý cần theo quy trình vận hành và quyền hạn của hệ thống.

## 16. Bài tập tự kiểm tra

**Câu 1.** Phân biệt lock wait, lock timeout và deadlock.

**Câu 2.** Vì sao một phiên chờ khóa 200 ms rồi tiếp tục sau khi phiên khác commit chưa phải deadlock?

**Câu 3.** Trong deadlock hai phiên khóa hai hàng theo thứ tự ngược, hãy mô tả chu trình chờ.

**Câu 4.** `deadlock_timeout` của PostgreSQL có phải giới hạn tối đa thời gian một câu lệnh chờ khóa không?

**Câu 5.** `lock_timeout` và `statement_timeout` khác nhau như thế nào?

**Câu 6.** Trong PostgreSQL, nếu câu lệnh bên trong explicit transaction bị lock timeout, ứng dụng có thể gửi câu SQL tiếp theo ngay không? Cần làm gì?

**Câu 7.** Vì sao `idle in transaction` có thể gây lock wait cho phiên khác?

**Câu 8.** Nêu hai cách giảm nguy cơ deadlock khi hai giao dịch cùng cập nhật nhiều tài khoản.

**Câu 9.** Khi PostgreSQL phát hiện deadlock, tất cả transaction tham gia đều bị rollback hay chỉ một transaction được chọn làm victim?

**Câu 10.** Vì sao retry sau deadlock thường phải thực hiện lại toàn bộ transaction?

**Câu 11.** Một client timeout ngay sau khi gửi COMMIT. Vì sao ứng dụng không nên chuyển tiền lại vô điều kiện?

**Câu 12.** Trong PostgreSQL, `pg_stat_activity` và `pg_blocking_pids()` giúp điều tra điều gì?

**Câu 13.** Vì sao `pg_locks` không phải lúc nào cũng đủ để xác định câu SQL gây chặn?

**Câu 14.** MySQL/InnoDB và PostgreSQL có thể khác nhau thế nào về phạm vi rollback khi lock wait timeout?

**Câu 15.** SQLite có thể xử lý nhiều writer đồng thời giống PostgreSQL không? Vai trò của `busy_timeout` là gì?

**Câu 16.** Nêu một ví dụ về trường hợp tăng timeout không giải quyết nguyên nhân gốc.

### Đáp án gợi ý

1. **Lock wait:** đang chờ khóa do phiên khác giữ. **Lock timeout:** chờ vượt ngưỡng và thao tác bị hủy. **Deadlock:** có chu trình giao dịch chờ lẫn nhau.
2. Vì blocker đã giải phóng khóa và giao dịch chờ tiếp tục được; không có chu trình chờ không thể tự phá.
3. A giữ hàng 1, chờ hàng 2 do B giữ; B giữ hàng 2, chờ hàng 1 do A giữ; tạo chu trình A → B → A.
4. **Không.** Nó là khoảng chờ trước khi PostgreSQL chạy kiểm tra deadlock.
5. `lock_timeout` giới hạn thời gian chờ lấy khóa; `statement_timeout` giới hạn tổng thời gian câu lệnh, bao gồm chờ khóa.
6. **Không.** Transaction PostgreSQL đã ở trạng thái aborted; cần `ROLLBACK` hoặc `ROLLBACK TO SAVEPOINT` hợp lệ.
7. Phiên idle vẫn giữ transaction mở và có thể giữ khóa đã lấy trước đó; phiên khác cần khóa xung đột sẽ phải chờ.
8. Khóa/cập nhật hàng theo thứ tự ID nhất quán; giữ transaction ngắn; cập nhật nguyên tử có điều kiện; chỉ khóa tài nguyên cần thiết.
9. Thông thường **một transaction được chọn làm victim** và bị hủy để phá chu trình; các transaction còn lại có thể tiếp tục.
10. Vì dữ liệu đã đọc và điều kiện quyết định trước đó có thể thay đổi; cần đọc lại và thực hiện lại toàn bộ đơn vị nghiệp vụ.
11. Vì client không biết commit đã thành công hay chưa; gửi lại có thể thực hiện giao dịch hai lần. Dùng request ID/idempotency để tra cứu kết quả.
12. `pg_stat_activity` cho biết phiên, câu lệnh và sự kiện chờ; `pg_blocking_pids()` giúp tìm PID đang chặn phiên được chỉ định.
13. `pg_locks` cho biết các yêu cầu/khóa nhưng cần kết hợp PID, câu lệnh, thời gian transaction và quan hệ blocker để hiểu nguyên nhân.
14. Trong MySQL/InnoDB, lock wait timeout thường rollback câu lệnh, còn deadlock thường rollback transaction victim; PostgreSQL lỗi câu lệnh trong explicit transaction khiến transaction aborted cho đến rollback.
15. **Không.** SQLite thường chỉ cho một writer tại một thời điểm cho một database file; `busy_timeout` cho phép chờ một khoảng trước khi trả lỗi busy.
16. Nếu hai giao dịch luôn khóa hàng theo thứ tự ngược và tạo deadlock, tăng timeout không phá chu trình; cần thống nhất thứ tự khóa hoặc thay đổi quy trình truy cập.

## Ghi nhớ

- **Lock wait** là chờ khóa; nó có thể kết thúc bình thường. **Deadlock** là chu trình chờ và cần DBMS phá chu trình bằng cách hủy một giao dịch.
- **Timeout** là giới hạn thời gian. Trong PostgreSQL, `lock_timeout` giới hạn chờ khóa, `statement_timeout` giới hạn câu lệnh, còn `deadlock_timeout` xác định thời điểm bắt đầu kiểm tra deadlock.
- Giao dịch dài, phiên idle trong transaction và thứ tự lấy khóa không nhất quán là các nguyên nhân phổ biến gây chờ lâu/deadlock.
- Giảm deadlock bằng **thứ tự khóa nhất quán**, transaction ngắn, cập nhật có điều kiện và ràng buộc đúng; không chỉ tăng timeout.
- Sau deadlock hoặc serialization failure, thường cần rollback và **retry toàn bộ transaction** có giới hạn, backoff và idempotency.
- Điều tra cần kết hợp hoạt động phiên, khóa, blocker, log và chỉ số vận hành; hành vi cụ thể khác nhau giữa PostgreSQL, MySQL, SQL Server, Oracle và SQLite.
