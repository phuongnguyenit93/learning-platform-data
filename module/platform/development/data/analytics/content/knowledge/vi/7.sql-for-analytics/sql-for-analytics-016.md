# Đối chiếu kết quả SQL với Python hoặc R và lưu truy vấn có thể tái chạy

> **Chương:** SQL cho phân tích  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** đối chiếu kết quả phân tích từ SQL với một cách tính độc lập bằng Python/R; phát hiện sai khác về lọc dữ liệu, cấp độ bản ghi, đơn vị và làm tròn; lưu đủ mã, tham số và dấu vết nguồn để có thể chạy lại.

## 1. Vì sao cần đối chiếu chéo?

SQL có thể chạy không lỗi và trả về một con số hợp lý nhưng **vẫn sai về nghiệp vụ**. Ví dụ, phép nối bảng làm nhân dòng hàng, cách lọc ngày bỏ sót ngày cuối kỳ, trạng thái đơn bị hiểu khác nhau, hoặc SQL dùng doanh thu trước giảm giá trong khi Python dùng doanh thu sau giảm giá.

**Đối chiếu chéo (reconciliation)** là tính cùng một chỉ số từ cùng dữ liệu và quy tắc đã chốt, sau đó so sánh ở nhiều cấp:

1. **Đầu vào:** đúng phiên bản dữ liệu, kỳ báo cáo, bộ lọc, múi giờ và phạm vi đối tượng?
2. **Trung gian:** số đơn, số dòng hàng, mã định danh và giá trị từng đơn có khớp?
3. **Đầu ra:** tổng tiền, số lượng và tỷ lệ có khớp theo cửa hàng và toàn bộ hệ thống?
4. **Khả năng tái chạy:** một người khác có đủ truy vấn, mã kiểm tra, tham số và thông tin nguồn để tạo lại kết quả không?

Python hoặc R là **một kênh đối chiếu độc lập về cách hiện thực**, không phải “nguồn chân lý” tự động. Hai công cụ có thể cùng cho kết quả sai nếu cả hai dùng chung dữ liệu thiếu hoặc cùng một định nghĩa sai. Vì vậy còn cần kiểm tra với quy tắc nghiệp vụ và nguồn đối soát phù hợp.

## 2. Câu hỏi kinh doanh và bộ dữ liệu thực hành

**Bài toán giả định:** Trong giai đoạn **01–07/11/2026**, các cửa hàng A và B có bao nhiêu **đơn hoàn tất**, bao nhiêu **dòng hàng** hợp lệ, **doanh thu mặt hàng sau giảm giá**, **giá trị trung bình một đơn** và **tỷ lệ đơn đạt từ 300.000 VND trở lên**?

Quy ước áp dụng **giống nhau cho SQL và Python**:

- **Grain nguồn:** `orders` có một dòng/đơn, `order_items` có một dòng/mặt hàng trong đơn. Khóa `order_id` là duy nhất ở `orders`; `item_id` duy nhất ở `order_items`.
- **Kỳ báo cáo:** `ordered_date >= '2026-11-01'` và `ordered_date < '2026-11-08'`. Trường ngày trong bộ mẫu là chuỗi ISO `YYYY-MM-DD`, so sánh chuỗi chỉ hợp lệ ở đây vì cùng định dạng; dữ liệu thật phải dùng kiểu ngày/giờ và múi giờ nghiệp vụ được xác nhận.
- **Đơn hợp lệ:** `status = 'completed'`. Bỏ các đơn `cancelled`, `pending` và đơn nằm ngoài kỳ.
- **Doanh thu dòng (VND):** `quantity × unit_price_vnd − discount_vnd`, giảm giá là **tổng cho cả dòng**. Doanh thu đơn bằng tổng doanh thu dòng của đơn ấy.
- **Đơn giá trị cao:** tổng doanh thu đơn **≥ 300.000 VND**; mức 300.000 được tính vào nhóm cao.
- **Chỉ số:** `AOV = tổng doanh thu / số đơn completed`; `tỷ lệ đơn giá trị cao = số đơn cao / số đơn completed × 100%`. Không bao gồm phí vận chuyển, thuế hay hoàn tiền ngoài dữ liệu mẫu.
- **Điều kiện chất lượng mẫu:** mỗi đơn hoàn tất trong kỳ phải có ít nhất một dòng hàng; không có `NULL` ở các cột cần tính; mọi dòng tham chiếu đến đơn tồn tại.

