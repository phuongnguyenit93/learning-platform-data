# Phát hiện đếm trùng và mất đối tượng trong phép nối do AI đề xuất

> **Chương:** Phân tích có AI hỗ trợ  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** nhận biết lỗi nhân bản dòng (join fan-out) và lỗi làm mất đối tượng trong SQL do AI tạo; xác định grain và cardinality trước khi nối; kiểm tra khóa, quan hệ 1:1/1:N/N:M, null, orphan, late data và filter; xây dựng query giữ đúng một dòng ở grain phân tích; đối soát số hàng, số entity và tổng tiền trước/sau join bằng PostgreSQL và pandas; viết test độc lập để reviewer phát hiện lỗi trước khi dùng kết quả cho KPI hoặc quyết định kinh doanh.

## 1. Vì sao một phép JOIN chạy thành công vẫn có thể làm sai báo cáo?

Một chuyên viên phân tích hỏi AI:

> “Hãy tính doanh thu đã capture sau khi trừ refund, đồng thời phân tích theo khách hàng và sản phẩm.”

AI nhìn thấy ba bảng `orders`, `order_items`, `refunds` và tạo một câu SQL có vẻ hợp lý:

```sql
SELECT
    o.customer_id,
    SUM(o.captured_amount_vnd) AS gross_vnd,
    SUM(i.line_amount_vnd) AS item_vnd,
    SUM(r.refund_amount_vnd) AS refund_vnd
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id
LEFT JOIN refunds AS r
  ON r.order_id = o.order_id
WHERE o.order_status = 'captured'
GROUP BY o.customer_id;
```

Query **có thể chạy**, trả về số tiền dương, không báo lỗi cú pháp và thậm chí có đủ các cột mà người yêu cầu muốn. Nhưng nó có hai nguy cơ lớn:

1. Một đơn hàng có nhiều dòng sản phẩm và nhiều refund. Join cả hai bảng chi tiết có thể tạo **tích số dòng**, làm `SUM()` nhân bản tiền đơn hàng, tiền sản phẩm hoặc tiền refund.
2. `JOIN` mặc định là `INNER JOIN`. Những đơn hàng không có dòng sản phẩm hoặc không có refund có thể bị **loại khỏi kết quả**, dù chúng vẫn hợp lệ trong KPI doanh thu.

Đây là lỗi nguy hiểm vì SQL không nhất thiết báo lỗi. Kết quả sai có thể trông rất thuyết phục.

**Nguyên tắc cốt lõi:** trước khi viết `JOIN`, phải biết mỗi bảng có một dòng đại diện cho điều gì, khóa nối có quan hệ cardinality nào và kết quả cần giữ ở grain nào. Sau khi nối, phải chứng minh rằng các entity cần có vẫn còn và các measure không bị nhân bản.

### 1.1. Hai kiểu lỗi cần phân biệt

| Kiểu lỗi | Điều xảy ra | Hậu quả thường gặp |
|:--|:--|:--|
| **Fan-out / nhân bản dòng** | Một dòng phía trái khớp nhiều dòng phía phải; nối thêm một bảng nhiều dòng làm số bản ghi tăng tiếp. | `SUM(amount)`, `COUNT(*)`, số đơn hàng hoặc số user bị thổi phồng. |
| **Row loss / mất dòng** | `INNER JOIN`, filter phía phải, khóa null hoặc không khớp khiến entity biến mất. | Thiếu đơn hàng, khách hàng, refund, sản phẩm hoặc nhóm không có hoạt động. |

Hai lỗi có thể xảy ra **đồng thời**. Một query có thể vừa làm tổng tiền của các đơn còn lại tăng, vừa loại các đơn không có bản ghi ở bảng phụ.

### 1.2. `COUNT(DISTINCT ...)` không tự sửa được mọi lỗi

Đổi `COUNT(*)` thành `COUNT(DISTINCT order_id)` có thể sửa **một phép đếm đơn hàng**, nếu `order_id` đúng là khóa đơn hàng và không có lỗi khác. Nhưng nó **không tự sửa**:

- `SUM(o.captured_amount_vnd)` đã bị lặp;
- `SUM(r.refund_amount_vnd)` bị lặp theo số item;
- Đơn hàng bị mất do inner join;
- Phân bổ tiền về sản phẩm khi refund chỉ gắn ở cấp order;
- Khóa trùng hoặc payload mâu thuẫn.

Tương tự, `SUM(DISTINCT o.captured_amount_vnd)` không phải cách sửa fan-out: hai đơn hàng khác nhau có thể có **cùng số tiền hợp lệ**. `DISTINCT` trên giá trị tiền sẽ xóa một khoản hợp lệ.

## 2. Bắt đầu bằng grain: mỗi dòng đại diện cho cái gì?

**Grain** là mức chi tiết của một bảng hoặc một tập kết quả. Không biết grain thì không thể đánh giá join có làm nhân bản hoặc mất entity hay không.

### 2.1. Grain của bộ dữ liệu minh họa

| Bảng | Grain | Khóa dự kiến | Quan hệ chính |
|:--|:--|:--|:--|
| `orders` | Một dòng/đơn hàng | `order_id` | Một khách hàng có nhiều đơn. |
| `order_items` | Một dòng/mặt hàng trong đơn | `item_id` | Một đơn có nhiều dòng item. |
| `refunds` | Một giao dịch hoàn tiền | `refund_id` | Một đơn có thể có nhiều refund. |

Một đơn hàng có thể có hai item và hai lần refund. Khi join chi tiết:

```text
orders
  O101
   ├── order_items: I1
   ├── order_items: I2
   ├── refunds: R1
   └── refunds: R2

JOIN cả hai bảng chi tiết theo order_id:
  (I1,R1) (I1,R2) (I2,R1) (I2,R2)

Một đơn hàng → 2 × 2 = 4 dòng kết quả.
```

### 2.2. Bốn quan hệ cardinality thường gặp

| Quan hệ | Ý nghĩa | Ví dụ |
|:--|:--|:--|
| **1:1** | Mỗi khóa bên trái khớp tối đa một dòng bên phải. | Một order có một bản ghi snapshot duy nhất theo version đã chọn. |
| **1:N** | Một dòng bên trái khớp nhiều dòng bên phải. | Một order có nhiều item. |
| **N:1** | Nhiều dòng bên trái cùng trỏ về một dòng bên phải. | Nhiều order thuộc một customer. |
| **N:M** | Nhiều dòng ở cả hai phía có thể khớp nhiều dòng. | User thuộc nhiều campaign, campaign có nhiều user qua bridge table. |

`JOIN` không tự biết ý nghĩa nghiệp vụ của quan hệ. Nếu AI giả định một bảng dimension có một dòng/customer trong khi bảng thật có nhiều phiên bản địa chỉ, một order có thể nhân thành nhiều dòng.

### 2.3. Xác định grain đích trước khi nối

Ví dụ câu hỏi:

> “Tính net captured revenue theo khách hàng trong snapshot đã chọn.”

Grain đích là **một dòng/customer** sau khi tổng hợp. Các measure nguồn có grain khác nhau:

- `orders.captured_amount_vnd`: order;
- `order_items.line_amount_vnd`: order-item;
- `refunds.refund_amount_vnd`: refund transaction;
- `customers`: customer.

Không nên nối tất cả bảng raw rồi mới `GROUP BY customer_id`. Cần xác định cách đưa mỗi bảng chi tiết về **cùng grain order** trước, rồi mới tổng hợp sang customer.

### 2.4. Grain không chỉ là số cột trong GROUP BY

Một query `GROUP BY customer_id, order_id` thường có grain order, nhưng chỉ khi:

- `order_id` định danh duy nhất đơn hàng;
- `customer_id` của order không bị thay đổi/nhân bản do join;
- Bảng phụ đã được aggregate hoặc có quan hệ tối đa một dòng/order;
- Không có join theo điều kiện thời gian khớp nhiều phiên bản.

`GROUP BY` sau một join sai không tự làm các phép `SUM()` trở lại đúng. Khi tiền đã được lặp bốn lần, group theo customer chỉ cộng các bản sao đó.

## 3. Bộ dữ liệu giả định để kiểm tra join

Toàn bộ số liệu trong bài là **fixture học tập**, không phải dữ liệu khách hàng thật. Đơn vị tiền là **VND**; số tiền hiển thị dùng dấu phân cách hàng nghìn.

### 3.1. Bảng `orders`

| order_id | customer_id | order_status | captured_amount_vnd |
|:--|:--|:--|--:|
| O101 | C01 | captured | 100.000 |
| O102 | C01 | captured | 200.000 |
| O103 | C02 | captured | 150.000 |
| O104 | C03 | captured | 80.000 |
| O105 | C04 | pending | 60.000 |
| O106 | C04 | captured | 120.000 |

