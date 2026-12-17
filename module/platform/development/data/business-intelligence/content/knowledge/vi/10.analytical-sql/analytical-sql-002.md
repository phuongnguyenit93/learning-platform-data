# Kết hợp bảng bằng JOIN và kiểm tra số lượng bản ghi sau nối

> **Chương:** SQL phân tích  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu, tổ chức cập nhật báo cáo bằng Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Lựa chọn `INNER JOIN`, `LEFT JOIN`, `RIGHT JOIN`, `FULL OUTER JOIN` và `CROSS JOIN` đúng mục đích phân tích.
- Xác định **mức chi tiết (grain)** và **khóa nối** của từng nguồn trước khi ghép bảng.
- Dự đoán và kiểm tra số dòng trước/sau JOIN, bao gồm bản ghi khớp 0, 1 hoặc nhiều lần.
- Phát hiện **fan-out** khiến doanh thu, chi phí hoặc số lượng bị cộng trùng; phát hiện **mất dòng** do JOIN và bộ lọc.
- Viết SQL đối soát số dòng, số khóa phân biệt, tổng KPI, bản ghi chưa khớp và khóa khớp nhiều lần.
- Biết khi nào cần tổng hợp về một grain chung thay vì nối trực tiếp hai bảng sự kiện chi tiết.
- Chuyển kết quả SQL đã được kiểm soát vào Excel, Power BI, Tableau hoặc Looker mà không làm sai lệch ý nghĩa chỉ số.

## 2. JOIN trong SQL phân tích là gì?

`JOIN` kết hợp các dòng của hai tập dữ liệu dựa trên **điều kiện nối**. Ví dụ: dùng mã đơn hàng để ghép thông tin cửa hàng từ bảng đầu đơn vào từng dòng sản phẩm; hoặc ghép mã sản phẩm của một dòng bán hàng với danh mục để lấy tên nhóm hàng.

Về bản chất, JOIN tạo các **cặp dòng thỏa điều kiện**. Nó **không tự xác nhận** rằng cặp dòng có ý nghĩa nghiệp vụ, rằng mỗi dòng chỉ xuất hiện một lần, hay rằng `SUM` sau nối vẫn bằng `SUM` trước nối.

**Câu hỏi trước mọi phép nối:** “Một dòng ở bảng trái đại diện cho điều gì; một dòng bảng phải đại diện cho điều gì; và một dòng trái dự kiến khớp bao nhiêu dòng phải?”

Ví dụ:

| Bảng | Grain (một dòng đại diện cho…) | Khóa nhận dạng |
|---|---|---|
| `orders` | Một đơn hàng | (`source_system`, `order_id`) |
| `sales_lines` | Một dòng sản phẩm của đơn | (`source_system`, `order_id`, `line_no`) |
| `payments` | Một lần thanh toán | `payment_id` trong phạm vi nguồn |
| `dim_product` | Một sản phẩm chuẩn được quản trị | `product_code` khi chỉ có một bản hiện hành |
| `sales_by_order` | Một đơn sau khi cộng tất cả dòng bán | (`source_system`, `order_id`) |

Nếu nối `sales_lines` vào `orders` bằng khóa đơn, quan hệ kỳ vọng là **nhiều dòng hàng → một đầu đơn**. Nếu nối `sales_lines` trực tiếp với `payments` bằng mã đơn, hai bên đều có thể **nhiều dòng cho cùng một đơn**: việc nhân bản là hệ quả có thể dự đoán được.

## 3. Các loại JOIN và ý nghĩa số dòng

Xét hai tập nhỏ để nắm bản chất:

- Bảng A có khóa: **K1, K2**.
- Bảng B có khóa: **K1, K3**.
- Mỗi khóa trong từng bảng chỉ xuất hiện một lần và không có giá trị NULL.

| Loại JOIN | Giữ những dòng nào? | Kết quả theo khóa ví dụ | Cách dùng |
|---|---|---|---|
| `INNER JOIN` | Chỉ cặp có khóa khớp cả hai bên | K1: **1 dòng** | Chỉ lấy giao dịch có mã tham chiếu hợp lệ ở cả hai nguồn |
| `LEFT JOIN` | Tất cả dòng A; nếu không khớp, cột B là NULL | K1, K2: **2 dòng** | Giữ dữ liệu gốc và kiểm tra mã chưa ánh xạ |
| `RIGHT JOIN` | Tất cả dòng B; nếu không khớp, cột A là NULL | K1, K3: **2 dòng** | Giữ toàn bộ phía phải; thường có thể viết lại bằng LEFT JOIN đổi vị trí |
| `FULL OUTER JOIN` | Tất cả dòng ở hai bên, ghép khi khớp | K1, K2, K3: **3 dòng** | Đối soát hai danh sách khóa; nhận diện chỉ có ở một phía |
| `CROSS JOIN` | Mọi tổ hợp giữa A và B | 2 × 2 = **4 dòng** | Tạo lưới ngày × cửa hàng; phải cân nhắc số dòng |

Các số trên chỉ đúng **vì khóa không bị lặp trong từng tập**. Nếu A có hai dòng K1 và B có ba dòng K1 thì `INNER JOIN` sinh **2 × 3 = 6 dòng K1**, không phải một dòng.

### 3.1. Công thức đếm số khớp

Gọi `m_A(k)` là số dòng có khóa `k` trong A và `m_B(k)` là số dòng có khóa `k` trong B:

- **INNER JOIN:** với mỗi khóa khớp, có `m_A(k) × m_B(k)` cặp dòng.
- **LEFT JOIN:** với mỗi dòng A, số dòng đầu ra bằng `m_B(k)` nếu có khớp; nếu không có khớp thì vẫn sinh **một dòng** với phía B là NULL.
- **FULL OUTER JOIN:** gồm các cặp khớp và các dòng không khớp của cả hai phía.

Do đó:

- `LEFT JOIN` không làm mất dòng phía trái **nếu không bị lọc tiếp**, nhưng **có thể làm tăng dòng** khi một dòng trái khớp nhiều dòng phải.
- `INNER JOIN` có thể **giảm dòng vì không khớp** hoặc **tăng dòng vì khớp nhiều**. Tổng số dòng tình cờ bằng ban đầu **không chứng minh** JOIN đúng: có thể có dòng bị mất và dòng khác bị lặp bù vào.
- `COUNT(DISTINCT key)` có thể vẫn đúng trong khi `SUM(amount)` sai, bởi một giao dịch bị lặp vẫn mang cùng khóa.

