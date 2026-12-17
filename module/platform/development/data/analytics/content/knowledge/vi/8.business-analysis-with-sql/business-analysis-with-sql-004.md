# Tách khách mới và khách cũ theo lịch sử trước kỳ báo cáo

Trong **DATA_ANALYTICS**, một câu hỏi kinh doanh như “Tháng này có bao nhiêu khách mới, bao nhiêu khách cũ?” chỉ có thể trả lời đúng khi định nghĩa rõ **khách**, **hành động đủ điều kiện**, **kỳ báo cáo** và **phần lịch sử cần kiểm tra**. Người làm phân tích có thể dùng SQL để chuẩn hóa đối tượng và tính các nhóm, rồi sử dụng Python hoặc R cho khám phá dữ liệu, kiểm định giả thuyết, phân khúc, phân tích thử nghiệm hoặc dự báo. Nhưng nếu SQL phân loại sai từ đầu, các phân tích tiếp theo sẽ dựa trên một số liệu không đáng tin.

Bài thuộc chương **Bài toán kinh doanh với SQL** này hướng dẫn một kỹ năng quan trọng: **tách khách mới và khách cũ bằng sự tồn tại của lịch sử đủ điều kiện trước ngày bắt đầu kỳ báo cáo**, thay vì dựa vào giao dịch đầu tiên *trong riêng kỳ đó*.

Ví dụ xuyên suốt sử dụng **một nền tảng cho thuê giả định** và hành động kinh doanh là **giao dịch đặt thuê có trạng thái hoàn tất**. Mã khách, trạng thái, thời điểm, số tiền và tên bảng đều là dữ liệu **minh họa phục vụ học tập**, không mô tả một hệ thống thực tế.

## 1. Mục tiêu học tập

Sau khi học, người đọc có thể:

1. Viết định nghĩa vận hành cho **khách mới**, **khách cũ** và **khách hoạt động trong kỳ**.
2. Dùng SQL tách **tập khách có hành động trong kỳ** khỏi **lịch sử hành động trước kỳ**.
3. Sử dụng `EXISTS` hoặc tập `DISTINCT customer_id` để kiểm tra lịch sử mà **không nhân bản hàng**.
4. Tính đúng số khách duy nhất, số giao dịch và giá trị giao dịch theo nhóm; tự đối soát các tổng.
5. Xử lý các ca biên: khách đăng ký trước nhưng mua lần đầu trong kỳ, giao dịch cũ thất bại/hủy, khách có nhiều giao dịch, khách quay lại sau thời gian dài và giao dịch đúng ranh giới thời gian.
6. Nhận diện giới hạn do lịch sử không đầy đủ, thay đổi danh tính khách, dữ liệu đến muộn và quy tắc trạng thái thay đổi.
7. Chuyển kết quả SQL thành thông tin hỗ trợ quyết định mà không đồng nhất “khách mới” với “khách tạo tài khoản mới”.

## 2. Trước khi viết SQL: “khách mới” theo định nghĩa nào?

**Không có một định nghĩa khách mới đúng cho mọi KPI.** Một người đăng ký tài khoản từ tháng trước nhưng tháng này mới hoàn tất giao dịch đầu tiên có thể:

- Là **khách đăng ký cũ** theo mốc tạo tài khoản.
- Là **khách giao dịch mới** theo mốc giao dịch đủ điều kiện đầu tiên.
- Là **người dùng có hành động mới** nếu KPI chỉ xét lần tương tác đầu tiên với sản phẩm.

Vì câu hỏi của bài là tách khách theo **lịch sử trước kỳ báo cáo**, ta chọn định nghĩa nhất quán dưới đây.

### 2.1. Định nghĩa vận hành trong bài

Giả sử kỳ báo cáo là **tháng 11/2026 theo UTC**, với khoảng nửa mở:

`[2026-11-01 00:00:00+00, 2026-12-01 00:00:00+00)`.

**Hành động đủ điều kiện** là một đơn đặt thuê duy nhất mang trạng thái `completed` (hoàn tất). Không dùng đơn `cancelled` để chứng minh khách đã có giao dịch hoàn tất. Mỗi đơn có `order_id` duy nhất và `customer_id` đã được chuẩn hóa.

| Khái niệm | Quy tắc của bài | Có trong mẫu số khách hoạt động tháng 11? |
| --- | --- | --- |
| **Khách hoạt động trong kỳ** | Có **ít nhất một đơn `completed`** với thời gian trong tháng 11 | Có |
| **Khách mới trong kỳ** | Hoạt động trong kỳ **và không có đơn `completed` trước `2026-11-01 00:00 UTC`** | Có |
| **Khách cũ trong kỳ** | Hoạt động trong kỳ **và có ít nhất một đơn `completed` trước mốc bắt đầu kỳ** | Có |
| **Khách cũ nhưng không hoạt động kỳ này** | Có đơn `completed` trước kỳ, **không có** đơn `completed` trong kỳ | Không |
| **Khách đăng ký trước nhưng chưa từng hoàn tất đơn** | Có tài khoản cũ, chưa có đơn đủ điều kiện trước kỳ | Nếu hoàn tất đơn tháng 11 thì **mới theo giao dịch** |

Với cách định nghĩa này, hai nhóm **mới** và **cũ** phải **loại trừ nhau** và **bao phủ toàn bộ khách hoạt động trong kỳ** nếu lịch sử hoàn chỉnh và định danh đáng tin.

\[
\text{Active customers}
=\text{New customers}+\text{Returning customers}.
\]

Đây là phương trình về **số khách duy nhất**, không phải tổng lượt giao dịch. Một khách có ba đơn trong tháng vẫn chỉ được xếp vào **một nhóm**.

### 2.2. Định nghĩa lịch sử cần ghi rõ

“Có lịch sử” phải được quy định theo **một hành động cụ thể**. Nếu dùng mọi sự kiện `page_view` làm lịch sử, khách đã từng mở ứng dụng tháng trước sẽ được gọi là “khách cũ” dù chưa từng mua. Nếu KPI đang phân tích **khách giao dịch**, tiêu chí đó không phù hợp.

Một hợp đồng chỉ số nên ghi đầy đủ:

| Thuộc tính | Giá trị minh họa |
| --- | --- |
| Đơn vị khách | `customer_id` chuẩn hóa, một khách được đếm một lần |
| Hành động đủ điều kiện | Đơn có `status = 'completed'` |
| Thời điểm hành động | `completed_at_utc` — thời điểm hoàn tất thực tế |
| Mốc bắt đầu kỳ | `2026-11-01 00:00:00+00`, bao gồm |
| Mốc kết thúc kỳ | `2026-12-01 00:00:00+00`, không bao gồm |
| Lịch sử cần xét | **Toàn bộ lịch sử đủ điều kiện trước mốc bắt đầu**, không chỉ 30 hoặc 90 ngày trước |
| Điều kiện hoàn chỉnh | Nguồn giao dịch có lịch sử từ khi sản phẩm bắt đầu hoặc từ một mốc bao phủ đã xác minh |
| Thời điểm chốt dữ liệu | Snapshot/as-of đã công bố, có xử lý dữ liệu đến trễ |

