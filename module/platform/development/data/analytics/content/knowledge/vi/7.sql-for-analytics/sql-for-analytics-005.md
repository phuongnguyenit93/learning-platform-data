# Kiểm tra cardinality và tránh nhân bản chỉ số khi JOIN nhiều bảng

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **cardinality của quan hệ JOIN** (1:1, 1:N, N:1, N:M), phân biệt nó với **grain** (mỗi dòng đại diện cho đối tượng gì).
2. Dự đoán số dòng sau JOIN, phát hiện **fanout** (một dòng nguồn nở thành nhiều dòng) và giải thích tại sao chỉ số cấp cha bị cộng trùng.
3. Kiểm tra khóa duy nhất, khóa ngoại, dòng không ghép được và quan hệ nhiều–nhiều bằng truy vấn SQL.
4. Tính đúng số đơn, doanh thu, AOV, số dòng hàng và tổng thanh toán bằng cách chọn bảng đúng grain hoặc **tổng hợp từng phía trước JOIN**.
5. Lựa chọn **EXISTS**, **JOIN**, lọc theo thời gian, quy tắc phân bổ hay chuẩn hóa khóa theo đúng mục đích phân tích; đối soát kết quả trước khi dùng cho quyết định kinh doanh.

Trong module **DATA_ANALYTICS**, nhà phân tích chuyển câu hỏi kinh doanh thành kế hoạch phân tích, dùng Python hoặc R để khám phá, kiểm định giả thuyết, đánh giá thử nghiệm, phân khúc và dự báo rồi đưa ra khuyến nghị có căn cứ. SQL thường là bước chuẩn bị dữ liệu cho những hoạt động này. Một phép JOIN đúng cú pháp nhưng làm nhân đôi doanh thu sẽ kéo theo KPI, kiểm định và khuyến nghị sai. Trong phần **SQL cho phân tích**, việc kiểm tra cardinality phải là một phần của thiết kế truy vấn, không chỉ là bước sửa lỗi sau khi thấy kết quả bất thường.

## 1. Cardinality, grain và fanout: ba khái niệm liên quan

**Grain** là mức chi tiết của bảng: một dòng tương ứng với **một đơn hàng**, **một dòng hàng**, **một lần thanh toán** hay **một khách hàng tại một ngày**. Cardinality của quan hệ JOIN cho biết **một bản ghi bên trái có thể ghép với bao nhiêu bản ghi bên phải**, và ngược lại.

| Quan hệ | Ví dụ | Hệ quả về dòng kết quả |
| --- | --- | --- |
| **1:1** | Một đơn ↔ một bản ghi bổ sung duy nhất theo order_id. | Với khóa ghép hợp lệ, một đơn khớp tối đa một dòng đối tác. |
| **1:N** | Một đơn ↔ nhiều dòng hàng. | Một đơn có thể xuất hiện nhiều lần sau JOIN. |
| **N:1** | Nhiều đơn ↔ một khách hàng trong bảng khách có customer_id duy nhất. | JOIN thường giữ grain đơn hàng nếu mỗi đơn khớp tối đa một khách. |
| **N:M** | Nhiều đơn ↔ nhiều lần tương tác marketing theo một khóa chung thiếu điều kiện phân bổ. | Có thể sinh nhiều cặp ghép và nhân cả hai phía. |

**Fanout** xảy ra khi một dòng ở grain dự kiến được lặp thành nhiều dòng vì có nhiều kết quả khớp. Ví dụ, một order_id khớp hai dòng hàng thì cột **order_total** của đơn sẽ xuất hiện hai lần trong bảng đã JOIN.

Một quan hệ là 1:N hay N:M **phụ thuộc khóa và bộ lọc cụ thể**, không chỉ tên bảng. Bảng giá có thể có một dòng trên mỗi product_id ở trạng thái hiện tại nhưng nhiều dòng trên mỗi product_id nếu lưu lịch sử thay đổi giá. JOIN bằng product_id mà quên khoảng hiệu lực thời gian có thể biến quan hệ mong đợi N:1 thành N:M.

**Câu hỏi bắt buộc trước khi JOIN:** “Kết quả cuối cần một dòng cho mỗi đối tượng nào, và mỗi khóa phía bên kia được phép khớp bao nhiêu dòng?”

## 2. Ví dụ xuyên suốt: đơn hàng, dòng hàng và thanh toán

Xét ba bảng **giả định để học tập**. Mọi khoản tiền là VND, đã cùng định nghĩa nghiệp vụ và cùng kỳ báo cáo; ba đơn đều thanh toán thành công. Giả định giá trị đơn bằng tổng các dòng hàng và tổng các khoản thanh toán đã thu, không có thuế, giảm giá, phí vận chuyển hoặc hoàn tiền ngoài bảng.

**orders — grain: một dòng cho mỗi đơn hàng; khóa order_id**

| order_id | customer_id | order_date | order_total_vnd |
| --- | --- | --- | ---: |
| O101 | C01 | 2026-11-01 | 150.000 |
| O102 | C02 | 2026-11-01 | 90.000 |
| O103 | C01 | 2026-11-02 | 90.000 |

