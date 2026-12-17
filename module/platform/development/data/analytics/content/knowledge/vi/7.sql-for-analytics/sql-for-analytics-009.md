# CTE và subquery để chia nhỏ logic phân tích

> **Chương:** SQL cho phân tích  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** biết dùng CTE và subquery để chia một câu hỏi kinh doanh thành các bước SQL có thể kiểm tra; giữ đúng cấp độ bản ghi khi tổng hợp; nhận diện khi nào dùng subquery trong `FROM`, `WHERE` hoặc `EXISTS`.

## 1. Vì sao cần chia nhỏ một truy vấn phân tích?

Một câu hỏi tưởng đơn giản như **“Cửa hàng nào có tỷ lệ đơn giá trị cao tốt hơn?”** thường bao gồm nhiều quy tắc: kỳ báo cáo, trạng thái đơn hợp lệ, số tiền của các dòng sản phẩm, ngưỡng “giá trị cao” và mẫu số của tỷ lệ. Nếu dồn mọi thứ vào một câu SQL khó đọc, ta dễ lọc sai, cộng trùng hoặc không biết bước nào gây sai lệch.

Hai công cụ giúp tách logic là:

- **CTE (Common Table Expression)**: kết quả trung gian được đặt tên bằng mệnh đề `WITH` và dùng trong **phạm vi một câu lệnh SQL**. Các CTE có thể tham chiếu CTE đã khai báo trước đó, tạo thành chuỗi bước phân tích dễ đọc.
- **Subquery (truy vấn con)**: câu `SELECT` được đặt bên trong một câu lệnh khác. Nó có thể xuất hiện trong `FROM` như một bảng tạm logic, trong điều kiện `WHERE`/`HAVING`, hoặc làm biểu thức trả về một giá trị.

CTE và subquery **không tự bảo đảm kết quả đúng hay truy vấn chạy nhanh hơn**. Giá trị lớn nhất của chúng trong phân tích là giúp nêu rõ *mỗi bước đang ở cấp độ nào, áp quy tắc gì và tạo kết quả ra sao*.

| Hình thức | Ví dụ ý tưởng | Khi hữu ích |
|:--|:--|:--|
| **CTE** | `WITH orders_in_period AS (...), amounts AS (...) SELECT ...` | Có nhiều bước phụ thuộc nhau; cần đặt tên và kiểm tra từng bước. |
| **Subquery trong `FROM`** (derived table) | `FROM (SELECT ... GROUP BY ...) AS x` | Cần một kết quả trung gian ngắn, dùng ngay ở truy vấn ngoài. |
| **Subquery trả một giá trị (scalar)** | `WHERE amount > (SELECT AVG(amount) FROM ...)` | So sánh từng dòng với một ngưỡng tính từ dữ liệu. |
| **`EXISTS`/`NOT EXISTS`** | `WHERE EXISTS (SELECT 1 FROM ... WHERE ...)` | Kiểm tra có hoặc không có bản ghi liên quan mà không tạo thêm dòng khi JOIN. |

## 2. Bài toán mẫu và dữ liệu đầu vào

**Câu hỏi kinh doanh:** Trong **tháng 11/2026**, với các đơn ở trạng thái **`completed`**, từng cửa hàng có bao nhiêu đơn; tổng giá trị mặt hàng là bao nhiêu; và **bao nhiêu phần trăm số đơn có giá trị từ 300.000 VND trở lên**?

Định nghĩa của bài tập:

1. Một dòng `orders` là **một đơn hàng**; một dòng `order_items` là **một mặt hàng trong đơn**.
2. Chỉ tính đơn có `ordered_at` thuộc **[2026-11-01, 2026-12-01)** và trạng thái `completed`. Trong bảng minh họa, `ordered_at` là kiểu ngày, theo lịch báo cáo Việt Nam.
3. Giá trị mỗi dòng = `quantity × unit_price_vnd − discount_vnd`; giảm giá là **tổng giảm của dòng**, không nhân thêm theo số lượng.
4. **Đơn giá trị cao** là đơn có **tổng** giá trị các dòng **≥ 300.000 VND**; ngưỡng bao gồm cả 300.000.
5. Tỷ lệ đơn giá trị cao = `số đơn giá trị cao / số đơn completed trong kỳ × 100%`. Không tính phí giao hàng, thuế hoặc hoàn tiền ngoài những gì đề bài cung cấp.

Đây là **dữ liệu giả định cho học tập**, không phải số liệu thực của doanh nghiệp.

**Bảng `orders` — mỗi dòng là một đơn:**

| order_id (PK) | store_id | ordered_at | status |
|:--|:--|:--|:--|
| O101 | A | 2026-11-02 | completed |
| O102 | A | 2026-11-04 | completed |
| O103 | A | 2026-11-05 | cancelled |
| O201 | B | 2026-11-03 | completed |
| O202 | B | 2026-11-06 | completed |
| O203 | B | 2026-10-31 | completed |
| O204 | B | 2026-11-07 | completed |

**Bảng `order_items` — mỗi dòng là một mặt hàng, `order_id` là FK:**

| item_id (PK) | order_id (FK) | quantity | unit_price_vnd | discount_vnd |
|:--|:--|--:|--:|--:|
| I01 | O101 | 2 | 100.000 | 20.000 |
| I02 | O101 | 1 | 150.000 | 0 |
| I03 | O102 | 1 | 200.000 | 20.000 |
| I04 | O103 | 1 | 300.000 | 0 |
| I05 | O201 | 3 | 90.000 | 20.000 |
| I06 | O202 | 2 | 100.000 | 0 |
| I07 | O202 | 1 | 200.000 | 50.000 |
| I08 | O203 | 1 | 400.000 | 0 |
| I09 | O204 | 1 | 300.000 | 0 |

**Không thể gắn nhãn đơn “giá trị cao” ngay trên từng dòng `order_items`.** Ví dụ, O101 có hai dòng với giá trị lần lượt **180.000** và **150.000 VND**. Không dòng riêng lẻ nào đạt ngưỡng 300.000, nhưng **cả đơn đạt 330.000 VND**. Đây là lý do cần tính về *grain một dòng/đơn* trước khi phân loại.

## 3. Thiết kế truy vấn thành các bước

Trước khi viết SQL, phác thảo luồng xử lý:

```mermaid
flowchart TD
    A["orders: một dòng/đơn"] --> B["filtered_orders: lọc tháng và completed"]
    C["order_items: một dòng/mặt hàng"] --> D["order_amounts: tính tổng về một dòng/đơn"]
    B --> D
    D --> E["store_kpis: một dòng/cửa hàng"]
    E --> F["SELECT cuối: tỷ lệ, doanh thu, số đơn"]
```

Mỗi bước có **đầu ra và khóa riêng**:

| Bước | Grain của đầu ra | Công việc |
|:--|:--|:--|
| `filtered_orders` | 1 dòng/`order_id` | Lọc ngày và trạng thái; giữ `store_id`. |
| `order_amounts` | 1 dòng/`order_id` | Nối dòng hàng, cộng doanh thu mặt hàng của **cả đơn**. |
| `store_kpis` | 1 dòng/`store_id` | Đếm đơn, đếm đơn đạt ngưỡng, cộng tiền. |
| Truy vấn cuối | 1 dòng/cửa hàng | Tính tỷ lệ và trình bày kết quả. |

### Truy vấn dùng nhiều CTE

Đoạn SQL dưới dùng cú pháp `WITH`, `CASE`, `GROUP BY`, `COALESCE` và `NULLIF` phổ biến. Cú pháp kiểu ngày và `ROUND` có thể cần điều chỉnh theo hệ quản trị SQL; điều kiện kỳ đang giả định `ordered_at` lưu **ngày** chứ không phải timestamp UTC.

