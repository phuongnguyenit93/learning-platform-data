# Hàm cửa sổ và tính toán theo nhóm vẫn giữ từng hàng

Trong SQL, `GROUP BY` thường gom nhiều hàng thành một hàng kết quả cho mỗi nhóm. Điều này hữu ích khi cần tổng doanh thu theo tháng hoặc số đơn theo khách hàng, nhưng có một hạn chế: các hàng chi tiết ban đầu không còn xuất hiện riêng trong kết quả tổng hợp.

**Hàm cửa sổ** (*window function*) giải quyết một nhu cầu khác. Nó tính toán trên một tập hàng có liên quan đến hàng hiện tại, nhưng vẫn trả kết quả gắn với từng hàng đi qua bước tính cửa sổ. Nhờ đó, ta có thể hiển thị từng giao dịch cùng tổng theo khách hàng, xếp hạng từng sản phẩm trong danh mục, tính tổng lũy kế theo ngày hoặc so sánh mỗi đơn hàng với đơn trước đó.

Đây là một đặc điểm quan trọng của SQL khai báo: người viết mô tả cách chia nhóm, thứ tự và phạm vi hàng cần xét; hệ quản trị lựa chọn cách thực thi phù hợp. Để dùng đúng hàm cửa sổ, cần hiểu ba khái niệm `PARTITION BY`, `ORDER BY` và *window frame*, đồng thời phân biệt chúng với `GROUP BY` và thứ tự hiển thị cuối cùng.

## 1. Khác biệt giữa GROUP BY và hàm cửa sổ

Giả sử bảng `sales` có dữ liệu:

| sale_id | customer_id | sale_date | amount |
|---|---|---|---:|
| S01 | C01 | 2026-04-01 | 100 |
| S02 | C01 | 2026-04-03 | 150 |
| S03 | C01 | 2026-04-05 | 80 |
| S04 | C02 | 2026-04-02 | 200 |
| S05 | C02 | 2026-04-05 | 50 |

Nếu cần tổng doanh thu theo khách hàng, ta dùng `GROUP BY`:

```sql
SELECT
    customer_id,
    SUM(amount) AS customer_total
FROM sales
GROUP BY customer_id;
```

Kết quả có hai hàng: một hàng cho `C01` với tổng 330, và một hàng cho `C02` với tổng 250. Các mã giao dịch và ngày giao dịch riêng lẻ không còn trong kết quả tổng hợp.

Nếu muốn giữ từng giao dịch và bổ sung tổng của khách hàng trên mỗi hàng, dùng hàm cửa sổ:

```sql
SELECT
    sale_id,
    customer_id,
    sale_date,
    amount,
    SUM(amount) OVER (
        PARTITION BY customer_id
    ) AS customer_total
FROM sales;
```

Kết quả vẫn có năm hàng. Mỗi giao dịch được giữ lại, còn `customer_total` lặp lại trên các hàng thuộc cùng khách hàng. Trong ví dụ này, ba hàng của `C01` đều có tổng 330; hai hàng của `C02` đều có tổng 250.

| Đặc điểm | `GROUP BY` | Hàm cửa sổ |
|---|---|---|
| Vai trò | Gom hàng thành nhóm kết quả | Tính trên các hàng liên quan và gắn kết quả vào từng hàng |
| Số hàng đầu ra | Thường một hàng cho mỗi nhóm | Bằng số hàng đi vào bước tính cửa sổ |
| Giữ chi tiết từng hàng | Không, trừ khi thuộc tính được nhóm hoặc tổng hợp | Có |
| Có thể tính tổng, trung bình, đếm | Có | Có, bằng aggregate window functions |
| Có thể xếp hạng và so sánh hàng trước/sau | Không trực tiếp | Có |

Số hàng của truy vấn có hàm cửa sổ không nhất thiết bằng số hàng trong bảng gốc. `WHERE`, join, `GROUP BY` hoặc `HAVING` có thể đã lọc, nhân bản hoặc gom hàng trước khi hàm cửa sổ được áp dụng. Quy tắc là hàm cửa sổ giữ các hàng đầu vào tại giai đoạn cửa sổ, không khôi phục những hàng đã bị loại trước đó.