### Bảng `orders`

| order_id | store_id | ordered_date | status |
|:--|:--|:--|:--|
| O101 | A | 2026-11-01 | completed |
| O102 | A | 2026-11-02 | completed |
| O103 | A | 2026-11-03 | cancelled |
| O104 | A | 2026-11-04 | completed |
| O201 | B | 2026-11-01 | completed |
| O202 | B | 2026-11-05 | completed |
| O203 | B | 2026-11-07 | completed |
| O204 | B | 2026-11-08 | completed |
| O205 | B | 2026-10-31 | completed |
| O206 | B | 2026-11-06 | pending |

### Bảng `order_items`

| item_id | order_id | quantity | unit_price_vnd | discount_vnd |
|:--|:--|--:|--:|--:|
| I01 | O101 | 2 | 100.000 | 20.000 |
| I02 | O101 | 1 | 150.000 | 0 |
| I03 | O102 | 1 | 200.000 | 20.000 |
| I04 | O103 | 1 | 400.000 | 0 |
| I05 | O104 | 3 | 120.000 | 10.000 |
| I06 | O201 | 1 | 300.000 | 30.000 |
| I07 | O202 | 2 | 90.000 | 0 |
| I08 | O202 | 1 | 220.000 | 20.000 |
| I09 | O203 | 1 | 250.000 | 0 |
| I10 | O204 | 1 | 500.000 | 0 |
| I11 | O205 | 1 | 100.000 | 0 |
| I12 | O206 | 1 | 600.000 | 0 |

**Đây là dữ liệu tự tạo để học tập**, không đại diện cho một doanh nghiệp thực tế. Tất cả giá trị tiền đều là **VND nguyên** để tránh sai khác do số thực trong phần tổng tiền.

## 3. Xác lập kết quả đối chiếu bằng phép tính tay

Trước khi viết mã, xác định **6 đơn completed trong kỳ**: O101, O102, O104, O201, O202, O203. Các đơn O103 (hủy), O206 (chờ), O204 (08/11) và O205 (31/10) không được tính.

| Đơn | Cửa hàng | Số dòng hợp lệ | Phép tính doanh thu đơn (VND) | Doanh thu đơn |
|:--|:--|--:|:--|--:|
| O101 | A | 2 | `2 × 100.000 − 20.000 + 150.000` | **330.000** |
| O102 | A | 1 | `200.000 − 20.000` | **180.000** |
| O104 | A | 1 | `3 × 120.000 − 10.000` | **350.000** |
| O201 | B | 1 | `300.000 − 30.000` | **270.000** |
| O202 | B | 2 | `2 × 90.000 + 220.000 − 20.000` | **380.000** |
| O203 | B | 1 | `250.000` | **250.000** |
| **Tổng** | — | **8** | — | **1.760.000** |

Doanh thu A = `330.000 + 180.000 + 350.000 = 860.000`. Doanh thu B = `270.000 + 380.000 + 250.000 = 900.000`. Những đơn đạt ngưỡng 300.000 là O101, O104 và O202.

**Bảng chuẩn để đối chiếu cả SQL lẫn Python:**

| Cửa hàng | Đơn completed | Dòng hàng hợp lệ | Đơn ≥ 300.000 | Doanh thu (VND) | AOV (VND) | Tỷ lệ đơn cao |
|:--|--:|--:|--:|--:|--:|--:|
| A | **3** | **4** | **2** | **860.000** | **286.666,67** | **66,67%** |
| B | **3** | **4** | **1** | **900.000** | **300.000,00** | **33,33%** |
| **Toàn bộ** | **6** | **8** | **3** | **1.760.000** | **293.333,33** | **50,00%** |

