# So sánh tháng liền trước bằng LAG khi có tháng không phát sinh giao dịch

## Mục tiêu học tập

Trong **SQL cho phân tích**, việc so sánh tháng này với tháng trước (month-over-month, viết tắt **MoM**) thường dùng hàm cửa sổ `LAG`. Tuy nhiên, `LAG` lấy giá trị ở **dòng đứng trước trong tập kết quả đã được sắp xếp**; nó không tự hiểu rằng hai dòng phải cách nhau đúng **một tháng lịch**. Khi tháng không phát sinh giao dịch bị vắng khỏi bảng tổng hợp, truy vấn nhìn qua có vẻ hợp lý vẫn có thể trả lời sai câu hỏi kinh doanh.

Sau bài học, bạn có thể:

1. Phân biệt **tháng liền trước theo lịch** với **tháng gần nhất có giao dịch**.
2. Giải thích vì sao `LAG` trên bảng tổng hợp thiếu tháng có thể tạo so sánh sai kỳ.
3. Tạo **dãy tháng liên tục (calendar spine/date spine)** trong PostgreSQL, nối dữ liệu giao dịch và điền **0 có điều kiện** cho tháng thực sự không phát sinh.
4. Tính đúng chênh lệch tuyệt đối, tăng trưởng MoM và xử lý **tháng đầu tiên**, **mẫu số bằng 0** và **dữ liệu chưa đầy đủ**.
5. Mở rộng kỹ thuật sang nhiều khu vực/kênh bằng `PARTITION BY`, kiểm tra tính liên tục, múi giờ, grain và tính tái lập của KPI.

Bài học thuộc module **DATA_ANALYTICS**: từ câu hỏi kinh doanh, xây dựng kế hoạch đo lường bằng SQL rồi có thể dùng Python hoặc R để khám phá xu hướng, phân khúc, kiểm định giả thuyết, phân tích thử nghiệm và dự báo. Một chuỗi tháng bị khuyết sẽ ảnh hưởng trực tiếp đến những bước phân tích tiếp theo.

## 1. Vấn đề: `LAG` có biết tháng nào bị thiếu không?

Giả sử trưởng nhóm kinh doanh hỏi:

> “Mỗi tháng số đơn thanh toán thành công tăng hay giảm bao nhiêu so với **tháng liền trước**? Kể cả tháng không có đơn, tôi vẫn muốn thấy tháng đó trên báo cáo.”

Nhóm phân tích có dữ liệu **giả định** về các đơn `paid` trong sáu tháng đầu năm 2026. Không có đơn `paid` nào trong tháng 2 và tháng 5; điều này **đã được đối soát với nguồn giao dịch**. Các giá trị tiền chỉ minh họa tổng giá trị đơn đã thanh toán, chưa xét hoàn tiền, phí hoặc quy tắc ghi nhận doanh thu kế toán.

| Tháng lịch | Số đơn `paid` | Tổng giá trị đơn `paid` (VND) |
|---|---:|---:|
| 01/2026 | 3 | 900.000 |
| 02/2026 | 0 | 0 |
| 03/2026 | 2 | 600.000 |
| 04/2026 | 4 | 800.000 |
| 05/2026 | 0 | 0 |
| 06/2026 | 1 | 400.000 |

Mục tiêu là so sánh **03/2026 với 02/2026** và **06/2026 với 05/2026**, không phải tháng gần nhất trước đó có giao dịch.

Nếu tổng hợp trực tiếp bảng đơn theo tháng, tháng không có dòng nguồn sẽ **không xuất hiện**:

| `month_start` trong bảng tổng hợp thưa | `paid_orders` | `paid_value_vnd` |
|---|---:|---:|
| 2026-01-01 | 3 | 900.000 |
| 2026-03-01 | 2 | 600.000 |
| 2026-04-01 | 4 | 800.000 |
| 2026-06-01 | 1 | 400.000 |

**Độ hạt (grain)** của bảng trên là **một dòng/tháng có ít nhất một đơn `paid`**. Nó không phải một dòng/đầy đủ mọi tháng lịch.

### 1.1. Truy vấn dễ viết nhưng trả lời sai

```sql
-- PostgreSQL: minh họa trên dữ liệu tổng hợp thưa.
WITH monthly (month_start, paid_orders, paid_value_vnd) AS (
    VALUES
        (DATE '2026-01-01', 3, 900000::numeric),
        (DATE '2026-03-01', 2, 600000::numeric),
        (DATE '2026-04-01', 4, 800000::numeric),
        (DATE '2026-06-01', 1, 400000::numeric)
)
SELECT
    month_start,
    paid_orders,
    LAG(month_start) OVER (ORDER BY month_start) AS previous_row_month,
    LAG(paid_orders) OVER (ORDER BY month_start) AS previous_row_orders
FROM monthly
ORDER BY month_start;
```

Kết quả:

| Tháng đang xét | Số đơn | Tháng của dòng trước | Số đơn ở dòng trước |
|---|---:|---|---:|
| 01/2026 | 3 | `NULL` | `NULL` |
| 03/2026 | 2 | **01/2026** | **3** |
| 04/2026 | 4 | 03/2026 | 2 |
| 06/2026 | 1 | **04/2026** | **4** |

Đối với tháng 3, `LAG` trả về 3 đơn của **tháng 1**, trong khi tháng liền trước theo lịch là **tháng 2 có 0 đơn**. Đối với tháng 6, `LAG` trả về 4 đơn của **tháng 4**, trong khi tháng liền trước là **tháng 5 có 0 đơn**.