**order_items — grain: một dòng hàng của một đơn; khóa (order_id, line_no)**

| order_id | line_no | sku | quantity | line_amount_vnd |
| --- | ---: | --- | ---: | ---: |
| O101 | 1 | A | 1 | 100.000 |
| O101 | 2 | B | 1 | 50.000 |
| O102 | 1 | C | 3 | 90.000 |
| O103 | 1 | D | 2 | 90.000 |

**payments — grain: một khoản thu; khóa payment_id**

| payment_id | order_id | amount_vnd | payment_status |
| --- | --- | ---: | --- |
| P01 | O101 | 100.000 | captured |
| P02 | O101 | 50.000 | captured |
| P03 | O102 | 90.000 | captured |
| P04 | O103 | 90.000 | captured |

Kết quả đúng từ những bảng trên:

- **3 đơn hàng**, **2 khách có đơn** (C01 và C02), **4 dòng hàng**, **7 sản phẩm theo số lượng**.
- Tổng giá trị đơn: **150.000 + 90.000 + 90.000 = 330.000 VND**.
- Tổng các dòng hàng: **100.000 + 50.000 + 90.000 + 90.000 = 330.000 VND**.
- Tổng các khoản thanh toán captured: **100.000 + 50.000 + 90.000 + 90.000 = 330.000 VND**.
- **AOV** (giá trị đơn trung bình): **330.000 / 3 = 110.000 VND/đơn**.

Các tổng bằng nhau vì **giả định cụ thể của ví dụ**, không phải quy tắc rằng tổng đơn, tổng dòng hàng và tổng giao dịch luôn bằng nhau trong mọi hệ thống.

### 2.1. JOIN một bảng con: doanh thu cấp đơn bị lặp

~~~sql
-- PostgreSQL; cả ba đơn trong ví dụ đã hợp lệ.
SELECT
    COUNT(*) AS joined_rows,
    SUM(o.order_total_vnd) AS wrong_revenue_vnd
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.order_id;
~~~

Vì O101 có hai dòng hàng, kết quả JOIN có **4 dòng**. Giá trị đơn O101 được lặp hai lần:

\[
\text{SUM(o.order\_total\_vnd)}
=150.000+150.000+90.000+90.000
=480.000\ \text{VND}.
\]

**480.000 VND là sai**, cao hơn tổng đúng 330.000 VND **150.000 VND**, tương ứng **45,45%** so với tổng đúng. Câu lệnh vẫn chạy thành công: hệ quản trị cơ sở dữ liệu không thể biết rằng ta muốn cộng tiền **một lần trên mỗi đơn**.

Trong JOIN này, nếu cộng **i.line_amount_vnd** thì tổng vẫn là 330.000 VND, vì **mỗi dòng hàng xuất hiện đúng một lần**. Một bảng JOIN có thể cho phép tính đúng **chỉ số ở grain dòng hàng** nhưng tính sai **chỉ số ở grain đơn**.

### 2.2. JOIN hai bảng con: fanout nhân nhau

Xét yêu cầu “mỗi đơn có bao nhiêu dòng hàng và thanh toán bao nhiêu lần?”. Người viết có thể nối cả ba bảng:

~~~sql
SELECT
    o.order_id,
    i.line_no,
    p.payment_id,
    o.order_total_vnd,
    i.line_amount_vnd,
    p.amount_vnd
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.order_id
JOIN payments AS p ON p.order_id = o.order_id
ORDER BY o.order_id, i.line_no, p.payment_id;
~~~

Kết quả từ bộ dữ liệu minh họa:

| order_id | line_no | payment_id | order_total_vnd | line_amount_vnd | amount_vnd |
| --- | ---: | --- | ---: | ---: | ---: |
| O101 | 1 | P01 | 150.000 | 100.000 | 100.000 |
| O101 | 1 | P02 | 150.000 | 100.000 | 50.000 |
| O101 | 2 | P01 | 150.000 | 50.000 | 100.000 |
| O101 | 2 | P02 | 150.000 | 50.000 | 50.000 |
| O102 | 1 | P03 | 90.000 | 90.000 | 90.000 |
| O103 | 1 | P04 | 90.000 | 90.000 | 90.000 |

O101 có **2 dòng hàng × 2 thanh toán = 4 cặp**. O102 và O103 mỗi đơn có 1 × 1 = 1 cặp. Tổng JOIN có **6 dòng**, dù ban đầu chỉ có **3 đơn**.

| Phép tính trên kết quả JOIN ba bảng | Kết quả | Giá trị đúng | Vì sao sai? |
| --- | ---: | ---: | --- |
| COUNT(*) | 6 | 3 đơn | Đếm cặp (dòng hàng, khoản thu), không đếm đơn. |
| SUM(o.order_total_vnd) | **780.000** | **330.000** | O101 bị cộng bốn lần. |
| SUM(i.line_amount_vnd) | **480.000** | **330.000** | Mỗi dòng hàng O101 bị lặp theo số khoản thu. |
| SUM(p.amount_vnd) | **480.000** | **330.000** | Mỗi khoản thu O101 bị lặp theo số dòng hàng. |
| AVG(o.order_total_vnd) | **130.000** | **110.000** | Trung bình của sáu dòng sau JOIN thay vì ba đơn. |

