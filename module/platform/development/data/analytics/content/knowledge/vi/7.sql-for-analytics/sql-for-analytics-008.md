# Tính tỷ lệ chuyển đổi khi mẫu số bằng 0 hoặc chưa có dữ liệu

Trong **DATA_ANALYTICS**, việc chuyển một câu hỏi kinh doanh thành kế hoạch phân tích có căn cứ đòi hỏi chỉ số được tính và giải thích đúng trước khi dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc hay dự báo. Với SQL, một tình huống tưởng đơn giản nhưng dễ làm sai báo cáo là **tính tỷ lệ chuyển đổi khi mẫu số bằng 0, khi nhóm chưa có dòng dữ liệu, hoặc khi nguồn dữ liệu chưa hoàn tất**.

Đây là bài thuộc chương **SQL cho phân tích**. Ví dụ xuyên suốt sử dụng kênh truy cập và phiên gửi yêu cầu liên hệ trên **một nền tảng cho thuê giả định**. Các tên bảng, trạng thái, con số và mã SQL là minh họa để học cách thiết kế phép tính; khi áp dụng phải xác minh định nghĩa KPI và cấu trúc dữ liệu thực tế.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Viết đúng **tử số, mẫu số và đơn vị quan sát** của tỷ lệ chuyển đổi.
2. Phân biệt **0% quan sát được**, **tỷ lệ không xác định vì mẫu số bằng 0**, **thiếu bản ghi**, **thiếu giá trị** và **dữ liệu chưa hoàn chỉnh**.
3. Dùng `NULLIF`, `CASE`, `CAST`, `LEFT JOIN` và các phép tổng hợp trong SQL mà không âm thầm biến mọi trường hợp thành 0%.
4. Tạo bảng đối chiếu có cột **trạng thái dữ liệu**, từ đó giúp dashboard hiển thị `0%` và `N/A` đúng ngữ nghĩa.
5. Tránh tính sai mẫu số khi sự kiện lặp hoặc một kênh không có dữ liệu, và chọn cách tổng hợp tỷ lệ phù hợp.
6. Thiết kế các phép thử biên, kiểm tra tính hoàn chỉnh của nguồn và diễn giải kết quả thận trọng.

## 2. Công thức và đơn vị của tỷ lệ chuyển đổi

Giả sử KPI cần đo là **tỷ lệ phiên truy cập hợp lệ có ít nhất một yêu cầu liên hệ gửi thành công** trong chính phiên đó.

\[
\text{Conversion rate}
=\frac{\text{Số phiên hợp lệ có ít nhất 1 chuyển đổi}}
{\text{Tổng số phiên truy cập hợp lệ}}\times 100\%.
\]

Đặt:

- `N` = số **phiên hợp lệ có chuyển đổi** (*numerator*), đếm **mỗi phiên tối đa một lần**.
- `D` = tổng số **phiên hợp lệ đủ điều kiện đo** (*denominator*), **bao gồm cả phiên không chuyển đổi**.
- `p=N/D` = tỷ lệ dưới dạng số thập phân, ví dụ `0.05` tương đương `5%`.

Khi định nghĩa đúng, `N` và `D` là số đếm không âm, và **`0 ≤ N ≤ D`**. Điều kiện này **không áp dụng trực tiếp** nếu tử số là *số lần thực hiện hành động* còn mẫu số là *số phiên*, vì một phiên có thể phát sinh nhiều hành động. Trong bài, ta đã chốt tử số là **số phiên có chuyển đổi**, nên khi `N > D` phải kiểm tra dữ liệu hoặc công thức.

Tử số và mẫu số phải cùng **đơn vị**, **phạm vi** (kênh, thị trường, nền tảng), **kỳ đo**, **quy tắc loại trừ bot/test** và **mốc dữ liệu đã đầy đủ**. Nếu các định nghĩa không tương đương, kết quả của phép chia không phải KPI đã định.

## 3. Bốn ý nghĩa khác nhau của “không có chuyển đổi”

| Tình huống | Tử số `N` | Mẫu số `D` | Tỷ lệ nên trả về | Diễn giải đúng |
| --- | ---: | ---: | --- | --- |
| Có người/phiên đủ điều kiện, nhưng không ai chuyển đổi | 0 | 100 | **0%** | Quan sát được 100 phiên và không có chuyển đổi nào. |
| Không có phiên đủ điều kiện, nguồn đã được xác minh đầy đủ | 0 | 0 | **`NULL` / N/A** | Không có cơ sở để tính xác suất chuyển đổi; **không** nói “hiệu suất 0%”. |
| Không có bản ghi KPI cho kênh/kỳ được kỳ vọng | — | — | **`NULL` / chưa xác minh** | Không biết đó là không phát sinh lưu lượng hay pipeline bị thiếu; cần kiểm tra nguồn. |
| Có dữ liệu bất nhất | 2 | 0 | **`NULL` / lỗi** | Tử số lớn hơn mẫu số không phù hợp với KPI theo phiên; phải điều tra. |

Một tình huống riêng cũng thường gặp là **`D = 80` nhưng `N = NULL`**. Khi đó thiếu tử số, **không** được coi là 0 chuyển đổi. Nếu thật sự có đủ dữ liệu sự kiện và đã xác minh không có chuyển đổi, phải biểu diễn `N = 0`; nếu chưa biết, giữ `NULL` hoặc gắn trạng thái **thiếu giá trị**.

### 3.1. Vì sao 0/0 không bằng 0%?

Trong toán học, thương `0/0` **không xác định**. Tỷ lệ chuyển đổi là một tỷ trọng **trên những đơn vị đủ điều kiện đã được quan sát**; khi mẫu số không có đơn vị nào, không thể suy ra tỷ lệ của nhóm đó là 0, 5 hay 100%.

