# Dùng hàm cửa sổ để lập bảng xếp hạng theo từng khu vực

## 1. Vì sao cần xếp hạng theo từng khu vực trong BI?

Một giám đốc kinh doanh có thể hỏi: **“Ba cửa hàng có doanh thu cao nhất ở mỗi khu vực trong tháng là những cửa hàng nào?”**. Nếu chỉ sắp xếp toàn bộ cửa hàng theo doanh thu giảm dần rồi lấy ba dòng đầu, kết quả sẽ là **Top 3 toàn công ty**, không phải Top 3 **của từng khu vực**. Nếu hai cửa hàng đồng doanh thu, còn phải làm rõ cách xử lý đồng hạng.

Trong module **BUSINESS_INTELLIGENCE**, câu hỏi này kết nối ba công việc: chuẩn hóa KPI doanh thu, tổng hợp dữ liệu ở đúng hạt (*grain*), rồi dùng SQL phân tích để tạo bảng xếp hạng nhất quán cho Excel, Power BI, Tableau hoặc Looker. **Hàm cửa sổ (*window function*)** đặc biệt hữu ích vì có thể tính thứ hạng của từng dòng **trong nhóm**, trong khi vẫn giữ từng cửa hàng làm một dòng kết quả.

Sau bài học, người học có thể:

1. Chuẩn bị doanh thu **mỗi cửa hàng trong mỗi khu vực, mỗi kỳ** trước khi xếp hạng.
2. Dùng `PARTITION BY`, `ORDER BY` và ba hàm `ROW_NUMBER()`, `RANK()`, `DENSE_RANK()`.
3. Chọn Top N theo một trong hai chính sách: **đúng N dòng** hoặc **giữ tất cả các cửa hàng đồng hạng**.
4. Bổ sung tỷ trọng doanh thu và tổng lũy kế khu vực mà không làm sai grain.
5. Kiểm tra kết quả khi có hòa điểm, thiếu dữ liệu, cửa hàng đổi khu vực hoặc bộ lọc thời gian.

## 2. Chuẩn bị grain và định nghĩa KPI trước khi tính hạng

Giả sử nguồn đơn hàng đã chuẩn hóa có các trường:

| Bảng | Trường chính | Grain và vai trò |
|---|---|---|
| `fact_sales_order` | `order_id`, `store_id`, `business_date`, `order_status`, `net_amount_vnd` | Một dòng cho một **đơn hợp lệ** theo chính sách nguồn; số tiền đã được quy đổi sang VND, xử lý giảm giá/hoàn theo định nghĩa KPI. |
| `dim_store` | `store_id`, `region_code`, `region_name` | Mỗi `store_id` có **đúng một dòng** trong ví dụ đơn giản; ánh xạ cửa hàng sang khu vực. |

Trong ví dụ, “doanh thu thuần tháng 6/2026” là **tổng `net_amount_vnd` của đơn ở trạng thái `PAID` có `business_date` thuộc từ 01/06/2026 đến hết 30/06/2026**. Giả định trường tiền đã chứa các điều chỉnh đủ điều kiện theo chính sách đã chốt; không tự cộng thêm giao dịch hoàn tiền lần thứ hai. Báo cáo khác có thể dùng thời điểm giao hàng hay ngày ghi sổ, nhưng phải chọn **một định nghĩa** trước khi so sánh.

Một dòng của bảng xếp hạng cần đại diện cho **một kỳ × một khu vực × một cửa hàng**. Doanh thu là số đo gộp từ các dòng fact, chứ không phải số đo của từng đơn. Nếu xếp hạng trực tiếp trên `fact_sales_order`, cửa hàng có nhiều đơn sẽ xuất hiện nhiều dòng và kết quả “Top cửa hàng” trở thành “Top đơn hàng”.

### Truy vấn tổng hợp đầu vào

SQL dưới đây dùng cú pháp **PostgreSQL** và giả định ánh xạ `dim_store.store_id` là duy nhất trong phạm vi báo cáo:

~~~sql
SELECT
    s.region_code,
    s.region_name,
    f.store_id,
    COUNT(*) AS paid_orders,
    SUM(f.net_amount_vnd) AS net_revenue_vnd
FROM fact_sales_order AS f
JOIN dim_store AS s
    ON s.store_id = f.store_id
WHERE f.business_date >= DATE '2026-06-01'
  AND f.business_date < DATE '2026-07-01'
  AND f.order_status = 'PAID'
GROUP BY
    s.region_code, s.region_name, f.store_id;
~~~