**Kiểm tra số học:** tổng đơn trên bảng JOIN là \(4\times150.000+90.000+90.000=780.000\). Tổng dòng hàng sau JOIN là \(2\times(100.000+50.000)+90.000+90.000=480.000\); tổng thanh toán tương tự. Trung bình JOIN là \(780.000/6=130.000\).

Các dòng JOIN không cho biết khoản P01 thực sự thanh toán cho dòng hàng 1 hay dòng hàng 2. Phép ghép chỉ nói chúng thuộc **cùng đơn**, không thiết lập quan hệ phân bổ thanh toán tới từng SKU.

## 3. Công thức dự đoán số dòng sau JOIN

Giả sử bảng cha P có **một dòng trên mỗi khóa cha**. Với khóa cha \(k\), bảng A có \(a_k\) dòng khớp và bảng B có \(b_k\) dòng khớp.

- Khi **INNER JOIN** cả A và B với P bằng khóa cha và không có điều kiện phân biệt thêm, số dòng của cha \(k\) là \(a_k b_k\).
- Khi **LEFT JOIN** lần lượt A rồi B theo khóa cha, số dòng của cha \(k\) là \(\max(1,a_k)\max(1,b_k)\). Phần tử không có đối tác có thể trở thành một **dòng giữ chỗ với cột con null**.
- Nếu chỉ JOIN P với A theo INNER JOIN, số dòng từ cha \(k\) là \(a_k\); nếu theo LEFT JOIN, là \(\max(1,a_k)\).

Trong ví dụ, với O101 có \(a=2,b=2\); O102 và O103 có \(a=b=1\). INNER JOIN ba bảng cho \(4+1+1=6\) dòng. Công thức là dự đoán từ **cardinality**, không bảo đảm dữ liệu đúng; nếu khóa bảng cha vốn đã trùng, số bản ghi còn có thể lớn hơn.

### Những gì phải xác nhận trước khi áp dụng công thức

1. **Khóa nối** có thực sự mô tả cùng đối tượng không? Nối order_id với payment_id chắc chắn không phải một quan hệ đúng chỉ vì hai cột cùng kiểu văn bản.
2. **Bảng cha có duy nhất không?** Nếu orders có hai bản ghi O101, mọi bản ghi con của O101 sẽ khớp hai lần.
3. **Điều kiện bổ sung** có làm giảm số cặp hay không? Ví dụ chỉ lấy thanh toán captured hoặc chỉ lấy phiên bản sản phẩm có hiệu lực.
4. **Khóa null** có cách xử lý gì? Với phép bằng thông thường trong SQL, NULL không khớp NULL.
5. **JOIN theo thời gian/phiên bản** có thể khiến một bản ghi khớp nhiều dòng khi khoảng hiệu lực bị chồng lấn.

## 4. Kiểm tra cardinality bằng SQL trước khi tính KPI

Cardinality phải được kiểm tra trên **dữ liệu và điều kiện JOIN thực tế**. Nhãn quan hệ trong tài liệu thiết kế là điểm khởi đầu, còn dữ liệu có thể chứa trùng khóa, bản ghi lịch sử hoặc lỗi ánh xạ.

### 4.1. Kiểm tra khóa của mỗi bảng

~~~sql
-- Khóa cấp đơn không được null hoặc trùng trong orders.
SELECT order_id, COUNT(*) AS rows_per_key
FROM orders
GROUP BY order_id
HAVING order_id IS NULL OR COUNT(*) > 1;

-- Khóa dòng hàng là tổ hợp (order_id, line_no).
SELECT order_id, line_no, COUNT(*) AS rows_per_key
FROM order_items
GROUP BY order_id, line_no
HAVING order_id IS NULL
    OR line_no IS NULL
    OR COUNT(*) > 1;

-- Ở bộ dữ liệu mẫu, payment_id được quy định duy nhất toàn nguồn.
SELECT payment_id, COUNT(*) AS rows_per_key
FROM payments
GROUP BY payment_id
HAVING payment_id IS NULL OR COUNT(*) > 1;
~~~

Các truy vấn **không trả dòng nào** nếu khóa đạt quy tắc của ví dụ. Nếu bảng payments chỉ quy định payment_id duy nhất **trong mỗi đơn**, khóa phải là (order_id, payment_id), không được tự áp dụng một quy tắc khác.

### 4.2. Đếm số bản ghi con theo khóa cha

~~~sql
WITH item_counts AS (
    SELECT order_id, COUNT(*) AS item_rows
    FROM order_items
    GROUP BY order_id
),
payment_counts AS (
    SELECT order_id, COUNT(*) AS payment_rows
    FROM payments
    GROUP BY order_id
)
SELECT
    o.order_id,
    COALESCE(i.item_rows, 0) AS item_rows,
    COALESCE(p.payment_rows, 0) AS payment_rows,
    GREATEST(COALESCE(i.item_rows, 0), 1)
      * GREATEST(COALESCE(p.payment_rows, 0), 1)
      AS predicted_left_join_rows
