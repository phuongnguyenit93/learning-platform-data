# Tổng hợp dòng hàng và thanh toán riêng trước khi nối vào bảng đơn

Trong **DATA_ANALYTICS**, phân tích dữ liệu bắt đầu từ câu hỏi kinh doanh và kết thúc bằng kết quả có thể kiểm tra để hỗ trợ quyết định. SQL thường là bước đầu để chuẩn bị dữ liệu trước khi dùng Python hoặc R khám phá dữ liệu, phân khúc, kiểm định giả thuyết, phân tích thử nghiệm hay dự báo. Nếu SQL nhân bản dòng và cộng trùng số tiền, các bước phân tích tiếp theo có thể rất tinh vi nhưng vẫn đưa ra khuyến nghị sai.

Bài thuộc chương **Bài toán kinh doanh với SQL** tập trung vào một lỗi phổ biến: bảng **đơn hàng** có quan hệ một-nhiều với **dòng hàng** và cũng có quan hệ một-nhiều với **giao dịch thanh toán**. Nếu nối trực tiếp cả hai bảng con vào đơn rồi mới `SUM`, số dòng bị nhân chéo (*fan-out*), dẫn đến giá trị hàng và số tiền thanh toán bị cộng lặp. Cách giải quyết là **tổng hợp từng bảng con về cùng grain một dòng/đơn trước**, rồi mới nối hai kết quả vào bảng đơn.

Toàn bộ tên bảng, dữ liệu, ngày và số tiền trong bài là **ví dụ giả định**. SQL minh họa theo cú pháp phổ biến, có thể cần điều chỉnh tên cột và cú pháp thời gian theo hệ quản trị được dùng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định **grain** của mỗi bảng và số dòng kỳ vọng sau từng phép JOIN.
2. Giải thích nguyên nhân hai quan hệ một-nhiều tạo ra **fan-out** và lỗi khi `SUM`.
3. Viết SQL **tổng hợp dòng hàng** và **tổng hợp thanh toán** riêng theo `order_id` trước khi nối về bảng `orders`.
4. Tính đúng giá trị hàng, tiền thu, tiền hoàn, tiền thu ròng và phân biệt ý nghĩa kinh doanh của chúng.
5. Dùng kiểm tra tính duy nhất, đối soát tổng và xử lý NULL/đơn thiếu dữ liệu để xác minh kết quả.
6. Chuẩn bị một bảng mức đơn tin cậy cho EDA, phân khúc, dashboard và các phân tích tiếp theo.

## 2. Bài toán: “Giá trị đơn và tiền đã thu theo từng đơn là bao nhiêu?”

Giả sử bộ phận kinh doanh cần một báo cáo theo đơn gồm:

- Ngày tạo và trạng thái đơn.
- Số dòng hàng, tổng số lượng sản phẩm, giá trị hàng theo giá đã ghi tại thời điểm đặt.
- Tổng tiền **đã thu thành công** (*captured amount*).
- Tổng tiền **đã hoàn thành công** (*refunded amount*).
- **Tiền thu ròng theo giao dịch** = tiền thu thành công − tiền hoàn thành công.

Ba nguồn giả định:

| Bảng | Khóa chính mong đợi | Grain | Quan hệ với `orders` |
| --- | --- | --- | --- |
| `orders` | `order_id` | **Một dòng / đơn** | Bảng cha |
| `order_items` | `item_id` | **Một dòng / dòng hàng** | Một đơn có thể có nhiều dòng hàng |
| `payment_transactions` | `transaction_id` | **Một dòng / giao dịch hoặc lần thử thanh toán** | Một đơn có thể có nhiều giao dịch |

**Giả định trong ví dụ:** mỗi dòng hàng có `quantity` là số nguyên dương và `unit_price` là giá VND theo một đơn vị hàng, chưa có giảm giá, thuế hay phí vận chuyển. Mọi `amount` thanh toán là số **không âm** tính bằng VND; giao dịch `refund` được ghi bằng loại giao dịch chứ không bằng số âm. Một giao dịch `failed` không tạo ra tiền thu/hoàn. Trong hệ thống thật phải xác nhận các quy tắc này bằng data dictionary và chủ sở hữu nghiệp vụ.

### Bảng `orders`

| order_id | order_date | order_status | currency |
| --- | --- | --- | --- |
| O101 | 2026-11-01 | completed | VND |
| O102 | 2026-11-01 | completed | VND |
| O103 | 2026-11-02 | cancelled | VND |

### Bảng `order_items`