Trong SQL, cách biểu diễn phù hợp là **`NULL` cho kết quả tỷ lệ**, kèm trạng thái `NO_ELIGIBLE` (không có đơn vị đủ điều kiện) nếu dữ liệu đã hoàn chỉnh. Phần hiển thị có thể ghi **“N/A — không có phiên đủ điều kiện”** để người đọc không hiểu nhầm.

### 3.2. Khi chưa có dữ liệu, không nên suy diễn từ con số 0

Một bảng fact không có dòng cho ngày 10-11 có thể do **không có phiên**, do **dữ liệu đến muộn**, do **ETL lỗi**, hoặc do **bộ lọc/scope sai**. Nếu chưa xác minh dữ liệu đầy đủ, việc điền `0` vào mẫu số và hiển thị 0% biến **thiếu thông tin** thành một **kết luận định lượng giả**.

**Quy tắc quyết định:**

1. **Đã xác minh nguồn hoàn chỉnh + thực sự 0 phiên:** mẫu số bằng 0; tỷ lệ `NULL`, trạng thái `NO_ELIGIBLE`.
2. **Thiếu bản ghi hoặc chưa có xác nhận nguồn:** tỷ lệ `NULL`, trạng thái `NO_METRICS_ROW` hoặc `INCOMPLETE_SOURCE`.
3. **Có ít nhất một phiên + đã ghi nhận đầy đủ và 0 chuyển đổi:** tỷ lệ **0%**, trạng thái `VALID`.
4. **Số đếm mâu thuẫn:** tỷ lệ `NULL`, trạng thái `INVALID_COUNTS`; không làm tròn hay ép về khoảng 0–100%.

## 4. Dữ liệu minh họa: sáu kênh, sáu trường hợp

Giả sử cần báo cáo **tỷ lệ phiên gửi liên hệ thành công trong ngày 03-11-2026 theo UTC**. Tập kênh được kỳ vọng có trong báo cáo gồm `organic`, `paid`, `partner`, `referral`, `email` và `social`.

| Kênh | `eligible_sessions` | `converted_sessions` | Ý nghĩa |
| --- | ---: | ---: | --- |
| organic | 200 | 10 | Đủ điều kiện tính, tỷ lệ 5%. |
| paid | 100 | 0 | Đủ điều kiện tính, tỷ lệ 0%. |
| partner | 0 | 0 | Đã ghi một dòng số liệu 0/0; cần xác minh đó thực sự là ngày không có phiên. |
| referral | *Không có dòng KPI* | *Không có dòng KPI* | Chưa biết có lưu lượng hay thiếu dữ liệu. |
| email | 0 | 2 | Dữ liệu không hợp lệ theo định nghĩa tử/mẫu theo phiên. |
| social | 80 | `NULL` | Có mẫu số nhưng chưa có giá trị tử số. |

Trong ví dụ SQL bên dưới, **`partner` được giả định đã được xác minh là thực sự không có phiên**, nên gắn `NO_ELIGIBLE`. Việc có một dòng 0/0 **tự nó chưa chứng minh** nguồn hoàn chỉnh; đây là điều kiện nghiệp vụ phải được kiểm tra bên ngoài phép chia.

Một báo cáo phù hợp sẽ có các cột **kênh, tử số, mẫu số, trạng thái và tỷ lệ**; không chỉ có cột tỷ lệ.

## 5. Ba cách viết SQL và giới hạn của từng cách

### 5.1. Phép chia trực tiếp: không an toàn

~~~sql
-- KHÔNG nên dùng khi mẫu số có thể là 0 hoặc NULL.
SELECT
    channel,
    converted_sessions / eligible_sessions AS conversion_rate
FROM daily_channel_metrics;
~~~

Tùy hệ quản trị, phép chia cho 0 có thể **báo lỗi** hoặc trả về giá trị không sử dụng được. Nếu cả hai cột là **kiểu nguyên**, một số hệ quản trị thực hiện **chia số nguyên**, khiến `10 / 200` thành `0` thay vì `0.05`. SQL cần bảo đảm **phép chia thập phân**.

### 5.2. `NULLIF`: bảo vệ phép chia cho 0

~~~sql
SELECT
    channel,
    CAST(converted_sessions AS DECIMAL(18, 6))
        / NULLIF(eligible_sessions, 0) AS conversion_rate
FROM daily_channel_metrics;
~~~

`NULLIF(x, 0)` trả về `NULL` khi `x = 0`; phép chia cho `NULL` trả về `NULL` thay vì cố chia cho 0. Điều này **tránh lỗi kỹ thuật** và giữ giá trị tỷ lệ không xác định khi `D = 0`.

Nhưng `NULLIF` **chưa đủ** để giải thích dữ liệu: `0/0`, `2/0` hay `NULL/80` đều có thể cho **`NULL`**, dù ý nghĩa và hành động xử lý hoàn toàn khác nhau. Nếu nhóm `referral` **không có dòng nào**, truy vấn trên bảng metrics còn có thể **không trả dòng cho nhóm đó**.

### 5.3. `CASE`: biểu diễn tình huống và kiểm tra hợp lệ

~~~sql
CASE
    WHEN eligible_sessions IS NULL OR converted_sessions IS NULL
        THEN NULL
    WHEN eligible_sessions < 0 OR converted_sessions < 0
         OR converted_sessions > eligible_sessions
        THEN NULL
    WHEN eligible_sessions = 0
        THEN NULL
    ELSE
        ROUND(
            100.0 * converted_sessions
            / NULLIF(eligible_sessions, 0),
            2
        )
