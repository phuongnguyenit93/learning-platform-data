# So sánh khung ROWS và RANGE khi tính lũy kế trên giao dịch cùng thời điểm

> **Điểm cần nắm:** Với hàm cửa sổ như `SUM(...) OVER (...)`, `ROWS` tích lũy theo **từng dòng trong một thứ tự xác định**, còn `RANGE` xử lý các dòng có **cùng giá trị khóa sắp xếp** như một nhóm ngang hàng (*peers*). Khi nhiều giao dịch có cùng thời điểm, hai cách tính có thể cho kết quả khác nhau dù không có truy vấn nào sai.

Trong chương **SQL cho phân tích** của module **DATA_ANALYTICS**, người học sử dụng SQL để biến dữ liệu giao dịch thành những chỉ số đáng tin cậy, phục vụ kế hoạch khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo bằng Python hoặc R, rồi đưa ra khuyến nghị kinh doanh có căn cứ. Một phép lũy kế chỉ có ích khi phản ánh đúng khái niệm người ra quyết định cần: **sau từng giao dịch** hay **đến hết một mốc thời gian**.

**Mục tiêu học tập:** Sau bài này, bạn có thể giải thích khung cửa sổ trong `OVER`; dự đoán đầu ra của `ROWS` và `RANGE` khi có giao dịch cùng thời điểm; viết truy vấn có thứ tự ổn định; hiểu ảnh hưởng của `ORDER BY`, `PARTITION BY` và khung mặc định; sử dụng `RANGE` với khoảng thời gian khi thích hợp; phát hiện sai lệch do dữ liệu trùng, thời gian thiếu độ chính xác hoặc phạm vi bộ lọc.

## 1. Lũy kế phục vụ câu hỏi kinh doanh nào?

Giả sử bộ phận vận hành một nền tảng cho thuê muốn theo dõi **tổng giá trị các giao dịch đã ghi nhận từ đầu ngày** để biết hoạt động tăng như thế nào theo thời gian.

Có ít nhất hai câu hỏi khác nhau:

1. **Sau mỗi giao dịch riêng lẻ**, tổng giá trị lũy kế là bao nhiêu? Báo cáo cần một con số cho từng giao dịch, tăng lên khi xét thêm giao dịch kế tiếp. Phù hợp với `ROWS` khi có thứ tự giao dịch đáng tin cậy.
2. **Đến hết mỗi thời điểm được ghi nhận**, tổng giá trị lũy kế là bao nhiêu? Tất cả giao dịch có cùng timestamp nên có cùng tổng. Phù hợp với `RANGE` trên khóa thời gian, hoặc tổng hợp theo thời điểm trước rồi tính lũy kế.

Điểm tinh tế là một timestamp không luôn cho biết thứ tự thực sự giữa hai giao dịch. Nếu hệ thống chỉ ghi đến giây, hai giao dịch phát sinh trong cùng giây có thể **không có thông tin nghiệp vụ** để kết luận giao dịch nào đi trước. Lúc đó, một thứ tự dựa trên ID chỉ tạo ra kết quả có thể tái lập, không phải bằng chứng về trình tự thực tế.

Để diễn giải số liệu, phải chốt đơn vị tiền (ở đây là **VND**), loại giao dịch tính vào tổng, thời điểm ghi nhận và quy tắc xử lý giao dịch hủy/hoàn tiền. Tổng giá trị giao dịch chưa chắc bằng doanh thu được ghi nhận hoặc lợi nhuận.

## 2. Bộ dữ liệu minh họa: nhiều giao dịch trùng timestamp

Dữ liệu sau **hoàn toàn giả định để học**, không phải số liệu thật. Có sáu giao dịch hợp lệ trong ngày **10/12/2026**, tất cả thuộc cùng phạm vi thống kê, mỗi `transaction_id` là một giao dịch riêng; giá trị tiền đều dương và đã được xác định là đủ điều kiện tính vào chỉ số của ví dụ.

| transaction_id | occurred_at (giờ địa phương) | amount_vnd |
|---|---|---:|
| T01 | 09:00:00 | 100.000 |
| T02 | 09:05:00 | 200.000 |
| T03 | 09:05:00 | 50.000 |
| T04 | 09:10:00 | 80.000 |
| T05 | 09:10:00 | 120.000 |
| T06 | 09:20:00 | 40.000 |
| **Tổng** | | **590.000** |

Hai giao dịch T02/T03 cùng mốc **09:05:00**, hai giao dịch T04/T05 cùng mốc **09:10:00**. Đây là **giao dịch khác nhau**, không phải bản ghi bị gửi trùng. Việc loại trùng theo `occurred_at` sẽ làm mất giao dịch hợp lệ.