## 4. Bộ dữ liệu thực hành: đơn, dòng bán, thanh toán và sản phẩm

Để có thể thử toàn bộ truy vấn, bài dùng cú pháp **PostgreSQL** và các bảng tạm. Dữ liệu là giả lập cho hệ thống `POS_A`, không phải số thực tế.

**Quy ước:** tiền tính bằng **nghìn đồng**; ngày hoàn tất theo `Asia/Ho_Chi_Minh`; mỗi dòng bán có `net_amount_kvnd = quantity × unit_price_kvnd − discount_kvnd`. Đơn O304 không có dòng bán hoặc thanh toán trong tập dữ liệu minh họa. Các dòng tiền trong `bi_payments` đều đã thu thành công; không có hoàn trả, thuế hay phí.

### 4.1. Tạo dữ liệu mẫu trong PostgreSQL

Đoạn SQL dưới đây có thể chạy trong một phiên PostgreSQL để tạo **bốn bảng tạm của chính ví dụ**, không phải lệnh chỉnh sửa dữ liệu sản xuất:

~~~sql
CREATE TEMP TABLE bi_orders (
    source_system TEXT NOT NULL,
    order_id TEXT NOT NULL,
    completed_date DATE NOT NULL,
    store_code TEXT NOT NULL,
    PRIMARY KEY (source_system, order_id)
);

INSERT INTO bi_orders VALUES
    ('POS_A', 'O301', DATE '2026-11-03', 'HCM'),
    ('POS_A', 'O302', DATE '2026-11-03', 'HN'),
    ('POS_A', 'O303', DATE '2026-11-04', 'HCM'),
    ('POS_A', 'O304', DATE '2026-11-04', 'DN');

CREATE TEMP TABLE bi_sales_lines (
    line_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    order_id TEXT NOT NULL,
    line_no INTEGER NOT NULL,
    product_code TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price_kvnd NUMERIC(12,2) NOT NULL,
    discount_kvnd NUMERIC(12,2) NOT NULL,
    net_amount_kvnd NUMERIC(12,2) NOT NULL,
    UNIQUE (source_system, order_id, line_no)
);

INSERT INTO bi_sales_lines VALUES
    ('L01','POS_A','O301',1,'PA',2,100,10,190),
    ('L02','POS_A','O301',2,'PB',1,200, 0,200),
    ('L03','POS_A','O302',1,'PA',1,100, 0,100),
    ('L04','POS_A','O303',1,'PC',3, 50, 0,150),
    ('L05','POS_A','O303',2,'PA',1,100,20, 80);

CREATE TEMP TABLE bi_payments (
    payment_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    order_id TEXT NOT NULL,
    paid_kvnd NUMERIC(12,2) NOT NULL
);

INSERT INTO bi_payments VALUES
    ('T01','POS_A','O301',200),
    ('T02','POS_A','O301',190),
    ('T03','POS_A','O302',100),
    ('T04','POS_A','O303',230);

CREATE TEMP TABLE bi_products (
    product_code TEXT PRIMARY KEY,
    product_name TEXT NOT NULL
);

INSERT INTO bi_products VALUES
    ('PA','Sản phẩm A'),
    ('PB','Sản phẩm B');
-- Cố ý chưa có PC: dùng để kiểm tra trường hợp không khớp.
~~~

### 4.2. Kiểm tra số gốc trước khi JOIN

| Đơn | Dòng hàng | Doanh thu thuần | Thanh toán | Tiền đã thu |
|---|---:|---:|---:|---:|
| O301 | L01, L02 | 190 + 200 = **390** | T01, T02 | 200 + 190 = **390** |
| O302 | L03 | **100** | T03 | **100** |
| O303 | L04, L05 | 150 + 80 = **230** | T04 | **230** |
| O304 | Không có | Không có dòng bán | Không có | Không có dòng thanh toán |
| **Tổng giao dịch đã có** | **5 dòng** | **720** | **4 lần thu** | **720** |

Các con số cần bảo toàn khi **chỉ bổ sung thuộc tính mô tả**:

- `bi_orders`: **4 dòng đầu đơn**.
- `bi_sales_lines`: **5 dòng**, doanh thu thuần **720 nghìn đồng**, **3 đơn có dòng bán**.
- `bi_payments`: **4 dòng**, tổng thu **720 nghìn đồng**.
- `bi_products`: có **2 mã sản phẩm PA và PB**; mã PC cố tình chưa được ánh xạ.

Kiểm tra nhanh:

~~~sql
SELECT
    COUNT(*) AS line_count,
    COUNT(DISTINCT (source_system, order_id)) AS order_count,
    SUM(net_amount_kvnd) AS net_kvnd
FROM bi_sales_lines;
-- Kỳ vọng: 5 dòng, 3 đơn, 720 nghìn đồng.

SELECT COUNT(*) AS payment_count, SUM(paid_kvnd) AS paid_kvnd
FROM bi_payments;
-- Kỳ vọng: 4 giao dịch thanh toán, 720 nghìn đồng.
~~~

Trong PostgreSQL, `COUNT(DISTINCT (source_system, order_id))` minh họa đếm **cặp khóa**. Cú pháp xử lý nhiều cột của `COUNT DISTINCT` khác nhau giữa các hệ quản trị; không nối chuỗi thiếu quy ước để giả lập khóa ghép, vì hai bộ khóa khác nhau có thể tạo cùng chuỗi.

## 5. INNER JOIN: chỉ giữ các dòng có quan hệ khớp

Nối dòng bán với đầu đơn:

~~~sql
SELECT
    l.line_id,
    l.order_id,
    o.completed_date,
    o.store_code,
    l.net_amount_kvnd
FROM bi_sales_lines AS l
INNER JOIN bi_orders AS o
  ON o.source_system = l.source_system
 AND o.order_id = l.order_id
ORDER BY l.line_id;
~~~

**Kết quả:** **5 dòng**, doanh thu thuần **720**. Mỗi dòng bán khớp **đúng một** đầu đơn; bảng `bi_orders` có ràng buộc khóa chính (`source_system`, `order_id`), nên phép nối không thể tạo hơn một đầu đơn cho một khóa.