END AS conversion_rate_pct
~~~

Giá trị trả về ở nhánh `ELSE` là **đơn vị phần trăm**: `10/200 × 100 = 5.00`, tức **5,00%**. Nếu lưu tỷ lệ dưới dạng thập phân, **bỏ nhân 100** và đặt tên cột khác (ví dụ `conversion_rate_ratio`) để không lẫn giữa `0.05` và `5.00`.

Một `CASE` chỉ trả về số hoặc `NULL` vẫn chưa đủ cho báo cáo có trách nhiệm; hãy thêm **cột trạng thái** để giải thích vì sao một giá trị không được tính.

## 6. Truy vấn SQL hoàn chỉnh: bảo toàn cả nhóm không có dòng dữ liệu

Truy vấn sau **tự chứa**, dùng các CTE và `UNION ALL` phổ biến trong SQL. Tên dữ liệu và số đếm chỉ để học. Cú pháp `DECIMAL`/`ROUND` có thể cần điều chỉnh theo hệ quản trị (PostgreSQL, BigQuery, SQL Server, Snowflake, SQLite...), nhưng logic phân loại không phụ thuộc nhà cung cấp.

~~~sql
WITH channels AS (
    -- Danh mục nhóm kỳ vọng; độc lập với bảng fact.
    SELECT 'organic' AS channel
    UNION ALL SELECT 'paid'
    UNION ALL SELECT 'partner'
    UNION ALL SELECT 'referral'
    UNION ALL SELECT 'email'
    UNION ALL SELECT 'social'
),
daily_channel_metrics AS (
    -- Snapshot giả định cho một ngày đã được chốt theo UTC.
    SELECT 'organic' AS channel, 200 AS eligible_sessions,
           10 AS converted_sessions
    UNION ALL SELECT 'paid',    100, 0
    UNION ALL SELECT 'partner',   0, 0
    -- Không có dòng 'referral': cố tình mô phỏng thiếu bản ghi.
    UNION ALL SELECT 'email',     0, 2
    UNION ALL SELECT 'social',   80, CAST(NULL AS INTEGER)
),
joined AS (
    SELECT
        c.channel,
        m.channel AS matched_channel,
        m.eligible_sessions,
        m.converted_sessions
    FROM channels AS c
    LEFT JOIN daily_channel_metrics AS m
        ON m.channel = c.channel
),
classified AS (
    SELECT
        channel,
        eligible_sessions,
        converted_sessions,
        CASE
            WHEN matched_channel IS NULL
                THEN 'NO_METRICS_ROW'
            WHEN eligible_sessions IS NULL
              OR converted_sessions IS NULL
                THEN 'MISSING_VALUE'
            WHEN eligible_sessions < 0
              OR converted_sessions < 0
              OR converted_sessions > eligible_sessions
                THEN 'INVALID_COUNTS'
            WHEN eligible_sessions = 0
                THEN 'NO_ELIGIBLE'
            ELSE 'VALID'
        END AS metric_status
    FROM joined
)
SELECT
    channel,
    eligible_sessions,
    converted_sessions,
    metric_status,
    CASE
        WHEN metric_status = 'VALID'
            THEN ROUND(
                100.0 * CAST(converted_sessions AS DECIMAL(18, 6))
                / NULLIF(eligible_sessions, 0),
                2
            )
        ELSE CAST(NULL AS DECIMAL(18, 2))
    END AS conversion_rate_pct
FROM classified
ORDER BY channel;
~~~

**Kết quả kỳ vọng của ví dụ:**

| channel | eligible_sessions | converted_sessions | metric_status | conversion_rate_pct |
| --- | ---: | ---: | --- | ---: |
| email | 0 | 2 | `INVALID_COUNTS` | `NULL` |
| organic | 200 | 10 | `VALID` | 5,00 |
| paid | 100 | 0 | `VALID` | 0,00 |
| partner | 0 | 0 | `NO_ELIGIBLE` | `NULL` |
| referral | `NULL` | `NULL` | `NO_METRICS_ROW` | `NULL` |
| social | 80 | `NULL` | `MISSING_VALUE` | `NULL` |

**Giải thích quan trọng:**

- `paid` hiển thị **0,00%** vì có **100 phiên hợp lệ**, không phiên nào chuyển đổi.
- `partner` hiển thị **N/A** vì **0 phiên hợp lệ**; không dùng 0% để mô tả một phép chia không xác định.
- `referral` hiển thị **chưa có dòng KPI** vì nhờ `LEFT JOIN` với danh mục kênh mà dòng này vẫn xuất hiện. Không tự đổi hai `NULL` thành 0.
- `email` bị gắn cờ **bất nhất**, không âm thầm tạo tỷ lệ vô hạn hoặc 0%.
- `social` có mẫu số 80 nhưng thiếu tử số; không nên giả định rằng 80 phiên này đều không chuyển đổi.

**Tiền đề phải giữ:** bảng `daily_channel_metrics` phải **có tối đa một dòng mỗi kênh mỗi ngày** trong phạm vi được chốt. Nếu một kênh có nhiều dòng, phép `LEFT JOIN` sẽ tạo thêm dòng và có thể dẫn đến báo cáo sai. Kiểm tra uniqueness trước, hoặc tổng hợp từ các phân vùng chi tiết theo đúng khóa `(date, channel)`.

## 7. Dòng dữ liệu vắng mặt không giống với giá trị 0

Đây là một khác biệt SQL rất quan trọng:

~~~sql
-- Giả sử không có phiên nào trong ngày/kênh đang lọc.
SELECT COUNT(*) AS n
FROM sessions
WHERE channel = 'partner' AND session_date = DATE '2026-11-03';
-- Trả về MỘT dòng với n = 0.

