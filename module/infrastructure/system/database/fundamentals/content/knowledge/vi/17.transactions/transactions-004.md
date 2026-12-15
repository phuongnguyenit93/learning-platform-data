# Tính nhất quán (Consistency) và các bất biến nghiệp vụ

Giả sử hai tài khoản có tổng số dư 1.500.000 đồng. Khi chuyển 200.000 đồng từ tài khoản A sang B, hệ thống phải ghi nợ A và ghi có B sao cho:

- Không tài khoản nào có số dư âm nếu sản phẩm không cho phép thấu chi.
- Tổng số dư của hai tài khoản **không tự tăng hoặc giảm chỉ vì chuyển tiền nội bộ**.
- Một yêu cầu chuyển khoản không bị thực hiện hai lần khi ứng dụng gửi lại.
- Nếu có lỗi ở giữa, cơ sở dữ liệu không được để lại trạng thái “A đã bị trừ nhưng B chưa được cộng”.

Các yêu cầu này là ví dụ của **bất biến nghiệp vụ (business invariants)**: những quy tắc phải luôn đúng ở các trạng thái dữ liệu được chấp nhận. Trong mô hình **ACID** của giao dịch, chữ **C – Consistency (tính nhất quán)** mô tả mục tiêu chuyển cơ sở dữ liệu từ **một trạng thái hợp lệ sang một trạng thái hợp lệ khác** theo những ràng buộc đã được xác định.

Tuy nhiên, RDBMS không tự hiểu mọi quy tắc nghiệp vụ. Tính nhất quán chỉ được bảo đảm ở mức các quy tắc **được biểu đạt và thực thi đúng** qua kiểu dữ liệu, khóa, ràng buộc, giao dịch, kiểm soát đồng thời và logic ứng dụng. Vì vậy, câu hỏi quan trọng không phải “cơ sở dữ liệu có ACID hay không?” mà là: **Bất biến nào phải đúng, cơ chế nào cưỡng chế nó và cơ chế đó có còn đúng khi nhiều giao dịch chạy đồng thời không?**

Bài thuộc chương **Giao dịch** của module **DATABASE_FUNDAMENTALS**, nối kiến thức về khóa, ràng buộc toàn vẹn, mô hình quan hệ, SQL, truy cập đồng thời và vận hành cơ sở dữ liệu. Các đoạn mã thực hành sử dụng **PostgreSQL**; không nên giả định mọi RDBMS có cú pháp hoặc mức cô lập giống hệt.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích **Consistency trong ACID** mà không nhầm với nhất quán của các bản sao phân tán.
2. Phát biểu bất biến nghiệp vụ thành điều kiện có thể kiểm tra.
3. Chọn đúng công cụ: **`PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `NOT NULL`, `CHECK`**, giao dịch, khóa và logic ứng dụng.
4. Phân biệt **tính nguyên tử (Atomicity)** với **tính nhất quán (Consistency)** và **tính cô lập (Isolation)**.
5. Viết một giao dịch chuyển tiền không để lại trạng thái ghi dở, đồng thời giải thích giới hạn của giải pháp.
6. Nhận diện **write skew**: hai giao dịch cùng thấy trạng thái hợp lệ nhưng khi cùng chốt có thể phá vỡ bất biến nhiều hàng.
7. Phân tích ràng buộc có thể **hoãn đến `COMMIT`** và những ràng buộc không được hoãn trong PostgreSQL.
8. Thiết kế kiểm thử vi phạm ràng buộc, giao dịch lỗi, cạnh tranh, retry và đối soát dữ liệu.

## 2. Consistency trong ACID nghĩa là gì?

ACID là nhóm tính chất giao dịch:

| Tính chất | Câu hỏi trọng tâm | Ví dụ |
|---|---|---|
| **A – Atomicity** | Các thay đổi trong một giao dịch có được chốt như một đơn vị, hoặc được hoàn tác khi thất bại? | Không để lại nửa giao dịch chuyển tiền |
| **C – Consistency** | Trạng thái được chốt có tuân thủ các quy tắc toàn vẹn và bất biến được thiết kế không? | Không có số dư âm nếu bị cấm; tổng tiền chuyển nội bộ được bảo toàn |
| **I – Isolation** | Những giao dịch đồng thời tương tác thế nào, và có thể sinh bất thường nào? | Hai người cùng đặt chiếc ghế cuối cùng |
| **D – Durability** | Sau khi giao dịch được xác nhận chốt, thay đổi có được duy trì theo bảo đảm lưu trữ/khôi phục của hệ không? | Đơn đã thanh toán vẫn tồn tại sau khi ứng dụng khởi động lại |

Consistency nói về **đúng quy tắc**, không phải “dữ liệu ở hai nơi trông giống hệt nhau”.

### 2.1. Mô hình chuyển trạng thái

Ký hiệu trạng thái cơ sở dữ liệu là `S`, và tập các trạng thái thỏa mọi bất biến đã xác định là `V`:

```text
Trạng thái ban đầu S0 ∈ V
       |
       | Giao dịch T
       v
Trạng thái kết thúc S1 ∈ V
```

Một giao dịch **được thiết kế đúng** phải giữ trạng thái cuối trong `V`, với điều kiện bắt đầu từ trạng thái hợp lệ và xét đúng các giao dịch đồng thời. Nếu giao dịch không thể đáp ứng quy tắc, nó phải thất bại/rollback hoặc không được chốt ở trạng thái vi phạm.

```mermaid
flowchart LR
    A["S0: Trạng thái hợp lệ"] --> B["Các bước trong giao dịch"]
    B --> C{"Các ràng buộc và\nbất biến được bảo vệ?"}
    C -->|"Có"| D["COMMIT → S1 hợp lệ"]
    C -->|"Không / lỗi"| E["ROLLBACK → không giữ thay đổi dở"]
```

Sơ đồ trên mô tả **mục tiêu của hệ thống được thiết kế đúng**, không khẳng định rằng chỉ cần viết `BEGIN` và `COMMIT` thì mọi bất biến nghiệp vụ tự được kiểm tra.

### 2.2. Bất biến tồn tại trong định nghĩa nghiệp vụ, không tự xuất hiện trong DB

Ví dụ, với bảng `inventory`:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);
```

Hệ quản trị sẽ từ chối việc lưu `quantity = -1`. Nhưng nếu nghiệp vụ còn yêu cầu “**không được xác nhận nhiều đơn hơn số hàng đã giữ chỗ**”, chỉ `CHECK (quantity >= 0)` vẫn chưa đủ: ứng dụng phải tổ chức đặt chỗ và cập nhật tồn kho an toàn khi nhiều giao dịch cùng bán hàng.

**Quy tắc không được khai báo hoặc cưỡng chế thì không tự nhiên được ACID bảo vệ.** Ví dụ, một trường `email` không có `UNIQUE` có thể chứa giá trị trùng dù các lệnh `INSERT` đều được thực hiện trong giao dịch.

## 3. Thế nào là bất biến nghiệp vụ?

**Bất biến nghiệp vụ** là một thuộc tính của dữ liệu và trạng thái hệ thống mà nghiệp vụ yêu cầu phải được giữ đúng qua các thao tác hợp lệ. Nó có thể được diễn đạt thành một điều kiện logic.

Ví dụ:

| Bất biến | Cách phát biểu kiểm chứng | Phạm vi |
|---|---|---|
| Số lượng tồn kho không âm | `quantity >= 0` | Một hàng |
| Email duy nhất trong từng tổ chức | Không có hai người cùng `(organization_id, normalized_email)` | Nhiều hàng |
| Đơn thuộc khách hàng tồn tại | Mỗi `customer_id` của đơn trỏ tới hàng khách tương ứng | Nhiều bảng |
| Một phòng chỉ được đặt một lần trong cùng khung giờ rời rạc | Không có hai bản ghi cùng `(room_id, slot_id)` | Nhiều hàng |
| Khoảng đặt không chồng lấn | Hai khoảng thời gian của cùng phòng không giao nhau theo quy tắc | Nhiều hàng |
| Chuyển tiền nội bộ bảo toàn tổng | Tổng ghi nợ và ghi có tương ứng; không tự sinh tiền | Nhiều hàng / nhiều bước |
| Luôn có ít nhất một bác sĩ trực một ca | Số bác sĩ `on_call = TRUE` cho mỗi ca phải ≥ 1 | Nhiều hàng |
| Một lần thanh toán không bị xử lý lặp | Một mã yêu cầu/idempotency key chỉ tạo một hiệu ứng nghiệp vụ | Nhiều thao tác / sự kiện |
| Chỉ người được phép mới duyệt đơn | Quyền người thao tác khớp trạng thái và phạm vi đơn | Ứng dụng / quyền / giao dịch |

Bất biến **khác với một báo cáo mong muốn đúng**. Ví dụ, `order_total` trong một bảng tổng hợp có thể được tính lại từ dòng hàng; nếu hệ thống đã chấp nhận độ trễ của cache, “cache luôn bằng nguồn ở mọi thời điểm” không phải bất biến được cam kết. Nhưng “khi chốt sổ, tổng chốt bằng các giao dịch hợp lệ theo thời điểm chốt” có thể là một bất biến bắt buộc.

### 3.1. Ba câu hỏi trước khi viết ràng buộc