```sql
WITH filtered_orders AS (
    SELECT
        o.order_id,
        o.store_id
    FROM orders AS o
    WHERE o.status = 'completed'
      AND o.ordered_at >= DATE '2026-11-01'
      AND o.ordered_at <  DATE '2026-12-01'
),
order_amounts AS (
    SELECT
        o.order_id,
        o.store_id,
        COALESCE(
            SUM(oi.quantity * oi.unit_price_vnd - oi.discount_vnd),
            0
        ) AS order_value_vnd
    FROM filtered_orders AS o
    LEFT JOIN order_items AS oi
        ON oi.order_id = o.order_id
    GROUP BY o.order_id, o.store_id
),
store_kpis AS (
    SELECT
        store_id,
        COUNT(*) AS completed_orders,
        SUM(
            CASE WHEN order_value_vnd >= 300000 THEN 1 ELSE 0 END
        ) AS high_value_orders,
        SUM(order_value_vnd) AS item_revenue_vnd
    FROM order_amounts
    GROUP BY store_id
)
SELECT
    store_id,
    completed_orders,
    high_value_orders,
    item_revenue_vnd,
    ROUND(
        100.0 * high_value_orders / NULLIF(completed_orders, 0),
        2
    ) AS high_value_rate_pct
FROM store_kpis
ORDER BY store_id;
```

**Giải thích từng phần:**

- `filtered_orders` loại O103 do `cancelled` và O203 do nằm ngoài kỳ. Còn **5 đơn**: O101, O102, O201, O202, O204.
- `order_amounts` cộng theo **`order_id`** sau khi nối `order_items`. Đây là chỗ chuyển grain từ dòng hàng về đơn, trước khi xét ngưỡng.
- `store_kpis` dùng `COUNT(*)` vì mỗi dòng của `order_amounts` đại diện **đúng một đơn**. `SUM(CASE ...)` cộng 1 cho đơn đạt ngưỡng, 0 cho đơn khác.
- `NULLIF(completed_orders, 0)` phòng phép chia cho 0 trong công thức tổng quát; trên kết quả thực của `GROUP BY store_id` này mỗi nhóm xuất hiện đều có ít nhất một đơn.
- Dùng `100.0` để tính tỷ lệ theo đơn vị phần trăm và tránh phép chia nguyên trên một số hệ SQL. Tên cột `high_value_rate_pct` nhắc rằng giá trị trả về là **50.00**, không phải **0.50**.

### Kiểm tra thủ công kết quả các CTE

**Đầu ra kỳ vọng của `order_amounts`:**

| order_id | store_id | Phép tính (VND) | order_value_vnd |
|:--|:--|:--|--:|
| O101 | A | `2 × 100.000 − 20.000 + 150.000` | 330.000 |
| O102 | A | `200.000 − 20.000` | 180.000 |
| O201 | B | `3 × 90.000 − 20.000` | 250.000 |
| O202 | B | `2 × 100.000 + 200.000 − 50.000` | 350.000 |
| O204 | B | `300.000` | 300.000 |
| **Tổng** | — | — | **1.410.000** |

**Đầu ra kỳ vọng của câu SQL cuối:**

| store_id | completed_orders | high_value_orders | item_revenue_vnd | high_value_rate_pct |
|:--|--:|--:|--:|--:|
| A | 2 | 1 | 510.000 | **50,00** |
| B | 3 | 2 | 900.000 | **66,67** |

Đối soát toàn bộ chuỗi: **5** đơn hoàn tất, **3** đơn đạt ngưỡng (O101, O202, O204), tổng giá trị mặt hàng **1.410.000 VND** và tỷ lệ gộp **3/5 = 60%**. Không lấy trung bình hai tỷ lệ cửa hàng `(50% + 66,67%) / 2` để gọi đó là tỷ lệ gộp của tất cả đơn vì các cửa hàng có số đơn khác nhau.