Nếu có dòng bán mang mã đơn không tồn tại ở bảng đầu đơn, `INNER JOIN` sẽ **loại dòng đó**. Đây có thể là lựa chọn có chủ đích khi nghiệp vụ chỉ chấp nhận dòng đã được xác thực, nhưng với kiểm soát chất lượng dữ liệu, nên phát hiện và báo **orphan row** thay vì để doanh thu biến mất âm thầm.

**Đếm sau nối:**

~~~sql
SELECT
    COUNT(*) AS row_count,
    COUNT(DISTINCT l.line_id) AS distinct_lines,
    SUM(l.net_amount_kvnd) AS net_kvnd
FROM bi_sales_lines AS l
JOIN bi_orders AS o
  ON o.source_system = l.source_system
 AND o.order_id = l.order_id;
-- Kỳ vọng: row_count=5, distinct_lines=5, net_kvnd=720.
~~~

Khi nguồn thực tế chưa có ràng buộc khóa chính, cần kiểm tra tính duy nhất bằng truy vấn trước khi tin rằng đây là quan hệ N:1.

## 6. LEFT JOIN: giữ dữ liệu bên trái nhưng phải đếm đúng

Khi muốn xem **tất cả đơn**, kể cả đơn chưa có dòng bán, đặt `bi_orders` ở phía trái:

~~~sql
SELECT
    o.order_id,
    l.line_id,
    l.net_amount_kvnd
FROM bi_orders AS o
LEFT JOIN bi_sales_lines AS l
  ON l.source_system = o.source_system
 AND l.order_id = o.order_id
ORDER BY o.order_id, l.line_id;
~~~

| order_id | line_id | net_amount_kvnd |
|---|---|---:|
| O301 | L01 | 190 |
| O301 | L02 | 200 |
| O302 | L03 | 100 |
| O303 | L04 | 150 |
| O303 | L05 | 80 |
| O304 | NULL | NULL |

**Kết quả có 6 dòng**, mặc dù bảng đầu đơn chỉ có 4 dòng. Điều này hoàn toàn đúng với grain sau JOIN: O301 có hai dòng hàng, O303 có hai dòng hàng, O304 không có dòng nên vẫn sinh một dòng với các cột `l.*` bằng NULL.

### 6.1. COUNT(*) và COUNT(cột) khác nhau

~~~sql
SELECT
    COUNT(*) AS output_rows,
    COUNT(l.line_id) AS actual_sales_lines,
    COUNT(DISTINCT o.order_id) AS distinct_orders,
    SUM(l.net_amount_kvnd) AS total_net_kvnd
FROM bi_orders AS o
LEFT JOIN bi_sales_lines AS l
  ON l.source_system = o.source_system
 AND l.order_id = o.order_id;
-- Kỳ vọng: 6, 5, 4, 720.
~~~

- `COUNT(*) = 6` vì đếm mọi dòng kết quả, kể cả dòng O304 không có giao dịch.
- `COUNT(l.line_id) = 5` vì `COUNT(cột)` **bỏ qua NULL**, đếm được dòng bán thật.
- `COUNT(DISTINCT o.order_id) = 4` vì cả O304 vẫn là đầu đơn có trong nguồn.
- `SUM(l.net_amount_kvnd) = 720` vì `SUM` bỏ qua các giá trị NULL ở dòng không khớp.

Đừng mặc định **NULL bằng 0**. Với O304, thiếu dòng bán có thể nghĩa là đơn chưa có sản phẩm, dữ liệu chưa nạp đủ hoặc không thuộc phạm vi nguồn. Chỉ dùng `COALESCE(..., 0)` khi người sở hữu dữ liệu đã xác nhận trường hợp thiếu khớp thực sự phải biểu diễn bằng 0.

### 6.2. ON và WHERE có thể làm thay đổi ý nghĩa LEFT JOIN

Xét hai truy vấn:

~~~sql
-- Cách A: lọc bảng phải ở ON, vẫn giữ mọi đầu đơn.
SELECT o.order_id, l.line_id
FROM bi_orders AS o
LEFT JOIN bi_sales_lines AS l
  ON l.source_system = o.source_system
 AND l.order_id = o.order_id
 AND l.product_code = 'PA';

-- Cách B: lọc bảng phải ở WHERE, loại đầu đơn không có PA.
SELECT o.order_id, l.line_id
FROM bi_orders AS o
LEFT JOIN bi_sales_lines AS l
  ON l.source_system = o.source_system
 AND l.order_id = o.order_id
WHERE l.product_code = 'PA';
~~~

**Cách A** trả **4 dòng**: O301/L01, O302/L03, O303/L05 và O304/NULL (mỗi đơn đều có 0 hoặc 1 dòng PA trong dữ liệu mẫu).

**Cách B** chỉ trả **3 dòng**: O301/L01, O302/L03, O303/L05; O304 mất vì điều kiện `WHERE l.product_code = 'PA'` không đúng với NULL.

Tổng quát, điều kiện trên bảng phải ở `WHERE` có thể khiến `LEFT JOIN` hành xử như `INNER JOIN` đối với các dòng không khớp. Không phải mọi trường hợp đặt điều kiện ở `ON` và `WHERE` đều tương đương; cần quyết định bạn muốn **giữ toàn bộ phía trái** hay **chỉ giữ dòng có thuộc tính thỏa điều kiện**.

## 7. RIGHT JOIN, FULL OUTER JOIN, CROSS JOIN và trường hợp đặc biệt

### 7.1. RIGHT JOIN

`RIGHT JOIN` giữ toàn bộ bảng phải. Có thể viết lại `A RIGHT JOIN B` thành `B LEFT JOIN A` nếu giữ nguyên điều kiện và cột được chọn. Trong thực tế, nhiều đội ưu tiên `LEFT JOIN` với bảng cần bảo toàn ở phía trái để câu lệnh dễ đọc hơn.

Ví dụ, `bi_sales_lines RIGHT JOIN bi_orders` theo mã đơn tạo đúng tập đầu đơn O301–O304 tương tự truy vấn LEFT JOIN ở mục 6.

### 7.2. FULL OUTER JOIN để đối soát hai nguồn

