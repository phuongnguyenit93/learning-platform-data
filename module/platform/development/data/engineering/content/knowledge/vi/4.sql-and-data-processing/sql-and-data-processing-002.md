# Áp dụng window function cho xếp hạng, lịch sử và so sánh theo thời gian

`GROUP BY` trả lời câu hỏi “tổng của mỗi nhóm là bao nhiêu” bằng cách thu gọn các dòng. Window function có thể tính trong một nhóm liên quan nhưng vẫn giữ từng dòng đầu vào. Nhờ đó, một pipeline có thể gắn thứ hạng, doanh thu lũy kế, giá trị kỳ trước hoặc thời điểm kết thúc trạng thái vào từng dòng dữ liệu.

Sức mạnh này đi kèm một yêu cầu: phải hiểu rõ mỗi dòng đại diện cho điều gì, thứ tự nào có ý nghĩa và những dòng nào được phép tham gia phép tính. Một truy vấn chạy được có thể vẫn sai nếu coi ba dòng là ba ngày, chọn phiên bản mới nhất theo thời điểm nhận hoặc lọc mất lịch sử trước khi tính `LAG`.

Bài này dùng SQL để xây các phép tính có thể kiểm tra, đồng thời chỉ ra những điểm cần lưu ý khi đưa chúng vào mô hình dbt, tác vụ Spark và pipeline warehouse hoặc lakehouse.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vai trò của `PARTITION BY`, `ORDER BY` và window frame.
- Phân biệt `ROW_NUMBER`, `RANK` và `DENSE_RANK` khi có giá trị bằng nhau.
- Dùng `LAG`, `LEAD`, `FIRST_VALUE`, `LAST_VALUE` và các hàm tổng hợp trong cửa sổ đúng mục đích.
- Phân biệt so sánh với dòng trước, ngày trước và cùng kỳ trước.
- Xây trạng thái mới nhất và khoảng hiệu lực lịch sử từ dữ liệu phiên bản có hợp đồng rõ ràng.
- Nhận diện ảnh hưởng của bộ lọc, dữ liệu muộn và xử lý tăng dần đến kết quả cửa sổ.

## 2. Window function giữ nguyên dòng nào?

Xét bảng doanh thu theo ngày và cửa hàng. Mỗi dòng là một cặp cửa hàng/ngày nghiệp vụ:

```text
daily_revenue(store_id, business_date, revenue_vnd)
```

Với `GROUP BY store_id`, năm dòng của một cửa hàng có thể trở thành một dòng tổng. Với `SUM(revenue_vnd) OVER (PARTITION BY store_id)`, vẫn có năm dòng, mỗi dòng được gắn thêm tổng của cửa hàng.

```sql
SELECT
    store_id,
    business_date,
    revenue_vnd,
    SUM(revenue_vnd) OVER (
        PARTITION BY store_id
    ) AS store_total_vnd
FROM daily_revenue;
```

Window function làm việc trên tập dòng còn lại tại giai đoạn tính cửa sổ. Nó không tự loại bản sao và không tự sửa grain. Nếu một phép nối trước đó đã nhân mỗi dòng ngày thành ba dòng, phép tổng hợp cửa sổ cũng nhìn thấy ba dòng đó.

## 3. Bộ dữ liệu thực hành và quy ước SQL

Các ví dụ dùng cú pháp gần PostgreSQL. Các cấu trúc phổ biến như `ROW_NUMBER`, `LAG` và `SUM OVER` có mặt trong nhiều engine, nhưng cú pháp ngày, interval, frame và khả năng tối ưu có thể khác. Khi chuyển sang engine dùng với dbt hoặc Spark SQL, cần kiểm tra cú pháp và ngữ nghĩa tương ứng.

Bộ dữ liệu là giả định học tập, số tiền là **VND nguyên**, không có tỷ giá, hoàn tiền hoặc số âm. Grain là một ngày nghiệp vụ của một cửa hàng; khóa `(store_id, business_date)` duy nhất.

```sql
CREATE TABLE daily_revenue (
    store_id VARCHAR(10) NOT NULL,
    business_date DATE NOT NULL,
    revenue_vnd NUMERIC(18, 0) NOT NULL,
    PRIMARY KEY (store_id, business_date)
);

INSERT INTO daily_revenue
    (store_id, business_date, revenue_vnd)
VALUES
    ('S1', DATE '2026-01-01', 100),
    ('S1', DATE '2026-01-02', 200),
    ('S1', DATE '2026-01-03', 200),
    ('S1', DATE '2026-01-05',  50),
    ('S1', DATE '2026-01-06', 150),
    ('S2', DATE '2026-01-01',  80),
    ('S2', DATE '2026-01-02',  80),
    ('S2', DATE '2026-01-03', 120),
    ('S2', DATE '2026-01-04', 120),
    ('S2', DATE '2026-01-05', 100),
    ('S2', DATE '2026-01-06', 100);
```

Các giá trị nhỏ giúp tính bằng tay. S1 chưa có dòng ngày 04/01. Ban đầu chưa kết luận đó là ngày không có doanh thu hay dữ liệu còn thiếu; hai trường hợp có ý nghĩa khác nhau.

Các câu lệnh tạo bảng dùng cho môi trường thực hành riêng. Không cần chạy lại `CREATE TABLE` và `INSERT` trước mỗi ví dụ nếu bảng đã được khởi tạo.

