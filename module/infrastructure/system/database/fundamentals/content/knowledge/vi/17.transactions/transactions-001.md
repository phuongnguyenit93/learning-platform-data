# Vì sao một thao tác nghiệp vụ có thể cần nhiều câu lệnh dữ liệu

Một khách hàng bấm nút **“Đặt hàng”**. Ở giao diện, đó là một thao tác. Nhưng phía cơ sở dữ liệu, hệ thống có thể phải tạo đơn hàng, thêm nhiều dòng sản phẩm, giữ tồn kho, ghi nhận thanh toán và lưu sự kiện để các hệ thống khác xử lý. Nếu câu lệnh tạo đơn thành công nhưng thao tác giữ tồn kho thất bại, hệ thống có thể để lại một đơn dở dang. Nếu đã giảm tồn kho nhưng việc thêm dòng hàng lỗi, số lượng tồn có thể giảm mà không có đơn hợp lệ tương ứng.

Một thao tác nghiệp vụ thường bao gồm nhiều thay đổi dữ liệu có liên hệ với nhau. Để bảo vệ các thay đổi đó, hệ quản trị cơ sở dữ liệu cung cấp **transaction (giao dịch)**: một nhóm thao tác được quản lý trong cùng ranh giới commit hoặc rollback.

Ví dụ khác là chuyển tiền giữa hai tài khoản. Hệ thống cần trừ tiền tài khoản nguồn, cộng tiền tài khoản đích và ghi lịch sử chuyển tiền. Nếu chỉ một phần được lưu, số dư và lịch sử sẽ mâu thuẫn. Transaction giúp các thay đổi trong cùng cơ sở dữ liệu được xác nhận cùng nhau hoặc hoàn tác khi không thể hoàn tất.

Bài thuộc chương **Giao dịch** của **DATABASE_FUNDAMENTALS**. Người học sẽ hiểu vì sao một nghiệp vụ cần nhiều câu lệnh, cách xác định ranh giới transaction, cách dùng `BEGIN`, `COMMIT`, `ROLLBACK`, `SAVEPOINT`, và cách phối hợp transaction với khóa, ràng buộc, truy cập đồng thời, retry và đồng bộ hệ thống. Ví dụ SQL dùng **PostgreSQL**; khái niệm transaction có ở nhiều DBMS quan hệ, nhưng cú pháp và chi tiết mức cô lập có thể khác nhau.

## 1. Phân biệt thao tác nghiệp vụ, câu lệnh SQL và transaction

Ba khái niệm này liên quan nhưng không đồng nhất.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Thao tác nghiệp vụ** | Một việc mà người dùng hoặc hệ thống muốn hoàn thành theo quy tắc ứng dụng | Đặt một đơn hàng; chuyển tiền; đăng ký khóa học |
| **Câu lệnh SQL** | Một yêu cầu cụ thể gửi tới DBMS | `INSERT`, `UPDATE`, `DELETE`, `SELECT` |
| **Transaction** | Một nhóm thao tác được DBMS quản lý theo ranh giới giao dịch | Tạo đơn + thêm dòng hàng + giữ tồn kho + xác nhận đơn |

Một thao tác nghiệp vụ có thể được thực hiện bằng một câu SQL duy nhất, nhiều câu SQL trong cùng transaction, nhiều transaction riêng biệt nếu quy trình có nhiều giai đoạn, hoặc một workflow đi qua nhiều dịch vụ với database riêng.

**Không phải cứ nhiều câu lệnh là phải gom tất cả vào một transaction rất dài.** Ranh giới transaction cần phản ánh những thay đổi nào phải cùng thành công hoặc cùng thất bại. Một quy trình dài có thể có nhiều transaction ngắn, với trạng thái trung gian được mô hình hóa rõ ràng.

### 1.1. Ví dụ chuyển tiền

Giả sử khách hàng chuyển 100.000 đồng từ tài khoản A sang tài khoản B. Nghiệp vụ yêu cầu:

1. Tài khoản A phải tồn tại và có đủ số dư.
2. Tài khoản B phải tồn tại và nhận được tiền.
3. Số dư A giảm 100.000.
4. Số dư B tăng 100.000.
5. Lịch sử chuyển tiền được ghi nhận.
6. Nếu một bước thiết yếu thất bại, không được lưu một nửa giao dịch.

Đây là **một thao tác nghiệp vụ**, nhưng thường cần ít nhất hai câu `UPDATE` và một câu `INSERT`. Transaction tạo ranh giới để các thay đổi trong cơ sở dữ liệu được commit cùng nhau.

### 1.2. Ví dụ đặt hàng

Một đơn có thể gồm ba sản phẩm. Quy trình có thể cần:

1. Tạo hàng trong `orders`.
2. Kiểm tra và giữ tồn kho cho từng sản phẩm.
3. Tạo các hàng trong `order_items`.
4. Tính tổng tiền hoặc lưu snapshot giá.
5. Chuyển trạng thái đơn sang `confirmed`.
6. Ghi sự kiện để gửi email hoặc cập nhật hệ thống kho.

Nếu bước giữ tồn kho của sản phẩm thứ ba thất bại, hệ thống phải có cách xử lý nhất quán cho hai sản phẩm đã giữ trước đó. Transaction là một công cụ quan trọng để thực hiện phần thay đổi dữ liệu nội bộ một cách nguyên tử.

## 2. Điều gì xảy ra nếu không dùng transaction?

Nhiều kết nối DBMS chạy ở chế độ **autocommit**: mỗi câu lệnh thành công được commit riêng nếu ứng dụng không mở transaction tường minh. Hành vi cụ thể phụ thuộc driver và cấu hình kết nối; PostgreSQL trong chế độ tương tác thông thường cũng thực hiện mỗi câu lệnh độc lập khi không có `BEGIN`.

Giả sử chuyển tiền được triển khai thành ba câu lệnh độc lập:

```sql
-- Minh họa lỗi thiết kế nếu mỗi câu lệnh tự commit riêng.
UPDATE accounts
SET balance_vnd = balance_vnd - 100000
WHERE account_id = 1;

UPDATE accounts
SET balance_vnd = balance_vnd + 100000
WHERE account_id = 2;

INSERT INTO transfers (
    from_account_id, to_account_id, amount_vnd
)
VALUES (1, 2, 100000);
```

Nếu câu lệnh thứ nhất thành công, câu lệnh thứ hai thất bại do tài khoản đích không tồn tại, tài khoản nguồn có thể đã bị trừ tiền. Nếu câu lệnh thứ ba thất bại, hai số dư có thể đã đổi nhưng không có lịch sử chuyển tiền.

Đây là **trạng thái dở dang (partial completion)**: một phần nghiệp vụ được lưu, phần còn lại không được lưu.

### 2.1. Những tình huống gây trạng thái dở dang

- Ứng dụng bị dừng hoặc mất kết nối giữa hai câu lệnh.
- Một câu lệnh vi phạm `FOREIGN KEY`, `CHECK`, `NOT NULL` hoặc `UNIQUE`.
- Một câu lệnh cập nhật không tìm thấy hàng cần thay đổi.
- Deadlock hoặc lỗi serialization khiến DBMS hủy một thao tác.
- Hết thời gian chờ hoặc hết tài nguyên.
- Ứng dụng bắt lỗi nhưng vẫn tiếp tục như thể các bước trước và sau đều thành công.
- Người dùng gửi lại request vì không nhận được phản hồi, khiến thao tác bị thực hiện hai lần.

**Điểm cần phân biệt:** lỗi ở câu lệnh thứ hai không tự động hoàn tác câu lệnh thứ nhất nếu hai câu lệnh đã được commit riêng. Ngược lại, nếu chúng nằm trong cùng transaction, ứng dụng có thể rollback toàn bộ thay đổi chưa commit.

### 2.2. Sơ đồ trạng thái khi không có transaction

```mermaid
flowchart TD
    A["Bắt đầu chuyển tiền"] --> B["Trừ 100.000 ở A"]
    B --> C{"Cộng tiền cho B thành công?"}
    C -->|Có| D["Ghi lịch sử chuyển tiền"]
    C -->|Không| E["A đã bị trừ, B chưa được cộng"]
    D --> F{"Ghi lịch sử thành công?"}
    F -->|Có| G["Hoàn tất"]
    F -->|Không| H["Số dư đã đổi nhưng thiếu lịch sử"]
```