Có thể tạo dữ liệu tự chứa trong một phiên **PostgreSQL**:

```sql
CREATE TEMP TABLE transactions (
    transaction_id VARCHAR(3) PRIMARY KEY,
    occurred_at TIMESTAMP NOT NULL,
    amount_vnd BIGINT NOT NULL
);

INSERT INTO transactions
    (transaction_id, occurred_at, amount_vnd)
VALUES
    ('T01', TIMESTAMP '2026-12-10 09:00:00', 100000),
    ('T02', TIMESTAMP '2026-12-10 09:05:00', 200000),
    ('T03', TIMESTAMP '2026-12-10 09:05:00',  50000),
    ('T04', TIMESTAMP '2026-12-10 09:10:00',  80000),
    ('T05', TIMESTAMP '2026-12-10 09:10:00', 120000),
    ('T06', TIMESTAMP '2026-12-10 09:20:00',  40000);

SELECT
    COUNT(*) AS transactions_count,
    COUNT(DISTINCT transaction_id) AS distinct_transactions,
    COUNT(DISTINCT occurred_at) AS distinct_times,
    SUM(amount_vnd) AS total_vnd
FROM transactions;
```

Kết quả kiểm tra: `transactions_count = 6`, `distinct_transactions = 6`, `distinct_times = 4`, `total_vnd = 590000`.

Ở đây `TIMESTAMP` không kèm thông tin múi giờ vì toàn bộ ví dụ giả định thời gian đã được chuẩn hóa theo **Asia/Ho_Chi_Minh** trước khi nạp. Trong hệ thống thật, nên lưu thời điểm sự kiện bằng kiểu/chuẩn thời gian có múi giờ thích hợp (chẳng hạn `timestamptz` trong PostgreSQL), rồi chuyển về múi giờ nghiệp vụ khi nhóm theo ngày.

## 3. Khung cửa sổ trong SQL là gì?

Hàm tổng hợp thông thường với `GROUP BY` rút nhiều dòng thành **một dòng trên mỗi nhóm**. Hàm tổng hợp dạng cửa sổ vẫn **giữ mỗi dòng đầu vào** và tính kết quả dựa trên những dòng liên quan tới dòng hiện tại.

Cấu trúc:

```sql
SUM(amount_vnd) OVER (
    PARTITION BY ...
    ORDER BY ...
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)
```

Các thành phần có vai trò khác nhau:

| Thành phần | Tác dụng | Ví dụ |
|---|---|---|
| `PARTITION BY` | Chia thành các tập độc lập; mỗi tập tính lại lũy kế từ đầu. | Lũy kế riêng cho mỗi thành phố. |
| `ORDER BY` **trong OVER** | Xác định thứ tự dùng để tính cửa sổ và xác định các dòng ngang hàng. | `ORDER BY occurred_at, transaction_id`. |
| `ROWS` / `RANGE` | Quy định **khung** gồm những dòng nào được tính cho dòng hiện tại. | `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`. |
| `UNBOUNDED PRECEDING` | Điểm bắt đầu là đầu partition. | Tính từ giao dịch đầu tiên. |
| `CURRENT ROW` | Điểm kết thúc gắn với dòng hiện tại; cách hiểu khác nhau theo loại khung. | `ROWS` tới đúng dòng hiện tại; `RANGE` tới **nhóm peers** hiện tại. |
| `ORDER BY` **ngoài SELECT** | Chỉ quyết định thứ tự **hiển thị** kết quả cuối cùng. | `ORDER BY occurred_at, transaction_id`. |

Tổng lũy kế kiểu `ROWS`:

```sql
SELECT
    transaction_id,
    occurred_at,
    amount_vnd,
    SUM(amount_vnd) OVER (
        ORDER BY occurred_at, transaction_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_rows_vnd
FROM transactions
ORDER BY occurred_at, transaction_id;
```

Kết quả sẽ có **sáu dòng**, tương ứng sáu giao dịch. `GROUP BY` theo thời điểm, ngược lại, sẽ chỉ cho bốn dòng vì hai thời điểm có nhiều giao dịch.

## 4. ROWS: lũy kế theo từng dòng

Với khung:

```sql
ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
```

SQL cộng các dòng từ đầu partition đến **dòng đang xét theo thứ tự cửa sổ**. Trong bài, sử dụng `ORDER BY occurred_at, transaction_id` để thứ tự ổn định khi timestamp trùng nhau.