## 4. Ba thành phần của một cửa sổ

Cấu trúc khái quát:

```sql
function_name(expression) OVER (
    PARTITION BY group_columns
    ORDER BY ordering_columns
    ROWS BETWEEN frame_start AND frame_end
)
```

Không phải hàm nào cũng dùng biểu thức đầu vào hoặc frame theo cùng cách.

### 4.1. `PARTITION BY`: chia các nhóm tính độc lập

`PARTITION BY store_id` làm các phép tính của S1 độc lập với S2. Nếu bỏ `PARTITION BY`, toàn bộ tập dòng thuộc cùng một partition logic cho cửa sổ đó.

Partition ở đây là nhóm dòng dùng trong phép tính SQL. Nó không đồng nghĩa với phân vùng tệp trên storage hoặc số partition thực thi trong Spark. Engine có thể phân phối dữ liệu vật lý theo nhiều cách để hiện thực nhóm logic đó.

### 4.2. `ORDER BY`: xác định thứ tự bên trong nhóm

`ORDER BY business_date` phù hợp khi cần đi theo ngày. `ORDER BY revenue_vnd DESC` phù hợp khi cần xếp hạng theo doanh thu.

Một cửa sổ có thể cần tiêu chí phụ để thứ tự xác định. Nếu hai sự kiện có cùng timestamp, chỉ sắp theo timestamp có thể chưa đủ để chọn dòng nào trước. Tiêu chí phụ phải phản ánh hợp đồng hoặc mục đích, chẳng hạn phiên bản nguồn hoặc khóa sự kiện ổn định.

Thứ tự trong `OVER` không bảo đảm thứ tự hiển thị của kết quả cuối. Muốn đầu ra được sắp xếp, thêm `ORDER BY` cho truy vấn ngoài cùng.

### 4.3. Frame: giới hạn các dòng tham gia một phép tính

Ví dụ:

```text
ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
```

nghĩa là từ đầu partition đến dòng hiện tại theo thứ tự đã chọn.

```text
ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
```

nghĩa là tối đa hai dòng trước cùng dòng hiện tại. Nó là ba **dòng**, chưa chắc là ba ngày.

Frame đặc biệt quan trọng với các hàm tổng hợp và những hàm như `FIRST_VALUE`, `LAST_VALUE`. Trong các ví dụ PostgreSQL của bài, `LAG` và `LEAD` tìm theo vị trí dòng trong partition, không dùng frame để biến “dòng trước” thành “ngày trước”.

## 5. Xếp hạng: xác định cách xử lý đồng hạng

### 5.1. Ba hàm phổ biến

| Hàm | Khi giá trị xếp hạng bằng nhau | Dãy thứ hạng minh họa |
|---|---|---|
| `ROW_NUMBER()` | Mỗi dòng nhận một số riêng theo thứ tự | 1, 2, 3, 4 |
| `RANK()` | Cùng hạng, sau đó có khoảng nhảy | 1, 1, 3, 4 |
| `DENSE_RANK()` | Cùng hạng, hạng tiếp theo không bỏ số | 1, 1, 2, 3 |

```sql
SELECT
    store_id,
    business_date,
    revenue_vnd,
    ROW_NUMBER() OVER (
        PARTITION BY store_id
        ORDER BY revenue_vnd DESC, business_date
    ) AS row_num,
    RANK() OVER (
        PARTITION BY store_id
        ORDER BY revenue_vnd DESC
    ) AS revenue_rank,
    DENSE_RANK() OVER (
        PARTITION BY store_id
        ORDER BY revenue_vnd DESC
    ) AS dense_revenue_rank
FROM daily_revenue
ORDER BY store_id, business_date;
```

Kết quả riêng của S1:

| Ngày | Doanh thu | row_num | revenue_rank | dense_revenue_rank |
|---|---:|---:|---:|---:|
| 01/01 | 100 | 4 | 4 | 3 |
| 02/01 | 200 | 1 | 1 | 1 |
| 03/01 | 200 | 2 | 1 | 1 |
| 05/01 | 50 | 5 | 5 | 4 |
| 06/01 | 150 | 3 | 3 | 2 |

`ROW_NUMBER` có ngày làm tiêu chí phụ để phân biệt hai dòng 200. Hai hàm hạng chỉ sắp theo doanh thu để giữ đồng hạng. Nếu thêm ngày vào `ORDER BY` của `RANK`, các dòng có doanh thu bằng nhau nhưng khác ngày sẽ không còn cùng toàn bộ bộ khóa sắp xếp và không còn đồng hạng như yêu cầu.

### 5.2. “Top 2” có nhiều nghĩa

- Hai dòng đầu theo thứ tự xác định: dùng `ROW_NUMBER <= 2`.
- Các dòng có hạng thi đấu không quá 2: dùng `RANK <= 2`.
- Các dòng thuộc hai mức doanh thu cao nhất: dùng `DENSE_RANK <= 2`.

Với S1, hai cách đầu trả hai ngày có doanh thu 200; cách cuối còn lấy ngày 06/01 có doanh thu 150, tổng ba dòng.

Dùng CTE để lọc kết quả cửa sổ:

```sql
WITH ranked AS (
    SELECT
        store_id,
        business_date,
        revenue_vnd,
        DENSE_RANK() OVER (
            PARTITION BY store_id
            ORDER BY revenue_vnd DESC
        ) AS revenue_level
    FROM daily_revenue
)
SELECT
    store_id,
    business_date,
    revenue_vnd
FROM ranked
WHERE revenue_level <= 2
ORDER BY store_id, revenue_vnd DESC, business_date;
```