| item_id | order_id | quantity | unit_price (VND) | Thành tiền |
| --- | --- | ---: | ---: | ---: |
| I101a | O101 | 2 | 100.000 | 200.000 |
| I101b | O101 | 1 | 50.000 | 50.000 |
| I102a | O102 | 1 | 120.000 | 120.000 |
| I103a | O103 | 1 | 80.000 | 80.000 |

Giá trị dòng hàng được tính:

\[
\text{Line amount}=\text{quantity}\times\text{unit\_price}.
\]

Vì thế **O101 có hai dòng hàng và tổng 250.000 VND**; O102 là 120.000 VND; O103 có dòng hàng 80.000 VND dù đơn bị hủy. **Có dòng hàng không đồng nghĩa đó là doanh thu đã ghi nhận.**

### Bảng `payment_transactions`

| transaction_id | order_id | payment_type | payment_status | amount (VND) |
| --- | --- | --- | --- | ---: |
| P101a | O101 | capture | succeeded | 150.000 |
| P101b | O101 | capture | succeeded | 100.000 |
| P101c | O101 | capture | failed | 50.000 |
| P102a | O102 | capture | succeeded | 120.000 |
| P102b | O102 | refund | succeeded | 20.000 |

Đơn O103 **chưa có giao dịch thanh toán**. O101 được thu thành công qua **hai giao dịch** tổng 250.000 VND; giao dịch thất bại 50.000 VND không được cộng vào tiền thu. O102 thu 120.000 VND và hoàn 20.000 VND nên tiền thu ròng còn **100.000 VND**.

Từ đây, một báo cáo đúng theo **mức đơn** phải có **đúng ba dòng**, không phụ thuộc tổng số dòng hàng hay số lần thanh toán.

## 3. Vì sao JOIN trực tiếp hai bảng con làm số tiền tăng giả?

Hãy xem truy vấn dễ viết nhưng **sai nếu muốn tổng hợp độc lập cả hai số tiền**:

~~~sql
-- ANTI-PATTERN: ví dụ để nhận diện lỗi fan-out.
SELECT
    o.order_id,
    SUM(i.quantity * i.unit_price) AS item_amount_wrong,
    SUM(
        CASE
            WHEN p.payment_status = 'succeeded'
             AND p.payment_type = 'capture'
            THEN p.amount
            WHEN p.payment_status = 'succeeded'
             AND p.payment_type = 'refund'
            THEN -p.amount
            ELSE 0
        END
    ) AS net_paid_wrong
FROM orders AS o
LEFT JOIN order_items AS i
       ON i.order_id = o.order_id
LEFT JOIN payment_transactions AS p
       ON p.order_id = o.order_id
GROUP BY o.order_id;
~~~

Lỗi nằm ở **số dòng trung gian**, xảy ra **trước** khi `GROUP BY` và `SUM` chạy:

- O101 có **2 dòng hàng × 3 giao dịch = 6 dòng** sau JOIN. Mỗi dòng hàng bị lặp ba lần; mỗi giao dịch bị lặp hai lần.
- O102 có **1 dòng hàng × 2 giao dịch = 2 dòng**.
- O103 có **1 dòng hàng và không có giao dịch**; `LEFT JOIN` vẫn giữ **1 dòng** với cột thanh toán NULL.

Với O101, tiền hàng bị tính thành \(250\,000\times3=750\,000\) VND, còn tiền thu ròng bị tính thành \(250\,000\times2=500\,000\) VND. Cả hai đều sai. O102 bị tính tiền hàng thành \(120\,000\times2=240\,000\) VND dù chỉ có một dòng hàng; tiền thu ròng của O102 tình cờ vẫn đúng do phía hàng chỉ có một dòng. Đây chính là lý do lỗi có thể khó phát hiện trong kiểm thử sơ sài.

| Đơn | Dòng hàng | Giao dịch | Dòng trung gian sau `LEFT JOIN` | Tiền hàng đúng | Tiền hàng sai | Thu ròng đúng | Thu ròng sai |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| O101 | 2 | 3 | **6** | 250.000 | **750.000** | 250.000 | **500.000** |
| O102 | 1 | 2 | **2** | 120.000 | **240.000** | 100.000 | 100.000 |
| O103 | 1 | 0 | **1** | 80.000 | 80.000 | 0 | 0 |
| **Tổng** | **4** | **5** | **9** | **450.000** | **1.070.000** | **350.000** | **600.000** |

Kết quả sai của toàn bộ ba đơn là **1.070.000 VND tiền hàng** thay vì 450.000 VND và **600.000 VND thu ròng** thay vì 350.000 VND. Truy vấn sai này vẫn có thể trả về đúng **3 mã đơn phân biệt**, nên kiểm tra mỗi `COUNT(DISTINCT o.order_id)` là chưa đủ.