| Dòng hiện tại | Phép cộng của `ROWS` | cumulative_rows_vnd |
|---|---|---:|
| T01 (09:00) | 100.000 | **100.000** |
| T02 (09:05) | 100.000 + 200.000 | **300.000** |
| T03 (09:05) | 300.000 + 50.000 | **350.000** |
| T04 (09:10) | 350.000 + 80.000 | **430.000** |
| T05 (09:10) | 430.000 + 120.000 | **550.000** |
| T06 (09:20) | 550.000 + 40.000 | **590.000** |

**T02 và T03 nhận số khác nhau**, dù `occurred_at` bằng nhau. Điều này xảy ra vì có hai dòng riêng biệt, và `transaction_id` đã được dùng để đặt T02 trước T03 trong cửa sổ.

### Khi không có khóa sắp xếp phụ

Truy vấn dưới đây vẫn hợp lệ, nhưng có nguy cơ **không ổn định giữa các giao dịch cùng thời điểm**:

```sql
SELECT
    transaction_id,
    occurred_at,
    SUM(amount_vnd) OVER (
        ORDER BY occurred_at
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_rows_unstable
FROM transactions;
```

Tại 09:05, hệ quản trị **không bắt buộc** xử lý T02 trước T03. Nếu T03 đứng trước, tổng sau T03 có thể là **150.000** thay vì 350.000; nếu T02 đứng trước, tổng sau T02 là 300.000. Không được giả định thứ tự nhập bảng, ID ngầm định hay thứ tự hiển thị giải quyết được vấn đề.

Muốn kết quả **tái lập**, cần `ORDER BY` đầy đủ trên những cột phân biệt được mọi dòng (`occurred_at, transaction_id` trong ví dụ). Nhưng nếu câu hỏi thực sự yêu cầu **trình tự nghiệp vụ**, hãy tìm số thứ tự sự kiện, `sequence_number` hoặc thời gian có độ chính xác thích hợp. ID được sắp theo chữ cái chỉ bảo đảm **trật tự quy ước**, không khẳng định giao dịch đó xảy ra trước.

## 5. RANGE: lũy kế tới hết các giao dịch có cùng thời điểm

Với khung:

```sql
RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
```

và `ORDER BY occurred_at`, các dòng có **cùng `occurred_at`** là **peers (ngang hàng)**. Khung của dòng hiện tại chứa các dòng có timestamp **nhỏ hơn hoặc bằng** timestamp của dòng đó, bao gồm **tất cả** dòng ngang hàng.

```sql
SELECT
    transaction_id,
    occurred_at,
    amount_vnd,
    SUM(amount_vnd) OVER (
        ORDER BY occurred_at
        RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_range_vnd
FROM transactions
ORDER BY occurred_at, transaction_id;
```

| Dòng hiện tại | Các thời điểm đã được tính | cumulative_range_vnd |
|---|---|---:|
| T01 (09:00) | 09:00 | **100.000** |
| T02 (09:05) | 09:00 và **toàn bộ 09:05** | **350.000** |
| T03 (09:05) | 09:00 và **toàn bộ 09:05** | **350.000** |
| T04 (09:10) | Đến **toàn bộ 09:10** | **550.000** |
| T05 (09:10) | Đến **toàn bộ 09:10** | **550.000** |
| T06 (09:20) | Đến 09:20 | **590.000** |

Khi tính trên T02, `RANGE` **đã bao gồm T03** vì T03 có cùng khóa sắp xếp `09:05:00`. Do đó cả T02 và T03 có tổng lũy kế **350.000**, dù T03 được hiển thị sau T02.

Ở mốc 09:10, T04 và T05 đều có tổng **550.000**. Đây là giá trị **đến hết mốc 09:10**, không phải “sau đúng một trong hai giao dịch”.

### Điểm dễ nhầm: thêm transaction_id vào ORDER BY của RANGE

`RANGE` xác định **peers theo toàn bộ các biểu thức `ORDER BY`**, không chỉ theo cột thời gian nếu bạn có thêm cột khác.

```sql
-- Các khóa (occurred_at, transaction_id) đều duy nhất trong dữ liệu mẫu.
-- Vì vậy không còn giao dịch ngang hàng nào khác với mỗi dòng.
SELECT
    transaction_id,
    SUM(amount_vnd) OVER (
        ORDER BY occurred_at, transaction_id
        RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_range_with_id
FROM transactions
ORDER BY occurred_at, transaction_id;
```