Một số engine có `QUALIFY` để lọc kết quả window, nhưng không phải mọi engine đều hỗ trợ. CTE hoặc truy vấn con giúp thể hiện rõ thứ tự tính và lọc.

## 6. Tổng lũy kế và tỷ trọng

### 6.1. Tổng lũy kế với frame rõ ràng

```sql
SELECT
    store_id,
    business_date,
    revenue_vnd,
    SUM(revenue_vnd) OVER (
        PARTITION BY store_id
        ORDER BY business_date
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_revenue_vnd
FROM daily_revenue
ORDER BY store_id, business_date;
```

S1 có tổng lũy kế lần lượt là **100, 300, 500, 550, 700**. Việc không có dòng ngày 04/01 không làm phép cộng tự tạo dòng cho ngày đó.

Ở đây khóa ngày trong mỗi cửa hàng là duy nhất, nên thứ tự rõ ràng. Với dữ liệu từng giao dịch có nhiều giao dịch cùng ngày, cần xác định lũy kế đến từng giao dịch hay đến hết ngày, rồi chọn grain và thứ tự phù hợp.

### 6.2. Tỷ trọng trong tổng của nhóm

```sql
SELECT
    store_id,
    business_date,
    revenue_vnd,
    100.0 * revenue_vnd
        / NULLIF(
            SUM(revenue_vnd) OVER (PARTITION BY store_id),
            0
        ) AS share_of_store_pct
FROM daily_revenue
ORDER BY store_id, business_date;
```

`100.0` thể hiện phép tính phần trăm và tránh một số trường hợp chia số nguyên khi chuyển sang engine hoặc kiểu dữ liệu khác. `NULLIF(..., 0)` ngăn phép chia cho 0; kết quả khi tổng bằng 0 là `NULL`, cần được giải thích trong đầu ra.

Với S1, mẫu số là 700 trên tập dữ liệu hiện tại. Nếu lọc chỉ còn ngày 05–06/01 trước khi tính cửa sổ, mẫu số sẽ thành 200. Cả hai có thể là phép tính hợp lệ, nhưng trả lời câu hỏi khác nhau.

## 7. `LAG` và `LEAD`: so sánh theo vị trí trong thứ tự

### 7.1. So với quan sát trước đó

```sql
WITH compared AS (
    SELECT
        store_id,
        business_date,
        revenue_vnd,
        LAG(business_date) OVER (
            PARTITION BY store_id
            ORDER BY business_date
        ) AS previous_observed_date,
        LAG(revenue_vnd) OVER (
            PARTITION BY store_id
            ORDER BY business_date
        ) AS previous_observed_revenue_vnd
    FROM daily_revenue
)
SELECT
    store_id,
    business_date,
    revenue_vnd,
    previous_observed_date,
    previous_observed_revenue_vnd,
    revenue_vnd - previous_observed_revenue_vnd AS change_vnd,
    100.0 * (revenue_vnd - previous_observed_revenue_vnd)
        / NULLIF(previous_observed_revenue_vnd, 0) AS change_pct
FROM compared
ORDER BY store_id, business_date;
```

Kết quả S1:

| Ngày | Doanh thu | Ngày quan sát trước | Doanh thu trước | Chênh lệch |
|---|---:|---|---:|---:|
| 01/01 | 100 | NULL | NULL | NULL |
| 02/01 | 200 | 01/01 | 100 | 100 |
| 03/01 | 200 | 02/01 | 200 | 0 |
| 05/01 | 50 | 03/01 | 200 | -150 |
| 06/01 | 150 | 05/01 | 50 | 100 |

Dòng 05/01 so với 03/01, không phải 04/01. Đặt tên cột là `previous_observed_revenue` giúp tránh việc người dùng hiểu nhầm thành doanh thu ngày hôm trước.

Giá trị đầu tiên của `LAG` là `NULL` vì không có dòng trước. Có thể truyền giá trị mặc định theo cú pháp engine, nhưng thay bằng 0 làm thay đổi ý nghĩa “không có quan sát trước”. Không dùng mặc định chỉ để bảng không còn `NULL`.

### 7.2. So đúng ngày trước bằng khóa ngày

Nếu mục tiêu là đúng ngày lịch trước, có thể tự nối:

```sql
SELECT
    current_day.store_id,
    current_day.business_date,
    current_day.revenue_vnd,
    previous_day.revenue_vnd AS previous_calendar_day_revenue_vnd
FROM daily_revenue AS current_day
LEFT JOIN daily_revenue AS previous_day
    ON previous_day.store_id = current_day.store_id
   AND previous_day.business_date =
       current_day.business_date - INTERVAL '1 day'
ORDER BY current_day.store_id, current_day.business_date;
```

Với S1 ngày 05/01, kết quả ngày trước là `NULL` do không có dòng 04/01. Điều này khác với giá trị 200 từ `LAG` ở phần trước.

Tương tự, `LAG(value, 7)` nghĩa là lùi bảy dòng. Nó chỉ tương đương bảy ngày khi dữ liệu có đúng một dòng cho mỗi ngày liên tiếp trong mỗi nhóm và phạm vi cần thiết đã có đủ. So tháng trước hoặc cùng kỳ năm trước cũng cần quy tắc lịch rõ ràng, không suy ra từ một offset dòng.