SELECT channel, COUNT(*) AS n
FROM sessions
WHERE channel = 'partner' AND session_date = DATE '2026-11-03'
GROUP BY channel;
-- Không có dòng kết quả nào cho partner.
~~~

Lệnh tổng hợp **không có `GROUP BY`** thường trả một dòng `COUNT(*) = 0` khi tập lọc rỗng. Khi dùng `GROUP BY channel`, không có bản ghi đầu vào cho một kênh thì **không sinh ra nhóm/kết quả**. Hai truy vấn không mâu thuẫn: chúng có cách tạo tập kết quả khác nhau.

Để dashboard hiển thị **mọi nhóm kỳ vọng**, tạo một **bảng scaffold** gồm ngày × kênh, rồi `LEFT JOIN` với bảng metric. Nhưng scaffold **chỉ bảo toàn hàng**, không chứng minh dữ liệu đã nạp đầy đủ. Quyết định xem không có phiên thật hay nguồn bị thiếu cần thêm metadata về **độ phủ và pipeline**.

### 7.1. `COUNT(*)` so với `COUNT(column)` khi `LEFT JOIN`

Giả sử một kênh tồn tại trong danh mục nhưng không có phiên:

~~~sql
SELECT
    c.channel,
    COUNT(*) AS joined_rows,
    COUNT(s.session_id) AS real_sessions
FROM channels AS c
LEFT JOIN sessions AS s
    ON s.channel = c.channel
   AND s.session_date = DATE '2026-11-03'
GROUP BY c.channel;
~~~

Nếu không có phiên `partner`, `LEFT JOIN` vẫn tạo **một hàng placeholder** chứa khóa của `channels` và các cột `sessions` bằng `NULL`. Khi đó **`COUNT(*) = 1`**, còn **`COUNT(s.session_id) = 0`**. Đếm số phiên bằng `COUNT(*)` sau `LEFT JOIN` là lỗi rất phổ biến.

Tương tự, lọc bảng con bằng `WHERE s.session_date = ...` sau `LEFT JOIN` có thể loại bỏ hàng placeholder, làm `LEFT JOIN` hoạt động như một `INNER JOIN` đối với điều kiện đó. Đặt điều kiện cho bảng con trong **`ON`** nếu muốn giữ nhóm không có phiên.

### 7.2. `SUM` trên tập rỗng có thể trả `NULL`

~~~sql
SELECT
    COUNT(*) AS row_count,
    SUM(converted_flag) AS converted_sessions
FROM per_session
WHERE channel = 'partner';
-- Nếu tập rỗng: row_count = 0, SUM(...) = NULL.
~~~

Không nên xem mọi `NULL` từ `SUM` là “thiếu nguồn”. Khi tập hàng được biết là rỗng và nguồn đã được kiểm tra đầy đủ, có thể sử dụng **`COALESCE(SUM(...), 0)` cho số đếm**. Nhưng không áp dụng cùng thao tác **một cách vô điều kiện cho tỷ lệ**.

## 8. Tạo tử số và mẫu số đúng từ dữ liệu sự kiện

Nếu tính trực tiếp từ event `contact_submitted`, bạn chỉ thấy **phiên có event** và có nguy cơ bỏ mất **phiên không chuyển đổi**. Khi đó mẫu số bị nhỏ một cách giả tạo, khiến tỷ lệ tăng.

Để tính conversion rate theo phiên, hãy lấy **bảng phiên hợp lệ** làm tập nền, rồi xác định mỗi phiên có ít nhất một event chuyển đổi hợp lệ không. Ví dụ minh họa:

~~~sql
WITH per_session AS (
    SELECT
        s.session_id,
        s.channel,
        MAX(
            CASE
                WHEN e.event_name = 'contact_submitted'
                 AND e.is_success = 1
                    THEN 1
                ELSE 0
            END
        ) AS converted_flag
    FROM sessions AS s
    LEFT JOIN product_events AS e
        ON e.session_id = s.session_id
    WHERE s.is_valid = 1
      AND s.session_date = DATE '2026-11-03'
    GROUP BY s.session_id, s.channel
),
channel_counts AS (
    SELECT
        channel,
        COUNT(*) AS eligible_sessions,
        SUM(converted_flag) AS converted_sessions
    FROM per_session
    GROUP BY channel
)
SELECT
    channel,
    eligible_sessions,
    converted_sessions,
    ROUND(
        100.0 * converted_sessions
        / NULLIF(eligible_sessions, 0),
        2
    ) AS conversion_rate_pct
FROM channel_counts;
~~~

**Giả định của ví dụ SQL này:** bảng `sessions` chứa một hàng cho mỗi phiên hợp lệ, có `session_id` ổn định; `product_events` có `is_success` phù hợp định nghĩa nghiệp vụ, và dữ liệu đã được nạp đầy đủ. `MAX(CASE ...)` gộp nhiều event thành **một cờ chuyển đổi trên mỗi phiên**, tránh một phiên gửi hai lần bị tính thành hai phiên chuyển đổi.

Tuy nhiên, đây vẫn là **truy vấn cho các kênh có ít nhất một phiên**, vì `per_session` và `channel_counts` không sinh hàng cho các kênh trống. Muốn bảo toàn kênh `partner` hay `referral`, nối kết quả này với bảng scaffold như mục 6, sau khi xác minh tính hoàn chỉnh của bảng phiên.