`FULL OUTER JOIN` hữu ích khi so hai tập khóa: **chỉ có ở A**, **có ở cả hai**, **chỉ có ở B**.

~~~sql
WITH source_a(key_id) AS (
    VALUES ('K1'), ('K2')
),
source_b(key_id) AS (
    VALUES ('K1'), ('K3')
)
SELECT
    a.key_id AS a_key,
    b.key_id AS b_key,
    CASE
      WHEN a.key_id IS NULL THEN 'ONLY_B'
      WHEN b.key_id IS NULL THEN 'ONLY_A'
      ELSE 'BOTH'
    END AS match_status
FROM source_a AS a
FULL OUTER JOIN source_b AS b
  ON a.key_id = b.key_id
ORDER BY match_status;
~~~

Kết quả gồm **3 dòng**: K1 ở cả hai, K2 chỉ A, K3 chỉ B. Khi khóa có thể NULL, phải xác định cách xử lý NULL theo nghiệp vụ; toán tử `=` không xem hai NULL là bằng nhau. Không dùng `COALESCE(a.key, b.key)` làm bằng chứng hai dòng đã khớp nếu điều kiện JOIN chưa xác lập quan hệ đúng.

### 7.3. CROSS JOIN

`CROSS JOIN` tạo tích Descartes. Nếu bảng ngày có **31 ngày** và bảng cửa hàng có **100 cửa hàng**, kết quả có **3.100 dòng** trước khi gắn số liệu. Đây có thể là chủ đích khi xây lưới hiển thị **mọi ngày × cửa hàng**, kể cả ngày không có giao dịch.

Tuy nhiên, nối nhầm không có điều kiện sẽ làm số dòng tăng rất nhanh. `CROSS JOIN` không phải phương pháp sửa lỗi thiếu mã nối; chỉ sử dụng khi thực sự cần mọi tổ hợp và có giới hạn kích thước rõ.

### 7.4. SEMI JOIN và ANTI JOIN bằng EXISTS

Khi câu hỏi chỉ là **“có tồn tại dữ liệu liên quan không?”**, thường không cần mang các dòng bên phải vào kết quả.

~~~sql
-- Một dòng cho mỗi đơn có ít nhất một dòng bán.
SELECT o.source_system, o.order_id
FROM bi_orders AS o
WHERE EXISTS (
    SELECT 1
    FROM bi_sales_lines AS l
    WHERE l.source_system = o.source_system
      AND l.order_id = o.order_id
);
-- Kỳ vọng: O301, O302, O303; 3 dòng.

-- Những đơn chưa có dòng bán.
SELECT o.source_system, o.order_id
FROM bi_orders AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM bi_sales_lines AS l
    WHERE l.source_system = o.source_system
      AND l.order_id = o.order_id
);
-- Kỳ vọng: O304; 1 dòng.
~~~

`EXISTS` và `NOT EXISTS` giúp tránh nhân dòng khi phía liên quan có nhiều bản ghi. Đây là mẫu **semi/anti join logic**. Với điều kiện bằng khóa thông thường, `NOT EXISTS` cũng dễ tránh nhầm lẫn `NOT IN` khi danh sách bên phải có NULL.

## 8. Phép nối gây fan-out: một đơn nhiều dòng bán và nhiều lần thu

Nếu nối trực tiếp `bi_sales_lines` với `bi_payments` qua mã đơn:

~~~sql
SELECT
    l.line_id,
    l.order_id,
    p.payment_id,
    l.net_amount_kvnd,
    p.paid_kvnd
FROM bi_sales_lines AS l
JOIN bi_payments AS p
  ON p.source_system = l.source_system
 AND p.order_id = l.order_id
ORDER BY l.order_id, l.line_id, p.payment_id;
~~~

| line_id | order_id | payment_id | net_amount_kvnd | paid_kvnd |
|---|---|---|---:|---:|
| L01 | O301 | T01 | 190 | 200 |
| L01 | O301 | T02 | 190 | 190 |
| L02 | O301 | T01 | 200 | 200 |
| L02 | O301 | T02 | 200 | 190 |
| L03 | O302 | T03 | 100 | 100 |
| L04 | O303 | T04 | 150 | 230 |
| L05 | O303 | T04 | 80 | 230 |
| **Tổng sau JOIN sai** | | | **1.110** | **1.340** |

Cả hai tổng đều bị thổi phồng, nhưng **mức thổi phồng khác nhau**:

- Doanh thu đúng: **720**. Sau JOIN: **1.110**, tăng **390** vì hai dòng O301 đều xuất hiện hai lần.
- Tiền thu đúng: **720**. Sau JOIN: **1.340**, tăng **620** vì hai giao dịch O301 bị lặp theo hai dòng bán (**+390**) và T04/O303 bị lặp theo hai dòng bán (**+230**).
- Số dòng bán gốc: **5**; số lần thanh toán gốc: **4**; JOIN sinh **7 dòng**.

**Phép nối đúng cú pháp nhưng sai grain báo cáo.** Không thể sửa số tiền bằng cách `SUM(DISTINCT net_amount_kvnd)`: hai giao dịch bán khác nhau có thể có cùng giá trị, và `DISTINCT` sẽ loại mất một giao dịch thật.

### 8.1. Kiểm tra số lần khớp của từng dòng

~~~sql
SELECT
    l.line_id,
    l.order_id,
    COUNT(p.payment_id) AS payment_matches
FROM bi_sales_lines AS l
LEFT JOIN bi_payments AS p
  ON p.source_system = l.source_system
 AND p.order_id = l.order_id
GROUP BY l.line_id, l.order_id
ORDER BY l.line_id;
~~~

Kết quả: L01=2, L02=2, L03=1, L04=1, L05=1. Nếu mục tiêu là nối N:1 để thêm **một thuộc tính** vào mỗi dòng bán, hai dòng đầu đã vi phạm kỳ vọng. Nhưng trong nghiệp vụ, một đơn có thể trả nhiều lần là hoàn toàn hợp lệ; sai nằm ở **việc tổng hợp hai fact sau phép nối này**, không nhất thiết là lỗi dữ liệu nguồn.

### 8.2. Cách đúng: tổng hợp từng fact về cùng grain trước khi JOIN

Khi câu hỏi là “doanh thu và số tiền thu theo đơn”, hãy tạo hai tập **mỗi đơn một dòng** trước:

~~~sql
WITH sales_by_order AS (
    SELECT
        source_system,
        order_id,
        SUM(net_amount_kvnd) AS net_sales_kvnd
    FROM bi_sales_lines
    GROUP BY source_system, order_id
),
payments_by_order AS (
    SELECT
        source_system,
        order_id,
        SUM(paid_kvnd) AS paid_kvnd
    FROM bi_payments
    GROUP BY source_system, order_id
)
SELECT
    o.order_id,
    s.net_sales_kvnd,
    p.paid_kvnd,
    s.net_sales_kvnd - p.paid_kvnd AS difference_kvnd
FROM bi_orders AS o
LEFT JOIN sales_by_order AS s
  ON s.source_system = o.source_system
 AND s.order_id = o.order_id
LEFT JOIN payments_by_order AS p
  ON p.source_system = o.source_system
 AND p.order_id = o.order_id
ORDER BY o.order_id;
~~~

| order_id | net_sales_kvnd | paid_kvnd | difference_kvnd |
|---|---:|---:|---:|
| O301 | 390 | 390 | 0 |
| O302 | 100 | 100 | 0 |
| O303 | 230 | 230 | 0 |
| O304 | NULL | NULL | NULL |
| **Tổng trên các dòng có giá trị** | **720** | **720** | **0** |

Sau khi tổng hợp, `sales_by_order` và `payments_by_order` có khóa **(source_system, order_id)** duy nhất trong mỗi tập. Phép nối vào `bi_orders` vì thế không làm tăng số dòng đầu đơn.

Không vội điền 0 cho O304: trạng thái thiếu dữ liệu cần được chủ nghiệp vụ xác nhận, nhất là khi đồng bộ thanh toán có thể trễ. Nếu cần so sánh theo **sản phẩm**, hãy tính doanh thu trực tiếp từ bảng dòng bán; tiền thu ở cấp đơn chỉ được phân bổ xuống sản phẩm nếu có quy tắc được phê duyệt.

## 9. Bảng chiều: khóa trùng, ánh xạ thiếu và lịch sử hiệu lực

### 9.1. INNER JOIN có thể làm mất doanh thu

Trong dữ liệu mẫu, `bi_products` chỉ có PA và PB; sản phẩm PC chưa được ánh xạ. Nếu dùng:

~~~sql
SELECT
    COUNT(*) AS row_count,
    SUM(l.net_amount_kvnd) AS net_kvnd
FROM bi_sales_lines AS l
INNER JOIN bi_products AS p
  ON p.product_code = l.product_code;
-- Kỳ vọng: 4 dòng, 570 nghìn đồng.
~~~

Dòng L04 (PC, doanh thu **150**) bị mất. Kết quả từ 5 dòng/720 thành **4 dòng/570**. Nếu đây là báo cáo tổng doanh thu của tất cả sản phẩm, phép nối đã làm thiếu số liệu.

`LEFT JOIN` giữ lại L04 với `product_name = NULL`:

~~~sql
SELECT
    COALESCE(p.product_name, 'Chưa ánh xạ') AS product_label,
    COUNT(*) AS line_count,
    SUM(l.net_amount_kvnd) AS net_kvnd
FROM bi_sales_lines AS l
LEFT JOIN bi_products AS p
  ON p.product_code = l.product_code
GROUP BY COALESCE(p.product_name, 'Chưa ánh xạ')
ORDER BY product_label;
~~~

Kết quả nhóm **“Chưa ánh xạ”** có 1 dòng, **150** nghìn đồng; tổng nhóm vẫn **720**. Tuy nhiên, “Chưa ánh xạ” chỉ là **nhãn cảnh báo** trong báo cáo, không phải bằng chứng PC đã được phân loại nghiệp vụ chính thức.

### 9.2. Dimension trùng khóa làm tăng dòng

Bảng `bi_products` hiện có PRIMARY KEY nên không chứa hai dòng PA. Nhưng nếu dữ liệu chuẩn hóa từ một nguồn khác bị trùng PA và chưa được kiểm tra, một dòng bán PA có thể khớp hai bản dimension.

Để mô phỏng tình huống **bảng tra cứu sai**, dùng tập `product_versions_bad` chỉ trong truy vấn:

~~~sql
WITH product_versions_bad(product_code, product_name) AS (
    VALUES
      ('PA','Sản phẩm A - bản 1'),
      ('PA','Sản phẩm A - bản 2'),
      ('PB','Sản phẩm B'),
      ('PC','Sản phẩm C')
)
SELECT
    COUNT(*) AS joined_rows,
    SUM(l.net_amount_kvnd) AS joined_net_kvnd
FROM bi_sales_lines AS l
JOIN product_versions_bad AS p
  ON p.product_code = l.product_code;
-- Kỳ vọng: 8 dòng, 1.090 nghìn đồng.
~~~

Ba dòng bán PA là L01=190, L03=100, L05=80; tổng **370**. Vì mỗi dòng PA bị lặp thêm một lần, doanh thu sau nối là **720 + 370 = 1.090** và số dòng từ **5 tăng lên 8**. Đây là **fan-out do dimension trùng khóa**, khác với fan-out hợp lệ về quan hệ thanh toán ở mục 8.

Kiểm tra khóa dimension trước khi JOIN:

~~~sql
SELECT
    product_code,
    COUNT(*) AS rows_per_code
FROM dim_product_candidate
GROUP BY product_code
HAVING COUNT(*) > 1;
~~~

`dim_product_candidate` là tên bảng ứng viên **giả định** ở hệ thống triển khai (không phải bảng đã tạo trong mục 4); nếu dùng dữ liệu mẫu `bi_products`, thay tên bảng và kết quả phải rỗng. Với SCD Type 2, có thể hợp lệ khi một mã sản phẩm có **nhiều phiên bản lịch sử**; khi đó phải kiểm tra **không chồng thời gian hiệu lực**, hoặc JOIN bằng surrogate key đúng phiên bản, thay vì bắt toàn bộ mã nghiệp vụ chỉ xuất hiện một lần.

### 9.3. JOIN theo hiệu lực thời gian

Một mã sản phẩm có thể chuyển nhóm theo thời gian. Nếu bảng lịch sử có khoảng `[valid_from, valid_to)`, điều kiện nối cần gồm cả ngày nghiệp vụ:

~~~sql
SELECT
    l.line_id,
    h.product_group
FROM bi_sales_lines AS l
LEFT JOIN bi_orders AS o
  ON o.source_system = l.source_system
 AND o.order_id = l.order_id
LEFT JOIN dim_product_history AS h
  ON h.product_code = l.product_code
 AND o.completed_date >= h.valid_from
 AND (
      h.valid_to IS NULL
      OR o.completed_date < h.valid_to
 );
~~~

Đây là **mẫu truy vấn cho mô hình có bảng lịch sử**; `dim_product_history` không được tạo trong dữ liệu thử ở mục 4. Điều kiện ngày hiệu lực chỉ có tác dụng nếu lịch sử không có những khoảng chồng nhau. Phải kiểm tra số bản dimension khớp mỗi dòng bằng 0, 1 hoặc nhiều, không đoán rằng một mã chỉ còn một phiên bản.

## 10. Quy trình kiểm tra số lượng bản ghi trước và sau JOIN

Một chu trình kiểm soát nên thực hiện cho **mỗi bước nối**, thay vì chỉ so kết quả cuối cùng:

1. **Viết grain:** một dòng bảng trái là gì, một dòng bảng phải là gì; định nghĩa khóa và phạm vi nguồn.
2. **Chốt mục đích nối:** thêm thuộc tính, kiểm tra tồn tại, gắn dữ liệu bổ sung hay so sánh hai fact.
3. **Kiểm tra uniqueness phía cần là “1”:** nhóm theo bộ khóa phải, xác định khóa có nhiều dòng.
4. **Đo độ bao phủ:** có bao nhiêu dòng phía trái không khớp, đúng một, nhiều hơn một?
5. **Chạy JOIN với số liệu đối chiếu:** đếm dòng, số khóa phân biệt, tổng measure; không chỉ xem vài dòng mẫu.
6. **Phân tích biến động:** fan-out, bản ghi mất do INNER/WHERE, NULL, xung đột mã hoặc nhiều phiên bản cùng hiệu lực.
7. **Sửa ở đúng tầng:** làm sạch khóa, sửa bảng dimension, giữ ngoại lệ, tổng hợp fact về grain chung hoặc định nghĩa phân bổ.
8. **Lưu phép kiểm tự động:** thêm vào pipeline, mô hình BI hoặc kiểm thử dữ liệu; theo dõi khi nguồn thay đổi.

### 10.1. Kiểm tra số lần khớp của mỗi khóa fact

Đây là truy vấn đặc biệt hữu ích khi mục tiêu là **JOIN N:1 từ dòng fact sang dimension**:

~~~sql
SELECT
    l.line_id,
    COUNT(p.product_code) AS product_matches
FROM bi_sales_lines AS l
LEFT JOIN bi_products AS p
  ON p.product_code = l.product_code
GROUP BY l.line_id
ORDER BY l.line_id;
~~~

Với dữ liệu mẫu: L01=1, L02=1, L03=1, **L04=0**, L05=1. Chưa có fan-out vì không dòng nào khớp hơn một product; nhưng vẫn có **một dòng chưa ánh xạ**.

Từ bảng trên, có thể thay `ORDER BY` bằng `HAVING COUNT(p.product_code) <> 1` để lấy trực tiếp ngoại lệ. Nếu thiếu dimension được phép, phân biệt kết quả **0** (chờ ánh xạ) với **lớn hơn 1** (lỗi nguy cơ nhân tổng).

### 10.2. Đếm trước/sau và đối soát tổng

Khi nối bảng bán vào dimension sản phẩm, kiểm tra:

~~~sql
WITH baseline AS (
    SELECT
        COUNT(*) AS base_rows,
        SUM(net_amount_kvnd) AS base_net
    FROM bi_sales_lines
),
joined AS (
    SELECT
        l.line_id,
        l.net_amount_kvnd,
        p.product_code AS matched_product
    FROM bi_sales_lines AS l
    LEFT JOIN bi_products AS p
      ON p.product_code = l.product_code
),
after_join AS (
    SELECT
        COUNT(*) AS joined_rows,
        COUNT(DISTINCT line_id) AS distinct_lines,
        COUNT(matched_product) AS matched_rows,
        SUM(net_amount_kvnd) AS joined_net
    FROM joined
)
SELECT
    b.base_rows,
    a.joined_rows,
    a.distinct_lines,
    a.matched_rows,
    b.base_net,
    a.joined_net,
    a.joined_net - b.base_net AS difference_kvnd
FROM baseline AS b
CROSS JOIN after_join AS a;
~~~

**Kỳ vọng:** `base_rows=5`, `joined_rows=5`, `distinct_lines=5`, `matched_rows=4`, `base_net=720`, `joined_net=720`, `difference_kvnd=0`.

Phần đối soát này giúp kết luận đúng hai điều riêng:

- **Tính nguyên vẹn của fact:** không tăng/giảm dòng hay doanh thu do bước gắn dimension.
- **Chất lượng ánh xạ:** 4 trong 5 dòng có mã sản phẩm được nhận diện, một dòng còn thiếu.

Nếu chỉ nhìn `difference_kvnd=0` sẽ bỏ qua PC chưa ánh xạ. Nếu chỉ nhìn `distinct_lines=5` sẽ không phát hiện được việc một dòng nào đó lặp hai lần: cần kiểm thêm `joined_rows` và số lần khớp.

### 10.3. Phân biệt lỗi số dòng với lỗi KPI

Một JOIN có thể **đúng về số dòng** nhưng sai:

- Nối mã sản phẩm “10” từ hai hệ thống khác nhau khi thiếu `source_system`; mỗi mã có thể khớp **một** dòng nhưng là **sai sản phẩm**.
- Nối dữ liệu hiện hành thay vì phiên bản có hiệu lực tại ngày giao dịch; tổng vẫn bằng nhau nhưng doanh thu bị phân loại sai nhóm.
- Lọc theo ngày nhận dữ liệu thay vì ngày hoàn tất; grain không đổi nhưng giao dịch chuyển kỳ.
- Dùng số đếm dòng như số đơn; không bị nhân bản JOIN nhưng KPI sai ở cấp nghiệp vụ.