### Quy tắc tổng quát về fan-out

Với đơn \(o\) có \(m_o\) dòng hàng và \(n_o\) giao dịch thanh toán, JOIN trực tiếp có thể tạo \(m_o\times n_o\) cặp khi cả hai số dương. Với `LEFT JOIN`, một bên trống vẫn tạo dòng có NULL bên đó; số dòng tương ứng xấp xỉ \(\max(1,m_o)\times\max(1,n_o)\).

**Hệ quả:** muốn tính tổng các giá trị ở cấp dòng hàng và thanh toán, hãy tổng hợp **mỗi bảng ở đúng mức order_id**, trước khi ghép với bảng đơn. Không nên sửa lỗi bằng `SUM(DISTINCT amount)`: hai dòng hàng hoặc hai lần thu có **cùng số tiền** vẫn là hai dòng hợp lệ, và `DISTINCT` có thể làm mất một khoản thật.

## 4. Bước 1 — Tổng hợp dòng hàng thành một dòng cho mỗi đơn

~~~sql
WITH item_totals AS (
    SELECT
        order_id,
        COUNT(*) AS line_count,
        SUM(quantity) AS total_units,
        SUM(quantity * unit_price) AS item_amount
    FROM order_items
    GROUP BY order_id
)
SELECT *
FROM item_totals
ORDER BY order_id;
~~~

**Kết quả kỳ vọng:**

| order_id | line_count | total_units | item_amount (VND) |
| --- | ---: | ---: | ---: |
| O101 | 2 | 3 | 250.000 |
| O102 | 1 | 1 | 120.000 |
| O103 | 1 | 1 | 80.000 |

Sau `GROUP BY order_id`, quan hệ `order_id → item_amount` là **một giá trị mỗi đơn** trong CTE `item_totals`. Nếu có `quantity` hoặc `unit_price` NULL, SQL có thể bỏ qua giá trị NULL trong `SUM`; cần có kiểm tra dữ liệu và quy tắc xử lý trước khi coi tổng là đáng tin. `COUNT(*)` đếm số dòng đầu vào, không tự kiểm tra `item_id` có trùng hay không.

**Giới hạn nghiệp vụ:** `item_amount` ở đây là **tổng giá niêm yết tại thời điểm giao dịch theo dữ liệu giả định**, chưa trừ khuyến mại, thuế, phí, trả hàng hay điều chỉnh; không tự gọi là “doanh thu thuần”. Với hệ thống thật, cần quyết định cách xử lý dòng hàng bị hủy hoặc trả lại, và giá theo đơn hay giá trong danh mục hiện hành.

## 5. Bước 2 — Tổng hợp giao dịch thanh toán riêng

Trên bảng giao dịch, phải thống nhất trạng thái và loại nghiệp vụ: `capture` thành công là tiền đã thu; `refund` thành công là tiền đã hoàn; `failed` không phải tiền thu. Một đơn có thể có nhiều lần capture hoặc refund.

~~~sql
WITH payment_totals AS (
    SELECT
        order_id,
        SUM(
            CASE WHEN payment_status = 'succeeded'
                       AND payment_type = 'capture'
                 THEN amount ELSE 0 END
        ) AS captured_amount,
        SUM(
            CASE WHEN payment_status = 'succeeded'
                       AND payment_type = 'refund'
                 THEN amount ELSE 0 END
        ) AS refunded_amount,
        SUM(
            CASE WHEN payment_status = 'failed'
                 THEN 1 ELSE 0 END
        ) AS failed_attempts
    FROM payment_transactions
    GROUP BY order_id
)
SELECT
    order_id,
    captured_amount,
    refunded_amount,
    captured_amount - refunded_amount AS net_paid_amount,
    failed_attempts
FROM payment_totals
ORDER BY order_id;
~~~

**Kết quả kỳ vọng:**

| order_id | captured_amount | refunded_amount | net_paid_amount | failed_attempts |
| --- | ---: | ---: | ---: | ---: |
| O101 | 250.000 | 0 | 250.000 | 1 |
| O102 | 120.000 | 20.000 | 100.000 | 0 |

O103 không có hàng trong CTE thanh toán; xử lý bằng `LEFT JOIN` và `COALESCE` ở bước sau để vẫn giữ đơn này.