## 2. Cú pháp OVER và ba thành phần chính

Một hàm cửa sổ thường có dạng:

```sql
function_name(arguments) OVER (
    PARTITION BY partition_expression
    ORDER BY sort_expression
    frame_clause
)
```

Ba thành phần có ý nghĩa khác nhau:

- `PARTITION BY` chia các hàng thành những phân vùng độc lập. Hàm được tính riêng trong mỗi phân vùng.
- `ORDER BY` xác định thứ tự logic của các hàng trong phân vùng. Thứ tự này quan trọng với xếp hạng, giá trị trước/sau và phép tính lũy kế.
- *Window frame* xác định phần hàng thuộc cửa sổ của hàng hiện tại đối với những hàm có sử dụng frame.

Các thành phần không bắt buộc đều phải xuất hiện. Không có `PARTITION BY` nghĩa là toàn bộ tập hàng đầu vào thuộc một phân vùng. Không có `ORDER BY` nghĩa là không xác định thứ tự bên trong phân vùng; điều này phù hợp với tổng theo toàn phân vùng, nhưng không phù hợp nếu muốn tính lũy kế hoặc lấy hàng trước/sau.

## 3. PARTITION BY: chia các hàng thành phân vùng

`PARTITION BY` chia dữ liệu thành các nhóm logic để hàm cửa sổ tính riêng trên từng nhóm. Nó không gom các hàng thành một hàng như `GROUP BY`.

Ví dụ, tính tổng và trung bình giao dịch theo khách hàng:

```sql
SELECT
    sale_id,
    customer_id,
    amount,
    SUM(amount) OVER (
        PARTITION BY customer_id
    ) AS customer_total,
    AVG(amount) OVER (
        PARTITION BY customer_id
    ) AS customer_average
FROM sales;
```

Các hàng của `C01` tạo thành một phân vùng; các hàng của `C02` tạo thành phân vùng khác. Mỗi hàng trong phân vùng nhận cùng tổng và trung bình của phân vùng đó.

Có thể chia theo nhiều thuộc tính:

```sql
SUM(amount) OVER (
    PARTITION BY region, customer_id
)
```

Khi đó, mỗi cặp `(region, customer_id)` là một phân vùng riêng. Giá trị `NULL` trong các thuộc tính phân vùng được xử lý theo quy tắc của hệ quản trị; trong các hệ SQL thông dụng, những hàng có cùng giá trị phân vùng `NULL` thường thuộc cùng một phân vùng.

Nếu bỏ `PARTITION BY`, toàn bộ hàng đầu vào được xử lý như một phân vùng:

```sql
SELECT
    sale_id,
    amount,
    SUM(amount) OVER () AS all_sales_total
FROM sales;
```

Mỗi hàng được bổ sung tổng của toàn bộ tập hàng đầu vào.

## 4. ORDER BY: thứ tự logic bên trong cửa sổ

Trong hàm cửa sổ, `ORDER BY` xác định thứ tự để tính toán, ví dụ từ ngày cũ đến ngày mới:

```sql
SELECT
    sale_id,
    customer_id,
    sale_date,
    amount,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY sale_date, sale_id
    ) AS sale_sequence
FROM sales;
```

Mỗi khách hàng có một dãy số thứ tự giao dịch. `sale_id` được thêm làm tiêu chí phụ để phân định các giao dịch cùng ngày. Nếu chỉ sắp theo `sale_date` và có nhiều hàng cùng ngày, thứ tự tương đối của những hàng đó có thể không ổn định.

**Thứ tự trong `OVER` không tự sắp xếp kết quả cuối cùng.** Nếu muốn các hàng hiển thị theo ngày, cần `ORDER BY` ở cấp truy vấn:

```sql
SELECT
    sale_id,
    customer_id,
    sale_date,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY sale_date, sale_id
    ) AS sale_sequence
FROM sales
ORDER BY customer_id, sale_date, sale_id;
```