**Chú ý:** AOV toàn bộ = `1.760.000 / 6`; tỷ lệ cao toàn bộ = `3 / 6`. Không dùng trung bình không trọng số của AOV hay tỷ lệ các cửa hàng nếu số đơn của các cửa hàng khác nhau. Trong bộ mẫu này hai cửa hàng tình cờ có cùng 3 đơn; quy tắc đúng vẫn là lấy **tổng tử số chia tổng mẫu số**.

## 4. Cách tính thứ nhất: SQL tự chứa và có các bước kiểm tra

Truy vấn mẫu sau sử dụng `WITH` để **khai báo trực tiếp cả hai bảng đầu vào** qua `UNION ALL`, nên không cần cơ sở dữ liệu bên ngoài để hiểu phép tính. Một số hệ SQL có yêu cầu khác về kiểu số khi `ROUND` và cú pháp của `WITH`; cần điều chỉnh khi chạy trên hệ cụ thể. Khi dùng dữ liệu thật, thay hai CTE `orders` và `order_items` bằng bảng/view ở phiên bản nguồn đã được chốt.

```sql
WITH orders AS (
    SELECT 'O101' AS order_id, 'A' AS store_id,
           '2026-11-01' AS ordered_date, 'completed' AS status
    UNION ALL SELECT 'O102', 'A', '2026-11-02', 'completed'
    UNION ALL SELECT 'O103', 'A', '2026-11-03', 'cancelled'
    UNION ALL SELECT 'O104', 'A', '2026-11-04', 'completed'
    UNION ALL SELECT 'O201', 'B', '2026-11-01', 'completed'
    UNION ALL SELECT 'O202', 'B', '2026-11-05', 'completed'
    UNION ALL SELECT 'O203', 'B', '2026-11-07', 'completed'
    UNION ALL SELECT 'O204', 'B', '2026-11-08', 'completed'
    UNION ALL SELECT 'O205', 'B', '2026-10-31', 'completed'
    UNION ALL SELECT 'O206', 'B', '2026-11-06', 'pending'
),
order_items AS (
    SELECT 'I01' AS item_id, 'O101' AS order_id,
           2 AS quantity, 100000 AS unit_price_vnd, 20000 AS discount_vnd
    UNION ALL SELECT 'I02', 'O101', 1, 150000, 0
    UNION ALL SELECT 'I03', 'O102', 1, 200000, 20000
    UNION ALL SELECT 'I04', 'O103', 1, 400000, 0
    UNION ALL SELECT 'I05', 'O104', 3, 120000, 10000
    UNION ALL SELECT 'I06', 'O201', 1, 300000, 30000
    UNION ALL SELECT 'I07', 'O202', 2, 90000, 0
    UNION ALL SELECT 'I08', 'O202', 1, 220000, 20000
    UNION ALL SELECT 'I09', 'O203', 1, 250000, 0
    UNION ALL SELECT 'I10', 'O204', 1, 500000, 0
    UNION ALL SELECT 'I11', 'O205', 1, 100000, 0
    UNION ALL SELECT 'I12', 'O206', 1, 600000, 0
),
valid_orders AS (
    SELECT order_id, store_id
    FROM orders
    WHERE status = 'completed'
      AND ordered_date >= '2026-11-01'
      AND ordered_date <  '2026-11-08'
),
order_amounts AS (
    SELECT
        o.order_id,
        o.store_id,
        COUNT(i.item_id) AS item_lines,
        SUM(i.quantity * i.unit_price_vnd - i.discount_vnd)
            AS order_revenue_vnd
    FROM valid_orders AS o
    JOIN order_items AS i ON i.order_id = o.order_id
    GROUP BY o.order_id, o.store_id
),
store_summary AS (
    SELECT
        store_id,
        COUNT(*) AS completed_orders,
        SUM(item_lines) AS included_lines,
        SUM(CASE WHEN order_revenue_vnd >= 300000 THEN 1 ELSE 0 END)
            AS high_value_orders,
        SUM(order_revenue_vnd) AS item_revenue_vnd
    FROM order_amounts
    GROUP BY store_id
)
SELECT
    store_id,
    completed_orders,
    included_lines,
    high_value_orders,
    item_revenue_vnd,
    ROUND(
        1.0 * item_revenue_vnd / NULLIF(completed_orders, 0), 2
    ) AS aov_vnd,
    ROUND(
        100.0 * high_value_orders / NULLIF(completed_orders, 0), 2
    ) AS high_value_rate_pct
FROM store_summary
ORDER BY store_id;
```