Với mỗi quy tắc, hãy trả lời:

1. **Điều kiện chính xác là gì?** Ví dụ `amount > 0` hay `amount >= 0`? Được phép thiếu dữ liệu không?
2. **Điều kiện phải đúng khi nào?** Sau mọi câu lệnh, ở `COMMIT`, khi chuyển trạng thái, hay ở thời điểm đọc báo cáo?
3. **Những thao tác nào có thể phá vỡ điều kiện?** `INSERT`, `UPDATE`, `DELETE`, chuyển chủ, hủy đơn, retry, cập nhật từ nhiều phiên hoặc thay đổi từ dịch vụ ngoài?

Cần cả ba để chọn công cụ kiểm soát phù hợp.

## 4. Phân loại bất biến theo cơ chế cưỡng chế

Không phải mọi ràng buộc đều có độ phức tạp như nhau.

| Loại quy tắc | Ví dụ | Công cụ nên cân nhắc |
|---|---|---|
| **Miền giá trị và sự hiện diện** | Số dư không âm, mã đơn bắt buộc | Kiểu dữ liệu, `NOT NULL`, `CHECK` |
| **Định danh duy nhất** | Mã đơn, mã yêu cầu thanh toán | `PRIMARY KEY`, `UNIQUE` |
| **Toàn vẹn tham chiếu** | Đơn phải thuộc khách hàng hợp lệ | `FOREIGN KEY`, quy tắc xóa/cập nhật |
| **Điều kiện giữa cột cùng hàng** | `starts_at < ends_at` | `CHECK` kết hợp `NOT NULL` phù hợp |
| **Duy nhất có điều kiện** | Mỗi người chỉ một địa chỉ chính | Chỉ mục duy nhất có điều kiện trong PostgreSQL hoặc mô hình khác |
| **Tổng hợp/nhiều hàng** | Ít nhất một bác sĩ trực | Giao dịch, khóa, mức cô lập, trigger/quy trình phù hợp |
| **Nhiều bước ghi** | Trừ tiền A và cộng tiền B | Giao dịch nguyên tử, kiểm tra điều kiện và xử lý lỗi |
| **Tương tác dịch vụ ngoài** | Trừ tiền trong DB và gọi cổng thanh toán | Thiết kế hệ phân tán, trạng thái, outbox/idempotency, đối soát |

Một quy tắc ở mức **nhiều hàng** không thể được thay thế đáng tin cậy bằng một `CHECK` đơn giản trên một hàng. Một quy tắc thuộc **nhiều dịch vụ độc lập** cũng không tự được một giao dịch trên một cơ sở dữ liệu duy nhất bao phủ.

## 5. Ví dụ đầu tiên: số dư không âm

Xét bảng tài khoản:

```sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    owner_name VARCHAR(100) NOT NULL,
    balance NUMERIC(14, 2) NOT NULL,
    CONSTRAINT accounts_balance_nonnegative CHECK (balance >= 0)
);
```

Các ràng buộc bảo vệ:

- `PRIMARY KEY (account_id)`: mỗi tài khoản có mã định danh duy nhất.
- `NOT NULL`: mọi tài khoản đều có số dư được xác định.
- `CHECK (balance >= 0)`: không lưu số dư âm.

Nếu bỏ `NOT NULL`, biểu thức `CHECK (balance >= 0)` **không tự từ chối `NULL`**: so sánh với `NULL` cho kết quả `UNKNOWN`, và `CHECK` cho phép kết quả không phải `FALSE`. Cần phối hợp đúng các ràng buộc.

### 5.1. Tạo dữ liệu hợp lệ

```sql
INSERT INTO accounts (account_id, owner_name, balance)
VALUES
    (1, 'An', 1000.00),
    (2, 'Bình', 500.00);
```

Tổng số dư ban đầu:

```sql
SELECT SUM(balance) AS total_balance
FROM accounts;
```

Kết quả là `1500.00` (đơn vị tiền giả định dùng cho ví dụ).

### 5.2. Thử một cập nhật không hợp lệ

```sql
-- Chạy riêng để quan sát lỗi CHECK.
UPDATE accounts
SET balance = -20.00
WHERE account_id = 1;
```

Hệ quản trị từ chối thao tác này vì vi phạm `accounts_balance_nonnegative`. Nếu câu lệnh chạy trong một giao dịch tường minh PostgreSQL, lỗi có thể khiến giao dịch chuyển sang trạng thái lỗi và cần `ROLLBACK` trước khi tiếp tục.

**Nhưng vẫn còn lỗ hổng:** người dùng có quyền ghi trực tiếp có thể làm:

```sql
-- Không vi phạm CHECK nhưng có thể sai nghiệp vụ nếu tùy ý sinh tiền.
UPDATE accounts
SET balance = balance + 100
WHERE account_id = 1;
```

Số dư vẫn không âm, nhưng tiền đã tăng 100 mà không có nguồn hay giao dịch hợp lệ. `CHECK` **không biết tiền ấy từ đâu**. Đây là ví dụ điển hình của một bất biến **không chỉ thuộc một hàng**.

Để bảo toàn ví dụ thực hành ở các phần sau, **không chạy** câu `UPDATE + 100` minh họa này, hoặc khôi phục dữ liệu trước khi tiếp tục.

## 6. Chuyển tiền: Atomicity giúp gì, Consistency đòi hỏi gì?

Giả sử chuyển `200` từ tài khoản 1 sang tài khoản 2. Trạng thái mong muốn:

| Tài khoản | Trước chuyển | Sau chuyển |
|---:|---:|---:|
| 1 | 1000.00 | 800.00 |
| 2 | 500.00 | 700.00 |
| **Tổng** | **1500.00** | **1500.00** |

Một cách viết thiếu an toàn là chạy hai lệnh độc lập ở chế độ autocommit:

```sql
-- KHÔNG nên triển khai nghiệp vụ theo hai commit độc lập.
UPDATE accounts SET balance = balance - 200 WHERE account_id = 1;
UPDATE accounts SET balance = balance + 200 WHERE account_id = 2;
```

Nếu lệnh đầu chốt thành công nhưng lệnh sau thất bại do lỗi ứng dụng hoặc kết nối, trạng thái cuối có thể giữ **tài khoản 1 bị trừ 200** nhưng tài khoản 2 chưa nhận tiền.

### 6.1. Gộp các thay đổi thành một giao dịch

Một giao dịch có thể bao cả hai thay đổi:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 200
WHERE account_id = 1
  AND balance >= 200;

UPDATE accounts
SET balance = balance + 200
WHERE account_id = 2;