Sơ đồ cho thấy một thao tác nghiệp vụ có thể kết thúc ở những trạng thái mà quy tắc nghiệp vụ không cho phép. Cần một cơ chế quản lý các thay đổi liên quan.

## 3. Transaction gom các câu lệnh thành một đơn vị commit

Một transaction bắt đầu bằng lệnh mở giao dịch, thực hiện các câu lệnh cần thiết, rồi kết thúc bằng `COMMIT` hoặc `ROLLBACK`.

Trong PostgreSQL:

- `BEGIN` bắt đầu một transaction tường minh.
- `COMMIT` xác nhận các thay đổi của transaction.
- `ROLLBACK` hủy các thay đổi chưa commit trong transaction.
- `SAVEPOINT` tạo điểm có thể quay lại bên trong transaction.
- `ROLLBACK TO SAVEPOINT` hoàn tác một phần công việc sau điểm lưu.
- `RELEASE SAVEPOINT` bỏ điểm lưu khi không còn cần.

Ví dụ chuyển tiền:

```sql
BEGIN;

UPDATE accounts
SET balance_vnd = balance_vnd - 100000
WHERE account_id = 1;

UPDATE accounts
SET balance_vnd = balance_vnd + 100000
WHERE account_id = 2;

INSERT INTO transfers (
    from_account_id, to_account_id, amount_vnd
)
VALUES (1, 2, 100000);

COMMIT;
```

Nếu một thao tác thiết yếu thất bại, ứng dụng cần đưa transaction về trạng thái rollback thay vì commit phần việc còn lại.

```sql
BEGIN;

UPDATE accounts
SET balance_vnd = balance_vnd - 100000
WHERE account_id = 1;

-- Giả sử bước sau phát hiện tài khoản đích không hợp lệ.
ROLLBACK;
```

Sau `ROLLBACK`, thay đổi trừ tiền chưa commit được hoàn tác. DBMS khôi phục trạng thái dữ liệu theo cơ chế transaction của nó.

### 3.1. Minh họa ranh giới transaction

```mermaid
flowchart TD
    A["BEGIN"] --> B["Trừ tiền tài khoản nguồn"]
    B --> C["Cộng tiền tài khoản đích"]
    C --> D["Ghi lịch sử chuyển tiền"]
    D --> E{"Mọi bước và kiểm tra đều đạt?"}
    E -->|Có| F["COMMIT"]
    E -->|Không| G["ROLLBACK"]
    F --> H["Thay đổi được xác nhận"]
    G --> I["Thay đổi trong transaction bị hoàn tác"]
```

Trong một DBMS quan hệ, transaction tạo ra ranh giới nhất quán cho những thao tác được đưa vào bên trong nó. **Chỉ những thao tác thực sự thuộc transaction đó mới được bảo vệ bởi ranh giới này.** Một lời gọi HTTP tới dịch vụ ngoài, một email đã gửi hoặc một thao tác trên hệ thống khác không tự động bị hoàn tác khi DBMS rollback.

### 3.2. Một câu SQL và nhiều câu SQL

Trong PostgreSQL, một câu lệnh đơn lẻ có tính nguyên tử: nếu câu lệnh thất bại, các thay đổi của chính câu lệnh đó không được commit một phần. Ví dụ một `UPDATE` cập nhật nhiều hàng vẫn là một câu lệnh có ranh giới thực thi riêng.

Transaction tường minh trở nên cần thiết khi **một bất biến nghiệp vụ trải qua nhiều câu lệnh**:

- Trừ một tài khoản và cộng tài khoản khác.
- Tạo đơn và thêm nhiều dòng đơn.
- Giữ tồn kho và xác nhận đơn.
- Ghi dữ liệu nghiệp vụ và ghi một bản ghi outbox.
- Cập nhật nhiều bảng phải cùng phản ánh một trạng thái.

Không nên mở transaction chỉ vì “có nhiều câu SQL” nếu các câu lệnh không cần cùng thành công/thất bại. Ngược lại, không nên tách các thay đổi cần nguyên tử thành nhiều transaction độc lập.

## 4. ACID: bốn thuộc tính nền tảng của transaction

Transaction quan hệ thường được giải thích qua bốn thuộc tính **ACID**.

| Thuộc tính | Tên | Ý nghĩa | Ví dụ chuyển tiền |
| --- | --- | --- | --- |
| **A** | Atomicity — Tính nguyên tử | Các thay đổi trong transaction được commit cùng nhau hoặc bị rollback theo ranh giới giao dịch | Không chỉ trừ A mà quên cộng B |
| **C** | Consistency — Tính nhất quán | Transaction hợp lệ phải bảo toàn các bất biến và ràng buộc được hệ thống định nghĩa | Số dư không âm nếu đó là quy tắc được bảo vệ |
| **I** | Isolation — Tính cô lập | Các transaction đồng thời không được nhìn thấy/ảnh hưởng lẫn nhau ngoài mức isolation cho phép | Hai yêu cầu cùng rút tiền không làm số dư sai |
| **D** | Durability — Tính bền vững | Sau khi commit thành công, thay đổi được bảo vệ theo cam kết bền vững của DBMS | Mất tiến trình ứng dụng không làm mất giao dịch đã commit theo cấu hình bền vững |

### 4.1. Atomicity — Tính nguyên tử

Atomicity tập trung vào câu hỏi: **một nhóm thay đổi có bị lưu một nửa không?**

Ví dụ, nếu chuyển tiền cần ba thao tác:

1. Trừ số dư A.
2. Cộng số dư B.
3. Ghi lịch sử.

Nếu bước 3 thất bại trước commit, transaction có thể rollback cả ba thay đổi. Người dùng không nhìn thấy trạng thái “tiền đã chuyển nhưng lịch sử không có” trong trạng thái đã commit của cùng transaction.

Atomicity không tự kiểm tra số tiền có hợp lệ hay không. Nếu ứng dụng trừ nhầm 1.000.000 đồng thay vì 100.000 đồng rồi commit, transaction vẫn có thể nguyên tử nhưng nghiệp vụ sai.

### 4.2. Consistency — Tính nhất quán

Consistency có nghĩa transaction chuyển cơ sở dữ liệu từ **một trạng thái hợp lệ sang một trạng thái hợp lệ khác** theo những bất biến mà hệ thống đã định nghĩa và bảo vệ.

Các công cụ bảo vệ gồm:

- `PRIMARY KEY` để định danh hàng và ngăn trùng khóa.
- `FOREIGN KEY` để bảo vệ tham chiếu giữa bảng.
- `NOT NULL` để bắt buộc có giá trị.
- `CHECK` để giới hạn miền giá trị.
- `UNIQUE` để bảo vệ tính duy nhất.
- Điều kiện cập nhật, khóa và logic nghiệp vụ để bảo vệ quy tắc phức tạp hơn.

Ví dụ, `CHECK (balance_vnd >= 0)` có thể bảo vệ số dư không âm tại mức hàng. Nhưng constraint đơn giản không tự đảm bảo tổng số dư hai tài khoản không đổi trong mọi transaction; nghiệp vụ chuyển tiền cần logic ghi phù hợp.

**DBMS không tự biết mọi quy tắc kinh doanh.** Nếu quy tắc chưa được khai báo hoặc kiểm tra ở đúng nơi, ACID không tự biến một thiết kế sai thành đúng.

### 4.3. Isolation — Tính cô lập

Nhiều người dùng có thể cùng đọc và ghi dữ liệu. Isolation quy định mức độ một transaction nhìn thấy thay đổi của transaction khác và cách DBMS xử lý xung đột.

Ví dụ hai khách cùng mua sản phẩm cuối cùng trong kho. Nếu cả hai cùng đọc tồn kho là 1 rồi cùng xác nhận mua 1, hệ thống có thể bán vượt tồn nếu việc kiểm tra và giảm tồn không được phối hợp an toàn.

Isolation không đồng nghĩa mọi transaction luôn chạy lần lượt hoàn toàn. DBMS có thể cho chạy đồng thời và dùng khóa, snapshot, kiểm tra xung đột hoặc hủy một transaction để bảo toàn những bảo đảm đã chọn.