FROM orders AS o
LEFT JOIN item_counts AS i ON i.order_id = o.order_id
LEFT JOIN payment_counts AS p ON p.order_id = o.order_id
ORDER BY o.order_id;
~~~

Với dữ liệu mẫu, kết quả dự đoán lần lượt là **O101: 4**, **O102: 1**, **O103: 1** dòng nếu LEFT JOIN cả hai bảng con. Công thức dùng **GREATEST(...,1)** bởi LEFT JOIN giữ một dòng cha khi không có đối tác, chứ không có nghĩa tồn tại một item hay payment thật.

### 4.3. Đếm số dòng sau JOIN theo từng cha

~~~sql
SELECT
    o.order_id,
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT i.line_no) AS distinct_item_lines,
    COUNT(DISTINCT p.payment_id) AS distinct_payments
FROM orders AS o
LEFT JOIN order_items AS i ON i.order_id = o.order_id
LEFT JOIN payments AS p ON p.order_id = o.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
~~~

Trong dữ liệu minh họa, **joined_rows** tương ứng 4, 1, 1. **COUNT(*)** cũng đếm dòng giữ chỗ khi một hoặc cả hai mảng con rỗng; để đếm phần tử thật phải dùng cột khóa con không null. Với hệ thống mà **line_no không duy nhất trong phạm vi đơn** hoặc payment_id không duy nhất toàn nguồn, cần kiểm tra/đổi khóa trước khi áp dụng COUNT DISTINCT.

### 4.4. Kiểm tra khóa ngoại và đối tượng không ghép được

~~~sql
-- Dòng hàng không tìm được đơn cha.
SELECT i.order_id, i.line_no
FROM order_items AS i
LEFT JOIN orders AS o ON o.order_id = i.order_id
WHERE o.order_id IS NULL;

-- Đơn không có dòng hàng (có thể hợp lệ hoặc cần điều tra).
SELECT o.order_id
FROM orders AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM order_items AS i
    WHERE i.order_id = o.order_id
);
~~~

Không ghép được có thể do dữ liệu thiếu, bộ lọc kỳ báo cáo khác nhau, một giao dịch đến muộn hoặc một đối tượng được phép không có con. **Không tự coi mọi dòng không khớp là sai** nếu quy trình nghiệp vụ cho phép đơn chưa có dòng hàng ở một trạng thái nhất định.

## 5. Các cách JOIN an toàn theo câu hỏi kinh doanh

### 5.1. Tính KPI cấp đơn: bắt đầu từ bảng có một dòng cho mỗi đơn

Muốn tính số đơn, doanh thu hoặc AOV, không cần JOIN bảng con nếu KPI đã có đầy đủ ở bảng orders:

~~~sql
SELECT
    COUNT(*) AS order_count,
    SUM(order_total_vnd) AS revenue_vnd,
    ROUND(
        SUM(order_total_vnd)::numeric / NULLIF(COUNT(*), 0), 2
    ) AS aov_vnd
FROM orders;
~~~

Kết quả mẫu: **3 đơn**, **330.000 VND**, **AOV 110.000 VND/đơn**. Việc dùng bảng đúng grain tránh nhân bản từ đầu và thường giúp truy vấn dễ giải thích hơn.

Muốn tính **doanh thu theo SKU** thì bảng order_items phù hợp hơn. Có thể JOIN vào orders để lọc **trạng thái hoặc kỳ của đơn**, miễn là orders **duy nhất theo order_id**; lúc đó mỗi dòng hàng chỉ khớp tối đa một đơn:

~~~sql
SELECT
    i.sku,
    SUM(i.quantity) AS units_sold,
    SUM(i.line_amount_vnd) AS revenue_by_sku_vnd
FROM order_items AS i
JOIN orders AS o ON o.order_id = i.order_id
-- Trong dữ liệu thực, thêm điều kiện trạng thái/kỳ phù hợp trên o.
GROUP BY i.sku;
~~~

Không được thay SUM(i.line_amount_vnd) bằng SUM(o.order_total_vnd) ở câu truy vấn theo SKU: một đơn có nhiều SKU, và tổng đơn sẽ được phân bổ sai hoặc nhân bản.

### 5.2. Cần cả dữ liệu đơn và chỉ số con: tổng hợp từng phía trước JOIN

Nếu muốn mỗi đơn có **số dòng hàng, tổng tiền dòng hàng, số khoản thu và tổng tiền đã thu**, hãy đưa từng bảng con về **một dòng trên mỗi order_id** trước khi ghép:

~~~sql
WITH item_by_order AS (
    SELECT
        order_id,
        COUNT(*) AS item_line_count,
        SUM(quantity) AS units,
        SUM(line_amount_vnd) AS item_total_vnd
    FROM order_items
    GROUP BY order_id
),
payment_by_order AS (
    SELECT
        order_id,
        COUNT(*) AS captured_payment_count,
        SUM(amount_vnd) AS captured_amount_vnd
    FROM payments
    WHERE payment_status = 'captured'
    GROUP BY order_id
),
order_features AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.order_date,
        o.order_total_vnd,
        COALESCE(i.item_line_count, 0) AS item_line_count,
        COALESCE(i.units, 0) AS units,
        COALESCE(i.item_total_vnd, 0) AS item_total_vnd,
        COALESCE(p.captured_payment_count, 0) AS captured_payment_count,
        COALESCE(p.captured_amount_vnd, 0) AS captured_amount_vnd
    FROM orders AS o
    LEFT JOIN item_by_order AS i ON i.order_id = o.order_id
    LEFT JOIN payment_by_order AS p ON p.order_id = o.order_id
)
SELECT
    COUNT(*) AS orders,
    SUM(order_total_vnd) AS revenue_vnd,
    SUM(item_line_count) AS item_lines,
    SUM(units) AS units_sold,
    SUM(captured_payment_count) AS payments,
    SUM(captured_amount_vnd) AS captured_vnd
FROM order_features;
~~~

Với ví dụ, kết quả là **3 đơn**, **330.000 VND**, **4 dòng hàng**, **7 đơn vị sản phẩm**, **4 khoản thu**, **330.000 VND thu được**. Mỗi bảng con sau GROUP BY có **tối đa một dòng trên mỗi order_id**, nên LEFT JOIN giữ **một dòng trên mỗi đơn** nếu orders có khóa duy nhất.

**Điều kiện quan trọng:** Chỉ COALESCE số tiền con null về 0 khi hợp đồng nguồn và tình trạng nạp dữ liệu cho phép diễn giải **không có dòng con = số tiền bằng 0**. Nếu bảng payments đang đến trễ hoặc chưa phân trang hết, null có thể là **chưa biết**, không nên tự biến thành đã thu 0 VND. Có thể giữ riêng cờ **has_payment_data** hoặc trạng thái đầy đủ nguồn.

Trong nghiệp vụ thực, tổng tiền đơn, tổng dòng hàng và tiền thực thu có thể khác hợp lệ do thuế, phí, giảm giá, hoàn tiền, nhiều kỳ thanh toán hoặc giao dịch không thành công. Việc đối soát phải dùng **cùng định nghĩa**, không ép ba tổng bằng nhau trong mọi trường hợp.

### 5.3. Chỉ cần biết có ít nhất một bản ghi liên quan: dùng EXISTS

Câu hỏi “Có bao nhiêu đơn **có ít nhất một khoản thu captured**?” không yêu cầu mang toàn bộ các dòng payments sang:

~~~sql
SELECT COUNT(*) AS paid_orders
FROM orders AS o
WHERE EXISTS (
    SELECT 1
    FROM payments AS p
    WHERE p.order_id = o.order_id
      AND p.payment_status = 'captured'
);
~~~

Trong ví dụ: **3 đơn**. **EXISTS** kiểm tra sự tồn tại một cách logic, nên một đơn có hai khoản thu chỉ được tính một lần nếu bảng orders đã duy nhất. Có thể dùng **NOT EXISTS** để tìm đơn không có bất kỳ khoản thu captured nào.

Nếu viết JOIN thẳng tới payments rồi COUNT(*), kết quả là **4** khoản thu, không phải 3 đơn có khoản thu. Đây là hai KPI khác nhau, không phải chỉ là hai cách viết SQL.

### 5.4. Nếu cần phân bổ chỉ số cấp đơn cho nhiều nhóm

Giả sử một đơn được gắn **nhiều lần chạm quảng cáo**. Câu hỏi “Doanh thu theo kênh” không có một câu trả lời duy nhất nếu cùng đơn thuộc nhiều kênh. Trước JOIN và GROUP BY, doanh nghiệp phải chọn **quy tắc gán**:

- **Last-touch:** chỉ gán một kênh cuối cùng theo cửa sổ và tiêu chí đã chốt.
- **First-touch:** chỉ gán kênh đầu tiên theo quy tắc tương ứng.
- **Phân bổ tỷ trọng:** mỗi đơn được chia thành các trọng số \(w_{o,c}\), đảm bảo tổng trọng số của các kênh được gán bằng 1 đối với mỗi đơn thuộc phạm vi phân bổ.
- **Đếm đơn có tiếp xúc từng kênh:** một đơn có thể góp vào nhiều kênh; tổng số đơn theo kênh **không nên** được hiểu là tổng đơn duy nhất.

Nếu đã có bảng attribution ở grain **một đơn × kênh** và tổng trọng số mỗi đơn bằng 1, doanh thu quy cho từng kênh có thể tính:

~~~sql
-- attribution(order_id, channel, weight) phải được xác minh
-- không trùng cặp (order_id, channel), weight >= 0,
-- và SUM(weight) = 1 trên từng order_id thuộc phạm vi.
SELECT
    a.channel,
    SUM(o.order_total_vnd * a.weight) AS allocated_revenue_vnd
FROM orders AS o
JOIN attribution AS a ON a.order_id = o.order_id
GROUP BY a.channel;
~~~

Trong ví dụ này, attribution chỉ là **schema minh họa cách xử lý many-to-many**, không có trong ba bảng dữ liệu mẫu. Không tự tạo trọng số bằng số dòng marketing nếu mô hình phân bổ chưa được xác định.