> **Quy ước kiểm tra dữ liệu:** `LEFT JOIN` và `COALESCE(..., 0)` trong ví dụ giữ đơn hoàn tất ngay cả khi không có dòng hàng, rồi gán tổng bằng 0. Đây là lựa chọn có ý thức để dễ phát hiện đơn bất thường; trong hệ thống thật, cần kiểm tra đơn completed mà thiếu dòng hàng có hợp lệ hay không, thay vì âm thầm coi nó có giá trị 0. Các cột số tiền phải được xác minh không NULL hoặc có quy tắc xử lý rõ ràng.

## 4. Viết lại một bước bằng subquery trong FROM

Một **derived table** là kết quả của một `SELECT` đặt trong `FROM`. Nó cần **bí danh**, chẳng hạn `a`, để câu SQL bên ngoài tham chiếu các cột. Dưới đây là cách tính **cùng chỉ số** mà không cần đặt tên CTE. Phần trong dấu ngoặc sẽ đưa dữ liệu về **một dòng/đơn**, rồi truy vấn ngoài nhóm theo cửa hàng:

```sql
SELECT
    a.store_id,
    COUNT(*) AS completed_orders,
    SUM(CASE WHEN a.order_value_vnd >= 300000 THEN 1 ELSE 0 END)
        AS high_value_orders,
    SUM(a.order_value_vnd) AS item_revenue_vnd,
    ROUND(
        100.0 * SUM(CASE WHEN a.order_value_vnd >= 300000 THEN 1 ELSE 0 END)
        / NULLIF(COUNT(*), 0),
        2
    ) AS high_value_rate_pct
FROM (
    SELECT
        o.order_id,
        o.store_id,
        COALESCE(
            SUM(oi.quantity * oi.unit_price_vnd - oi.discount_vnd),
            0
        ) AS order_value_vnd
    FROM orders AS o
    LEFT JOIN order_items AS oi
        ON oi.order_id = o.order_id
    WHERE o.status = 'completed'
      AND o.ordered_at >= DATE '2026-11-01'
      AND o.ordered_at <  DATE '2026-12-01'
    GROUP BY o.order_id, o.store_id
) AS a
GROUP BY a.store_id
ORDER BY a.store_id;
```

**Hai truy vấn cần trả cùng kết quả** nếu cùng nguồn và định nghĩa. Với một bước trung gian ngắn, subquery trong `FROM` rất gọn. Khi logic có nhiều bước hoặc cần dùng lại một kết quả trong cùng câu SQL, CTE thường dễ đọc và đối chiếu hơn.

## 5. Subquery trong WHERE: so với một giá trị tổng hợp

Giả sử câu hỏi mới là: **“Đơn nào có giá trị lớn hơn mức trung bình của các đơn hoàn tất trong kỳ?”** Đây là phép so sánh từng đơn với **một giá trị** tính từ nhiều đơn. Ta vẫn tạo `order_amounts` ở grain một dòng/đơn, rồi dùng **scalar subquery**:

```sql
WITH filtered_orders AS (
    SELECT order_id, store_id
    FROM orders
    WHERE status = 'completed'
      AND ordered_at >= DATE '2026-11-01'
      AND ordered_at <  DATE '2026-12-01'
),
order_amounts AS (
    SELECT
        o.order_id,
        o.store_id,
        COALESCE(
            SUM(oi.quantity * oi.unit_price_vnd - oi.discount_vnd), 0
        ) AS order_value_vnd
    FROM filtered_orders AS o
    LEFT JOIN order_items AS oi ON oi.order_id = o.order_id
    GROUP BY o.order_id, o.store_id
)
SELECT order_id, store_id, order_value_vnd
FROM order_amounts
WHERE order_value_vnd > (
    SELECT AVG(order_value_vnd) FROM order_amounts
)
ORDER BY order_id;
```