**Ý nghĩa các CTE:**

- `valid_orders` chọn **6 đơn** theo trạng thái và ngày.
- `order_amounts` đưa dữ liệu từ **8 dòng hàng hợp lệ** về **6 dòng cấp đơn**, sau đó mới xác định đơn giá trị cao.
- `store_summary` đưa dữ liệu về **1 dòng/cửa hàng**; `COUNT(*)` bây giờ đếm đơn thay vì dòng hàng.
- `SELECT` cuối chỉ thêm các tỷ lệ. Hai cột doanh thu và số lượng là điểm đối chiếu ưu tiên, vì chúng không phụ thuộc quy tắc làm tròn.

`JOIN` loại đơn hoàn tất **không có dòng hàng**. Bộ mẫu được quy ước không có trường hợp này; trong ứng dụng thật, phải có kiểm tra đơn không có item trước khi chấp nhận truy vấn. Nếu KPI cần giữ những đơn không có item, định nghĩa lại mẫu số rồi dùng `LEFT JOIN` và quy tắc xử lý phù hợp, đồng thời cập nhật mã Python nhất quán.

### Các điểm dừng để đối chiếu SQL

Có thể giữ nguyên các CTE khai báo trong cùng một câu lệnh rồi **thay phần `SELECT` cuối** bằng từng lựa chọn:

```sql
-- Ở bước valid_orders:
SELECT COUNT(*) AS n_orders FROM valid_orders; -- 6

-- Ở bước order_amounts:
SELECT order_id, item_lines, order_revenue_vnd
FROM order_amounts
ORDER BY order_id;
-- 6 dòng; tổng item_lines = 8; tổng tiền = 1760000
```

Hai `SELECT` trên là **hai phương án riêng**, mỗi phương án phải gắn lại cùng các CTE ở đầu câu lệnh; không chạy liên tiếp như hai câu độc lập mà mong `WITH` còn hiệu lực. Ở dữ liệu lớn, nên ghi thêm `COUNT(DISTINCT order_id)` để phát hiện bị nhân bản sau nối, đối chiếu tổng số dòng hợp lệ và tìm mã không khớp.

## 5. Cách tính độc lập: Python chuẩn

Mã Python sau sử dụng **cùng 10 đơn và 12 dòng hàng**, nhưng tổ chức tính toán **khác với phép `JOIN`/`GROUP BY` của SQL**: trước hết tính tiền từng dòng vào từ điển theo `order_id`; sau đó duyệt các đơn để lọc trạng thái/kỳ và tạo chỉ số từng cửa hàng.