Nếu sản phẩm muốn “khách **tạo tài khoản** mới”, phải dùng ngày đăng ký và đổi tên KPI. Nếu muốn “khách giao dịch **lần đầu trong đời**” nhưng lịch sử trước khi di chuyển hệ thống bị mất, cần thể hiện **chưa đủ căn cứ phân loại**.

## 3. Bộ dữ liệu mẫu có thể tự đối chiếu

Giả định bảng `rental_orders` có **một dòng mỗi đơn** với các cột:

- `order_id`: khóa duy nhất của đơn.
- `customer_id`: định danh khách.
- `completed_at_utc`: thời điểm hoàn tất hoặc thời điểm của giao dịch được ghi theo ví dụ. Với đơn bị hủy, cột thời gian trong ví dụ biểu diễn **thời điểm ghi nhận trạng thái cuối**; vì chúng bị lọc trước khi phân loại, giá trị này không được xem là “lần hoàn tất”.
- `status`: `completed` hoặc `cancelled`.
- `amount_vnd`: giá trị gộp đơn theo VND nguyên đồng, chỉ dùng để tổng hợp **đơn completed** trong ví dụ.

| order_id | customer_id | Ngày ghi nhận (UTC) | status | amount_vnd |
| --- | --- | --- | --- | ---: |
| o01 | c01 | 2026-10-20 | completed | 1.000.000 |
| o02 | c01 | 2026-11-05 | completed | 1.200.000 |
| o03 | c01 | 2026-11-20 | completed | 800.000 |
| o04 | c02 | 2026-11-03 | completed | 500.000 |
| o05 | c02 | 2026-11-22 | completed | 700.000 |
| o06 | c03 | 2026-07-10 | completed | 900.000 |
| o07 | c03 | 2026-11-12 | completed | 1.100.000 |
| o08 | c04 | 2026-11-30 | completed | 600.000 |
| o09 | c05 | 2026-10-15 | completed | 400.000 |
| o10 | c06 | 2026-10-29 | cancelled | 300.000 |
| o11 | c06 | 2026-11-07 | completed | 300.000 |
| o12 | c07 | 2026-11-10 | completed | 400.000 |

**Tình huống đáng chú ý:**

- **`c01`:** hoàn tất đơn trước kỳ, sau đó có hai đơn trong kỳ → **khách cũ**.
- **`c02`:** không có đơn hoàn tất trước kỳ, có hai đơn trong kỳ → **khách mới**, dù tháng này mua hai lần.
- **`c03`:** giao dịch hoàn tất từ tháng 7 rồi trở lại tháng 11 → **khách cũ**, không phải khách mới sau thời gian im lặng.
- **`c04`:** có đơn hoàn tất đầu tiên vào cuối kỳ → **khách mới**.
- **`c05`:** chỉ có đơn hoàn tất vào tháng 10, không có hoạt động tháng 11 → **không nằm trong hai nhóm khách hoạt động tháng 11**.
- **`c06`:** tháng 10 có đơn **cancelled**, đến tháng 11 mới có đơn `completed` đầu tiên → **khách mới theo lịch sử completed**.
- **`c07`:** có thể đã đăng ký tài khoản từ trước, nhưng không có đơn `completed` trước tháng 11 → **khách mới theo giao dịch**.

### 3.1. Tự tính trước khi viết SQL

Tập khách có đơn `completed` **trong kỳ**:

\[
A=\{c01,c02,c03,c04,c06,c07\},\quad |A|=6.
\]

Tập khách có đơn `completed` **trước kỳ**:

\[
H=\{c01,c03,c05\}.
\]

Do đó:

\[
\begin{aligned}
\text{Old}&=A\cap H=\{c01,c03\},&&\quad |\text{Old}|=2,\\
\text{New}&=A\setminus H=\{c02,c04,c06,c07\},&&\quad |\text{New}|=4.
\end{aligned}
\]

Trong kỳ có **8 đơn completed**, không phải 6: `c01` và `c02` mỗi người hoàn tất hai đơn. Tổng giá trị gộp các đơn completed trong kỳ là:

\[
1.200.000+800.000+500.000+700.000+1.100.000
+600.000+300.000+400.000
=5.600.000\ \text{VND}.
\]

Đây là **giá trị gộp của đơn hoàn tất trong ví dụ**, chưa tự đồng nghĩa doanh thu kế toán, tiền ròng đã thu hay lợi nhuận.

## 4. Logic SQL đúng: tách hai tập thời gian rồi đối chiếu

Khái niệm cốt lõi có thể hình dung:

~~~mermaid
flowchart LR
    O["Bảng đơn có lịch sử"] --> F["Lọc đơn đủ điều kiện: completed"]
    F --> P["Khách có completed trong kỳ"]
    F --> H["Khách có completed trước đầu kỳ"]
    P --> J["So khớp theo customer_id"]
    H --> J
    J --> N["Không thấy lịch sử trước kỳ: mới"]
    J --> R["Có lịch sử trước kỳ: cũ"]
    N --> S["Tổng hợp KPI cùng grain khách"]
    R --> S
~~~

Hai tập chỉ khác nhau ở **cửa sổ thời gian**:

- **Tập trong kỳ (period population):** `completed_at_utc >= start` và `completed_at_utc < end`.
- **Tập lịch sử (prior history):** `completed_at_utc < start`, **không bắt đầu từ `start - 30 ngày`** trừ khi business chủ động chọn giới hạn đó.

Sự phân loại là một phép kiểm tra **tồn tại hay không tồn tại ít nhất một đơn hợp lệ trước kỳ**, không cần phải đếm tổng số đơn trong lịch sử để xác định mới/cũ.

| Điều kiện | Nhóm |
| --- | --- |
| Có đơn completed trong kỳ, có đơn completed trước kỳ | `old` |
| Có đơn completed trong kỳ, không có đơn completed trước kỳ và lịch sử đủ | `new` |
| Không có đơn completed trong kỳ | Không thuộc tập khách hoạt động kỳ này |
| Lịch sử trước kỳ không đáng tin hoặc không đủ | `unknown`/không nghiệm thu; **không mặc định new** |

## 5. Truy vấn SQL hoàn chỉnh, tự chạy trên dữ liệu giả định