Trong PostgreSQL, truy vấn này hợp lệ với biên `UNBOUNDED PRECEDING` đến `CURRENT ROW` và cho giá trị lần lượt **100.000, 300.000, 350.000, 430.000, 550.000, 590.000**: trùng với lũy kế `ROWS` có thứ tự tương ứng. Đó là vì **mỗi cặp (`occurred_at`, `transaction_id`) là duy nhất**, nên mỗi nhóm peers chỉ có một dòng.

**Nếu mục đích là “đến hết mỗi timestamp”**, hãy để `RANGE ORDER BY occurred_at`, và dùng `ORDER BY occurred_at, transaction_id` **ngoài cửa sổ** để sắp xếp phần hiển thị mà không thay đổi định nghĩa peers.

## 6. Đặt ROWS và RANGE cạnh nhau trong một truy vấn

Truy vấn sau dễ dùng nhất để tự kiểm tra sự khác biệt:

```sql
SELECT
    transaction_id,
    occurred_at,
    amount_vnd,
    SUM(amount_vnd) OVER (
        ORDER BY occurred_at, transaction_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_rows_vnd,
    SUM(amount_vnd) OVER (
        ORDER BY occurred_at
        RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_range_vnd
FROM transactions
ORDER BY occurred_at, transaction_id;
```

| transaction_id | occurred_at | amount_vnd | cumulative_rows_vnd | cumulative_range_vnd |
|---|---|---:|---:|---:|
| T01 | 09:00 | 100.000 | 100.000 | 100.000 |
| T02 | 09:05 | 200.000 | 300.000 | **350.000** |
| T03 | 09:05 | 50.000 | 350.000 | **350.000** |
| T04 | 09:10 | 80.000 | 430.000 | **550.000** |
| T05 | 09:10 | 120.000 | 550.000 | **550.000** |
| T06 | 09:20 | 40.000 | 590.000 | 590.000 |

**Đọc hai cột:**

- `cumulative_rows_vnd`: “Đã cộng đến dòng này trong thứ tự `occurred_at, transaction_id`”.
- `cumulative_range_vnd`: “Đã cộng đến hết thời điểm `occurred_at` của dòng này”.

Hai cột bằng nhau ở **dòng cuối của mỗi nhóm timestamp** trong thứ tự mẫu: T01, T03, T05, T06. Ở các dòng trước đó cùng timestamp, `RANGE` đã cộng cả nhóm peers nên thường lớn hơn `ROWS` **trong bộ dữ liệu chỉ có số tiền dương này**. Khi có hoàn tiền/số âm, không thể kết luận `RANGE` luôn lớn hơn: chỉ chắc chắn hai khung đang chọn các tập dòng khác nhau.

```mermaid
flowchart TD
    A["Cần tổng lũy kế nào?"] --> B{"Một kết quả sau từng giao dịch?"}
    B -->|Có| C["ROWS với thứ tự giao dịch ổn định"]
    B -->|Không| D{"Đến hết mỗi mốc thời gian?"}
    D -->|Có| E["RANGE ORDER BY timestamp hoặc GROUP BY timestamp rồi lũy kế"]
    D -->|Không| F["Làm rõ đơn vị và ngữ nghĩa trước khi chọn frame"]
    C --> G["Kiểm tra dữ liệu trùng, khóa và tổng cuối"]
    E --> G
```

## 7. Khung mặc định có thể làm kết quả bất ngờ

Trong **PostgreSQL**, với phép tổng hợp cửa sổ có `ORDER BY`, nếu không chỉ định khung thì khung mặc định tương đương:

```sql
RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
```

Do đó:

```sql
SELECT
    transaction_id,
    occurred_at,
    SUM(amount_vnd) OVER (ORDER BY occurred_at)
        AS cumulative_default_vnd
FROM transactions
ORDER BY occurred_at, transaction_id;
```

cho tổng **100.000, 350.000, 350.000, 550.000, 550.000, 590.000**, tức là cùng kết quả của `RANGE` trong mục 5.

Hai điều khác cần phân biệt:

- `SUM(amount_vnd) OVER ()` **không có `ORDER BY`** trả tổng **590.000 trên tất cả sáu dòng**, không phải lũy kế theo thời gian.
- `ORDER BY occurred_at, transaction_id` **ở cuối truy vấn** chỉ sắp thứ tự hiển thị; nó **không** thay đổi `ORDER BY occurred_at` đã dùng trong hàm cửa sổ.