## 8. Ba dòng gần nhất khác ba ngày gần nhất

### 8.1. `ROWS`: số dòng theo vị trí

```sql
SELECT
    store_id,
    business_date,
    revenue_vnd,
    AVG(revenue_vnd) OVER (
        PARTITION BY store_id
        ORDER BY business_date
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS avg_last_3_observations_vnd
FROM daily_revenue
ORDER BY store_id, business_date;
```

S1 ngày 05/01 dùng ba dòng 02/01, 03/01 và 05/01: `(200 + 200 + 50) / 3 = 150`.

Đầu partition có ít hơn ba dòng. `AVG` tính trên số giá trị không `NULL` hiện có, không tự chia cho 3. Nếu yêu cầu chỉ công bố khi đủ ba quan sát, có thể tính thêm `COUNT(revenue_vnd)` trên cùng frame rồi đặt điều kiện.

### 8.2. `RANGE`: khoảng theo giá trị sắp xếp

Với cú pháp interval trong PostgreSQL:

```sql
SELECT
    store_id,
    business_date,
    revenue_vnd,
    AVG(revenue_vnd) OVER (
        PARTITION BY store_id
        ORDER BY business_date
        RANGE BETWEEN INTERVAL '2 days' PRECEDING AND CURRENT ROW
    ) AS avg_observed_days_in_3_day_range_vnd
FROM daily_revenue
ORDER BY store_id, business_date;
```

Với grain một ngày/cửa hàng, frame tại 05/01 bao phủ từ 03/01 đến 05/01. Nó chứa hai dòng: 03/01 là 200 và 05/01 là 50, nên trung bình bằng **125**.

Cửa sổ ba ngày không tự tạo dòng 04/01 và không tự coi doanh thu ngày đó là 0. Tên cột nêu rõ đây là trung bình các ngày đã quan sát trong khoảng ba ngày.

Cú pháp `RANGE` có offset ngày phụ thuộc engine và kiểu sắp xếp; nhiều engine đặt giới hạn số biểu thức `ORDER BY` trong dạng frame này. Cần kiểm tra khả năng tương ứng thay vì thay `ROWS` bằng `RANGE` một cách máy móc.

### 8.3. Lịch đầy đủ chỉ được điền 0 khi có căn cứ

Giả sử sau đối soát, **đã xác nhận S1 ngày 04/01 thật sự không có doanh thu**, và tất cả ô thiếu trong phạm vi hai cửa hàng/sáu ngày của bài đều được phép biểu diễn bằng 0. Khi đó có thể tạo lưới ngày trước khi tính:

```sql
WITH calendar(business_date) AS (
    VALUES
        (DATE '2026-01-01'),
        (DATE '2026-01-02'),
        (DATE '2026-01-03'),
        (DATE '2026-01-04'),
        (DATE '2026-01-05'),
        (DATE '2026-01-06')
),
store_scope(store_id) AS (
    VALUES ('S1'), ('S2')
),
complete_daily AS (
    SELECT
        s.store_id,
        c.business_date,
        COALESCE(d.revenue_vnd, 0) AS revenue_vnd
    FROM store_scope AS s
    CROSS JOIN calendar AS c
    LEFT JOIN daily_revenue AS d
        ON d.store_id = s.store_id
       AND d.business_date = c.business_date
)
SELECT
    store_id,
    business_date,
    revenue_vnd,
    AVG(revenue_vnd) OVER (
        PARTITION BY store_id
        ORDER BY business_date
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS avg_last_3_calendar_days_vnd
FROM complete_daily
ORDER BY store_id, business_date;
```

Trong dữ liệu vận hành, lịch có thể lấy từ bảng ngày nghiệp vụ và danh sách cửa hàng hiệu lực. Không dùng `COALESCE` để biến dữ liệu chưa đến hoặc chưa biết thành doanh thu 0.

So sánh riêng S1, làm tròn hai chữ số khi trình bày:

| Ngày | Ba quan sát gần nhất | Các quan sát trong khoảng ba ngày | Ba ngày có lịch đầy đủ, thiếu đã được xác nhận bằng 0 |
|---|---:|---:|---:|
| 05/01 | 150,00 | 125,00 | 83,33 |
| 06/01 | 133,33 | 100,00 | 66,67 |

Ba kết quả đều đúng với ba câu hỏi khác nhau. Tên chỉ tiêu và hợp đồng phải chỉ rõ câu hỏi cần trả lời.

## 9. Hiểu peer và tránh frame mặc định ngoài ý muốn

Các dòng bằng nhau theo toàn bộ biểu thức `ORDER BY` của cửa sổ thường được gọi là **peer**. Với nhiều hàm tổng hợp khi có `ORDER BY`, PostgreSQL dùng frame mặc định có hành vi theo `RANGE` đến nhóm peer của dòng hiện tại. Không nên dựa vào mặc định khi ý nghĩa frame quan trọng.

Ví dụ có hai giao dịch cùng timestamp:

```sql
WITH transactions(event_id, event_time, amount_vnd) AS (
    VALUES
        ('e1', TIMESTAMP '2026-01-01 09:00:00', 10),
        ('e2', TIMESTAMP '2026-01-01 09:00:00', 20),
        ('e3', TIMESTAMP '2026-01-01 09:01:00',  5)
)
SELECT
    event_id,
    event_time,
    amount_vnd,
    SUM(amount_vnd) OVER (
        ORDER BY event_time
    ) AS default_frame_sum,
    SUM(amount_vnd) OVER (
        ORDER BY event_time, event_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS sum_by_event
FROM transactions
ORDER BY event_time, event_id;
```