Vì vậy, đối soát phải kiểm tra **khóa, định nghĩa KPI, thời gian và giá trị**, không chỉ bộ đếm hàng.

## 11. Khi nào nên thay JOIN bằng cách khác?

| Nhu cầu | Thiết kế phù hợp | Vì sao |
|---|---|---|
| Lấy tên sản phẩm cho dòng bán | `LEFT JOIN` với dimension có khóa/phiên bản duy nhất; theo dõi mã chưa ánh xạ | Giữ fact, tránh fan-out |
| Chọn các đơn có ít nhất một giao dịch thanh toán | `WHERE EXISTS (...)` | Không kéo mọi giao dịch thanh toán lên một dòng đơn |
| Tìm đơn không có dòng hàng | `WHERE NOT EXISTS (...)` hoặc LEFT JOIN kiểm NULL | Phát hiện ngoại lệ không làm tăng dòng |
| So sánh số bán và tiền thu theo **đơn** | Tổng hợp `sales_lines` và `payments` riêng theo khóa đơn, rồi JOIN | Hai tập sau tổng hợp có cùng grain |
| Soát mã chỉ có tại một trong hai nguồn | `FULL OUTER JOIN` và phân loại ONLY_A/ONLY_B | Giữ các ngoại lệ của cả hai phía |
| Hiển thị mọi cửa hàng trong mọi ngày | `CROSS JOIN` ngày × cửa hàng có giới hạn, sau đó LEFT JOIN dữ liệu đã tổng hợp | Tạo lưới đầy đủ có chủ đích |
| Phân tích giao dịch theo nhiều chiến dịch | Bảng cầu/quan hệ nhiều–nhiều và quy tắc quy nguồn hoặc phân bổ được duyệt | Không tự nhân doanh thu theo số chiến dịch |
| Dùng đồng thời số bán và tồn kho | Giữ fact giao dịch và fact snapshot riêng hoặc tổng hợp đúng mức trước khi kết hợp | Tồn kho không cộng qua ngày giống dòng bán |

**Ghi nhớ:** `DISTINCT` chỉ phù hợp khi mục tiêu thật sự là lấy tập giá trị không trùng theo những cột được chọn. Nó **không thay thế** định nghĩa grain và không bảo đảm sửa một JOIN fan-out khi cần tính tổng tiền.

## 12. Hiệu năng JOIN không thay thế tính đúng

Sau khi xác nhận logic, có thể tối ưu thời gian chạy bằng chỉ mục, phân vùng và xem kế hoạch truy vấn:

- Dùng khóa JOIN có kiểu dữ liệu thống nhất và tránh ép kiểu không cần thiết.
- Đặt chỉ mục phù hợp trên khóa tra cứu thường dùng; với bảng lớn có thể xem xét partition theo ngày.
- Chỉ chọn những cột cần thiết, lọc tập dữ liệu từ sớm **khi không làm thay đổi tập dòng nghiệp vụ cần giữ**.
- Tổng hợp đúng grain có thể giúp giảm số dòng JOIN, nhưng không tổng hợp mất những chiều phân tích người dùng vẫn cần.
- Kiểm tra `EXPLAIN` hoặc `EXPLAIN ANALYZE` ở môi trường phù hợp để xem cách cơ sở dữ liệu thực thi JOIN.
- Khi đồng bộ dữ liệu đến muộn hoặc cập nhật lịch sử, xác định partition/nhóm phải tính lại và chạy các phép đối soát sau cập nhật.

Một truy vấn chạy nhanh và trả đúng số dòng **không đủ** để xác nhận KPI đúng. Kết quả phải gắn với định nghĩa doanh thu, nguồn dữ liệu, mốc thời gian và điều kiện hợp lệ đã thống nhất.

### 12.1. Chuyển sang Excel, Power BI, Tableau, Looker

- **Excel / Power Query:** thao tác Merge cũng có nguy cơ tạo nhiều dòng như SQL JOIN. Trước khi Merge, kiểm tra bảng tra cứu có duy nhất theo khóa không; dùng Group By đúng grain và đối chiếu tổng trong PivotTable.
- **Power BI:** ưu tiên mô hình sao với dimension có khóa duy nhất; xác nhận hướng lọc và quan hệ một–nhiều/nhiều–nhiều; DAX `SUM` trên fact bị nhân dòng sẽ vẫn sai.
- **Tableau:** phân biệt quan hệ logic và join vật lý; kiểm tra COUNT và SUM sau khi kết hợp; tránh nối hai fact ở các mức chi tiết khác nhau mà không kiểm soát.
- **Looker:** khai báo khóa chính, `relationship` và `sql_on` đúng trong LookML; kiểm thử Explore với các trường từ nhiều nguồn; cấu hình semantic model không thể thay thế việc làm sạch dữ liệu trùng và xác nhận grain.

Nên xây **lớp dữ liệu đã chuẩn hóa** hoặc view được kiểm thử để những dashboard khác nhau cùng sử dụng một kết quả JOIN có khả năng giải thích và truy vết.

## 13. Tiêu chí chấp nhận cho mô hình JOIN

| Mã | Kiểm tra | Kết quả kỳ vọng từ dữ liệu mục 4 |
|---|---|---|
| **AC-01** | Bảng dòng bán trước nối | 5 dòng, 3 đơn có dòng, net **720** |
| **AC-02** | Nối dòng bán với đầu đơn theo đủ khóa (N:1) | 5 dòng, net **720**, không nhân dòng |
| **AC-03** | LEFT JOIN đầu đơn → dòng bán | **6 dòng** kết quả, 5 dòng bán thật, 4 đầu đơn |
| **AC-04** | INNER JOIN dòng bán → thanh toán theo khóa đơn (không tổng hợp trước) | Phát hiện **7 dòng**, net sai **1.110**, paid sai **1.340**; không dùng để tổng hợp |
| **AC-05** | Tổng hợp từng fact theo đơn rồi LEFT JOIN vào đầu đơn | 4 dòng đơn; tổng net **720**, paid **720**; O304 là NULL |
| **AC-06** | INNER JOIN dòng bán với danh mục PA/PB | Mất PC/L04; chỉ còn **4 dòng, net 570** |
| **AC-07** | LEFT JOIN dòng bán với danh mục PA/PB | Giữ **5 dòng, net 720**, báo **1 dòng chưa ánh xạ** |
| **AC-08** | Danh mục ứng viên có PA xuất hiện hai lần | Phát hiện **8 dòng, net sai 1.090** khi JOIN |
| **AC-09** | Thay lọc PA giữa `ON` và `WHERE` của LEFT JOIN đầu đơn–dòng bán | Giải thích được kết quả **4 dòng** so với **3 dòng** |
| **AC-10** | Hai nguồn có cùng mã đơn nhưng khác hệ thống | JOIN dùng khóa ghép, không kết hợp nhầm |
| **AC-11** | Tập giao dịch cập nhật hoặc đến muộn | Chạy lại kiểm tra số dòng, khóa và tổng theo kỳ bị ảnh hưởng |
| **AC-12** | Các phép JOIN trên mô hình thực | Có bằng chứng số dòng, số khớp 0/1/nhiều, tổng KPI và sai lệch chấp nhận được |