Ví dụ sau sử dụng **PostgreSQL**, với `TIMESTAMPTZ` để thể hiện mốc UTC rõ ràng. Một số hệ quản trị khác có cú pháp khác cho `VALUES`, phép ép kiểu và thời gian; **giữ nguyên logic**, điều chỉnh cú pháp theo môi trường triển khai.

Các CTE có chức năng tách bạch:

1. `bounds`: mốc thời gian báo cáo.
2. `eligible_orders`: đơn hợp lệ.
3. `period_orders`: đơn hợp lệ trong kỳ.
4. `period_customers`: **một dòng mỗi khách** trong kỳ.
5. `prior_customers`: tập khóa khách đã có lịch sử hợp lệ **trước kỳ**.
6. `labeled`: khách được gắn nhóm.
7. Truy vấn cuối: tổng hợp số khách, số đơn và giá trị theo nhóm.

~~~sql
-- PostgreSQL: ví dụ hoàn chỉnh trên dữ liệu giả định.
-- Tất cả thời điểm đều có offset +00 (UTC).
WITH rental_orders (
    order_id, customer_id, completed_at_utc, status, amount_vnd
) AS (
    VALUES
        ('o01', 'c01', TIMESTAMPTZ '2026-10-20 10:00:00+00', 'completed', 1000000),
        ('o02', 'c01', TIMESTAMPTZ '2026-11-05 09:00:00+00', 'completed', 1200000),
        ('o03', 'c01', TIMESTAMPTZ '2026-11-20 09:00:00+00', 'completed',  800000),
        ('o04', 'c02', TIMESTAMPTZ '2026-11-03 08:00:00+00', 'completed',  500000),
        ('o05', 'c02', TIMESTAMPTZ '2026-11-22 08:00:00+00', 'completed',  700000),
        ('o06', 'c03', TIMESTAMPTZ '2026-07-10 10:00:00+00', 'completed',  900000),
        ('o07', 'c03', TIMESTAMPTZ '2026-11-12 08:00:00+00', 'completed', 1100000),
        ('o08', 'c04', TIMESTAMPTZ '2026-11-30 15:00:00+00', 'completed',  600000),
        ('o09', 'c05', TIMESTAMPTZ '2026-10-15 08:00:00+00', 'completed',  400000),
        ('o10', 'c06', TIMESTAMPTZ '2026-10-29 07:00:00+00', 'cancelled', 300000),
        ('o11', 'c06', TIMESTAMPTZ '2026-11-07 07:00:00+00', 'completed', 300000),
        ('o12', 'c07', TIMESTAMPTZ '2026-11-10 07:00:00+00', 'completed', 400000)
),
bounds AS (
    SELECT
        TIMESTAMPTZ '2026-11-01 00:00:00+00' AS period_start,
        TIMESTAMPTZ '2026-12-01 00:00:00+00' AS period_end
),
eligible_orders AS (
    SELECT order_id, customer_id, completed_at_utc, amount_vnd
    FROM rental_orders
    WHERE status = 'completed'
      AND customer_id IS NOT NULL
),
period_orders AS (
    SELECT o.*
    FROM eligible_orders AS o
    CROSS JOIN bounds AS b
    WHERE o.completed_at_utc >= b.period_start
      AND o.completed_at_utc < b.period_end
),
period_customers AS (
    -- QUAN TRỌNG: một dòng duy nhất cho mỗi khách trong kỳ.
    SELECT
        customer_id,
        COUNT(*) AS completed_orders_in_period,
        SUM(amount_vnd) AS gross_completed_vnd
    FROM period_orders
    GROUP BY customer_id
),
prior_customers AS (
    -- Toàn bộ lịch sử hợp lệ trước đầu kỳ, không giới hạn 30/90 ngày.
    SELECT DISTINCT o.customer_id
    FROM eligible_orders AS o
    CROSS JOIN bounds AS b
    WHERE o.completed_at_utc < b.period_start
),
labeled AS (
    SELECT
        pc.customer_id,
        pc.completed_orders_in_period,
        pc.gross_completed_vnd,
        CASE WHEN h.customer_id IS NULL
             THEN 'new'
             ELSE 'old'
        END AS customer_group
    FROM period_customers AS pc
    LEFT JOIN prior_customers AS h
        ON h.customer_id = pc.customer_id
)
SELECT
    customer_group,
    COUNT(*) AS active_customers,
    SUM(completed_orders_in_period) AS completed_orders,
    SUM(gross_completed_vnd) AS gross_completed_vnd,
    ROUND(
        100.0 * COUNT(*)
        / NULLIF((SELECT COUNT(*) FROM labeled), 0),
        2
    ) AS share_of_active_customers_pct
FROM labeled
GROUP BY customer_group
ORDER BY customer_group;
~~~

**Kết quả kỳ vọng:**

| customer_group | active_customers | completed_orders | gross_completed_vnd | share_of_active_customers_pct |
| --- | ---: | ---: | ---: | ---: |
| `new` | **4** | **5** | **2.500.000** | **66,67** |
| `old` | **2** | **3** | **3.100.000** | **33,33** |
| **Tổng** | **6** | **8** | **5.600.000** | **100,00** |

Vì `labeled` là **một dòng trên mỗi khách hoạt động**, `COUNT(*)` trong kết quả cuối là số khách. `SUM(completed_orders_in_period)` mới là số đơn. Nếu đếm trực tiếp dòng `period_orders` theo nhóm thì `c01` và `c02` bị đếm hai khách mỗi người, làm sai tỷ lệ khách mới/cũ.

**Điều kiện để số liệu đúng:** CTE nguồn giả định mỗi `order_id` xuất hiện một lần. Trong dữ liệu thật có thể có bảng lưu nhiều phiên bản trạng thái cho mỗi đơn; phải xác định **một bản ghi hiệu lực tại thời điểm chốt** trước khi thực hiện `COUNT(*)` và `SUM(amount_vnd)`. `COUNT(DISTINCT order_id)` có thể sửa một phép đếm nhưng không tự sửa được **tổng giá trị** từ các dòng lặp.

### 5.1. Xem từng khách thay vì chỉ tổng nhóm

Thay phần `SELECT` cuối bằng:

~~~sql
SELECT
    customer_id,
    customer_group,
    completed_orders_in_period,
    gross_completed_vnd
FROM labeled
ORDER BY customer_id;
~~~

Khi chạy cùng chuỗi CTE trên, kết quả dự kiến là:

| customer_id | customer_group | completed_orders_in_period | gross_completed_vnd |
| --- | --- | ---: | ---: |
| c01 | old | 2 | 2.000.000 |
| c02 | new | 2 | 1.200.000 |
| c03 | old | 1 | 1.100.000 |
| c04 | new | 1 | 600.000 |
| c06 | new | 1 | 300.000 |
| c07 | new | 1 | 400.000 |