Hai mệnh đề `ORDER BY` có nhiệm vụ riêng. Một cái định nghĩa thứ tự dùng để tính hàm cửa sổ; cái còn lại định nghĩa thứ tự hàng được trả về cho người gọi.

## 5. Window frame: xác định những hàng được tính cùng hàng hiện tại

Với nhiều hàm cửa sổ, `PARTITION BY` và `ORDER BY` vẫn chưa đủ. Window frame xác định phạm vi hàng trong phân vùng mà hàm sẽ xét tại vị trí hiện tại.

### 5.1. Frame theo ROWS

`ROWS` xác định phạm vi bằng số hàng trước hoặc sau hàng hiện tại theo thứ tự cửa sổ:

```sql
SUM(amount) OVER (
    PARTITION BY customer_id
    ORDER BY sale_date, sale_id
    ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
) AS rolling_3_sales
```

Frame này gồm tối đa ba hàng: hàng hiện tại và hai hàng đứng trước. Với khách hàng `C01`, tổng tại giao dịch thứ ba là tổng của cả ba giao dịch đầu; nếu có giao dịch thứ tư, tổng chỉ gồm giao dịch thứ hai đến thứ tư.

`ROWS BETWEEN 6 PRECEDING AND CURRENT ROW` có nghĩa là tối đa bảy hàng, không phải bảy ngày. Nếu một ngày có nhiều giao dịch hoặc có ngày không phát sinh giao dịch, phạm vi theo số hàng khác với phạm vi theo thời gian.

### 5.2. Frame theo RANGE

`RANGE` xác định frame dựa trên giá trị của biểu thức sắp xếp và nhóm các hàng có cùng giá trị sắp xếp (*peers*) theo quy tắc của hệ quản trị. Với frame dùng `CURRENT ROW`, các hàng ngang hàng có thể cùng được đưa vào frame.

Ví dụ khái quát:

```sql
SUM(amount) OVER (
    PARTITION BY customer_id
    ORDER BY sale_date
    RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
) AS cumulative_by_date
```

Các giao dịch cùng ngày có thể nhận cùng tổng lũy kế đến ngày đó, vì `RANGE` xét giá trị `sale_date` và nhóm các hàng ngang hàng. Điều này khác với `ROWS`, vốn đi theo từng vị trí hàng. Cú pháp frame theo khoảng giá trị có offset, như khoảng ngày hoặc số, có thể khác đáng kể giữa các hệ quản trị; cần kiểm tra tài liệu của dialect đang dùng.

### 5.3. Frame theo GROUPS

`GROUPS` tính phạm vi theo số nhóm peer đứng trước hoặc sau, thay vì theo số hàng hoặc khoảng giá trị. Ví dụ, `GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW` lấy nhóm giá trị sắp xếp hiện tại và nhóm peer ngay trước đó.

`GROUPS` hữu ích khi nhiều hàng cùng một giá trị sắp xếp và nghiệp vụ muốn xem chúng như một đơn vị. Không phải mọi hệ quản trị đều hỗ trợ cú pháp này.

### 5.4. Các mốc frame thường gặp

| Mốc | Ý nghĩa |
|---|---|
| `UNBOUNDED PRECEDING` | Từ đầu phân vùng |
| `n PRECEDING` | Lùi n hàng/nhóm hoặc khoảng giá trị tùy loại frame |
| `CURRENT ROW` | Hàng hiện tại hoặc nhóm peer hiện tại theo loại frame |
| `n FOLLOWING` | Tiến n hàng/nhóm hoặc khoảng giá trị |
| `UNBOUNDED FOLLOWING` | Đến cuối phân vùng |

Một số frame mẫu:

```sql
-- Từ đầu phân vùng đến hàng hiện tại
ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW

-- Hai hàng trước, hàng hiện tại và một hàng sau
ROWS BETWEEN 2 PRECEDING AND 1 FOLLOWING

-- Toàn bộ phân vùng
ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
```

### 5.5. Cẩn thận với frame mặc định