**Vì sao lọc kỳ dạng `>= start AND < next_start`?** Với ngày hoặc timestamp, khoảng nửa mở ít gây lỗi ở ranh giới tháng hơn việc ghép một thời điểm “23:59:59” tùy độ chính xác. Trong ví dụ, `business_date` là kiểu DATE đã chuẩn hóa theo múi giờ nghiệp vụ.

**Vì sao dùng `GROUP BY` trước?** Bước này gộp nhiều đơn về đúng một dòng cửa hàng. Chỉ khi đầu vào đã đúng grain mới tính thứ hạng. Nếu dimension chứa nhiều phiên bản lịch sử của cùng một cửa hàng, phép `JOIN` theo `store_id` đơn thuần có thể nhân doanh thu; khi đó phải dùng khóa phiên bản/hiệu lực phù hợp với ngày giao dịch.

## 3. Bộ dữ liệu minh họa và kết quả mong đợi

Để tập trung vào hành vi của hàm cửa sổ, giả sử sau khi tổng hợp đúng grain ta có **12 cửa hàng**, chia thành ba khu vực. Các giá trị bên dưới có đơn vị **triệu VND**, là dữ liệu học tập, không phải số liệu doanh nghiệp thực tế.

| Khu vực | Cửa hàng | Doanh thu thuần (triệu VND) |
|---|---|---:|
| Bắc (`BAC`) | HN01 | 900 |
| Bắc (`BAC`) | HN02 | 750 |
| Bắc (`BAC`) | HN03 | 750 |
| Bắc (`BAC`) | HN04 | 600 |
| Nam (`NAM`) | SG01 | 1.100 |
| Nam (`NAM`) | SG02 | 950 |
| Nam (`NAM`) | SG03 | 950 |
| Nam (`NAM`) | SG04 | 800 |
| Trung (`TRUNG`) | DN01 | 620 |
| Trung (`TRUNG`) | DN02 | 620 |
| Trung (`TRUNG`) | DN03 | 500 |
| Trung (`TRUNG`) | DN04 | 300 |

Tổng doanh thu: **Bắc 3.000**, **Nam 3.800**, **Trung 2.040** triệu VND; toàn bộ ba khu vực là **8.840 triệu VND**. Dữ liệu có chủ ý chứa các trường hợp **đồng doanh thu**: HN02 = HN03, SG02 = SG03 và DN01 = DN02.

Để các câu SQL tiếp theo có thể chạy độc lập trên PostgreSQL ngay cả khi chưa có bảng thật, ta tạo dữ liệu minh họa bằng `VALUES`. Trường `revenue_m_vnd` có đơn vị **triệu VND**; khi áp dụng vào kho dữ liệu, thay CTE này bằng truy vấn tổng hợp `net_revenue_vnd` đã chuẩn hóa ở mục 2 và dùng đơn vị VND nhất quán.

## 4. Cấu trúc hàm cửa sổ và ý nghĩa PARTITION BY

Khác với `GROUP BY` gộp nhiều hàng thành một hàng cho mỗi nhóm, hàm cửa sổ tính kết quả dựa trên **một tập hàng liên quan** mà vẫn giữ từng hàng đầu ra:

~~~sql
<window_function>() OVER (
    PARTITION BY region_code
    ORDER BY revenue_m_vnd DESC
)
~~~

Trong cú pháp minh họa trên:

- `PARTITION BY region_code` chia các hàng thành từng khu vực. Mỗi khu vực được tính hạng **từ đầu**. Đây là phân vùng **logic của cửa sổ SQL**, không đồng nghĩa partition vật lý của bảng trong kho dữ liệu.
- `ORDER BY revenue_m_vnd DESC` quy định doanh thu cao xếp trước trong **mỗi** khu vực. Nếu bỏ `DESC`, tùy loại dữ liệu, thứ tự mặc định thường là tăng dần; vì vậy nên viết rõ.
- `OVER (...)` chỉ phạm vi các hàng được hàm nhìn thấy. Không có `PARTITION BY` thì toàn bộ tập đầu vào thường nằm trong **một** cửa sổ, dẫn đến xếp hạng toàn công ty.
- Với hàm xếp hạng, **thứ tự giữa các giá trị bằng nhau** tùy chính sách và loại hàm. Cần xử lý đồng hạng một cách chủ động.

### GROUP BY và cửa sổ là hai lớp xử lý

~~~mermaid
flowchart TD
    A["fact_sales_order\n1 dòng / đơn"] --> B["Lọc kỳ, trạng thái và phạm vi"]
    B --> C["GROUP BY khu vực + cửa hàng\nSUM doanh thu"]
    C --> D["WINDOW PARTITION BY khu vực\nORDER BY doanh thu DESC"]
    D --> E["Chọn Top N / xếp hạng / tính tỷ trọng"]
    E --> F["Bảng kết quả cho BI"]