Tổng giá trị **1.410.000 VND** chia **5 đơn** tạo trung bình **282.000 VND/đơn**. Các đơn có giá trị **lớn hơn** trung bình là **O101 (330.000)**, **O202 (350.000)** và **O204 (300.000)**.

Subquery trong ngoặc ở `WHERE` trả về **một giá trị** nhờ `AVG`. Một subquery đặt tại nơi SQL yêu cầu một giá trị mà trả về **nhiều dòng** sẽ gây lỗi trên đa số hệ quản trị; cần chuyển thành phép so sánh tập hợp thích hợp, dùng `IN`/`EXISTS` hoặc tổng hợp rõ ràng theo bài toán.

**Phân biệt:** `WHERE` lọc các dòng **trước khi** nhóm ở cùng cấp truy vấn; `HAVING` lọc **nhóm sau khi** `GROUP BY`. Trong ví dụ, muốn lọc đơn theo **tổng giá trị đơn**, trước hết cần tính giá trị đơn ở CTE hoặc derived table; không được lọc từng `order_items` theo ngưỡng 300.000 rồi mong kết quả tương đương.

## 6. Subquery có tương quan: EXISTS để kiểm tra quan hệ

**Correlated subquery** tham chiếu cột của truy vấn bên ngoài. `EXISTS` trả về đúng/sai tùy subquery có **ít nhất một dòng**; không cần đếm các dòng khớp, cũng không nhân bản đơn.

Câu hỏi: **“Những đơn completed trong tháng có ít nhất một dòng hàng có đơn giá từ 200.000 VND trở lên?”**

```sql
SELECT o.order_id, o.store_id
FROM orders AS o
WHERE o.status = 'completed'
  AND o.ordered_at >= DATE '2026-11-01'
  AND o.ordered_at <  DATE '2026-12-01'
  AND EXISTS (
      SELECT 1
      FROM order_items AS oi
      WHERE oi.order_id = o.order_id
        AND oi.unit_price_vnd >= 200000
  )
ORDER BY o.order_id;
-- O102, O202, O204
```

Điều kiện `oi.order_id = o.order_id` chính là **liên hệ với dòng ngoài**. `SELECT 1` không có ý nghĩa “lấy một dòng”; `EXISTS` chỉ xem subquery **có dòng hợp lệ hay không**, bất kể subquery chọn cột gì.

Đừng nhầm câu này với “đơn có **tổng giá trị** ít nhất 200.000”: đơn O101 có tổng 330.000 nhưng không có dòng nào có **đơn giá** từ 200.000 trở lên. `EXISTS` ở đây trả lời một câu hỏi về **sự tồn tại của dòng hàng thỏa điều kiện**, khác hẳn tổng tiền của cả đơn.

`NOT EXISTS` làm ngược lại và thường hữu ích khi tìm đơn **chưa có** sự kiện thanh toán, khách **chưa mua lại** hoặc sản phẩm **không xuất hiện** trong đơn hàng. Khi xử lý giá trị `NULL`, `NOT EXISTS` thường tránh được sự nhập nhằng của `NOT IN` nếu tập con có `NULL`.

## 7. Sai lầm thường gặp khi chia truy vấn