Khi có `ORDER BY` nhưng không ghi frame, nhiều hệ quản trị sử dụng frame mặc định tương đương `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`, dù chi tiết và hỗ trợ có thể khác theo hệ quản trị. Điều này có nghĩa các hàng ngang hàng có thể cùng nhận giá trị lũy kế, thay vì chỉ cộng đến vị trí hàng vật lý hiện tại.

Nếu cần tổng lũy kế theo từng hàng một cách xác định, nên khai báo frame rõ ràng và có thứ tự đủ phân biệt:

```sql
SUM(amount) OVER (
    PARTITION BY customer_id
    ORDER BY sale_date, sale_id
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
) AS running_total
```

Khai báo tường minh giúp tránh phụ thuộc vào frame mặc định và làm rõ ý nghĩa của phép tính.

## 6. Các nhóm hàm cửa sổ thường dùng

Hàm cửa sổ có thể chia thành một số nhóm chính: hàm tổng hợp, hàm xếp hạng, hàm truy cập giá trị ở hàng khác và hàm phân phối thống kê.

### 6.1. Aggregate window functions

Các hàm tổng hợp quen thuộc như `SUM`, `AVG`, `COUNT`, `MIN` và `MAX` có thể dùng với `OVER`:

```sql
SELECT
    sale_id,
    customer_id,
    amount,
    SUM(amount) OVER (
        PARTITION BY customer_id
    ) AS total_by_customer,
    AVG(amount) OVER (
        PARTITION BY customer_id
    ) AS average_by_customer,
    COUNT(*) OVER (
        PARTITION BY customer_id
    ) AS sales_count
FROM sales;
```

Không có `ORDER BY`, các hàm này tính trên toàn bộ phân vùng và lặp kết quả trên từng hàng. Có thêm `ORDER BY` và frame, chúng có thể tạo tổng lũy kế hoặc trung bình trượt.

Ví dụ tổng lũy kế:

```sql
SELECT
    sale_id,
    customer_id,
    sale_date,
    amount,
    SUM(amount) OVER (
        PARTITION BY customer_id
        ORDER BY sale_date, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_total
FROM sales
ORDER BY customer_id, sale_date, sale_id;
```

Ví dụ trung bình trượt ba giao dịch:

```sql
AVG(amount) OVER (
    PARTITION BY customer_id
    ORDER BY sale_date, sale_id
    ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
) AS moving_average_3
```

Ở đầu phân vùng, frame có ít hơn ba hàng nên trung bình được tính trên số hàng thực tế có trong frame. Nếu nghiệp vụ yêu cầu đủ ba giao dịch mới hiển thị kết quả, cần kiểm tra thêm số hàng trong frame hoặc dùng điều kiện phù hợp.

### 6.2. Hàm xếp hạng

Các hàm xếp hạng thường dùng gồm:

- `ROW_NUMBER()`: đánh số liên tục từng hàng, kể cả khi giá trị sắp xếp bằng nhau.
- `RANK()`: các hàng ngang hạng nhận cùng thứ hạng và có khoảng nhảy sau nhóm đồng hạng.
- `DENSE_RANK()`: các hàng ngang hạng nhận cùng thứ hạng, không bỏ số tiếp theo.
- `NTILE(n)`: chia các hàng thành n nhóm có số lượng gần bằng nhau theo thứ tự cửa sổ.

Ví dụ xếp hạng doanh thu giao dịch trong từng khách hàng:

```sql
SELECT
    sale_id,
    customer_id,
    amount,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY amount DESC, sale_id
    ) AS row_no,
    RANK() OVER (
        PARTITION BY customer_id
        ORDER BY amount DESC
    ) AS amount_rank,
    DENSE_RANK() OVER (
        PARTITION BY customer_id
        ORDER BY amount DESC
    ) AS dense_amount_rank
FROM sales;
```

Nếu hai giao dịch có cùng `amount`, `RANK` và `DENSE_RANK` xem chúng là đồng hạng; `ROW_NUMBER` vẫn cấp số riêng. Trong `ROW_NUMBER`, thêm khóa phụ như `sale_id` giúp thứ tự phân định ổn định.

### 6.3. LAG và LEAD