```python
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

# (order_id, store_id, ordered_date, status)
orders = [
    ("O101", "A", "2026-11-01", "completed"),
    ("O102", "A", "2026-11-02", "completed"),
    ("O103", "A", "2026-11-03", "cancelled"),
    ("O104", "A", "2026-11-04", "completed"),
    ("O201", "B", "2026-11-01", "completed"),
    ("O202", "B", "2026-11-05", "completed"),
    ("O203", "B", "2026-11-07", "completed"),
    ("O204", "B", "2026-11-08", "completed"),
    ("O205", "B", "2026-10-31", "completed"),
    ("O206", "B", "2026-11-06", "pending"),
]

# (item_id, order_id, quantity, unit_price_vnd, discount_vnd)
items = [
    ("I01", "O101", 2, 100000, 20000),
    ("I02", "O101", 1, 150000, 0),
    ("I03", "O102", 1, 200000, 20000),
    ("I04", "O103", 1, 400000, 0),
    ("I05", "O104", 3, 120000, 10000),
    ("I06", "O201", 1, 300000, 30000),
    ("I07", "O202", 2, 90000, 0),
    ("I08", "O202", 1, 220000, 20000),
    ("I09", "O203", 1, 250000, 0),
    ("I10", "O204", 1, 500000, 0),
    ("I11", "O205", 1, 100000, 0),
    ("I12", "O206", 1, 600000, 0),
]

assert len({r[0] for r in orders}) == len(orders), "Trùng order_id"
assert len({r[0] for r in items}) == len(items), "Trùng item_id"
all_order_ids = {r[0] for r in orders}
assert all(r[1] in all_order_ids for r in items), "Item thiếu đơn cha"

money_by_order = defaultdict(int)
lines_by_order = defaultdict(int)
for item_id, order_id, quantity, price, discount in items:
    assert quantity > 0 and price >= 0 and 0 <= discount <= quantity * price
    money_by_order[order_id] += quantity * price - discount
    lines_by_order[order_id] += 1

valid_orders = [
    row for row in orders
    if row[3] == "completed"
    and "2026-11-01" <= row[2] < "2026-11-08"
]
assert all(lines_by_order[r[0]] > 0 for r in valid_orders), \
    "Đơn completed trong kỳ thiếu dòng hàng"

summary = defaultdict(lambda: {
    "orders": 0, "lines": 0, "high": 0, "revenue": 0
})
for order_id, store_id, _, _ in valid_orders:
    value = money_by_order[order_id]
    row = summary[store_id]
    row["orders"] += 1
    row["lines"] += lines_by_order[order_id]
    row["high"] += int(value >= 300000)
    row["revenue"] += value

def two_decimals(value):
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

for store_id in sorted(summary):
    r = summary[store_id]
    aov = two_decimals(Decimal(r["revenue"]) / r["orders"])
    high_pct = two_decimals(Decimal(100 * r["high"]) / r["orders"])
    print(store_id, r["orders"], r["lines"], r["high"],
          r["revenue"], aov, high_pct)

# Kỳ vọng:
# A 3 4 2 860000 286666.67 66.67
# B 3 4 1 900000 300000.00 33.33

assert len(valid_orders) == 6
assert sum(r["lines"] for r in summary.values()) == 8
assert sum(r["revenue"] for r in summary.values()) == 1760000
assert sum(r["high"] for r in summary.values()) == 3
```

Chú ý: trong dữ liệu mẫu, so sánh chuỗi ISO cho ngày là hợp lệ vì chuỗi đều có đủ bốn chữ số năm, hai chữ số tháng và ngày. Trong hệ thống thật, nên chuyển ngày/giờ về kiểu phù hợp, kiểm tra múi giờ và dùng snapshot dữ liệu giống SQL. Python dùng kiểu số nguyên cho tiền và `Decimal` khi tính trung bình/tỷ lệ để tránh sai số biểu diễn nhị phân khi làm tròn.

**Có thể dùng R thay Python:** nhóm dữ liệu theo `order_id`, tính tổng từng đơn, lọc các đơn `completed` trong kỳ rồi nhóm theo `store_id`. Các hàm như `merge`, `aggregate` hoặc `dplyr::summarise` thực hiện được; giá trị và các kiểm tra phải giữ nguyên. Quan trọng là **tính và kiểm tra độc lập**, thay vì đọc lại trực tiếp bảng kết quả cuối của SQL rồi kết luận hai công cụ “khớp”.

## 6. Đối chiếu ở đúng cấp độ, dùng ngưỡng sai khác phù hợp