Khóa chính dự kiến: `order_id`. Có **6 đơn hàng**, trong đó **5 đơn captured**, một đơn pending. Tổng gross captured:

\[
100.000+200.000+150.000+80.000+120.000
=\boxed{650.000\ \text{VND}}.
\]

### 3.2. Bảng `order_items`

| item_id | order_id | line_amount_vnd |
|:--|:--|--:|
| I101 | O101 | 60.000 |
| I102 | O101 | 40.000 |
| I103 | O102 | 150.000 |
| I104 | O102 | 50.000 |
| I105 | O103 | 150.000 |
| I106 | O104 | 80.000 |
| I107 | O105 | 60.000 |

O101 có hai dòng item, O102 có hai, O103 và O104 mỗi đơn một dòng, O105 một dòng. **O106 không có item record** trong fixture. Điều này là một vấn đề completeness cần điều tra, không có nghĩa đơn O106 không tồn tại.

### 3.3. Bảng `refunds`

| refund_id | order_id | refund_status | refund_amount_vnd |
|:--|:--|:--|--:|
| R101 | O101 | settled | 10.000 |
| R102 | O101 | settled | 5.000 |
| R103 | O103 | settled | 20.000 |
| R104 | O106 | settled | 10.000 |

O101 có **hai lần refund**, O103 và O106 mỗi đơn một lần; O102 và O104 không có refund record. Refund settled tổng cộng:

\[
10.000+5.000+20.000+10.000
=\boxed{45.000\ \text{VND}}.
\]

### 3.4. Kết quả đúng ở grain order

| order_id | customer_id | gross captured | refund settled | net captured |
|:--|:--|--:|--:|--:|
| O101 | C01 | 100.000 | 15.000 | 85.000 |
| O102 | C01 | 200.000 | 0 | 200.000 |
| O103 | C02 | 150.000 | 20.000 | 130.000 |
| O104 | C03 | 80.000 | 0 | 80.000 |
| O106 | C04 | 120.000 | 10.000 | 110.000 |
| **Tổng** | **4 customers** | **650.000** | **45.000** | **605.000** |

Đây là số đối chiếu chính. O106 vẫn nằm trong gross/net captured dù thiếu item detail. Khi phân tích theo item, phải nêu rõ **120.000 VND giá trị order chưa có item detail**; không được lặng lẽ bỏ đơn hoặc phân bổ tùy ý.

### 3.5. Kết quả đúng theo khách hàng

| customer_id | captured orders | gross VND | refunds VND | net VND |
|:--|--:|--:|--:|--:|
| C01 | 2 | 300.000 | 15.000 | 285.000 |
| C02 | 1 | 150.000 | 20.000 | 130.000 |
| C03 | 1 | 80.000 | 0 | 80.000 |
| C04 | 1 | 120.000 | 10.000 | 110.000 |
| **Tổng** | **5** | **650.000** | **45.000** | **605.000** |

Số khách hàng có đơn captured là **4**, không phải số dòng trong bảng `orders` hay số dòng sau join.

## 4. Tái hiện lỗi fan-out: hai bảng 1:N nối trực tiếp

### 4.1. Vì sao O101 tạo bốn dòng?

Với O101:

- `order_items` có I101, I102: **2 dòng**;
- `refunds` có R101, R102: **2 dòng**.

Điều kiện join chỉ là `order_id`, do đó mọi item khớp mọi refund của cùng order:

| order_id | item_id | refund_id | item VND | refund VND |
|:--|:--|:--|--:|--:|
| O101 | I101 | R101 | 60.000 | 10.000 |
| O101 | I101 | R102 | 60.000 | 5.000 |
| O101 | I102 | R101 | 40.000 | 10.000 |
| O101 | I102 | R102 | 40.000 | 5.000 |

Tổng tiền đơn O101 là 100.000 VND nhưng nếu cộng `captured_amount_vnd` trên bốn dòng thì thành **400.000 VND**. Mỗi item bị lặp hai lần; mỗi refund cũng bị lặp hai lần.

### 4.2. Số dòng của join LEFT trên tất cả đơn captured

Giả sử:

```sql
FROM orders AS o
LEFT JOIN order_items AS i
  ON i.order_id = o.order_id
LEFT JOIN refunds AS r
  ON r.order_id = o.order_id
```

và lọc `o.order_status='captured'`. Số dòng dự kiến:

| Order | Số item | Số refund | Số dòng sau LEFT JOIN |
|:--|--:|--:|--:|
| O101 | 2 | 2 | **2 × 2 = 4** |
| O102 | 2 | 0 | **2 × 1 = 2** |
| O103 | 1 | 1 | **1 × 1 = 1** |
| O104 | 1 | 0 | **1 × 1 = 1** |
| O106 | 0 | 1 | **1 × 1 = 1** |
| **Tổng** | | | **9 dòng** |

Với hai phép LEFT JOIN độc lập theo `order_id`, số dòng mỗi order là:

\[
\max(1,n_{\rm items})\times\max(1,n_{\rm refunds}).
\]

Điều này giải thích tại sao một order không có refund vẫn còn một dòng cho mỗi item, còn order có hai item và hai refund có bốn dòng.

### 4.3. Những tổng bị thổi phồng

Nếu chạy trực tiếp:

```sql
SELECT
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT o.order_id) AS distinct_orders,
    SUM(o.captured_amount_vnd) AS gross_vnd,
    SUM(i.line_amount_vnd) AS item_vnd,
    SUM(r.refund_amount_vnd) AS refund_vnd
FROM orders AS o
LEFT JOIN order_items AS i
  ON i.order_id = o.order_id
LEFT JOIN refunds AS r
  ON r.order_id = o.order_id
WHERE o.order_status = 'captured';
```

Kết quả sai dự kiến:

| Chỉ số | Đúng | Sau join raw | Sai lệch |
|:--|--:|--:|--:|
| Joined rows | 5 orders | **9 rows** | +4 dòng |
| Distinct orders | 5 | **5** | Không đổi |
| Gross captured | 650.000 | **1.150.000** | +500.000 |
| Item amount | 530.000 | **630.000** | +100.000 |
| Refund settled | 45.000 | **60.000** | +15.000 |

`COUNT(DISTINCT order_id)` vẫn trả **5**, nhưng gross, item và refund đã sai. Đây là ví dụ điển hình cho thấy chỉ kiểm số order distinct không đủ để chứng minh query đúng.

### 4.4. Giải thích từng measure bị nhân

- **Gross:** O101 được lặp 4 lần thay vì 1; O102 được lặp 2 lần; các đơn còn lại một lần. Tổng thành 1.150.000 VND.
- **Refund:** hai refund của O101 mỗi refund bị lặp theo 2 item, thành 30.000 VND thay vì 15.000. Refund O103 và O106 không bị lặp trong fixture.
- **Item:** hai item O101 mỗi item bị lặp theo 2 refund, tổng item của O101 tăng từ 100.000 lên 200.000 VND. Các order không có refund không bị lặp thêm.
- **Customer:** C01 vẫn là một khách, nhưng nếu cộng gross theo customer thì 600.000 VND thay vì 300.000 VND.

### 4.5. Vì sao GROUP BY sau JOIN không sửa được fan-out?

Giả sử query thêm `GROUP BY customer_id`. Các dòng O101 đã lặp vẫn được cộng vào cùng nhóm C01. `GROUP BY` chỉ gộp dòng theo khóa; nó không biết bản sao nào được sinh ra do join.

**Cách sửa nằm trước phép join:** đưa mỗi bảng chi tiết về grain cần nối (ở đây là một dòng/order), hoặc dùng một phép tính đúng grain riêng. Không trông chờ `DISTINCT` hay `GROUP BY` ở cuối query cứu một join sai.

## 5. Tái hiện lỗi mất đối tượng: INNER JOIN và filter phía phải

### 5.1. INNER JOIN `order_items` làm mất order không có item

Query:

```sql
SELECT
    o.order_id,
    o.customer_id,
    o.captured_amount_vnd
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id
WHERE o.order_status = 'captured';
```

O106 là captured nhưng không có item record nên bị loại. Kết quả chỉ còn **4 order** và **3 customer**:

| Kiểm tra | Đúng từ `orders` | Sau INNER JOIN items |
|:--|--:|--:|
| Captured orders | 5 | **4** |
| Unique customers | 4 | **3** |
| Gross captured VND | 650.000 | **530.000** (trước khi xử lý fan-out khác) |
| Order bị mất | — | **O106** |

Đây không nhất thiết là lỗi nếu câu hỏi là “doanh thu của những đơn có item detail hợp lệ”. Nhưng nếu KPI là **tổng captured orders/revenue**, phép INNER JOIN làm sai population.