Không có lỗi cú pháp: `LAG` thực hiện **đúng yêu cầu lấy dòng trước**. Lỗi nằm ở cách tổ chức dữ liệu và ý nghĩa của câu hỏi. Tính `2 - 3 = -1` rồi ghi “tháng 3 giảm một đơn so với tháng 2” là **sai**. Tháng 3 thực tế **tăng hai đơn so với tháng 2**.

### 1.2. `LAG` và `GROUP BY` đang làm những việc khác nhau

- `GROUP BY month_start` tạo **một dòng cho mỗi tháng xuất hiện trong dữ liệu đầu vào**.
- `ORDER BY month_start` bên trong `OVER (...)` sắp thứ tự các dòng có mặt.
- `LAG(paid_orders, 1)` trả số đơn của **dòng đứng trước một vị trí** trong thứ tự đó.
- `LAG(paid_orders, 1, 0)` chỉ dùng `0` khi **không có dòng đứng trước**; nó **không tự chèn tháng 2 hoặc tháng 5**.
- `ORDER BY` cuối truy vấn chỉ sắp xếp cách hiển thị, không tạo ra các tháng đang thiếu.

Vì vậy, muốn MoM theo lịch, phải bảo đảm **mỗi tháng nằm trong phạm vi báo cáo đều có một dòng** trước khi chạy `LAG`.

## 2. Tư duy đúng: tạo trục tháng trước, ghép chỉ số sau

Quy trình gồm năm bước:

1. **Chốt phạm vi:** ví dụ từ tháng 01/2026 đến tháng 06/2026, theo múi giờ `Asia/Ho_Chi_Minh`.
2. **Tạo calendar spine:** sáu giá trị là ngày đầu mỗi tháng, kể cả tháng chưa xuất hiện trong bảng đơn.
3. **Tổng hợp giao dịch về cùng grain:** một dòng/`month_start`, đếm đơn `paid` và cộng giá trị đơn hợp lệ.
4. **`LEFT JOIN` bảng tổng hợp vào calendar spine:** tháng không có bản ghi tổng hợp vẫn được giữ lại.
5. **Chỉ khi biết dữ liệu tháng đầy đủ**, điền 0 cho tháng không có giao dịch, rồi mới dùng `LAG`.

```mermaid
flowchart TD
    A["Câu hỏi: so tháng lịch liền trước"] --> B["Calendar spine: 01, 02, 03, 04, 05, 06"]
    C["Giao dịch paid: có ở 01, 03, 04, 06"] --> D["Tổng hợp: một dòng/tháng có paid"]
    B --> E["LEFT JOIN theo month_start"]
    D --> E
    E --> F["Xác minh tháng đủ dữ liệu; gán 0 cho tháng thực sự không có paid"]
    F --> G["LAG theo month_start trên sáu dòng liên tiếp"]
    G --> H["Chênh lệch MoM, % MoM, chú thích khi mẫu số bằng 0"]
```

**Điểm phân biệt quan trọng:** “tháng không phát sinh giao dịch” và “tháng không có dữ liệu vì pipeline lỗi/chưa nạp đủ” đều có thể khiến bảng tổng hợp không có dòng. **Chỉ trường hợp thứ nhất** mới được hiểu là `0` giao dịch. Trường hợp thứ hai là **chưa biết** và thường phải giữ `NULL`, điều tra hoặc tạm dừng so sánh.

## 3. Truy vấn hoàn chỉnh: calendar spine + `LEFT JOIN` + `LAG`

Đoạn SQL PostgreSQL sau **chạy độc lập với dữ liệu giả định** ở mục 1. Mỗi CTE có một mục đích và một grain rõ ràng.

```sql
WITH monthly (month_start, paid_orders, paid_value_vnd) AS (
    -- Grain: 1 dòng / tháng có ít nhất một đơn paid.
    VALUES
        (DATE '2026-01-01', 3, 900000::numeric),
        (DATE '2026-03-01', 2, 600000::numeric),
        (DATE '2026-04-01', 4, 800000::numeric),
        (DATE '2026-06-01', 1, 400000::numeric)
),
calendar AS (
    -- Grain: 1 dòng / tháng lịch; có đủ 6 tháng.
    SELECT gs::date AS month_start
    FROM generate_series(
        DATE '2026-01-01',
        DATE '2026-06-01',
        INTERVAL '1 month'
    ) AS gs
),
dense_months AS (
    -- Grain: 1 dòng / tháng lịch.
    -- Chỉ điền 0 vì ví dụ đã xác nhận dữ liệu nguồn đầy đủ.
    SELECT
        c.month_start,
        COALESCE(m.paid_orders, 0) AS paid_orders,
        COALESCE(m.paid_value_vnd, 0::numeric) AS paid_value_vnd
    FROM calendar AS c
    LEFT JOIN monthly AS m
        ON m.month_start = c.month_start
),
compared AS (
    -- Vẫn 1 dòng / tháng lịch, nay có thêm số kỳ liền trước.
    SELECT
        month_start,
        paid_orders,
        paid_value_vnd,
        LAG(paid_orders) OVER (
            ORDER BY month_start
        ) AS previous_month_orders,
        LAG(paid_value_vnd) OVER (
            ORDER BY month_start
        ) AS previous_month_value_vnd
    FROM dense_months
)
SELECT
    month_start,
    paid_orders,
    previous_month_orders,
    paid_orders - previous_month_orders AS orders_change,
    CASE
        WHEN previous_month_orders > 0
            THEN ROUND(
                100.0 * (paid_orders - previous_month_orders)
                / previous_month_orders,
                2
            )
        ELSE NULL
    END AS orders_mom_pct,
    paid_value_vnd,
    previous_month_value_vnd,
    paid_value_vnd - previous_month_value_vnd AS value_change_vnd,
    CASE
        WHEN previous_month_orders IS NULL
            THEN 'Chưa có tháng trước trong dải dữ liệu'
        WHEN previous_month_orders = 0 AND paid_orders = 0
            THEN 'Hai tháng đều bằng 0'
        WHEN previous_month_orders = 0
            THEN 'Có giao dịch trở lại sau tháng bằng 0'
        WHEN paid_orders = 0
            THEN 'Giảm về 0'
        ELSE 'Có cơ sở so sánh tỷ lệ phần trăm'
    END AS comparison_note
FROM compared
ORDER BY month_start;
```