| Sai lầm | Hệ quả | Cách kiểm soát |
|:--|:--|:--|
| Chưa xác định grain của CTE | `COUNT(*)` có thể đếm số dòng sản phẩm thay vì số đơn. | Ghi rõ “một dòng/đơn”, “một dòng/cửa hàng” cho mỗi CTE. |
| JOIN nhiều bảng con 1–n rồi mới cộng tiền | Mỗi dòng bị lặp theo số bản ghi khớp ở nhánh khác. | Tổng hợp từng nhánh về đúng grain trước khi JOIN, hoặc chỉ JOIN bảng cần thiết. |
| Lọc sai tầng | Lọc từng dòng hàng theo ngưỡng của **cả đơn** làm mất các đơn đúng điều kiện. | Tính tổng về đơn trước, rồi áp ngưỡng. |
| Dùng `WHERE` thay `HAVING` không đúng chỗ | Không thể lọc kết quả `SUM` của cùng cấp nhóm trong `WHERE`. | Dùng `HAVING SUM(...) ...` hoặc CTE/derived table. |
| So sánh ngày bằng chuỗi thiếu quy ước múi giờ | Lệch kỳ báo cáo quanh nửa đêm. | Dùng kiểu ngày/giờ phù hợp, lọc `[start, end)` trên cùng lịch kinh doanh. |
| Dùng `INNER JOIN` dù phải giữ đơn chưa có dòng con | Đơn bị biến mất khỏi mẫu số. | Xem quy tắc nghiệp vụ; dùng `LEFT JOIN` và kiểm tra số đơn thiếu item. |
| Xem CTE là bảng lưu trữ/luôn nhanh hơn | Dễ kỳ vọng sai về hiệu năng và tính tái sử dụng. | CTE tồn tại trong phạm vi câu lệnh; xem execution plan của hệ SQL thực tế. |
| Dựa vào thứ tự dòng trong CTE | Kết quả thay đổi giữa lần chạy hoặc hệ quản trị. | `ORDER BY` ở **truy vấn cuối** khi cần thứ tự ổn định. |

CTE thông thường chủ yếu giúp **tổ chức câu lệnh**, không nhất thiết được lưu thành bảng vật lý hay tối ưu hơn subquery. Việc engine *inline* hay *materialize* CTE, cách tối ưu subquery tương quan và chi phí đọc lặp phụ thuộc vào hệ quản trị, phiên bản, thống kê dữ liệu và execution plan. Khi dữ liệu lớn, đo bằng `EXPLAIN`/execution plan và thời gian thực tế thay vì đoán từ cú pháp.

### Kiểm tra trung gian bằng cách thay SELECT cuối

Khi phát triển, có thể chạy **một câu lệnh riêng** để xem kết quả giữa các bước, ví dụ giữ nguyên các khai báo `WITH` ở mục 3 nhưng đổi phần cuối thành:

```sql
SELECT *
FROM order_amounts
ORDER BY order_id;
```

Lưu ý: đoạn trên **không phải câu lệnh độc lập** nếu tách khỏi mệnh đề `WITH` khai báo `order_amounts`. CTE chỉ hiện diện trong phạm vi **cùng câu SQL**. Không cần tạo thêm bảng hay view chỉ để kiểm tra một bước.

Nên đối chiếu tối thiểu:

1. Sau `filtered_orders`: số dòng **5**, `COUNT(DISTINCT order_id) = 5`.
2. Sau `order_amounts`: vẫn **5** dòng và **5** mã đơn, `SUM(order_value_vnd) = 1.410.000`.
3. Sau `store_kpis`: **2** dòng (A, B); tổng `completed_orders = 5`, tổng `high_value_orders = 3` và tổng `item_revenue_vnd = 1.410.000`.
4. Kiểm tra thủ công O101 và O202 vì chúng có nhiều dòng hàng; không suy từ kết quả SQL hợp cú pháp rằng phép cộng đã đúng.

## 8. Bài tập thực hành

**Tình huống độc lập với dữ liệu mẫu ở mục 2:** một doanh nghiệp muốn tính tỷ lệ đơn giá trị cao **≥ 250.000 VND** theo cửa hàng. Mọi đơn trong bảng đều được đặt vào tháng 11/2026; doanh thu dòng đã trừ giảm giá và được ghi ở cột `item_value_vnd`.

**Bảng đơn:**

| order_id | store_id | status |
|:--|:--|:--|
| R01 | X | completed |
| R02 | X | completed |
| R03 | Y | completed |
| R04 | Y | cancelled |

**Bảng dòng hàng:**