Không nên dựa vào khung mặc định khi báo cáo quan trọng. Hãy viết rõ `ROWS BETWEEN ...` hoặc `RANGE BETWEEN ...` để người đọc biết ý nghĩa và thuận lợi khi chuyển SQL giữa các hệ quản trị. Cú pháp và khả năng hỗ trợ `RANGE`, đặc biệt với khoảng bù trừ, có thể khác giữa PostgreSQL, BigQuery, MySQL và các nền tảng khác.

## 8. RANGE theo khoảng thời gian khác với ROWS theo số dòng

Một câu hỏi khác là: “**Tổng giá trị giao dịch trong 10 phút tính đến thời điểm của từng giao dịch** là bao nhiêu?”

Lúc này không phải lũy kế từ đầu ngày, mà là **cửa sổ trượt**. Với PostgreSQL, có thể dùng:

```sql
SELECT
    transaction_id,
    occurred_at,
    amount_vnd,
    SUM(amount_vnd) OVER (
        ORDER BY occurred_at
        RANGE BETWEEN INTERVAL '10 minutes' PRECEDING AND CURRENT ROW
    ) AS total_last_10_minutes_vnd
FROM transactions
ORDER BY occurred_at, transaction_id;
```

Biên dưới **bao gồm** các giao dịch có `occurred_at = thời điểm hiện tại − 10 phút`. Do đó:

| Thời điểm hiện tại | Những mốc được cộng | total_last_10_minutes_vnd |
|---|---|---:|
| 09:00 | 09:00 | 100.000 |
| 09:05 (T02, T03) | 09:00, 09:05 | 350.000 |
| 09:10 (T04, T05) | 09:00, 09:05, 09:10 | 550.000 |
| 09:20 (T06) | 09:10, 09:20 | **240.000** |

T02 và T03 cùng nhận **350.000**; T04 và T05 cùng nhận **550.000**, vì cửa sổ được xác định bằng **giá trị timestamp** và gồm tất cả peers ở biên hiện tại. Ở 09:20, giao dịch 09:05 đã quá 10 phút nên không còn được tính, còn các giao dịch đúng 09:10 vẫn được tính.

So sánh với `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW`:

```sql
SELECT
    transaction_id,
    occurred_at,
    SUM(amount_vnd) OVER (
        ORDER BY occurred_at, transaction_id
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS total_last_3_transactions_vnd
FROM transactions
ORDER BY occurred_at, transaction_id;
```

Khung `ROWS` này lấy **tối đa ba dòng gần nhất theo thứ tự**, không phải “10 phút gần nhất”. Chẳng hạn tại T04, ba dòng là T02, T03, T04 nên tổng **200.000 + 50.000 + 80.000 = 330.000**; tại T05 là T03, T04, T05 nên tổng **250.000**. Khoảng cách thời gian giữa các dòng không ảnh hưởng đến số dòng của khung.

**Chú ý:** Với `RANGE BETWEEN INTERVAL ... PRECEDING ...` trong PostgreSQL, dùng **một** biểu thức `ORDER BY` phù hợp với kiểu dữ liệu thời gian; không tự bổ sung `transaction_id` vào khung để giải quyết thứ tự hiển thị. Nếu chỉ cần lũy kế từ đầu partition, dùng `UNBOUNDED PRECEDING` như các mục trước.

## 9. Một cách khác để có một dòng cho mỗi thời điểm

Nếu kết quả kinh doanh cần trình bày **mỗi timestamp đúng một lần**, thay vì lặp tổng như `RANGE` trên từng giao dịch, có thể tổng hợp trước:

```sql
WITH amount_per_time AS (
    SELECT
        occurred_at,
        COUNT(*) AS transactions_at_time,
        SUM(amount_vnd) AS amount_at_time_vnd
    FROM transactions
    GROUP BY occurred_at
)
SELECT
    occurred_at,
    transactions_at_time,
    amount_at_time_vnd,
    SUM(amount_at_time_vnd) OVER (
        ORDER BY occurred_at
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_through_time_vnd
FROM amount_per_time
ORDER BY occurred_at;
```

| occurred_at | transactions_at_time | amount_at_time_vnd | cumulative_through_time_vnd |
|---|---:|---:|---:|
| 09:00 | 1 | 100.000 | 100.000 |
| 09:05 | 2 | 250.000 | 350.000 |
| 09:10 | 2 | 200.000 | 550.000 |
| 09:20 | 1 | 40.000 | 590.000 |

Dù truy vấn dùng `ROWS` ở bước thứ hai, mỗi thời điểm chỉ còn **một dòng** nên kết quả bằng tổng `RANGE` lũy kế tại thời điểm đó.