`c05` không xuất hiện vì **không phát sinh đơn completed trong kỳ**, dù có lịch sử hoàn tất trước đó. Cách lọc tập hoạt động này không phải mất dữ liệu; đó là một phần định nghĩa KPI.

## 6. Cách khác: dùng `EXISTS` để kiểm tra lịch sử

Với bảng nguồn đã được chuẩn hóa, một mẫu SQL rất sát ngữ nghĩa kinh doanh là: **“Có hay không một giao dịch đủ điều kiện trước kỳ?”**. `EXISTS` trả về một giá trị logic, không nhân số dòng dù một khách có 100 đơn cũ.

~~~sql
-- Biến thể PostgreSQL, dùng bảng production rental_orders.
WITH bounds AS (
    SELECT
        TIMESTAMPTZ '2026-11-01 00:00:00+00' AS period_start,
        TIMESTAMPTZ '2026-12-01 00:00:00+00' AS period_end
),
period_customers AS (
    SELECT
        o.customer_id,
        COUNT(*) AS completed_orders_in_period,
        SUM(o.amount_vnd) AS gross_completed_vnd
    FROM rental_orders AS o
    CROSS JOIN bounds AS b
    WHERE o.status = 'completed'
      AND o.customer_id IS NOT NULL
      AND o.completed_at_utc >= b.period_start
      AND o.completed_at_utc < b.period_end
    GROUP BY o.customer_id
)
SELECT
    pc.customer_id,
    pc.completed_orders_in_period,
    pc.gross_completed_vnd,
    CASE
        WHEN EXISTS (
            SELECT 1
            FROM rental_orders AS h
            CROSS JOIN bounds AS b
            WHERE h.customer_id = pc.customer_id
              AND h.status = 'completed'
              AND h.completed_at_utc < b.period_start
        ) THEN 'old'
        ELSE 'new'
    END AS customer_group
FROM period_customers AS pc
ORDER BY pc.customer_id;
~~~

Điểm khác với `LEFT JOIN` trong mục 5 là **không cần tạo CTE `prior_customers`**. Cả hai đều đúng nếu tập đơn và bộ lọc cùng định nghĩa. Khả năng tối ưu còn tùy hệ quản trị, phân bố dữ liệu, bảng thống kê và cách tổ chức chỉ mục/phân vùng; **không tự kết luận `EXISTS` luôn nhanh hơn `JOIN`**.

Nếu cần tăng hiệu năng, thường nên bắt đầu từ việc giảm số dòng quét của **tập khách hoạt động trong kỳ**, sau đó kiểm tra kế hoạch thực thi cho phép tìm lịch sử theo `customer_id` và thời điểm. Với hệ thống rất lớn, có thể dùng bảng tổng hợp **thời điểm mua hoàn tất đầu tiên của mỗi khách** nhưng phải có cơ chế cập nhật khi dữ liệu lịch sử về muộn.

### 6.1. Biến thể dùng lần giao dịch hoàn tất đầu tiên

Nếu lịch sử **đầy đủ và đáng tin**, có thể tính:

~~~sql
WITH first_completed AS (
    SELECT
        customer_id,
        MIN(completed_at_utc) AS first_completed_at_utc
    FROM rental_orders
    WHERE status = 'completed'
      AND customer_id IS NOT NULL
    GROUP BY customer_id
)
SELECT
    pc.customer_id,
    CASE
        WHEN f.first_completed_at_utc
                 < TIMESTAMPTZ '2026-11-01 00:00:00+00'
            THEN 'old'
        ELSE 'new'
    END AS customer_group
FROM period_customers AS pc
JOIN first_completed AS f
  ON f.customer_id = pc.customer_id;
~~~

Trong đoạn này, `period_customers` là CTE đã định nghĩa ở mục 5 hoặc 6; **đây là mảnh truy vấn minh họa**, không phải đoạn tự chứa khi chạy độc lập. Với mọi khách đã có giao dịch hợp lệ trong kỳ, `first_completed_at_utc` không thể lớn hơn hoặc bằng mốc kết thúc kỳ. Vì thế nếu nó nằm trước đầu kỳ thì khách cũ; nếu không, khách mới trong kỳ.

**Cảnh báo:** tạo `first_completed` từ **chỉ các đơn trong tháng 11** rồi kiểm tra lần đầu tháng 11 là một lỗi logic: lúc đó lịch sử trước kỳ bị bỏ qua, khiến **mọi khách hoạt động trông như khách mới**. Tương tự, dùng một cửa sổ lịch sử cố định 90 ngày mà không công bố sẽ phân loại `c03` sai.

## 7. Những lỗi SQL làm sai phân loại khách mới/cũ

### 7.1. Chỉ xét dữ liệu trong kỳ và gọi là “lần đầu”

~~~sql
-- SAI nếu mục tiêu là khách mới theo lịch sử toàn bộ.
SELECT
    customer_id,
    MIN(completed_at_utc) AS first_seen_in_period
FROM rental_orders
WHERE status = 'completed'
  AND completed_at_utc >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND completed_at_utc <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
GROUP BY customer_id;
~~~

`first_seen_in_period` chỉ cho biết **lần phát sinh đầu tiên trong tháng 11**. Nó không trả lời khách có từng hoàn tất đơn tháng 7 hoặc tháng 10 hay không. Với dữ liệu mẫu, `c01` và `c03` cũng có ngày đầu tiên trong tháng 11, dù rõ ràng **không phải khách mới**.

### 7.2. Dùng ngày đăng ký thay cho lịch sử giao dịch

`registered_at < start` không đủ để kết luận khách là **cũ theo giao dịch**. `c07` có thể tạo tài khoản từ tháng 9, nhưng vẫn là khách giao dịch mới nếu đơn hoàn tất đầu tiên xảy ra tháng 11. Ngược lại, nếu KPI là **khách hàng tạo tài khoản mới**, phải chọn định nghĩa theo đăng ký ngay từ đầu và đặt nhãn tương ứng; không được trộn hai khái niệm.

### 7.3. Nối trực tiếp nhiều đơn quá khứ với các đơn trong kỳ

Một khách có 3 đơn trước kỳ và 2 đơn trong kỳ. Nếu viết:

~~~sql
-- KHÔNG nên SUM trên phép nối này:
SELECT
    p.customer_id,
    p.order_id AS current_order_id,
    h.order_id AS historical_order_id
FROM rental_orders AS p
LEFT JOIN rental_orders AS h
    ON h.customer_id = p.customer_id
   AND h.status = 'completed'
   AND h.completed_at_utc < TIMESTAMPTZ '2026-11-01 00:00:00+00'
WHERE p.status = 'completed'
  AND p.completed_at_utc >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND p.completed_at_utc <  TIMESTAMPTZ '2026-12-01 00:00:00+00';
~~~