### 4.4. Durability — Tính bền vững

Durability nói về thay đổi **đã commit**. Khi DBMS xác nhận commit thành công, nó có cơ chế bảo vệ dữ liệu trước sự cố theo cấu hình và cam kết của hệ thống.

Không nên nhầm durability với backup luôn có sẵn, replication luôn đồng bộ, dữ liệu đã được sao chép tới mọi dịch vụ ngoài hoặc mọi cấu hình commit đều có cùng bảo đảm vật lý. Độ bền thực tế còn phụ thuộc cấu hình WAL, lưu trữ, replication, backup và lựa chọn synchronous/asynchronous commit.

## 5. Thiết kế dữ liệu cho ví dụ chuyển tiền

Ta tạo hai bảng tối giản để minh họa tài khoản và lịch sử chuyển tiền. SQL sau dành cho PostgreSQL trên schema thực hành trống.

```sql
CREATE TABLE accounts (
    account_id    BIGINT PRIMARY KEY,
    owner_name    TEXT NOT NULL,
    currency_code CHAR(3) NOT NULL,
    balance_vnd   NUMERIC(18, 2) NOT NULL
                  CHECK (balance_vnd >= 0)
);

CREATE TABLE transfers (
    transfer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    from_account_id BIGINT NOT NULL REFERENCES accounts(account_id),
    to_account_id   BIGINT NOT NULL REFERENCES accounts(account_id),
    amount_vnd      NUMERIC(18, 2) NOT NULL CHECK (amount_vnd > 0),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (from_account_id <> to_account_id)
);
```

Nạp dữ liệu mẫu:

```sql
INSERT INTO accounts (
    account_id, owner_name, currency_code, balance_vnd
) VALUES
    (1, 'An',   'VND', 500000.00),
    (2, 'Bình', 'VND', 200000.00),
    (3, 'Chi',  'VND',  50000.00);
```

Số dư ban đầu:

| Tài khoản | Chủ tài khoản | Số dư |
| ---: | --- | ---: |
| 1 | An | 500.000 |
| 2 | Bình | 200.000 |
| 3 | Chi | 50.000 |
| | **Tổng** | **750.000** |

Mô hình này có giới hạn có chủ ý: chỉ có một loại tiền VND, không có tài khoản phong tỏa, phí, hạn mức hay bút toán kép đầy đủ. Hệ thống tài chính thật cần thiết kế sổ cái và quy trình kiểm soát chặt hơn; ví dụ này chỉ để hiểu transaction nhiều câu lệnh.

### 5.1. Vì sao cần kiểm tra số hàng được cập nhật?

Câu lệnh:

```sql
UPDATE accounts
SET balance_vnd = balance_vnd - 100000
WHERE account_id = 1
  AND currency_code = 'VND'
  AND balance_vnd >= 100000
RETURNING account_id, balance_vnd;
```

chỉ trừ tiền khi tài khoản tồn tại và đủ số dư. `RETURNING` của PostgreSQL trả hàng được cập nhật. Nếu không có hàng trả về, có thể là tài khoản không tồn tại hoặc không đủ tiền; ứng dụng phải coi thao tác chuyển tiền là thất bại và rollback transaction.

Không nên chỉ đọc số dư trong ứng dụng, tự tính số mới rồi ghi một giá trị tuyệt đối mà không kiểm tra phiên bản hay khóa. Hai request đồng thời có thể cùng đọc một số dư cũ. Câu `UPDATE` có điều kiện ở DBMS giúp gắn kiểm tra và thay đổi vào cùng thao tác ghi.

## 6. Thực hiện chuyển tiền trong một transaction

Giả sử chuyển 100.000 đồng từ tài khoản 1 sang tài khoản 2. Một quy trình ứng dụng có thể thực hiện:

1. Kiểm tra số tiền dương và hai tài khoản khác nhau.
2. Mở transaction.
3. Trừ tiền nguồn với điều kiện số dư đủ; yêu cầu đúng một hàng được cập nhật.
4. Cộng tiền đích; yêu cầu đúng một hàng được cập nhật.
5. Ghi lịch sử chuyển tiền.
6. Commit.
7. Nếu bất kỳ bước bắt buộc nào không đạt, rollback.

Ví dụ SQL minh họa:

```sql
BEGIN;

UPDATE accounts
SET balance_vnd = balance_vnd - 100000
WHERE account_id = 1
  AND currency_code = 'VND'
  AND balance_vnd >= 100000
RETURNING account_id, balance_vnd;

-- Ứng dụng phải xác nhận đúng 1 hàng được trả về.
-- Nếu không, ROLLBACK và dừng quy trình.

UPDATE accounts
SET balance_vnd = balance_vnd + 100000
WHERE account_id = 2
  AND currency_code = 'VND'
RETURNING account_id, balance_vnd;

-- Ứng dụng phải xác nhận đúng 1 hàng được trả về.
-- Nếu không, ROLLBACK và dừng quy trình.

INSERT INTO transfers (
    from_account_id, to_account_id, amount_vnd
) VALUES (1, 2, 100000);

COMMIT;
```

Đoạn trên minh họa **luồng thành công**. Trong ứng dụng thực, kiểm tra số hàng `RETURNING` là một phần của điều khiển transaction. Nếu tài khoản đích không tồn tại hoặc có lỗi ở bước ghi lịch sử, ứng dụng phải thực hiện `ROLLBACK` thay vì tiếp tục `COMMIT`.

### 6.1. Kiểm tra kết quả sau commit

```sql
SELECT account_id, owner_name, balance_vnd
FROM accounts
ORDER BY account_id;

SELECT
    from_account_id,
    to_account_id,
    amount_vnd,
    created_at
FROM transfers
ORDER BY transfer_id;
```

Nếu chuyển thành công, số dư mới:

| Tài khoản | Số dư mới |
| ---: | ---: |
| 1 — An | 400.000 |
| 2 — Bình | 300.000 |
| 3 — Chi | 50.000 |
| **Tổng** | **750.000** |

Tổng số dư được giữ nguyên trong ví dụ không phí, cùng tiền tệ. Bảng `transfers` có một hàng lịch sử cho giao dịch.

### 6.2. Thử rollback để thấy tính nguyên tử

Để thực hành an toàn, chạy một transaction mô phỏng rồi rollback:

```sql
BEGIN;

UPDATE accounts
SET balance_vnd = balance_vnd - 100000
WHERE account_id = 1
  AND balance_vnd >= 100000;

UPDATE accounts
SET balance_vnd = balance_vnd + 100000
WHERE account_id = 2;

INSERT INTO transfers (
    from_account_id, to_account_id, amount_vnd
) VALUES (1, 2, 100000);

SELECT account_id, balance_vnd
FROM accounts
WHERE account_id IN (1, 2)
ORDER BY account_id;

ROLLBACK;
```

Trong transaction, kết quả đọc thấy số dư tạm thời là 400.000 và 300.000. Sau `ROLLBACK`, dữ liệu quay về số dư trước transaction và hàng lịch sử vừa thêm không còn tồn tại.

**Lưu ý:** dữ liệu bên ngoài DBMS, chẳng hạn email đã gửi hoặc API thanh toán đã gọi, không tự được thu hồi bởi lệnh rollback này.

## 7. Ranh giới transaction phải bao trùm đúng bất biến nghiệp vụ

Một transaction quá nhỏ có thể để lại trạng thái dở dang. Một transaction quá lớn có thể giữ khóa lâu, gây tranh chấp và giảm khả năng xử lý đồng thời.

### 7.1. Transaction quá nhỏ

Ví dụ tạo đơn và thêm dòng hàng trong hai transaction riêng:

```text
Transaction A:
    INSERT orders
    COMMIT

Transaction B:
    INSERT order_items
    COMMIT
```

Nếu transaction B thất bại, đơn đã tồn tại nhưng không có dòng hàng. Nếu trạng thái này không được phép trong nghiệp vụ, ranh giới transaction đã đặt quá nhỏ hoặc cần mô hình trạng thái trung gian rõ ràng.

### 7.2. Transaction quá lớn

Ví dụ mở transaction, tạo đơn, rồi chờ người dùng xác nhận trên giao diện, gọi dịch vụ thanh toán bên ngoài, chờ hệ thống vận chuyển phản hồi, gửi email và vài phút sau mới commit.