| Sự kiện | default_frame_sum | sum_by_event |
|---|---:|---:|
| e1 | 30 | 10 |
| e2 | 30 | 30 |
| e3 | 35 | 35 |

Hai dòng cùng 09:00 thuộc cùng nhóm peer trong cửa sổ thứ nhất. Cửa sổ thứ hai thể hiện rõ lũy kế từng sự kiện theo thứ tự ổn định được chọn.

Nếu nghiệp vụ cần tổng đến hết timestamp, kết quả 30 cho cả e1 và e2 có thể phù hợp. Nếu cần trình tự thực tế giữa hai sự kiện cùng timestamp, một mã sự kiện chỉ giúp thứ tự xác định, chưa chắc phản ánh thứ tự nghiệp vụ. Khi đó cần thông tin thứ tự đáng tin cậy từ nguồn.

### 9.1. `LAST_VALUE` không mặc định là giá trị cuối partition

```sql
SELECT
    store_id,
    business_date,
    revenue_vnd,
    LAST_VALUE(revenue_vnd) OVER (
        PARTITION BY store_id
        ORDER BY business_date
        ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
    ) AS last_observed_revenue_vnd
FROM daily_revenue
ORDER BY store_id, business_date;
```

Với S1, mọi dòng nhận 150 vì đó là giá trị tại ngày cuối trong partition dữ liệu đã chọn. Nếu frame kết thúc ở dòng hiện tại, `LAST_VALUE` chỉ nhìn đến cuối frame đó và có thể trả giá trị dòng hiện tại.

`FIRST_VALUE` và `LAST_VALUE` lấy giá trị theo thứ tự và frame, không tự bỏ qua `NULL` theo mong muốn. Cần kiểm tra hành vi và tính năng của engine nếu yêu cầu là “giá trị không thiếu đầu tiên/cuối cùng”.

Frame nhìn đến `UNBOUNDED FOLLOWING` còn có ý nghĩa sử dụng thông tin tương lai so với dòng quá khứ. Nó phù hợp cho một số phân tích mô tả, nhưng không được dùng tùy ý làm đặc trưng tại thời điểm dự đoán.

## 10. Dùng window function để xây lịch sử trạng thái

### 10.1. Hợp đồng dữ liệu phiên bản

Bảng thực hành sau đã được kiểm tra: mỗi cặp `(order_id, source_version)` có đúng một nội dung hợp lệ; phiên bản tăng theo thứ tự thay đổi của từng đơn. Trong dữ liệu của phần này, `event_time` cũng tăng nghiêm ngặt theo phiên bản; không có hiệu chỉnh quay về quá khứ.

`available_at` là thời điểm phiên bản thực sự khả dụng tại lớp dữ liệu đang xét, không chỉ thời điểm nguồn phát sinh hoặc lúc tệp bắt đầu được đọc.

```sql
CREATE TABLE order_status_history (
    order_id VARCHAR(10) NOT NULL,
    source_version INTEGER NOT NULL,
    event_time TIMESTAMP NOT NULL,
    available_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL,
    PRIMARY KEY (order_id, source_version)
);

INSERT INTO order_status_history
    (order_id, source_version, event_time, available_at, status)
VALUES
    ('O101', 1,
     TIMESTAMP '2026-01-10 09:00:00',
     TIMESTAMP '2026-01-10 09:30:00', 'PENDING'),
    ('O101', 2,
     TIMESTAMP '2026-01-10 09:10:00',
     TIMESTAMP '2026-01-10 09:11:00', 'PAID'),
    ('O101', 3,
     TIMESTAMP '2026-01-10 09:20:00',
     TIMESTAMP '2026-01-10 09:21:00', 'SHIPPED'),
    ('O102', 1,
     TIMESTAMP '2026-01-10 09:05:00',
     TIMESTAMP '2026-01-10 09:06:00', 'PENDING'),
    ('O102', 2,
     TIMESTAMP '2026-01-10 09:15:00',
     TIMESTAMP '2026-01-10 09:16:00', 'CANCELLED');
```

O101 phiên bản 1 đến sau phiên bản 3. Đây là tình huống cho thấy thời điểm dữ liệu khả dụng không thay thế thứ tự nguồn.

### 10.2. Trạng thái mới nhất theo nguồn

```sql
WITH ranked AS (
    SELECT
        order_id,
        source_version,
        event_time,
        available_at,
        status,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY source_version DESC
        ) AS version_rank
    FROM order_status_history
)
SELECT
    order_id,
    source_version,
    status
FROM ranked
WHERE version_rank = 1
ORDER BY order_id;
```

Kết quả là O101 phiên bản 3 `SHIPPED` và O102 phiên bản 2 `CANCELLED`. Nếu chọn theo `available_at DESC`, O101 có thể bị quay về `PENDING` vì phiên bản 1 được nhận muộn.

`ROW_NUMBER` chỉ chọn theo quy tắc đã đưa vào. Nó không chứng minh `source_version` đáng tin hoặc tự giải quyết hai nội dung xung đột cùng phiên bản. Những điều kiện này phải được bảo vệ trước đó.