| item_id | order_id | item_value_vnd |
|:--|:--|--:|
| J01 | R01 | 120.000 |
| J02 | R01 | 80.000 |
| J03 | R02 | 250.000 |
| J04 | R03 | 400.000 |
| J05 | R04 | 500.000 |

**Yêu cầu:** (1) Viết ý tưởng hai bước CTE để đưa dòng hàng về một dòng/đơn và từ đơn về cửa hàng; (2) tính số đơn hoàn tất, số đơn đạt ngưỡng, tỷ lệ và doanh thu theo cửa hàng; (3) giải thích vì sao không nên tính tỷ lệ cao chỉ dựa trên các dòng hàng.

### Đáp án tự đối chiếu

**Kết quả đúng:**

| Cửa hàng | Số đơn completed | Đơn ≥ 250.000 | Tỷ lệ cao | Tổng giá trị đơn (VND) |
|:--|--:|--:|--:|--:|
| X | 2 | 1 (R02) | **50%** | **450.000** |
| Y | 1 | 1 (R03) | **100%** | **400.000** |
| **Tổng** | **3** | **2** | **66,67%** | **850.000** |

Một cách viết bằng CTE, giữ nguyên grain:

```sql
-- Bảng bài tập đặt tên là exercise_orders và exercise_items.
WITH order_amounts AS (
    SELECT
        o.order_id,
        o.store_id,
        SUM(i.item_value_vnd) AS order_value_vnd
    FROM exercise_orders AS o
    JOIN exercise_items AS i
        ON i.order_id = o.order_id
    WHERE o.status = 'completed'
    GROUP BY o.order_id, o.store_id
),
store_summary AS (
    SELECT
        store_id,
        COUNT(*) AS completed_orders,
        SUM(CASE WHEN order_value_vnd >= 250000 THEN 1 ELSE 0 END)
            AS high_value_orders,
        SUM(order_value_vnd) AS item_revenue_vnd
    FROM order_amounts
    GROUP BY store_id
)
SELECT
    store_id,
    completed_orders,
    high_value_orders,
    item_revenue_vnd,
    ROUND(100.0 * high_value_orders / NULLIF(completed_orders, 0), 2)
        AS high_value_rate_pct
FROM store_summary
ORDER BY store_id;
```

Trong bài này, mọi đơn hoàn tất đều có ít nhất một dòng hàng. Nếu dữ liệu thật có đơn completed **không có item**, dùng `JOIN` sẽ loại đơn đó; phải quyết định theo định nghĩa mẫu số và có kiểm tra thiếu dữ liệu trước khi chọn `JOIN` hay `LEFT JOIN`. R01 có hai dòng nhưng chỉ được tính **một** đơn giá trị 200.000; R04 `cancelled` bị loại dù dòng hàng trị giá 500.000. Vì vậy không thể thay `COUNT(*)` tại **grain đơn** bằng số dòng hàng.

## 9. Ghi nhớ và cách áp dụng vào phân tích dữ liệu

Khi một câu SQL có nhiều lớp logic, hãy chia theo chuỗi: **lọc đối tượng hợp lệ → chuẩn hóa về grain cần tính → tổng hợp → so sánh hoặc tính tỷ lệ → kiểm tra số học**. CTE làm rõ từng bước bằng tên có ý nghĩa; subquery trong `FROM` dùng được cho kết quả trung gian ngắn; scalar subquery giúp so sánh với một giá trị chung; `EXISTS` kiểm tra quan hệ mà không tự nhân bản dòng.

**Điểm quyết định không nằm ở việc dùng `WITH` hay ngoặc đơn.** Kết quả đáng tin cậy đến từ định nghĩa KPI, bộ lọc, khóa nối, cấp độ bản ghi, kiểm tra trung gian và đối soát với câu hỏi kinh doanh. Đó là nền tảng để dùng SQL chuẩn bị dữ liệu cho khám phá, kiểm định giả thuyết, phân khúc, thử nghiệm và dự báo bằng Python hoặc R trong DATA_ANALYTICS.