Phép nối có thể tạo **2 × 3 = 6 hàng** cho khách này, thay vì 2 hàng đơn trong kỳ. Nếu cộng tiền hoặc đếm khách trên bảng đã nối, số liệu sẽ bị **fan-out**. Dùng `EXISTS`, `SELECT DISTINCT customer_id` của lịch sử, hoặc tổng hợp về **một hàng mỗi khách** trước khi nối.

### 7.4. Dùng `NOT IN` khi danh sách lịch sử có `NULL`

~~~sql
-- Cẩn trọng khi h.customer_id có NULL:
SELECT p.customer_id
FROM period_customers AS p
WHERE p.customer_id NOT IN (
    SELECT h.customer_id FROM rental_orders AS h
    WHERE h.status = 'completed'
      AND h.completed_at_utc < TIMESTAMPTZ '2026-11-01 00:00:00+00'
);
~~~

Nếu truy vấn con chứa `NULL`, logic ba giá trị SQL có thể khiến `NOT IN` **không trả khách như mong đợi**. Nên ưu tiên `NOT EXISTS` có so khóa tương quan, hoặc lọc `h.customer_id IS NOT NULL` một cách có chủ đích. Đồng thời, nếu khóa khách ở tập trong kỳ bị `NULL`, không tự gán họ vào nhóm mới; nên cách ly để xử lý định danh.

### 7.5. Giới hạn lịch sử theo 30/90 ngày rồi gọi là “khách mới”

Nếu truy vấn tìm lịch sử chỉ từ đầu tháng 8, `c03` (mua lần cuối trước kỳ từ tháng 7) sẽ bị phân loại **new** dù đã có lịch sử. Đây có thể là định nghĩa hợp lệ nếu doanh nghiệp thật sự muốn **khách không hoạt động trong 90 ngày**, nhưng **không phải** định nghĩa first-time customer.

Nếu cần ba nhóm:

- **New:** chưa từng hoàn tất đơn trước kỳ.
- **Active returning:** đã hoàn tất đơn trước kỳ và gần đây.
- **Reactivated:** từng hoàn tất đơn trước kỳ nhưng đã vắng mặt một khoảng thời gian được quy định.

Khi đó phải chốt cách tính “gần đây” (ví dụ theo **90 ngày lịch**), thời điểm hành động gần nhất trước kỳ, và có phân đoạn riêng thay vì biến khách cũ lâu ngày thành khách mới.

### 7.6. Lỗi ranh giới thời gian và múi giờ

Chọn khoảng **nửa mở**:

~~~sql
WHERE completed_at_utc >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND completed_at_utc <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
~~~

Tránh `BETWEEN start AND end` nếu `end` là đúng mốc đầu tháng sau, vì `BETWEEN` bao gồm cả hai đầu. Dùng `< end` giúp một đơn **đúng 00:00 đầu tháng 12** chỉ thuộc tháng 12, không bị tính hai kỳ.

Nếu KPI theo **ngày lịch Việt Nam**, phải đổi **các mốc địa phương sang thời điểm UTC tương ứng**, ví dụ tháng 11 theo UTC+07 bắt đầu `2026-10-31 17:00:00+00` và kết thúc `2026-11-30 17:00:00+00`. **Không** lấy giờ UTC rồi chỉ gắn nhãn “ngày Việt Nam”.

## 8. So sánh khách mới/cũ theo nhiều kỳ: mỗi kỳ phải nhìn về quá khứ của chính nó

Giả sử một khách hoàn tất đơn đầu tiên trong tháng 10 và tiếp tục hoàn tất đơn trong tháng 11:

- Trong báo cáo **tháng 10**, khách là **new**.
- Trong báo cáo **tháng 11**, khách là **old**.

Việc phân loại cần được tính **riêng cho mỗi kỳ**. Không lưu một nhãn vĩnh viễn `customer_type = 'new'` trong bảng người dùng rồi áp dụng cho mọi báo cáo, vì một khách có thể là mới ở tháng đầu tiên và cũ ở những tháng sau.

### 8.1. Dùng thời điểm completed đầu tiên khi lịch sử đầy đủ

Với nhiều kỳ, một cách thuận tiện là tạo bảng `first_completed_at` ở grain khách, rồi xác định:

\[
\text{is_new_in_period}(c,t)
\iff
\text{first_completed_at}(c)\in[\text{start}_t,\text{end}_t).
\]

Điều kiện này áp dụng cho **khách có hoạt động completed trong kỳ t** và khi dữ liệu first-ever đầy đủ. Một khách có `first_completed_at < start_t` là khách cũ **trong kỳ t nếu có hoạt động kỳ đó**.

Khi group theo nhiều tháng, dùng **mỗi tháng một cặp `start_t/end_t`**; không lấy mốc bắt đầu tháng 11 cố định cho toàn bộ lịch sử.

### 8.2. Khách mới, khách cũ và tỷ lệ duy trì không phải cùng một KPI

Một khách cũ trong tháng 11 chỉ cần có **một giao dịch hoàn tất trước tháng 11**. Họ có thể không mua tháng 10, hoặc đã vắng mặt cả năm. Vì vậy **tỷ lệ khách cũ trên khách hoạt động** không tự là:

- **Retention tháng sau**: tỷ trọng khách hoạt động kỳ trước quay lại hoạt động kỳ tiếp theo.
- **Repeat purchase rate**: tỷ trọng khách có từ hai giao dịch theo cửa sổ được định nghĩa.
- **Reactivation rate**: tỷ trọng khách không hoạt động một khoảng trước đó, nay quay trở lại.

Những KPI này có tập mẫu số, cửa sổ và mục tiêu riêng. Khi xây kế hoạch phân tích, cần viết đúng câu hỏi kinh doanh trước rồi mới đặt tên chỉ số.

## 9. Kiểm tra chất lượng lịch sử trước khi kết luận một khách là mới

Điểm dễ bị bỏ sót nhất của phân loại **new** là **bằng chứng âm tính**: muốn nói “khách chưa từng có đơn trước kỳ”, phải tin rằng **toàn bộ lịch sử liên quan đã được quan sát**.

### 9.1. Lịch sử thiếu làm phình khách mới giả tạo

Giả sử kho dữ liệu chỉ lưu đơn từ `2026-09-01`, còn đơn của `c03` vào tháng 7 đã bị lưu ở hệ thống cũ và chưa được chuyển sang. Với dữ liệu quan sát hiện tại, `c03` không có completed trước tháng 11 và bị xếp **new**. Nhưng theo thực tế kinh doanh họ là **old**.

Khi lịch sử không bao phủ quá khứ cần thiết, nên:

1. Ghi **mốc bắt đầu lịch sử đáng tin** theo nguồn, thị trường và sản phẩm.
2. Nếu có, đối soát danh sách khách giao dịch trước mốc này từ hệ thống cũ hoặc bảng cohort đã lưu.
3. Gắn nhãn **`unknown_history` / `unclassified`** cho trường hợp chưa đủ căn cứ, thay vì xem mọi ID không tìm thấy trong kho mới là `new`.
4. Công bố tỷ lệ bao phủ: có bao nhiêu khách hoạt động có lịch sử đáng tin và bao nhiêu khách chưa thể phân loại.

Không thể sửa giới hạn lịch sử bằng phép `COALESCE` hay `LEFT JOIN`; đây là vấn đề **nguồn dữ liệu**.

### 9.2. Đồng bộ muộn, trạng thái thay đổi và snapshot

Trạng thái đơn có thể chuyển từ `pending` sang `completed`, bị hủy, được hoàn hoặc sửa do xử lý nghiệp vụ. Bảng hiện tại có thể không thể hiện chính xác trạng thái **tại thời điểm báo cáo trước đây**.

Để một báo cáo tái lập được, cần làm rõ:

- **Event time:** thời điểm đơn hoàn tất theo nghiệp vụ.
- **Ingestion/update time:** thời điểm trạng thái hoặc bản ghi vào kho.
- **As-of time:** dữ liệu/chính sách trạng thái được chốt tại thời điểm nào?
- **Cửa sổ trễ:** kỳ báo cáo cần chờ bao lâu để đơn hoàn tất đến muộn hoặc điều chỉnh được phản ánh?
- **Chính sách restatement:** có tính lại số liệu lịch sử khi đơn đến trễ/điều chỉnh, hay khóa snapshot đã công bố?

Một đơn hoàn tất thực tế ngày 31-10 nhưng đến ngày 03-11 mới vào kho có thể đổi phân loại của khách tháng 11 **từ new thành old** nếu trước đó thiếu dữ liệu. Quy trình cần ghi nhận thay đổi này thay vì âm thầm làm báo cáo theo ngày chạy cho ra kết quả khác nhau.

### 9.3. Khách có nhiều định danh

Một người có thể dùng hai tài khoản, mua qua email khác, hoặc chuyển từ tài khoản khách sang tài khoản doanh nghiệp. Khi đó `customer_id` không luôn trùng với khái niệm **một con người hoặc một tổ chức kinh doanh**.

Nếu định nghĩa KPI dựa trên tài khoản, nói rõ **khách ở cấp tài khoản**. Nếu muốn người mua duy nhất sau hợp nhất, phải có quy tắc **identity resolution** được phép và có khả năng truy vết, đồng thời đánh giá ảnh hưởng đến lịch sử và rủi ro ghép nhầm. Không tự nối khách chỉ vì trùng tên hoặc thông tin liên hệ.

### 9.4. Đơn trùng, đơn bị hủy và giá trị sau hoàn tiền

- **Nhiều dòng cùng `order_id`:** có thể là lịch sử cập nhật trạng thái; cần chọn bản ghi hiệu lực tại snapshot, không đếm toàn bộ như nhiều đơn.
- **Đơn `cancelled`:** không chứng minh lịch sử mua thành công theo định nghĩa bài. Nếu một đơn trước kia `completed` nhưng về sau bị hủy/hoàn, cách phân loại phụ thuộc quy tắc chốt tại thời điểm nào và tiêu chí “mua thành công” đã được duyệt.
- **Hoàn tiền:** giá trị gộp đơn `completed` chưa trừ hoàn, không đồng nhất tiền thu ròng hay doanh thu kế toán. Nếu báo giá trị mới/cũ, gắn nhãn `gross_completed_vnd` và nêu rõ các khoản chưa trừ.
- **Dữ liệu thử nghiệm hoặc bot:** nếu KPI loại trừ các giao dịch này, phải áp dụng cùng quy tắc ở **cả lịch sử và trong kỳ**.

## 10. Đối soát kết quả: chứng minh không bỏ khách, không đếm hai lần

Một truy vấn có kết quả “4 khách mới, 2 khách cũ” chỉ đáng dùng khi kiểm tra được tập dân số và các phép cộng.

### 10.1. Các bất biến cần đạt trong ví dụ

| Kiểm tra | Kỳ vọng | Vì sao quan trọng? |
| --- | ---: | --- |
| Số khách duy nhất có đơn completed trong kỳ | **6** | Mẫu số phân loại phải từ tập khách hoạt động đúng |
| `new + old` | **4 + 2 = 6** | Không bỏ sót/đếm đôi khách đủ điều kiện |
| Một khách chỉ có một nhãn trong kỳ | **1** | Tránh nhãn vừa new vừa old |
| Số đơn completed mới/cũ cộng lại | **5 + 3 = 8** | Bảo toàn số đơn |
| Tổng gross completed mới/cũ | **2.500.000 + 3.100.000 = 5.600.000 VND** | Không nhân bản tiền qua `JOIN` |
| Khách chỉ có lịch sử cũ nhưng không hoạt động | `c05` không có trong kết quả | Bám đúng tập khách hoạt động |
| Khách có đơn cancelled trước kỳ | `c06` là new | Cùng điều kiện `completed` ở cả hai phía |

**Tổng hợp riêng từng phía:** số khách trong kỳ phải bằng `COUNT(DISTINCT customer_id)` của các đơn `completed` trong kỳ. Số đơn hoàn tất phải bằng số `order_id` hợp lệ sau khi xử lý trùng ID. Tổng tiền theo nhóm phải khớp tổng của các đơn trong kỳ **trước khi nối lịch sử**.

### 10.2. SQL kiểm tra nhãn từng khách

Sau khi đã tạo CTE `labeled` ở mục 5, có thể dùng:

~~~sql
-- Phát hiện nhiều dòng/nhãn cho cùng khách trong kỳ.
SELECT
    customer_id,
    COUNT(*) AS rows_per_customer,
    COUNT(DISTINCT customer_group) AS distinct_groups
FROM labeled
GROUP BY customer_id
HAVING COUNT(*) <> 1
    OR COUNT(DISTINCT customer_group) <> 1;
-- Trên ví dụ đúng: không trả dòng.
~~~

Và kiểm tra tổng:

~~~sql
SELECT
    COUNT(*) AS active_customers,
    COUNT(*) FILTER (WHERE customer_group = 'new') AS new_customers,
    COUNT(*) FILTER (WHERE customer_group = 'old') AS old_customers,
    SUM(completed_orders_in_period) AS completed_orders,
    SUM(gross_completed_vnd) AS gross_completed_vnd
FROM labeled;
-- PostgreSQL, dự kiến: 6 | 4 | 2 | 8 | 5600000
~~~

Đoạn trên sử dụng `FILTER` của PostgreSQL. Trên hệ quản trị không hỗ trợ, thay bằng `SUM(CASE WHEN customer_group = 'new' THEN 1 ELSE 0 END)` và tương tự cho `old`.