### 3.1. Kết quả mong đợi

| Tháng | Số đơn | Tháng trước | Chênh lệch đơn | MoM số đơn | Giá trị `paid` (VND) | Chênh lệch giá trị (VND) |
|---|---:|---:|---:|---:|---:|---:|
| 01/2026 | 3 | `NULL` | `NULL` | `NULL` | 900.000 | `NULL` |
| 02/2026 | 0 | 3 | −3 | −100,00% | 0 | −900.000 |
| 03/2026 | 2 | **0** | **+2** | **`NULL`** | 600.000 | +600.000 |
| 04/2026 | 4 | 2 | +2 | +100,00% | 800.000 | +200.000 |
| 05/2026 | 0 | 4 | −4 | −100,00% | 0 | −800.000 |
| 06/2026 | 1 | **0** | **+1** | **`NULL`** | 400.000 | +400.000 |

**Đối soát nhanh:** `3 + 0 + 2 + 4 + 0 + 1 = 10` đơn; tổng giá trị `900.000 + 600.000 + 800.000 + 400.000 = 2.700.000 VND`. Tổng các tháng có số đơn bằng 0 vẫn không làm thay đổi số đơn và tổng giá trị toàn kỳ.

### 3.2. Vai trò của từng CTE

| CTE | Grain đầu ra | Vai trò |
|---|---|---|
| `monthly` | Một dòng/tháng có giao dịch `paid` | Tổng hợp số liệu được quan sát. |
| `calendar` | Một dòng/tháng lịch | Định nghĩa **đầy đủ các tháng cần báo cáo**. |
| `dense_months` | Một dòng/tháng lịch | Giữ tháng không có bản ghi tổng hợp bằng `LEFT JOIN`; điền 0 có điều kiện. |
| `compared` | Một dòng/tháng lịch | Áp dụng `LAG` trên chuỗi tháng liên tục. |
| `SELECT` cuối | Một dòng/tháng lịch | Trả chênh lệch, tỷ lệ tăng trưởng và lý do để trống phần trăm. |

**Lưu ý kỹ thuật:** `COALESCE` chỉ nên biến `NULL` do **không có dòng dữ liệu cho một tháng được xác nhận đầy đủ** thành `0`. Không tự thay mọi giá trị `NULL` của một chỉ số bằng `0`, ví dụ tổng tiền của các đơn tồn tại nhưng trường tiền đều bị thiếu.

## 4. Chuyển từ dữ liệu mẫu sang bảng giao dịch thực

Giả sử bảng `sales_orders` có grain **một dòng/đơn hàng**, các cột `order_id`, `status`, `paid_at` (kiểu PostgreSQL `timestamptz`) và `paid_amount_vnd` (kiểu `numeric`). Quy ước nghiệp vụ minh họa:

- Chỉ đếm đơn `status = 'paid'` và có `paid_at` hợp lệ.
- Mỗi `order_id` xuất hiện đúng **một dòng**; nếu đây là bảng lịch sử trạng thái với nhiều phiên bản/đơn, phải giải quyết grain trước.
- `paid_at` là **thời điểm thanh toán thành công**; ngày báo cáo được quy đổi theo `Asia/Ho_Chi_Minh`.
- `paid_amount_vnd` có giá trị không âm, không `NULL` đối với đơn `paid`; đã đối soát đúng chính sách tiền cần báo cáo.
- Tháng 01–06/2026 đã đủ dữ liệu, bao gồm giao dịch đến muộn theo quy định của nguồn; tháng trống là **0 giao dịch thật**.

Khi đó có thể **thay CTE `monthly` ở truy vấn mục 3 bằng đoạn sau**, giữ nguyên các CTE `calendar`, `dense_months` và `compared`:

```sql
monthly AS (
    SELECT
        DATE_TRUNC(
            'month',
            paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start,
        COUNT(*) AS paid_orders,
        SUM(paid_amount_vnd) AS paid_value_vnd
    FROM sales_orders
    WHERE status = 'paid'
      AND paid_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
      AND paid_at <  TIMESTAMPTZ '2026-07-01 00:00:00+07'
    GROUP BY 1
)
```