Một bảng đối chiếu hữu ích có đủ **tên chỉ số, grain, giá trị từ SQL, giá trị từ Python/R và mức chênh**:

| Chỉ số và cấp độ | SQL kỳ vọng | Python kỳ vọng | Tiêu chí PASS |
|:--|--:|--:|:--|
| Số đơn hợp lệ toàn kỳ | 6 | 6 | **Bằng nhau tuyệt đối** |
| Số dòng hàng được tính | 8 | 8 | **Bằng nhau tuyệt đối** |
| Số đơn đạt ngưỡng toàn kỳ | 3 | 3 | **Bằng nhau tuyệt đối** |
| Doanh thu toàn kỳ (VND) | 1.760.000 | 1.760.000 | **Bằng nhau tuyệt đối** với số tiền nguyên |
| Doanh thu cửa hàng A (VND) | 860.000 | 860.000 | **Bằng nhau tuyệt đối** |
| Doanh thu cửa hàng B (VND) | 900.000 | 900.000 | **Bằng nhau tuyệt đối** |
| AOV A (VND) | 286.666,67 | 286.666,67 | Cùng quy tắc làm tròn 2 chữ số |
| Tỷ lệ đơn cao B (%) | 33,33 | 33,33 | Cùng quy tắc làm tròn 2 chữ số |

**Quy tắc thực hành:**

- **Số lượng, khóa và tiền lưu dưới đơn vị nguyên nhỏ nhất:** so sánh **chính xác**. Không dùng sai số để chấp nhận mất một đơn hay sai doanh thu nguyên VND.
- **Chỉ số chia và tỷ lệ:** so giá trị chưa làm tròn khi có thể; thống nhất kiểu số, số chữ số hiển thị và quy tắc làm tròn. Nếu hệ SQL và Python/R khác quy tắc làm tròn, phải **chuẩn hóa quy tắc trước**, không tự cho rằng mọi chênh 0,01 đều hợp lệ.
- **Đối chiếu theo khóa trước, tổng hợp sau:** hai lỗi trái dấu có thể triệt tiêu ở tổng doanh thu. Vì vậy nên so số tiền theo `order_id`, rồi theo `store_id`, sau cùng toàn chuỗi.
- **Không sửa bằng cách nhân/đổi đơn vị để số tình cờ khớp:** kiểm tra xem SQL trả VND hay nghìn đồng, tỷ lệ dạng 0–1 hay 0–100, ngày sự kiện hay ngày nạp.

### Khi kết quả không khớp: khoanh vùng như thế nào?

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra đầu tiên |
|:--|:--|:--|
| Số đơn khác nhau | Lọc ngày/trạng thái, mất dòng sau `INNER JOIN`, trùng khóa. | So danh sách `order_id` chỉ có ở một bên. |
| Số đơn khớp nhưng số dòng hàng khác | Khóa JOIN không đầy đủ, dòng item thiếu, nhân bản dữ liệu. | Đếm `item_id` và số dòng theo từng `order_id`. |
| Số dòng khớp nhưng doanh thu khác | Giảm giá, số lượng, đơn giá, `NULL` hoặc đơn vị tiền. | So `quantity × unit_price_vnd − discount_vnd` ở từng `item_id`. |
| Doanh thu khớp nhưng AOV khác | Mẫu số không phải số đơn, khác cách chia hoặc làm tròn. | So AOV trước làm tròn và mẫu số từng cửa hàng. |
| Hôm nay chạy lại ra số khác | Nguồn bị cập nhật muộn, dữ liệu bị sửa, tham số/múi giờ khác. | So `as_of`, phiên bản nguồn, batch/snapshot và checksum dữ liệu đầu vào nếu có. |

**Mức khớp số học không phải chứng nhận nội dung đúng về kinh doanh**: cả SQL và Python có thể cùng loại đơn hoàn tiền vì hiểu sai định nghĩa “doanh thu”. Cần có người sở hữu KPI xác nhận bộ lọc, kỳ và cách xử lý ngoại lệ.