**Cẩn trọng với trạng thái giao dịch:** dữ liệu ví dụ giả định **mỗi dòng là một giao dịch riêng biệt**, không phải một bản ghi trạng thái cập nhật nhiều lần cho cùng giao dịch. Trong thực tế có thể có `authorized`, `captured`, `settled`, `refunded`, `chargeback`, retry hoặc hoàn tiền một phần. Nếu log lưu nhiều trạng thái của cùng `transaction_id`, phải chuẩn hóa về **một sự kiện kinh tế hợp lệ** trước khi tổng hợp để không đếm capture hai lần. Phí cổng thanh toán và số tiền thực nhận tài khoản ngân hàng cũng không nhất thiết bằng `net_paid_amount` trong ví dụ.

## 6. Bước 3 — Nối hai bảng đã tổng hợp về bảng đơn

Đây là mẫu SQL chính của bài. Hai CTE kết thúc ở **một dòng/đơn**, nên nối chúng vào `orders` không tạo tích chéo giữa dòng hàng và giao dịch.

~~~sql
WITH
item_totals AS (
    SELECT
        order_id,
        COUNT(*) AS line_count,
        SUM(quantity) AS total_units,
        SUM(quantity * unit_price) AS item_amount
    FROM order_items
    GROUP BY order_id
),
payment_totals AS (
    SELECT
        order_id,
        SUM(
            CASE WHEN payment_status = 'succeeded'
                       AND payment_type = 'capture'
                 THEN amount ELSE 0 END
        ) AS captured_amount,
        SUM(
            CASE WHEN payment_status = 'succeeded'
                       AND payment_type = 'refund'
                 THEN amount ELSE 0 END
        ) AS refunded_amount,
        SUM(
            CASE WHEN payment_status = 'failed'
                 THEN 1 ELSE 0 END
        ) AS failed_attempts
    FROM payment_transactions
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.order_date,
    o.order_status,
    o.currency,
    COALESCE(i.line_count, 0) AS line_count,
    COALESCE(i.total_units, 0) AS total_units,
    COALESCE(i.item_amount, 0) AS item_amount,
    COALESCE(p.captured_amount, 0) AS captured_amount,
    COALESCE(p.refunded_amount, 0) AS refunded_amount,
    COALESCE(p.captured_amount, 0)
        - COALESCE(p.refunded_amount, 0) AS net_paid_amount,
    COALESCE(p.failed_attempts, 0) AS failed_attempts
FROM orders AS o
LEFT JOIN item_totals AS i
       ON i.order_id = o.order_id
LEFT JOIN payment_totals AS p
       ON p.order_id = o.order_id
ORDER BY o.order_id;
~~~

**Kết quả đúng cho ví dụ:**

| order_id | order_status | line_count | total_units | item_amount | captured_amount | refunded_amount | net_paid_amount |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| O101 | completed | 2 | 3 | 250.000 | 250.000 | 0 | **250.000** |
| O102 | completed | 1 | 1 | 120.000 | 120.000 | 20.000 | **100.000** |
| O103 | cancelled | 1 | 1 | 80.000 | 0 | 0 | **0** |
| **Tổng 3 đơn** | — | **4** | **5** | **450.000** | **370.000** | **20.000** | **350.000** |

Tất cả giá trị tiền trong bảng đều tính bằng **VND**. Có đúng **3 hàng đầu ra**, mỗi đơn một hàng. Từ bảng này, người phân tích mới có thể tiếp tục tính KPI theo trạng thái, phân nhóm khách hàng hoặc ngày.

### Vì sao dùng `LEFT JOIN`?

`LEFT JOIN` giữ cả O103 dù chưa có giao dịch thanh toán. Nếu dùng `INNER JOIN` vào `payment_totals`, O103 biến mất; khi ấy tổng số đơn có thể bị đánh giá thiếu. Nhưng `COALESCE(p.captured_amount, 0)` chỉ đúng nghĩa **“không có giao dịch hợp lệ trong dữ liệu đầy đủ và đã đối soát”**. Nếu bảng thanh toán bị mất một lô, số 0 là biểu hiện thiếu dữ liệu và cần được gắn cờ thay vì mặc nhiên coi khách chưa thanh toán.

Một bẫy khác là đặt điều kiện `p.payment_status = 'succeeded'` trong mệnh đề `WHERE` của truy vấn `LEFT JOIN` trực tiếp; khi đó các đơn không có thanh toán có thể bị loại và `LEFT JOIN` bị biến thành lọc giống `INNER JOIN`. Hãy đặt logic trạng thái trong CTE thanh toán như ví dụ.

### Sơ đồ đúng grain

~~~text
orders                  1 dòng/order_id
  |
  +-- order_items       N dòng/order_id
  |       |
  |       +--> GROUP BY order_id --> item_totals    1 dòng/order_id
  |
  +-- payment_transactions    M dòng/order_id
          |
          +--> GROUP BY order_id --> payment_totals 1 dòng/order_id

orders
  LEFT JOIN item_totals    ON order_id
  LEFT JOIN payment_totals ON order_id
                    |
                    v
             order_level_fact
             1 dòng/order_id
~~~

**Quy tắc thiết kế:** trước mọi JOIN, ghi ra **grain đầu vào → grain kỳ vọng đầu ra** và kiểm tra xem khóa nối phía phải là duy nhất hay không.

## 7. Tổng hợp KPI kinh doanh sau khi có bảng mức đơn

Từ bảng một dòng/đơn, có thể tính các chỉ số cho tập đơn `completed`. Truy vấn hoàn chỉnh dưới đây lặp lại hai bước tổng hợp quan trọng và tiếp tục tạo CTE `order_level` trước khi nhóm theo ngày:

~~~sql
WITH
item_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS item_amount
    FROM order_items
    GROUP BY order_id
),
payment_totals AS (
    SELECT
        order_id,
        SUM(CASE WHEN payment_status = 'succeeded'
                      AND payment_type = 'capture'
                 THEN amount ELSE 0 END) AS captured_amount,
        SUM(CASE WHEN payment_status = 'succeeded'
                      AND payment_type = 'refund'
                 THEN amount ELSE 0 END) AS refunded_amount
    FROM payment_transactions
    GROUP BY order_id
),
order_level AS (
    SELECT
        o.order_id,
        o.order_date,
        o.order_status,
        COALESCE(i.item_amount, 0) AS item_amount,
        COALESCE(p.captured_amount, 0)
            - COALESCE(p.refunded_amount, 0) AS net_paid_amount
    FROM orders AS o
    LEFT JOIN item_totals AS i
           ON i.order_id = o.order_id
    LEFT JOIN payment_totals AS p
           ON p.order_id = o.order_id
)
SELECT
    order_date,
    SUM(CASE WHEN order_status = 'completed' THEN 1 ELSE 0 END)
        AS completed_orders,
    SUM(CASE WHEN order_status = 'completed' THEN item_amount ELSE 0 END)
        AS completed_item_amount,
    SUM(CASE WHEN order_status = 'completed' THEN net_paid_amount ELSE 0 END)
        AS net_paid_on_completed_orders