`LAG` lấy giá trị từ hàng đứng trước trong thứ tự cửa sổ; `LEAD` lấy giá trị từ hàng đứng sau. Chúng hữu ích khi so sánh với kỳ trước hoặc kỳ sau mà không cần tự join bảng với chính nó.

```sql
SELECT
    customer_id,
    sale_date,
    amount,
    LAG(amount) OVER (
        PARTITION BY customer_id
        ORDER BY sale_date, sale_id
    ) AS previous_amount,
    LEAD(amount) OVER (
        PARTITION BY customer_id
        ORDER BY sale_date, sale_id
    ) AS next_amount
FROM sales;
```

Hàng đầu tiên trong mỗi phân vùng không có hàng trước nên `LAG` thường trả `NULL` nếu không chỉ định giá trị mặc định. Tương tự, hàng cuối không có hàng sau nên `LEAD` thường trả `NULL`. Cú pháp phổ biến cho phép chỉ định offset và giá trị mặc định, nhưng cần kiểm tra hỗ trợ của hệ quản trị.

Tính mức thay đổi so với giao dịch trước:

```sql
SELECT
    customer_id,
    sale_date,
    amount,
    amount - LAG(amount) OVER (
        PARTITION BY customer_id
        ORDER BY sale_date, sale_id
    ) AS change_from_previous
FROM sales;
```

### 6.4. FIRST_VALUE, LAST_VALUE và NTH_VALUE

Các hàm này lấy giá trị ở vị trí đầu, cuối hoặc vị trí thứ n trong frame:

```sql
SELECT
    customer_id,
    sale_date,
    amount,
    FIRST_VALUE(amount) OVER (
        PARTITION BY customer_id
        ORDER BY sale_date, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
    ) AS first_amount,
    LAST_VALUE(amount) OVER (
        PARTITION BY customer_id
        ORDER BY sale_date, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
    ) AS last_amount
FROM sales;
```

`LAST_VALUE` dễ gây nhầm lẫn. Nếu frame mặc định kết thúc ở hàng hiện tại, giá trị cuối frame có thể chính là giá trị của hàng hiện tại, không phải hàng cuối toàn phân vùng. Muốn lấy giá trị cuối phân vùng, cần khai báo frame đến `UNBOUNDED FOLLOWING` như ví dụ.

### 6.5. Hàm phân phối và tỷ lệ

Một số hàm phân tích phân phối gồm:

- `PERCENT_RANK()`: vị trí tương đối theo thứ hạng, thường nằm từ 0 đến 1.
- `CUME_DIST()`: tỷ lệ hàng có giá trị sắp xếp nhỏ hơn hoặc bằng hàng hiện tại trong phân vùng.
- `NTILE(n)`: phân hàng vào các nhóm gần bằng nhau.

Ví dụ:

```sql
SELECT
    customer_id,
    sale_id,
    amount,
    PERCENT_RANK() OVER (
        PARTITION BY customer_id
        ORDER BY amount
    ) AS relative_rank,
    CUME_DIST() OVER (
        PARTITION BY customer_id
        ORDER BY amount
    ) AS cumulative_distribution
FROM sales;
```

Các hàm này hữu ích cho phân tích phân vị, phân nhóm và so sánh tương đối. Cần hiểu cách xử lý hàng đồng hạng và phân vùng chỉ có một hàng theo định nghĩa của hàm.

## 7. Kết hợp GROUP BY và hàm cửa sổ

Hàm cửa sổ có thể chạy trên kết quả đã được nhóm. Ví dụ, tính tổng doanh thu theo khách hàng rồi xếp hạng các khách hàng:

```sql
SELECT
    customer_id,
    SUM(amount) AS customer_total,
    RANK() OVER (
        ORDER BY SUM(amount) DESC
    ) AS revenue_rank
FROM sales
GROUP BY customer_id;
```

Ở đây, `GROUP BY` tạo một hàng cho mỗi khách hàng trước; hàm `RANK` sau đó xếp hạng các hàng tổng hợp. Hàm cửa sổ không thể khôi phục từng giao dịch đã được gom. Nó giữ từng hàng của tập kết quả sau nhóm.