Phạm vi thời gian dùng **khoảng nửa mở**: gồm đầu ngày 01/01 theo giờ Việt Nam và không gồm đầu ngày 01/07. Cách này tránh bỏ sót phần thập phân giây ở cuối tháng. Chuyển `paid_at` sang giờ Việt Nam **trước khi nhóm thành tháng**; nếu nhóm theo UTC, đơn thanh toán gần nửa đêm có thể rơi vào tháng khác với ngày nghiệp vụ tại Việt Nam.

### 4.1. Vì sao không tạo dãy tháng bằng cách cộng 30 ngày?

Các tháng có **28, 29, 30 hoặc 31 ngày**. Cộng cố định 30 ngày từ 01/01 sẽ không cho ra 01/02, 01/03, 01/04... đúng. PostgreSQL hỗ trợ:

```sql
SELECT gs::date AS month_start
FROM generate_series(
    DATE '2026-01-01',
    DATE '2026-06-01',
    INTERVAL '1 month'
) AS gs
ORDER BY month_start;
```

Kết quả là **sáu ngày đầu tháng**, mỗi tháng một dòng. Nếu phân tích các vùng có giờ mùa hè (DST), biên tháng phải được xác định trong **múi giờ nghiệp vụ theo vùng IANA** rồi quy đổi về instant trước khi lọc dữ liệu. Không nên suy ra tháng lịch từ số giây cố định.

### 4.2. Vì sao lọc trạng thái cần làm trước khi tạo số liệu?

Nếu bảng có đơn `created`, `cancelled` và `paid`, thì “tháng không có đơn paid” **không nhất thiết là tháng không có đơn được tạo**. Khi KPI là số đơn **đã thanh toán**, chỉ số tháng đó bằng 0 nếu nguồn giao dịch đầy đủ và không có đơn đạt định nghĩa `paid`.

Ngược lại, nếu câu hỏi đổi thành **số đơn được tạo**, phải dùng thời điểm tạo đơn (`created_at`) và định nghĩa mẫu khác. Không thể lấy `paid_at` hoặc tổng tiền đã thanh toán để trả lời chính xác một câu hỏi dựa vào **ngày tạo đơn**.

### 4.3. Chú ý trạng thái đơn thay đổi theo thời gian

Nếu `sales_orders` chỉ giữ **trạng thái hiện tại**, đơn đã `paid` rồi sau đó được hoàn/hủy có thể không còn ở trạng thái `paid`. Chạy lại báo cáo tháng cũ sẽ thay đổi số liệu. Cần thỏa thuận rõ KPI: đơn từng thanh toán thành công, đơn đang `paid` tại thời điểm chốt, hay doanh thu ròng sau hoàn tiền. Tùy câu hỏi, phải dùng **event thanh toán, lịch sử trạng thái hoặc snapshot as-of**, thay vì mặc nhiên tin trường `status` hiện tại.

## 5. Xử lý ba trường hợp dễ hiểu sai: đầu dải, từ 0 và dữ liệu thiếu

### 5.1. Tháng đầu dải không có tháng trước để so sánh

Ở bảng sáu tháng, **01/2026** là tháng đầu. `LAG` trả `NULL` vì **không có dòng tháng 12/2025** trong dữ liệu đã cung cấp. Không nên dùng `LAG(paid_orders, 1, 0)` rồi báo “tháng 1 tăng từ 0 lên 3” nếu chưa xác minh tháng 12/2025 thật sự có 0 đơn.

Nếu yêu cầu là **MoM cho cả tháng 01/2026**, hãy nạp thêm **12/2025** vào calendar spine và dữ liệu nguồn, tính `LAG` rồi **mới lọc tháng hiển thị** từ 01/2026. Lọc 01/2026 ngay ở CTE đầu vào sẽ làm mất baseline.

### 5.2. Tháng trước bằng 0 thì tính tăng trưởng phần trăm thế nào?

Chênh lệch tuyệt đối luôn có nghĩa với hai số đếm xác định:

```text
Chênh lệch số đơn = số đơn tháng hiện tại - số đơn tháng liền trước
```

Khi tháng trước **lớn hơn 0**, phần trăm MoM được tính:

```text
MoM (%) = (số đơn tháng này - số đơn tháng trước)
          / số đơn tháng trước × 100
```

Những trường hợp cụ thể:

| Tháng trước → tháng này | Chênh lệch | Phần trăm MoM | Diễn giải |
|---|---:|---:|---|
| 3 → 0 | −3 | **−100%** | Giảm về không. |
| 0 → 2 | +2 | **Không xác định** | Bắt đầu phát sinh lại; mẫu số bằng 0. |
| 2 → 4 | +2 | **+100%** | Tăng gấp đôi từ mức 2. |
| 0 → 0 | 0 | **Không xác định** | Không đổi về số đếm; tỷ lệ 0/0 không xác định. |
| Không có baseline → 3 | Không xác định | **Không xác định** | Chưa có tháng đối chiếu trong phạm vi. |

Vì chia cho 0 không có giá trị phần trăm thông thường, **không báo “tăng vô hạn”, “tăng 200%” hay tự điền 0%**. Có thể dùng nhãn **“phát sinh trở lại”**, đồng thời báo chênh lệch tuyệt đối và số đơn hai tháng. Nếu doanh nghiệp có quy ước báo cáo đặc thù, phải ghi rõ rằng đó là **quy ước hiển thị**, không phải phép tính MoM tiêu chuẩn.