Với dữ liệu sản xuất, **không mặc định** chênh lệch KPI bằng 0 trong mọi kiểu đối soát: giữa bán hàng và thanh toán có thể tồn tại nợ, đặt cọc, hoàn tiền và lệch kỳ. Nhưng **JOIN chỉ để lấy thuộc tính dimension** thì không được tự ý nhân giá trị của fact; mọi chênh lệch kỹ thuật phải được phát hiện trước khi công bố.

## 14. Bài tập thực hành độc lập

Giả sử bộ phận BI có dữ liệu nguồn `POS_B` về **ngày 06/11/2026**, các đơn đều hoàn tất; tiền tính bằng **nghìn đồng**. Không có hoàn tiền hay thuế; mã dòng và mã thanh toán là duy nhất trong nguồn.

**Bảng dòng bán — một dòng cho một sản phẩm trong đơn:**

| line_id | order_id | Sản phẩm | Net (nghìn đồng) |
|---|---|---|---:|
| B01-L1 | B01 | X | 120 |
| B01-L2 | B01 | Y | 80 |
| B02-L1 | B02 | X | 50 |
| B03-L1 | B03 | Z | 70 |

**Bảng thanh toán — một dòng cho một lần thu tiền:**

| payment_id | order_id | Paid (nghìn đồng) |
|---|---|---:|
| B01-T1 | B01 | 100 |
| B01-T2 | B01 | 100 |
| B02-T1 | B02 | 50 |

Đơn B03 **chưa có dòng thanh toán trong bảng dữ liệu**; chưa kết luận rằng khách chắc chắn chưa trả tiền.

**Yêu cầu:**

1. Viết câu mô tả grain của hai bảng và chỉ ra lý do `order_id` không duy nhất ở cả hai phía.
2. Tính số dòng, doanh thu thuần và tiền thu **riêng ở từng bảng**.
3. Nếu `INNER JOIN` hai bảng theo `order_id` rồi `SUM` cả Net và Paid, có bao nhiêu dòng kết quả và hai tổng sai là bao nhiêu?
4. Nếu `LEFT JOIN` lấy bảng dòng bán làm trái, kết quả có bao nhiêu dòng và tổng Net, Paid là bao nhiêu?
5. Viết cách đối soát **ở cấp đơn** mà không nhân dữ liệu; nêu cách thể hiện B03.
6. Một danh mục sản phẩm sai có **hai bản cho X**, một bản cho Y và một bản cho Z. JOIN dòng bán với danh mục đó làm số dòng và tổng Net thành bao nhiêu?
7. Đề xuất ít nhất ba kiểm tra tự động để phát hiện các vấn đề số dòng, mất khớp và nhân tổng.

### Gợi ý tự đối chiếu

- Grain bán: **một dòng sản phẩm của đơn**; grain thanh toán: **một lần thu tiền**. B01 có hai dòng bán và hai lần thanh toán nên JOIN theo mã đơn tạo nhiều tổ hợp.
- **Trước JOIN:** bán có **4 dòng, tổng Net = 120 + 80 + 50 + 70 = 320**; thanh toán có **3 dòng, tổng Paid = 100 + 100 + 50 = 250**.
- **INNER JOIN:** B01 tạo 2 × 2 = **4** dòng, B02 tạo **1** dòng, B03 không khớp nên biến mất; tổng **5 dòng**, Net = `(120+80)×2 + 50 = 450`, Paid = `(100+100)×2 + 50 = 450`.
- **LEFT JOIN bán → thanh toán:** giữ thêm dòng B03 với payment NULL; tổng **6 dòng**, Net = `450 + 70 = 520`, Paid = **450**.
- **Đối soát đúng:** tổng bán theo B01=200, B02=50, B03=70; tổng thu theo B01=200, B02=50, B03=không có dữ liệu. JOIN hai bảng tổng cấp đơn; để Paid của B03 là **NULL/chưa có bản ghi** cho đến khi nghiệp vụ xác minh ý nghĩa của việc thiếu thanh toán.
- **Danh mục X trùng:** hai dòng X có Net **120 và 50**, bị lặp thêm một lần; số dòng từ **4 thành 6**, tổng Net từ **320 thành 490**.
- **Kiểm tra tự động:** xác nhận khóa đơn/dòng hoặc payment_id duy nhất đúng grain; đếm số lần khớp từng dòng khi nối dimension; đối chiếu số dòng/Net trước sau JOIN N:1; báo mã không khớp; đo độ lệch khi JOIN hai fact khác grain.

## 15. Ghi nhớ

JOIN là phép kết hợp **các dòng**, không phải một phép tự động “tra cứu an toàn”. Để báo cáo BI đúng, hãy bắt đầu từ **grain** và khóa nghiệp vụ, xác định cardinality, phân biệt `INNER` với các kiểu `OUTER JOIN`, rồi **kiểm tra số dòng, số lần khớp, số khóa phân biệt và tổng measure trước/sau nối**. Dùng `EXISTS` khi chỉ cần kiểm tra tồn tại; dùng `LEFT JOIN` và quản lý ngoại lệ khi cần giữ fact; tổng hợp các fact khác grain về mức chung trước khi so sánh. Khi kiểm soát này được đặt trong SQL và quy trình dữ liệu dùng chung, báo cáo trên Excel, Power BI, Tableau hoặc Looker mới có thể sử dụng các chỉ số nhất quán và có khả năng đối soát.