## 7. Lưu truy vấn để có thể tái chạy

Lưu **mã SQL** thôi là chưa đủ. Một kết quả tái lập được cần đóng gói ít nhất:

| Thành phần cần ghi | Ví dụ thực hành | Mục đích |
|:--|:--|:--|
| **Câu hỏi/KPI** | “Doanh thu mặt hàng và tỷ lệ đơn ≥ 300.000 VND theo cửa hàng”. | Tránh thay định nghĩa ngầm khi tái sử dụng. |
| **SQL và mã kiểm tra** | Bản truy vấn đã được quản lý phiên bản; mã Python/R đối chiếu. | Biết chính xác phép biến đổi nào tạo ra kết quả. |
| **Tham số** | `start = 2026-11-01`, `end_exclusive = 2026-11-08`, `status = completed`, `threshold = 300000`. | Không phải sửa điều kiện thủ công và khó truy vết. |
| **Nguồn và snapshot** | Tên hệ thống, bảng/view, phiên bản snapshot hoặc `as_of`, thời điểm trích xuất. | Cùng mã có thể cho kết quả khác khi nguồn thay đổi. |
| **Định nghĩa grain và khóa** | `orders: order_id`; `order_items: item_id`; đầu ra `store_id`. | Phát hiện sai JOIN hoặc đổi cấu trúc dữ liệu. |
| **Môi trường** | Hệ/phiên bản SQL, phiên bản Python/R, thư viện và cấu hình múi giờ. | Giải thích khác biệt cú pháp hoặc cách tính. |
| **Kiểm tra chất lượng** | Không trùng khóa, không có đơn completed thiếu item, số dòng và tổng tiền khớp. | Không công bố chỉ vì truy vấn chạy thành công. |
| **Kết quả/nhật ký chạy** | Run ID, thời điểm chạy, số dòng kết quả, phiên bản SQL, trạng thái PASS/FAIL. | Người khác biết bản nào đã được xác minh. |

Một cấu trúc quản lý phiên bản có thể **đề xuất trong dự án**, ví dụ `analysis/order_kpis.sql`, `analysis/check_order_kpis.py` và `analysis/run_notes.md`. Đây là **ví dụ cách đặt tên trong tài liệu**, không yêu cầu tạo thêm file ở bài học này. Nên lưu trong Git và gắn commit/revision với báo cáo; không đưa thông tin xác thực, token truy cập hoặc dữ liệu cá nhân vào mã nguồn.

### Mẫu bản ghi chạy lại

```yaml
analysis_id: completed_order_kpis
definition_version: "1"
report_timezone: Asia/Ho_Chi_Minh
start_date: "2026-11-01"
end_date_exclusive: "2026-11-08"
included_status: completed
high_value_threshold_vnd: 300000
amount_unit: VND
input_snapshot: "exercise-fixture-v1"
expected_valid_orders: 6
expected_valid_item_lines: 8
expected_revenue_vnd: 1760000
sql_revision: "<điền commit/revision thực tế>"
check_revision: "<điền commit/revision thực tế>"
run_at: "<điền thời điểm thực tế>"
reconciliation_status: "NOT_RUN"
```

Ở đây `input_snapshot = exercise-fixture-v1` chỉ định **bộ dữ liệu minh họa trong bài**. Trong dữ liệu thực, cần dùng ID snapshot hoặc cơ chế truy xuất phiên bản có thể khôi phục. Một dấu thời gian `as_of` không bảo đảm tái lập nếu nguồn cho phép sửa ngược lịch sử mà không lưu phiên bản; khi đó cần lưu trữ snapshot hoặc xác nhận khả năng truy vấn lịch sử tại nguồn.

### Tham số hóa và tránh khác biệt giữa các lần chạy

Truy vấn mẫu ở mục 4 cố ý ghi trực tiếp ngày và ngưỡng để dễ đọc. Khi vận hành, nên truyền chúng qua **tham số có kiểu dữ liệu rõ ràng**, thay vì ghép chuỗi SQL từ đầu vào người dùng. Ngoài việc an toàn hơn, tham số hóa làm rõ rằng **cùng một bộ tham số** đã dùng cho SQL và Python/R.