Đây là phương án dễ giải thích cho **biểu đồ lũy kế theo thời gian**, đồng thời làm rõ số giao dịch và lượng tiền phát sinh riêng tại mỗi mốc. Nếu muốn **lũy kế theo phút**, cần quy định cách làm tròn/gộp timestamp về phút trước khi `GROUP BY`; nhóm theo phút là một bài toán khác với nhóm theo timestamp chính xác đến giây.

## 10. PARTITION BY: tính lũy kế riêng theo ngày, thành phố hoặc nhóm

Nếu không có `PARTITION BY`, mọi dòng trong truy vấn thuộc một partition chung. Khi báo cáo nhiều ngày, một KPI kiểu “từ đầu **mỗi ngày**” cần được tính lại ở đầu ngày mới.

Ví dụ trên bộ dữ liệu có sẵn (đều cùng một ngày), truy vấn sau minh họa khuôn mẫu sẽ dùng khi nguồn được mở rộng nhiều ngày:

```sql
SELECT
    transaction_id,
    occurred_at::date AS business_date,
    occurred_at,
    SUM(amount_vnd) OVER (
        PARTITION BY occurred_at::date
        ORDER BY occurred_at, transaction_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS daily_cumulative_by_transaction_vnd,
    SUM(amount_vnd) OVER (
        PARTITION BY occurred_at::date
        ORDER BY occurred_at
        RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS daily_cumulative_by_time_vnd
FROM transactions
ORDER BY occurred_at, transaction_id;
```

Mỗi ngày trong `PARTITION BY` bắt đầu một chuỗi lũy kế mới. Với hệ thống dùng `timestamptz`, ngày kinh doanh phải được tính theo **múi giờ thống nhất**, chẳng hạn biểu thức `(occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date` trong PostgreSQL, thay vì phụ thuộc ngầm vào timezone phiên làm việc.

Để tính theo **thành phố**, bảng nguồn cần có `city` được xác định đáng tin, rồi dùng `PARTITION BY city, business_date`. Không ghép dữ liệu của hai thành phố vào một lũy kế nếu quyết định kinh doanh cần xem riêng từng nơi.

**Một bẫy khác:** Nếu `WHERE` lọc bỏ những giao dịch đầu ngày trước khi tính hàm cửa sổ, kết quả sẽ là lũy kế **trong phần dữ liệu đã lọc**, không còn là tổng từ đầu ngày. Ví dụ chỉ giữ giao dịch từ 09:10 trở đi sẽ tạo số đầu tiên thấp hơn 550.000. Muốn tính lũy kế toàn ngày rồi chỉ hiển thị kết quả sau 09:10, hãy tính hàm cửa sổ trong CTE trước và đặt bộ lọc hiển thị ở truy vấn ngoài:

```sql
WITH running AS (
    SELECT
        transaction_id,
        occurred_at,
        SUM(amount_vnd) OVER (
            ORDER BY occurred_at
            RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS cumulative_through_time_vnd
    FROM transactions
)
SELECT *
FROM running
WHERE occurred_at >= TIMESTAMP '2026-12-10 09:10:00'
ORDER BY occurred_at, transaction_id;
```

Kết quả hiển thị chỉ còn T04, T05, T06 nhưng giá trị vẫn là **550.000, 550.000, 590.000**, vì lũy kế đã được tính trên toàn bộ nguồn trước khi lọc kết quả.