**Kiểm tra thêm trước khi tin vào KPI:** `session_id` duy nhất? Có event bị trùng/đến trễ không? Event gửi thành công có phản ánh kết quả backend thật không? Kênh có thể thay đổi giữa các event của cùng phiên không? Ngày phân tích tính theo **ngày bắt đầu phiên** hay **ngày xảy ra chuyển đổi**? Nếu không chốt các điểm này, phép chia đúng cú pháp vẫn có thể tính **sai đối tượng**.

## 9. Xác định “đã có đủ dữ liệu” trước khi xử lý mẫu số

Với KPI theo ngày, tuần, cohort hay phiên bản, **thiếu dữ liệu** không được nhận diện chỉ từ `NULL`. Nên có một **cổng chất lượng dữ liệu** tách biệt:

| Kiểm tra | Câu hỏi | Hậu quả nếu chưa đạt |
| --- | --- | --- |
| Tính đầy đủ theo kỳ | Partition ngày/kênh đã được nạp và kết thúc chưa? | Không biết 0 phiên là 0 thật hay chưa nạp. |
| Event time và ingestion time | Các event đến trễ đã được xử lý đến watermark nào? | Nhóm mới có thể bị đánh giá chuyển đổi thấp giả tạo. |
| Định nghĩa chuyển đổi | Có thay đổi event, schema, quy tắc lọc, app version không? | Hai kỳ không so sánh được. |
| Mẫu số hợp lệ | Có bảng phiên/đơn vị cơ sở đầy đủ, không chỉ bảng chuyển đổi không? | Tỷ lệ có thể cao bất thường. |
| Đối soát nguồn | Số phiên và số event có khớp nguồn tin cậy hoặc bộ đếm đối chứng? | Cần tách vấn đề đo lường khỏi vấn đề hành vi. |
| Quy tắc thời gian | Các cohort đã đủ thời gian quan sát chuyển đổi chưa? | Không thể kết luận 0 chuyển đổi trong cửa sổ chưa kết thúc. |

Nếu có bảng theo dõi dữ liệu nguồn, hãy đặt ưu tiên kiểm tra **độ đầy đủ** lên trước phép chia. Ví dụ ý tưởng:

~~~sql
CASE
    WHEN source_is_complete IS NULL OR source_is_complete <> 1
        THEN 'INCOMPLETE_SOURCE'
    WHEN matched_metric_row IS NULL
        THEN 'NO_METRICS_ROW'
    WHEN eligible_sessions IS NULL OR converted_sessions IS NULL
        THEN 'MISSING_VALUE'
    WHEN eligible_sessions < 0 OR converted_sessions < 0
         OR converted_sessions > eligible_sessions
        THEN 'INVALID_COUNTS'
    WHEN eligible_sessions = 0
        THEN 'NO_ELIGIBLE'
    ELSE 'VALID'
END
~~~

Ở đây `source_is_complete` và `matched_metric_row` là **tên minh họa**, chỉ tồn tại nếu đội dữ liệu xây dựng một bảng trạng thái/đối soát phù hợp. Không tự tạo cờ `source_is_complete = 1` chỉ vì truy vấn chạy thành công. Nên kiểm tra **snapshot time**, kỳ đo và người sở hữu xác nhận.

### 9.1. Đặc biệt với KPI chuyển đổi trong 7 ngày

Nếu KPI là “người dùng đăng ký có chuyển đổi trong vòng 7 ngày”, **người đăng ký hôm qua chưa thể bị phân loại là không chuyển đổi sau 7 ngày**. Phải:

1. Chốt thời điểm bắt đầu và kết thúc: ví dụ `[registered_at, registered_at + 7 ngày)`.
2. Chỉ đưa vào KPI hoàn chỉnh những cohort đã đi qua toàn bộ cửa sổ và đã được xử lý độ trễ ghi nhận.
3. Phân biệt **không chuyển đổi sau khi đủ 7 ngày** với **chưa đủ 7 ngày quan sát**.
4. Nếu cần số tạm thời, gắn nhãn **provisional/incomplete**, không so trực tiếp với cohort đóng.

Điểm này cho thấy **mẫu số dương cũng chưa đảm bảo KPI có thể công bố**, nếu cửa sổ của tử số vẫn chưa hoàn tất.

## 10. Những lỗi SQL thường khiến dashboard hiển thị sai

| Mẫu truy vấn hoặc thao tác | Lỗi ngầm | Cách sửa |
| --- | --- | --- |
| `N / D` | Chia cho 0 hoặc chia số nguyên | Dùng kiểu thập phân và `NULLIF(D,0)`. |
| `COALESCE(N / NULLIF(D,0), 0)` | Đổi `0/0`, dữ liệu thiếu thành **0% giả** | Giữ `NULL` cho tỷ lệ không xác định; thêm cột trạng thái. |
| `COALESCE(D,0)` khi không có dòng metrics | Nhầm “chưa có dữ liệu” với “đã xác minh không có phiên” | Chỉ khẳng định 0 sau khi kiểm tra độ đầy đủ nguồn. |
| `COUNT(*)` sau `LEFT JOIN` | Đếm cả hàng placeholder | Dùng `COUNT(s.session_id)` cho số phiên thật. |
| `WHERE` lọc cột bảng phải sau `LEFT JOIN` | Loại nhóm không có bản ghi | Đưa bộ lọc bảng phải vào `ON` khi phù hợp. |
| Đếm event chuyển đổi thay vì phiên chuyển đổi | Một phiên nhiều event làm `N` lớn hơn thực tế | Gộp thành **một cờ trên mỗi phiên**, rồi cộng. |
| Tính tỷ lệ từ bảng chỉ có người đã chuyển đổi | Bỏ các đơn vị không chuyển đổi khỏi mẫu số | Bắt đầu từ population/`sessions` đủ điều kiện. |
| `AVG(conversion_rate_pct)` khi nhóm có mẫu số khác nhau | Trung bình không trọng số, có thể sai tỷ lệ toàn kỳ | Cộng tử số, cộng mẫu số rồi chia. |
| `WHERE conversion_rate_pct = 0` | Bỏ nhóm tỷ lệ `NULL`; dashboard có thể không thấy thiếu dữ liệu | Dùng `metric_status` và bộ lọc riêng cho `VALID` / không hợp lệ. |
| `COALESCE(NULL, '0%')` khi hiển thị | Che lấp lý do không tính được tỷ lệ | Hiển thị “N/A”, “thiếu dữ liệu”, “chưa đủ kỳ” theo trạng thái. |