### 5.2. INNER JOIN thêm `refunds` làm mất đơn không có refund

Nếu tiếp tục:

```sql
JOIN refunds AS r
  ON r.order_id = o.order_id
```

thì O102 và O104 cũng biến mất vì chúng không có refund row. Kết quả chỉ giữ O101 và O103, tức **2 trong 5 đơn captured**; O105 pending đã bị loại theo status.

Đơn hàng không có refund là trường hợp bình thường, không phải bản ghi cần loại khỏi gross captured revenue.

### 5.3. LEFT JOIN có thể bị biến thành INNER JOIN bởi WHERE

Query dưới đây nhìn như dùng LEFT JOIN:

```sql
SELECT o.order_id,r.refund_amount_vnd
FROM orders AS o
LEFT JOIN refunds AS r
  ON r.order_id=o.order_id
WHERE o.order_status='captured'
  AND r.refund_status='settled';
```

Nhưng điều kiện `r.refund_status='settled'` ở `WHERE` loại các dòng mà `r.*` là `NULL`. Kết quả tương đương inner join về điều kiện đó: order không có refund bị mất.

Nếu mục tiêu là giữ **mọi captured order** và chỉ nối refund settled, có thể lọc phía phải trong CTE hoặc trong `ON`:

```sql
SELECT o.order_id,r.refund_amount_vnd
FROM orders AS o
LEFT JOIN refunds AS r
  ON r.order_id=o.order_id
 AND r.refund_status='settled'
WHERE o.order_status='captured';
```

Điều kiện nằm trong `ON` giới hạn dòng được khớp nhưng vẫn giữ dòng trái không có match. Tuy vậy, query này **vẫn có nhiều dòng/order** nếu có nhiều refund; cần aggregate refund về một dòng/order trước khi tính net.

### 5.4. NULL và “không có bản ghi” không phải lúc nào cũng đồng nghĩa số 0

Sau LEFT JOIN:

- Không có refund row → các cột refund là `NULL`;
- Có refund row nhưng `refund_amount_vnd` bị thiếu → giá trị amount `NULL`;
- Có refund row với amount bằng 0 → amount là 0.

Ba tình trạng này khác nhau về chất lượng dữ liệu và nghiệp vụ. Dùng `COALESCE(SUM(refund_amount_vnd),0)` có thể cần cho phép tính net **nếu không có refund record thực sự nghĩa là không refund**; nhưng phải giữ thêm `COUNT(refund_id)` hoặc cờ để không che missing amount trong một refund đã tồn tại.

### 5.5. FULL OUTER JOIN giúp tìm chênh lệch, nhưng không tự xác định nguyên nhân

Khi đối soát hai danh sách khóa, `FULL OUTER JOIN` hoặc hai anti-join có thể tìm:

- Khóa chỉ có ở nguồn A;
- Khóa chỉ có ở nguồn B;
- Khóa có ở cả hai.

Một order không có item detail có thể là legacy, pipeline trễ, mapping sai hoặc dữ liệu bị mất. SQL chỉ tìm được **điểm không khớp**; owner nghiệp vụ cần xác định đó là trạng thái hợp lệ hay lỗi nguồn.

## 6. Mẫu an toàn: aggregate từng bảng về grain order trước khi JOIN

### 6.1. Quy tắc “một dòng/order trước khi nối”

Vì mục tiêu là tính gross, refund và net theo order/customer, ta chuẩn hóa:

- `orders`: đã có một dòng/order;
- `item_by_order`: một dòng/order, tổng số dòng item và tổng tiền item;
- `refund_by_order`: một dòng/order, tổng số refund settled và số dòng refund;
- Sau đó mới nối các tập dữ liệu có **tối đa một dòng/order**.

Sơ đồ:

```text
orders (1 row/order) ───────────────┐
                                   ├─ LEFT JOIN → order_facts
order_items → GROUP BY order_id ───┤                1 row/order
  (1 row/order after aggregate)    │
refunds → GROUP BY order_id ───────┘
  (1 row/order after aggregate)
                                      ↓
                               GROUP BY customer
```

### 6.2. Query PostgreSQL đã đưa mỗi bảng chi tiết về cùng grain

```sql
-- PostgreSQL; giả định bảng nguồn có khóa như fixture.
WITH captured_orders AS (
    SELECT
        order_id,
        customer_id,
        captured_amount_vnd
    FROM orders
    WHERE order_status = 'captured'
),
item_by_order AS (
    SELECT
        order_id,
        COUNT(*) AS item_line_count,
        COUNT(line_amount_vnd) AS item_amount_count,
        SUM(line_amount_vnd) AS item_total_vnd
    FROM order_items
    GROUP BY order_id
),
refund_by_order AS (
    SELECT
        order_id,
        COUNT(*) AS refund_rows,
        COUNT(refund_amount_vnd) AS refund_amount_count,
        SUM(refund_amount_vnd) AS refund_total_vnd
    FROM refunds
    WHERE refund_status = 'settled'
    GROUP BY order_id
),
order_facts AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.captured_amount_vnd AS gross_vnd,
        i.item_line_count,
        i.item_amount_count,
        i.item_total_vnd,
        r.refund_rows,
        r.refund_amount_count,
        CASE
          WHEN r.refund_rows IS NULL THEN 0
          ELSE r.refund_total_vnd
        END AS refund_vnd
    FROM captured_orders AS o
    LEFT JOIN item_by_order AS i
      ON i.order_id = o.order_id
    LEFT JOIN refund_by_order AS r
      ON r.order_id = o.order_id
)
SELECT
    COUNT(*) AS captured_orders,
    COUNT(DISTINCT customer_id) AS customers,
    SUM(gross_vnd) AS gross_vnd,
    SUM(refund_vnd) AS refund_vnd,
    CASE
      WHEN COUNT(*) FILTER (
        WHERE refund_rows IS NOT NULL
          AND refund_amount_count <> refund_rows
      ) = 0
      THEN SUM(gross_vnd-refund_vnd)
      ELSE NULL
    END AS net_vnd,
    COUNT(*) FILTER (
      WHERE item_line_count IS NULL
    ) AS orders_without_item_detail,
    COUNT(*) FILTER (
      WHERE item_line_count IS NOT NULL
        AND item_amount_count <> item_line_count
    ) AS orders_with_missing_item_amount,
    COUNT(*) FILTER (
      WHERE refund_rows IS NOT NULL
        AND refund_amount_count <> refund_rows
    ) AS orders_with_missing_refund_amount,
    SUM(item_total_vnd) AS item_detail_total_vnd
FROM order_facts;
```

Kết quả mong đợi:

| Cột | Kết quả |
|:--|--:|
| `captured_orders` | **5** |
| `customers` | **4** |
| `gross_vnd` | **650.000** |
| `refund_vnd` | **45.000** |
| `net_vnd` | **605.000** |
| `orders_without_item_detail` | **1** |
| `orders_with_missing_item_amount` | **0** |
| `orders_with_missing_refund_amount` | **0** |
| `item_detail_total_vnd` | **530.000** |

Query giữ O106 trong doanh thu và báo rõ O106 thiếu item detail. Nó không giả vờ rằng tổng item bắt buộc phải bằng tổng captured amount; sự khác biệt **120.000 VND** là tín hiệu để kiểm tra thuế, phí, legacy mapping, thiếu item hay định nghĩa amount.

Nếu có refund record nhưng amount bị thiếu, query đặt `net_vnd` thành NULL thay vì âm thầm bỏ order đó khỏi tổng. Cần xử lý missing amount và chạy lại đối soát trước khi công bố net.

### 6.3. Vì sao phải giữ số dòng refund và số amount không null?

Trong CTE, `refund_rows` và `refund_amount_count` được giữ riêng:

- Không có refund record: `refund_rows IS NULL`; theo contract, refund bằng 0.
- Có refund record và tất cả amount hợp lệ: dùng `refund_total_vnd`.
- Có refund record nhưng amount null: `refund_rows` có giá trị, `refund_total_vnd` có thể null; query giữ null để lộ lỗi dữ liệu thay vì tự biến thành 0.

Một lựa chọn khác là tạo cờ `refund_amount_missing` và đưa các order này vào hàng đợi kiểm tra. Không nên dùng `COALESCE()` một cách máy móc để làm báo cáo “đẹp”.

### 6.4. Tổng hợp lên customer sau khi đã có một dòng/order