### 10.3. Dùng `LEAD` tạo khoảng hiệu lực

```sql
WITH intervals AS (
    SELECT
        order_id,
        source_version,
        status,
        event_time AS valid_from,
        LEAD(event_time) OVER (
            PARTITION BY order_id
            ORDER BY source_version
        ) AS valid_to
    FROM order_status_history
)
SELECT
    order_id,
    source_version,
    status,
    valid_from,
    valid_to
FROM intervals
ORDER BY order_id, source_version;
```

Với O101:

| Trạng thái | valid_from | valid_to |
|---|---|---|
| PENDING | 09:00 | 09:10 |
| PAID | 09:10 | 09:20 |
| SHIPPED | 09:20 | NULL |

Dùng khoảng nửa mở **[valid_from, valid_to)**: bao gồm đầu, không bao gồm cuối. Tại đúng 09:10, trạng thái là `PAID`, không đồng thời là `PENDING`.

Để tìm trạng thái theo lịch sử nghiệp vụ tại một mốc:

```sql
WITH intervals AS (
    SELECT
        order_id,
        status,
        event_time AS valid_from,
        LEAD(event_time) OVER (
            PARTITION BY order_id
            ORDER BY source_version
        ) AS valid_to
    FROM order_status_history
)
SELECT
    order_id,
    status
FROM intervals
WHERE valid_from <= TIMESTAMP '2026-01-10 09:12:00'
  AND (
      valid_to > TIMESTAMP '2026-01-10 09:12:00'
      OR valid_to IS NULL
  )
ORDER BY order_id;
```

Kết quả O101 là `PAID`, O102 là `PENDING`. Phải tạo khoảng trên phạm vi lịch sử đủ cần thiết trước khi lọc. Nếu xóa các phiên bản sau mốc quá sớm, `LEAD` có thể mất mốc kết thúc.

Bài này giả định phiên bản và thời gian hiệu lực tương thích. Với timestamp trùng, sửa hồi tố, trạng thái bị rút lại hoặc lịch sử hai trục thời gian, cần mô hình và quy tắc bổ sung; chỉ thêm `LEAD` không tự giải quyết chúng.

### 10.4. “Đã xảy ra” khác “lúc đó hệ thống đã biết”

Truy vấn lịch sử đầy đủ có thể dùng những phiên bản chỉ đến sau thời điểm đang phân tích. Nếu mục tiêu là tái dựng thông tin có thể dùng lúc 09:08, cần xét `available_at`:

```sql
WITH known_versions AS (
    SELECT
        order_id,
        source_version,
        status,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY source_version DESC
        ) AS version_rank
    FROM order_status_history
    WHERE event_time <= TIMESTAMP '2026-01-10 09:08:00'
      AND available_at <= TIMESTAMP '2026-01-10 09:08:00'
)
SELECT
    order_id,
    source_version,
    status
FROM known_versions
WHERE version_rank = 1
ORDER BY order_id;
```

Ở 09:08, O102 phiên bản 1 đã khả dụng; chưa có phiên bản O101 đủ điều kiện vì phiên bản 1 chỉ khả dụng lúc 09:30 và các phiên bản sau còn chưa xảy ra. Truy vấn không tự tạo dòng O101 với một trạng thái được đoán.

Đây là một yêu cầu quan trọng khi dựng đặc trưng hoặc đánh giá quyết định quá khứ. Chỉ lọc `event_time` có thể đưa thông tin đến muộn vào dữ liệu huấn luyện và gây rò rỉ so với điều kiện phục vụ thực tế.

## 11. Bộ lọc đặt trước hay sau cửa sổ?

Trong cách hiểu logic cần cho bài này, `WHERE` của truy vấn chọn tập dòng trước khi các window function trong cùng mức truy vấn được tính. Khi có `GROUP BY`, cửa sổ có thể hoạt động trên các dòng đã được nhóm; cần xác định grain tại đúng mức đó.

Ví dụ muốn hiển thị S1 từ 05/01 nhưng vẫn so với quan sát trước đó:

```sql
WITH with_history AS (
    SELECT
        store_id,
        business_date,
        revenue_vnd,
        LAG(revenue_vnd) OVER (
            PARTITION BY store_id
            ORDER BY business_date
        ) AS previous_observed_revenue_vnd
    FROM daily_revenue
)
SELECT
    store_id,
    business_date,
    revenue_vnd,
    previous_observed_revenue_vnd
FROM with_history
WHERE store_id = 'S1'
  AND business_date >= DATE '2026-01-05'
ORDER BY business_date;
```

Ngày 05/01 vẫn có giá trị trước là 200 của ngày 03/01. Nếu đặt điều kiện ngày vào bên trong CTE trước khi tính `LAG`, dòng 05/01 trở thành dòng đầu và giá trị trước là `NULL`.

Lọc `store_id = 'S1'` trước cửa sổ trong ví dụ này không làm thay đổi kết quả partition của S1, vì các cửa hàng tính độc lập. Lọc ngày lại cắt lịch sử bên trong cùng partition. Cần phân biệt hai loại điều kiện khi tối ưu.

Với cửa sổ có phạm vi hữu hạn, có thể chỉ đọc phần lịch sử đệm đủ cần thiết rồi lọc phạm vi hiển thị ở ngoài. Phải tính đúng phần đệm theo ngày hay theo số dòng và xét dữ liệu thưa, thay vì áp dụng một số ngày tùy ý.