Nếu một bảng khách được tách nhóm đúng nhưng tổng số giao dịch tăng sau khi nối lịch sử, đó là tín hiệu **fan-out** hoặc join sai grain. Nếu số khách bị giảm sau khi nối, kiểm tra `INNER JOIN` vô tình bỏ các khách mới **vì họ không có lịch sử**; trong bài phải dùng `LEFT JOIN` hoặc `EXISTS` để giữ họ.

## 11. Kể câu chuyện kinh doanh bằng kết quả phân nhóm

Từ dữ liệu minh họa:

| Chỉ số | Khách mới | Khách cũ |
| --- | ---: | ---: |
| Khách hoạt động tháng 11 | 4 | 2 |
| Tỷ trọng trong 6 khách hoạt động | 66,67% | 33,33% |
| Đơn completed | 5 | 3 |
| Giá trị gộp đơn completed | 2.500.000 VND | 3.100.000 VND |
| Số đơn bình quân trên một khách hoạt động | 1,25 | 1,50 |
| Giá trị gộp bình quân trên một khách hoạt động | 625.000 VND | 1.550.000 VND |

Các bình quân trên được tính **trên khách hoạt động thuộc từng nhóm**, không phải trên toàn bộ người có tài khoản. Với chỉ **6 khách minh họa**, không nên suy rộng rằng khách cũ luôn có giá trị cao hơn khách mới trong thực tế.

### 11.1. Mẫu diễn giải đúng

> “Trong tháng 11/2026 theo UTC, **6 khách có ít nhất một đơn đặt thuê hoàn tất**. Theo toàn bộ lịch sử đơn hoàn tất **trước 01-11**, có **4 khách mới theo giao dịch (66,67%)** và **2 khách cũ (33,33%)**. Các khách này tạo ra **8 đơn hoàn tất**, tổng giá trị gộp **5,6 triệu VND**. Đây là kết quả dữ liệu minh họa; số liệu thực tế còn phụ thuộc chất lượng lịch sử và định nghĩa giao dịch hợp lệ.”

### 11.2. Những điều không được suy luận tự động

- **66,67% khách mới** không có nghĩa 66,67% tất cả người đăng ký tháng 11 là người mới, cũng không có nghĩa tỷ lệ chuyển đổi bằng 66,67%.
- **Giá trị giao dịch của khách cũ cao hơn** trong ví dụ không chứng minh “giữ chân khách sẽ làm tăng doanh thu” theo nghĩa nhân quả.
- **Số khách cũ trong kỳ** không phải **tỷ lệ retention**: chưa xác định mẫu số từ kỳ trước.
- Nếu bộ dữ liệu lịch sử chỉ bao phủ vài tháng, tỷ trọng khách mới có thể bị **thổi phồng**.

Muốn kiểm tra chính sách tăng retention, ưu đãi khách mới hoặc thay đổi sản phẩm, cần lập kế hoạch riêng: xác định KPI, đối tượng thử nghiệm, cửa sổ theo dõi, biến nhiễu, tính đầy đủ lịch sử và phương pháp thống kê. **Phân loại đúng chỉ là nền tảng đo lường**, không thay thế thiết kế nhân quả.

## 12. Quy trình triển khai trên dữ liệu thực tế

| Bước | Việc làm | Bằng chứng/đầu ra |
| --- | --- | --- |
| **1. Chốt định nghĩa** | Khách mới theo tài khoản, đơn đầu tiên, hay lần liên hệ đầu tiên? Trạng thái nào hợp lệ? | Metric contract và ví dụ ca biên |
| **2. Xác định kỳ** | Chọn timezone, mốc `start/end` nửa mở, thời điểm chốt `as-of` | Kỳ báo cáo được ghi rõ |
| **3. Kiểm kê lịch sử** | Hệ thống có đủ dữ liệu trước kỳ không, có di chuyển/bỏ sót partition không? | Lịch sử phủ từ mốc nào, danh sách khoảng trống |
| **4. Xác thực đơn** | Khóa `order_id`, khách `customer_id`, trạng thái, tiền tệ, timestamp, giao dịch trùng | Kiểm tra chất lượng và số lượng nguồn |
| **5. Lập tập hoạt động** | Lọc hành động đủ điều kiện trong kỳ, tổng hợp một dòng mỗi khách | `period_customers` và control totals |
| **6. Tra lịch sử** | Kiểm tra hành động trước `start` bằng `EXISTS`/`DISTINCT`/first-ever | Cờ lịch sử, nhóm new/old/unknown |
| **7. Đối soát** | New + old (+ unknown) = total; số đơn và tiền không thay đổi sau nối | Bảng kiểm chứng, danh sách ngoại lệ |
| **8. Công bố** | Hiển thị số khách, đơn, giá trị, tỷ trọng, lịch sử bao phủ và giới hạn | Bảng/biểu đồ, ghi chú định nghĩa và snapshot |

Khi có nhiều hệ thống dữ liệu, nên lưu **ngày chốt, phiên bản truy vấn, phạm vi nguồn và quy tắc trạng thái** cùng kết quả. Nếu phân loại thay đổi do một giao dịch cũ về muộn, có thể truy nguyên nguyên nhân và quyết định có cần tính lại báo cáo đã phát hành hay không.

## 13. Bài tập thực hành

Mọi số liệu trong bài tập dựa trên **12 dòng giả định ở mục 3**, trừ khi nói rõ đây là tình huống khác. Hãy tự giải trước khi xem phần tự đối chiếu.

### Bài 1 — Phân nhóm bằng tay

Với kỳ tháng 11/2026 UTC và chỉ đơn `completed` mới được tính, hãy xác định:

1. Tập khách hoạt động trong kỳ.
2. Tập khách có lịch sử hoàn tất trước kỳ.
3. Danh sách khách mới, khách cũ và khách không thuộc tập hoạt động.
4. Số khách mới/cũ và tỷ trọng của từng nhóm.

### Bài 2 — Đếm khách hay đếm đơn?

Khách `c01` có hai đơn trong kỳ và `c02` cũng có hai đơn. Nếu phân nhóm trên **từng dòng đơn** rồi dùng `COUNT(*)` để báo số khách theo nhóm, nhóm nào bị đếm thừa và thừa bao nhiêu? Hãy đề xuất grain đúng của bảng kết quả.

### Bài 3 — Giao dịch bị hủy trước kỳ

Khách `c06` đã có đơn `cancelled` tháng 10 và một đơn `completed` tháng 11. Bạn sẽ gọi khách này là mới hay cũ theo **định nghĩa của bài**? Kết luận thay đổi ra sao nếu doanh nghiệp định nghĩa “khách cũ” là người **đã từng tạo bất kỳ yêu cầu nào**, kể cả hủy?

