# INNER, LEFT và các kiểu JOIN theo quan hệ dữ liệu

Trong **Data Analytics**, dữ liệu kinh doanh thường nằm ở nhiều bảng: khách hàng, đơn hàng, dòng hàng, phiên thanh toán, chương trình khuyến mại hoặc lịch sử trạng thái. Để trả lời câu hỏi “bao nhiêu khách đã mua?”, “đơn hàng nào chưa có chi tiết?” hay “khuyến mại có tăng doanh thu không?”, nhà phân tích phải nối đúng các bảng bằng **JOIN**.

JOIN không chỉ là thao tác ghép cột. Nó quyết định **những bản ghi nào được giữ lại, bản ghi nào biến mất và một bản ghi có thể xuất hiện bao nhiêu lần**. Nếu ghép sai, mã SQL vẫn chạy nhưng có thể làm tăng doanh thu giả tạo, đếm thiếu khách chưa mua hoặc làm sai so sánh A/B. Bài học thuộc chương **SQL cho phân tích** này giúp lựa chọn **INNER JOIN, LEFT JOIN** và các kiểu JOIN liên quan dựa trên quan hệ dữ liệu, đồng thời kiểm tra kết quả trước khi đưa vào Python, R hoặc báo cáo kinh doanh.

> **Dữ liệu ví dụ là giả định để học tập**, sử dụng số tiền theo VND và bảng được thiết kế cố ý có một số khóa không tìm thấy bản ghi liên quan. Những khoản tiền trong ví dụ chỉ là trường số tiền đơn hàng, chưa tự động đồng nghĩa với doanh thu được kế toán ghi nhận.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định **hạt dữ liệu (grain)**, khóa chính, khóa liên kết và quan hệ **1–1, 1–n, n–n** trước khi viết JOIN.
2. Dự đoán hàng nào xuất hiện trong kết quả **INNER, LEFT, RIGHT, FULL OUTER, CROSS** và **SELF JOIN**.
3. Giải thích sự khác nhau giữa điều kiện trong **ON** và bộ lọc trong **WHERE**, nhất là khi có giá trị **NULL**.
4. Nhận biết hiện tượng **nhân dòng** và **làm rơi dòng** khiến các phép đếm, tổng tiền và tỷ lệ sai lệch.
5. Sử dụng **EXISTS/NOT EXISTS**, tổng hợp trước JOIN và kiểm tra khóa không khớp để trả lời câu hỏi phân tích.
6. Viết và kiểm tra một truy vấn SQL có kết quả diễn giải được về mặt nghiệp vụ.

## 2. Bắt đầu từ quan hệ dữ liệu và hạt của từng bảng

Trước khi nối dữ liệu, hãy hỏi: **mỗi dòng trong từng bảng đại diện cho điều gì?**

| Bảng | Một dòng đại diện cho | Khóa của dòng | Quan hệ liên quan |
| --- | --- | --- | --- |
| **customers** | Một khách hàng | customer_id | Một khách có thể có nhiều đơn. |
| **orders** | Một đơn hàng | order_id | Mỗi đơn tham chiếu một customer_id theo mô hình dự kiến. |
| **order_items** | Một dòng hàng của đơn | line_item_id | Một đơn có thể chứa nhiều dòng hàng. |

Quan hệ dự kiến từ **customers → orders** là **một–nhiều (1–n)**. Quan hệ từ **orders → order_items** cũng là **1–n**. Một sản phẩm có thể nằm trong nhiều đơn và mỗi đơn có thể chứa nhiều sản phẩm; nếu có thêm bảng **products**, bảng **order_items** có vai trò bảng trung gian biểu diễn quan hệ **nhiều–nhiều (n–n)** giữa orders và products.

**Khóa chính (primary key)** định danh một dòng. **Khóa ngoại (foreign key)** thể hiện tham chiếu sang bảng khác, nhưng sự tồn tại của một cột cùng tên chưa chứng minh dữ liệu thực tế có tính toàn vẹn tham chiếu. Nguồn từ API, dữ liệu tạm hoặc lịch sử đồng bộ có thể chứa khóa không khớp; cần kiểm tra trước khi tin vào phép nối.

### 2.1. Bộ dữ liệu xuyên suốt

**Bảng customers — 4 khách hàng**

| customer_id | customer_name |
| --- | --- |
| C01 | An |
| C02 | Bình |
| C03 | Chi |
| C04 | Dung |

**Bảng orders — 4 đơn hàng**

| order_id | customer_id | amount_vnd | status |
| --- | --- | ---: | --- |
| O101 | C01 | 100.000 | PAID |
| O102 | C01 | 250.000 | PAID |
| O103 | C02 | 200.000 | CANCELLED |
| O104 | C99 | 80.000 | PAID |

**Bảng order_items — 5 dòng hàng**

| line_item_id | order_id | line_amount_vnd |
| --- | --- | ---: |
| L01 | O101 | 60.000 |
| L02 | O101 | 40.000 |
| L03 | O102 | 250.000 |
| L04 | O103 | 200.000 |
| L05 | O999 | 15.000 |

Lưu ý chủ động về chất lượng dữ liệu:

- **C01** có **hai** đơn; **C02** có **một** đơn; **C03** và **C04** chưa có đơn nào trong bảng.
- **O104** tham chiếu **C99**, nhưng C99 không nằm trong bảng customers. Đây là **đơn thiếu bản ghi khách liên quan trong tập minh họa**, chưa đủ thông tin để kết luận giao dịch là giả.
- **O101** có **hai** dòng hàng; O104 **không có** dòng hàng; **L05** tham chiếu đơn **O999** không có trong bảng orders.
- Tổng **amount_vnd của bốn dòng orders là 630.000 VND** (100.000 + 250.000 + 200.000 + 80.000). Đây là tổng một cột đơn hàng, bao gồm cả trạng thái CANCELLED. Không gọi tổng này là **doanh thu thuần** nếu chưa có quy tắc nghiệp vụ về hủy, hoàn và ghi nhận.

Để tự tạo các bảng trong môi trường SQL luyện tập, có thể dùng đoạn mã SQL sau. **Cố ý chưa khai báo ràng buộc foreign key** để giữ được các khóa không khớp phục vụ kiểm tra. Trong hệ thống sản xuất, cần thiết kế ràng buộc theo hợp đồng dữ liệu thực tế.

~~~sql
CREATE TABLE customers (
    customer_id VARCHAR(10) PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id VARCHAR(10) PRIMARY KEY,
    customer_id VARCHAR(10),
    amount_vnd INTEGER NOT NULL,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE order_items (
    line_item_id VARCHAR(10) PRIMARY KEY,
    order_id VARCHAR(10),
    line_amount_vnd INTEGER NOT NULL
);

INSERT INTO customers (customer_id, customer_name) VALUES
    ('C01', 'An'),
    ('C02', 'Bình'),
    ('C03', 'Chi'),
    ('C04', 'Dung');

INSERT INTO orders (order_id, customer_id, amount_vnd, status) VALUES
    ('O101', 'C01', 100000, 'PAID'),
    ('O102', 'C01', 250000, 'PAID'),
    ('O103', 'C02', 200000, 'CANCELLED'),
    ('O104', 'C99', 80000, 'PAID');

INSERT INTO order_items (line_item_id, order_id, line_amount_vnd) VALUES
    ('L01', 'O101', 60000),
    ('L02', 'O101', 40000),
    ('L03', 'O102', 250000),
    ('L04', 'O103', 200000),
    ('L05', 'O999', 15000);
~~~

## 3. INNER JOIN — chỉ giữ các cặp bản ghi khớp

**INNER JOIN** lấy những cặp dòng thỏa điều kiện nối trong **ON**. Các dòng không tìm thấy đối tác tương ứng sẽ **không** xuất hiện. Từ khóa **JOIN** đứng một mình thường được hiểu là **INNER JOIN** trong cú pháp SQL thông dụng.

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.amount_vnd,
    o.status
FROM customers AS c
INNER JOIN orders AS o
    ON c.customer_id = o.customer_id
ORDER BY c.customer_id, o.order_id;
~~~

**Kết quả dự kiến:**

| customer_id | customer_name | order_id | amount_vnd | status |
| --- | --- | --- | ---: | --- |
| C01 | An | O101 | 100.000 | PAID |
| C01 | An | O102 | 250.000 | PAID |
| C02 | Bình | O103 | 200.000 | CANCELLED |

Có **3 dòng kết quả** vì C01 ghép được hai đơn, C02 ghép một đơn. **C03** và **C04** không xuất hiện vì không có đơn. **O104** không xuất hiện vì không có khách C99 trong bảng customers.

Điều này có hai hệ quả phân tích:

1. Nếu hỏi **“những đơn nào có thông tin khách hàng tương ứng?”**, INNER JOIN là lựa chọn hợp lý.
2. Nếu hỏi **“bao nhiêu khách chưa có đơn?”** hoặc **“tổng số đơn từ nguồn orders là bao nhiêu?”**, INNER JOIN trên hai bảng này **không đủ**, vì đã làm mất những trường hợp không khớp.

Đặc biệt, **3 dòng JOIN không có nghĩa có 3 khách mua**: đó là **3 đơn có khách tương ứng**, thuộc **2 khách duy nhất**. Số khách có ít nhất một đơn trong bảng này là **2**, nhưng nếu yêu cầu “khách có đơn PAID” thì chỉ có **C01**, vì O103 của C02 đã bị hủy.

## 4. LEFT JOIN — giữ toàn bộ dòng của bảng bên trái

**LEFT JOIN** (hay **LEFT OUTER JOIN**) giữ mọi dòng từ bảng **bên trái** của phép nối. Nếu không tìm được bản ghi bên phải, các cột chọn từ bảng phải có giá trị **NULL**. Nếu tìm được **nhiều** dòng khớp, dòng bên trái được lặp một lần cho **mỗi** dòng khớp.

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.status
FROM customers AS c
LEFT JOIN orders AS o
    ON c.customer_id = o.customer_id
ORDER BY c.customer_id, o.order_id;
~~~

**Kết quả dự kiến:**

| customer_id | customer_name | order_id | status |
| --- | --- | --- | --- |
| C01 | An | O101 | PAID |
| C01 | An | O102 | PAID |
| C02 | Bình | O103 | CANCELLED |
| C03 | Chi | NULL | NULL |
| C04 | Dung | NULL | NULL |

Có **5 dòng kết quả**, nhưng chỉ **4 khách duy nhất**. LEFT JOIN giữ C03 và C04 như mong muốn; nó **không giữ O104**, vì O104 chỉ nằm ở bảng **bên phải** và không khớp khách nào ở bảng trái.

Vì vậy, trước khi chọn bảng ở bên trái, phải hiểu **quần thể cần bảo toàn**:

- Nếu phân tích **toàn bộ khách đã đăng ký**, bắt đầu bằng customers rồi LEFT JOIN orders.
- Nếu kiểm tra **mọi đơn có/không có khách tương ứng**, bắt đầu bằng orders rồi LEFT JOIN customers.
- Nếu muốn giữ **cả các khách không có đơn và các đơn không có khách**, cần FULL OUTER JOIN (nếu hệ quản trị hỗ trợ), hoặc kết hợp hai phép LEFT JOIN tương đương.

### 4.1. COUNT(*) khác COUNT(cột từ bảng bên phải)

Với LEFT JOIN:

~~~sql
SELECT
    COUNT(*) AS so_dong_ket_qua,
    COUNT(DISTINCT c.customer_id) AS so_khach_duy_nhat,
    COUNT(o.order_id) AS so_don_khop_khach
FROM customers AS c
LEFT JOIN orders AS o
    ON c.customer_id = o.customer_id;
~~~

Kết quả lần lượt là **5, 4 và 3**.

Giải thích:

- **COUNT(*)** đếm mọi dòng kết quả, kể cả hai dòng mang NULL order_id của C03 và C04.
- **COUNT(o.order_id)** chỉ đếm các dòng mà order_id **khác NULL**, nên bỏ qua những khách không có đơn.
- **COUNT(DISTINCT c.customer_id)** đếm khách duy nhất, không đếm C01 hai lần.

Không được dùng **COUNT(*)** sau LEFT JOIN để suy ra “số đơn” nếu bảng trái được giữ lại cả khi không có bản ghi bên phải.

### 4.2. ON và WHERE có thể làm thay đổi ý nghĩa của LEFT JOIN

Đây là một lỗi thường gặp trong báo cáo. Giả sử cần **giữ đủ bốn khách**, nhưng chỉ nối **đơn PAID**.

**Đặt bộ lọc ở ON:**

~~~sql
SELECT
    c.customer_id,
    o.order_id,
    o.status
FROM customers AS c
LEFT JOIN orders AS o
    ON c.customer_id = o.customer_id
   AND o.status = 'PAID'
ORDER BY c.customer_id, o.order_id;
~~~

Kết quả gồm **5 dòng**: C01 có O101 và O102; C02, C03, C04 **mỗi khách có một dòng với order_id NULL**. C02 có đơn CANCELLED, nhưng không có đơn thỏa điều kiện PAID, nên được giữ ở phía khách như một trường hợp **không khớp đơn PAID**.

Nếu chuyển điều kiện thành **WHERE o.status = 'PAID'**:

~~~sql
SELECT
    c.customer_id,
    o.order_id,
    o.status
FROM customers AS c
LEFT JOIN orders AS o
    ON c.customer_id = o.customer_id
WHERE o.status = 'PAID'
ORDER BY c.customer_id, o.order_id;
~~~

Lúc này **chỉ còn 2 dòng của C01**. Điều kiện WHERE loại cả các dòng có **o.status = NULL**, vì trong SQL biểu thức **NULL = 'PAID'** không đúng mà có giá trị logic **UNKNOWN**; WHERE chỉ giữ các dòng có điều kiện TRUE. LEFT JOIN vì thế không còn bảo toàn bốn khách trong kết quả cuối.

**Quy tắc thực hành:** điều kiện về **bản ghi bên phải được phép ghép** thường đặt trong ON khi muốn bảo toàn bảng trái; điều kiện về **những dòng kết quả cuối cùng cần giữ** đặt trong WHERE. Luôn kiểm tra ý nghĩa nghiệp vụ vì chuyển bộ lọc giữa ON và WHERE có thể thay đổi mẫu số của KPI.

### 4.3. Tìm khách chưa có đơn bằng anti join

~~~sql
SELECT
    c.customer_id,
    c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
~~~

Kết quả: **C03, C04**. Đây là cách diễn đạt rõ ràng mục tiêu **“khách không có bất kỳ đơn nào”**. Có thể dùng LEFT JOIN rồi lọc **WHERE o.order_id IS NULL** nếu order_id là khóa không NULL; **NOT EXISTS** thường thể hiện ý nghĩa anti join trực tiếp, không bị nhân dòng ở phía phải.

Lưu ý: **“chưa có đơn” khác “chưa có đơn PAID”**. Nếu muốn tìm khách chưa có đơn PAID, thêm điều kiện status bên trong NOT EXISTS. Khi ấy kết quả là **C02, C03 và C04**.

## 5. RIGHT, FULL OUTER, CROSS và SELF JOIN

### 5.1. RIGHT JOIN — bảo toàn bảng bên phải

**RIGHT JOIN** giữ mọi dòng của bảng đặt bên phải và điền NULL phía trái nếu không khớp.

~~~sql
SELECT
    c.customer_id AS customer_in_master,
    o.order_id,
    o.customer_id AS customer_on_order
FROM customers AS c
RIGHT JOIN orders AS o
    ON c.customer_id = o.customer_id
ORDER BY o.order_id;
~~~

Kết quả **4 dòng** tương ứng O101, O102, O103 và **O104**; O104 có **customer_in_master = NULL**. Về mặt ý nghĩa, truy vấn này tương đương việc **đảo vị trí hai bảng** và dùng **orders LEFT JOIN customers**. Nhiều nhóm ưu tiên LEFT JOIN nhất quán để dễ đọc, nhưng RIGHT JOIN vẫn hữu ích khi hiểu mã có sẵn.

### 5.2. FULL OUTER JOIN — bảo toàn hai phía

**FULL OUTER JOIN** giữ dòng khớp và các dòng **không khớp từ cả hai bảng**.

~~~sql
SELECT
    c.customer_id AS customer_in_master,
    o.order_id,
    o.customer_id AS customer_on_order
FROM customers AS c
FULL OUTER JOIN orders AS o
    ON c.customer_id = o.customer_id;
~~~

Với dữ liệu minh họa sẽ có **6 dòng**: ba cặp khớp (C01–O101, C01–O102, C02–O103), hai khách không có đơn (C03, C04) và một đơn không có khách (O104). FULL OUTER JOIN hữu ích để **đối soát** nhưng **không phải hệ SQL nào cũng hỗ trợ trực tiếp**; cần kiểm tra dialect. Khi không hỗ trợ, có thể dùng **LEFT JOIN UNION ALL với phần bên phải chỉ gồm bản ghi chưa khớp**, miễn các cột chọn cùng cấu trúc và khóa kiểm tra không NULL.

### 5.3. CROSS JOIN — mọi tổ hợp

**CROSS JOIN** tạo mọi cặp giữa hai bảng, không cần điều kiện ON. Nếu bảng trái có **m** dòng, bảng phải có **n** dòng, kết quả có **m × n** dòng. Với bốn khách và bốn đơn ở đây là **16 dòng**.

~~~sql
SELECT
    c.customer_id,
    o.order_id
FROM customers AS c
CROSS JOIN orders AS o;
~~~

CROSS JOIN hữu ích khi cần tạo **lưới ngày × nhóm khách**, **sản phẩm × khu vực** hoặc mọi kịch bản có chủ đích. Nhưng một JOIN quên điều kiện nối có thể tạo **tích Descartes** rất lớn, làm tốn tài nguyên và tạo số tổng sai nghiêm trọng.

### 5.4. SELF JOIN — nối một bảng với chính nó

SELF JOIN là **mẫu sử dụng JOIN**, không phải một từ khóa JOIN mới. Ví dụ giả sử bảng employees có các cột **employee_id, employee_name, manager_id**, trong đó manager_id tham chiếu employee_id của cùng bảng:

~~~sql
SELECT
    e.employee_id,
    e.employee_name,
    m.employee_name AS manager_name
FROM employees AS e
LEFT JOIN employees AS m
    ON e.manager_id = m.employee_id;
~~~

LEFT JOIN giúp giữ cả nhân viên **chưa có người quản lý** (manager_name NULL). Hai alias **e** và **m** thể hiện hai vai trò khác nhau của cùng một bảng.

## 6. Quan hệ nhiều–nhiều và hiện tượng nhân dòng

Sai số thường đến từ việc ghép **hai bảng không cùng grain**. Trong ví dụ, orders có **một dòng mỗi đơn**, order_items có **một dòng mỗi dòng hàng**.

~~~sql
SELECT
    o.order_id,
    o.amount_vnd,
    i.line_item_id,
    i.line_amount_vnd
FROM orders AS o
INNER JOIN order_items AS i
    ON o.order_id = i.order_id
ORDER BY o.order_id, i.line_item_id;
~~~

**Kết quả dự kiến:**

| order_id | amount_vnd | line_item_id | line_amount_vnd |
| --- | ---: | --- | ---: |
| O101 | 100.000 | L01 | 60.000 |
| O101 | 100.000 | L02 | 40.000 |
| O102 | 250.000 | L03 | 250.000 |
| O103 | 200.000 | L04 | 200.000 |

**O101 xuất hiện hai lần**, vì có hai dòng hàng. O104 không có dòng hàng nên biến mất; L05 tham chiếu O999 không có đơn nên cũng không xuất hiện. Sự lặp lại O101 trong kết quả JOIN **không chứng minh nguồn orders bị trùng**. Đó là hệ quả đúng của quan hệ **1–n**.

### 6.1. Vì sao SUM sai sau JOIN?

~~~sql
SELECT
    SUM(o.amount_vnd) AS tong_tien_sau_join
FROM orders AS o
JOIN order_items AS i
    ON o.order_id = i.order_id;
~~~

Truy vấn cho **650.000 VND**, vì tính:

\[
100.000 + 100.000 + 250.000 + 200.000 = 650.000.
\]

Trong khi đó:

~~~sql
SELECT SUM(amount_vnd) AS tong_cot_amount
FROM orders;
~~~

Cho **630.000 VND** khi cộng cả bốn đơn (100.000 + 250.000 + 200.000 + 80.000).

Chênh lệch **+20.000 VND** không phải một “hiệu ứng tăng doanh thu”: JOIN đã **cộng O101 hai lần (+100.000)** đồng thời **bỏ O104 (−80.000)**. Hai lỗi có thể triệt tiêu một phần hoặc hoàn toàn, nên việc tổng hai bên gần bằng nhau **không chứng minh phép nối đúng**.

Ngoài ra, vì O103 có trạng thái CANCELLED, cả hai tổng này đều **chưa phải doanh thu thực nhận**. Phải định nghĩa rõ chỉ số cần tính trước khi đưa kết quả lên dashboard.

### 6.2. Sửa bằng cách tổng hợp đúng grain trước khi JOIN

Nếu mục tiêu là **một dòng cho mỗi đơn**, hãy tổng hợp order_items theo order_id **trước khi nối**:

~~~sql
WITH item_totals AS (
    SELECT
        order_id,
        COUNT(*) AS number_of_items,
        SUM(line_amount_vnd) AS item_total_vnd
    FROM order_items
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.amount_vnd,
    i.number_of_items,
    i.item_total_vnd
FROM orders AS o
LEFT JOIN item_totals AS i
    ON o.order_id = i.order_id
ORDER BY o.order_id;
~~~

**Kết quả dự kiến:**

| order_id | amount_vnd | number_of_items | item_total_vnd |
| --- | ---: | ---: | ---: |
| O101 | 100.000 | 2 | 100.000 |
| O102 | 250.000 | 1 | 250.000 |
| O103 | 200.000 | 1 | 200.000 |
| O104 | 80.000 | NULL | NULL |

Kết quả có **4 dòng** ứng với **4 đơn**, nên tổng amount_vnd từ bảng kết quả vẫn là **630.000 VND**. O104 có **NULL** số dòng hàng, nghĩa là **chưa có bản ghi item khớp trong tập dữ liệu**, không mặc nhiên là đơn có giá trị dòng hàng bằng 0. Nếu muốn dùng **COALESCE(i.item_total_vnd, 0)** để tính toán tiếp, phải xác minh việc “không có item = 0” là phù hợp với định nghĩa nghiệp vụ.

Đây là một trong những kỹ thuật quan trọng nhất để ngăn lỗi nhân doanh thu: **tổng hợp bảng chi tiết về một dòng trên mỗi khóa JOIN** trước khi ghép sang bảng cấp cao hơn.

### 6.3. Tại sao DISTINCT không luôn chữa được lỗi?

Thêm **DISTINCT** sau một JOIN có thể xóa một số dòng giống hệt nhau, nhưng không giải quyết đúng mục tiêu:

- Hai dòng hàng khác nhau của O101 là **hai dòng hợp lệ**, không nên xóa một để “hết trùng”.
- **SUM(DISTINCT o.amount_vnd)** có thể bỏ mất các đơn **khác nhau nhưng cùng số tiền**, nên không phải cách tính tổng tiền theo đơn.
- Nếu JOIN với nhiều bảng 1–n cùng lúc, các nhánh chi tiết có thể **nhân chéo**. Ví dụ một đơn có 2 dòng hàng và 3 sự kiện thanh toán có thể tạo **6 dòng** khi cùng ghép hai bảng chi tiết, dù mỗi nguồn tự thân không trùng.

Giải pháp là **xác định grain của kết quả**, dùng CTE tổng hợp từng nhánh 1–n hoặc thiết kế phân tích trên khóa phù hợp, rồi kiểm tra số dòng và tổng sau nối.

## 7. EXISTS, NOT EXISTS và các câu hỏi về “có/không có”

Đôi khi người phân tích không cần cột nào từ bảng liên quan, mà chỉ muốn biết **một khách có tồn tại đơn hay không**. Khi đó JOIN có thể nhân dòng không cần thiết, trong khi **EXISTS** và **NOT EXISTS** diễn đạt trực tiếp câu hỏi.

**Khách có ít nhất một đơn bất kỳ:**

~~~sql
SELECT
    c.customer_id,
    c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
~~~

Kết quả **C01, C02**, mỗi khách đúng một dòng. Đây thường được gọi là **semi join** về mặt logic: chỉ quan tâm sự tồn tại khớp.

**Khách không có đơn PAID:**

~~~sql
SELECT
    c.customer_id,
    c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
ORDER BY c.customer_id;
~~~

Kết quả **C02, C03, C04**. **C02 có đơn CANCELLED** nhưng không có PAID, vì thế vẫn nằm trong danh sách.

Đừng thay NOT EXISTS bằng **NOT IN (SELECT customer_id FROM orders)** một cách máy móc khi nguồn có thể chứa **NULL** ở customer_id: ngữ nghĩa ba giá trị của SQL có thể khiến NOT IN không trả kết quả như mong đợi. NOT EXISTS thường dễ kiểm soát hơn trong tình huống này.

## 8. Tính chỉ số đúng mẫu số sau JOIN

Giả sử câu hỏi nghiệp vụ là **“Trong bốn khách ở bảng customers, tỷ lệ khách có ít nhất một đơn PAID là bao nhiêu?”** Đây là **tỷ lệ trên một tập khách cụ thể**, chưa phải tỷ lệ chuyển đổi toàn website vì chưa xác định lượt truy cập, cửa sổ thời gian hay tiêu chí đủ điều kiện.

Ta cần:

- **Mẫu số:** 4 khách (C01, C02, C03, C04) — mỗi khách chỉ tính một lần.
- **Tử số:** 1 khách (**C01**) có ít nhất một đơn PAID tương ứng.
- **Tỷ lệ:** \(1/4 = 25\%\). O104 thuộc C99 không nằm trong tập customers được định nghĩa, nên không làm tăng tử số.

Một cách viết tránh nhân khách là tổng hợp đơn PAID về đúng hạt **một khách** trước:

~~~sql
WITH paid_customers AS (
    SELECT
        customer_id,
        COUNT(*) AS paid_order_count
    FROM orders
    WHERE status = 'PAID'
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS customers_in_scope,
    SUM(
        CASE WHEN p.paid_order_count > 0 THEN 1 ELSE 0 END
    ) AS customers_with_paid_order,
    1.0 * SUM(
        CASE WHEN p.paid_order_count > 0 THEN 1 ELSE 0 END
    ) / NULLIF(COUNT(*), 0) AS paid_customer_rate
FROM customers AS c
LEFT JOIN paid_customers AS p
    ON c.customer_id = p.customer_id;
~~~

Kết quả: **customers_in_scope = 4**, **customers_with_paid_order = 1**, **paid_customer_rate = 0,25**. **NULLIF(COUNT(*), 0)** bảo vệ phép chia khi tập khách đầu vào rỗng. Trong hệ quản trị dùng phép chia số nguyên nếu không có số thực, nhân với **1.0** giúp giữ phần thập phân.

**Điểm cần thận trọng:** C99 có đơn PAID nhưng không có trong bảng khách. Tùy mục tiêu, đây có thể là một vấn đề đối soát khóa cần xử lý trước khi công bố KPI. Không âm thầm cộng C99 vào mẫu số/tử số hoặc xóa O104 khỏi nguồn vì “JOIN không thấy khách”.

## 9. Dùng JOIN để kiểm tra tính toàn vẹn và lỗi nguồn

JOIN cũng hữu ích cho **kiểm toán chất lượng dữ liệu**, không chỉ ghép bảng tạo báo cáo. Với các bảng mẫu, ta có thể tìm bản ghi **không tìm được đối tác**.

### 9.1. Đơn không có khách trong bảng customers

~~~sql
SELECT
    o.order_id,
    o.customer_id,
    o.amount_vnd
FROM orders AS o
LEFT JOIN customers AS c
    ON o.customer_id = c.customer_id
WHERE c.customer_id IS NULL;
~~~

Kết quả là **O104**, với customer_id **C99**. Đây là một **vi phạm kỳ vọng tham chiếu của dữ liệu mẫu**. Khi làm thực tế, cần xem có khách bị chậm đồng bộ, bị ẩn do phạm vi truy cập, đã xóa theo chính sách, hay thực sự có lỗi khóa.

### 9.2. Dòng hàng không có đơn

~~~sql
SELECT
    i.line_item_id,
    i.order_id,
    i.line_amount_vnd
FROM order_items AS i
LEFT JOIN orders AS o
    ON i.order_id = o.order_id
WHERE o.order_id IS NULL;
~~~

Kết quả là **L05** tham chiếu **O999**. Điều này cần được đưa vào báo cáo chất lượng dữ liệu, tránh bỏ qua chỉ vì INNER JOIN đã loại dòng ấy.

### 9.3. Kiểm tra nhanh số dòng và độ bao phủ

| Phép đo trên dữ liệu mẫu | Giá trị đúng | Ý nghĩa |
| --- | ---: | --- |
| Số khách nguồn | 4 | Hạt customers: mỗi khách một dòng. |
| Số đơn nguồn | 4 | Hạt orders: mỗi đơn một dòng. |
| Số dòng hàng nguồn | 5 | Hạt order_items: mỗi dòng hàng một dòng. |
| Số dòng customers INNER JOIN orders | 3 | Ba đơn khớp khách, không phải ba khách. |
| Số dòng customers LEFT JOIN orders | 5 | Bốn khách, một khách có hai đơn. |
| Số khách duy nhất sau LEFT JOIN | 4 | Khách không có đơn vẫn được giữ. |
| Số đơn không khớp khách | 1 | O104. |
| Số dòng hàng không khớp đơn | 1 | L05. |
| Số dòng orders INNER JOIN order_items | 4 | O101 nhân thành hai dòng; O104 bị loại. |

Các con số này là **phép kiểm chứng có thể tái lập của bộ dữ liệu giả định**, không phải ngưỡng chuẩn cho hệ thống thực tế. Khi triển khai, nên đặt phép kiểm tra trên **số dòng, số khóa duy nhất, tỷ lệ khóa không khớp, tổng tiền theo grain** và chia theo nguồn/ngày/nhóm thử nghiệm nếu cần.

## 10. Các vấn đề khó hơn khi JOIN dữ liệu thực tế

### 10.1. NULL và điều kiện nối

Trong SQL thông thường, điều kiện **a.key = b.key** không coi hai giá trị NULL là bằng nhau. Khi khóa nối ở một hoặc cả hai bảng có NULL, các dòng ấy không khớp bằng điều kiện bằng thông thường. **NULL không mặc nhiên có nghĩa là “không tồn tại khách hàng”**; có thể là dữ liệu chưa đồng bộ, thiếu quyền xem, hoặc không áp dụng cho loại giao dịch.

Tránh dùng **COALESCE(a.key, 'UNKNOWN') = COALESCE(b.key, 'UNKNOWN')** chỉ để ghép tất cả NULL: nhiều thực thể chưa biết có thể bị nối nhầm thành một. Nếu nghiệp vụ thật sự cho phép ghép NULL, phải ghi rõ quy tắc và kiểm tra tình huống nhân dòng.

### 10.2. Khóa nghiệp vụ không duy nhất

Ghép hai bảng theo **email**, **số điện thoại** hoặc **tên sản phẩm** có thể sai khi giá trị thay đổi, bị dùng chung hoặc thiếu chuẩn hóa. Nếu bảng khách có hai dòng cùng email, một đơn ghép theo email có thể biến thành hai dòng. Ưu tiên khóa ổn định do mô hình dữ liệu quy định và kiểm tra **COUNT(DISTINCT key)**, số NULL, số khóa trùng trước khi nối.

### 10.3. JOIN theo thời gian hiệu lực

Với bảng giá, phân khúc khách hay hồ sơ dạng lịch sử, cùng customer_id có thể tồn tại nhiều phiên bản theo thời gian. Nếu JOIN chỉ theo customer_id, một đơn có thể ghép với **mọi phiên bản phân khúc**, tạo bản sao và dùng sai thông tin thời điểm giao dịch. Cần bổ sung điều kiện hiệu lực, ví dụ **order_time >= valid_from AND order_time < valid_to** với quy tắc xử lý khoảng cuối và trường hợp không có ngày kết thúc. Những khoảng hiệu lực chồng lấn có thể tiếp tục tạo nhiều bản ghi khớp; phải kiểm tra tính duy nhất theo thời điểm.

### 10.4. Các phép JOIN trong A/B test và dự báo

Trong phân tích thử nghiệm, một người dùng có thể có **nhiều lượt truy cập, nhiều sự kiện và nhiều đơn**. Ghép trực tiếp bảng phân bổ thử nghiệm ở hạt **một người dùng** với hai bảng sự kiện cấp thấp có thể nhân chéo, làm sai KPI và tính độc lập của đơn vị phân tích. Hãy tổng hợp sự kiện về **đơn vị ngẫu nhiên hóa** và đúng cửa sổ thời gian trước khi so nhánh. Với dự báo, tránh ghép các thuộc tính chỉ được biết **sau thời điểm cần dự báo** (rò rỉ dữ liệu).

### 10.5. Hiệu năng và khả năng tái lập

JOIN không đúng khóa hoặc tạo tích Descartes có thể khiến số dòng bùng nổ và truy vấn rất chậm. Với dữ liệu lớn, nên lọc **phạm vi thời gian và đối tượng hợp lệ** từ đầu, lựa chọn các cột cần dùng, kiểm tra kế hoạch thực thi (**EXPLAIN** khi hệ quản trị hỗ trợ), và xem xét chỉ mục/phân vùng theo đặc điểm hệ thống. Nhưng **tối ưu tốc độ không thay thế kiểm tra tính đúng của kết quả**. Lưu phiên bản truy vấn, nguồn, ngày trích xuất và số liệu kiểm tra để nhóm khác có thể tái lập phân tích.

## 11. Quy trình chọn JOIN cho một câu hỏi kinh doanh

Khi bắt đầu một truy vấn phân tích, có thể theo thứ tự sau:

1. **Viết câu hỏi và đại lượng cần tính:** muốn đếm khách, đơn, dòng hàng hay tính tỷ lệ chuyển đổi? Những ai phải nằm trong mẫu số?
2. **Chọn grain đích:** ví dụ một dòng/khách, một dòng/đơn hoặc một dòng/ngày/kênh. Xác định khóa cần duy nhất ở grain này.
3. **Vẽ hướng quan hệ:** bảng nào là 1, bảng nào là n, khóa nào được phép NULL, có bảng trung gian hay phiên bản theo thời gian không?
4. **Chọn tập cần giữ:** INNER nếu chỉ cần cặp khớp; LEFT nếu cần bảo toàn bảng trái; RIGHT/FULL nếu cần bảo toàn phía khác; EXISTS/NOT EXISTS nếu chỉ hỏi tồn tại.
5. **Đặt bộ lọc đúng vị trí:** ON điều khiển điều kiện ghép, WHERE điều khiển các dòng cuối; kiểm tra riêng trường hợp không khớp.
6. **Chặn nhân dòng:** nếu cần số tổng ở hạt cao, tổng hợp các bảng chi tiết trước khi nối.
7. **Kiểm tra kết quả:** đếm dòng và khóa duy nhất, kiểm tra bản ghi rơi khỏi JOIN, đối chiếu tổng tiền và phân khúc.
8. **Diễn giải giới hạn:** kết quả ghép dữ liệu mô tả bản ghi quan sát được; chưa tự chứng minh quan hệ nhân quả hoặc tính đầy đủ của nguồn.

| Câu hỏi | Cấu trúc thích hợp | Cần kiểm soát |
| --- | --- | --- |
| Có những đơn nào khớp khách? | customers INNER JOIN orders | Đơn thiếu khách bị loại; C01 có hai dòng. |
| Có bao nhiêu khách chưa mua? | customers và NOT EXISTS orders | “Chưa mua” cần định nghĩa là không có đơn hay không có PAID. |
| Giữ mọi khách và gắn số đơn PAID | customers LEFT JOIN tổng hợp PAID theo customer_id | Đặt bộ lọc PAID đúng chỗ; một khách một dòng. |
| Có đơn thiếu khách không? | orders LEFT JOIN customers, lọc khóa khách bên phải NULL | Phân biệt dữ liệu lỗi với lệch phạm vi nguồn. |
| Tổng tiền mỗi đơn và tổng dòng hàng | orders LEFT JOIN item_totals đã GROUP BY order_id | Không nhân amount_vnd theo số dòng hàng. |
| Đối soát khách và đơn hai chiều | FULL OUTER JOIN hoặc cấu trúc tương đương | Hai phía có thể đều có khóa không khớp. |

## 12. Bài tập vận dụng

Dùng đúng ba bảng giả định ở mục 2. Hãy tự trả lời **trước khi xem phần tự đối chiếu**.

1. Kết quả **customers INNER JOIN orders** theo customer_id có bao nhiêu dòng, bao nhiêu khách duy nhất và bao nhiêu đơn? Vì sao O104 không xuất hiện?
2. Kết quả **customers LEFT JOIN orders** có bao nhiêu dòng? Những khách nào có order_id NULL? Tại sao COUNT(*) khác COUNT(o.order_id)?
3. Giữ đủ bốn khách nhưng chỉ ghép đơn PAID: điều kiện **o.status = 'PAID'** nên đặt trong ON hay WHERE? Hãy nêu kết quả dự kiến của cả hai cách.
4. Hãy viết truy vấn tìm **đơn không khớp khách** và **dòng hàng không khớp đơn**. Bản ghi nào được trả về?
5. Tại sao **SUM(o.amount_vnd)** từ orders INNER JOIN order_items ra **650.000 VND**, dù tổng amount_vnd trong orders là **630.000 VND**?
6. Hãy đề xuất truy vấn giữ **một dòng trên mỗi order_id** và có tổng giá trị dòng hàng tương ứng. Đơn O104 nên xuất hiện thế nào?
7. Tính tỷ lệ khách trong bảng customers có ít nhất một đơn **PAID**; giải thích vì sao không thể kết luận đó là “tỷ lệ chuyển đổi website”.
8. Một nhóm phân tích ghép bảng phân bổ A/B có một dòng mỗi user với bảng lượt truy cập và bảng sự kiện thanh toán đều nhiều dòng mỗi user. Hãy nêu hai rủi ro và cách hạn chế.

### Tự đối chiếu

1. Có **3 dòng**, **2 khách duy nhất** (C01, C02), **3 đơn khớp khách** (O101, O102, O103). **O104** tham chiếu C99 nhưng bảng customers không có C99.
2. Có **5 dòng**. **C03 và C04** có order_id NULL. COUNT(*) = **5** vì tính cả hai dòng khách không có đơn; COUNT(o.order_id) = **3** vì chỉ đếm đơn khớp.
3. Đặt điều kiện trong **ON** để bảo toàn bảng customers: **5 dòng**, C01 có hai PAID, C02/C03/C04 có dòng với đơn NULL. Đưa sang WHERE làm mất các khách không có PAID, chỉ còn **2 dòng C01**.
4. Dùng **orders LEFT JOIN customers ... WHERE c.customer_id IS NULL** trả **O104**. Dùng **order_items LEFT JOIN orders ... WHERE o.order_id IS NULL** trả **L05**.
5. O101 có hai dòng hàng nên bị cộng **100.000 VND hai lần**, còn O104 không có dòng hàng nên bị loại: \(100.000 + 100.000 + 250.000 + 200.000 = 650.000\). Tổng ở bảng orders gốc gồm cả O104 là \(630.000\). Đây là lỗi tính tổng ở grain không phù hợp.
6. Tổng hợp order_items **GROUP BY order_id** trong CTE rồi **orders LEFT JOIN** CTE. O104 vẫn có một dòng với amount_vnd = **80.000** và item_total_vnd = **NULL** vì không có item khớp.
7. Chỉ **C01** có đơn PAID và có mặt trong customers: tỷ lệ **1/4 = 25%**. Tỷ lệ chuyển đổi website cần một mẫu số khác (lượt truy cập hoặc người dùng đủ điều kiện) và một khoảng thời gian/định nghĩa chuyển đổi cụ thể.
8. Hai rủi ro: **nhân chéo sự kiện** làm phóng đại tử số/KPI và **sai hạt độc lập** khi coi nhiều sự kiện của một user như nhiều người dùng. Cần tổng hợp về hạt user hoặc đơn vị ngẫu nhiên hóa, dùng cùng cửa sổ quan sát cho hai nhánh, kiểm tra khóa, sự kiện trùng và tỷ lệ thiếu dữ liệu theo nhánh.

## Ghi nhớ

**JOIN phải xuất phát từ quan hệ và hạt dữ liệu, không xuất phát từ việc hai bảng có một cột cùng tên.** INNER JOIN giữ cặp khớp; LEFT JOIN giữ toàn bộ bảng trái; RIGHT và FULL OUTER JOIN thay đổi phía được bảo toàn; CROSS JOIN tạo mọi tổ hợp; SELF JOIN thể hiện nhiều vai trò của một bảng. Điều kiện ON/WHERE, NULL và quan hệ 1–n quyết định số dòng cuối cùng. Trước khi dùng kết quả SQL cho KPI, thử nghiệm, phân khúc hay dự báo, luôn kiểm tra **khóa duy nhất, số dòng bị nhân hoặc bị rơi, tổng số theo đúng grain và ý nghĩa nghiệp vụ của các bản ghi không khớp**.