FROM order_level
GROUP BY order_date
ORDER BY order_date;
~~~

Ở đây `order_level` là CTE mức đơn **được định nghĩa ngay trong truy vấn**, không phải một bảng đã tồn tại. Điều kiện `completed` được áp dụng **sau khi** tổng hợp hai bảng con để không làm mất dữ liệu thanh toán cần đối soát của đơn bị hủy.

Dựa trên ví dụ, ngày **01/11/2026** có **2 đơn completed**, tổng giá trị hàng của hai đơn là **370.000 VND** và tiền thu ròng gắn với hai đơn là **350.000 VND**. Ngày **02/11/2026** có **0 đơn completed**; O103 vẫn tồn tại trong bảng mức đơn để kiểm toán.

**Phân biệt ba khái niệm kế toán:**

- `completed_item_amount` là tổng giá trị dòng hàng của các đơn có trạng thái completed **theo định nghĩa ví dụ**, chưa chắc là doanh thu kế toán.
- `net_paid_amount` là tiền thu thành công trừ tiền hoàn thành công **được gắn với đơn**, có thể khác giá trị hàng do hoàn tiền, giảm giá, phí, thời điểm hoặc sai lệch đối soát.
- Báo cáo **dòng tiền theo ngày thanh toán** phải nhóm theo `payment_event_at` của giao dịch; nhóm tiền theo `order_date` là phân tích **cohort đơn hàng**, không phản ánh thời điểm tiền thực chảy vào/ra.

Trong ví dụ, chênh 20.000 VND giữa 370.000 VND hàng của hai đơn completed và 350.000 VND thu ròng đến từ khoản **refund của O102**. Không tự gọi chênh lệch ấy là **công nợ còn phải thu** nếu chưa có định nghĩa khoản phải thu và trạng thái quyết toán.

## 8. Kiểm tra kết quả trước khi đưa vào dashboard hoặc Python/R

Một truy vấn SQL đúng hình thức chưa đủ. Hãy kiểm tra ở từng mức:

| Kiểm tra | Kỳ vọng | Phát hiện lỗi gì? |
| --- | --- | --- |
| `orders.order_id` duy nhất | Một dòng/đơn | Bảng cha bị trùng, phiên bản snapshot không đúng |
| `order_items.item_id` duy nhất | Một dòng/dòng hàng | Dòng hàng bị ghi nhiều lần ngoài quy tắc |
| `payment_transactions.transaction_id` duy nhất ở grain đã chọn | Mỗi sự kiện kinh tế được tính một lần | Retry hoặc trạng thái bị nhân bản |
| Khóa `order_id` của CTE item/payment duy nhất | Tối đa một dòng/order_id trong mỗi CTE | Tổng hợp sai grain |
| Số dòng kết quả mức đơn | Bằng số dòng `orders` nếu `order_id` duy nhất | JOIN còn nhân dòng hoặc lọc mất đơn |
| Tổng tiền hàng | Khớp tổng dòng hàng sau cùng chính sách lọc | Tiền bị cộng lặp, mất dòng hoặc sai công thức |
| Tiền thu và hoàn | Khớp tổng giao dịch succeeded hợp lệ sau đối soát | Đếm failed/authorization, refund sai dấu hoặc thiếu giao dịch |
| Khóa con không có cha | Được lượng hóa/giải thích | Dữ liệu orphan, thiếu đơn trong bảng cha |
| Dữ liệu NULL hoặc thiếu lô | Có quy tắc xử lý, gắn trạng thái chất lượng | Biến dữ liệu chưa biết thành số 0 |

### Kiểm tra bảng mức đơn có còn fan-out không?

Với giả định truy vấn phần 6 được vật hóa thành `order_level_fact` để kiểm tra, có thể dùng:

~~~sql
-- Kết quả kỳ vọng: không có dòng nào.
SELECT order_id, COUNT(*) AS row_count
FROM order_level_fact
GROUP BY order_id
HAVING COUNT(*) <> 1;
~~~

Kiểm tra số dòng tổng:

~~~sql
-- Kỳ vọng bằng nhau nếu cả hai nguồn là cùng một snapshot
-- và orders.order_id là duy nhất.
SELECT COUNT(*) AS order_rows FROM orders;

SELECT COUNT(*) AS fact_rows FROM order_level_fact;
~~~

Để đối soát tổng item, so cùng phạm vi và kỳ dữ liệu:

~~~sql
SELECT
    SUM(quantity * unit_price) AS raw_item_amount
FROM order_items;

SELECT
    SUM(item_amount) AS order_level_item_amount
FROM order_level_fact;
~~~

Hai kết quả này chỉ cần bằng nhau khi **toàn bộ `order_items` đều thuộc những order có trong `orders`**, giá trị đầu vào hợp lệ và không có lọc nghiệp vụ nào khác. Nếu có item orphan, cần ghi chênh lệch và truy nguyên; không âm thầm bỏ item đó rồi nói đã đối soát.

Kiểm tra orphan:

~~~sql
SELECT i.order_id, COUNT(*) AS orphan_item_rows
FROM order_items AS i
LEFT JOIN orders AS o ON o.order_id = i.order_id
WHERE o.order_id IS NULL
GROUP BY i.order_id;
~~~

Tương tự, làm riêng với `payment_transactions` vì một giao dịch có thể không nối được sang đơn do dữ liệu đến muộn hoặc khóa không nhất quán. Nếu `order_id` có thể null, cần tách lỗi null và lỗi không khớp ra hai nhóm.

### Kiểm tra sai lệch tiền

Trong ví dụ, số tiền hàng 250.000 VND của O101 bằng net paid của O101; O102 có net paid thấp hơn tiền hàng do refund. Không đặt kiểm tra cứng “`item_amount = net_paid_amount` cho **mọi đơn**” vì có đơn chưa thanh toán, hoàn tiền, thanh toán một phần, phí và thời điểm ghi nhận khác nhau.

Thay vào đó, định nghĩa **kỳ vọng theo trạng thái nghiệp vụ và cửa sổ dữ liệu** rồi phân loại chênh lệch: do refund/discount/fee, trạng thái chưa kết thúc, giao dịch đến muộn, hoặc lỗi ghép nguồn. Một sai lệch cần **giải thích được**, không nhất thiết phải bằng 0.

## 9. Những bẫy thường gặp và cách tránh