Cách làm này có thể giữ khóa và phiên transaction quá lâu, làm tăng rủi ro timeout, deadlock, phình transaction log và cản trở bảo trì dữ liệu.

Nên giữ transaction DBMS **ngắn và tập trung vào các thay đổi dữ liệu cần nguyên tử**. Tương tác người dùng và lời gọi mạng lâu thường nên nằm ngoài transaction; phần liên hệ với dịch vụ ngoài cần thiết kế workflow, outbox hoặc Saga phù hợp.

### 7.3. Một quy trình dài có thể có nhiều transaction

Ví dụ quy trình đặt hàng:

1. Tạo đơn ở trạng thái `pending` trong transaction ngắn.
2. Giữ hàng trong transaction khác theo quy tắc reservation.
3. Gửi yêu cầu thanh toán ngoài DBMS.
4. Khi nhận kết quả, mở transaction mới để cập nhật trạng thái đơn và ghi sự kiện.
5. Nếu thanh toán thất bại, mở transaction khác để giải phóng reservation.

Đây là **workflow nhiều giai đoạn**. Trạng thái trung gian phải được mô hình hóa rõ (`pending`, `reserved`, `paid`, `cancelled`...), cùng cơ chế bù trừ nếu một giai đoạn sau thất bại.

Không phải toàn bộ workflow nhiều dịch vụ có thể nằm trong một transaction ACID duy nhất.

## 8. Transaction và ràng buộc toàn vẹn

Transaction giúp nhóm các thay đổi, nhưng **ràng buộc dữ liệu vẫn rất quan trọng**. Constraint bảo vệ những quy tắc mà DBMS có thể kiểm tra tại thời điểm ghi.

### 8.1. Dùng constraint cho quy tắc đơn giản

Trong bảng `accounts`:

```sql
balance_vnd NUMERIC(18, 2) NOT NULL
            CHECK (balance_vnd >= 0)
```

Ràng buộc này không cho số dư âm được lưu vào hàng tài khoản. Nếu ứng dụng quên kiểm tra một đường ghi, DBMS vẫn từ chối giá trị vi phạm.

Trong bảng `transfers`:

```sql
amount_vnd NUMERIC(18, 2) NOT NULL CHECK (amount_vnd > 0),
CHECK (from_account_id <> to_account_id)
```

Các ràng buộc này ngăn số tiền không dương và chuyển từ một tài khoản sang chính nó.

### 8.2. Constraint không thay thế transaction nhiều bảng

Giả sử DBMS bảo đảm `balance_vnd >= 0`. Điều đó **không tự bảo đảm**:

- Tài khoản nguồn bị trừ thì tài khoản đích cũng được cộng.
- Tổng số dư được bảo toàn khi chuyển tiền.
- Lịch sử chuyển tiền được ghi đúng một lần.
- Một đơn có dòng hàng thì tồn kho tương ứng đã được giữ.
- Email hoặc hệ thống thanh toán bên ngoài đã xử lý.

Đây là những bất biến liên quan nhiều thao tác hoặc nhiều hệ thống. Transaction, khóa, ràng buộc và logic nghiệp vụ phải phối hợp.

### 8.3. Deferred constraint và kiểm tra cuối transaction

Một số DBMS, bao gồm PostgreSQL, hỗ trợ một số constraint có thể trì hoãn kiểm tra đến cuối transaction nếu khai báo phù hợp (ví dụ `DEFERRABLE`). Điều này hữu ích khi một nhóm thao tác tạm thời tạo trạng thái chưa thỏa constraint nhưng cuối transaction phải hợp lệ.

Không phải constraint nào cũng có thể trì hoãn, và không nên trì hoãn nếu không cần. Mặc định, hãy thiết kế thứ tự ghi để từng thao tác đáp ứng ràng buộc sớm nhất có thể.

## 9. SAVEPOINT: hoàn tác một phần công việc

Có trường hợp một phần transaction là tùy chọn. Ví dụ hệ thống tạo đơn và thử áp dụng mã khuyến mại. Nếu mã giảm giá không hợp lệ, ứng dụng có thể bỏ phần áp dụng ưu đãi nhưng vẫn giữ đơn ở trạng thái phù hợp theo nghiệp vụ.

`SAVEPOINT` tạo một điểm quay lại bên trong transaction:

```sql
BEGIN;

INSERT INTO orders (order_id, customer_id, ordered_on, status)
VALUES (2001, 1, DATE '2026-12-01', 'draft');

SAVEPOINT before_coupon;

-- Minh họa một thao tác tùy chọn có thể thất bại.
-- Giả sử câu lệnh áp dụng coupon vi phạm một constraint.

ROLLBACK TO SAVEPOINT before_coupon;

-- Tiếp tục những thao tác hợp lệ sau khi đã xử lý lỗi.
UPDATE orders
SET status = 'draft'
WHERE order_id = 2001;

COMMIT;
```

Sau `ROLLBACK TO SAVEPOINT`, các thay đổi sau điểm lưu bị hoàn tác, còn thay đổi trước điểm lưu vẫn có thể tiếp tục và commit.

### 9.1. Khi nào nên dùng SAVEPOINT?

- Một phần thao tác là tùy chọn và có thể bỏ qua.
- Cần thử một thao tác rồi quay lại nếu không phù hợp.
- Một batch có quy tắc xử lý lỗi từng phần, nếu nghiệp vụ cho phép.
- Một quy trình migration cần điểm phục hồi logic bên trong transaction.

### 9.2. SAVEPOINT không phải transaction độc lập

`SAVEPOINT` không commit dữ liệu và không tạo một transaction độc lập. `COMMIT` vẫn quyết định toàn bộ transaction bên ngoài; `ROLLBACK` toàn transaction vẫn hủy cả thay đổi trước và sau savepoint.

Trong PostgreSQL, sau lỗi SQL trong transaction, transaction thường chuyển sang trạng thái aborted; không thể tùy tiện tiếp tục câu lệnh tiếp theo. Nếu đã tạo savepoint trước thao tác có thể lỗi, ứng dụng có thể `ROLLBACK TO SAVEPOINT` để quay lại trạng thái còn dùng được. Nếu không có savepoint thích hợp, thường phải rollback toàn transaction.

## 10. Tạo đơn hàng và giữ tồn kho trong cùng transaction

Ta xây dựng ví dụ thứ hai để thấy rõ vì sao một thao tác nghiệp vụ cần nhiều câu lệnh dữ liệu.

Yêu cầu: khách đặt hai sản phẩm. Hệ thống cần:

1. Tạo đơn.
2. Giữ đủ tồn kho cho từng sản phẩm.
3. Thêm các dòng hàng với giá tại thời điểm đặt.
4. Chuyển đơn sang `confirmed`.
5. Ghi sự kiện để các hệ thống khác biết đơn đã xác nhận.

Nếu một sản phẩm không đủ tồn, toàn bộ phần tạo đơn/giữ hàng phải được hoàn tác trong mô hình đơn giản này.

### 10.1. Tạo schema thực hành

```sql
CREATE TABLE inventory (
    product_id    BIGINT PRIMARY KEY,
    available_qty INTEGER NOT NULL CHECK (available_qty >= 0)
);

CREATE TABLE shop_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    status TEXT NOT NULL
           CHECK (status IN ('pending', 'confirmed', 'cancelled')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE shop_order_items (
    order_id BIGINT NOT NULL REFERENCES shop_orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14, 2) NOT NULL CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

Trong ví dụ này, giả định các bảng `customers` và `products` đã được tạo trong schema thực hành. Nạp tồn kho:

```sql
INSERT INTO inventory (product_id, available_qty)
VALUES
    (101, 5),
    (102, 10),
    (103, 2);
```

### 10.2. Một thao tác nghiệp vụ gồm nhiều câu SQL

Giả sử khách 1 đặt:

- Hai sản phẩm 101, giá áp dụng 120.000 đồng mỗi sản phẩm.
- Một sản phẩm 102, giá áp dụng 30.000 đồng.

Luồng minh họa:

```sql
BEGIN;

INSERT INTO shop_orders (customer_id, status)
VALUES (1, 'pending')
RETURNING order_id;