## 12. Đưa window function vào pipeline tăng dần

### 12.1. Phạm vi đầu vào mới không bằng phạm vi đầu ra bị ảnh hưởng

Một thay đổi mới của ngày cũ có thể tác động đến nhiều kết quả:

| Phép tính | Ảnh hưởng điển hình khi sửa một giá trị quá khứ |
|---|---|
| Tổng theo ngày đã có grain | Ngày hoặc nhóm tương ứng, cùng những thay đổi grain liên quan |
| Trung bình trượt ba ngày trên lịch đầy đủ | Ngày sửa và tối đa hai ngày kế tiếp trong hợp đồng cửa sổ đó |
| Tổng lũy kế | Các dòng từ điểm sửa trở về sau trong partition |
| Xếp hạng toàn kỳ | Nhiều hoặc toàn bộ thứ hạng trong partition của kỳ |
| Trạng thái hiện tại | Phụ thuộc phiên bản mới có thật sự thay thế phiên bản hiện tại không |
| Khoảng hiệu lực bằng `LEAD` | Có thể đổi mốc của phiên bản mới và phiên bản liền trước |

Đây là mô tả theo các hợp đồng đơn giản của bài. Thêm hoặc xóa dòng có thể làm thay đổi hàng xóm và số dòng trong frame; phải phân tích riêng theo khóa và thứ tự.

### 12.2. Mô hình dbt incremental cần bối cảnh lịch sử

Nếu mô hình chỉ đọc dữ liệu có thời điểm tiếp nhận lớn hơn mốc lần chạy trước rồi tính `LAG`, dòng đầu của lô mới không nhìn thấy dòng cuối lô cũ. Tổng lũy kế cũng có thể bị tính lại từ 0.

Cần thiết kế phần đầu vào để có bối cảnh cần thiết, xác định partition đầu ra phải xây lại và ghi đích đúng khóa/phạm vi. Có thể tái tính các nhóm bị ảnh hưởng hoặc dùng trạng thái trung gian có hợp đồng rõ ràng. Không có một điều kiện `WHERE updated_at > ...` đúng cho mọi window function.

### 12.3. Spark cũng cần cùng ngữ nghĩa

Khi viết cửa sổ trong Spark, vẫn phải xác định partition logic, thứ tự, frame, kiểu và grain như SQL. Đổi API không sửa được việc thiếu ngày, xung đột phiên bản hoặc dùng sai thời điểm khả dụng.

Thử trên bộ dữ liệu nhỏ có kết quả đối chiếu trước, sau đó mới đo trên dữ liệu lớn. Với xử lý luồng, khả năng hỗ trợ và giới hạn của các loại cửa sổ phụ thuộc công cụ/chế độ thực thi; không mặc định mọi cửa sổ phân tích trên bảng hữu hạn đều chuyển nguyên sang luồng vô hạn.

## 13. Hiệu năng và kiểm tra chất lượng

Window function thường cần nhóm và sắp xếp dữ liệu. Chi phí phụ thuộc số dòng, độ rộng dòng, độ lệch nhóm, số cách sắp xếp khác nhau và kế hoạch thực thi.

Các hướng xem xét:

- Tổng hợp về grain phù hợp trước cửa sổ nếu mục tiêu là theo ngày, thay vì mang mọi dòng giao dịch không cần thiết.
- Chỉ giữ các cột cần dùng và phạm vi dữ liệu đủ cho ý nghĩa phép tính.
- Kiểm tra partition quá lớn hoặc khóa lệch trong xử lý phân tán.
- Xem kế hoạch để biết chi phí sort, shuffle, spill và khả năng tái dùng sắp xếp.
- Đánh giá chỉ mục, tổ chức dữ liệu hoặc thống kê theo engine; không giả định một chỉ mục luôn loại bỏ mọi sort.
- Dùng thứ tự tổng xác định khi cần chọn một dòng, đồng thời không phá đồng hạng của chỉ tiêu.

Bộ kiểm tra nên có dữ liệu bằng nhau, ngày thiếu, giá trị 0, dòng đầu/cuối nhóm, phiên bản cũ đến muộn và bộ lọc cắt qua ranh giới kỳ.

Đối với lịch sử hiệu lực, kiểm tra `valid_to > valid_from` theo hợp đồng không cho phép khoảng rỗng; kiểm tra không chồng lấn và không có nhiều trạng thái hiện tại ngoài ý muốn. Với nguồn cho phép timestamp trùng, cần chốt quy tắc trước khi áp dụng kiểm tra đó.

Quy trình DataOps nên lưu phiên bản SQL, hợp đồng thời gian và bằng chứng đối soát. Một lần tối ưu nhanh hơn vẫn phải cho kết quả tương đương trên các ca quan trọng.

## 14. Bài tập tự kiểm tra

### Bài 1: Chọn hàm xếp hạng

Dùng dữ liệu S1. Nhu cầu A là chọn đúng hai ngày, khi bằng doanh thu thì ưu tiên ngày sớm hơn. Nhu cầu B là chọn mọi ngày thuộc hai mức doanh thu cao nhất.

Hãy chọn hàm và điều kiện cho từng nhu cầu. Mỗi kết quả có bao nhiêu dòng? Vì sao không dùng cùng một quy tắc đồng hạng cho cả hai?

### Bài 2: Giải thích cửa sổ ba ngày