### Bài 4 — Khác múi giờ, khác kỳ

Một giao dịch hoàn tất lúc **2026-10-31 18:30 UTC**. Nó thuộc tháng 10 hay tháng 11 nếu báo cáo theo UTC? Nếu báo cáo theo **giờ Việt Nam (UTC+07)** thì thuộc tháng nào? Vì sao không nên dùng mốc UTC rồi gắn nhãn “tháng 11 Việt Nam”?

### Bài 5 — Dữ liệu quá khứ bị thiếu

Kho mới chỉ có lịch sử từ ngày 01-09-2026. Khách `c03` đã hoàn tất đơn từ tháng 7 nhưng hệ thống cũ chưa đồng bộ, còn tháng 11 có một đơn. Nếu dùng riêng kho mới, truy vấn sẽ gán nhãn gì cho `c03`? Bạn sẽ xử lý và công bố như thế nào để tránh phát hành tỷ lệ khách mới sai?

### Bài 6 — Báo cáo cho lãnh đạo

Dựa trên dữ liệu mẫu, viết tối đa ba câu giải thích số khách mới/cũ, số đơn, tổng giá trị đơn completed tháng 11. Nêu thêm **ít nhất một giới hạn** cần thông báo khi áp dụng trên dữ liệu thật.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1:** Khách hoạt động trong kỳ là `{c01,c02,c03,c04,c06,c07}` (6 khách). Khách có completed trước kỳ là `{c01,c03,c05}`. Khách cũ **`{c01,c03}`** (2 khách; 33,33%). Khách mới **`{c02,c04,c06,c07}`** (4 khách; 66,67%). `c05` không có completed trong kỳ nên không thuộc tập hoạt động.

**Bài 2:** Đếm trên từng dòng đơn sẽ cho nhóm khách cũ **3** thay vì **2** (thừa 1, do `c01` có 2 đơn) và nhóm khách mới **5** thay vì **4** (thừa 1, do `c02` có 2 đơn). Bảng phân nhóm cần **một dòng mỗi `customer_id` hoạt động trong kỳ**, sau đó tổng hợp đơn/giá trị riêng.

**Bài 3:** Theo định nghĩa hành động completed, `c06` là **new**, vì `cancelled` tháng 10 không đủ điều kiện chứng minh lịch sử completed. Nếu doanh nghiệp đổi định nghĩa thành từng tạo yêu cầu bất kỳ, `c06` có lịch sử trước kỳ và trở thành **old theo yêu cầu**, nhưng phải đổi tên KPI/định nghĩa và áp dụng cùng bộ lọc mới nhất quán.

**Bài 4:** `2026-10-31 18:30 UTC` thuộc **tháng 10 UTC**. Đổi sang UTC+07 là **2026-11-01 01:30**, thuộc **tháng 11 Việt Nam**. Hai lịch báo cáo khác nhau; phải chuyển mốc kỳ theo timezone trước khi lọc.

**Bài 5:** Kho mới thiếu đơn tháng 7 nên `c03` có nguy cơ bị phân loại sai thành **new**. Cần khôi phục hoặc đối soát lịch sử từ hệ thống cũ; nếu không đủ bằng chứng, đặt `unknown_history`, tính tỷ lệ trên tập đủ dữ liệu với ghi chú rõ phạm vi hoặc tạm hoãn KPI tổng.

**Bài 6:** Mẫu: “Có **6 khách hoàn tất đơn** trong tháng 11; theo lịch sử completed trước kỳ, **4 khách mới (66,67%)** và **2 khách cũ (33,33%)**. Nhóm này tạo **8 đơn completed**, tổng giá trị gộp **5.600.000 VND**. Kết quả dựa trên dữ liệu giả định; khi triển khai cần xác minh đầy đủ lịch sử, định danh và thời điểm chốt nguồn.”

</details>

## 14. Checklist trước khi dùng phân nhóm khách

- [ ] Ghi rõ **“khách mới theo hành động nào?”**, không dùng mơ hồ từ “khách mới”.
- [ ] Phân biệt **ngày đăng ký**, ngày xem tin, ngày yêu cầu và ngày **đơn completed đầu tiên**.
- [ ] Chốt **đơn vị khách**, **bộ lọc trạng thái**, **cửa sổ kỳ** và **múi giờ**.
- [ ] Dùng khoảng **`>= start` và `< end`**, không tính trùng giao dịch đúng ranh giới.
- [ ] Lấy tập **khách hoạt động trong kỳ** từ toàn bộ đơn hợp lệ rồi nhóm về **một dòng mỗi khách**.
- [ ] Kiểm tra **toàn bộ lịch sử đơn hợp lệ trước start**, không tự giới hạn 30/90 ngày.
- [ ] Chọn `EXISTS` hoặc tập `DISTINCT` để tránh `JOIN` làm nhân bản khách, đơn và tiền.
- [ ] Kiểm tra `customer_id`/`order_id` trùng hoặc thiếu và quy tắc nhận diện khách.
- [ ] Xác minh **độ đầy đủ lịch sử, trạng thái as-of, giao dịch đến muộn và chính sách restatement**.
- [ ] Đối soát **new + old (+ unknown) = active customers**, số đơn và giá trị của các nhóm khớp nguồn.
- [ ] Không gộp **khách cũ**, **retained**, **reactivated** và **repeat purchasers** thành một khái niệm.
- [ ] Khi công bố, ghi rõ dữ liệu nào được quan sát, giả định nào chưa chắc chắn và **giới hạn suy luận**.

## 15. Ghi nhớ

Để tách khách mới và khách cũ **trong một kỳ báo cáo**, trước tiên lấy những khách có **hành động đủ điều kiện trong kỳ**, sau đó hỏi: **“Khách này có ít nhất một hành động cùng loại xảy ra trước ngày bắt đầu kỳ không?”**

- **Có lịch sử trước kỳ:** **khách cũ**.
- **Không có lịch sử trước kỳ, với nguồn lịch sử đã xác minh đầy đủ:** **khách mới**.
- **Không hoạt động trong kỳ:** không nằm trong mẫu số **khách hoạt động kỳ đó**.
- **Lịch sử thiếu hoặc không đáng tin:** phải thể hiện **chưa xác định**, không tự động xếp mới.

Đây là sự khác biệt giữa **“không tìm thấy lịch sử trong dữ liệu đang có”** và **“đã xác nhận chưa từng có lịch sử trước kỳ”**. Một truy vấn SQL đáng tin cần giữ được sự khác biệt này, đồng thời bảo toàn grain, ranh giới thời gian và khả năng đối soát để những phân tích tiếp theo của DATA_ANALYTICS có thể đưa ra khuyến nghị có căn cứ.