Với số tiền, tháng 04/2026 có `(800.000 - 600.000) / 600.000 × 100 ≈ 33,33%` so với tháng 03/2026. Nhưng tháng 03 so tháng 02 (0 VND) cũng **không tính được phần trăm MoM**, dù mức tăng tuyệt đối là 600.000 VND.

### 5.3. Tháng không có giao dịch khác tháng chưa có dữ liệu

Ba trạng thái cần giữ riêng:

| Trạng thái tháng | Ý nghĩa | Giá trị số đơn nên dùng |
|---|---|---|
| **Đã kiểm tra đầy đủ, thực sự không có đơn `paid`** | Có đủ dữ liệu để kết luận tháng không phát sinh KPI. | `0` |
| **Chưa tải đủ/chưa trưởng thành/nguồn bị lỗi** | Không biết số thực tế, kể cả khi truy vấn trả về 0 dòng. | `NULL` hoặc cờ **chưa đủ dữ liệu**; không gán 0. |
| **Không thuộc phạm vi hoạt động** | Sản phẩm/khu vực chưa mở, hoặc không còn hoạt động. | Không đưa vào dải so sánh hoặc ký hiệu **N/A** theo định nghĩa. |

Ví dụ, pipeline giao dịch tháng 05/2026 gặp lỗi và không nạp dữ liệu hai tuần. `LEFT JOIN` sẽ vẫn tạo dòng tháng 5 với các trường bên phải `NULL`. **`COALESCE(..., 0)` lúc này sẽ che mất vấn đề** và làm tháng 6 trông như “phục hồi từ 0”. Bước kiểm tra nguồn là điều kiện bắt buộc trước khi suy luận.

Một phương án an toàn khi có **bảng kiểm soát tình trạng tháng** (ví dụ `month_quality(month_start, is_complete)`, đã đối soát độc lập):

```sql
-- Đoạn ý tưởng cho CTE điền số liệu, không phải truy vấn độc lập.
SELECT
    c.month_start,
    CASE
        WHEN q.is_complete IS TRUE
            THEN COALESCE(m.paid_orders, 0)
        ELSE NULL
    END AS paid_orders,
    CASE
        WHEN q.is_complete IS TRUE AND m.month_start IS NULL
            THEN 0::numeric
        WHEN q.is_complete IS TRUE
            THEN m.paid_value_vnd
        ELSE NULL
    END AS paid_value_vnd
FROM calendar AS c
LEFT JOIN monthly AS m
    ON m.month_start = c.month_start
LEFT JOIN month_quality AS q
    ON q.month_start = c.month_start;
```

Trong mẫu này, `is_complete` phải có định nghĩa kiểm chứng được (độ trễ, đối soát nguồn, thay đổi trạng thái...). `LAG` **không bỏ qua `NULL` để tìm tháng trước có số liệu**: nếu tháng trước chưa đủ dữ liệu, số tháng trước là `NULL` và phép so sánh cũng nên giữ `NULL`. Cách này tránh biến lỗ hổng nguồn thành thành tích/sa sút giả.

**Một điểm kỹ thuật:** Nếu một tháng có giao dịch hợp lệ nhưng `paid_value_vnd` toàn `NULL` do thiếu tiền, `SUM` có thể bằng `NULL`; không nên đổi trường hợp **có đơn nhưng không biết số tiền** thành 0 VND. Chỉ gán 0 VND khi đã xác minh **không có đơn thuộc KPI**.

## 6. Mở rộng theo khu vực, kênh hoặc sản phẩm

Giả sử trưởng nhóm hỏi thêm:

> “Tôi muốn MoM của từng khu vực. Nếu khu vực A không có đơn trong tháng 2, tháng 3 phải so với tháng 2 của **chính A**.”

Chỉ `PARTITION BY region_id` **chưa đủ** nếu chuỗi tháng của từng vùng vẫn bị khuyết. Cần tạo đủ **tổ hợp khu vực × tháng** trong khoảng khu vực thật sự hoạt động, rồi mới dùng `LAG` với `PARTITION BY`.

### 6.1. Ý tưởng lưới khu vực × tháng

Giả sử hệ thống có bảng tham chiếu `active_regions(region_id, first_comparable_month, last_comparable_month)`; các cột tháng là **ngày đầu tháng**, được chủ nghiệp vụ xác nhận chỉ chứa các tháng có thể so sánh. Bảng giao dịch `sales_orders` có thêm `region_id`.

```sql
WITH calendar AS (
    SELECT gs::date AS month_start
    FROM generate_series(
        DATE '2026-01-01',
        DATE '2026-06-01',
        INTERVAL '1 month'
    ) AS gs
),
region_months AS (
    SELECT
        r.region_id,
        c.month_start
    FROM active_regions AS r
    CROSS JOIN calendar AS c
    WHERE c.month_start >= r.first_comparable_month
      AND (
          r.last_comparable_month IS NULL
          OR c.month_start <= r.last_comparable_month
      )
),
monthly AS (
    SELECT
        region_id,
        DATE_TRUNC(
            'month', paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start,
        COUNT(*) AS paid_orders
    FROM sales_orders
    WHERE status = 'paid'
      AND paid_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
      AND paid_at <  TIMESTAMPTZ '2026-07-01 00:00:00+07'
    GROUP BY region_id, 2
),
dense_region_months AS (
    SELECT
        rm.region_id,
        rm.month_start,
        COALESCE(m.paid_orders, 0) AS paid_orders
    FROM region_months AS rm
    LEFT JOIN monthly AS m
      ON m.region_id = rm.region_id
     AND m.month_start = rm.month_start
)
SELECT
    region_id,
    month_start,
    paid_orders,
    LAG(paid_orders) OVER (
        PARTITION BY region_id
        ORDER BY month_start
    ) AS previous_month_orders
FROM dense_region_months
ORDER BY region_id, month_start;
```