Một ví dụ khác là tính tỷ trọng doanh thu khách hàng trong tổng doanh thu:

```sql
SELECT
    customer_id,
    SUM(amount) AS customer_total,
    SUM(SUM(amount)) OVER () AS grand_total,
    SUM(amount) * 1.0 / NULLIF(SUM(SUM(amount)) OVER (), 0)
        AS revenue_share
FROM sales
GROUP BY customer_id;
```

Biểu thức `SUM(amount)` là tổng trong từng nhóm khách hàng. Hàm `SUM(...) OVER ()` tiếp tục cộng các tổng nhóm trên toàn bộ tập hàng đã nhóm. `NULLIF` tránh chia cho 0; kiểu số thực hoặc kiểu decimal phù hợp giúp tránh phép chia số nguyên ngoài ý muốn. Cú pháp ép kiểu và kiểu dữ liệu chính xác tùy hệ quản trị.

## 8. Vị trí của hàm cửa sổ trong truy vấn SQL

Trong mô hình xử lý logic phổ biến, `FROM` và `WHERE` xác định hàng đầu vào, `GROUP BY` và `HAVING` có thể gom/lọc nhóm, rồi hàm cửa sổ được tính trên tập hàng còn lại trước khi kết quả cuối được sắp xếp và giới hạn. Đây là mô hình giúp hiểu vì sao không thể dùng hàm cửa sổ trực tiếp trong `WHERE` ở nhiều hệ quản trị.

Ví dụ, không thể viết truy vấn portable như sau:

```sql
-- Không hợp lệ trong nhiều hệ quản trị SQL
SELECT
    sale_id,
    customer_id,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY sale_date, sale_id
    ) AS rn
FROM sales
WHERE rn <= 2;
```

`WHERE` được xử lý trước khi giá trị `rn` được tạo. Hãy đưa phép tính vào CTE hoặc truy vấn con rồi lọc ở lớp ngoài:

```sql
WITH ranked_sales AS (
    SELECT
        sale_id,
        customer_id,
        sale_date,
        amount,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY sale_date, sale_id
        ) AS rn
    FROM sales
)
SELECT sale_id, customer_id, sale_date, amount
FROM ranked_sales
WHERE rn <= 2
ORDER BY customer_id, rn;
```

Truy vấn này lấy hai giao dịch đầu tiên của mỗi khách hàng. Một số hệ quản trị hỗ trợ `QUALIFY` để lọc sau hàm cửa sổ, nhưng `QUALIFY` không có trong mọi dialect. CTE hoặc truy vấn con là cách diễn đạt phổ biến và dễ chuyển đổi hơn.

## 9. Nhiều hàm cửa sổ trong cùng truy vấn

Có thể tính nhiều chỉ số với cùng phân vùng và thứ tự:

```sql
SELECT
    sale_id,
    customer_id,
    sale_date,
    amount,
    ROW_NUMBER() OVER w AS sequence_no,
    SUM(amount) OVER w_rows AS running_total,
    AVG(amount) OVER w_rows AS running_average,
    LAG(amount) OVER w AS previous_amount
FROM sales
WINDOW
    w AS (
        PARTITION BY customer_id
        ORDER BY sale_date, sale_id
    ),
    w_rows AS (
        PARTITION BY customer_id
        ORDER BY sale_date, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    );
```

Mệnh đề `WINDOW` cho phép đặt tên cửa sổ để tái sử dụng. Khả năng hỗ trợ và cú pháp mở rộng cửa sổ có thể khác theo hệ quản trị. Nếu không dùng named window, có thể lặp lại phần `OVER (...)` ở từng hàm.

Các cửa sổ giống nhau tạo cơ hội cho optimizer dùng chung việc sắp xếp hoặc phân vùng. Tuy nhiên, không nên giả định hệ quản trị chắc chắn chỉ sắp xếp một lần; hãy kiểm tra kế hoạch thực thi nếu hiệu năng quan trọng.

## 10. Những lỗi thường gặp và cách tránh

### 10.1. Nhầm PARTITION BY với GROUP BY