## 6. Vì sao COUNT(DISTINCT) và SUM(DISTINCT) không giải quyết mọi vấn đề?

Trong JOIN ở mục 2, **COUNT(DISTINCT o.order_id) = 3** có thể khôi phục **số đơn duy nhất** nếu order_id là khóa đúng. Nhưng phép đếm này **không sửa** số tiền ở cột order_total đang bị lặp.

Đặc biệt, cách viết sau **sai về nguyên tắc**:

~~~sql
SELECT SUM(DISTINCT o.order_total_vnd) AS wrong_revenue_vnd
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.order_id
JOIN payments AS p ON p.order_id = o.order_id;
~~~

Trong dữ liệu ví dụ, O102 và O103 đều có giá trị **90.000 VND**. **SUM(DISTINCT order_total_vnd)** chỉ cộng **150.000 + 90.000 = 240.000 VND**, bỏ mất một đơn hợp lệ. DISTINCT ở đây khử trùng **giá trị tiền**, không khử trùng **đơn hàng**.

Một truy vấn có thể tạo ra một số kết quả đúng **tình cờ** với DISTINCT nhưng sẽ sai khi dữ liệu thay đổi. Đừng chọn cách sửa dựa trên việc “con số lần này có vẻ hợp lý”.

Muốn tính doanh thu cấp đơn đúng, hãy truy vấn trực tiếp bảng một dòng/đơn hoặc dựng tập **một dòng trên mỗi order_id theo quy tắc nghiệp vụ** rồi SUM. Muốn phân tích theo SKU hay giao dịch thanh toán, giữ nguyên **grain tương ứng** thay vì cố dùng một bảng JOIN phẳng cho mọi câu hỏi.

## 7. Các lỗi JOIN khác ảnh hưởng tới cardinality và KPI

### 7.1. LEFT JOIN bị biến thành INNER JOIN do điều kiện WHERE

Ví dụ cần **giữ mọi đơn**, kể cả đơn chưa có khoản thu captured:

~~~sql
-- Cách này làm mất đơn không có khoản thu captured:
SELECT o.order_id, p.payment_id
FROM orders AS o
LEFT JOIN payments AS p ON p.order_id = o.order_id
WHERE p.payment_status = 'captured';

-- Giữ tất cả đơn; chỉ nối các khoản thu captured:
SELECT o.order_id, p.payment_id
FROM orders AS o
LEFT JOIN payments AS p
    ON p.order_id = o.order_id
   AND p.payment_status = 'captured';
~~~

Trong truy vấn đầu, điều kiện **WHERE p.payment_status = 'captured'** loại dòng có p null, nên không còn bảo toàn tập đơn bên trái. Truy vấn thứ hai giữ đơn không khớp dưới dạng một dòng với payment_id null. **COUNT(*)** sau LEFT JOIN vẫn có thể đếm dòng giữ chỗ; hãy sử dụng đúng khóa con khi đếm khoản thu.

### 7.2. Khóa không đầy đủ

Giả sử bảng order_items có khóa **(tenant_id, order_id, line_no)** do mỗi khách hàng tổ chức có thể sử dụng lại order_id. Nếu JOIN chỉ theo **order_id**, dữ liệu của các tenant khác nhau có thể ghép chéo.

~~~sql
-- Khi order_id chỉ duy nhất trong từng tenant:
SELECT o.tenant_id, o.order_id, i.line_no
FROM orders AS o
JOIN order_items AS i
    ON i.tenant_id = o.tenant_id
   AND i.order_id = o.order_id;
~~~

Đừng suy đoán tính duy nhất chỉ vì cột được đặt tên id. Phải xem khóa nghiệp vụ và phạm vi duy nhất của mỗi hệ thống, đặc biệt khi nối dữ liệu từ nhiều ứng dụng, quốc gia hoặc tenant.

### 7.3. Dimension có lịch sử thay đổi và khoảng thời gian chồng lấn

Ví dụ bảng phân khúc khách hàng lưu nhiều phiên bản với các khoảng **[valid_from, valid_to)**. JOIN theo customer_id đơn thuần có thể ghép một đơn với **tất cả phiên bản lịch sử**, làm nhân đôi doanh thu:

~~~sql
-- Giả định valid_to có thể NULL cho phiên bản hiện hành.
SELECT
    o.order_id,
    s.segment
FROM orders AS o
LEFT JOIN customer_segment_history AS s
    ON s.customer_id = o.customer_id
   AND o.order_time >= s.valid_from
   AND (
       o.order_time < s.valid_to OR s.valid_to IS NULL
   );
~~~

Câu SQL này là **mẫu cho một schema lịch sử**, không chạy trên bảng orders ví dụ vốn chỉ có order_date. Điều kiện thời gian giúp chọn phiên bản hiệu lực, nhưng còn cần xác minh **không có hai khoảng hiệu lực chồng lấn cho cùng khách**. Nếu lịch sử sai, một đơn vẫn có thể khớp nhiều phân khúc tại cùng thời điểm.

### 7.4. JOIN làm sai quần thể phân tích hoặc thử nghiệm