~~~

Một lỗi thường gặp là viết `WHERE RANK() OVER (...) <= 3` ngay trong truy vấn cùng cấp. Trong PostgreSQL, window function không được dùng trực tiếp trong `WHERE` của cùng SELECT; hãy tính thứ hạng trong **CTE/subquery**, rồi lọc ở truy vấn ngoài. Một số hệ SQL hỗ trợ `QUALIFY`, nhưng không nên giả định cú pháp đó có trên mọi hệ quản trị.

## 5. Phân biệt ROW_NUMBER, RANK và DENSE_RANK

Ba hàm đều trả về thứ tự trong một `PARTITION`, nhưng xử lý các cửa hàng **bằng doanh thu** khác nhau:

| Hàm | Khi đồng doanh thu | Ví dụ một khu vực có doanh thu 900, 750, 750, 600 |
|---|---|---|
| `ROW_NUMBER()` | Mỗi hàng một số thứ tự riêng; cần tiêu chí phụ để chọn ổn định | 1, 2, 3, 4 |
| `RANK()` | Các hàng đồng hạng có cùng số; **để trống hạng tiếp theo** | 1, 2, 2, 4 |
| `DENSE_RANK()` | Các hàng đồng hạng có cùng số; **không bỏ hạng** | 1, 2, 2, 3 |

### SQL đầy đủ có thể chạy ngay

~~~sql
WITH store_revenue(region_code, store_id, revenue_m_vnd) AS (
    VALUES
        ('BAC',   'HN01',  900::numeric),
        ('BAC',   'HN02',  750::numeric),
        ('BAC',   'HN03',  750::numeric),
        ('BAC',   'HN04',  600::numeric),
        ('NAM',   'SG01', 1100::numeric),
        ('NAM',   'SG02',  950::numeric),
        ('NAM',   'SG03',  950::numeric),
        ('NAM',   'SG04',  800::numeric),
        ('TRUNG', 'DN01',  620::numeric),
        ('TRUNG', 'DN02',  620::numeric),
        ('TRUNG', 'DN03',  500::numeric),
        ('TRUNG', 'DN04',  300::numeric)
),
ranked AS (
    SELECT
        region_code,
        store_id,
        revenue_m_vnd,
        ROW_NUMBER() OVER (
            PARTITION BY region_code
            ORDER BY revenue_m_vnd DESC, store_id ASC
        ) AS row_no,
        RANK() OVER (
            PARTITION BY region_code
            ORDER BY revenue_m_vnd DESC
        ) AS rank_no,
        DENSE_RANK() OVER (
            PARTITION BY region_code
            ORDER BY revenue_m_vnd DESC
        ) AS dense_rank_no
    FROM store_revenue
)
SELECT *
FROM ranked
ORDER BY region_code, row_no;
~~~

**Kết quả đối chiếu:**

| Khu vực | Cửa hàng | Doanh thu (triệu) | ROW_NUMBER | RANK | DENSE_RANK |
|---|---|---:|---:|---:|---:|
| BAC | HN01 | 900 | 1 | 1 | 1 |
| BAC | HN02 | 750 | 2 | 2 | 2 |
| BAC | HN03 | 750 | 3 | 2 | 2 |
| BAC | HN04 | 600 | 4 | 4 | 3 |
| NAM | SG01 | 1.100 | 1 | 1 | 1 |
| NAM | SG02 | 950 | 2 | 2 | 2 |
| NAM | SG03 | 950 | 3 | 2 | 2 |
| NAM | SG04 | 800 | 4 | 4 | 3 |
| TRUNG | DN01 | 620 | 1 | 1 | 1 |
| TRUNG | DN02 | 620 | 2 | 1 | 1 |
| TRUNG | DN03 | 500 | 3 | 3 | 2 |
| TRUNG | DN04 | 300 | 4 | 4 | 3 |

**Chi tiết quyết định kết quả:** ở `ROW_NUMBER()` có thêm `store_id ASC` làm tiêu chí phụ, nên HN02 đứng trước HN03 và DN01 đứng trước DN02 khi bằng doanh thu. Trong `RANK()` và `DENSE_RANK()`, **chỉ doanh thu** được dùng làm tiêu chí xếp hạng; nếu thêm `store_id` vào `ORDER BY` của hai hàm đó, các hàng bằng tiền nhưng khác mã sẽ không còn là *peers*, khiến ý nghĩa đồng hạng biến mất.