Vẫn dùng S1, trước khi xác nhận ngày 04/01 là doanh thu 0. Tại 05/01, trung bình ba quan sát gần nhất là bao nhiêu? Trung bình các quan sát trong khoảng từ 03/01 đến 05/01 là bao nhiêu?

Có được tự điền 0 để tạo trung bình ba ngày lịch không? Cần căn cứ gì để làm vậy?

### Bài 3: Phát hiện bộ lọc sai vị trí

Một truy vấn tính `LAG` sau khi đã lọc chỉ còn từ ngày 05/01. Kết quả dòng 05/01 có kỳ trước là `NULL`, trong khi người dùng muốn so với quan sát 03/01.

Hãy mô tả cách sửa bằng CTE và nêu phần lịch sử cần đọc. Vì sao lọc cửa hàng và lọc ngày không luôn có cùng ảnh hưởng?

### Bài 4: Chọn trạng thái mới nhất

Dùng O101 trong bảng lịch sử. Nếu chọn dòng có `available_at` lớn nhất, trạng thái là gì? Nếu chọn phiên bản nguồn lớn nhất, trạng thái là gì? Điều kiện nào của dữ liệu giúp cách thứ hai có ý nghĩa?

### Bài 5: Tái hiện thông tin quá khứ

Tại 09:08 ngày 10/01/2026, có thể dùng trạng thái `PENDING` của O101 để tái dựng đầu vào mà hệ thống thực sự đã có lúc đó không? Phân biệt câu trả lời theo lịch sử nghiệp vụ đầy đủ và theo thời điểm khả dụng.

### Bài 6: Sửa dữ liệu quá khứ

Tổng lũy kế S1 đã được công bố. Sau đó doanh thu 02/01 được sửa từ 200 thành 220, các dòng khác giữ nguyên.

Những giá trị lũy kế nào đổi? Vì sao chỉ cập nhật riêng dòng 02/01 ở bảng kết quả cửa sổ là chưa đủ?

## 15. Gợi ý tự đối chiếu

**Bài 1:** A dùng `ROW_NUMBER` theo doanh thu giảm dần và ngày tăng dần, lấy số không quá 2: trả 02/01 và 03/01. B dùng `DENSE_RANK` theo doanh thu giảm dần, lấy hạng không quá 2: trả hai ngày 200 và ngày 06/01 là 150, tổng ba dòng. Tiêu chí phụ của A phục vụ chọn đúng số dòng; đưa tiêu chí phụ đó vào hạng của B sẽ thay đổi đồng hạng.

**Bài 2:** Ba quan sát là 02/01, 03/01 và 05/01, trung bình 150. Trong khoảng ba ngày lịch có hai quan sát 03/01 và 05/01, trung bình 125. Chưa được coi ngày thiếu là 0 nếu chưa phân biệt không phát sinh với chưa có dữ liệu. Khi đã xác nhận và điền 0 theo hợp đồng, trung bình ba ngày lịch tại 05/01 mới là khoảng 83,33.

**Bài 3:** Tính `LAG` trên lịch sử có chứa quan sát trước 05/01, rồi lọc ngày hiển thị ở mức ngoài. Trong bộ mẫu, cần có 03/01 cho kết quả dòng 05/01. Lọc cửa hàng S1 không cắt các dòng bên trong partition S1; lọc ngày có thể cắt chính lịch sử mà cửa sổ cần.

**Bài 4:** Lớn nhất theo `available_at` là phiên bản 1 `PENDING` lúc 09:30; lớn nhất theo `source_version` là phiên bản 3 `SHIPPED`. Cách thứ hai dựa trên hợp đồng phiên bản tăng đáng tin cho từng đơn và không có xung đột cùng khóa phiên bản. Nếu hợp đồng đó không có, không được tự coi một trường số là thứ tự nguồn.

**Bài 5:** Theo lịch sử nghiệp vụ đầy đủ, phiên bản 1 có hiệu lực từ 09:00 nên trạng thái nghiệp vụ tại 09:08 là `PENDING` trong mô hình của bài. Theo thông tin thật sự khả dụng ở lớp dữ liệu, phiên bản này đến 09:30 mới có nên không được dùng làm đầu vào đã biết tại 09:08. Đây là hai câu hỏi khác nhau, cần hai điều kiện thời gian khác nhau.

**Bài 6:** Tổng mới theo các ngày S1 là 100, 320, 520, 570, 720. Từ 02/01 trở đi đều tăng 20. Dòng mới chỉ khác tại một ngày nguồn nhưng ảnh hưởng tích lũy lan tới các ngày sau, nên phải cập nhật đúng phạm vi đầu ra bị ảnh hưởng trong partition.

## 16. Ghi nhớ

Window function kết hợp partition, thứ tự và frame để gắn kết quả tính toán vào từng dòng. Chọn hàm đúng mới là một phần; grain, đồng hạng, ngày thiếu, bộ lọc và thời điểm dữ liệu khả dụng quyết định ý nghĩa thực tế.

Khi đưa SQL vào warehouse, lakehouse, dbt hoặc Spark, hãy kiểm chứng trên dữ liệu nhỏ có trường hợp biên, quản lý lịch sử cần thiết và phân tích phạm vi ảnh hưởng của thay đổi muộn. Một cửa sổ được thiết kế rõ giúp xếp hạng, so sánh thời gian và dựng lịch sử có thể giải thích và vận hành an toàn.