COMMIT;
```

`BEGIN` và `COMMIT` tạo phạm vi nguyên tử: các thay đổi được chốt cùng nhau hoặc, nếu giao dịch bị hủy, bị hoàn tác theo bảo đảm giao dịch.

**Tuy nhiên, ví dụ trên chưa đủ để dùng nguyên trạng cho nghiệp vụ thật:** nếu tài khoản nguồn không đủ tiền, câu `UPDATE` đầu có thể cập nhật **0 hàng** mà không tạo lỗi, trong khi câu thứ hai vẫn cộng tiền cho tài khoản đích. Tương tự, nếu tài khoản đích không tồn tại, lệnh thứ hai có thể cập nhật 0 hàng. Chỉ bao hai câu lệnh trong `BEGIN ... COMMIT` **không làm cho logic nghiệp vụ tự đúng**.

Điều này phân biệt hai khái niệm:

- **Atomicity:** mọi thay đổi thật sự được thực hiện trong một giao dịch được chốt cùng nhau.
- **Consistency:** luồng xử lý phải **đưa ra quyết định đúng**, kiểm tra tiền và tài khoản, không chấp nhận chốt một trạng thái không hợp lệ.

Một giao dịch **nguyên tử nhưng viết sai nghiệp vụ** vẫn có thể chốt một trạng thái sai.

## 7. Ví dụ PostgreSQL: giao dịch chuyển tiền có kiểm tra điều kiện

Ta sẽ thiết kế một hàm PostgreSQL thực hiện chuyển tiền theo những giả định sau:

- Mọi chuyển tiền nội bộ đều đi qua **một đường ghi được kiểm soát**.
- Hai tài khoản phải tồn tại và phải **khác nhau**.
- Số tiền phải **dương**, và ví dụ chỉ chấp nhận tối đa **hai chữ số thập phân**.
- Số dư tài khoản nguồn không được âm.
- Hai hàng tài khoản được khóa theo **thứ tự ID cố định** để giảm nguy cơ deadlock khi hai luồng chuyển tiền ngược chiều.
- Một bản ghi chuyển tiền được lưu trong **cùng giao dịch** với hai cập nhật.

> **Phạm vi:** Đây là ví dụ học thuật về sự phối hợp ràng buộc và giao dịch, không phải thiết kế hệ thống ngân hàng đầy đủ. Hệ tiền thật còn cần đơn vị tiền tệ, sổ cái, thẩm quyền giao dịch, hạn mức, chống lặp yêu cầu, đối soát, audit và nhiều lớp kiểm soát khác.

### 7.1. Bảng ghi nhận chuyển tiền

```sql
CREATE TABLE transfer_events (
    transfer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    from_account BIGINT NOT NULL REFERENCES accounts(account_id),
    to_account BIGINT NOT NULL REFERENCES accounts(account_id),
    amount NUMERIC(14, 2) NOT NULL CHECK (amount > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (from_account <> to_account)
);
```

Khóa ngoại đảm bảo hai tài khoản được tham chiếu có thật **khi ghi bản ghi sự kiện**. Nó chưa tự bảo đảm bất biến “số tiền đã bị trừ đúng bằng số tiền cộng”: trách nhiệm đó nằm ở quy trình giao dịch được triển khai dưới đây.

### 7.2. Hàm chuyển tiền

```sql
CREATE OR REPLACE FUNCTION transfer_money(
    p_from BIGINT,
    p_to BIGINT,
    p_amount NUMERIC
)
RETURNS BIGINT
LANGUAGE plpgsql
AS $$
DECLARE
    v_transfer_id BIGINT;
BEGIN
    -- Kiểm tra các điều kiện đầu vào.
    IF p_from IS NULL
       OR p_to IS NULL
       OR p_from = p_to
       OR p_amount IS NULL
       OR p_amount <= 0
       OR p_amount <> ROUND(p_amount, 2)
    THEN
        RAISE EXCEPTION 'Invalid transfer arguments';
    END IF;

    -- Khóa tài khoản theo thứ tự cố định để tránh đảo thứ tự khóa.
    PERFORM 1
    FROM accounts
    WHERE account_id = LEAST(p_from, p_to)
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Account not found';
    END IF;

    PERFORM 1
    FROM accounts
    WHERE account_id = GREATEST(p_from, p_to)
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Account not found';
    END IF;

    -- Chỉ trừ tiền nếu vẫn đủ số dư.
    UPDATE accounts
    SET balance = balance - p_amount
    WHERE account_id = p_from
      AND balance >= p_amount;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Insufficient balance';
    END IF;

    -- Bên nhận đã tồn tại và đã được khóa ở trên.
    UPDATE accounts
    SET balance = balance + p_amount
    WHERE account_id = p_to;

    -- Ghi sự kiện cùng phạm vi giao dịch.
    INSERT INTO transfer_events (from_account, to_account, amount)
    VALUES (p_from, p_to, p_amount)
    RETURNING transfer_id INTO v_transfer_id;

    RETURN v_transfer_id;
END;
$$;
```

**Giải thích từng nhóm câu lệnh:**

1. `IF ... RAISE EXCEPTION` từ chối tham số không hợp lệ, hai tài khoản trùng nhau, số tiền không dương hoặc độ chính xác không đúng hai chữ số thập phân.
2. `SELECT ... FOR UPDATE` khóa **hai hàng tài khoản** trong giao dịch. Thứ tự khóa tăng dần theo ID giúp giảm deadlock giữa các lời gọi tuân thủ cùng quy trình.
3. `UPDATE ... WHERE balance >= p_amount` là thao tác ghi có điều kiện để bảo đảm không trừ quá tiền hiện có.
4. `IF NOT FOUND` kiểm tra rằng lệnh ghi nợ thực sự tác động tới tài khoản.
5. Lệnh ghi có cập nhật số tiền bằng đúng `p_amount`. Nếu lệnh tiếp theo thất bại, PostgreSQL hoàn tác mọi thay đổi chưa chốt trong giao dịch.
6. Bản ghi `transfer_events` được tạo cùng giao dịch để phục vụ truy vết.

Hàm **không tự thực hiện `COMMIT`**. Nó chạy trong giao dịch của câu lệnh gọi; ứng dụng có thể gọi trong giao dịch tường minh để phối hợp thêm các bước phù hợp.

### 7.3. Gọi chuyển tiền thành công

Sau khi có dữ liệu mẫu `(1, 1000)` và `(2, 500)`:

```sql
BEGIN;

SELECT transfer_money(1, 2, 200.00) AS transfer_id;

COMMIT;

SELECT account_id, balance
FROM accounts
ORDER BY account_id;

SELECT SUM(balance) AS total_balance
FROM accounts;
```

Dự kiến:

| account_id | balance |
|---:|---:|
| 1 | 800.00 |
| 2 | 700.00 |

Tổng vẫn là `1500.00`. Một hàng `transfer_events` được ghi với `from_account = 1`, `to_account = 2`, `amount = 200.00`.

### 7.4. Thử giao dịch không đủ số dư

Chạy riêng trong một lần thực hành:

```sql
BEGIN;

-- Dự kiến thất bại vì tài khoản 1 chỉ còn 800.
SELECT transfer_money(1, 2, 900.00);

-- Sau lỗi, cần hoàn tác giao dịch.
ROLLBACK;
```

Trong PostgreSQL, khi hàm ném exception bên trong một giao dịch tường minh, giao dịch không thể tiếp tục ghi bình thường cho tới khi `ROLLBACK` hoặc xử lý bằng cơ chế savepoint phù hợp. Không được báo người dùng “đã chuyển tiền” trước khi giao dịch thực sự chốt thành công.

Sau thử nghiệm lỗi, hai số dư vẫn là `800` và `700`. Không có một bản ghi `transfer_events` đã chốt cho lần chuyển tiền thất bại đó.

### 7.5. Giới hạn mà ví dụ chưa tự giải quyết

Đây là một đường ghi **đúng trong các giả định nêu ra**, nhưng chưa bảo vệ toàn bộ hệ thống nếu:

- Một vai trò khác có quyền `UPDATE accounts` trực tiếp để cộng số dư tùy ý.
- Ứng dụng gửi **cùng yêu cầu chuyển tiền hai lần** và hai lần đều đủ tiền. Hàm hiện chưa nhận idempotency key nên có thể chuyển hai lần.
- Việc chuyển tiền còn tác động dịch vụ ngoài cơ sở dữ liệu; một `COMMIT` của PostgreSQL không tự xác nhận việc dịch vụ ngoài đã thực thi.
- Có các luồng nạp tiền, rút tiền, thu phí hoặc điều chỉnh sổ cái không tuân thủ quy tắc kế toán thống nhất.

Trong hệ thực tế, cần bảo vệ **mọi đường ghi**, giới hạn quyền DML, thiết kế **mã yêu cầu duy nhất**, ghi nhật ký và đối soát. Một thủ tục đúng không thể bù cho việc cho phép các luồng khác ghi sai.

## 8. Bất biến nhiều hàng: vì sao CHECK không đủ?

`CHECK` trong PostgreSQL được thiết kế để đánh giá điều kiện dựa trên **các giá trị của một hàng**. Nó không phải cơ chế tổng quát cho phép tính `SUM`, `COUNT` hoặc kiểm tra dữ liệu ở bảng khác bất cứ khi nào những dữ liệu đó thay đổi.

Giả sử muốn lưu một cột:

```text
SUM(accounts.balance) = 1500
```

Một `CHECK (balance >= 0)` ở từng tài khoản không cưỡng chế phép cộng toàn bảng. Không thể viết `CHECK` thông thường chứa truy vấn con `SELECT SUM(balance) FROM accounts` trong PostgreSQL rồi kỳ vọng nó được kiểm tra lại khi bất kỳ tài khoản nào thay đổi.

Tương tự:

- “Tối đa 5 vé đang giữ cho một sự kiện” cần đếm nhiều hàng.
- “Ít nhất một bác sĩ trực mỗi ca” cần đếm các hàng cùng ca.
- “Không có hai lượt đặt phòng chồng thời gian” cần so sánh nhiều khoảng thời gian.
- “Tổng tiền đơn bằng tổng các dòng hàng” cần tổng hợp bảng con.

**Hướng xử lý:** xác định lại thiết kế để có thể dùng `UNIQUE`/FK/chỉ mục loại trừ nếu phù hợp; hoặc tạo giao thức giao dịch với khóa, mức cô lập và kiểm tra bổ sung. Chỉ viết một phép kiểm tra trong ứng dụng **trước khi ghi** thường chưa đủ nếu các giao dịch có thể cạnh tranh.

## 9. Consistency và Isolation: ví dụ write skew

Một ví dụ kinh điển là lịch trực của hai bác sĩ.

**Bất biến:** Mỗi ca trực phải luôn có **ít nhất một bác sĩ đang trực**. Ban đầu ca số 10 có An và Bình đều đang trực.

### 9.1. Tạo dữ liệu

```sql
CREATE TABLE shift_assignments (
    shift_id BIGINT NOT NULL,
    doctor_id BIGINT NOT NULL,
    on_call BOOLEAN NOT NULL,
    PRIMARY KEY (shift_id, doctor_id)
);

INSERT INTO shift_assignments (shift_id, doctor_id, on_call)
VALUES
    (10, 1, TRUE),
    (10, 2, TRUE);
```

Khóa chính đảm bảo không trùng `(shift_id, doctor_id)`. Nhưng nó không đảm bảo **ít nhất một hàng có `on_call = TRUE`** trong từng ca.

### 9.2. Hai giao dịch cùng đọc trạng thái cũ

Giả sử hai session PostgreSQL đồng thời ở mức cô lập `READ COMMITTED` hoặc một lịch chạy thích hợp ở `REPEATABLE READ`:

| Thời điểm | Session A (bác sĩ 1) | Session B (bác sĩ 2) |
|---|---|---|
| T1 | `BEGIN` | `BEGIN` |
| T2 | Đếm có 2 bác sĩ trực | Đếm có 2 bác sĩ trực |
| T3 | Đổi `doctor_id=1` thành `on_call=FALSE` | Đổi `doctor_id=2` thành `on_call=FALSE` |
| T4 | `COMMIT` | `COMMIT` |
| Kết quả | Cả hai đều nghỉ | **0 bác sĩ trực**, vi phạm bất biến |

Cụ thể, mỗi phiên có thể kiểm tra:

```sql
SELECT COUNT(*) AS on_call_count
FROM shift_assignments
WHERE shift_id = 10
  AND on_call = TRUE;
```

Rồi mỗi phiên cập nhật **một hàng khác nhau**:

```sql
-- Session A:
UPDATE shift_assignments
SET on_call = FALSE
WHERE shift_id = 10 AND doctor_id = 1;

-- Session B:
UPDATE shift_assignments
SET on_call = FALSE
WHERE shift_id = 10 AND doctor_id = 2;
```

Nếu cả hai dựa vào kết quả đếm cũ, trạng thái cuối có thể không còn ai trực. Đây là dạng **write skew**: các giao dịch đọc dữ liệu có liên hệ rồi ghi **những hàng khác nhau**, vì vậy chúng không nhất thiết tranh chấp khóa ghi cùng một hàng.

**Thông điệp quan trọng:** Mỗi giao dịch có thể nguyên tử, mọi PK và `NOT NULL` đều hợp lệ, nhưng **bất biến nghiệp vụ nhiều hàng vẫn bị phá vỡ** nếu thiết kế kiểm soát đồng thời không đủ.

### 9.3. Một cách bảo vệ: khóa một hàng chung trước khi kiểm tra

Có thể tạo bảng chủ đại diện cho ca trực:

```sql
CREATE TABLE shifts (
    shift_id BIGINT PRIMARY KEY,
    shift_name TEXT NOT NULL
);

INSERT INTO shifts (shift_id, shift_name)
VALUES (10, 'Ca sáng');
```

Nếu **mọi luồng thay đổi lịch trực** đều tuân thủ cùng giao thức, mỗi giao dịch cần **khóa hàng `shifts` trước khi đếm và cập nhật**:

```sql
BEGIN;

SELECT shift_id
FROM shifts
WHERE shift_id = 10
FOR UPDATE;

SELECT COUNT(*) AS on_call_count
FROM shift_assignments
WHERE shift_id = 10 AND on_call = TRUE;

-- Ứng dụng chỉ tiếp tục cho bác sĩ 1 nghỉ khi
-- số bác sĩ đang trực tại thời điểm kiểm tra >= 2.
UPDATE shift_assignments
SET on_call = FALSE
WHERE shift_id = 10 AND doctor_id = 1;

COMMIT;
```

Đây là **khung giao thức minh họa**, không phải một đoạn mã tự thực thi được mọi điều kiện: ứng dụng phải kiểm tra kết quả `COUNT`, số hàng được cập nhật, và chỉ `COMMIT` nếu toàn bộ điều kiện đúng. Các transaction khác cũng phải khóa **cùng hàng chủ trước khi kiểm tra**, nếu không cơ chế không bảo vệ được toàn bộ hệ.

Với `READ COMMITTED`, khi một giao dịch đã giữ khóa hàng chủ và các giao dịch cùng ca khác đợi khóa, phép `SELECT COUNT` sau khi lấy khóa có thể đọc những thay đổi đã chốt trước đó theo snapshot của câu lệnh. Điều này giúp tuần tự hóa việc quyết định cho bác sĩ nghỉ đối với cùng ca.

### 9.4. Cách khác: mức cô lập SERIALIZABLE

PostgreSQL cung cấp `SERIALIZABLE`. Khi các giao dịch cùng thực hiện kiểm tra và cập nhật trong chế độ này, PostgreSQL có thể **từ chối chốt một giao dịch** với lỗi serialization failure nếu lịch thực thi không thể tương đương một thứ tự tuần tự hợp lệ.

```sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*)
FROM shift_assignments
WHERE shift_id = 10 AND on_call = TRUE;