-- Giả sử ứng dụng nhận order_id = 1.
-- Trừ tồn sản phẩm 101 nếu còn đủ 2.
UPDATE inventory
SET available_qty = available_qty - 2
WHERE product_id = 101
  AND available_qty >= 2
RETURNING product_id, available_qty;

-- Ứng dụng yêu cầu đúng 1 hàng được trả về.
-- Nếu không: ROLLBACK và dừng.

-- Trừ tồn sản phẩm 102 nếu còn đủ 1.
UPDATE inventory
SET available_qty = available_qty - 1
WHERE product_id = 102
  AND available_qty >= 1
RETURNING product_id, available_qty;

-- Ứng dụng yêu cầu đúng 1 hàng được trả về.
-- Nếu không: ROLLBACK và dừng.

INSERT INTO shop_order_items (
    order_id, line_no, product_id, quantity, unit_price_vnd
) VALUES
    (1, 1, 101, 2, 120000.00),
    (1, 2, 102, 1,  30000.00);

UPDATE shop_orders
SET status = 'confirmed'
WHERE order_id = 1
  AND status = 'pending';

-- Ứng dụng kiểm tra đúng 1 hàng được cập nhật.
COMMIT;
```

Đoạn SQL là **minh họa luồng thành công**; mã `order_id = 1` được giả định để dễ đọc. Trong ứng dụng thực tế, phải lấy ID từ `RETURNING` và truyền tham số an toàn, không hardcode. Nếu một câu `UPDATE inventory` trả về 0 hàng, ứng dụng phải rollback; không được bỏ qua lỗi rồi tiếp tục xác nhận đơn.

### 10.3. Điều gì xảy ra nếu sản phẩm thứ hai hết hàng?

Giả sử tồn kho sản phẩm 101 đủ, nhưng sản phẩm 102 có `available_qty = 0`.

1. Hàng đơn `shop_orders` đã được thêm trong transaction.
2. Tồn kho sản phẩm 101 đã bị giảm trong transaction.
3. Câu `UPDATE` cho sản phẩm 102 không trả hàng.
4. Ứng dụng phát hiện không đủ tồn và gọi `ROLLBACK`.
5. Hàng đơn mới và phần giảm tồn sản phẩm 101 đều bị hoàn tác.

Kết quả: không có đơn `confirmed` dở dang, và tồn kho sản phẩm 101 quay lại giá trị trước transaction.

### 10.4. Tại sao cập nhật có điều kiện tốt hơn kiểm tra trước ở ứng dụng?

Cách dễ mắc lỗi:

```text
Ứng dụng đọc available_qty = 1
Ứng dụng thấy 1 >= 1
Ứng dụng quyết định bán
Ứng dụng ghi available_qty = 0
```

Hai request có thể cùng đọc tồn kho là 1 trước khi một request ghi. Cả hai cùng nghĩ còn hàng.

Cách cập nhật có điều kiện:

```sql
UPDATE inventory
SET available_qty = available_qty - 1
WHERE product_id = 101
  AND available_qty >= 1
RETURNING available_qty;
```

DBMS phối hợp việc kiểm tra điều kiện và ghi trên hàng được cập nhật. Nếu hai transaction cạnh tranh, một transaction có thể cập nhật thành công; transaction còn lại phải đánh giá lại điều kiện trên phiên bản hàng phù hợp và có thể không còn hàng để cập nhật. Ứng dụng cần kiểm tra số hàng trả về.

### 10.5. Đơn có nhiều sản phẩm và thứ tự khóa

Nếu một đơn cần giữ nhiều sản phẩm, các transaction nên xử lý khóa theo một thứ tự ổn định, ví dụ `product_id` tăng dần. Điều này giảm nguy cơ hai transaction giữ khóa theo hai thứ tự ngược nhau rồi chờ lẫn nhau.

Đây là biện pháp giảm deadlock, không phải lời bảo đảm tuyệt đối. DBMS vẫn có thể phát hiện deadlock trong những luồng ghi phức tạp; ứng dụng phải có chính sách retry toàn transaction khi phù hợp.

## 11. Truy cập đồng thời: nhiều transaction có thể cùng chạy

Transaction không có nghĩa chỉ một người dùng được làm việc tại một thời điểm. DBMS được thiết kế để nhiều transaction có thể cùng đọc/ghi, trong khi vẫn áp dụng quy tắc khóa và isolation.

### 11.1. Ví dụ lost update

Một hàng tồn kho có `available_qty = 10`. Hai transaction cùng muốn giảm 3 và 4.

Nếu ứng dụng đọc số cũ 10 rồi tự tính giá trị tuyệt đối:

```text
T1 đọc 10
T2 đọc 10

T1 tính 10 - 3 = 7
T2 tính 10 - 4 = 6

T1 ghi 7
T2 ghi 6

Kết quả 6, nhưng đúng ra phải là 3.
```

Đây là dạng **lost update**: một thay đổi bị ghi đè bởi thay đổi khác dựa trên cùng giá trị cũ.

Dùng cập nhật tương đối trong SQL:

```sql
UPDATE inventory
SET available_qty = available_qty - 3
WHERE product_id = 101
  AND available_qty >= 3;
```

và tương tự cho transaction kia, kết hợp transaction/khóa phù hợp, giúp DBMS phối hợp cập nhật thay vì ứng dụng tự ghi một giá trị cũ.

### 11.2. Khóa hàng với `SELECT ... FOR UPDATE`

PostgreSQL hỗ trợ khóa hàng để một transaction chuẩn bị đọc rồi sửa hàng đó:

```sql
BEGIN;

SELECT account_id, balance_vnd
FROM accounts
WHERE account_id IN (1, 2)
ORDER BY account_id
FOR UPDATE;

-- Thực hiện kiểm tra và cập nhật khi các hàng đã được khóa.
UPDATE accounts
SET balance_vnd = balance_vnd - 100000
WHERE account_id = 1
  AND balance_vnd >= 100000;

UPDATE accounts
SET balance_vnd = balance_vnd + 100000
WHERE account_id = 2;