Nếu không có tiêu chí phụ duy nhất trong `ROW_NUMBER()`, hệ thống **không bảo đảm** cửa hàng nào trong nhóm đồng tiền được chọn ở vị trí thứ hai qua các lần chạy. Tiêu chí phụ có thể là `store_id` ổn định hoặc quy tắc kinh doanh khác được duyệt; không nên dùng sự “ổn định tình cờ” của thứ tự vật lý trong bảng.

## 6. Chọn Top N theo từng khu vực và xử lý đồng hạng

Giả sử lãnh đạo yêu cầu **Top 2**. Có ít nhất ba chính sách chính đáng:

| Chính sách | Điều kiện lọc sau khi xếp hạng | Đặc điểm |
|---|---|---|
| **Đúng 2 cửa hàng/khu vực** | `row_no <= 2` | Mỗi vùng đủ dữ liệu có đúng hai hàng; đồng điểm phải có quy tắc ưu tiên phụ. |
| **Top 2 vị trí, giữ đồng hạng** | `rank_no <= 2` | Có thể hơn hai cửa hàng; hạng có thể bị khuyết sau đồng hạng. |
| **Hai mức doanh thu cao nhất** | `dense_rank_no <= 2` | Bao gồm mọi cửa hàng thuộc hai **mức giá trị doanh thu phân biệt** cao nhất. |

Ví dụ, với **Bắc**, `ROW_NUMBER <= 2` chọn HN01, HN02. Cả `RANK <= 2` và `DENSE_RANK <= 2` đều chọn HN01, HN02, HN03 vì HN02 và HN03 cùng đứng hạng 2.

Với **Trung**, hai cửa hàng DN01 và DN02 cùng đứng hạng 1: `RANK <= 2` chỉ chọn **DN01, DN02** (hạng kế tiếp là 3), còn `DENSE_RANK <= 2` chọn cả **DN03** vì đây là mức doanh thu phân biệt cao thứ hai.

### SQL chọn đúng N dòng

Khi đã có CTE `ranked` như mục 5, truy vấn cuối:

~~~sql
SELECT region_code, store_id, revenue_m_vnd, row_no
FROM ranked
WHERE row_no <= 2
ORDER BY region_code, row_no;
~~~

Đoạn này là **phần SELECT cuối** và cần chạy cùng hai CTE `store_revenue`, `ranked` đã nêu ở mục 5. Kết quả đúng hai hàng cho mỗi khu vực có ít nhất hai cửa hàng: Bắc HN01/HN02, Nam SG01/SG02, Trung DN01/DN02.

### SQL chọn các cửa hàng đồng hạng

~~~sql
SELECT region_code, store_id, revenue_m_vnd, rank_no
FROM ranked
WHERE rank_no <= 2
ORDER BY region_code, rank_no, store_id;
~~~

Khi dùng cùng CTE ở mục 5, truy vấn có **8 dòng**: 3 cửa hàng Bắc, 3 cửa hàng Nam, 2 cửa hàng Trung. Nếu chọn `dense_rank_no <= 2` thì có **9 dòng**, vì Trung thêm DN03. Phải ghi chính sách này trên dashboard; một bảng “Top 2” hiển thị ba cửa hàng mà không giải thích thường khiến người xem nghĩ báo cáo bị lỗi.

**Top N có điều kiện** cũng cần quyết định xử lý nhóm chỉ có một cửa hàng: thường hiển thị một hàng thay vì tự thêm dòng giả để đủ N. Với các vùng có doanh thu NULL hoặc không giao dịch, cần chính sách riêng ở mục 9.

## 7. Bổ sung tỷ trọng khu vực và tổng doanh thu lũy kế

Bảng xếp hạng không chỉ trả lời “ai đứng đầu” mà còn giúp thấy **độ tập trung doanh thu**. Tỷ trọng mỗi cửa hàng trong khu vực là:

~~~text
Tỷ trọng doanh thu trong khu vực
    = doanh thu cửa hàng / tổng doanh thu của cùng khu vực × 100%
~~~

Hàm cửa sổ `SUM(...) OVER (PARTITION BY region_code)` tính tổng khu vực mà **vẫn giữ một dòng cho mỗi cửa hàng**. Khác với một `SUM` có `GROUP BY` chỉ trả về một dòng cho mỗi vùng, tổng cửa sổ có thể xuất hiện cạnh từng dòng để tính tỷ trọng.

### Ví dụ chạy trực tiếp trên bảng đã tổng hợp