-- Chỉ khi nghiệp vụ cho phép mới cập nhật trạng thái.
UPDATE shift_assignments
SET on_call = FALSE
WHERE shift_id = 10 AND doctor_id = 1;

COMMIT;
```

Ứng dụng phải:

1. Thực hiện **toàn bộ kiểm tra và ghi** trong giao dịch serializable.
2. **Xử lý lỗi serialization**, thường có mã SQLSTATE `40001` ở PostgreSQL.
3. **Chạy lại toàn bộ giao dịch từ đầu**, không chỉ chạy lại `COMMIT`, với chính sách retry có giới hạn.
4. Vẫn tự kiểm tra bất biến; `SERIALIZABLE` không tự hiểu “ít nhất một bác sĩ trực” nếu ứng dụng không đọc/kiểm tra dữ liệu tương ứng.

Ngay cả ở mức `SERIALIZABLE`, một transaction được viết sai và bỏ qua kiểm tra nghiệp vụ vẫn có thể chốt trạng thái sai. Isolation là cơ chế giúp các kiểm tra đúng hoạt động an toàn khi đồng thời, không phải nơi tự sinh ra các kiểm tra.

## 10. UNIQUE và bất biến liên quan nhiều hàng

Một số bất biến nhiều hàng **nên được biểu đạt trực tiếp bằng ràng buộc duy nhất**, thay vì chỉ kiểm tra thủ công trong ứng dụng.

### 10.1. Không cho đặt trùng cùng phòng và khung giờ

Giả sử khung giờ được chia thành những `slot_id` rời rạc:

```sql
CREATE TABLE room_bookings (
    booking_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    room_id BIGINT NOT NULL,
    slot_id BIGINT NOT NULL,
    booked_by BIGINT NOT NULL,
    CONSTRAINT room_bookings_unique_slot
        UNIQUE (room_id, slot_id)
);
```

Bất biến: **một phòng không thể có hai bản ghi đặt cùng `slot_id`**. Nếu hai giao dịch đồng thời cố chèn cặp `(room_id=5, slot_id=20)`, ràng buộc `UNIQUE` ngăn cả hai cùng chốt bản ghi trùng trong dữ liệu đã cam kết.

Kiểm tra ứng dụng kiểu “`SELECT` thấy chưa có đặt phòng, sau đó `INSERT`” **không thay thế được `UNIQUE`**, vì hai phiên có thể đều thấy trống trước khi một phiên ghi.

### 10.2. Duy nhất có điều kiện

Giả sử người dùng có nhiều địa chỉ nhưng chỉ **một địa chỉ chính**. PostgreSQL cho phép:

```sql
CREATE TABLE user_addresses (
    address_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL,
    address_text TEXT NOT NULL,
    is_primary BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE UNIQUE INDEX one_primary_address_per_user
ON user_addresses (user_id)
WHERE is_primary = TRUE;
```

Chỉ mục này bảo đảm **nhiều nhất một** địa chỉ chính trên mỗi người dùng. Nó **không bảo đảm ít nhất một** địa chỉ chính; đó là quy tắc khác, có thể cần kiểm tra tại thời điểm chuyển trạng thái hoặc tổ chức lại mô hình.

### 10.3. Duy nhất khung giờ khác chồng khoảng thời gian

`UNIQUE (room_id, slot_id)` chỉ bảo vệ khung giờ **được định danh giống nhau**. Nếu đặt phòng theo các khoảng `[starts_at, ends_at)` tùy ý, hai khoảng khác nhau nhưng chồng lấn **không vi phạm `UNIQUE` này**.

PostgreSQL có **exclusion constraint** phù hợp cho một số bài toán không chồng lấn, hoặc có thể kiểm soát bằng giao dịch/khóa. Lựa chọn phụ thuộc kiểu dữ liệu, quy tắc chồng lấn, chỉ mục và khả năng triển khai. Không nên giả định một khóa duy nhất trên thời điểm bắt đầu là đủ để chống chồng lịch.

## 11. FOREIGN KEY và nhất quán tham chiếu

Nếu bảng `orders` chứa `customer_id`, một bất biến thường gặp là “mọi đơn thuộc về một khách hàng có thật”.

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    CONSTRAINT orders_customer_fk
        FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
```

RDBMS cưỡng chế rằng `customer_id` của đơn phải tham chiếu một hàng khách hợp lệ. Nếu xóa khách hàng đang được đơn tham chiếu, hành vi sẽ phụ thuộc quy tắc `ON DELETE` của FK:

- `RESTRICT`/`NO ACTION`: ngăn xóa khi còn tham chiếu chưa được xử lý, theo cơ chế thời điểm kiểm tra của hệ.
- `CASCADE`: xóa bản ghi con theo quy tắc đã chọn.
- `SET NULL`: chỉ phù hợp nếu cột con có thể nhận `NULL` và nghiệp vụ chấp nhận mất tham chiếu.

Đây là **nhất quán dữ liệu tham chiếu**, nhưng không bảo đảm “khách hàng còn hoạt động”, “khách có quyền đặt hàng” hay “đơn chỉ được hủy trước khi giao”: những quy tắc ấy cần ràng buộc và quy trình bổ sung.

**Lưu ý:** trong ví dụ có `customer_id BIGINT NOT NULL`, `ON DELETE SET NULL` không phù hợp nếu vẫn giữ `NOT NULL`, vì việc đặt cột thành `NULL` sẽ bị từ chối.

## 12. Nhất quán có phải đúng ở mọi điểm trung gian của giao dịch?

Không phải mọi quy tắc đều buộc đúng tại **mọi thời điểm nội bộ** của một giao dịch. Thời điểm kiểm tra phụ thuộc loại ràng buộc và DBMS.

Một giao dịch có thể thực hiện hai bước mà **trạng thái trung gian** khác trạng thái cuối. Với chuyển tiền, sau bước trừ tài khoản A nhưng trước bước cộng B, phép cộng tổng hai tài khoản trong **chính giao dịch ấy** có thể tạm thấp hơn. Nhưng nếu giao dịch chốt đúng cả hai bước, tổng sau `COMMIT` được bảo toàn.

**Không nên hiểu rằng có thể tùy ý vi phạm mọi ràng buộc rồi sửa trước `COMMIT`.** Nhiều ràng buộc như `NOT NULL` và `CHECK` trong PostgreSQL được kiểm tra ngay khi câu lệnh tác động tới hàng, trong khi một số ràng buộc khác có thể được khai báo **`DEFERRABLE`**.

### 12.1. Ví dụ FOREIGN KEY có thể hoãn kiểm tra đến COMMIT

Tạo hai bảng độc lập cho ví dụ này:

```sql
CREATE TABLE project_groups (
    group_id BIGINT PRIMARY KEY,
    group_name TEXT NOT NULL
);

CREATE TABLE project_workers (
    worker_id BIGINT PRIMARY KEY,
    group_id BIGINT NOT NULL,
    CONSTRAINT project_workers_group_fk
        FOREIGN KEY (group_id)
        REFERENCES project_groups(group_id)
        DEFERRABLE INITIALLY DEFERRED
);
```

Với `DEFERRABLE INITIALLY DEFERRED`, trong một giao dịch có thể thêm người tham chiếu nhóm **chưa được tạo**, sau đó thêm nhóm trước `COMMIT`:

```sql
BEGIN;

INSERT INTO project_workers (worker_id, group_id)
VALUES (501, 10);

-- Ở đây nhóm 10 chưa tồn tại nhưng FK đang được hoãn.
INSERT INTO project_groups (group_id, group_name)
VALUES (10, 'Nền tảng dữ liệu');

COMMIT;
```

`COMMIT` thành công vì cuối giao dịch `group_id = 10` đã hợp lệ. Nếu bỏ bước chèn nhóm, `COMMIT` thất bại do vi phạm FK và thay đổi trong giao dịch không được chốt.

Trong PostgreSQL, có thể điều khiển thời điểm kiểm tra của các **ràng buộc được khai báo deferrable** bằng `SET CONSTRAINTS` trong giao dịch.

```sql
BEGIN;
SET CONSTRAINTS project_workers_group_fk DEFERRED;
-- Thực hiện các thao tác dữ liệu liên quan...
COMMIT;
```

Điều này **không biến mọi ràng buộc thành deferrable**. Với PostgreSQL, `CHECK` và `NOT NULL` không phải các ràng buộc có thể hoãn theo cùng cơ chế này.

### 12.2. Tính nhất quán ở commit vẫn dựa trên quy tắc đúng

Ràng buộc hoãn cho phép thứ tự nhập liệu linh hoạt, nhưng **không có nghĩa bỏ kiểm tra**. Giao dịch phải kết thúc ở trạng thái hợp lệ nếu muốn chốt.

Đây là lý do khi giải thích Consistency cần phân biệt:

- **Bất biến cần đúng khi giao dịch được chốt**.
- **Điều kiện được RDBMS cưỡng chế tức thì**.
- **Điều kiện có thể được hoãn theo khai báo và cơ chế cụ thể**.
- **Điều kiện hoàn toàn không được khai báo**, nên không có cơ chế tự động kiểm tra.

## 13. ACID Consistency không phải tính nhất quán bản sao phân tán

Từ **consistency** xuất hiện trong ít nhất hai nhóm khái niệm dễ bị nhầm.

### 13.1. Consistency trong ACID

Câu hỏi là: “**Trạng thái dữ liệu đã chốt có hợp lệ theo các ràng buộc và bất biến của hệ thống không?**”

Ví dụ: chuyển tiền đúng tổng, khóa ngoại không mồ côi, cột bắt buộc không thiếu, giao dịch chỉ chốt nếu quy tắc nghiệp vụ được đáp ứng.

### 13.2. Consistency của hệ thống phân tán

Câu hỏi lại là: “**Khi dữ liệu được sao chép hoặc lưu ở nhiều nút, các thao tác đọc/ghi quan sát thứ tự và mức độ mới của dữ liệu như thế nào?**”

Ví dụ:

- Primary đã chốt `status = 'PAID'`, nhưng replica bất đồng bộ chưa nhận thay đổi.
- Người dùng ghi một giá trị rồi đọc từ replica có thể chưa thấy ngay (*read-your-writes* không được bảo đảm trong đường đọc ấy).
- Hệ thống phân tán có thể cung cấp một trong nhiều mô hình như linearizability, sequential consistency hoặc eventual consistency, tùy kiến trúc và cam kết.

Hai khái niệm **không đồng nghĩa**. Một giao dịch trên primary có thể tuân thủ ACID, trong khi bản sao đọc bất đồng bộ tạm thời **chưa phản ánh thay đổi**. Ngược lại, hai bản sao có thể đang giống nhau nhưng **cùng chứa dữ liệu vi phạm bất biến nghiệp vụ** nếu quy tắc ghi sai.

### 13.3. Không nhầm với chữ C trong CAP

Trong định lý CAP, chữ **C** thường được hiểu là một dạng **tính nhất quán mạnh (linearizability)** ở hệ phân tán, khác với `Consistency` trong ACID. Không dùng câu “hệ này ACID nên đương nhiên có CAP C” hoặc ngược lại.

| Câu hỏi | ACID Consistency | Nhất quán bản sao/phân tán |
|---|---|---|
| Trọng tâm | Quy tắc hợp lệ của trạng thái dữ liệu | Thứ tự, khả năng nhìn thấy và độ mới của ghi giữa các nút |
| Ví dụ | Không cho số dư âm | Replica đọc được giao dịch mới đến đâu |
| Công cụ chính | Constraints, logic giao dịch, cô lập, kiểm tra bất biến | Giao thức sao chép, quorum/leader, mô hình đọc/ghi, khả năng chịu lỗi |
| Có thể đúng độc lập? | Có | Có |

## 14. Idempotency và retry cũng là bất biến nghiệp vụ

Ngay cả hàm `transfer_money` ở phần 7 có thể bị gọi **hai lần** vì ứng dụng không nhận được phản hồi chốt giao dịch lần đầu và thử lại. Nếu cả hai lần được xử lý bình thường, một yêu cầu “chuyển 200” có thể thành **hai lần chuyển 200**.

Để bảo đảm “một yêu cầu nghiệp vụ chỉ tạo **một hiệu ứng**”, cần thiết kế **idempotency key** hoặc cơ chế tương đương.

Một ví dụ cấu trúc:

```sql
CREATE TABLE transfer_requests (
    request_key TEXT PRIMARY KEY,
    from_account BIGINT NOT NULL REFERENCES accounts(account_id),
    to_account BIGINT NOT NULL REFERENCES accounts(account_id),
    amount NUMERIC(14, 2) NOT NULL CHECK (amount > 0),
    state VARCHAR(12) NOT NULL
        CHECK (state IN ('PROCESSING', 'COMPLETED', 'FAILED')),
    transfer_id BIGINT UNIQUE REFERENCES transfer_events(transfer_id),
    CHECK (from_account <> to_account)
);
```

`PRIMARY KEY (request_key)` ngăn hai hàng yêu cầu cùng mã. Nhưng **chỉ tạo bảng như trên chưa làm lời gọi `transfer_money` tự có idempotency**. Luồng xử lý cần:

1. Đăng ký hoặc tìm yêu cầu theo `request_key` trong giao dịch được kiểm soát.
2. Nếu yêu cầu đã `COMPLETED`, trả lại kết quả cũ, **không thực hiện chuyển tiền lần nữa**.
3. Nếu là yêu cầu mới, kiểm tra tính nhất quán của các tham số; không được dùng cùng key cho hai nội dung giao dịch khác nhau.
4. Thực hiện chuyển tiền, gắn `transfer_id` và cập nhật trạng thái **trong phạm vi giao dịch phù hợp**.
5. Xử lý cạnh tranh giữa các request cùng key, retry, trạng thái chưa rõ sau lỗi mạng và đối soát.

**Bài học:** `UNIQUE` là một thành phần cần thiết để cưỡng chế duy nhất, nhưng toàn bộ bất biến “không xử lý lặp” còn phụ thuộc cách ứng dụng phối hợp giao dịch và trạng thái.

## 15. Bất biến giữa cơ sở dữ liệu và dịch vụ ngoài

Một giao dịch PostgreSQL chỉ bao phủ những thay đổi được thực hiện trong phạm vi giao dịch của PostgreSQL. Nó **không tự rollback** một hành động đã gửi thành công sang dịch vụ thanh toán, hệ thống gửi email hoặc nhà cung cấp vận chuyển.

Ví dụ quy trình “tạo đơn và trừ tiền qua cổng thanh toán”:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Dịch vụ đơn hàng
    participant DB as PostgreSQL
    participant P as Cổng thanh toán
    U->>A: Đặt hàng
    A->>DB: Ghi đơn trong giao dịch
    DB-->>A: COMMIT thành công
    A->>P: Yêu cầu thu tiền
    Note over A,P: Lỗi mạng có thể xảy ra
    P-->>A: Phản hồi thành công hoặc không rõ
```

Nếu `COMMIT` đã xong nhưng gọi cổng thất bại, PostgreSQL **không tự xóa đơn**. Nếu cổng đã trừ tiền nhưng phản hồi mất, gửi lại không có idempotency có thể tạo **thu tiền hai lần**.

Các hướng thiết kế cần cân nhắc:

- Mô hình trạng thái rõ: `PENDING_PAYMENT`, `PAID`, `PAYMENT_FAILED`...
- Mã yêu cầu thanh toán có tính duy nhất ở cả phía ứng dụng và, nếu được hỗ trợ, phía cổng.
- **Transactional outbox** để ghi thông điệp cần phát cùng giao dịch cập nhật dữ liệu nguồn.
- Consumer xử lý sự kiện **idempotent**, retry có giới hạn và kiểm soát thứ tự.
- Quy trình bù trừ (*compensation*) hoặc **saga** khi các bước ở các hệ khác nhau không thể chốt nguyên tử.
- Đối soát định kỳ với nguồn có thẩm quyền.

**Saga không tương đương một giao dịch ACID duy nhất trên tất cả dịch vụ.** Nó tổ chức các giao dịch cục bộ và bước bù trừ theo nghiệp vụ; trong quá trình chạy, các hệ có thể có trạng thái trung gian được kiểm soát.

## 16. Kiểm chứng Consistency bằng thử nghiệm

Một hệ thống chỉ có câu mô tả “dữ liệu luôn nhất quán” là chưa đủ. Nên xây dựng các ca kiểm thử **bất biến cụ thể**.

### 16.1. Kiểm thử giá trị biên

| Bất biến | Kiểm thử thành công | Kiểm thử thất bại |
|---|---|---|
| `balance >= 0` | Số dư bằng 0 | Số dư âm |
| `amount > 0` | Chuyển 0.01 | Chuyển 0 hoặc âm |
| `PRIMARY KEY` duy nhất | Hai mã khác nhau | Chèn trùng mã |
| `FOREIGN KEY` hợp lệ | Tham chiếu khách có thật | Tham chiếu khách chưa tồn tại |
| Một phòng/slot duy nhất | Đặt khác slot | Hai đơn cùng cặp phòng–slot |
| Giữ ít nhất một bác sĩ trực | Một bác sĩ rời ca khi vẫn còn người | Người cuối cùng rời ca |
| Không xử lý lặp yêu cầu | Retry trả lại kết quả cũ | Retry tạo thêm chuyển tiền |

Trường hợp `NULL` cần được kiểm tra riêng: `CHECK` không tự thay thế `NOT NULL`; một cột được phép thiếu có thể khiến điều kiện ra `UNKNOWN` và được `CHECK` chấp nhận.

### 16.2. Kiểm thử rollback sau lỗi

Đối với `transfer_money`:

1. Ghi nhận số dư trước thử.
2. Gọi chuyển số tiền lớn hơn số dư nguồn.
3. Xác minh giao dịch thất bại và `ROLLBACK`.
4. So sánh số dư sau thử với trước thử.
5. Xác minh **không có sự kiện chuyển tiền thành công** cho lần lỗi.

Trạng thái tài khoản có thể thay đổi hợp lệ do giao dịch khác nếu môi trường có ghi đồng thời; với bài kiểm thử đơn giản, nên dùng dữ liệu tách biệt hoặc quy trình kiểm thử kiểm soát concurrency.

### 16.3. Kiểm thử hai phiên cạnh tranh

Với bài toán bác sĩ trực, cần mở **hai kết nối DB thật sự độc lập** để tái hiện write skew. Một lần chạy tuần tự trong một phiên không chứng minh rằng hệ an toàn trước cạnh tranh.

Tạo lịch chạy:

1. Cả hai phiên bắt đầu giao dịch.
2. Cả hai đọc trạng thái “đang có hai bác sĩ”.
3. Cả hai quyết định cho một người khác nhau rời ca.
4. Cả hai thử cập nhật và chốt.
5. Kiểm tra sau cùng còn ít nhất một bác sĩ hay không.

Lặp lại với cơ chế khóa hàng chủ hoặc `SERIALIZABLE` cùng xử lý retry để thấy sự khác biệt. Các ca concurrency nên có cơ chế đồng bộ thử nghiệm để tái hiện đúng lịch chạy, thay vì hy vọng ngẫu nhiên xuất hiện xung đột.

### 16.4. Kiểm thử đường ghi ngoài ứng dụng chính

Nếu có nhiều dịch vụ, ETL, script quản trị và giao diện nhập liệu, một bất biến cần được bảo vệ qua **tất cả các đường ghi được cấp quyền**. Không nên chỉ kiểm thử một màn hình.

Ví dụ, kiểm tra thử chèn trùng `(room_id, slot_id)` trực tiếp qua SQL với vai trò ứng dụng; ràng buộc `UNIQUE` phải từ chối ngay cả khi thao tác không đi qua API.

## 17. Đối soát và quan sát tính nhất quán khi vận hành

Không phải mọi bất biến nhiều hàng đều có thể tự diễn đạt bằng một ràng buộc SQL khai báo. Vì thế, hệ thống cần cơ chế **đối soát (reconciliation)** và quan sát trạng thái.

### 17.1. Kiểm tra tồn kho âm

```sql
SELECT product_id, quantity
FROM inventory
WHERE quantity < 0;
```

Nếu bảng đã có `CHECK (quantity >= 0)` và constraint được thực thi đúng, truy vấn thường không thấy hàng vi phạm. Trên dữ liệu di trú, bảng cũ, constraint chưa được xác thực hoặc báo cáo từ nguồn ngoài, việc đối soát vẫn có ý nghĩa.

### 17.2. Phát hiện ca trực không còn bác sĩ

```sql
SELECT shift_id
FROM shift_assignments
GROUP BY shift_id
HAVING COUNT(*) FILTER (WHERE on_call = TRUE) = 0;
```

Truy vấn trên tìm các ca **có ít nhất một hàng phân công** nhưng không có bác sĩ trực. Nếu hệ còn cho phép ca **không có bất kỳ hàng phân công nào**, muốn phát hiện cả trường hợp đó phải xuất phát từ bảng `shifts` rồi `LEFT JOIN` sang `shift_assignments` và tổng hợp. Một truy vấn đối soát phải xét đủ **miền đối tượng cần bảo vệ**, không chỉ những nhóm vô tình xuất hiện trong bảng con.

### 17.3. Tính đối soát tổng tiền

Với hệ chuyển tiền thực tế, cần đối chiếu bản ghi giao dịch hợp lệ với biến động số dư, xử lý cả tiền vào, tiền ra, phí, điều chỉnh và thời điểm chốt. Câu `SELECT SUM(balance)` trong ví dụ hai tài khoản chỉ xác minh một **mô hình tối giản**; nó không chứng minh tính đúng của một sổ cái nhiều loại giao dịch.

### 17.4. Theo dõi dấu hiệu vận hành

- Số lần vi phạm `UNIQUE`, `FOREIGN KEY`, `CHECK`.
- Lỗi serialization `40001` và deadlock `40P01`, tần suất retry.
- Giao dịch thất bại nhưng ứng dụng vẫn báo thành công.
- Yêu cầu idempotency trùng và tình huống trạng thái không rõ.
- Số lượng bất biến bị đối soát phát hiện sai.
- Thời gian khóa, giao dịch chạy dài và tỷ lệ bỏ dở.
- Dữ liệu đầu vào được chấp nhận nhưng không tuân thủ quy tắc miền.

Đừng đánh giá “consistency tốt” chỉ từ việc không có lỗi database: một lỗi thiết kế có thể khiến RDBMS **không có gì để từ chối**. Phải theo dõi cả **kết quả nghiệp vụ**.

## 18. Thay đổi bất biến qua migration

Quy tắc nghiệp vụ có thể thay đổi. Ví dụ trước đây đơn hàng có thể thiếu mã kho, nhưng phiên bản mới yêu cầu mỗi đơn phải thuộc một kho hợp lệ. Thêm `NOT NULL` hoặc FK lên bảng có dữ liệu cũ có thể thất bại nếu còn hàng không hợp lệ.

Quy trình di trú nên gồm:

1. **Định nghĩa bất biến mới** và thời điểm bắt đầu áp dụng.
2. **Tìm dữ liệu cũ vi phạm**, phân loại nguyên nhân.
3. **Thiết kế backfill hoặc sửa dữ liệu** theo nghiệp vụ, không tự đoán giá trị.
4. **Thêm ràng buộc** trong lộ trình phù hợp với dung lượng và lưu lượng hệ.
5. **Xác thực dữ liệu cũ**, giám sát ghi mới và xử lý tình huống không tương thích.
6. **Cập nhật mọi đường ghi và kiểm thử cạnh tranh** trước khi coi bất biến đã được bảo vệ.

PostgreSQL hỗ trợ `NOT VALID` cho một số ràng buộc như `CHECK` và `FOREIGN KEY` khi thêm vào bảng đã có dữ liệu, cho phép triển khai xác thực dữ liệu cũ ở bước sau; các thao tác ghi mới vẫn phải tuân thủ ràng buộc được áp dụng. Ví dụ:

```sql
-- Minh họa thêm CHECK cho bảng đã tồn tại.
ALTER TABLE accounts
ADD CONSTRAINT accounts_reasonable_upper_bound
CHECK (balance <= 1000000000000) NOT VALID;

-- Sau khi xử lý dữ liệu cũ, xác thực ràng buộc.
ALTER TABLE accounts
VALIDATE CONSTRAINT accounts_reasonable_upper_bound;
```

Đây chỉ là ví dụ về **quy trình migration**, không phải đề xuất một ngưỡng số dư nghiệp vụ. Trước khi triển khai thật, cần cân nhắc khóa DDL, dung lượng dữ liệu, ảnh hưởng hiệu năng, kế hoạch rollback và khả năng ứng dụng cũ gửi dữ liệu không hợp lệ.

**Lưu ý:** `NOT VALID` không có nghĩa “tắt ràng buộc cho mọi ghi mới”. Nếu dữ liệu cũ vi phạm, chưa thể tuyên bố toàn bộ trạng thái lịch sử đã nhất quán theo bất biến mới cho tới khi xác thực thành công.

## 19. Sai lầm thường gặp

| Nhận định sai hoặc thiếu | Hậu quả | Cách hiểu đúng |
|---|---|---|
| “Có `BEGIN`/`COMMIT` là mọi nghiệp vụ nhất quán.” | Có thể chốt logic sai dù thay đổi nguyên tử | Phải kiểm tra bất biến và kết quả từng bước |
| “Consistency nghĩa là các replica luôn giống nhau.” | Nhầm ACID với mô hình đọc/ghi phân tán | Tách tính hợp lệ dữ liệu khỏi mức đồng bộ bản sao |
| “`CHECK (balance >= 0)` bảo đảm không tự sinh tiền.” | Chỉ kiểm tra một hàng, không bảo toàn tổng | Bảo vệ mọi đường ghi và quy trình chuyển tiền |
| “`CHECK` tự kiểm tra số hàng ở bảng khác.” | Bất biến nhiều hàng không được cưỡng chế | Dùng ràng buộc chuyên biệt hoặc giao dịch/khóa phù hợp |
| “`SELECT COUNT` trước khi `UPDATE` là đủ.” | Hai giao dịch cùng đọc trạng thái cũ | Cần điều khiển đồng thời/`SERIALIZABLE` và retry |
| “`UNIQUE` chỉ giúp truy vấn nhanh.” | Bỏ qua vai trò cưỡng chế toàn vẹn | `UNIQUE` là cơ chế bảo vệ tính duy nhất |
| “`CHECK` luôn từ chối `NULL`.” | Giá trị thiếu lọt qua | Kết hợp `NOT NULL` nếu cột bắt buộc |
| “`SERIALIZABLE` tự hiểu mọi quy tắc nghiệp vụ.” | Giao dịch viết sai vẫn có thể chốt | Phải có kiểm tra đúng trong transaction |
| “Nếu một lệnh `UPDATE` không báo lỗi thì chắc đã cập nhật 1 hàng.” | Có thể ghi nợ 0 hàng, ghi có vẫn thành công | Kiểm tra row count/`RETURNING`/`FOUND` |
| “Gửi lại một giao dịch là an toàn nếu lần đầu bị mất phản hồi.” | Có thể chuyển/thu tiền hai lần | Thiết kế idempotency và trạng thái không rõ |
| “Một `COMMIT` DB bao luôn API bên ngoài.” | Hai hệ có thể lệch trạng thái | Outbox, trạng thái, bù trừ và đối soát |
| “Ràng buộc hoãn nghĩa là không cần kiểm tra.” | Vi phạm sẽ bị phát hiện ở thời điểm chốt | Hiểu `DEFERRABLE` và `SET CONSTRAINTS` |
| “Không thấy lỗi SQL nghĩa là dữ liệu đúng.” | Bất biến chưa khai báo không có ai kiểm tra | Kiểm thử và đối soát điều kiện nghiệp vụ |
| “Có thể bỏ qua kiểm thử đồng thời.” | Write skew chỉ xuất hiện với nhiều phiên | Tạo lịch thử hai phiên, kiểm tra retry và khóa |

## 20. Quy trình thiết kế giao dịch bảo toàn bất biến

Khi xây dựng một chức năng ghi quan trọng, hãy đi theo trình tự:

### Bước 1. Viết trạng thái hợp lệ bằng ngôn ngữ nghiệp vụ

Ví dụ: “Một ca trực phải có ít nhất một bác sĩ”, “Một phòng không bị bán hai lần trong một khung giờ”, “Chuyển tiền phải giữ nguyên tổng giữa hai tài khoản”.

Tránh các câu mơ hồ như “dữ liệu phải nhất quán” mà không nói **nhất quán về điều gì**.

### Bước 2. Biểu diễn điều kiện có thể kiểm tra

```text
SUM(on_call = TRUE for shift_id = X) >= 1
UNIQUE(room_id, slot_id)
balance(account) >= 0
balance(A) + balance(B) trước = sau chuyển nội bộ
```

Với quy tắc nhiều bảng hoặc nhiều thời điểm, hãy ghi rõ **phạm vi**, **đơn vị** và **thời điểm**.

### Bước 3. Ưu tiên cơ chế khai báo nếu diễn đạt được

- `NOT NULL` và `CHECK` cho giá trị một hàng.
- `PRIMARY KEY` và `UNIQUE` cho định danh/duy nhất.
- `FOREIGN KEY` cho tham chiếu.
- Chỉ mục duy nhất có điều kiện, exclusion constraint hoặc mô hình bổ sung nếu RDBMS hỗ trợ phù hợp.

Cơ chế ngay trong DB giúp bảo vệ nhiều đường ghi, nhưng chỉ trong phạm vi quy tắc mà nó thực sự diễn đạt.

### Bước 4. Xác định ranh giới giao dịch

Những thay đổi nào phải chốt cùng nhau? Có cập nhật bảng nguồn, bảng dẫn xuất, bản ghi audit, mã yêu cầu idempotency? Có hành động nằm ngoài DB không? Nếu có, cần thiết kế bù trừ/đồng bộ riêng.

### Bước 5. Phân tích lịch chạy đồng thời

Nếu hai giao dịch cùng đọc rồi ghi:

- Chúng có thể đọc cùng trạng thái cũ không?
- Có ghi cùng một hàng hay những hàng khác nhau?
- `READ COMMITTED` có đủ nếu kiểm tra lại sau khi lấy khóa không?
- Có cần khóa một hàng chung, thao tác có điều kiện hoặc `SERIALIZABLE`?
- Nếu có serialization failure/deadlock, ứng dụng sẽ **retry toàn bộ** ở đâu?

### Bước 6. Kiểm thử và đối soát

Kiểm thử hợp lệ, giá trị biên, `NULL`, lỗi từng bước, rollback, hai phiên chạy đồng thời, retry và tình huống crash/network không rõ kết quả. Đối soát dữ liệu thực tế với bất biến đã viết ra.

### Bước 7. Giới hạn quyền thay đổi

Không thể bảo vệ một quy tắc nghiệp vụ nếu có các đường ghi khác được phép bỏ qua toàn bộ logic bảo vệ. Với chuyển tiền, nên kiểm soát quyền `UPDATE` trực tiếp trên bảng tài khoản; với đặt phòng, mọi đường ghi đều phải chịu ràng buộc/transaction protocol đã thiết kế.

## 21. Bài tập vận dụng

### Bài 1. Phân loại ACID

Một ứng dụng có hai câu lệnh: trừ tiền A và cộng tiền B. Sau khi trừ A, ứng dụng bị lỗi và không cộng B. Nếu hai câu lệnh được chốt riêng rẽ, đặc tính ACID nào bị thiếu trước tiên trong quy trình này?

**Gợi ý đáp án:** **Atomicity** ở phạm vi nghiệp vụ chuyển tiền, vì hai thay đổi không được thực hiện như một đơn vị. Đồng thời, kết quả có thể **vi phạm Consistency** (tổng tiền không được bảo toàn). Hai tính chất liên quan nhưng không đồng nhất.

### Bài 2. CHECK có đủ không?

Cho bảng:

```sql
CREATE TABLE wallets (
    wallet_id BIGINT PRIMARY KEY,
    balance NUMERIC(14, 2) CHECK (balance >= 0)
);
```

Hỏi `balance = NULL` có được `CHECK` này tự từ chối không?

**Đáp án:** **Không.** `NULL >= 0` cho `UNKNOWN`, nên `CHECK` không từ chối. Nếu số dư bắt buộc, cần `balance NUMERIC(14,2) NOT NULL CHECK (balance >= 0)`.

### Bài 3. Giao dịch nguyên tử nhưng sai nghiệp vụ

Giao dịch:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE account_id = 999 AND balance >= 100;

UPDATE accounts
SET balance = balance + 100
WHERE account_id = 2;

COMMIT;
```

Tài khoản 999 **không tồn tại**. Có thể xảy ra điều gì?

**Đáp án:** `UPDATE` đầu cập nhật **0 hàng**; lệnh thứ hai có thể cộng 100 vào tài khoản 2; `COMMIT` vẫn thành công nếu không có lỗi. Giao dịch nguyên tử nhưng **không bảo toàn tiền**. Cần kiểm tra số hàng ghi nợ và rollback/ném lỗi nếu không đúng.

### Bài 4. Duy nhất khi có ghi đồng thời

Hai request cùng đặt phòng số 5, khung giờ 20. Cả hai chạy `SELECT` và thấy chưa có đặt phòng.

**Hỏi:** Kiểm tra trước rồi `INSERT` có đủ không? Cách bảo vệ trực tiếp nào?

**Đáp án:** **Không đủ** nếu hai phiên cùng kiểm tra trước khi một bên ghi. Dùng `UNIQUE(room_id, slot_id)` khi nghiệp vụ xác định khung giờ theo một ID rời rạc; ứng dụng phải xử lý lỗi trùng và phản hồi phù hợp.

### Bài 5. Write skew bác sĩ trực

Hai bác sĩ A và B đang trực cùng ca; mỗi người muốn nghỉ nếu thấy vẫn còn ít nhất một người khác trực. Hai giao dịch cùng đếm 2 rồi mỗi bên tắt cờ của mình.

**Hỏi:** Vì sao PK và `CHECK` từng hàng không đủ?

**Đáp án:** PK chỉ bảo vệ danh tính hàng, còn cờ `on_call` của từng hàng vẫn hợp lệ. Bất biến “ít nhất một bác sĩ” phụ thuộc **nhiều hàng**. Hai giao dịch ghi các hàng khác nhau nên có thể cùng chốt mà phá vỡ điều kiện. Cần một giao thức khóa/điều phối chung hoặc `SERIALIZABLE` kết hợp retry và kiểm tra đúng.

### Bài 6. Consistency hay replica lag?

Người dùng sửa trạng thái đơn thành `PAID` và commit trên primary. Một replica bất đồng bộ vẫn trả `NEW` vài giây sau.

**Hỏi:** Có thể kết luận giao dịch trên primary vi phạm **ACID Consistency** không?

**Đáp án:** **Không**, chỉ từ hiện tượng đó. Nó thể hiện độ trễ sao chép/khả năng nhìn thấy thay đổi ở replica. Cần đánh giá riêng bất biến nghiệp vụ của trạng thái đã chốt trên primary và cam kết đọc của hệ phân tán.

### Bài 7. Hoãn ràng buộc đến COMMIT

Một FK trong PostgreSQL được khai báo `DEFERRABLE INITIALLY DEFERRED`. Trong cùng giao dịch, ứng dụng chèn hàng con tham chiếu ID 10 trước, rồi chèn hàng cha ID 10.

**Hỏi:** `COMMIT` có nhất thiết thất bại chỉ vì thứ tự chèn không?

**Đáp án:** **Không.** Nếu FK đã được hoãn và đến thời điểm chốt hàng cha hợp lệ tồn tại, `COMMIT` có thể thành công. Nếu cuối giao dịch vẫn thiếu hàng cha, việc chốt bị từ chối.

### Bài 8. Chống xử lý lặp

Một giao dịch chuyển tiền đã chốt nhưng mạng mất phản hồi. Ứng dụng gửi lại cùng nội dung, và tài khoản vẫn đủ tiền.

**Hỏi:** Hàm chuyển tiền ở phần 7 tự ngăn được chuyển hai lần không?

**Đáp án:** **Chưa.** Hàm kiểm tra số dư và hai cập nhật nhưng không có **idempotency key**. Cần quản lý mã yêu cầu duy nhất, kiểm tra kết quả cũ và thực thi xử lý trùng trong giao dịch được kiểm soát.

### Bài 9. Phạm vi của CHECK

Một đơn hàng có `total_amount`; các dòng ở bảng `order_items` có `quantity` và `unit_price`. Quy tắc “`total_amount` bằng tổng tiền mọi dòng” có thể bảo đảm chỉ bằng `CHECK` trên hàng `orders` trong PostgreSQL không?

**Đáp án:** **Không** với `CHECK` thông thường: quy tắc cần tổng hợp nhiều hàng từ bảng khác. Cần mô hình tính toán khi đọc, cơ chế duy trì tổng an toàn trong giao dịch hoặc công cụ phù hợp khác, có kiểm soát ghi đồng thời và đối soát.

### Bài 10. Tìm lỗ hổng trong thiết kế

Một hệ đặt vé có `UNIQUE(event_id, seat_id)` nhưng cho phép hủy vé rồi bán lại ghế. Toàn bộ vé, kể cả vé đã hủy, vẫn được giữ trong bảng.

**Hỏi:** Ràng buộc duy nhất trên hai cột này có thể quá chặt ở điểm nào?

**Đáp án:** Nó ngăn **mọi** bản ghi thứ hai cùng `(event_id, seat_id)`, kể cả khi vé cũ đã hủy. Nếu nghiệp vụ cho phép bán lại, có thể cần mô hình **trạng thái chỗ ngồi hiện hành** tách khỏi lịch sử, hoặc một **unique partial index** áp dụng cho các trạng thái còn chiếm ghế. Phải xác định rõ trạng thái nào giữ chỗ trước khi chọn điều kiện duy nhất.

### Bài 11. Bất biến và đường ghi

Ứng dụng chỉ cho thay đổi `accounts.balance` thông qua `transfer_money`, nhưng tài khoản database của một dịch vụ khác vẫn có quyền chạy `UPDATE accounts SET balance = ...`.

**Hỏi:** Có thể nói bất biến bảo toàn tiền đã được bảo vệ trên toàn hệ không?

**Đáp án:** **Chưa.** Một đường ghi có thể bỏ qua quy trình kiểm tra và thay đổi số dư tùy ý. Cần thiết kế quyền và cơ chế cưỡng chế cho **tất cả** đường ghi, kèm audit và đối soát phù hợp.

### Bài 12. Câu hỏi trắc nghiệm

Phát biểu nào đúng nhất?

A. Một giao dịch có `COMMIT` luôn giữ mọi bất biến mà người dùng chưa khai báo.

B. `SERIALIZABLE` làm cho mọi nghiệp vụ tự hợp lệ mà không cần kiểm tra.

C. Consistency trong ACID nói về trạng thái hợp lệ theo ràng buộc và bất biến được xác định, cần kết hợp đúng cơ chế thực thi.

D. Consistency trong ACID có nghĩa mọi replica luôn trả cùng dữ liệu ngay lập tức.

**Đáp án:** **C**. Các đáp án còn lại nhầm việc có giao dịch/mức cô lập với việc đã mã hóa đúng quy tắc, hoặc nhầm ACID với mô hình nhất quán bản sao.

## 22. Tổng kết

**Consistency trong ACID** là yêu cầu rằng các giao dịch được thiết kế đúng phải chuyển dữ liệu từ **một trạng thái hợp lệ sang một trạng thái hợp lệ khác** theo các bất biến đã xác định. “Hợp lệ” chỉ có ý nghĩa khi hệ thống biết **quy tắc là gì** và có cơ chế cưỡng chế đáng tin cậy.

Cần nhớ năm điều:

1. **Bất biến phải được phát biểu cụ thể:** số dư không âm, tham chiếu tồn tại, không trùng ghế, tổng tiền được bảo toàn, luôn có bác sĩ trực.
2. **Ràng buộc SQL bảo vệ những gì nó diễn đạt được:** `NOT NULL`, `CHECK`, `PRIMARY KEY`, `UNIQUE` và `FOREIGN KEY` không tự thay thế quy tắc nhiều hàng hay logic nhiều bước.
3. **Atomicity không tự làm nghiệp vụ đúng:** một transaction có thể commit sai nếu không kiểm tra số hàng cập nhật, trạng thái và các điều kiện đầu vào.
4. **Isolation quyết định tính an toàn khi đồng thời:** các bất biến nhiều hàng có thể bị phá vỡ bởi write skew nếu chỉ đọc rồi ghi mà không bảo vệ lịch chạy; có thể cần khóa chung hoặc `SERIALIZABLE` và retry.
5. **ACID Consistency không đồng nghĩa replica consistency:** độ mới của bản sao, idempotency giữa dịch vụ, thông điệp bất đồng bộ và đối soát là các vấn đề cần thiết kế riêng.

Khi xây dựng hệ quản trị cơ sở dữ liệu đáng tin cậy, hãy bắt đầu từ câu hỏi: **“Điều gì tuyệt đối không được sai sau khi giao dịch chốt?”**. Sau đó mới chọn lược đồ, ràng buộc, ranh giới giao dịch, mức cô lập và cách kiểm thử — để tính nhất quán trở thành một thuộc tính **có thể giải thích và kiểm chứng**, thay vì một lời hứa mơ hồ.