COMMIT;
```

`FOR UPDATE` khóa những hàng phù hợp để các transaction cạnh tranh phải chờ theo quy tắc khóa PostgreSQL. Thứ tự khóa ổn định giúp giảm một số tình huống deadlock.

Tuy nhiên, ví dụ sản xuất vẫn phải kiểm tra số hàng, xác nhận tài khoản tồn tại, số dư đủ, cùng loại tiền và xử lý mọi lỗi. Không nên giữ khóa trong lúc chờ người dùng hoặc gọi dịch vụ ngoài.

### 11.3. Không phải mọi thao tác đều cần khóa tường minh

Một câu `UPDATE` có điều kiện có thể đủ cho một quy tắc đơn giản trên một hàng. Khóa tường minh hữu ích khi cần đọc nhiều giá trị rồi quyết định cập nhật theo một bất biến chung.

Lựa chọn cơ chế phụ thuộc:

- Bất biến nằm trên một hàng hay nhiều hàng?
- Có thể diễn đạt thành một câu lệnh điều kiện nguyên tử không?
- Nhiều transaction có thể cập nhật cùng khóa không?
- Mức cô lập hiện tại có bảo đảm cần thiết không?
- Khi xung đột, ứng dụng có thể thử lại hay phải từ chối?

## 12. Isolation level: transaction nhìn thấy dữ liệu của nhau thế nào?

Các mức cô lập thường được nhắc tới trong SQL:

- `READ UNCOMMITTED`
- `READ COMMITTED`
- `REPEATABLE READ`
- `SERIALIZABLE`

Tên gọi là chung, nhưng **hành vi thực tế và chi tiết triển khai khác giữa DBMS**.

### 12.1. Những hiện tượng đồng thời thường gặp

| Hiện tượng | Mô tả |
| --- | --- |
| **Dirty read** | Transaction đọc dữ liệu mà transaction khác chưa commit |
| **Non-repeatable read** | Cùng một hàng được đọc hai lần nhưng giá trị khác vì transaction khác đã commit cập nhật |
| **Phantom read** | Một truy vấn theo điều kiện chạy lại thấy thêm/bớt hàng do transaction khác commit |
| **Lost update** | Một cập nhật ghi đè thay đổi của transaction khác |
| **Write skew** | Các transaction đọc cùng trạng thái rồi cập nhật những hàng khác nhau, kết hợp lại làm vi phạm một bất biến chung |

Không phải DBMS nào cũng cho phép mọi hiện tượng ở cùng mức isolation; cách ngăn chặn cũng khác nhau.

### 12.2. Hành vi các mức cô lập trong PostgreSQL

PostgreSQL dùng MVCC để hỗ trợ truy cập đồng thời. Tóm tắt cho các mức thông dụng:

| Mức trong PostgreSQL | Đặc điểm khái quát |
| --- | --- |
| `READ COMMITTED` | Mặc định; mỗi câu lệnh thường có snapshot riêng tại đầu câu lệnh. Không đọc dirty data; có thể gặp non-repeatable read và phantom trong transaction nhiều câu lệnh |
| `REPEATABLE READ` | Các câu đọc trong transaction dùng snapshot ổn định hơn; PostgreSQL ngăn non-repeatable read và phantom theo phân loại chuẩn, nhưng vẫn có thể có serialization anomaly |
| `SERIALIZABLE` | Theo dõi phụ thuộc để bảo đảm kết quả tương đương một thứ tự tuần tự; có thể hủy transaction và yêu cầu ứng dụng retry |
| `READ UNCOMMITTED` | PostgreSQL xử lý như `READ COMMITTED`; không cung cấp dirty read |

### 12.3. Ví dụ hai lần đọc ở READ COMMITTED

Transaction A:

```sql
BEGIN;
SELECT balance_vnd FROM accounts WHERE account_id = 1;
-- Giả sử đọc 500000.
-- Chưa kết thúc transaction.
```

Transaction B:

```sql
BEGIN;
UPDATE accounts
SET balance_vnd = balance_vnd - 100000
WHERE account_id = 1;
COMMIT;
```

Transaction A đọc lại:

```sql
SELECT balance_vnd FROM accounts WHERE account_id = 1;
COMMIT;
```

Ở `READ COMMITTED` của PostgreSQL, câu `SELECT` thứ hai của A có thể thấy 400.000 vì mỗi câu lệnh lấy snapshot mới. Điều này không phải dirty read: thay đổi của B đã commit.

Nếu A cần đọc nhất quán cùng một snapshot qua nhiều câu lệnh, có thể cân nhắc `REPEATABLE READ` hoặc một mô hình khác, tùy yêu cầu nghiệp vụ và tác động của xung đột.

### 12.4. SERIALIZABLE có thể yêu cầu retry

Ở mức `SERIALIZABLE`, PostgreSQL có thể hủy một transaction với lỗi serialization nếu phát hiện cấu trúc phụ thuộc có nguy cơ làm kết quả không tương đương thứ tự tuần tự. Ứng dụng phải sẵn sàng **thử lại toàn bộ transaction** khi lỗi này xảy ra.

Không nên chỉ chạy lại câu lệnh cuối: các quyết định trước đó có thể dựa trên snapshot đã không còn hợp lệ. Retry phải bắt đầu từ đầu transaction, với giới hạn số lần và xử lý backoff thích hợp.

## 13. Deadlock: khi các transaction chờ nhau

Deadlock có thể xảy ra khi:

- Transaction A khóa hàng 1 rồi chờ hàng 2.
- Transaction B khóa hàng 2 rồi chờ hàng 1.

```mermaid
flowchart TD
    A["Transaction A khóa hàng 1"] --> B["A chờ hàng 2"]
    C["Transaction B khóa hàng 2"] --> D["B chờ hàng 1"]
    B --> E["Deadlock: A và B chờ lẫn nhau"]
    D --> E
    E --> F["DBMS phát hiện và hủy một transaction"]
    F --> G["Ứng dụng xử lý lỗi / retry phù hợp"]