## 11. Những sai lầm dễ gặp khi chọn khung

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng `ROWS` với `ORDER BY occurred_at` khi nhiều giao dịch trùng giờ | Tổng gắn với từng giao dịch ngang hàng có thể thay đổi khi kế hoạch truy vấn thay đổi. | Thêm thứ tự nghiệp vụ đáng tin hoặc tie-break ổn định; nếu muốn tổng cuối mốc giờ, cân nhắc `RANGE`. |
| Thêm `transaction_id` vào `ORDER BY` của `RANGE` mà vẫn muốn nhóm cùng giờ | Nhóm peers bị tách; kết quả không còn cùng giá trị cho các giao dịch cùng thời điểm. | Dùng `RANGE ORDER BY occurred_at` và sắp hiển thị bằng `ORDER BY` ngoài. |
| Bỏ khung vì nghĩ mặc định là `ROWS` | Trong PostgreSQL, mặc định có `ORDER BY` là kiểu `RANGE`; kết quả có thể nhảy theo cả nhóm peers. | Ghi rõ khung `ROWS` hoặc `RANGE`. |
| Coi `ROWS 2 PRECEDING` là “hai phút trước” | Cửa sổ đếm theo số dòng, không đo khoảng cách thời gian. | Dùng `RANGE` với `INTERVAL` trong hệ quản trị hỗ trợ hoặc tổng hợp theo bucket thời gian. |
| Dùng timestamp có độ chính xác thấp để suy ra thứ tự thực tế | Các giao dịch cùng giây không thể phân biệt trình tự nghiệp vụ chỉ nhờ timestamp. | Ghi nhận sequence/event order nếu thật sự cần tính “sau giao dịch A”. |
| Xóa bớt bản ghi có cùng `occurred_at` | Mất các giao dịch hợp lệ, tổng lũy kế sai. | Chỉ khử duplicate theo khóa sự kiện/giao dịch và quy tắc được duyệt. |
| Bỏ qua `NULL` của số tiền | `SUM` bỏ qua số tiền thiếu; lũy kế có thể bị thiếu giá trị. | Kiểm tra chất lượng và độ phủ số tiền, không coi `NULL` là 0 khi chưa có quy tắc. |
| Trộn giao dịch chưa thanh toán hoặc hoàn tiền | “Tổng giá trị” không còn đại diện cho mục tiêu đã định nghĩa. | Khóa loại giao dịch, dấu của số tiền, trạng thái và nguồn có thẩm quyền. |
| Quên `PARTITION BY` | Lũy kế của ngày/thành phố này cộng vào ngày/thành phố khác. | Partition theo đơn vị kinh doanh cần theo dõi. |
| Dùng `WHERE` để lọc mốc hiển thị trước khi tính cửa sổ | Lũy kế chỉ còn tính trên tập đã lọc. | Cân nhắc CTE tính lũy kế trước rồi lọc ở ngoài. |
| Tin vào `ORDER BY` ngoài cùng để kiểm soát khung `ROWS` | Thứ tự hiển thị không quyết định thứ tự tính cửa sổ. | Đặt thứ tự trong `OVER (...)`. |

## 12. Kiểm tra kết quả và giới hạn diễn giải

Khi xây báo cáo có lũy kế, nên kiểm tra:

1. **Khóa dữ liệu:** mỗi `transaction_id` hợp lệ xuất hiện đúng một lần trong bảng giao dịch chuẩn; nếu nguồn là event stream có retry, khử trùng lặp theo ID sự kiện trước khi tính.
2. **Tổng cuối kỳ:** đối với dữ liệu hoàn chỉnh trong ví dụ, lũy kế ở timestamp cuối phải bằng tổng nguồn **590.000 VND**.
3. **Tính đúng peers:** tại 09:05, giá trị `RANGE` của T02 và T03 đều phải là 350.000; tại 09:10, T04/T05 đều là 550.000.
4. **Tính ổn định:** thay thứ tự vật lý của dữ liệu không được làm đổi kết quả khi `ROWS` đã có thứ tự sắp xếp xác định.
5. **Kỳ đo:** kiểm tra timezone, thời điểm sự kiện, thời điểm nạp và cách xử lý dữ liệu đến muộn; số lũy kế của quá khứ có thể thay đổi khi có backfill.
6. **Ý nghĩa tiền tệ:** tổng giá trị giao dịch, tiền thực nhận, doanh thu ghi nhận và lợi nhuận là các KPI khác nhau; không đổi tên một tổng số mà thiếu phép biến đổi nghiệp vụ.

Với **số tiền âm** (hoàn trả hoặc điều chỉnh), lũy kế có thể **giảm**. Đừng dùng điều kiện “lũy kế luôn tăng” như một bất biến dữ liệu cho mọi nghiệp vụ. Khi chọn `RANGE` để đánh giá đến hết timestamp, một mốc có nhiều giao dịch âm/dương cần được cộng đầy đủ trước khi diễn giải.

Ngoài ra, cần xem xét **độ chính xác của timestamp**. Hai giao dịch có cùng giây trên cơ sở dữ liệu chưa chắc đồng thời trong đời thực; hệ thống chỉ ghi nhận chúng như các peers theo độ phân giải đó. Không suy ra chuỗi hành động hay quan hệ nhân quả từ thứ tự ID hoặc thứ tự dòng.

## 13. Bài tập tự kiểm tra

Hãy sử dụng đúng bảng `transactions` gồm sáu giao dịch ở mục 2. Tự viết SQL trước khi mở phần gợi ý.

**Bài 1 — Nhận diện peers.** Hai giao dịch T02 và T03 có cùng `occurred_at = 09:05`. Khi dùng `SUM(amount_vnd) OVER (ORDER BY occurred_at RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)`, hai giao dịch nhận kết quả nào? Vì sao?