```sql
WITH captured_orders AS (
    SELECT order_id,customer_id,captured_amount_vnd
    FROM orders
    WHERE order_status='captured'
),
item_by_order AS (
    SELECT order_id,COUNT(*) AS item_line_count,
           SUM(line_amount_vnd) AS item_total_vnd
    FROM order_items
    GROUP BY order_id
),
refund_by_order AS (
    SELECT order_id,COUNT(*) AS refund_rows,
           COUNT(refund_amount_vnd) AS refund_amount_count,
           SUM(refund_amount_vnd) AS refund_total_vnd
    FROM refunds
    WHERE refund_status='settled'
    GROUP BY order_id
),
order_facts AS (
    SELECT
      o.order_id,o.customer_id,o.captured_amount_vnd,
      i.item_line_count,i.item_total_vnd,
      r.refund_rows,r.refund_amount_count,
      CASE WHEN r.refund_rows IS NULL THEN 0
           ELSE r.refund_total_vnd END AS refund_vnd
    FROM captured_orders AS o
    LEFT JOIN item_by_order AS i USING(order_id)
    LEFT JOIN refund_by_order AS r USING(order_id)
)
SELECT
    customer_id,
    COUNT(*) AS captured_orders,
    SUM(captured_amount_vnd) AS gross_vnd,
    SUM(refund_vnd) AS refund_vnd,
    CASE WHEN COUNT(*) FILTER (
      WHERE refund_rows IS NOT NULL
        AND refund_amount_count <> refund_rows
    )=0
    THEN SUM(captured_amount_vnd-refund_vnd)
    ELSE NULL END AS net_vnd,
    COUNT(*) FILTER (
      WHERE refund_rows IS NOT NULL
        AND refund_amount_count <> refund_rows
    ) AS orders_with_missing_refund_amount,
    COUNT(*) FILTER (
      WHERE item_line_count IS NULL
    ) AS orders_without_item_detail
FROM order_facts
GROUP BY customer_id
ORDER BY customer_id;
```

Kết quả customer đúng như bảng mục 3.5. CTE `order_facts` có grain một order, vì vậy `COUNT(*)` ở query cuối đếm đơn hàng; nếu bỏ bước aggregate trước join, số dòng không còn tương đương số order.

### 6.5. Nếu thật sự cần phân tích refund theo item thì phải có quy tắc phân bổ

Refund trong fixture gắn với **order**, không có `item_id`. Vì vậy không thể tự gắn refund 10.000 VND vào một sản phẩm cụ thể chỉ bằng cách join `refunds` với `order_items`.

Muốn báo cáo net theo item cần một trong các cơ sở:

- Nguồn refund có `item_id` đáng tin cậy;
- Bảng phân bổ refund chính thức ở cấp item;
- Một quy tắc phân bổ được nghiệp vụ/Finance phê duyệt (ví dụ tỷ trọng giá trị item đủ điều kiện), có xử lý thuế/discount/shipping;
- Hoặc chỉ báo **gross theo item** và **refund theo order** ở hai bảng riêng, không giả vờ có net item.

**Không được nhân toàn bộ refund order lên từng item.** Nếu cần phân bổ, phải chứng minh tổng phân bổ của các item bằng refund order và lưu phương pháp.

## 7. Kiểm tra cardinality, orphan và row loss trước/sau JOIN

### 7.1. Kiểm khóa chính ở từng bảng

```sql
-- Mỗi order_id phải có đúng một dòng trong orders.
SELECT order_id,COUNT(*) AS rows_per_key
FROM orders
GROUP BY order_id
HAVING COUNT(*)<>1;

-- Mỗi item_id phải duy nhất.
SELECT item_id,COUNT(*) AS rows_per_key
FROM order_items
GROUP BY item_id
HAVING COUNT(*)<>1;

-- Mỗi refund_id phải duy nhất.
SELECT refund_id,COUNT(*) AS rows_per_key
FROM refunds
GROUP BY refund_id
HAVING COUNT(*)<>1;
```

Kết quả mong đợi cho fixture là **không có dòng nào**. Nếu `orders.order_id` bị trùng, ngay cả `captured_orders` cũng không còn một dòng/order; aggregate bảng con không thể sửa được nguồn bên trái bị duplicate.

### 7.2. Kiểm tra orphan bằng anti-join

Item không có order tương ứng:

```sql
SELECT i.*
FROM order_items AS i
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.order_id=i.order_id
);
```

Refund không có order tương ứng:

```sql
SELECT r.*
FROM refunds AS r
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.order_id=r.order_id
);
```

Captured order không có item detail:

```sql
SELECT o.order_id,o.customer_id,o.captured_amount_vnd
FROM orders AS o
WHERE o.order_status='captured'
  AND NOT EXISTS (
      SELECT 1
      FROM order_items AS i
      WHERE i.order_id=o.order_id
  );
```

Với fixture, truy vấn cuối trả O106. Đây là **unmatched left entity** cần phân loại; không nhất thiết phải xóa hoặc loại nó.

### 7.3. Kiểm tra quan hệ 1:N dự kiến

```sql
SELECT
    o.order_id,
    COUNT(i.item_id) AS item_rows
FROM orders AS o
LEFT JOIN order_items AS i
  ON i.order_id=o.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
```

Kết quả số item: O101=2, O102=2, O103=1, O104=1, O105=1, O106=0. Với refund, O101=2, O103=1, O106=1; các order còn lại=0. Các phân bố này giải thích vì sao join raw tạo 9 dòng.

### 7.4. So sánh số lượng trước và sau join

Một phép kiểm tổng quát:

```sql
WITH captured AS (
    SELECT *
    FROM orders
    WHERE order_status='captured'
),
joined AS (
    SELECT o.order_id,o.customer_id,
           i.item_id,r.refund_id
    FROM captured AS o
    LEFT JOIN order_items AS i USING(order_id)
    LEFT JOIN refunds AS r USING(order_id)
)
SELECT
    (SELECT COUNT(*) FROM captured) AS source_rows,
    (SELECT COUNT(DISTINCT order_id) FROM captured)
        AS source_distinct_orders,
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT order_id) AS joined_distinct_orders,
    COUNT(DISTINCT customer_id) AS joined_customers
FROM joined;
```

Fixture:

| source_rows | source_distinct_orders | joined_rows | joined_distinct_orders | joined_customers |
|--:|--:|--:|--:|--:|
| **5** | **5** | **9** | **5** | **4** |

Số `joined_rows` tăng không phải lúc nào cũng sai: nếu kết quả đích là order-item-refund combinations thì 9 dòng có thể đúng. Nhưng nếu đích là order facts, phải aggregate hoặc giữ grain order; kiểm `joined_distinct_orders` một mình không đủ.

### 7.5. Kiểm fan-out ở cấp từng key

```sql
WITH item_counts AS (
    SELECT order_id,COUNT(*) AS n_items
    FROM order_items
    GROUP BY order_id
),
refund_counts AS (
    SELECT order_id,COUNT(*) AS n_refunds
    FROM refunds
    WHERE refund_status='settled'
    GROUP BY order_id
)
SELECT
    o.order_id,
    COALESCE(i.n_items,0) AS n_items,
    COALESCE(r.n_refunds,0) AS n_refunds,
    GREATEST(1,COALESCE(i.n_items,0))
      * GREATEST(1,COALESCE(r.n_refunds,0))
      AS expected_left_join_rows
FROM orders AS o
LEFT JOIN item_counts AS i USING(order_id)
LEFT JOIN refund_counts AS r USING(order_id)
WHERE o.order_status='captured'
ORDER BY o.order_id;
```

O101 có expected 4 dòng; O102 có 2; O103, O104, O106 mỗi order một dòng. Đây là một cách giải thích/ước tính fan-out trước khi chạy query lớn.

### 7.6. Kiểm tính bảo toàn measure

Với KPI order-level:

- `COUNT(*)` của `order_facts` phải bằng số captured orders sau khi đã xác minh `orders.order_id` duy nhất;
- `SUM(gross_vnd)` phải bằng tổng captured amount trên nguồn `orders`;
- `SUM(refund_vnd)` phải bằng tổng refund settled đã aggregate ở nguồn;
- `SUM(net_vnd)` phải bằng `SUM(gross)-SUM(refund)` theo cùng snapshot/policy;
- Số order thiếu item detail phải được báo riêng.

Nếu một measure không bảo toàn, đừng sửa bằng một hệ số chia cho số item. Hãy truy ngược key, filter, join cardinality và định nghĩa measure.

## 8. Những bẫy khác khi AI đề xuất JOIN

### 8.1. Join bằng tên gần giống nhưng sai khóa

Các cột `customer_id`, `order_id`, `account_id`, `external_id` có thể đều là integer/string và trông hợp lý, nhưng không cùng ý nghĩa. Nối `orders.customer_id = refunds.order_id` có thể:

- Không khớp phần lớn dòng;
- Tình cờ khớp một vài giá trị;
- Tạo kết quả có vẻ không rỗng nhưng hoàn toàn sai.

Không xác nhận khóa chỉ dựa vào kiểu dữ liệu hoặc tên cột. Cần schema, foreign key, data dictionary hoặc owner xác nhận.