### 10.1. Không tính tỷ lệ toàn kỳ bằng trung bình đơn giản

Giả sử hai ngày đã hoàn tất:

| Ngày | Phiên hợp lệ | Phiên chuyển đổi | Tỷ lệ |
| --- | ---: | ---: | ---: |
| Ngày A | 100 | 0 | 0% |
| Ngày B | 900 | 90 | 10% |

Lấy trung bình giản đơn hai tỷ lệ được `(0% + 10%)/2 = 5%`. Nhưng tỷ lệ cho **toàn bộ 1.000 phiên** phải là:

\[
\frac{0+90}{100+900}\times100\%=9\%.
\]

Truy vấn đúng:

~~~sql
SELECT
    SUM(converted_sessions) AS converted_sessions,
    SUM(eligible_sessions) AS eligible_sessions,
    CASE
        WHEN COUNT(*) = 0 OR COUNT(eligible_sessions) <> COUNT(*)
          OR COUNT(converted_sessions) <> COUNT(*)
          OR SUM(eligible_sessions) <= 0
          OR SUM(converted_sessions) < 0
          OR SUM(converted_sessions) > SUM(eligible_sessions)
            THEN NULL
        ELSE ROUND(
            100.0 * SUM(converted_sessions)
            / NULLIF(SUM(eligible_sessions), 0),
            2
        )
    END AS overall_rate_pct
FROM verified_daily_metrics
WHERE metric_status = 'VALID';
~~~

**Cảnh báo về bộ lọc trong ví dụ:** `verified_daily_metrics` được **giả định chỉ chứa các ngày/nhóm đã được xác nhận đủ dữ liệu**. Truy vấn lọc `VALID` sẽ cho tỷ lệ **trong các nhóm hợp lệ được bao gồm**, **không tự động đại diện cho toàn bộ sản phẩm** nếu còn những ngày/nhóm bị loại. Báo cáo phải nêu rõ số nhóm/kỳ bị loại và mức độ bao phủ; nếu thiếu một nhóm quan trọng, không nên công bố tỷ lệ toàn sản phẩm như thể hoàn chỉnh.

## 11. `NULL` là dữ liệu, không phải lỗi hiển thị

Trong SQL, `NULL` biểu diễn **giá trị chưa biết hoặc không có giá trị trong ngữ cảnh đó**, không phải số `0`:

- `NULL = 0` không cho kết quả TRUE; nó cho kết quả **UNKNOWN** theo logic ba giá trị.
- Dùng `IS NULL` và `IS NOT NULL` khi muốn kiểm tra giá trị thiếu.
- `COUNT(column)` **bỏ qua NULL**, còn `COUNT(*)` đếm các hàng.
- Các phép tính với `NULL` thường cho `NULL`, trừ khi dùng hàm/quy tắc khác.
- `SUM(column)` có thể bỏ qua dòng `NULL` và trả về một tổng trông hợp lý **dù thiếu dữ liệu**. Vì thế cần kiểm tra `COUNT(column)` so với tổng số dòng/kỳ kỳ vọng.

**Cách hiển thị có trách nhiệm** là giữ cột `conversion_rate_pct` ở kiểu **số hoặc NULL**, đồng thời cung cấp `metric_status`. Tầng trình bày có thể định dạng:

| Trạng thái | Hiển thị được khuyến nghị | Nên giải thích |
| --- | --- | --- |
| `VALID`, tỷ lệ = 0 | **0,00%** | Có mẫu số dương, không có chuyển đổi. |
| `VALID`, tỷ lệ > 0 | Ví dụ **5,00%** | Tỷ lệ quan sát trên nhóm hợp lệ. |
| `NO_ELIGIBLE` | **N/A — không có phiên** | `0/0` không phải 0%. |
| `NO_METRICS_ROW` | **Chưa có số liệu** | Cần xác minh dữ liệu nguồn hoặc phạm vi. |
| `MISSING_VALUE` | **Thiếu giá trị** | Tử số/mẫu số chưa biết. |
| `INVALID_COUNTS` | **Lỗi dữ liệu** | Số đếm vi phạm ràng buộc. |
| `INCOMPLETE_SOURCE` | **Dữ liệu chưa hoàn tất** | Không dùng để so sánh chính thức. |

Không cần tô màu hoặc đặt “0” vào ô trống để làm biểu đồ dễ đọc nếu điều đó khiến người xem hiểu sai tình trạng dữ liệu.

## 12. Kiểm thử biên và đối soát SQL

Khi triển khai một KPI dùng trong dashboard hay phân tích A/B, hãy có **bộ kiểm thử tối thiểu**:

| Trường hợp kiểm thử | `D` | `N` | Kỳ vọng |
| --- | ---: | ---: | --- |
| Chuyển đổi bình thường | 200 | 10 | `VALID`, 5% |
| Không có chuyển đổi | 100 | 0 | `VALID`, 0% |
| Không có phiên, nguồn đầy đủ | 0 | 0 | `NO_ELIGIBLE`, `NULL` |
| Sai số đếm | 0 | 2 | `INVALID_COUNTS`, `NULL` |
| Tử vượt mẫu | 10 | 11 | `INVALID_COUNTS`, `NULL` |
| Số âm | −1 | 0 | `INVALID_COUNTS`, `NULL` |
| Tử thiếu | 80 | `NULL` | `MISSING_VALUE`, `NULL` |
| Mẫu thiếu | `NULL` | 2 | `MISSING_VALUE`, `NULL` |
| Không có dòng metrics | — | — | `NO_METRICS_ROW`, `NULL` |
| Pipeline chưa xác nhận hoàn tất | bất kỳ | bất kỳ | `INCOMPLETE_SOURCE`, `NULL` hoặc không công bố |

Một cách kiểm tra số liệu đã tổng hợp:

~~~sql
SELECT
    COUNT(*) AS metric_rows,
    SUM(
        CASE
            WHEN eligible_sessions < 0
              OR converted_sessions < 0
              OR converted_sessions > eligible_sessions
                THEN 1
            ELSE 0
        END
    ) AS invalid_count_rows,
    SUM(
        CASE
            WHEN eligible_sessions IS NULL
              OR converted_sessions IS NULL
                THEN 1
            ELSE 0
        END
    ) AS missing_value_rows,
    SUM(
        CASE
            WHEN eligible_sessions = 0 AND converted_sessions = 0
                THEN 1
            ELSE 0
        END
    ) AS zero_exposure_rows
FROM daily_channel_metrics;
~~~

Chỉ kiểm thử `INVALID_COUNTS` không đủ: một ngày có `D = 1000` và `N = 0` vẫn hợp lệ về mặt toán nhưng có thể sai nếu event conversion bị mất. Cần đối soát số phiên với nguồn phiên, số conversion với giao dịch hoặc tracking tin cậy, trạng thái nạp dữ liệu, và so sánh biến động bất thường theo ngày/kênh/phiên bản.

## 13. Diễn giải kết quả: 0% vẫn có bất định

Một nhóm có `D = 100` và `N = 0` cho **tỷ lệ quan sát 0%**, nhưng không khẳng định xác suất chuyển đổi dài hạn của quần thể **đúng bằng 0**. Với mẫu ngẫu nhiên gồm các thử nghiệm độc lập và xác suất chuyển đổi ổn định, một quy tắc xấp xỉ thường được dùng để hình dung giới hạn trên một phía ở mức 95% khi quan sát 0 thành công là khoảng **`3/D`**, tức khoảng **3%** khi `D = 100`. Đây chỉ là trực giác xấp xỉ dưới các giả định thống kê, **không** là ngưỡng đảm bảo dùng cho mọi dữ liệu hành vi.

Ngược lại, với `D = 0`, không thể nói “khoảng tin cậy quanh tỷ lệ quan sát 0%” vì **không có tỷ lệ quan sát để làm tâm**. Nếu cần đánh giá tác động giữa các nhóm, nhà phân tích phải kiểm tra thiết kế thử nghiệm, đơn vị độc lập, kích thước mẫu, cách chọn khoảng tin cậy và quy tắc xử lý nhóm không có mẫu.

Với các cohort hoặc kênh không có dữ liệu, tránh xếp hạng `NO_ELIGIBLE` hoặc `NO_METRICS_ROW` cùng `VALID = 0%`. Một bảng xếp hạng có thể bị đảo ngược hoàn toàn nếu biến thiếu dữ liệu thành kết quả kém nhất.

## 14. Bài tập thực hành

Hãy tự giải trước khi mở phần tự đối chiếu. Sử dụng **các số liệu giả định trong bài**.

### Bài 1 — Phân loại các kênh

Với sáu kênh ở mục 4, hãy cho biết kênh nào có tỷ lệ **0%**, kênh nào có tỷ lệ **5%**, kênh nào **không được tính tỷ lệ**, và lý do riêng của từng kênh không được tính.

### Bài 2 — Tìm hai lỗi trong SQL

Giả sử một người viết:

~~~sql
SELECT
    channel,
    COALESCE(100 * converted_sessions / eligible_sessions, 0)
        AS conversion_rate_pct
FROM daily_channel_metrics;
~~~

Nêu **ít nhất ba** vấn đề có thể xảy ra. Viết lại biểu thức an toàn khi dữ liệu có `NULL` và `D = 0`, và giải thích vì sao phải thêm cột trạng thái.

### Bài 3 — Nhóm không có phiên

Một bảng `channels` chứa kênh `partner`, nhưng bảng `sessions` không có phiên nào của kênh đó trong ngày xét. Khi dùng `LEFT JOIN`, `COUNT(*)` và `COUNT(s.session_id)` cho kết quả khác nhau như thế nào? Khi nào có thể xác nhận đó là `NO_ELIGIBLE`, và khi nào phải để `INCOMPLETE_SOURCE` hoặc `NO_METRICS_ROW`?

### Bài 4 — Tỷ lệ gộp

Hai ngày có `D_1 = 100, N_1 = 0` và `D_2 = 900, N_2 = 90`. Tính trung bình giản đơn hai tỷ lệ ngày và tỷ lệ gộp đúng cho toàn bộ phiên. Nếu ngày thứ ba **chưa nạp xong**, có được gọi tỷ lệ hai ngày là “tỷ lệ toàn bộ ba ngày” không?

### Bài 5 — Cửa sổ quan sát