**Bài 2 — So sánh ROWS.** Với `ORDER BY occurred_at, transaction_id ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`, tổng sau T02, T03 và T04 lần lượt là bao nhiêu? Nếu bỏ `transaction_id` khỏi thứ tự cửa sổ, điều gì có thể xảy ra?

**Bài 3 — Khung mặc định.** Trong PostgreSQL, `SUM(amount_vnd) OVER (ORDER BY occurred_at)` cho tổng bao nhiêu tại T04? Kết quả có giống `ROWS` theo từng giao dịch không?

**Bài 4 — Thay đổi ORDER BY của RANGE.** Nếu dùng `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` nhưng sắp xếp bằng `occurred_at, transaction_id`, liệu T02 và T03 có còn là peers không? T02 sẽ có tổng bao nhiêu?

**Bài 5 — Khoảng thời gian hay số dòng?** Tại giao dịch T04 (09:10), so sánh kết quả của `RANGE BETWEEN INTERVAL '10 minutes' PRECEDING AND CURRENT ROW` và `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW`. Nêu lý do chênh lệch.

**Bài 6 — Bộ lọc ảnh hưởng kết quả.** Nhóm chỉ muốn **hiển thị** giao dịch từ 09:10 trở đi nhưng lũy kế vẫn tính **từ đầu ngày**. Có nên đặt `WHERE occurred_at >= '09:10'` trong cùng truy vấn đang tính cửa sổ không? Đề xuất cách viết.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** T02 và T03 cùng nhận **350.000 VND** vì khung `RANGE` bao gồm 100.000 tại 09:00 và cả 200.000 + 50.000 tại 09:05, không phân biệt thứ tự giữa hai peers.
- **Bài 2:** T02 = **300.000**, T03 = **350.000**, T04 = **430.000 VND**. Nếu chỉ sắp theo timestamp, thứ tự T02/T03 trong khung `ROWS` không được bảo đảm; số gắn với từng giao dịch có thể khác giữa các lần thực thi.
- **Bài 3:** Trong PostgreSQL, mặc định với `ORDER BY` là khung kiểu `RANGE` đến nhóm peers hiện tại, nên T04 = **550.000 VND** (bao gồm T05 cùng 09:10), không phải giá trị `ROWS` **430.000**.
- **Bài 4:** Không. Hai khóa (`occurred_at`, `transaction_id`) là khác nhau, nên T02 có kết quả **300.000 VND**. Muốn tất cả giao dịch 09:05 cùng tổng 350.000, chỉ đặt `occurred_at` vào `ORDER BY` của `RANGE`.
- **Bài 5:** `RANGE` trong 10 phút đến 09:10 gồm tất cả giao dịch 09:00, 09:05, 09:10 nên bằng **550.000 VND**. `ROWS 2 PRECEDING` theo `occurred_at, transaction_id` chỉ cộng T02 + T03 + T04 = **330.000 VND**.
- **Bài 6:** Không, vì `WHERE` ở cùng mức truy vấn lọc bỏ dữ liệu 09:00/09:05 **trước khi tính cửa sổ**. Đưa lũy kế vào CTE hoặc truy vấn con trên toàn dữ liệu cần tính, sau đó mới lọc `occurred_at >= TIMESTAMP '2026-12-10 09:10:00'` ở truy vấn ngoài.

</details>

## Ghi nhớ

- `ROWS` dựa trên **vị trí dòng** theo thứ tự cửa sổ; muốn kết quả theo từng giao dịch có thể tái lập, cần thứ tự xác định và phù hợp ngữ nghĩa.
- `RANGE` dựa trên **giá trị khóa sắp xếp**, và với khung kết thúc ở `CURRENT ROW` sẽ bao gồm toàn bộ giao dịch ngang hàng cùng khóa.
- Khi nhiều giao dịch cùng timestamp, `ROWS` có thể cho tổng khác nhau **giữa từng giao dịch**, còn `RANGE ORDER BY occurred_at` cho tổng **giống nhau đến hết thời điểm đó**.
- `ORDER BY` bên trong `OVER` quyết định việc tính lũy kế; `ORDER BY` ngoài cùng chỉ thay thứ tự hiển thị.
- Chọn khung sau khi chốt **đơn vị quan sát, mục tiêu kinh doanh, thời gian, trạng thái, độ đầy đủ và cách xử lý giao dịch trùng**; một truy vấn chạy đúng cú pháp chưa chắc trả lời đúng quyết định.