~~~sql
-- store_revenue là CTE đã tạo trong mục 5
SELECT
    region_code,
    store_id,
    revenue_m_vnd,
    SUM(revenue_m_vnd) OVER (
        PARTITION BY region_code
    ) AS region_total_m_vnd,
    ROUND(
        100 * revenue_m_vnd
        / NULLIF(
            SUM(revenue_m_vnd) OVER (PARTITION BY region_code), 0
        ),
        2
    ) AS share_pct,
    SUM(revenue_m_vnd) OVER (
        PARTITION BY region_code
        ORDER BY revenue_m_vnd DESC, store_id ASC
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_m_vnd
FROM store_revenue
ORDER BY region_code, revenue_m_vnd DESC, store_id;
~~~

Phần này cũng là truy vấn sử dụng CTE `store_revenue` tại mục 5. Với **Bắc**, tổng khu vực là 3.000 triệu VND: HN01 đóng góp **900/3.000 = 30%**; HN02 đóng góp **750/3.000 = 25%**. Lũy kế doanh thu theo thứ tự đã xác định là **900, 1.650, 2.400, 3.000** triệu VND. Với **Nam**, tổng là 3.800 triệu VND; với **Trung**, tổng là 2.040 triệu VND.

Điều kiện `NULLIF(..., 0)` tránh lỗi chia cho 0. Chính sách nghiệp vụ phải quy định phần trăm của khu vực tổng doanh thu bằng 0 là **không xác định (NULL)** hay một cách hiển thị khác; không tự diễn giải nó thành 0%.

**Chú ý khung cửa sổ (*window frame*):** `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` tạo tổng lũy kế **theo từng hàng** trong thứ tự `revenue DESC, store_id ASC` đã được xác định. Nếu dùng cách mặc định dựa trên `RANGE` ở một số hệ quản trị, các hàng cùng doanh thu có thể được cộng vào cùng nhóm và nhảy lũy kế một lần. Cần chọn `ROWS` hay cách gộp đồng hạng theo mục tiêu biểu đồ, không chỉ dựa vào giá trị mặc định.

### Tỷ trọng của Top N trong khu vực

Khi chọn đúng **hai cửa hàng** theo `ROW_NUMBER` trong mỗi vùng:

| Khu vực | Top 2 theo ROW_NUMBER | Tổng Top 2 (triệu VND) | Tổng vùng (triệu VND) | Tỷ trọng |
|---|---|---:|---:|---:|
| Bắc | HN01, HN02 | 1.650 | 3.000 | **55,00%** |
| Nam | SG01, SG02 | 2.050 | 3.800 | **53,95%** |
| Trung | DN01, DN02 | 1.240 | 2.040 | **60,78%** |

Muốn tính tỷ trọng Top N đúng, cần giữ **tổng khu vực trước khi lọc Top N**. Nếu lọc còn hai cửa hàng rồi mới tính `SUM(...) OVER (PARTITION BY region_code)`, mẫu số chỉ gồm hai cửa hàng được chọn và tỷ trọng sẽ luôn thành 100% của tập đã lọc, không còn là tỷ trọng trong toàn khu vực.

## 8. Xếp hạng theo khu vực *và* theo kỳ thời gian

Nhiều báo cáo theo dõi sự thay đổi thứ hạng hàng tháng. Khi đó grain phải là **một tháng × một khu vực × một cửa hàng**, còn `PARTITION BY` gồm **cả tháng lẫn khu vực**:

~~~sql
WITH monthly_store_revenue AS (
    SELECT
        DATE_TRUNC('month', f.business_date)::date AS month_start,
        s.region_code,
        f.store_id,
        SUM(f.net_amount_vnd) AS net_revenue_vnd
    FROM fact_sales_order AS f
    JOIN dim_store AS s
        ON s.store_id = f.store_id
    WHERE f.business_date >= DATE '2026-04-01'
      AND f.business_date < DATE '2026-07-01'
      AND f.order_status = 'PAID'
    GROUP BY 1, 2, 3
),
monthly_ranked AS (
    SELECT
        month_start,
        region_code,
        store_id,
        net_revenue_vnd,
        ROW_NUMBER() OVER (
            PARTITION BY month_start, region_code
            ORDER BY net_revenue_vnd DESC, store_id ASC
        ) AS row_no,
        RANK() OVER (
            PARTITION BY month_start, region_code
            ORDER BY net_revenue_vnd DESC
        ) AS revenue_rank
    FROM monthly_store_revenue
)
SELECT *
FROM monthly_ranked
WHERE row_no <= 3
ORDER BY month_start, region_code, row_no;
~~~

Truy vấn này tạo **Top 3 từng khu vực trong từng tháng**, trong phạm vi dữ liệu được lọc. Nếu `PARTITION BY region_code` mà bỏ `month_start`, các tháng sẽ cùng cạnh tranh một bảng hạng, khiến thứ hạng tháng 4 có thể bị ảnh hưởng bởi doanh thu tháng 5 và 6.

Các bảng `fact_sales_order` và `dim_store` ở đây là **schema giả định**; cần đổi tên trường cho đúng dữ liệu thật và đảm bảo dimension có một hàng hợp lệ cho mỗi cửa hàng tại kỳ cần báo cáo.

### Xếp hạng khi cần xét điều kiện tối thiểu

Có thể chỉ xếp cửa hàng có ít nhất 10 đơn hợp lệ trong tháng. Hãy đưa `COUNT(*) AS paid_orders` vào CTE tổng hợp rồi **lọc `paid_orders >= 10` trước bước xếp hạng**. Nếu lọc sau khi đã xếp hạng, cửa hàng loại khỏi danh sách vẫn chiếm một vị trí, khiến kết quả Top N của tập đủ điều kiện sai.

Điều này cũng áp dụng với cửa hàng mới mở, nhóm sản phẩm hoặc phân khúc khách hàng: xác định **tập đủ điều kiện** và thứ tự kiểm tra trước khi tính hạng, giải thích rõ trên dashboard.

## 9. Những quyết định về dữ liệu cần xử lý trước khi phát hành

| Tình huống | Rủi ro nếu không xử lý | Quy tắc cần xác định |
|---|---|---|
| Cửa hàng không có đơn trong tháng | Không xuất hiện trong fact giao dịch; bảng hạng chỉ có nơi phát sinh đơn | Nếu cần đủ danh sách cửa hàng, xây bộ khung từ danh sách cửa hàng đang hoạt động rồi `LEFT JOIN` tổng doanh thu, chỉ `COALESCE` thiếu thành 0 khi xác nhận nghĩa của nó. |
| Doanh thu bằng 0 hoặc âm | Xếp cuối, tỷ trọng có thể âm hoặc tổng khu vực bằng 0 | Cho phép theo nghiệp vụ (hoàn/điều chỉnh) hay cách ly lỗi; không tự loại bản ghi âm. |
| Cửa hàng chưa xác định khu vực | Bị rơi khỏi bảng khi `INNER JOIN` với dimension | Theo dõi tỷ lệ không ghép được khóa, bổ sung nhóm “Chưa phân loại” hoặc cách xử lý được duyệt. |
| Cửa hàng chuyển khu vực giữa hai tháng | Thứ hạng lịch sử có thể thay đổi theo phân loại hiện tại | Chốt dùng khu vực tại thời điểm giao dịch hay khu vực hiện tại; với dữ liệu lịch sử có thể cần SCD Type 2. |
| Hai hoặc nhiều cửa hàng cùng doanh thu | Cách chọn Top N khác nhau tùy hàm | Chốt chính sách đồng hạng và tiêu chí phụ được phê duyệt. |
| Bản ghi trùng hoặc nhiều dòng hàng/đơn | Doanh thu của một cửa hàng bị nhân lên | Xác định grain và khóa chống trùng trước khi tổng hợp; tránh join fact chi tiết không có kiểm soát. |
| Giao dịch hoàn tiền/đến muộn sau kỳ chốt | Hạng tháng cũ thay đổi không giải thích được | Chốt as-of, phiên bản báo cáo, quy tắc hồi tố hoặc restatement. |
| Hai cửa hàng có tên giống nhau | Gộp nhầm nếu GROUP BY tên hiển thị | Group/rank bằng khóa `store_id`; tên chỉ để trình bày. |

**Khác biệt giữa “không giao dịch” và “thiếu dữ liệu”:** một cửa hàng có **0 doanh thu thực** và một cửa hàng bị **mất toàn bộ dữ liệu** không thể cùng được gán 0 mà không có dấu trạng thái. Tỷ lệ đầy đủ, số bản ghi đến muộn và khả năng đối soát là các điều kiện cần trước khi tuyên bố bảng hạng chính thức.

Ngoài ra, khi **tổng doanh thu khu vực âm hoặc rất thấp**, tỷ trọng doanh thu theo công thức thông thường có thể khó diễn giải như “đóng góp thị phần”; nên công bố rõ đây là tỷ trọng đại số trên số thuần và kiểm tra có cần KPI khác cho nhu cầu quản trị.

## 10. Kiểm thử tính đúng và hiệu năng của truy vấn xếp hạng

### Kiểm tra logic

1. **Khóa và grain:** sau bước tổng hợp, mỗi `(period, region_code, store_id)` chỉ có một hàng; sự kiện lặp không làm tăng doanh thu.
2. **Đối soát tổng:** tổng doanh thu các cửa hàng theo một khu vực bằng tổng nguồn chuẩn của cùng kỳ, cùng cách xác định khu vực và cùng trạng thái dữ liệu.
3. **Thứ hạng bắt đầu lại:** mỗi khu vực có hạng đầu tiên bằng 1; bảng hạng tháng này không ảnh hưởng tháng khác.
4. **Đồng hạng đúng chính sách:** HN02/HN03 cùng `RANK = 2`; DN01/DN02 cùng `RANK = 1`; `ROW_NUMBER` được xác định ổn định bởi khóa phụ.
5. **Top N:** với đủ hai cửa hàng mỗi vùng, `row_no <= 2` có đúng hai dòng/vùng; `rank_no <= 2` có thể nhiều hơn.
6. **Tỷ trọng:** mẫu số được tính **trước khi chọn Top N**; tỷ trọng toàn bộ cửa hàng của từng vùng cộng xấp xỉ 100% nếu tổng vùng dương và không bị làm tròn quá sớm.
7. **Các trường hợp biên:** vùng có một cửa hàng, doanh thu NULL, vùng doanh thu bằng 0, giao dịch hoàn, bảng trống, dữ liệu không khớp dimension, và vùng có nhiều cửa hàng đồng hạng.

### Kiểm tra hiệu năng

- **Lọc kỳ, trạng thái và phạm vi sớm** trên fact lớn; dùng partition theo ngày/khóa phù hợp nếu nền tảng có hỗ trợ và xác minh được pruning thực tế.
- **Tổng hợp đúng grain trước khi xếp hạng** để window function xử lý số cửa hàng, không phải hàng triệu đơn hoặc dòng hàng.
- Chỉ trả các trường cần thiết cho dashboard; cân nhắc lưu bảng tổng hợp doanh thu ngày/tháng theo cửa hàng khi nhiều báo cáo dùng chung.
- Dùng `EXPLAIN (ANALYZE, BUFFERS)` trên PostgreSQL trong môi trường thử nghiệm phù hợp để xem lượng dữ liệu quét, thao tác sort, spilling và thời gian thực thi; với hệ quản trị khác dùng công cụ execution plan tương ứng.
- Đảm bảo mô hình `dim_store` không có fanout. Một truy vấn chạy nhanh nhưng đếm đôi vẫn là truy vấn không phù hợp cho báo cáo.

Sắp xếp với `PARTITION BY` và `ORDER BY` có thể tốn tài nguyên khi số phân nhóm rất lớn. Đo với khối lượng thật trước khi thêm nhiều hàm cửa sổ hoặc tăng compute, và không coi một kết quả trên 12 hàng minh họa là bằng chứng hiệu năng sản xuất.

## 11. Trình bày kết quả trong Excel, Power BI, Tableau và Looker

**Bảng đầu ra nên có** `period`, `region_code`, `store_id`, `net_revenue_vnd`, `row_no`, `rank_no`, `dense_rank_no`, `region_total_vnd`, `share_pct`, `report_as_of_at` và `metric_version` khi cần truy vết số liệu đã công bố.

| Công cụ | Cách sử dụng | Điều cần kiểm soát |
|---|---|---|
| **Excel / Power Query** | Nạp bảng xếp hạng đã tạo tại SQL; PivotTable hoặc biểu đồ Top N theo khu vực. | Không cộng cột `region_total_vnd` lặp ở mọi cửa hàng; đảm bảo định dạng đơn vị và kỳ. |
| **Power BI** | Dùng bảng kết quả làm fact xếp hạng hoặc measure được định nghĩa nhất quán; slicer theo tháng/khu vực. | Nếu thứ hạng tính sẵn theo tháng, lọc thêm phân khúc sản phẩm không tự động tính lại đúng thứ hạng của phân khúc đó. |
| **Tableau** | Hiển thị bar chart cửa hàng theo `rank_no` và `net_revenue_vnd`, lọc Top N theo chính sách. | Các table calculation có phạm vi phân vùng khác truy vấn SQL; xác minh khi đổi chiều/đổi filter. |
| **Looker** | Định nghĩa khóa, measure và dimension xếp hạng tại mô hình ngữ nghĩa hoặc datamart SQL. | Tránh fanout khi join sang bảng chi tiết hoặc các dimension nhiều phiên bản. |

Một dashboard có thể hiển thị **Top 3 cửa hàng/khu vực**, **doanh thu từng cửa hàng**, **tỷ trọng khu vực** và **biến động thứ hạng so với tháng trước**. Nếu thứ hạng cần phản ứng với mọi bộ lọc tùy ý của người dùng, nên thiết kế truy vấn/measure tính hạng theo **ngữ cảnh lọc** thay vì dùng cố định một cột `rank_no` được tính cho toàn bộ sản phẩm.

Khi hiển thị các cửa hàng đồng hạng, nên ghi chính sách ngay trong chú thích: “Top 3 theo `RANK`, bao gồm tất cả cửa hàng đồng hạng”. Đồng thời nêu doanh thu được xếp theo **ngày kinh doanh**, kỳ đã chốt hay dữ liệu tạm tính, đơn vị tiền và thời điểm cập nhật gần nhất.

## 12. Bài tập tự thực hành và đáp án

Sử dụng đúng dữ liệu 12 cửa hàng ở mục 3. Mỗi cửa hàng thuộc một khu vực duy nhất, mỗi mức doanh thu đã là **tổng thuần tháng 6/2026**, đơn vị **triệu VND**, không thiếu dữ liệu hoặc bản ghi trùng. Khi cần đúng N dòng, ưu tiên `store_id ASC` nếu doanh thu bằng nhau.

**Yêu cầu:**

1. Viết hàm cửa sổ để có thứ hạng doanh thu **riêng từng khu vực**. Vì sao `PARTITION BY region_code` cần thiết?
2. Xác định `ROW_NUMBER`, `RANK`, `DENSE_RANK` của **HN03** và **DN03**; giải thích khác biệt.
3. Chọn **Top 2 theo ROW_NUMBER** và **Top 2 theo RANK**. Mỗi cách trả về bao nhiêu cửa hàng trên cả ba khu vực?
4. Tính tỷ trọng doanh thu của **HN01** trong Bắc và tổng/tỷ trọng của **hai cửa hàng đầu theo ROW_NUMBER** ở Nam.
5. Nếu muốn xếp hạng lại **theo từng tháng và từng khu vực**, cần thay `PARTITION BY` như thế nào? Nêu một kiểm tra để bảo đảm số tháng này không bị ảnh hưởng bởi tháng khác.

### Đáp án tự đối chiếu

| Câu | Đáp án |
|---|---|
| 1 | `RANK() OVER (PARTITION BY region_code ORDER BY revenue_m_vnd DESC)`; phân vùng giúp hạng bắt đầu lại từ 1 trong mỗi khu vực. |
| 2 — HN03 | `ROW_NUMBER = 3`, `RANK = 2`, `DENSE_RANK = 2`. HN02 cùng doanh thu nhưng đứng trước theo mã cửa hàng. |
| 2 — DN03 | `ROW_NUMBER = 3`, `RANK = 3`, `DENSE_RANK = 2`. DN01 và DN02 cùng hạng 1 khiến `RANK` bỏ vị trí 2. |
| 3 — Top 2 đúng hai dòng | **6 cửa hàng**: HN01, HN02, SG01, SG02, DN01, DN02. |
| 3 — Top 2 giữ đồng hạng | **8 cửa hàng**: HN01, HN02, HN03; SG01, SG02, SG03; DN01, DN02. |
| 4 — HN01 | 900 / 3.000 × 100 = **30,00%** doanh thu Bắc. |
| 4 — Hai cửa hàng đầu Nam | SG01 + SG02 = 1.100 + 950 = **2.050 triệu VND**; 2.050 / 3.800 × 100 ≈ **53,95%** doanh thu Nam. |
| 5 | Dùng `PARTITION BY month_start, region_code`; mỗi tháng-khu vực phải có hạng đầu bằng 1 và một hàng trên `month_start × region_code × store_id`. |

Nếu thay câu 3 bằng `DENSE_RANK <= 2`, kết quả là **9 cửa hàng** vì Trung bao gồm thêm DN03. Tổng doanh thu ba vùng phải là **3.000 + 3.800 + 2.040 = 8.840 triệu VND**; đây là phép đối soát đơn giản trước khi phân tích xếp hạng.

## 13. Ghi nhớ

Muốn lập bảng xếp hạng khu vực đúng trong SQL phân tích, trước hết phải **tổng hợp ở grain cửa hàng × khu vực × kỳ**, sau đó dùng `PARTITION BY` để tách nhóm và `ORDER BY` để định nghĩa giá trị xếp hạng. `ROW_NUMBER()` phù hợp khi cần đúng N dòng có tiêu chí phụ ổn định; `RANK()` giữ đồng hạng và có khoảng trống hạng; `DENSE_RANK()` giữ đồng hạng nhưng không bỏ số hạng. Các phép tính tỷ trọng, chọn Top N, lọc kỳ và xử lý dữ liệu đến muộn phải dùng cùng định nghĩa KPI để bảng xếp hạng phục vụ quyết định kinh doanh một cách đáng tin cậy.