**Grain:** Một dòng/**khu vực × tháng được phép so sánh**. Mỗi vùng có chuỗi tháng riêng và `LAG` không lấy số của khu vực khác. Tương tự có thể phân tích theo kênh, danh mục sản phẩm hay nhóm khách hàng, nếu có danh mục nhóm **đầy đủ và đáng tin**.

**Điều kiện dữ liệu:** Mẫu trên chỉ dùng `COALESCE` sau khi kiểm chứng **mọi tháng và mọi khu vực** trong phạm vi đủ dữ liệu. Nếu thiếu event riêng một vùng, hoặc một khu vực chưa được mở bán, phải đặt trạng thái `NULL`/N/A thay vì coi bằng 0. Ngoài ra, vùng mở giữa tháng sẽ có một **tháng hoạt động không trọn vẹn**; người thiết kế `first_comparable_month` phải quyết định loại, đánh dấu hoặc so sánh có điều chỉnh.

### 6.2. Tại sao không tạo danh sách khu vực bằng các đơn `paid`?

Nếu dùng `SELECT DISTINCT region_id FROM sales_orders WHERE status = 'paid'` để tạo chiều khu vực, **vùng chưa từng có đơn paid sẽ biến mất**. Đây là thiên lệch do chọn miền dữ liệu từ chính kết quả muốn đo. Hãy lấy khu vực từ **bảng danh mục/khai trương có thẩm quyền**, kèm thời gian hoạt động, rồi nối các số đo vào.

### 6.3. Phân biệt tháng trước và tháng tương ứng năm trước

`LAG(value, 1)` trên lịch tháng liên tục là **tháng trước**. `LAG(value, 12)` chỉ là **cùng tháng năm trước** khi **mỗi tháng trong hai năm đều có một dòng**, cùng phạm vi và cùng grain. Nếu chuỗi còn khuyết, cả `LAG(..., 1)` lẫn `LAG(..., 12)` đều là dịch theo **số dòng**, không bảo đảm dịch đúng số tháng.

## 7. Kiểm tra truy vấn và ngữ nghĩa kết quả

Trước khi đưa MoM vào dashboard hoặc notebook Python/R, nên kiểm tra cả **cấu trúc chuỗi tháng** và **định nghĩa KPI**.

### 7.1. Kiểm tra dãy tháng liên tục

Nếu CTE `dense_months` đúng, tháng trước của mỗi dòng (trừ dòng đầu) phải bằng **ngày đầu của tháng lịch liền trước**.

```sql
-- Dùng sau khi đã tạo CTE dense_months ở truy vấn mục 3.
SELECT month_start, previous_visible_month
FROM (
    SELECT
        month_start,
        LAG(month_start) OVER (
            ORDER BY month_start
        ) AS previous_visible_month
    FROM dense_months
) AS check_months
WHERE previous_visible_month IS NOT NULL
  AND previous_visible_month
      <> (month_start - INTERVAL '1 month')::date;
```

**Kỳ vọng:** Không có dòng nào. Đối với mẫu 01–06/2026, `dense_months` cần có **6 dòng và 6 tháng phân biệt**. Nếu kết quả kiểm tra có dòng, trước khi chạy `LAG` phải điều tra thiếu tháng, tháng trùng hoặc ngày đầu tháng không nhất quán.

### 7.2. Kiểm tra tổng số đơn không bị nhân bởi JOIN

Nếu tạo `calendar` rồi `LEFT JOIN` vào một CTE `monthly` đã có **tối đa một dòng/tháng**, phép nối không được nhân số đơn. Với dữ liệu giả định:

```text
Tổng paid orders từ nguồn (trong kỳ): 10
Tổng paid orders trên 6 tháng calendar: 3 + 0 + 2 + 4 + 0 + 1 = 10
Tổng giá trị paid: 2.700.000 VND
```

Nếu tổng sau JOIN lớn hơn tổng nguồn, nhiều khả năng `monthly` không thực sự một dòng/tháng hoặc bảng calendar chứa tháng trùng. Không sửa bằng `SUM(DISTINCT amount)`, vì hai giao dịch khác nhau có cùng số tiền vẫn phải được cộng riêng.

### 7.3. Không dùng bộ lọc sai thời điểm

Hàm cửa sổ hoạt động trên tập dòng **sẵn có tại thời điểm tính**. Nếu chỉ cần hiển thị tháng 3–6 nhưng vẫn cần so tháng 3 với tháng 2, hãy tạo calendar từ **tháng 2**, tính `LAG`, rồi **lọc hiển thị tháng 3–6 ở truy vấn ngoài**:

```sql
WITH prepared AS (
    -- Tạo các tháng từ 02/2026 và tính số đơn đã đủ dữ liệu.
    SELECT month_start, paid_orders
    FROM dense_months
),
compared AS (
    SELECT
        month_start,
        paid_orders,
        LAG(paid_orders) OVER (
            ORDER BY month_start
        ) AS previous_month_orders
    FROM prepared
)
SELECT *
FROM compared
WHERE month_start >= DATE '2026-03-01'
ORDER BY month_start;
```

Đây là **mảnh truy vấn minh họa cần đặt sau CTE `dense_months` đã định nghĩa**; dòng bình luận về phạm vi nhắc rằng `dense_months` phải chứa cả tháng 2. Nếu `WHERE month_start >= DATE '2026-03-01'` nằm trong `prepared`, tháng 3 sẽ không còn dòng tháng 2 để đối chiếu.

### 7.4. Kiểm tra dữ liệu nguồn theo đúng kỳ và grain

Checklist thực hành:

| Kiểm tra | Câu hỏi cần trả lời |
|---|---|
| **Khóa** | Bảng đơn có một dòng/`order_id` hay có nhiều lịch sử trạng thái? |
| **Trạng thái** | `paid` có phản ánh đúng chỉ số được giao không? Hoàn/hủy được xử lý ra sao? |
| **Múi giờ** | Tháng được lấy theo giờ Việt Nam hay UTC? `paid_at` là thời điểm sự kiện hay nhập kho? |
| **Độ trễ** | Các tháng đã đủ dữ liệu đến thời điểm chốt chưa? Có backfill hay chỉnh sửa lịch sử không? |
| **Phạm vi** | Tháng đã mở bán trọn vẹn chưa, có nguồn/khu vực nào chưa hoạt động không? |
| **Calendar** | Có đủ tháng, tháng đầu/mốc đầu kỳ được chọn đúng không? |
| **Tham chiếu** | `LAG` đang lấy đúng tháng liền trước và đúng phân khúc không? |
| **Chia cho 0** | Tăng trưởng phần trăm từ mức 0 có được để `NULL` và giải thích không? |
| **Đối soát** | Tổng số đơn và số tiền sau ghép lịch có khớp nguồn đã kiểm tra không? |

## 8. Những lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Áp dụng `LAG` trực tiếp lên tháng có giao dịch | Tháng 3 bị so với tháng 1 khi tháng 2 có 0 đơn. | Tạo calendar spine đầy đủ trước `LAG`. |
| Dùng `LAG(metric, 1, 0)` để chữa tháng khuyết | Chỉ thay mặc định cho dòng đầu, không chèn tháng giữa. | Phát sinh đủ tháng và `LEFT JOIN`. |
| Đổi mọi `NULL` thành 0 | Che tháng chưa nạp dữ liệu và tạo “tăng trưởng” giả. | Phân biệt tháng đầy đủ, thiếu nguồn và chưa hoạt động. |
| Lấy `SUM(DISTINCT amount)` sau JOIN nhân dòng | Làm mất các giao dịch hợp lệ có cùng số tiền. | Tổng hợp về đúng grain, kiểm tra khóa JOIN. |
| Cộng 30 ngày để tạo tháng kế | Sai ở tháng 28/29/31 ngày. | `generate_series` với `INTERVAL '1 month'`. |
| Nhóm tháng UTC cho KPI theo Việt Nam | Đơn gần nửa đêm bị gán sai tháng. | Quy đổi về `Asia/Ho_Chi_Minh` trước khi nhóm. |
| Chia cho tháng trước bằng 0 | Lỗi chia 0 hoặc số “vô hạn” không có nghĩa KPI. | Để phần trăm `NULL`, báo chênh lệch và nhãn phục hồi. |
| Đặt bộ lọc ở trước bước `LAG` | Mất tháng baseline cần đối chiếu. | Tính cửa sổ đủ rộng rồi lọc kết quả hiển thị. |
| `PARTITION BY` nhưng thiếu tháng trong từng nhóm | Mỗi vùng vẫn bị so với kỳ có giao dịch gần nhất. | Tạo lưới nhóm × tháng trước khi phân vùng `LAG`. |
| Tạo nhóm từ các đơn đã thanh toán | Nhóm chưa từng có đơn bị loại khỏi toàn bộ báo cáo. | Dùng bảng danh mục nhóm và thời gian hoạt động. |
| Tự gọi tháng 0 là tháng “không có nhu cầu” | Số đơn paid bằng 0 không chứng minh không có truy cập hoặc nhu cầu. | Phân tích thêm phễu, nguồn cung, lỗi và dữ liệu kênh nếu cần kết luận nguyên nhân. |

## 9. Bài tập tự luyện

### Bài tập 1 — Nhận diện phép so sánh sai

Một bảng chỉ có ba dòng: tháng 01/2026 có 8 đơn, tháng 03/2026 có 5 đơn và tháng 04/2026 có 7 đơn. Biết tháng 02/2026 **đầy đủ dữ liệu và thực sự có 0 đơn**.

1. `LAG` trực tiếp trên ba dòng trả giá trị tháng trước cho tháng 03 là bao nhiêu?
2. Giá trị đúng của **tháng lịch liền trước** tháng 03 là bao nhiêu?
3. Chênh lệch số đơn của tháng 03 là bao nhiêu? Có tính được phần trăm MoM không?

### Bài tập 2 — Điền tháng và tính kết quả

Dựa vào bảng giả định của bài: tháng 01 có 3 đơn, tháng 02 không có đơn, tháng 03 có 2 đơn, tháng 04 có 4 đơn, tháng 05 không có đơn, tháng 06 có 1 đơn.

Hãy viết một bảng có sáu tháng liên tiếp, kèm số đơn tháng trước, chênh lệch tuyệt đối và phần trăm MoM (nếu xác định được). Giải thích vì sao tháng 06 **không nên** so với tháng 04.

### Bài tập 3 — Tìm lỗi về dữ liệu

Nhóm dữ liệu không có bản ghi tháng 05/2026, nhưng nhật ký pipeline cho biết một nguồn giao dịch của tháng đó chưa được nạp. Một truy vấn dùng `COALESCE(SUM(amount), 0)` và báo “tháng 05 giảm 100%, tháng 06 phục hồi”.

Hãy nêu lỗi suy luận, đề xuất trạng thái thích hợp cho tháng 05 và cách diễn giải MoM của tháng 06 trước khi dữ liệu được phục hồi.

### Bài tập 4 — Mở rộng phân khúc

Khu vực Bắc có giao dịch tháng 1 và tháng 3, không có giao dịch tháng 2. Khu vực Nam bắt đầu mở bán **giữa tháng 3**. Bạn cần so MoM theo khu vực. Vì sao chỉ thêm `PARTITION BY region_id` là chưa đủ? Những tháng nào không nên tự động coi là 0 của khu vực Nam?

### Bài tập 5 — Chọn mốc thời gian và cửa sổ lọc

Một đơn được thanh toán tại `2026-06-30T17:05:00Z`. Báo cáo dùng tháng nghiệp vụ theo `Asia/Ho_Chi_Minh`.

1. Đơn thuộc tháng 06 hay tháng 07/2026?
2. Tại sao `DATE_TRUNC('month', paid_at)` chạy trong session UTC có thể nhóm sai tháng?
3. Viết khoảng lọc nửa mở cho toàn bộ giao dịch thuộc tháng 07/2026 theo giờ Việt Nam.

### Bài tập 6 — Lọc kết quả trước hay sau hàm cửa sổ?

Bạn phải hiển thị MoM từ tháng 01/2026 đến 06/2026 và yêu cầu **tháng 01 cũng có tháng trước**. Nên nạp và tính từ tháng nào? Nếu lọc bỏ tháng 12/2025 **trước khi** dùng `LAG`, điều gì xảy ra?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** (1) `LAG` trên bảng thưa trả **8** của tháng 01. (2) Tháng lịch trước là **02/2026 với 0 đơn**. (3) Tháng 03 tăng **5 đơn** so với tháng 02; phần trăm MoM **không xác định** vì mẫu số 0.

**Bài 2.** Dãy số đúng là `3, 0, 2, 4, 0, 1`; số đơn tháng trước là `NULL, 3, 0, 2, 4, 0`; chênh lệch lần lượt `NULL, -3, +2, +2, -4, +1`. MoM là `NULL, -100%, NULL, +100%, -100%, NULL`. Tháng 06 phải so **tháng 05 (0 đơn)**; tháng 04 là tháng **gần nhất có giao dịch**, không phải tháng **liền trước theo lịch**.

**Bài 3.** Vắng bản ghi do lỗi nguồn **chưa chứng minh có 0 giao dịch**. Tháng 05 nên được đánh dấu **chưa đầy đủ/`NULL`** và điều tra nạp dữ liệu. Phép so MoM của tháng 06 với tháng 05 chưa đủ cơ sở, nên để **chưa xác định**, không gọi đó là phục hồi từ 0.

**Bài 4.** `PARTITION BY` chỉ ngăn giá trị của vùng này chảy sang vùng khác, không bổ sung dòng **tháng 02 của Bắc**. Cần lưới vùng × tháng hoạt động, `LEFT JOIN` rồi `LAG`. Với Nam, các tháng **trước khi mở bán** là **không áp dụng**, và tháng 03 chỉ hoạt động một phần nên cần đánh dấu/điều chỉnh khi so với tháng đủ kỳ.

**Bài 5.** `17:05Z + 7 giờ = 00:05 ngày 01/07/2026`, nên thuộc **tháng 07** theo giờ Việt Nam. Dùng `AT TIME ZONE 'Asia/Ho_Chi_Minh'` trước khi `DATE_TRUNC`. Khoảng nửa mở: `paid_at >= TIMESTAMPTZ '2026-07-01 00:00:00+07' AND paid_at < TIMESTAMPTZ '2026-08-01 00:00:00+07'`.

**Bài 6.** Phải nạp và tính từ **12/2025**, gồm tháng này trong calendar spine và dữ liệu nguồn. Nếu xóa tháng 12 trước khi dùng `LAG`, tháng 01 là dòng đầu và `previous_month_orders` bằng `NULL` dù thực tế có baseline ở ngoài phạm vi hiển thị.

</details>

## Ghi nhớ

`LAG` lấy **dòng liền trước**, không tự lấy **tháng lịch liền trước**. Muốn MoM đúng khi một số tháng không có giao dịch, hãy **tạo calendar spine liên tục**, tổng hợp dữ liệu đúng grain, `LEFT JOIN`, xác nhận tháng trống **thực sự bằng 0** rồi dùng `LAG` theo thứ tự tháng. Giữ `NULL` cho tháng thiếu dữ liệu hoặc không có baseline, báo chênh lệch tuyệt đối khi tháng trước bằng 0 và chỉ tính tăng trưởng phần trăm khi mẫu số hợp lệ. Nếu phân tích theo khu vực hoặc kênh, tạo đủ **nhóm × tháng** và dùng `PARTITION BY`. Những lựa chọn này quyết định độ tin cậy của báo cáo, phân khúc, thử nghiệm và dự báo.