Nếu thử nghiệm A/B ngẫu nhiên hóa theo **người dùng**, còn kết quả JOIN về **dòng hàng**, một người mua nhiều dòng có thể xuất hiện nhiều lần. Xem mỗi dòng là quan sát độc lập có thể làm sai trọng số nhóm và ước lượng sai số chuẩn. Đối với conversion theo người dùng, cần đưa kết quả về **một dòng trên mỗi người được phân nhóm**, với cửa sổ theo dõi rõ ràng. Phân tích theo đơn hoặc theo dòng hàng là những câu hỏi khác và có thể cần cách xử lý cụm dữ liệu phù hợp.

### 7.5. Chỉ so sánh COUNT(*) trước và sau JOIN là chưa đủ

Số dòng bằng nhau **không bảo đảm** dữ liệu đúng. Ví dụ một đơn mất do INNER JOIN không ghép được, trong khi đơn khác bị nhân đôi do quan hệ 1:N; tổng số dòng có thể bằng số ban đầu một cách tình cờ. Hãy kiểm tra **tập khóa**, số lần xuất hiện từng khóa, dòng không khớp và tổng giá trị ở **đúng grain**.

## 8. Quy trình kiểm tra JOIN trong phân tích thực tế

Một cách làm có thể tái sử dụng:

1. **Viết câu hỏi và KPI:** số đơn, số khách, doanh thu, tiền thu thực tế hay số dòng hàng? Xác định kỳ, trạng thái, nguồn và mẫu số.
2. **Nêu grain của từng đầu vào:** một dòng/đơn, một dòng/dòng hàng, một dòng/thanh toán, một dòng/phiên bản lịch sử.
3. **Khẳng định khóa và quan hệ dự kiến:** khóa nào duy nhất, khóa ghép nào đủ thành phần, quan hệ dự kiến 1:1, 1:N hay N:M?
4. **Kiểm tra dữ liệu trước JOIN:** null/trùng khóa, số con theo cha, đối tượng không có đối tác, thời điểm hiệu lực, dữ liệu đến muộn.
5. **Chọn thao tác phù hợp:** không JOIN nếu không cần; dùng EXISTS cho câu hỏi tồn tại; GROUP BY ở grain cha trước JOIN; hoặc định nghĩa quy tắc phân bổ khi cần nhiều nhóm.
6. **Kiểm tra sau JOIN:** số dòng theo từng khóa, số khóa duy nhất, số dòng mất/nhân, tổng ở grain mục tiêu và đối soát nguồn.
7. **Tài liệu hóa kết quả:** ghi quy tắc tính, khóa, cửa sổ dữ liệu và các trường hợp ngoại lệ trước khi công bố KPI.

Với bảng kết quả dự kiến **một dòng trên mỗi order_id**, có thể kiểm tra trực tiếp:

~~~sql
-- Thay order_features bằng tên CTE/bảng cuối của bạn.
SELECT
    order_id,
    COUNT(*) AS rows_per_order
FROM order_features
GROUP BY order_id
HAVING order_id IS NULL OR COUNT(*) <> 1;
~~~

Truy vấn **không trả dòng nào** nếu mỗi khóa hiện diện tối đa một lần. Tuy nhiên, kiểm tra này **chưa phát hiện đơn gốc bị mất**; cần đối soát tập order_id với bảng nguồn để bảo đảm đủ coverage.

### Đối soát số khóa và tiền ở đúng grain

Nếu muốn đối soát trực tiếp hai tập đơn có cùng định nghĩa:

~~~sql
WITH source_totals AS (
    SELECT
        COUNT(*) AS orders,
        SUM(order_total_vnd) AS revenue_vnd
    FROM orders
),
result_totals AS (
    -- order_features: một dòng / order_id đã kiểm chứng.
    SELECT
        COUNT(*) AS orders,
        SUM(order_total_vnd) AS revenue_vnd
    FROM order_features
)
SELECT
    s.orders AS source_orders,
    r.orders AS result_orders,
    s.revenue_vnd AS source_revenue_vnd,
    r.revenue_vnd AS result_revenue_vnd
FROM source_totals AS s
CROSS JOIN result_totals AS r;
~~~

Hai tổng bằng nhau là **điều kiện đối soát hữu ích**, chưa đủ chứng minh mọi đơn có mặt và đúng tiền; một đơn thiếu có thể bị bù bằng một đơn thừa. Khi yêu cầu chính xác cao, cần đối soát **theo order_id** và các trường hợp sai lệch, cùng với tổng số.

## 9. Bài tập thực hành

### Bài A — Tính và chẩn đoán fanout

Sử dụng ba bảng **orders, order_items, payments** ở mục 2:

1. Mỗi bảng có grain và khóa gì? Quan hệ orders–order_items và orders–payments là 1:1, 1:N hay N:M?
2. Bao nhiêu dòng được trả về khi INNER JOIN cả ba bảng chỉ theo order_id? O101 xuất hiện bao nhiêu lần?
3. Tính SUM(order_total_vnd), SUM(line_amount_vnd), SUM(amount_vnd) trên kết quả JOIN và so sánh với giá trị đúng.
4. Vì sao **COUNT(DISTINCT order_id)** có thể cho số đơn đúng nhưng **SUM(DISTINCT order_total_vnd)** lại sai trong chính ví dụ này?
5. Viết phương án cho bảng kết quả cuối có đúng **một dòng trên một đơn** với số dòng hàng và tổng tiền đã thu.