Khi tái chạy báo cáo có thể thay đổi theo thời gian, nên chọn một trong hai mục tiêu và ghi rõ:

- **Tái hiện lịch sử:** cùng mã, tham số và **cùng snapshot nguồn** phải ra cùng kết quả (nếu hệ thống và phép tính có tính quyết định).
- **Làm mới báo cáo:** cùng logic nhưng dùng snapshot mới, chấp nhận số liệu cập nhật; phải lưu chênh lệch và nguyên nhân như đơn đến muộn, sửa trạng thái hoặc backfill.

Hai mục tiêu khác nhau. Nếu một chỉ số tháng cũ thay đổi vì dữ liệu được sửa, điều đó không tự động là lỗi tái chạy, nhưng **phải có dấu vết** để giải thích và kiểm soát việc công bố lại.

## 8. Bài tập tự kiểm tra

**Bài tập độc lập:** hai cửa hàng X và Y có dữ liệu đơn hoàn tất trong cùng kỳ, đã tính doanh thu mặt hàng sau giảm giá:

| order_id | store_id | order_value_vnd |
|:--|:--|--:|
| R01 | X | 120.000 |
| R02 | X | 350.000 |
| R03 | Y | 300.000 |
| R04 | Y | 100.000 |
| R05 | Y | 500.000 |

Ngưỡng đơn cao là **≥ 300.000 VND**. Giả sử mọi `order_id` là duy nhất, không có đơn ngoài phạm vi, tiền là VND nguyên và không có dữ liệu thiếu. Hãy:

1. Tính số đơn, tổng doanh thu, số đơn cao và tỷ lệ đơn cao **theo cửa hàng** và **toàn bộ**.
2. Viết giả mã cho **hai cách tính độc lập**: SQL nhóm theo `store_id` và Python/R duyệt từng đơn rồi cộng.
3. Nêu **ba thông tin** cần lưu để một người khác tái hiện kết quả đúng sau một tháng.

### Đáp án tự đối chiếu

| Nhóm | Số đơn | Doanh thu (VND) | Đơn ≥ 300.000 | Tỷ lệ đơn cao |
|:--|--:|--:|--:|--:|
| X | 2 | 470.000 | 1 | 50,00% |
| Y | 3 | 900.000 | 2 | 66,67% |
| **Toàn bộ** | **5** | **1.370.000** | **3** | **60,00%** |

Trong SQL, `SUM(order_value_vnd)` và `SUM(CASE WHEN order_value_vnd >= 300000 THEN 1 ELSE 0 END)` trên dữ liệu **một dòng/đơn** là đủ; với Python/R, lặp từng đơn, nhóm theo cửa hàng và cộng riêng hai đại lượng. **Đối chiếu thêm số đơn 2 + 3 = 5** để bảo đảm không bỏ nhóm. Để tái hiện kết quả, cần ít nhất **phiên bản dữ liệu/snapshot**, **mã và phiên bản truy vấn + mã đối chiếu**, **tham số kỳ báo cáo, ngưỡng và định nghĩa KPI**.

## 9. Ghi nhớ

Để kết quả phân tích đáng tin, đừng chỉ hỏi **“SQL có chạy được không?”** mà hãy hỏi **“Có thể tính lại bằng cách độc lập, giải thích mọi sai khác và tái tạo kết quả ở cùng phiên bản dữ liệu không?”**. Chốt định nghĩa KPI, grain, tham số và snapshot; đối chiếu khóa, số dòng và tổng tiền trước khi so tỷ lệ; sau đó lưu mã, phiên bản và nhật ký kiểm tra. Đây là nền tảng của DATA_ANALYTICS trước khi tiếp tục kiểm định, phân khúc, phân tích thử nghiệm hoặc dự báo bằng Python/R.