```

DBMS có cơ chế phát hiện deadlock và thường hủy một transaction làm nạn nhân để giải phóng hệ thống. Ứng dụng cần nhận diện lỗi và có chính sách thử lại toàn transaction khi phù hợp.

### 13.1. Cách giảm nguy cơ deadlock

- Khóa nhiều hàng theo một thứ tự ổn định, ví dụ ID tăng dần.
- Giữ transaction ngắn.
- Tránh chờ tương tác người dùng trong khi giữ khóa.
- Cập nhật đúng phạm vi hàng cần thiết.
- Thiết kế chỉ mục cho điều kiện lọc để giảm thời gian tìm hàng và giữ khóa không cần thiết.
- Retry có giới hạn khi DBMS trả lỗi deadlock.

Không có thiết kế nào bảo đảm tuyệt đối không deadlock trong mọi workload phức tạp; cần quan sát và xử lý lỗi đúng cách.

## 14. Retry, timeout và idempotency

Một vấn đề thực tế: ứng dụng gửi transaction, DBMS commit thành công nhưng kết nối mất trước khi ứng dụng nhận phản hồi. Ứng dụng không biết giao dịch đã commit hay chưa.

Nếu người dùng bấm nút lần nữa và hệ thống tạo một chuyển tiền mới, có thể bị **thực hiện hai lần**.

### 14.1. Idempotency key

Một cách phổ biến là client gửi một khóa yêu cầu duy nhất, ví dụ `request_id`. DBMS đặt `UNIQUE` để một yêu cầu nghiệp vụ chỉ được ghi nhận một lần theo phạm vi đã định nghĩa.

```sql
CREATE TABLE transfer_requests (
    request_id TEXT PRIMARY KEY,
    from_account_id BIGINT NOT NULL REFERENCES accounts(account_id),
    to_account_id BIGINT NOT NULL REFERENCES accounts(account_id),
    amount_vnd NUMERIC(18, 2) NOT NULL CHECK (amount_vnd > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Trong transaction chuyển tiền, ứng dụng có thể:

1. Thử chèn `request_id`.
2. Nếu đã tồn tại, tra kết quả cũ và không tạo giao dịch mới.
3. Nếu mới, thực hiện cập nhật số dư và ghi lịch sử trong cùng transaction.
4. Commit toàn bộ.

Ràng buộc duy nhất giúp chống tạo nhiều bản ghi cho cùng khóa yêu cầu. Ứng dụng vẫn phải xác minh một `request_id` đã tồn tại có cùng nội dung nghiệp vụ hay không; không được dùng lại khóa cho số tiền/tài khoản khác.

### 14.2. Idempotency không giống retry vô điều kiện

Retry là gửi lại thao tác sau lỗi hoặc timeout. Idempotency là bảo đảm việc gửi lại cùng yêu cầu **không lặp tác dụng nghiệp vụ**.

- Retry không có idempotency có thể tạo giao dịch trùng.
- Idempotency không thay thế transaction: ghi dấu request và cập nhật số dư vẫn cần cùng ranh giới commit.
- Một request mới có `request_id` mới vẫn là một thao tác mới.
- Cần chính sách lưu trữ khóa idempotency đủ lâu theo thời gian retry và quy định nghiệp vụ.

## 15. Transaction không bao trùm hệ thống bên ngoài

Giả sử khi chuyển tiền, ứng dụng muốn:

1. Trừ tiền tài khoản A.
2. Cộng tiền tài khoản B.
3. Ghi lịch sử.
4. Gửi email xác nhận.
5. Cập nhật hệ thống thông báo.

Transaction PostgreSQL chỉ bao trùm dữ liệu được ghi trong **transaction PostgreSQL đó**. Nó không tự rollback email đã gửi hoặc thay đổi đã commit trong dịch vụ khác.

### 15.1. Tránh dual write bằng transactional outbox

Một giải pháp thường dùng là ghi **sự kiện outbox** cùng transaction với thay đổi nghiệp vụ. Một worker đọc outbox sau commit rồi gửi thông điệp ra ngoài.

```mermaid
flowchart TD
    A["Yêu cầu chuyển tiền"] --> T["PostgreSQL transaction"]
    T --> B["Cập nhật số dư"]
    T --> C["Ghi transfer history"]
    T --> D["Ghi outbox event"]
    B --> E{"COMMIT"}
    C --> E
    D --> E
    E -->|Thành công| W["Outbox publisher"]
    E -->|Rollback| X["Không có thay đổi đã commit"]
    W --> Q["Queue / message broker"]
    Q --> R["Consumer gửi email / cập nhật read model"]
```

Nếu transaction rollback, bản ghi outbox cũng rollback. Nếu commit, worker có thể tiếp tục gửi sự kiện. Consumer vẫn phải xử lý thông điệp lặp, retry và thứ tự; outbox không biến toàn bộ hệ thống thành một transaction ACID duy nhất.

### 15.2. Giao dịch phân tán và Saga

Khi workflow đi qua nhiều dịch vụ có database riêng, mỗi dịch vụ thường thực hiện transaction cục bộ. **Saga** tổ chức chuỗi bước và các hành động bù trừ (compensating actions) khi bước sau thất bại.

Ví dụ đặt hàng:

1. Dịch vụ đơn hàng tạo đơn `pending`.
2. Dịch vụ kho giữ hàng.
3. Dịch vụ thanh toán thu tiền.
4. Dịch vụ đơn hàng xác nhận.

Nếu thanh toán thất bại sau khi giữ hàng, hệ thống có thể gọi hành động bù trừ để giải phóng hàng và chuyển đơn sang trạng thái phù hợp.

Hành động bù trừ **không phải rollback vật lý của transaction cũ**. Nó là một thao tác nghiệp vụ mới, có thể thất bại và cần retry/đối soát. Vì vậy Saga cần trạng thái, idempotency, timeout, giám sát và quy trình xử lý sự cố.

## 16. Những thao tác không nên để trong transaction quá lâu

Một transaction dài có thể:

- Giữ khóa hàng/bảng lâu hơn cần thiết.
- Làm transaction khác phải chờ hoặc tăng deadlock.
- Giữ snapshot cũ và cản trở dọn dẹp phiên bản dữ liệu cũ trong DBMS dùng MVCC.
- Tăng dung lượng WAL hoặc dữ liệu cần phục hồi trong một số tình huống.
- Giữ kết nối và tài nguyên DBMS trong thời gian dài.
- Làm rollback tốn thời gian nếu có nhiều thay đổi.

Tránh:

```text
BEGIN;
UPDATE orders ...;

-- Chờ người dùng xác nhận trên giao diện 30 giây.
-- Gọi API thanh toán qua mạng.
-- Gửi email.
-- Chờ một dịch vụ khác phản hồi.

COMMIT;
```

Nên chia thành transaction ngắn, lưu trạng thái trung gian có ý nghĩa, và dùng outbox/workflow để xử lý hệ thống bên ngoài.

### 16.1. Không để transaction treo do quên commit/rollback

Một kết nối có thể bị bỏ quên trong trạng thái transaction mở. Trong PostgreSQL, điều này có thể giữ tài nguyên và snapshot, làm ảnh hưởng hoạt động khác.

Ứng dụng nên:

- Dùng cấu trúc quản lý transaction tự động (transaction context/try-finally) trong driver/framework.
- Luôn commit hoặc rollback trên mọi nhánh.
- Đặt timeout phù hợp cho câu lệnh và transaction.
- Theo dõi transaction mở lâu.
- Không tái sử dụng kết nối đang ở trạng thái lỗi mà chưa rollback.

## 17. Thử lỗi để hiểu transaction

Một cách học tốt là xác định **lỗi ở bước nào** và dự đoán dữ liệu cuối cùng sau commit/rollback.

### 17.1. Constraint lỗi giữa transaction

```sql
BEGIN;

INSERT INTO accounts (
    account_id, owner_name, currency_code, balance_vnd
) VALUES (10, 'Dũng', 'VND', 100000);

-- Lỗi: balance âm vi phạm CHECK.
UPDATE accounts
SET balance_vnd = -1
WHERE account_id = 10;

-- Trong PostgreSQL, transaction đang ở trạng thái aborted.
-- Cần rollback; không thể cứ tiếp tục COMMIT như bình thường.
ROLLBACK;
```

Sau rollback, hàng tài khoản 10 cũng không tồn tại. Đây là ví dụ cho tính nguyên tử.

### 17.2. Lệnh UPDATE không tìm thấy hàng không tự động là lỗi SQL

```sql
BEGIN;

UPDATE accounts
SET balance_vnd = balance_vnd + 1000
WHERE account_id = 999;

COMMIT;
```

Câu lệnh có thể chạy thành công về mặt cú pháp và cập nhật **0 hàng**. Nếu nghiệp vụ yêu cầu tài khoản 999 bắt buộc phải tồn tại, ứng dụng phải kiểm tra số hàng được cập nhật. DBMS không thể tự suy ra rằng “0 hàng” là thất bại nghiệp vụ.

### 17.3. Rollback không xóa những gì đã commit trước đó

```sql
BEGIN;
UPDATE accounts
SET balance_vnd = balance_vnd - 1000
WHERE account_id = 1;
COMMIT;

BEGIN;
UPDATE accounts
SET balance_vnd = balance_vnd + 1000
WHERE account_id = 2;
ROLLBACK;
```

Transaction thứ nhất đã commit nên không bị rollback của transaction thứ hai tác động. Ranh giới transaction rất quan trọng: **rollback chỉ hoàn tác phần chưa commit thuộc transaction hiện tại**.

## 18. Bài thực hành: từ thao tác nghiệp vụ đến transaction

Các bài dùng khái niệm và schema `accounts`, `transfers`, `inventory`, `shop_orders`, `shop_order_items` ở trên. Khi thử câu lệnh ghi, hãy dùng môi trường thực hành và `ROLLBACK` nếu muốn giữ nguyên dữ liệu mẫu.

### Bài 1 — Xác định số câu lệnh và bất biến

Một yêu cầu chuyển 200.000 đồng từ A sang B cần trừ nguồn, cộng đích và ghi lịch sử.

**Câu hỏi:** có bao nhiêu thay đổi dữ liệu? Những thay đổi nào phải cùng thành công?

**Đáp án:** ít nhất ba thay đổi logic: cập nhật số dư nguồn, cập nhật số dư đích và thêm lịch sử. Nếu nghiệp vụ yêu cầu số dư/lịch sử nhất quán, chúng phải nằm trong cùng transaction cục bộ.

### Bài 2 — Dự đoán lỗi khi không có transaction

Ba câu lệnh chuyển tiền tự commit riêng. Câu thứ hai lỗi.

**Đáp án:** câu thứ nhất có thể đã commit và trừ tiền nguồn; câu thứ hai không cộng tiền đích; câu thứ ba không chạy hoặc không ghi. Trạng thái dở dang có thể tồn tại.

### Bài 3 — Viết transaction chuyển tiền

Viết `BEGIN`, trừ 100.000 ở tài khoản 1 nếu đủ tiền, cộng 100.000 ở tài khoản 2, thêm một hàng `transfers`, rồi `COMMIT`.

**Tiêu chí:** phải kiểm tra đúng một hàng nguồn và đích được cập nhật; nếu bất kỳ bước bắt buộc nào không đạt, rollback.

### Bài 4 — Giải thích ACID

Cho ví dụ đặt hàng gồm tạo đơn, giảm tồn và thêm dòng hàng. Hãy chỉ ra:

- Atomicity bảo vệ điều gì?
- Consistency dựa vào những constraint nào?
- Isolation cần thiết ở tình huống nào?
- Durability áp dụng khi nào?

**Đáp án gợi ý:** Atomicity ngăn đơn và tồn kho bị lưu một nửa; Consistency được hỗ trợ bởi FK, CHECK, NOT NULL và quy tắc nghiệp vụ; Isolation xử lý hai khách mua cùng sản phẩm cuối; Durability áp dụng sau commit thành công.

### Bài 5 — Câu UPDATE trả về 0 hàng

```sql
UPDATE inventory
SET available_qty = available_qty - 1
WHERE product_id = 101
  AND available_qty >= 1
RETURNING product_id;
```

**Câu hỏi:** nếu không có hàng trả về, có chắc chắn câu SQL bị lỗi không? Ứng dụng nên làm gì?

**Đáp án:** không. Câu lệnh có thể hợp lệ nhưng cập nhật 0 hàng vì sản phẩm không tồn tại hoặc tồn kho không đủ. Nếu giữ hàng là bước bắt buộc, ứng dụng rollback transaction và báo không đủ tồn/không tìm thấy sản phẩm theo quy tắc phù hợp.

### Bài 6 — Dùng SAVEPOINT

Một đơn có thể áp dụng coupon tùy chọn. Nếu coupon không hợp lệ, đơn nháp vẫn có thể được tạo.

**Câu hỏi:** dùng `SAVEPOINT` ở đâu và rollback phần nào?

**Đáp án:** tạo đơn trước savepoint; đặt savepoint trước thao tác coupon; nếu coupon lỗi thì rollback tới savepoint, xử lý lỗi và tiếp tục phần hợp lệ. Không dùng savepoint để che lỗi ở bước bắt buộc.

### Bài 7 — Lost update

Hai transaction cùng đọc số dư 500.000. Một transaction trừ 100.000, transaction kia trừ 200.000 bằng cách ghi các giá trị tuyệt đối đã tính từ số dư cũ.

**Đáp án:** một cập nhật có thể ghi đè cập nhật kia. Dùng `UPDATE ... SET balance = balance - amount WHERE balance >= amount`, khóa hoặc optimistic version và xử lý xung đột.

### Bài 8 — Deadlock

Transaction A khóa tài khoản 1 rồi 2; transaction B khóa tài khoản 2 rồi 1.

**Câu hỏi:** vì sao deadlock xảy ra? Giải pháp giảm rủi ro?

**Đáp án:** mỗi transaction giữ một khóa và chờ khóa còn lại. Khóa các tài khoản theo thứ tự ID ổn định, giữ transaction ngắn và retry toàn transaction nếu DBMS hủy do deadlock.

### Bài 9 — READ COMMITTED

Transaction A đọc số dư 500.000. Transaction B cập nhật và commit 400.000. Transaction A đọc lại trong cùng transaction ở PostgreSQL `READ COMMITTED`.

**Đáp án:** câu đọc thứ hai có thể thấy 400.000 vì mỗi câu lệnh dùng snapshot mới. Đây không phải dirty read.

### Bài 10 — SERIALIZABLE

Một transaction ở `SERIALIZABLE` bị serialization failure.

**Câu hỏi:** chỉ chạy lại câu UPDATE cuối có đủ không?

**Đáp án:** thường không. Phải retry toàn bộ transaction vì các quyết định trước đó có thể dựa trên snapshot/xung đột đã khiến transaction bị hủy.

### Bài 11 — Retry sau timeout

Client gửi yêu cầu chuyển tiền nhưng mất kết nối trước khi nhận kết quả. Không biết commit đã xảy ra chưa.

**Câu hỏi:** làm sao tránh chuyển tiền hai lần khi client gửi lại?

**Đáp án:** dùng `request_id`/idempotency key duy nhất, lưu khóa cùng thay đổi nghiệp vụ trong transaction, tra kết quả cũ khi nhận lại cùng yêu cầu.

### Bài 12 — Transaction và email

Hệ thống ghi đơn thành công rồi gửi email; email thất bại.

**Câu hỏi:** rollback DB có thể thu hồi email hoặc bảo đảm gửi lại không?

**Đáp án:** không. Ghi sự kiện outbox trong cùng transaction với đơn; worker gửi sau commit, có retry và consumer idempotent.

### Bài 13 — Phân biệt transaction với Saga

Đơn hàng, kho và thanh toán nằm ở ba dịch vụ có ba database riêng.

**Câu hỏi:** một `BEGIN ... COMMIT` ở database đơn hàng có bao trùm cả ba không?

**Đáp án:** không. Mỗi DBMS có transaction cục bộ. Có thể dùng Saga với trạng thái workflow và hành động bù trừ; bù trừ là thao tác nghiệp vụ mới, không phải rollback transaction cũ.

### Bài 14 — Xác định ranh giới transaction

Một quy trình đặt hàng có bước tạo đơn, giữ hàng, chờ người dùng chọn phương thức vận chuyển trong 2 phút, thanh toán qua API, rồi xác nhận đơn.

**Câu hỏi:** có nên giữ một transaction DBMS mở suốt hai phút và trong lúc gọi API không?

**Đáp án:** thường không. Chia thành các transaction ngắn, lưu trạng thái trung gian, dùng outbox/Saga và xử lý timeout/retry.

### Bài 15 — Kiểm tra sau rollback

Chạy một transaction thêm tài khoản mới rồi `ROLLBACK`. Sau đó truy vấn ID vừa thêm.

**Đáp án:** không có hàng được lưu sau rollback. Nếu một transaction trước đó đã commit, rollback của transaction sau không ảnh hưởng nó.

## 19. Checklist thiết kế một thao tác nghiệp vụ nhiều câu lệnh

Trước khi triển khai transaction, hãy trả lời:

- [ ] Thao tác nghiệp vụ cần đạt kết quả cuối cùng nào?
- [ ] Những bảng/hàng nào cần được đọc và thay đổi?
- [ ] Những thay đổi nào **bắt buộc cùng thành công hoặc cùng thất bại**?
- [ ] Ranh giới transaction đã bao trùm đúng các thay đổi đó chưa?
- [ ] Constraint nào bảo vệ PK, FK, miền giá trị và tính duy nhất?
- [ ] Những câu UPDATE/DELETE bắt buộc phải kiểm tra số hàng được tác động?
- [ ] Có điều kiện ghi nguyên tử như `WHERE balance >= amount` hoặc `WHERE stock >= quantity` không?
- [ ] Có xung đột đồng thời, lost update, write skew hay deadlock cần xét?
- [ ] Isolation level có phù hợp và ứng dụng có retry toàn transaction khi cần?
- [ ] Khóa nhiều hàng có thứ tự nhất quán không?
- [ ] Transaction có bị giữ trong lúc chờ người dùng hoặc gọi dịch vụ ngoài không?
- [ ] Có idempotency key để xử lý request gửi lại sau timeout không?
- [ ] Có ghi outbox nếu cần phát sự kiện sau commit?
- [ ] Có quy trình bù trừ/Saga nếu workflow đi qua nhiều dịch vụ?
- [ ] Có xử lý đầy đủ nhánh lỗi, rollback, savepoint và transaction aborted?
- [ ] Đã thử các trường hợp thành công, thiếu hàng, thiếu tồn, lỗi constraint, timeout, retry và hai request đồng thời?
- [ ] Đã đo thời gian transaction, lock wait, deadlock và số lần retry khi chạy thực tế?

## 20. Tổng kết

Một **thao tác nghiệp vụ** có thể cần nhiều câu lệnh dữ liệu vì một kết quả người dùng nhìn thấy thường liên quan nhiều hàng, nhiều bảng và nhiều bất biến. Nếu mỗi câu lệnh tự commit riêng, lỗi giữa chừng có thể để lại trạng thái dở dang. **Transaction** tạo ranh giới để các thay đổi dữ liệu liên quan được commit cùng nhau hoặc rollback khi không thể hoàn tất.

Năm nguyên tắc cần nhớ:

1. **Xác định ranh giới từ nghiệp vụ.** Gom những thay đổi phải cùng thành công/thất bại; không gom cả quy trình mạng dài vào một transaction.
2. **Dùng ACID đúng nghĩa.** Atomicity nhóm thay đổi; Consistency dựa trên constraint và quy tắc nghiệp vụ; Isolation xử lý đồng thời; Durability bảo vệ dữ liệu sau commit.
3. **Kết hợp transaction với constraint và kiểm tra số hàng.** Một câu SQL chạy không lỗi nhưng cập nhật 0 hàng vẫn có thể là thất bại nghiệp vụ.
4. **Thiết kế cho đồng thời và retry.** Cập nhật có điều kiện, khóa theo thứ tự ổn định, isolation phù hợp, retry toàn transaction và idempotency key giúp tránh các lỗi phổ biến.
5. **Tách hệ thống bên ngoài khỏi transaction cục bộ.** Dùng outbox, consumer idempotent hoặc Saga khi cần phối hợp nhiều dịch vụ.

Câu hỏi quan trọng trước khi viết `BEGIN` không chỉ là **“có bao nhiêu câu SQL?”**, mà là **“những thay đổi nào cùng tạo nên một kết quả nghiệp vụ, và nếu một bước thất bại thì hệ thống phải trở về trạng thái nào?”**. Trả lời rõ câu hỏi đó giúp đặt transaction đúng ranh giới, giữ dữ liệu nhất quán và xây dựng ứng dụng có thể phục hồi khi gặp lỗi hoặc nhiều người dùng thao tác đồng thời.