`PARTITION BY` chia các hàng để tính toán và vẫn giữ chúng. `GROUP BY` gom các hàng thành kết quả nhóm. Nếu cần chi tiết giao dịch cùng tổng nhóm, dùng hàm cửa sổ; nếu chỉ cần một hàng cho mỗi nhóm, dùng `GROUP BY`.

### 10.2. Nghĩ rằng ORDER BY trong OVER sắp xếp kết quả cuối

Thứ tự trong `OVER` chỉ phục vụ tính hàm. Thêm `ORDER BY` ngoài cùng nếu giao diện hoặc API cần thứ tự đầu ra cụ thể.

### 10.3. Bỏ qua các giá trị bằng nhau

Khi các hàng có cùng khóa sắp xếp, thứ tự tương đối có thể không xác định. Với `ROW_NUMBER`, `LAG`, `LEAD` hoặc phép tính theo `ROWS`, hãy thêm khóa phụ ổn định nếu nghiệp vụ yêu cầu kết quả lặp lại.

### 10.4. Dùng frame mặc định mà không kiểm tra

`RANGE` mặc định có thể gom các hàng ngang hàng vào cùng frame. Nếu cần lũy kế theo từng hàng, hãy khai báo `ROWS` và thứ tự đủ phân biệt. Nếu cần lũy kế theo ngày, có thể muốn `RANGE` hoặc một cách nhóm theo ngày rõ ràng.

### 10.5. Dùng LAST_VALUE với frame không phù hợp

Nếu frame kết thúc tại hàng hiện tại, `LAST_VALUE` thường không trả giá trị ở cuối toàn phân vùng. Khai báo frame đến `UNBOUNDED FOLLOWING` khi cần giá trị cuối phân vùng.

### 10.6. Quên lọc sau khi tính cửa sổ

Không dùng bí danh của hàm cửa sổ trong `WHERE` cùng cấp ở các hệ quản trị không hỗ trợ. Dùng CTE, truy vấn con hoặc `QUALIFY` nếu dialect có hỗ trợ.

### 10.7. Cho rằng hàm cửa sổ luôn nhanh hơn GROUP BY hoặc self-join

Hàm cửa sổ có thể yêu cầu sắp xếp, phân vùng, bộ nhớ và dữ liệu tạm. Với bảng lớn, nhiều cửa sổ có thứ tự khác nhau có thể tốn chi phí đáng kể. Cần xem kế hoạch, chỉ mục, phân vùng dữ liệu và đo trên dữ liệu gần thực tế.

## 11. Hiệu năng và cách optimizer thực thi

Hệ quản trị thường cần tổ chức hàng theo phân vùng và thứ tự của cửa sổ. Tùy truy vấn và engine, kế hoạch có thể bao gồm sort, scan, phân phối dữ liệu, materialize hoặc toán tử window chuyên biệt.

Một số yếu tố ảnh hưởng đến chi phí:

- **Số lượng phân vùng:** nhiều phân vùng nhỏ và một phân vùng rất lớn có đặc tính bộ nhớ khác nhau.
- **Thứ tự cần thiết:** nhiều hàm có cùng `PARTITION BY` và `ORDER BY` có thể tận dụng chung thứ tự; các cửa sổ khác nhau có thể cần thêm sort.
- **Kích thước frame:** frame cần nhìn trước hoặc nhìn sau có thể buộc engine giữ thêm hàng.
- **Dữ liệu phân bố:** phân vùng lệch (*skew*) khiến một nhóm lớn hơn hẳn các nhóm khác, gây mất cân bằng khi xử lý song song.
- **Chỉ mục và thứ tự lưu trữ:** một số hệ quản trị có thể tận dụng chỉ mục phù hợp để giảm chi phí sắp xếp, nhưng điều đó phụ thuộc kế hoạch.
- **Bộ nhớ:** sort hoặc window state vượt bộ nhớ có thể ghi dữ liệu tạm ra đĩa.

Để kiểm tra, dùng công cụ kế hoạch truy vấn của hệ quản trị:

```sql
EXPLAIN
SELECT
    sale_id,
    customer_id,
    SUM(amount) OVER (
        PARTITION BY customer_id
        ORDER BY sale_date, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_total
FROM sales;
```

Đọc xem có bước sort lớn, số hàng ước tính, lượng dữ liệu tạm và toán tử cửa sổ hay không. Tùy hệ quản trị, `EXPLAIN ANALYZE` có thể thực sự chạy truy vấn và cung cấp số liệu thực tế; cần cân nhắc chi phí khi chạy trên dữ liệu lớn.

Không nên thêm chỉ mục theo mọi cột trong `PARTITION BY` và `ORDER BY` một cách máy móc. Chỉ mục làm tăng chi phí ghi và dung lượng lưu trữ; thứ tự cột trong chỉ mục và tính chọn lọc của truy vấn quyết định mức hữu ích. Hãy dựa trên workload thực tế và kế hoạch của hệ quản trị.

## 12. Kiểm thử kết quả hàm cửa sổ

Một bộ kiểm thử tốt nên có các trường hợp:

1. Phân vùng chỉ có một hàng.
2. Nhiều hàng trong một phân vùng.
3. Nhiều phân vùng độc lập.
4. Các hàng có cùng giá trị sắp xếp (*ties*).
5. Giá trị `NULL` trong cột tổng hợp hoặc cột sắp xếp.
6. Frame ở đầu và cuối phân vùng, nơi phạm vi có ít hàng hơn cấu hình tối đa.
7. Phân vùng rỗng sau khi lọc, và truy vấn không có hàng đầu vào.
8. Các giá trị lớn, số âm hoặc giá trị có thể gây tràn kiểu dữ liệu.

Với tổng lũy kế, hãy kiểm tra giá trị ở đầu, giữa và cuối phân vùng. Với `LAG`/`LEAD`, kiểm tra hàng không có hàng trước/sau và giá trị mặc định. Với xếp hạng, kiểm tra cách xử lý đồng hạng. Với `LAST_VALUE`, kiểm tra frame để xác nhận giá trị cuối đúng như mong đợi.

Nếu thay một truy vấn dùng self-join hoặc subquery bằng hàm cửa sổ, hãy so sánh hai kết quả trên tập dữ liệu có trùng, `NULL`, tie và nhiều phân vùng. Kết quả phải tương đương theo đúng hợp đồng: có thể là tập hàng, đa tập hàng hoặc một thứ tự được khai báo rõ.

## 13. Checklist khi viết hàm cửa sổ

1. Có cần giữ từng hàng chi tiết trong kết quả không, hay chỉ cần một hàng cho mỗi nhóm?
2. Phân vùng được xác định bởi thuộc tính nào?
3. Có cần thứ tự logic để xếp hạng, lũy kế hoặc truy cập hàng trước/sau không?
4. Khi các giá trị sắp xếp bằng nhau, có cần khóa phụ để phân định không?
5. Frame cần là `ROWS`, `RANGE` hay `GROUPS`?
6. Frame mặc định của hệ quản trị có phù hợp với ý định không?
7. Hàm có xử lý đúng phân vùng một hàng, `NULL`, tie và đầu/cuối frame không?
8. Có cần lọc kết quả cửa sổ bằng CTE, subquery hoặc `QUALIFY` không?
9. Thứ tự hiển thị cuối cùng đã được khai báo riêng chưa?
10. Kế hoạch truy vấn có sort hoặc window state quá tốn kém không?
11. Kết quả có được kiểm thử trên dữ liệu biên và so sánh với cách tính tham chiếu không?

Hàm cửa sổ mở rộng khả năng mô tả khai báo của SQL: ta nêu cách chia phân vùng, thứ tự và phạm vi hàng để tính toán, trong khi vẫn giữ chi tiết từng hàng ở giai đoạn cửa sổ. Khi phân biệt rõ nó với `GROUP BY`, hiểu frame và khai báo thứ tự cần thiết, ta có thể xây dựng truy vấn phân tích dễ đọc, đúng ngữ nghĩa và có cơ sở để tối ưu.