| Bẫy | Hệ quả | Cách tránh |
| --- | --- | --- |
| Nối hai bảng một-nhiều rồi `SUM` | Fan-out, tăng giả giá trị tiền | Tổng hợp từng bảng theo `order_id` trước |
| Dùng `SUM(DISTINCT amount)` để chữa fan-out | Hai giao dịch có cùng số tiền bị gộp sai | Chuẩn hóa khóa giao dịch, group đúng grain |
| Chỉ kiểm tra `COUNT(DISTINCT order_id)` | Số đơn có vẻ đúng, số tiền vẫn sai | Kiểm tra số dòng sau JOIN, totals và phân phối |
| `INNER JOIN` với bảng thanh toán | Đơn không có giao dịch biến mất | `LEFT JOIN` và kiểm tra trạng thái thiếu |
| `WHERE` lọc cột bảng con sau `LEFT JOIN` | Loại các đơn không có bản ghi con | Lọc/chuẩn hóa ở CTE, đặt filter đúng mục đích |
| Đếm giao dịch `failed` như tiền thu | Overstate tiền thu | Định nghĩa chính xác `type` và `status` |
| Không tách `refund` và `capture` | Tiền thu ròng sai hoặc mất thông tin hoàn | Tổng hợp hai loại riêng, rồi tính chênh |
| Dùng giá hiện tại từ bảng sản phẩm | Sai giá theo thời điểm đặt | Dùng giá snapshot ở dòng hàng, theo hợp đồng dữ liệu |
| Tính cả đơn `cancelled` như doanh thu | Chỉ số kinh doanh bị thổi phồng | Giữ dữ liệu để đối soát, lọc theo định nghĩa KPI ở lớp báo cáo |
| Gộp nhiều đồng tiền | Tổng không có nghĩa | Phân nhóm theo currency hoặc quy đổi theo tỷ giá/chính sách rõ |
| Gộp tiền theo ngày tạo đơn rồi gọi dòng tiền ngày đó | Sai thời điểm dòng tiền | Dùng timestamp giao dịch cho báo cáo cash flow |
| `COALESCE(NULL,0)` khi nguồn đang thiếu lô | Che mất lỗi dữ liệu | Có quality gate, độ mới và cờ nguồn thiếu |
| Join theo khóa không duy nhất sau backfill | Nhân dòng dù đã group một phía | Kiểm tra grain và khóa duy nhất ở cả bảng cha và các CTE |

**Về hiệu năng:** tổng hợp trước thường giảm số dòng cần JOIN, nhưng cần kiểm tra kế hoạch truy vấn thực tế, chỉ mục/phân vùng và giới hạn tài nguyên của hệ quản trị. Nếu đầu vào có nhiều tỷ dòng và nhiều loại report, có thể vật hóa bảng một dòng/đơn sau kiểm thử chất lượng; điều này không làm thay đổi nguyên tắc giữ đúng grain.

## 10. Chuyển kết quả SQL thành dữ liệu đáng dùng cho phân tích

Sau khi có `order_level_fact` tin cậy:

- **EDA với Python/R:** khảo sát phân phối `item_amount`, `net_paid_amount`, số dòng hàng/đơn, tỷ lệ đơn có refund hoặc nhiều lần capture; điều tra ngoại lệ và dữ liệu thiếu.
- **Phân khúc:** nhóm theo kênh, khách mới/cũ hoặc khu vực **sau khi** kiểm tra bảng dimension không tạo thêm fan-out. So sánh số đơn, giá trị trung bình và tỷ lệ hoàn theo cùng grain và mẫu số.
- **Kiểm định giả thuyết:** xác định đơn vị độc lập phù hợp; một khách có nhiều đơn thì các quan sát không nhất thiết độc lập. Dùng số tiền không bị nhân dòng trước khi so sánh nhóm.
- **A/B testing:** có thể cần nối exposure/assignment với đơn; nếu phân bổ theo người dùng, quy tắc tính outcome và đơn vị kiểm định phải được chốt trước. Tổng hợp payment vẫn cần theo đơn trước khi nối sang người dùng.
- **Dự báo:** xây chuỗi theo **ngày của đại lượng muốn dự báo** (ngày đơn, ngày capture hay ngày refund) với dữ liệu chốt và phiên bản định nghĩa rõ; tránh coi thiếu dữ liệu là số 0.
- **Khuyến nghị kinh doanh:** phân biệt **giá trị đơn**, **thu tiền**, **hoàn tiền** và **doanh thu được ghi nhận**. Mỗi kết luận nêu nguồn, khoảng thời gian, grain, hạn chế và độ tin cậy.

Khi kết quả bị lệch, hãy quay về **nguồn và các tầng tổng hợp**, kiểm tra số dòng và khóa theo từng JOIN, thay vì chỉ điều chỉnh biểu đồ hoặc thay đổi công thức KPI cuối cùng.

## 11. Bài tập tự thực hành

### Bài 1 — Nhận diện fan-out

Một đơn A có **3 dòng hàng** và **4 giao dịch thanh toán**; đơn B có **2 dòng hàng** và **0 giao dịch**. Khi nối `orders LEFT JOIN order_items LEFT JOIN payment_transactions`, mỗi đơn tạo bao nhiêu dòng trung gian? Giả sử không có bản ghi null ID hoặc điều kiện lọc khác.

### Bài 2 — Tính số tiền đúng