### 8.2. Khóa ghép nhưng chỉ nối một phần

Một bảng có grain `(tenant_id, order_id)` nhưng AI chỉ nối bằng `order_id`. Nếu hai tenant cùng có ID O101, dòng sẽ khớp chéo. Khóa nối cần đủ các thành phần:

```sql
ON a.tenant_id = b.tenant_id
AND a.order_id = b.order_id
```

Không tự thêm/bỏ thành phần khóa mà chưa hiểu uniqueness và scope.

### 8.3. Null key và khác biệt giữa SQL với pandas

Trong SQL, biểu thức `NULL = NULL` không trả TRUE; vì vậy hai khóa null không match bằng phép bằng thông thường. Trong pandas, `merge()` có thể ghép các hàng có khóa null với nhau, khác với kỳ vọng từ SQL.

Nếu key null là invalid:

- Đếm và báo riêng trước join;
- Không tự thay mọi null thành cùng một chuỗi `"UNKNOWN"` rồi nối;
- Quyết định có loại, giữ unmatched hay ánh xạ bằng một key surrogate được duyệt;
- Kiểm lại số dòng và số entity sau khi xử lý.

Nếu nghiệp vụ thật sự cần ghép hai trạng thái “không biết” với nhau, phải có quy tắc rõ, không dùng null như một wildcard.

### 8.4. `NOT IN` và NULL

`NOT IN (subquery)` có thể cho kết quả khó hiểu khi tập con chứa NULL. Với kiểm tra orphan, `NOT EXISTS` thường dễ diễn giải hơn:

```sql
SELECT i.*
FROM order_items AS i
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.order_id=i.order_id
);
```

Nhưng vẫn cần kiểm `i.order_id IS NULL` riêng; `NOT EXISTS` trả về các dòng null key như orphan, điều có thể đúng cho QA nhưng cần ghi rõ.

### 8.5. Join dimension theo thời gian có thể khớp nhiều phiên bản

Một bảng lịch sử trạng thái/segment có nhiều phiên bản/customer:

| customer_id | valid_from | valid_to | segment |
|:--|:--|:--|:--|
| C01 | 01/01 | 01/06 | New |
| C01 | 01/06 | NULL | Returning |

Join chỉ theo `customer_id` sẽ nối order C01 với **cả hai phiên bản**. Cần join theo thời điểm giao dịch:

```sql
ON o.customer_id = d.customer_id
AND o.order_at >= d.valid_from
AND o.order_at < COALESCE(d.valid_to,TIMESTAMP '9999-12-31')
```

Sau đó vẫn cần kiểm không có khoảng thời gian overlap khiến một order match nhiều dimension rows, và không có khoảng trống nếu nghiệp vụ đòi mỗi order phải có segment.

### 8.6. Filter và thời điểm dữ liệu

Một bảng refund có thể chứa:

- `refund_created_at`: lúc yêu cầu được tạo;
- `refund_settled_at`: lúc tiền hoàn tất;
- `available_at`: lúc warehouse có dữ liệu.

KPI net theo settlement phải chọn đúng `refund_status`, business timestamp và as-of. Lọc theo `created_at` nhưng gọi là “refund đã thanh toán” có thể tính cả yêu cầu bị từ chối. Dùng `available_at` tương lai so với snapshot có thể tạo **look-ahead leakage**.

### 8.7. Duplicate ingestion và duplicate business event

Một `refund_id` lặp do pipeline retry khác với hai refund thật có hai ID khác nhau. Trước khi `DISTINCT`, cần:

- Xác định stable business key;
- Kiểm payload trùng có giống nhau không;
- Nếu cùng ID nhưng amount/status khác, đánh dấu conflict;
- Chọn bản ghi theo source version/ingested timestamp đã được quy định;
- Giữ audit số dòng bị loại và lý do.

Không dùng `SELECT DISTINCT *` như một cách chữa chung: hai event hợp lệ có cùng toàn bộ giá trị hiển thị vẫn có thể là hai event khác nhau, còn một event trùng ID nhưng payload khác thì DISTINCT không xử lý được.

## 9. Kiểm chứng độc lập bằng pandas

### 9.1. Dựng đúng fixture và xác nhận khóa

Đoạn code dưới đây tạo lại ba bảng nhỏ bằng dữ liệu tổng hợp. Mục tiêu là **tái hiện fan-out và kiểm kết quả sau aggregate**, không kết nối database hay đọc dữ liệu bên ngoài.

```python
import pandas as pd

orders = pd.DataFrame([
    ("O101","C01","captured",100_000),
    ("O102","C01","captured",200_000),
    ("O103","C02","captured",150_000),
    ("O104","C03","captured",80_000),
    ("O105","C04","pending",60_000),
    ("O106","C04","captured",120_000),
],columns=[
    "order_id","customer_id","order_status",
    "captured_amount_vnd"
])

items = pd.DataFrame([
    ("I101","O101",60_000),
    ("I102","O101",40_000),
    ("I103","O102",150_000),
    ("I104","O102",50_000),
    ("I105","O103",150_000),
    ("I106","O104",80_000),
    ("I107","O105",60_000),
],columns=["item_id","order_id","line_amount_vnd"])

refunds = pd.DataFrame([
    ("R101","O101","settled",10_000),
    ("R102","O101","settled",5_000),
    ("R103","O103","settled",20_000),
    ("R104","O106","settled",10_000),
],columns=[
    "refund_id","order_id","refund_status",
    "refund_amount_vnd"
])

assert orders["order_id"].is_unique
assert items["item_id"].is_unique
assert refunds["refund_id"].is_unique
assert orders["order_id"].notna().all()
assert items["order_id"].notna().all()
assert refunds["order_id"].notna().all()

captured = orders.loc[
    orders["order_status"].eq("captured")
].copy()
assert len(captured) == 5
assert captured["order_id"].nunique() == 5
```

### 9.2. Tái hiện join sai và đo mức nhân bản

```python
raw_items = captured.merge(
    items,
    on="order_id",
    how="left",
    validate="one_to_many"
)

# Sau khi join items, phía trái đã có nhiều dòng/order.
# validate many_to_many cho phép quan hệ này nhưng không
# kiểm chứng cardinality; dùng nó ở đây để minh họa lỗi.
raw_join = raw_items.merge(
    refunds.loc[refunds["refund_status"].eq("settled")],
    on="order_id",
    how="left",
    validate="many_to_many"
)

assert len(raw_items) == 7
assert len(raw_join) == 9
assert raw_join["order_id"].nunique() == 5
assert raw_join["captured_amount_vnd"].sum() == 1_150_000
assert raw_join["line_amount_vnd"].sum() == 630_000
assert raw_join["refund_amount_vnd"].sum() == 60_000
```

`validate="many_to_many"` không phải một kiểm tra an toàn: pandas cho phép quan hệ nhiều-nhiều mà không xác minh đó có phải cardinality mong muốn hay không. Ở ví dụ này nó được dùng **có chủ ý để tái hiện lỗi**.

### 9.3. Aggregate từng bảng con rồi merge one-to-one

```python
item_by_order = (
    items.groupby("order_id",as_index=False)
    .agg(
        item_line_count=("item_id","size"),
        item_amount_count=("line_amount_vnd","count"),
        item_total_vnd=(
            "line_amount_vnd",
            lambda s:s.sum(min_count=1)
        ),
    )
)

settled_refunds = refunds.loc[
    refunds["refund_status"].eq("settled")
].copy()
refund_by_order = (
    settled_refunds.groupby("order_id",as_index=False)
    .agg(
        refund_rows=("refund_id","size"),
        refund_amount_count=("refund_amount_vnd","count"),
        refund_total_vnd=(
            "refund_amount_vnd",
            lambda s:s.sum(min_count=1)
        ),
    )
)

assert item_by_order["order_id"].is_unique
assert refund_by_order["order_id"].is_unique

safe = captured.merge(
    item_by_order,
    on="order_id",
    how="left",
    validate="one_to_one",
    indicator="item_match"
).merge(
    refund_by_order,
    on="order_id",
    how="left",
    validate="one_to_one",
    indicator="refund_match"
)

# Chỉ không có refund record mới được quy về 0.
# Có refund record nhưng amount NULL phải tiếp tục lộ ra.
safe["refund_vnd"] = safe["refund_total_vnd"].where(
    safe["refund_rows"].notna(),0
)
safe["net_vnd"] = (
    safe["captured_amount_vnd"]-safe["refund_vnd"]
)

assert len(safe) == 5
assert safe["order_id"].is_unique
assert safe["captured_amount_vnd"].sum() == 650_000
assert safe["refund_vnd"].sum() == 45_000
assert safe["net_vnd"].sum() == 605_000
assert safe["item_total_vnd"].sum() == 530_000
assert safe["item_line_count"].isna().sum() == 1
assert safe.loc[
    safe["order_id"].eq("O106"),"item_match"
].iloc[0] == "left_only"
```