### Bài B — Đơn không có dòng hàng

Một nguồn khác có hai đơn O201 và O202. O201 có **2 dòng hàng và 3 khoản thu**; O202 có **0 dòng hàng và 1 khoản thu**. Mỗi đơn chỉ xuất hiện một lần trong bảng cha.

1. INNER JOIN ba bảng theo order_id trả bao nhiêu dòng? Đơn nào biến mất?
2. LEFT JOIN cả hai bảng con từ bảng đơn trả bao nhiêu dòng?
3. Dòng O202 trong LEFT JOIN có các cột item null có phải một dòng hàng thật không? Đếm số item như thế nào?
4. Nếu cần biết **số đơn có ít nhất một khoản thu**, dùng JOIN rồi COUNT(*) hay EXISTS sẽ phù hợp hơn?

### Bài C — Quy tắc gán doanh thu theo kênh

Giả sử đơn O301 trị giá **200.000 VND** có **ba lần chạm quảng cáo** (hai lần kênh A, một lần kênh B), còn đơn O302 trị giá **100.000 VND** không có lần chạm nào.

1. Nếu LEFT JOIN orders với marketing_touches rồi SUM(order_total_vnd), tổng thu được là bao nhiêu? Tổng doanh thu thực ở grain đơn là bao nhiêu?
2. Nếu muốn doanh thu phân bổ theo kênh, cần thống nhất quy tắc nào trước khi GROUP BY?
3. Nếu chỉ cần đếm đơn **có ít nhất một lần chạm kênh A**, có thể dùng cấu trúc SQL nào để tránh lặp đơn?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài A:** orders là một dòng/order_id; items là một dòng/(order_id, line_no); payments là một dòng/payment_id. Cả hai quan hệ từ đơn sang bảng con là **1:N**. INNER JOIN ba bảng tạo **6 dòng**, riêng O101 có **4 dòng**. Các tổng sau JOIN lần lượt là **780.000**, **480.000**, **480.000 VND**, đều sai so với **330.000 VND** ở grain tương ứng. COUNT DISTINCT order_id = **3** đúng số đơn; SUM DISTINCT order_total chỉ còn **150.000 + 90.000 = 240.000 VND** vì O102 và O103 có cùng số tiền. Tổng hợp items và payments theo order_id trước, sau đó LEFT JOIN vào orders để giữ mỗi đơn một dòng.

**Bài B:** INNER JOIN trả **2 × 3 = 6 dòng** của O201; O202 biến mất vì không có item. LEFT JOIN trả **6 + 1 = 7 dòng**; dòng O202 là **dòng giữ chỗ**, không phải item thật. Có thể dùng COUNT(i.line_no) khi line_no bắt buộc không null để chỉ đếm item; COUNT(*) sẽ tính cả dòng giữ chỗ. Dùng **EXISTS** hoặc bảng payments được khử trùng theo order_id để đếm đơn có khoản thu, tránh COUNT(*) trên JOIN.

**Bài C:** O301 bị lặp ba lần, O302 được giữ một lần với marketing_touches null: tổng sai **3 × 200.000 + 100.000 = 700.000 VND**, trong khi doanh thu đơn đúng là **300.000 VND**. Cần xác định last-touch, first-touch hoặc tỷ trọng phân bổ có tổng bằng 1 trên từng đơn trong phạm vi phân bổ. Để đếm đơn có chạm kênh A, dùng **WHERE EXISTS** với điều kiện channel = 'A', thay vì COUNT(*) trên bảng JOIN nhiều lần chạm.

</details>

## Ghi nhớ

- **Cardinality cho biết số bản ghi khớp; grain cho biết một dòng là gì.** Hiểu cả hai trước khi JOIN.
- **JOIN hai quan hệ 1:N độc lập theo cùng khóa cha có thể sinh tích số phần tử**. Một đơn có hai dòng hàng và hai khoản thu sẽ xuất hiện bốn lần.
- **Cột cấp cha bị nhân bản sau JOIN**; COUNT DISTINCT chỉ giúp một số phép đếm, còn SUM DISTINCT trên số tiền có thể làm mất đơn hợp lệ.
- **Tổng hợp từng bảng con về đúng grain trước JOIN**, hoặc dùng EXISTS khi chỉ cần kiểm tra sự tồn tại. Nếu cần phân bổ cho nhiều nhóm, phải có quy tắc gán trọng số nghiệp vụ.
- **Kiểm tra khóa, số dòng theo khóa, đối tượng không khớp, tiền và tập khóa sau JOIN** trước khi tin một KPI.

Trước khi công bố số liệu từ SQL, hãy hỏi: **“Sau mỗi JOIN, một dòng kết quả đại diện cho điều gì, và mỗi giá trị đã được cộng đúng một lần ở grain của chỉ số chưa?”**