Dựa vào ba bảng ví dụ:

1. Tính `item_amount` và `net_paid_amount` của O101, O102, O103.
2. Tính tổng tiền hàng và thu ròng **trên cả ba đơn**.
3. Nếu chỉ tính đơn `completed`, tổng giá trị dòng hàng và thu ròng là bao nhiêu?
4. Giải thích tại sao số tiền hàng của O103 vẫn tồn tại trong bảng mức đơn dù đơn đã hủy.

### Bài 3 — Viết truy vấn

Giả sử có thêm ba đơn và người dùng yêu cầu “số đơn, giá trị hàng và tiền thu ròng theo `order_date` và `order_status`”. Viết SQL bằng các CTE `item_totals`, `payment_totals`, `order_level` rồi `GROUP BY` hai chiều. Nêu các phép kiểm tra cần làm để tránh cộng lặp.

### Bài 4 — Phản biện cách chữa nhanh

Một đồng nghiệp phát hiện `SUM(p.amount)` bị nhân đôi sau JOIN với `order_items`, nên đề xuất dùng `SUM(DISTINCT p.amount)`. Hãy giải thích tại sao giải pháp sai nếu có hai giao dịch capture hợp lệ, cùng 100.000 VND, cho cùng một đơn.

### Bài 5 — Kiểm tra chất lượng

Một đơn có `LEFT JOIN` sang thanh toán nhưng không tìm thấy giao dịch. Điều này luôn đồng nghĩa “đơn chưa thanh toán” không? Cần thêm những kiểm tra nào trước khi dùng số 0 trên báo cáo?

### Gợi ý tự đối chiếu

1. **Bài 1:** Đơn A có \(3\times4=12\) dòng. Đơn B có \(2\times1=2\) dòng do `LEFT JOIN` giữ mỗi dòng hàng và cho cột thanh toán NULL. Nếu sau đó nhóm theo đơn, số dòng đầu ra vẫn có thể đúng, nhưng tiền bị cộng lặp.
2. **Bài 2:** O101: hàng 250.000, thu ròng 250.000; O102: hàng 120.000, thu ròng 100.000; O103: hàng 80.000, thu ròng 0. Tổng cả ba: hàng **450.000**, thu ròng **350.000**. Chỉ completed: hàng **370.000**, thu ròng **350.000**. Dòng hàng ở đơn hủy hữu ích để đối soát và nghiên cứu hủy; không coi đó là doanh thu.
3. **Bài 3:** Tổng hợp từng bảng con về một dòng/order_id, LEFT JOIN vào đơn, rồi mới GROUP BY ngày và trạng thái. Kiểm tra số hàng, tính duy nhất của `order_id`, tổng item và tiền theo nguồn, cùng số đơn thiếu dữ liệu.
4. **Bài 4:** Hai capture 100.000 VND là **hai giao dịch khác nhau**, phải được cộng thành 200.000 VND; `SUM(DISTINCT amount)` có thể trả 100.000 VND. Cần group theo khóa/loại giao dịch hợp lệ trước khi nối.
5. **Bài 5:** **Không.** Có thể là chưa thu, thiếu sự kiện, nguồn đến muộn, sai khóa, dữ liệu bị lọc hoặc giao dịch chưa được đồng bộ. Kiểm tra freshness, đối soát nguồn thanh toán, khóa nối, quy tắc trạng thái và thời điểm chốt.

## Ghi nhớ

- **Đặt grain trước khi JOIN.** Bảng đơn một dòng/đơn, bảng dòng hàng và thanh toán đều là một-nhiều; nối trực tiếp hai bảng con tạo fan-out.
- **Tổng hợp độc lập rồi mới ghép:** `order_items GROUP BY order_id` và `payment_transactions GROUP BY order_id`, sau đó `LEFT JOIN` vào `orders`.
- **Phân biệt giá trị hàng với dòng tiền.** Capture thành công, refund thành công, thất bại và trạng thái đơn mang ý nghĩa khác nhau.
- **Đối soát kết quả ở từng tầng:** khóa duy nhất, số dòng, tổng tiền, dữ liệu thiếu, thời gian và phiên bản định nghĩa.
- **Bảo vệ suy luận kinh doanh:** một bảng mức đơn có thể tái lập là nền tảng cho dashboard, EDA, phân khúc, kiểm định, thử nghiệm và dự báo đáng tin.

Đích cuối cùng không phải chỉ làm cho SQL chạy, mà là tạo ra **một hàng đúng cho mỗi đơn, với từng đại lượng được tính đúng từ nguồn của nó**, để người ra quyết định biết mình đang nhìn số gì và có thể kiểm tra lại số đó.