### 9.4. Tổng hợp customer và giữ cờ chất lượng

```python
customer_facts = (
    safe.groupby("customer_id",as_index=False)
    .agg(
        captured_orders=("order_id","nunique"),
        gross_vnd=("captured_amount_vnd","sum"),
        refund_vnd=("refund_vnd","sum"),
        net_vnd=("net_vnd","sum"),
        orders_without_item_detail=(
            "item_line_count",
            lambda s:s.isna().sum()
        ),
    )
)

assert len(customer_facts) == 4
assert customer_facts["captured_orders"].sum() == 5
assert customer_facts["gross_vnd"].sum() == 650_000
assert customer_facts["refund_vnd"].sum() == 45_000
assert customer_facts["net_vnd"].sum() == 605_000
print(customer_facts.sort_values("customer_id"))
```

### 9.5. Khác biệt NULL giữa pandas và SQL

Trong pandas, `merge()` có thể ghép các khóa null với nhau. Vì thế, nếu nghiệp vụ yêu cầu key phải có giá trị, nên kiểm tra trước:

```python
for table_name,table,key in [
    ("orders",orders,"order_id"),
    ("items",items,"order_id"),
    ("refunds",refunds,"order_id"),
]:
    if table[key].isna().any():
        raise ValueError(
            f"{table_name}.{key} contains null join keys"
        )
```

Nếu cần giữ dòng có key null để điều tra, tách chúng thành một tập **unmatched/null-key audit** trước khi merge. Không để hành vi mặc định của thư viện quyết định quy tắc nghiệp vụ.

## 10. Bộ kiểm thử join nên có trước khi dùng KPI

### 10.1. Kiểm tra trước join

- [ ] Grain của bảng trái và bảng phải đã ghi bằng câu rõ ràng.
- [ ] Key join đúng về nghiệp vụ, không chỉ trùng tên hoặc kiểu dữ liệu.
- [ ] Khóa duy nhất ở phía được kỳ vọng là 1:1/N:1.
- [ ] Khóa null, duplicate và orphan đã được đo.
- [ ] Quan hệ cardinality được xác minh bằng dữ liệu hoặc constraint.
- [ ] Filter, status, timezone, as-of và version được thống nhất.
- [ ] Mỗi measure có grain và quy tắc cộng gộp riêng.

### 10.2. Kiểm tra sau join

- [ ] Đếm số dòng trước/sau và số distinct key ở grain đích.
- [ ] So sánh entity bị mất bằng anti-join hoặc merge indicator.
- [ ] Kiểm fan-out per key, không chỉ nhìn tổng số dòng.
- [ ] Đối soát từng measure additive với nguồn đã lọc cùng điều kiện.
- [ ] Kiểm NULL, zero, missing record và record có amount null riêng.
- [ ] Kiểm tổng theo nhóm cộng lại bằng tổng toàn bộ khi nhóm loại trừ nhau.
- [ ] Xác minh không có duplicate entity ở kết quả cuối nếu đích là one row/entity.
- [ ] Ghi số orphan/unmatched và owner xử lý.

### 10.3. Relationship tests trong pipeline

Một pipeline có thể tự động hóa các kiểm tra:

| Test | Ý nghĩa | Ví dụ |
|:--|:--|:--|
| **unique** | Key phải duy nhất ở grain đã định. | `orders.order_id`, `refunds.refund_id`. |
| **not null** | Key bắt buộc không được thiếu. | `orders.order_id`, `order_items.order_id`. |
| **relationships** | Foreign key phải tham chiếu entity hợp lệ. | `refunds.order_id` phải có trong `orders`. |
| **accepted values** | Status nằm trong tập cho phép. | `captured`, `pending`, `cancelled`. |
| **row-count guard** | Số dòng sau transform nằm trong ngưỡng hợp lý. | Một order facts row/order. |
| **measure reconciliation** | Tổng tiền trước/sau phải bảo toàn theo contract. | Gross 650.000, refund 45.000, net 605.000. |
| **fan-out guard** | Quan hệ join không vượt cardinality mong muốn. | `order_facts.order_id` unique. |
| **coverage guard** | Đo tỷ lệ match/missing. | O106 thiếu item detail. |

Tên test framework có thể khác nhau; điều quan trọng là **định nghĩa expected behavior và làm pipeline fail hoặc cảnh báo khi vi phạm**. Một test `relationships` có thể kiểm foreign key, nhưng không tự chứng minh join không fan-out.

### 10.4. Các assertion trọng yếu cho fixture

```text
Source:
  captured order rows = 5
  captured order_id distinct = 5
  captured gross = 650000 VND
  settled refund rows = 4
  settled refund total = 45000 VND

Safe order_facts:
  rows = 5
  distinct order_id = 5
  gross = 650000 VND
  refund = 45000 VND
  net = 605000 VND
  orders without item detail = 1 (O106)

Raw detail join:
  rows = 9
  distinct orders = 5
  gross = 1150000 VND (FAIL)
  item = 630000 VND (FAIL)
  refund = 60000 VND (FAIL)
```

Đây là expected output của **fixture**. Với production, thay số cố định bằng các invariant và tolerance có lý do; không đặt một số tổng hard-code rồi coi mọi thay đổi kinh doanh là lỗi.

### 10.5. Một test phải phát hiện cả fan-out lẫn row loss

Nếu chỉ kiểm:

```sql
COUNT(DISTINCT order_id) = source distinct order_id
```

thì raw LEFT JOIN có 9 dòng vẫn pass vì có đủ 5 order distinct. Nếu chỉ kiểm `SUM(gross)` thì inner join có thể làm tổng thấp hơn và raw fan-out làm tổng cao hơn; nhưng hai lỗi khác nhau có thể bù nhau trong một dataset nào đó.

Một bộ kiểm tốt kết hợp:

1. **Uniqueness ở grain đích**;
2. **Coverage/matched entity**;
3. **Cardinality per key**;
4. **Measure reconciliation**;
5. **Expected null/missing behavior**.

## 11. Những tình huống join nâng cao

### 11.1. Bridge table cho quan hệ nhiều-nhiều

Ví dụ user tham gia nhiều campaign và campaign có nhiều user:

```text
users
  1 row/user

campaigns
  1 row/campaign

user_campaigns
  1 row/user × campaign membership
```

Join `users` → `user_campaigns` → `campaigns` có grain **user-campaign membership**, không còn grain user. Nếu sau đó cộng số dư tài khoản theo user, số dư có thể bị lặp theo số campaign.

Cách xử lý phụ thuộc câu hỏi:

- Nếu đếm **membership**, grain user-campaign là đúng;
- Nếu đếm **unique users theo campaign**, dùng distinct user trong từng campaign;
- Nếu tổng hợp **balance theo user**, không cộng balance sau khi user đã được nhân theo campaign;
- Nếu cần phân bổ một amount cho campaign, phải có attribution/allocation rule được duyệt.

### 11.2. Semi-join: lọc sự tồn tại mà không nhân dòng

Nếu câu hỏi chỉ là “lấy orders có ít nhất một refund settled”, không cần join toàn bộ refund rows:

```sql
SELECT o.*
FROM orders AS o
WHERE o.order_status='captured'
  AND EXISTS (
      SELECT 1
      FROM refunds AS r
      WHERE r.order_id=o.order_id
        AND r.refund_status='settled'
  );
```

`EXISTS` kiểm tra sự tồn tại và giữ một dòng/order từ `orders`, dù một order có nhiều refund. Đây thường là cách rõ hơn khi bảng phải chỉ dùng để lọc.

### 11.3. Anti-join: tìm entity chưa có bản ghi phụ

```sql
SELECT o.*
FROM orders AS o
WHERE o.order_status='captured'
  AND NOT EXISTS (
      SELECT 1
      FROM refunds AS r
      WHERE r.order_id=o.order_id
        AND r.refund_status='settled'
  );
```

Query trả O102 và O104 trong fixture. Nếu mục tiêu là “đơn không có refund”, anti-join là đúng. Nếu mục tiêu là “tổng doanh thu captured”, **không được chỉ giữ các đơn có refund**.

### 11.4. Lựa chọn một phiên bản dimension trước khi join

Nếu bảng dimension có lịch sử, cần xác định version đúng tại thời điểm fact. Có thể dùng `ROW_NUMBER()` sau khi lọc interval hợp lệ, nhưng chỉ khi tie-breaker có ý nghĩa nghiệp vụ:

```sql
WITH candidate_versions AS (
    SELECT
        o.order_id,
        d.segment,
        ROW_NUMBER() OVER (
            PARTITION BY o.order_id
            ORDER BY d.valid_from DESC,d.version_id DESC
        ) AS rn
    FROM orders AS o
    JOIN customer_segment_history AS d
      ON d.customer_id=o.customer_id
     AND o.order_at>=d.valid_from
     AND o.order_at<COALESCE(
           d.valid_to,TIMESTAMP '9999-12-31'
         )
)
SELECT order_id,segment
FROM candidate_versions
WHERE rn=1;
```

Đây chỉ là pattern. Nếu hai version overlap, chọn `rn=1` có thể **che lỗi dữ liệu lịch sử**. Phải có test phát hiện overlap trước, và version tie-breaker được chủ dữ liệu xác nhận.

### 11.5. Nhiều event cho một entity: chọn latest hay aggregate?

Một bảng event có nhiều trạng thái/order. AI có thể đề xuất `ROW_NUMBER() ... ORDER BY event_at DESC` để lấy trạng thái mới nhất. Cần hỏi:

- “Latest” theo `event_at` hay `available_at`?
- Có event đến muộn làm thứ tự ingest khác business time không?
- Hai event cùng timestamp có tie-breaker ổn định không?
- Cần snapshot trạng thái tại **as-of** nào?
- Event duplicate có cùng ID hay là hai chuyển trạng thái hợp lệ?

Nếu câu hỏi là **trạng thái tại thời điểm lịch sử**, không lấy trạng thái mới nhất hiện tại rồi gắn ngược vào quá khứ. Cần point-in-time logic.

## 12. Cách yêu cầu AI đề xuất JOIN có thể kiểm chứng

### 12.1. Đưa đủ thông tin trước khi yêu cầu code

Đừng chỉ gửi “hãy join orders, items và refunds”. Cung cấp:

1. **Business question:** chỉ số nào cần tính và quyết định dùng chỉ số đó?
2. **Grain từng bảng:** một dòng/order, order-item hay refund transaction?
3. **Primary/foreign keys:** khóa nào duy nhất, khóa nào có thể lặp?
4. **Expected cardinality:** quan hệ 1:1, 1:N, N:1 hay N:M?
5. **Target grain:** kết quả cần một dòng/customer, order, item hay campaign?
6. **Measure definitions:** amount nào cộng được ở grain nào, currency, status?
7. **Join semantics:** entity không có match phải giữ hay loại? Vì sao?
8. **Time policy:** event time, available time, as-of, timezone và validity interval.
9. **Data quality:** null keys, duplicate IDs, orphan, late events, legacy records.
10. **Validation:** expected row counts, totals, coverage và assertions.

Nếu thiếu các thông tin quan trọng, yêu cầu AI liệt kê câu hỏi cần xác nhận thay vì tự giả định.

### 12.2. Prompt mẫu cho bài toán nhiều bảng chi tiết

```text
Bạn là trợ lý viết SQL cho phân tích dữ liệu.

BUSINESS QUESTION:
Tính gross captured, settled refund và net captured theo customer.

SCHEMA / GRAIN:
- orders: một dòng/order; order_id là khóa dự kiến duy nhất.
- order_items: một dòng/item; một order có thể có nhiều item.
- refunds: một dòng/refund transaction; một order có thể có nhiều refund.

KEYS:
- orders.order_id
- order_items.order_id → orders.order_id
- refunds.order_id → orders.order_id

MEASURES:
- orders.captured_amount_vnd: gross ở grain order.
- order_items.line_amount_vnd: gross item ở grain item.
- refunds.refund_amount_vnd: refund settled ở grain refund.

FILTER:
- Chỉ orders.order_status='captured'.
- Chỉ refunds.refund_status='settled'.
- Không tự loại captured orders thiếu item hoặc không có refund.

TARGET GRAIN:
- Một dòng/order trước khi tổng hợp một dòng/customer.

REQUIRED OUTPUT:
1. Nêu cardinality dự kiến và nguy cơ fan-out.
2. Đề xuất aggregate mỗi bảng con về order_id trước khi join.
3. Giữ cờ order thiếu item và refund amount null.
4. Viết PostgreSQL SQL.
5. Dự báo số dòng và tổng gross/refund/net trên fixture.
6. Viết kiểm tra uniqueness, orphan, coverage và measure reconciliation.
7. Nêu những điều không thể suy ra, đặc biệt refund allocation theo item.

CONSTRAINTS:
- Không tự tạo cột hoặc khóa chưa được cung cấp.
- Không dùng SUM(DISTINCT amount) để chữa fan-out.
- Không dùng INNER JOIN nếu nó làm mất captured orders hợp lệ.
- Tách assumption khỏi dữ kiện.
- Nếu thiếu schema hoặc policy, dừng và hỏi.
```

### 12.3. Bắt AI dự báo tác động của join trước khi viết query

Yêu cầu AI tạo bảng:

| Bảng | Grain nguồn | Rows per key | Grain sau join dự kiến | Measure có thể bị nhân |
|:--|:--|:--|:--|:--|
| orders | order | 1 | order | captured amount |
| order_items | order-item | 0..N/order | order-item | order amount nếu chưa aggregate |
| refunds | refund | 0..N/order | order-item × refund | item amount và refund amount |

Sau đó hỏi:

- Một order có 2 item, 3 refund sẽ tạo bao nhiêu dòng?
- Order không có item có còn trong kết quả không?
- Order không có refund có còn trong kết quả không?
- COUNT(*), COUNT(DISTINCT order_id), SUM(gross) và SUM(refund) sẽ phản ứng ra sao?
- Cần aggregate ở grain nào để measure được cộng đúng?

AI có thể tính sai phép nhân hoặc bỏ sót trường hợp null; reviewer phải tự đối chiếu bằng bảng cardinality.

## 13. Reviewer đọc SQL AI tạo theo trình tự nào?

### 13.1. Đọc FROM/JOIN trước SELECT

Một quy trình hiệu quả:

1. Xác định bảng nền và population gốc;
2. Đọc từng JOIN, điều kiện ON và cardinality;
3. Đếm khả năng mỗi key khớp 0, 1 hay nhiều dòng;
4. Xác định INNER, LEFT, RIGHT, FULL có làm mất entity không;
5. Kiểm filter trong WHERE có loại dòng null từ phía phải không;
6. Xác định grain sau mỗi bước join;
7. Sau đó mới đọc SELECT, SUM, COUNT, GROUP BY.

Đọc SELECT trước dễ bị phân tâm bởi tên cột đẹp và bỏ qua việc population đã thay đổi ở FROM.

### 13.2. Tạo một “join ledger” cho query phức tạp

Với mỗi bước, ghi lại:

| Bước | Input grain | Join key | Cardinality | Output grain | Rows dự kiến | Kiểm tra |
|:--|:--|:--|:--|:--|--:|:--|
| 1. Captured orders | order | — | — | order | 5 | order_id unique |
| 2. Join item aggregate | order | order_id | 1:0..1 | order | 5 | one row/order |
| 3. Join refund aggregate | order | order_id | 1:0..1 | order | 5 | one row/order |
| 4. Aggregate customer | order | customer_id | N:1 grouping | customer | 4 | totals reconcile |

Nếu một bước không biết output grain hoặc row count dự kiến, chưa nên đưa query vào dashboard/KPI.

### 13.3. Kiểm tra mỗi measure theo “nguồn sở hữu”

Một nguyên tắc hữu ích là measure nên được tính ở **grain nguồn của nó** trước khi nối:

- Gross captured thuộc order; aggregate từ orders;
- Item amount thuộc order-item; aggregate từ order_items;
- Refund thuộc refund transaction; aggregate từ refunds;
- Sau đó join các aggregate về order.

Đừng để một measure ở grain refund quyết định số lần lặp của measure ở grain item. Đừng để dimension nhiều phiên bản quyết định số lần lặp của order amount.

### 13.4. Không lấy DISTINCT làm thuốc chữa

Các cách dễ bị AI đề xuất nhưng có thể sai:

| Cách | Vì sao không phải cách sửa chung |
|:--|:--|
| SELECT DISTINCT * | Không xóa được các dòng có khác item/refund ID; có thể xóa nhầm event hợp lệ giống nhau. |
| SUM(DISTINCT amount) | Hai order khác nhau có thể có cùng amount; sẽ mất giá trị hợp lệ. |
| COUNT(DISTINCT order_id) | Sửa được một count, không sửa sum đã bị nhân hoặc entity bị mất. |
| GROUP BY order_id sau join | Các bản sao đã bị cộng trong aggregate; group không biết bản sao nào thừa. |
| Chia tổng cho số item | Cardinality thay đổi theo order; không xử lý refund, null, missing hay nhiều bảng. |
| Đổi INNER thành LEFT tất cả | Có thể giữ entity nhưng vẫn fan-out và vẫn sai filter/measure. |