KPI là “người đăng ký gửi yêu cầu thành công trong 7 ngày”. Nhóm A đã có 14 ngày kể từ đăng ký, nhóm B mới đăng ký 2 ngày trước. B hiện có 0 người chuyển đổi. Vì sao không nên ghi tỷ lệ B là 0% của KPI 7 ngày đã hoàn tất? Nêu ít nhất hai cách báo cáo phù hợp.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1:** `organic`: 5% (`10/200`). `paid`: 0% (`0/100`). `partner`: `NO_ELIGIBLE` (`0/0`), tỷ lệ `NULL` khi nguồn đã xác minh hoàn chỉnh. `referral`: `NO_METRICS_ROW` vì không có bản ghi. `email`: `INVALID_COUNTS` vì `2 > 0`. `social`: `MISSING_VALUE` vì thiếu tử số. Bốn kênh sau không nên hiển thị số 0% giả.

**Bài 2:** (1) Có thể chia cho 0 trước khi `COALESCE` chạy; (2) phép chia số nguyên có thể làm mất phần thập phân; (3) `COALESCE(...,0)` che lấp mẫu số 0 và dữ liệu thiếu; (4) không phát hiện `N>D`; (5) không tạo dòng cho nhóm không có bản ghi. Biểu thức an toàn có thể dùng `CASE WHEN D > 0 AND N BETWEEN 0 AND D THEN 100.0*N/NULLIF(D,0) ELSE NULL END`, cộng `metric_status` và điều kiện nguồn đầy đủ. Nhiều hệ quản trị cần điều chỉnh cú pháp/kiểu số.

**Bài 3:** Nếu giữ kênh từ bảng trái, `COUNT(*) = 1` vì có hàng placeholder; `COUNT(s.session_id) = 0` nếu `session_id` không null ở mọi phiên thật. Chỉ xác nhận `NO_ELIGIBLE` khi bảng phiên và độ phủ ngày/kênh được xác minh đầy đủ; nếu chưa hoàn chỉnh thì báo tình trạng dữ liệu.

**Bài 4:** Trung bình giản đơn: `(0%+10%)/2=5%`. Tỷ lệ gộp: `(0+90)/(100+900)=9%`. Hai ngày không đại diện cho ngày thứ ba chưa có dữ liệu; chỉ được nói rõ “tỷ lệ hai ngày đã hoàn tất”.

**Bài 5:** Nhóm B mới có hai ngày theo dõi, chưa biết kết quả của toàn cửa sổ 7 ngày. Có thể **loại B khỏi KPI cohort đã đóng** cho tới khi đủ cửa sổ và độ trễ; hoặc công bố **tỷ lệ tạm thời tính đến ngày thứ 2**, gắn nhãn provisional và không so với KPI 7 ngày hoàn chỉnh của A.

</details>

## 15. Checklist trước khi công bố tỷ lệ chuyển đổi

- [ ] Chốt **đơn vị phân tích** (người dùng, phiên, yêu cầu), tử số, mẫu số và cửa sổ chuyển đổi.
- [ ] Xác định bảng mẫu số **bao gồm cả đơn vị không chuyển đổi**, không chỉ các event thành công.
- [ ] Dùng `NULLIF(D,0)` hoặc phép chia có điều kiện để tránh chia cho 0; dùng **kiểu thập phân**.
- [ ] Chỉ hiển thị **0%** khi **`D > 0, N = 0`** và dữ liệu đã hoàn tất.
- [ ] Giữ tỷ lệ **`NULL`/N/A** khi `D = 0`, khi giá trị thiếu, số đếm sai hoặc nguồn chưa đủ dữ liệu.
- [ ] Có **cột trạng thái** phân biệt `VALID`, `NO_ELIGIBLE`, `NO_METRICS_ROW`, `MISSING_VALUE`, `INVALID_COUNTS` và `INCOMPLETE_SOURCE`.
- [ ] Dùng `LEFT JOIN` với danh mục nhóm/kỳ khi cần hiển thị nhóm không phát sinh dòng; kiểm tra `COUNT(*)` và `COUNT(column)`.
- [ ] Kiểm tra grain, trùng khóa, tính đầy đủ nguồn và sự tương đương kỳ/kênh; không giả định hàng vắng mặt là 0.
- [ ] Gộp tỷ lệ bằng **tổng tử số / tổng mẫu số**, không lấy trung bình giản đơn các phần trăm.
- [ ] Báo quy mô mẫu số, độ bất định và giới hạn suy luận, nhất là khi KPI dùng cho A/B test hay quyết định kinh doanh.

## 16. Ghi nhớ

**0 chuyển đổi không nhất thiết đồng nghĩa với 0%:**

- **`N = 0, D > 0` và nguồn hoàn chỉnh:** tỷ lệ quan sát **0%**.
- **`N = 0, D = 0` và nguồn hoàn chỉnh:** tỷ lệ **không xác định**, trả `NULL` với nhãn **không có đơn vị đủ điều kiện**.
- **Thiếu dòng, thiếu giá trị, hoặc chưa hoàn tất cửa sổ/nguồn:** tỷ lệ **chưa đủ dữ liệu**, trả `NULL` và trạng thái phù hợp.
- **`N > D` hoặc số đếm âm** trong KPI chuyển đổi theo phiên: **dữ liệu hoặc định nghĩa bất nhất**, không công bố tỷ lệ như bình thường.

Viết SQL an toàn không chỉ là tránh lỗi chia cho 0. Mục tiêu quan trọng hơn là **giữ sự khác biệt giữa “đã quan sát thấy 0” và “chưa biết”**, bảo toàn đơn vị mẫu số và diễn giải trạng thái nguồn. Đây là nền tảng để các phân tích, kiểm định, thử nghiệm, phân khúc và dự báo trong DATA_ANALYTICS tạo ra khuyến nghị đáng tin cậy.