**Sửa tại grain và cardinality trước khi tính**, không chữa con số ở cuối.

## 14. Bài tập độc lập: phát hiện fan-out và row loss

**Bài tập này là một ca riêng**, không cộng dồn với bộ O101–O106. Đơn vị tiền là VND; mọi dữ liệu đều giả định.

### 14.1. Dữ liệu

```text
orders:
order_id  customer_id  status     captured_amount
P201      X            captured   90000
P202      X            captured   120000
P203      Y            captured   80000
P204      Z            captured   50000

order_items:
item_id   order_id     line_amount
J1        P201         50000
J2        P201         40000
J3        P202         120000
J4        P204         50000

refunds:
refund_id order_id     status     refund_amount
Q1        P201         settled    5000
Q2        P201         settled    10000
Q3        P203         settled    20000
```

Các quan hệ:

- `orders`: một dòng/order;
- `order_items`: nhiều dòng/order;
- `refunds`: nhiều dòng/order;
- P203 không có item detail;
- P202 và P204 không có refund;
- P201 có 2 item và 2 refund.

### 14.2. Câu hỏi

1. Tính gross captured, refund settled và net đúng ở grain order.
2. Có bao nhiêu captured orders và customers?
3. Nếu LEFT JOIN raw cả items và refunds, mỗi order tạo bao nhiêu dòng? Tổng joined rows là bao nhiêu?
4. Tính `SUM(captured_amount)`, `SUM(line_amount)` và `SUM(refund_amount)` trên raw join. Chúng sai lệch bao nhiêu so với tổng đúng?
5. Nếu INNER JOIN với items, order nào mất? Nếu tiếp tục INNER JOIN refunds, những order nào còn?
6. Viết cách sửa bằng cách aggregate từng bảng con theo `order_id` trước khi join.
7. Nêu ít nhất năm assertions hoặc relationship tests cần có.
8. Nếu refund chỉ gắn với order, có thể phân bổ refund của P201 cho J1/J2 như thế nào? Điều gì cần được phê duyệt?

## 15. Đáp án bài tập

### 15.1. Số đúng ở grain order

| Order | Gross captured | Refund settled | Net |
|:--|--:|--:|--:|
| P201 | 90.000 | 15.000 | 75.000 |
| P202 | 120.000 | 0 | 120.000 |
| P203 | 80.000 | 20.000 | 60.000 |
| P204 | 50.000 | 0 | 50.000 |
| **Tổng** | **340.000** | **35.000** | **305.000** |

Có **4 captured orders** và **3 customers** (X, Y, Z).

### 15.2. Số dòng sau raw LEFT JOIN

| Order | Item rows | Refund rows | Joined rows |
|:--|--:|--:|--:|
| P201 | 2 | 2 | **4** |
| P202 | 1 | 0 | **1** |
| P203 | 0 | 1 | **1** |
| P204 | 1 | 0 | **1** |
| **Tổng** | | | **7** |

### 15.3. Các tổng bị nhân

| Measure | Đúng | Sau raw join | Sai lệch |
|:--|--:|--:|--:|
| Gross captured | 340.000 | **610.000** | +270.000 |
| Item amount | 260.000 | **350.000** | +90.000 |
| Refund | 35.000 | **50.000** | +15.000 |
| Distinct orders | 4 | **4** | Không đổi |

Tính:

- Gross: P201 lặp 4 lần = 360.000; cộng P202 120.000, P203 80.000, P204 50.000 → **610.000**.
- Item: hai item P201 bị lặp theo hai refund, tổng 180.000; cộng P202 120.000 và P204 50.000 → **350.000**.
- Refund: hai refund P201 bị lặp theo hai item, tổng 30.000; cộng refund P203 20.000 → **50.000**.

### 15.4. Các order bị mất

- INNER JOIN items loại **P203** vì không có item detail.
- INNER JOIN refunds sau đó chỉ giữ **P201**; P202 và P204 không có refund row.
- Nếu KPI là captured revenue, cả ba trường hợp mất này đều không được loại chỉ vì thiếu bảng phụ.

### 15.5. Cách sửa

Aggregate `order_items` và `refunds` theo `order_id`, tạo tối đa một dòng/order cho mỗi bảng phụ, sau đó LEFT JOIN vào captured orders. Giữ cờ P203 thiếu item detail; giữ cờ các order không có refund record; chỉ quy refund về 0 khi không có refund record theo đúng contract.

### 15.6. Test cần có

- `orders.order_id` unique và not null;
- `order_items.item_id` và `refunds.refund_id` unique;
- Foreign keys không có orphan ngoài policy;
- `order_facts` có 4 dòng và 4 order distinct;
- Gross 340.000, refund 35.000, net 305.000;
- P203 xuất hiện trong `orders_without_item_detail`;
- Raw join có 7 dòng, phát hiện fan-out P201;
- Không mất P202/P204 chỉ vì không có refund.

### 15.7. Refund theo item

Không có dữ liệu cho biết Q1/Q2 liên quan đến J1 hay J2. Có thể phân bổ theo tỷ trọng giá trị item **nếu Finance/nghiệp vụ phê duyệt**, nhưng phải ghi đây là allocation rule, kiểm tổng phân bổ bằng 15.000 VND và không gọi là refund item được quan sát trực tiếp. Nếu chưa có quy tắc, chỉ báo refund ở grain order.

## 16. Checklist cuối trước khi chấp nhận JOIN do AI đề xuất

### 16.1. Ngữ nghĩa và grain

- [ ] Câu hỏi kinh doanh và target grain được ghi rõ.
- [ ] Mỗi bảng có grain, key và owner.
- [ ] Cardinality 1:1, 1:N, N:1 hoặc N:M được xác minh.
- [ ] Mọi measure được tính ở grain nguồn hoặc grain hợp lệ trước khi join.
- [ ] Key ghép đủ tenant/account/version khi cần.
- [ ] Dimension lịch sử có điều kiện thời gian và không overlap.

### 16.2. Giữ đúng population

- [ ] Join type được chọn theo population cần giữ.
- [ ] Không dùng INNER JOIN chỉ vì AI mặc định.
- [ ] Filter bảng phải được đặt đúng giữa `ON`, CTE và `WHERE`.
- [ ] Entity không có bản ghi phụ vẫn được giữ nếu metric yêu cầu.
- [ ] Orphan, null key và unmatched được đo và phân loại.
- [ ] `EXISTS`/anti-join được cân nhắc nếu chỉ cần kiểm sự tồn tại.

### 16.3. Chống nhân bản measure

- [ ] Bảng chi tiết 1:N đã aggregate về grain đích trước khi nối với fact khác.
- [ ] Không join hai bảng raw nhiều-nhiều rồi cộng tiền.
- [ ] Không dùng `SUM(DISTINCT amount)` hoặc chia tổng cho số dòng để chữa fan-out.
- [ ] Đếm raw rows và distinct entity riêng.
- [ ] Kiểm fan-out per key, không chỉ tổng row count.
- [ ] Tổng measure trước/sau được đối soát theo cùng filter/snapshot.
- [ ] Refund, item, payment và event có quy tắc allocation riêng nếu grain khác nhau.

### 16.4. Null, duplicate và thời gian

- [ ] Null key được kiểm trước join; không tự map null thành cùng một key.
- [ ] Duplicate business IDs được xử lý theo quy tắc, conflict được đưa ra.
- [ ] Không nhầm missing record với amount null hoặc zero.
- [ ] Event time, available time, as-of, timezone và maturity được giữ.
- [ ] Không dùng dimension/event tương lai cho snapshot lịch sử.
- [ ] pandas và SQL có thể khác hành vi null join; test rõ.

### 16.5. Kiểm chứng và phê duyệt

- [ ] Có query/test độc lập đối soát kết quả.
- [ ] Có assertions cho uniqueness, coverage, row count và measure.
- [ ] Có fixture chứa 0-match, 1-match, nhiều match và duplicate.
- [ ] Có người review hiểu nghiệp vụ xác nhận khóa và filter.
- [ ] Ghi phiên bản query, source snapshot, test result và giới hạn.
- [ ] Chưa xác minh thì không gắn nhãn “đã đúng” hoặc phát hành KPI.

**Ghi nhớ:** AI có thể viết một phép JOIN hợp lệ về cú pháp nhưng sai về cardinality hoặc population. Hãy kiểm **grain → key → cardinality → join type/filter → row coverage → measure reconciliation**. Aggregate các bảng con về cùng grain trước khi nối; giữ unmatched entity có ý nghĩa; đo riêng missing detail. Chỉ khi các kiểm tra đó đạt, kết quả join mới đủ tin cậy để dùng trong phân tích và khuyến nghị kinh doanh.
