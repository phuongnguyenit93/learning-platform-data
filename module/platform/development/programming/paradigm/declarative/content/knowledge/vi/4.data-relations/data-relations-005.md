# Kết nối quan hệ và biểu diễn liên hệ giữa các tập dữ liệu

Trong một hệ thống thông tin, dữ liệu thường được chia thành nhiều tập theo đối tượng hoặc nghiệp vụ: khách hàng, đơn hàng, sản phẩm, nhân viên, phòng ban, giao dịch và sự kiện. Mỗi tập mô tả một phần của thực tế. Muốn trả lời một câu hỏi nghiệp vụ, ta thường phải kết nối các tập đó theo những mối liên hệ đã được xác định.

Trong lập trình khai báo, ta mô tả **những bản ghi nào có liên hệ và kết quả cần thu được từ các mối liên hệ đó**. SQL thể hiện điều này bằng phép nối (JOIN), khóa và ràng buộc tham chiếu. Một engine có thể chọn cách thực thi khác nhau, nhưng kết quả phải tuân theo ngữ nghĩa của quan hệ và điều kiện nối.

## 1. Tập dữ liệu và quan hệ giữa chúng

Một tập dữ liệu có thể được xem như một quan hệ gồm:

- **Lược đồ quan hệ** (relation schema): tên quan hệ và các thuộc tính cùng kiểu dữ liệu.
- **Thể hiện quan hệ** (relation instance): các bộ dữ liệu (tuple) đang có tại một thời điểm.
- **Ràng buộc:** những điều kiện mà mọi thể hiện hợp lệ phải tuân theo.

Ví dụ, hệ thống bán hàng có thể có các quan hệ:

~~~text
CUSTOMERS(customer_id, name, email)
ORDERS(order_id, customer_id, created_at, status)
ORDER_ITEMS(order_id, line_no, product_id, quantity, unit_price)
PRODUCTS(product_id, product_name, category_id)
CATEGORIES(category_id, category_name)
~~~

Mỗi quan hệ có một vai trò riêng. **CUSTOMERS** mô tả khách hàng, **ORDERS** mô tả đơn hàng, **ORDER_ITEMS** mô tả các dòng hàng trong đơn, còn **PRODUCTS** mô tả sản phẩm. Các quan hệ liên kết thông qua những thuộc tính chung có ý nghĩa.

Chẳng hạn, thuộc tính **customer_id** trong **ORDERS** cho biết đơn hàng thuộc khách hàng nào. **order_id** trong **ORDER_ITEMS** cho biết dòng hàng thuộc đơn nào. **product_id** trong **ORDER_ITEMS** xác định sản phẩm được đặt.

Không nên kết nối hai tập dữ liệu chỉ vì chúng có một cột cùng tên hoặc cùng kiểu. Điều kiện nối phải phản ánh một quan hệ nghiệp vụ có ý nghĩa. Hai cột cùng chứa chuỗi chưa chắc biểu diễn cùng một loại định danh.

## 2. Khóa xác định và ràng buộc liên hệ

### 2.1. Khóa chính và khóa ứng viên

Một **khóa ứng viên** (candidate key) là một tập thuộc tính tối thiểu có thể xác định duy nhất một bộ trong quan hệ. Nếu bỏ đi bất kỳ thuộc tính nào khỏi tập đó, nó không còn bảo đảm tính duy nhất. **Khóa chính** (primary key) là khóa ứng viên được chọn làm định danh chính.

Ví dụ, trong **CUSTOMERS**, nếu mỗi khách hàng có một mã duy nhất thì **customer_id** có thể là khóa chính. Trong **ORDER_ITEMS**, một đơn hàng có thể chứa nhiều dòng; nếu số dòng chỉ duy nhất bên trong từng đơn hàng thì khóa chính có thể là khóa ghép:

~~~text
(order_id, line_no)
~~~

Khóa ghép (composite key) dùng nhiều thuộc tính kết hợp để xác định một bản ghi. Khi nối **ORDER_ITEMS** với một quan hệ khác cũng được định danh bằng **(order_id, line_no)**, phải sử dụng đủ cả hai thành phần. Nếu chỉ nối theo **order_id**, mỗi dòng của đơn có thể ghép với mọi dòng thuộc cùng đơn ở quan hệ kia, tạo ra các cặp không tương ứng.

### 2.2. Khóa ngoại và toàn vẹn tham chiếu

**Khóa ngoại** (foreign key) là thuộc tính hoặc nhóm thuộc tính ở một quan hệ tham chiếu đến khóa được bảo đảm duy nhất ở quan hệ khác.

~~~sql
CREATE TABLE orders (
    order_id    BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at  TIMESTAMP NOT NULL,
    status      VARCHAR(20) NOT NULL,
    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
~~~

Ràng buộc khóa ngoại thể hiện rằng mỗi giá trị **customer_id** trong **orders** phải tham chiếu đến một khách hàng tồn tại, theo quy tắc của hệ quản trị cơ sở dữ liệu. Nếu cột khóa ngoại cho phép **NULL**, hàng có giá trị **NULL** có thể không tham chiếu đến hàng cha; chính sách này cần phù hợp với nghiệp vụ.

Ràng buộc tham chiếu giúp dữ liệu nhất quán ngay tại nơi lưu trữ. Tuy nhiên, trong kho dữ liệu, dữ liệu nhập từ nhiều nguồn hoặc hệ thống cũ, khóa ngoại có thể không được khai báo hoặc không được cưỡng chế. Khi đó, truy vấn nối vẫn cần tính đến bản ghi mồ côi (orphan record): bản ghi ở phía tham chiếu không tìm được bản ghi tương ứng ở phía được tham chiếu.

### 2.3. Lực lượng quan hệ

Lực lượng (cardinality) mô tả số lượng đối tượng ở hai phía của một mối liên hệ:

| Kiểu quan hệ | Ý nghĩa | Ví dụ |
|---|---|---|
| Một-một (1:1) | Mỗi phía liên hệ với tối đa một đối tượng ở phía kia | Người dùng và hồ sơ mở rộng |
| Một-nhiều (1:N) | Một đối tượng phía cha có thể liên hệ với nhiều đối tượng phía con | Khách hàng và đơn hàng |
| Nhiều-nhiều (N:M) | Nhiều đối tượng ở mỗi phía có thể liên hệ với nhiều đối tượng phía kia | Sinh viên và môn học |

Lực lượng ảnh hưởng trực tiếp đến số hàng sau khi nối. Nếu một khách hàng có năm đơn hàng, nối khách hàng với đơn hàng theo khóa khách hàng sẽ tạo tối đa năm hàng cho khách hàng đó. Điều này không phải lỗi trùng lặp; đó là kết quả tự nhiên của quan hệ một-nhiều.

Muốn đọc đúng kết quả JOIN, trước tiên cần hiểu lực lượng quan hệ ở cả hai phía và xác định một hàng kết quả đại diện cho điều gì.

## 3. Phép nối trong đại số quan hệ

Trong đại số quan hệ, phép nối kết hợp các bộ từ hai quan hệ khi chúng thỏa một điều kiện. Với hai quan hệ **R** và **S**, phép nối theta có thể mô tả:

\[
R \bowtie_{\theta} S
= \sigma_{\theta}(R \times S)
\]

Trong đó:

- **R × S** là tích Descartes: ghép mỗi bộ của R với mỗi bộ của S.
- **σθ** chọn những bộ ghép thỏa điều kiện θ.
- **R ⋈θ S** là kết quả nối theo điều kiện θ.

Tích Descartes có thể rất lớn. Nếu R có 100 bộ và S có 200 bộ, tích có 20.000 cặp trước khi áp dụng điều kiện. Điều kiện nối giúp giữ lại những cặp có liên hệ theo yêu cầu.

Ví dụ, nối **CUSTOMERS** với **ORDERS** bằng:

\[
CUSTOMERS.customer\_id = ORDERS.customer\_id
\]

chỉ ghép đơn hàng với khách hàng có cùng mã. Đây là một phép nối theo điều kiện (theta join). Khi điều kiện là bằng nhau giữa các thuộc tính tương ứng, ta thường gọi là equi-join.

SQL là cách biểu đạt thực tế phổ biến:

~~~sql
SELECT
    c.customer_id,
    c.name,
    o.order_id,
    o.status
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id;
~~~

Truy vấn nêu quan hệ cần nối và các cột muốn quan sát. Hệ quản trị cơ sở dữ liệu quyết định cách tìm các cặp hàng phù hợp.

### 3.1. Nối tường minh và nối tự động theo tên cột

Điều kiện nối thường được viết tường minh bằng **ON**. Một số hệ quản trị còn hỗ trợ **USING** khi hai phía có thuộc tính nối cùng tên:

~~~sql
SELECT c.customer_id, c.name, o.order_id
FROM customers AS c
JOIN orders AS o USING (customer_id);
~~~

**NATURAL JOIN** tự động nối theo tất cả thuộc tính cùng tên ở hai quan hệ. Cách này ngắn nhưng dễ thay đổi ý nghĩa khi schema được bổ sung một cột cùng tên. Ví dụ, nếu cả hai bảng về sau đều có **status**, NATURAL JOIN có thể tự đưa thuộc tính đó vào điều kiện nối. Trong mã nghiệp vụ quan trọng, nên thể hiện rõ khóa và điều kiện nối để người đọc biết chính xác quan hệ nào đang được dùng.

## 4. Các kiểu JOIN thường dùng

### 4.1. INNER JOIN

**INNER JOIN** chỉ giữ các cặp hàng có liên hệ thỏa điều kiện nối. Nếu một khách hàng không có đơn hàng, khách hàng đó không xuất hiện trong kết quả:

~~~sql
SELECT c.customer_id, c.name, o.order_id
FROM customers AS c
INNER JOIN orders AS o
    ON o.customer_id = c.customer_id;
~~~

Kiểu nối này phù hợp khi câu hỏi chỉ quan tâm các đối tượng có quan hệ khớp ở cả hai phía, ví dụ danh sách đơn hàng cùng thông tin khách hàng tương ứng.

Trong mô hình toán học, quan hệ thường được định nghĩa theo ngữ nghĩa tập hợp: một bộ giống hệt bộ khác chỉ xuất hiện một lần. SQL thực tế thường giữ ngữ nghĩa đa tập (bag/multiset), nghĩa là các hàng giống nhau vẫn có thể xuất hiện nhiều lần. JOIN cũng giữ số lần xuất hiện theo phép ghép. Vì vậy, hai hàng kết quả trông giống hệt nhau chưa chắc là lỗi; chúng có thể bắt nguồn từ hai sự kiện hoặc hai liên kết khác nhau.

Không nên mặc định JOIN tự loại bỏ trùng lặp. Nếu hợp đồng yêu cầu tập giá trị duy nhất, hãy xác định rõ khóa hoặc dùng **DISTINCT** ở đúng cấp độ. Trước khi loại trùng, cần hiểu vì sao hàng được lặp và liệu các lần xuất hiện có mang ý nghĩa nghiệp vụ hay không.

### 4.2. LEFT OUTER JOIN

**LEFT JOIN** giữ tất cả hàng ở phía trái. Nếu không tìm được hàng tương ứng ở phía phải, các cột của phía phải được điền **NULL**:

~~~sql
SELECT c.customer_id, c.name, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id;
~~~

Truy vấn này giữ cả khách hàng chưa từng đặt hàng. Với họ, **order_id** trong kết quả là **NULL**. Đây là cách biểu đạt câu hỏi “liệt kê mọi khách hàng và các đơn hàng nếu có”.

### 4.3. RIGHT và FULL OUTER JOIN

**RIGHT JOIN** giữ mọi hàng của quan hệ bên phải và bổ sung các cột **NULL** ở phía trái khi không có hàng khớp. Có thể đổi vị trí hai quan hệ và dùng LEFT JOIN để diễn đạt cùng ý nghĩa.

**FULL OUTER JOIN** giữ các hàng khớp và cả những hàng không khớp ở cả hai phía. Các cột của phía không có hàng tương ứng được điền **NULL**. Kiểu nối này hữu ích khi đối chiếu hai nguồn dữ liệu để tìm cả bản ghi chỉ có ở nguồn thứ nhất lẫn bản ghi chỉ có ở nguồn thứ hai. Mức hỗ trợ cú pháp có thể khác nhau giữa các hệ quản trị.

### 4.4. CROSS JOIN

**CROSS JOIN** tạo tích Descartes giữa hai quan hệ, không có điều kiện nối:

~~~sql
SELECT s.size_name, c.color_name
FROM sizes AS s
CROSS JOIN colors AS c;
~~~

Ví dụ này tạo mọi tổ hợp kích cỡ và màu sắc. Nếu một bảng có 4 hàng và bảng kia có 6 hàng, kết quả có 24 hàng. CROSS JOIN hữu ích khi cần sinh mọi tổ hợp, nhưng có thể làm tăng số hàng rất nhanh.

### 4.5. SELF JOIN

**SELF JOIN** là nối một quan hệ với chính nó bằng hai bí danh khác nhau. Ví dụ, bảng nhân viên có cột **manager_id** tham chiếu đến **employee_id**:

~~~sql
SELECT
    e.employee_id,
    e.employee_name,
    m.employee_name AS manager_name
FROM employees AS e
LEFT JOIN employees AS m
    ON e.manager_id = m.employee_id;
~~~

Hai bí danh **e** và **m** đại diện cho hai vai trò khác nhau của cùng một quan hệ: nhân viên và quản lý. LEFT JOIN giữ cả nhân viên chưa được gán quản lý, chẳng hạn người đứng đầu tổ chức.

## 5. Biểu diễn quan hệ nhiều-nhiều

Một quan hệ nhiều-nhiều thường không thể biểu diễn đầy đủ bằng một cột khóa ngoại đơn ở một phía. Ta dùng **quan hệ kết hợp** (associative/junction table) để lưu từng liên kết.

Ví dụ, một sinh viên có thể học nhiều môn và một môn có nhiều sinh viên. Mô hình gồm:

~~~text
STUDENTS(student_id, student_name)
COURSES(course_id, course_name)
ENROLLMENTS(student_id, course_id, enrolled_at, grade)
~~~

Trong đó **ENROLLMENTS** là quan hệ kết hợp. Khóa chính có thể là **(student_id, course_id)** nếu mỗi sinh viên chỉ được ghi danh một lần vào mỗi môn. Hai khóa ngoại tham chiếu đến **STUDENTS** và **COURSES**.

~~~sql
CREATE TABLE enrollments (
    student_id  BIGINT NOT NULL REFERENCES students(student_id),
    course_id   BIGINT NOT NULL REFERENCES courses(course_id),
    enrolled_at TIMESTAMP NOT NULL,
    grade       DECIMAL(5, 2),
    PRIMARY KEY (student_id, course_id)
);
~~~

Thuộc tính **enrolled_at** và **grade** thuộc về chính mối liên hệ ghi danh, không phải riêng sinh viên hay môn học. Đây là lý do quan hệ kết hợp thường có dữ liệu riêng.

Để lấy danh sách sinh viên cùng môn học:

~~~sql
SELECT
    s.student_id,
    s.student_name,
    c.course_id,
    c.course_name,
    e.enrolled_at,
    e.grade
FROM enrollments AS e
JOIN students AS s
    ON s.student_id = e.student_id
JOIN courses AS c
    ON c.course_id = e.course_id;
~~~

Nếu một sinh viên có ba lượt ghi danh và mỗi lượt thuộc một môn khác nhau, kết quả có ba hàng cho sinh viên đó. Nếu nghiệp vụ cho phép học lại cùng môn nhiều lần, khóa ghép trên không còn phù hợp; cần thêm **attempt_no** hoặc **enrollment_id** vào khóa để phân biệt các lần ghi danh.

## 6. Semi join và anti join: kiểm tra có hoặc không có liên hệ

Không phải lúc nào ta cũng cần lấy cột từ cả hai phía. Đôi khi chỉ cần xác định một bản ghi có ít nhất một liên hệ hay không.

### 6.1. EXISTS và semi join

Yêu cầu “tìm khách hàng đã có ít nhất một đơn hàng” chỉ cần giữ khách hàng có đơn phù hợp:

~~~sql
SELECT c.customer_id, c.name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
~~~

Đây là cách biểu đạt semi join. Mỗi khách hàng chỉ xuất hiện một lần, bất kể có một hay nhiều đơn hàng, vì truy vấn kiểm tra sự tồn tại thay vì ghép tất cả đơn hàng vào kết quả.

### 6.2. NOT EXISTS và anti join

Yêu cầu “tìm khách hàng chưa có đơn hàng” có thể biểu đạt bằng:

~~~sql
SELECT c.customer_id, c.name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
~~~

Đây là anti join: chọn hàng ở phía trái không có hàng tương ứng ở phía phải.

Có thể dùng LEFT JOIN rồi lọc cột khóa phía phải là **NULL**, nhưng NOT EXISTS thường diễn đạt ý định rõ hơn:

~~~sql
SELECT c.customer_id, c.name
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL;
~~~

Không nên thay NOT EXISTS bằng NOT IN một cách máy móc nếu tập con có thể chứa **NULL**. Quy tắc ba giá trị của SQL có thể khiến biểu thức NOT IN đánh giá thành UNKNOWN và loại kết quả ngoài dự kiến. Khi dữ liệu có khả năng NULL, cần hiểu rõ ngữ nghĩa hoặc dùng NOT EXISTS.

## 7. Điều kiện nối, NULL và vị trí đặt bộ lọc

### 7.1. ON và WHERE có vai trò khác nhau với outer join

Với INNER JOIN, nhiều điều kiện có thể được đặt trong ON hoặc WHERE mà vẫn cho cùng tập hàng nếu không có khác biệt về biểu thức. Với OUTER JOIN, vị trí điều kiện có thể làm thay đổi kết quả.

Giả sử muốn liệt kê mọi khách hàng cùng các đơn đã thanh toán nếu có. Cách viết sau giữ khách hàng không có đơn đã thanh toán:

~~~sql
SELECT c.customer_id, c.name, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID';
~~~

Điều kiện trạng thái nằm trong ON, nên chỉ những đơn đã thanh toán mới được xem là hàng khớp; khách hàng không có đơn phù hợp vẫn được giữ.

Nếu viết:

~~~sql
SELECT c.customer_id, c.name, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
~~~

thì hàng không có đơn tương ứng nhận **NULL** ở **o.status**, và điều kiện WHERE không đánh giá là TRUE. Những khách hàng không có đơn đã thanh toán bị loại. Kết quả khi đó gần với INNER JOIN đối với điều kiện trạng thái.

Quy tắc đọc là: **ON xác định điều kiện ghép; WHERE lọc các hàng sau khi phép nối đã tạo kết quả theo ngữ nghĩa của kiểu JOIN**. Với outer join, cần suy nghĩ về hàng được bổ sung NULL trước khi đặt bộ lọc.

### 7.2. NULL không bằng NULL

Trong SQL, phép so sánh **NULL = NULL** không trả về TRUE mà trả về UNKNOWN. Vì thế, hai hàng có giá trị **NULL** ở cột nối không tự động khớp nhau khi dùng dấu bằng.

Nếu nghiệp vụ xem hai giá trị thiếu là cùng một trạng thái, cần biểu đạt chính sách đó rõ ràng bằng toán tử so sánh NULL-safe mà hệ quản trị hỗ trợ, hoặc bằng điều kiện riêng. Không nên mặc định mọi engine đều có cùng cú pháp hoặc cùng hành vi mở rộng.

### 7.3. Nối theo nhiều thuộc tính

Nếu một định danh chỉ duy nhất trong phạm vi tổ chức, cần nối theo cả mã tổ chức và mã định danh:

~~~sql
SELECT *
FROM source_a AS a
JOIN source_b AS b
    ON a.tenant_id = b.tenant_id
   AND a.external_id = b.external_id;
~~~

Nếu chỉ nối bằng **external_id**, các bản ghi thuộc hai tổ chức khác nhau có thể bị ghép nhầm. Điều kiện nối phải dùng đủ các thuộc tính xác định quan hệ.

## 8. Kiểm soát số hàng và tránh nhân bản dữ liệu ngoài ý muốn

JOIN có thể làm số hàng tăng lên. Đây là hệ quả của lực lượng quan hệ, nhưng cũng là nguồn gây sai số phổ biến khi tổng hợp.

Giả sử một đơn hàng có ba dòng hàng và hai lần thanh toán. Nếu nối trực tiếp **ORDERS**, **ORDER_ITEMS** và **PAYMENTS** bằng **order_id**, mỗi dòng hàng có thể ghép với mỗi lần thanh toán. Kết quả có sáu hàng cho một đơn. Nếu sau đó cộng số tiền của dòng hàng, tổng sẽ bị nhân đôi; nếu cộng số tiền thanh toán, tổng cũng bị nhân ba.

Ví dụ mô hình:

~~~text
ORDERS(order_id, customer_id)
ORDER_ITEMS(order_id, line_no, line_amount)
PAYMENTS(payment_id, order_id, payment_amount)
~~~

Nếu cần tổng tiền hàng và tổng tiền đã thanh toán theo từng đơn, nên tổng hợp từng quan hệ con trước rồi mới nối:

~~~sql
WITH item_totals AS (
    SELECT order_id, SUM(line_amount) AS items_total
    FROM order_items
    GROUP BY order_id
),
payment_totals AS (
    SELECT order_id, SUM(payment_amount) AS paid_total
    FROM payments
    GROUP BY order_id
)
SELECT
    o.order_id,
    COALESCE(i.items_total, 0) AS items_total,
    COALESCE(p.paid_total, 0) AS paid_total
FROM orders AS o
LEFT JOIN item_totals AS i
    ON i.order_id = o.order_id
LEFT JOIN payment_totals AS p
    ON p.order_id = o.order_id;
~~~

Mỗi CTE tạo tối đa một hàng cho mỗi đơn hàng, nhờ vậy hai tổng không nhân bản lẫn nhau. **COALESCE** ở đây biểu đạt quy tắc hiển thị tổng bằng 0 khi không có dòng hàng hoặc thanh toán; nếu nghiệp vụ cần phân biệt “không có dữ liệu” với “tổng bằng 0”, không nên thay **NULL** bằng 0.

Một số câu hỏi nên đặt ra trước khi tổng hợp sau JOIN:

- Một hàng kết quả đại diện cho thực thể nào: khách hàng, đơn hàng, dòng hàng hay lần thanh toán?
- Khóa của cấp độ kết quả là gì?
- Mỗi phía có thể có bao nhiêu hàng cho một khóa?
- Phép nối có thể tạo nhiều hàng cho cùng một thực thể không?
- Tổng hợp đang đếm hoặc cộng giá trị ở cấp độ nào?

Nếu không trả lời được các câu hỏi này, kết quả SUM hoặc COUNT có nguy cơ sai dù cú pháp truy vấn hợp lệ.

## 9. Đối chiếu hai tập dữ liệu và phát hiện liên kết thiếu

Khi tích hợp dữ liệu từ nhiều hệ thống, có thể xuất hiện:

- Bản ghi ở nguồn A không có đối tượng tương ứng ở nguồn B.
- Nhiều bản ghi nguồn A cùng khớp một bản ghi nguồn B ngoài dự kiến.
- Một khóa nghiệp vụ được định dạng khác nhau giữa các nguồn.
- Một đối tượng đã bị xóa hoặc đổi mã ở hệ thống nguồn.
- Hai nguồn dùng quy tắc định danh hoặc thời điểm cập nhật khác nhau.

FULL OUTER JOIN có thể giúp đối chiếu hai danh sách khóa:

~~~sql
SELECT
    a.external_id AS id_in_a,
    b.external_id AS id_in_b
FROM source_a AS a
FULL OUTER JOIN source_b AS b
    ON a.external_id = b.external_id
WHERE a.external_id IS NULL
   OR b.external_id IS NULL;
~~~

Kết quả cho biết các khóa chỉ có ở một phía, theo điều kiện nối đã chọn. Trong hệ thống không hỗ trợ FULL OUTER JOIN, có thể biểu đạt bằng hai nhánh anti join kết hợp bằng UNION ALL.

Trước khi kết luận hai bản ghi không khớp, cần chuẩn hóa khóa theo quy tắc được chấp nhận: khoảng trắng, chữ hoa/thường, tiền tố, mã vùng hoặc định dạng số. Tuy nhiên, chuẩn hóa cũng có thể làm hai định danh khác nhau trở thành giống nhau. Quy tắc chuẩn hóa phải có chủ sở hữu nghiệp vụ và được kiểm thử bằng các trường hợp xung đột.

## 10. Từ quan hệ dữ liệu đến cách engine thực thi

Truy vấn khai báo cho biết quan hệ nào cần kết hợp và điều kiện nào xác định cặp hàng phù hợp. Bộ tối ưu của hệ quản trị cơ sở dữ liệu có thể chọn nhiều chiến lược thực thi:

- **Nested loop join:** với mỗi hàng một phía, tìm các hàng phù hợp ở phía còn lại. Có thể hiệu quả khi một phía nhỏ hoặc phía kia có chỉ mục phù hợp.
- **Hash join:** xây dựng cấu trúc băm từ một phía rồi dò các hàng phía kia. Thường phù hợp với equi-join trên tập dữ liệu đủ lớn khi có tài nguyên bộ nhớ thích hợp.
- **Sort-merge join:** sắp xếp hai phía theo khóa nối rồi ghép các vùng khóa tương ứng. Có thể hữu ích khi dữ liệu đã có thứ tự hoặc khi cần xử lý lượng dữ liệu lớn theo luồng.

Đây là các chiến lược phổ biến, không phải lời hứa rằng mọi engine đều chọn cùng một chiến lược. Kế hoạch thực thi còn phụ thuộc vào thống kê, chỉ mục, phân vùng, kích thước dữ liệu, điều kiện lọc và giới hạn tài nguyên.

Người viết truy vấn nên mô tả đúng quan hệ và điều kiện trước. Sau đó có thể xem kế hoạch thực thi để đánh giá chi phí. Nếu truy vấn chậm, hãy kiểm tra khóa nối có kiểu dữ liệu tương thích không, điều kiện có dùng được chỉ mục không, thống kê có cập nhật không và phép nối có tạo số hàng lớn ngoài dự kiến không.

Không nên thêm DISTINCT chỉ để che số hàng bị nhân lên do điều kiện nối sai. DISTINCT có thể loại những hàng trùng hoàn toàn trong kết quả, nhưng không sửa được phép nối sai hoặc phép SUM đã bị nhân bản trước đó.

## 11. Biểu diễn quan hệ ngoài bảng quan hệ

Quan hệ giữa các tập dữ liệu không chỉ xuất hiện trong SQL. Các mô hình và công cụ khác cũng cần biểu diễn liên hệ:

- **Đối tượng trong ứng dụng:** một đối tượng đơn hàng có thể tham chiếu khách hàng qua mã hoặc qua tham chiếu đối tượng. Khi nạp dữ liệu, cần quyết định nạp lười, nạp sẵn hay truy vấn riêng để tránh truy vấn lặp theo từng hàng.
- **JSON và API:** một tài liệu có thể nhúng đối tượng con hoặc chỉ chứa định danh để tham chiếu tài nguyên khác. Nhúng phù hợp với dữ liệu con có vòng đời gắn chặt và thường được đọc cùng; tham chiếu phù hợp khi đối tượng được dùng chung hoặc cập nhật độc lập.
- **Đồ thị:** nút biểu diễn thực thể, cạnh biểu diễn quan hệ có hướng hoặc không hướng. Cạnh có thể mang thuộc tính như thời điểm, vai trò hay trọng số.
- **DSL và mô hình dữ liệu:** một khai báo có thể mô tả thực thể, khóa, quan hệ và lực lượng; công cụ sinh schema, truy vấn hoặc kiểm tra ràng buộc từ mô hình đó.

Ví dụ, trong đồ thị xã hội, quan hệ “người A theo dõi người B” có hướng. Nếu lưu thành cạnh, cần xác định cạnh A → B khác với B → A. Trong bảng quan hệ, điều này có thể được biểu diễn bằng **FOLLOWS(follower_id, followee_id, created_at)**. Hai cách biểu diễn khác nhau nhưng có thể cùng mô tả một mối liên hệ nghiệp vụ.

Khi chọn mô hình, cần cân nhắc cách truy vấn thường gặp, vòng đời dữ liệu, tính nhất quán, khả năng cập nhật và quy mô liên kết. Không có một kiểu biểu diễn duy nhất phù hợp với mọi quan hệ.

## 12. Kiểm thử và xác minh quan hệ

Ràng buộc quan hệ nên được kiểm tra cả ở mức cấu trúc lẫn kết quả truy vấn.

**Kiểm tra khóa duy nhất:** không có hai hàng cùng khóa ứng viên. Có thể dùng PRIMARY KEY hoặc UNIQUE trong cơ sở dữ liệu, hoặc truy vấn GROUP BY/HAVING để phát hiện dữ liệu đã nhập sai.

~~~sql
SELECT customer_id, COUNT(*) AS occurrences
FROM customers
GROUP BY customer_id
HAVING COUNT(*) > 1;
~~~

**Kiểm tra tham chiếu mồ côi:** tìm khóa ngoại không có bản ghi cha tương ứng:

~~~sql
SELECT o.order_id, o.customer_id
FROM orders AS o
LEFT JOIN customers AS c
    ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL;
~~~

**Kiểm tra lực lượng quan hệ:** nếu mỗi đơn hàng phải thuộc đúng một khách hàng, hãy kiểm tra khóa khách hàng không thiếu và tham chiếu hợp lệ. Nếu mỗi hồ sơ chỉ được gắn với tối đa một người dùng, hãy kiểm tra UNIQUE trên khóa tham chiếu.

**Kiểm tra số hàng sau JOIN:** so sánh số khóa phân biệt trước và sau nối, hoặc đếm số hàng theo khóa của thực thể mà kết quả đại diện. Số hàng tăng không tự động là lỗi; cần so với lực lượng quan hệ được đặc tả.

**Kiểm tra tính đầy đủ:** nếu truy vấn phải giữ mọi khách hàng, đối chiếu danh sách khóa khách hàng đầu vào với danh sách khóa trong kết quả. Một INNER JOIN có thể vô tình loại khách hàng không có đơn hàng.

**Kiểm tra phép tổng hợp:** so sánh tổng trước và sau nối trên bộ dữ liệu nhỏ có quan hệ một-nhiều và nhiều-nhiều. Dữ liệu kiểm thử nên có một đơn với nhiều dòng hàng và nhiều thanh toán để phát hiện nhân bản.

Các bất biến thường hữu ích:

- Mọi khóa ngoại không rỗng đều tham chiếu đến một khóa tồn tại.
- Mỗi khóa chính xuất hiện đúng một lần.
- Số hàng của bảng quan hệ kết hợp không vượt quá các giới hạn nghiệp vụ đã đặt ra.
- Mỗi thực thể chỉ xuất hiện đúng số lần phù hợp với cấp độ của kết quả.
- Tổng tiền không thay đổi ngoài dự kiến khi thêm một quan hệ không liên quan.

## 13. Những lỗi thường gặp khi kết nối dữ liệu

**Nối bằng cột cùng tên thay vì cùng ý nghĩa.** Hai cột **code** có thể là mã nội bộ ở hai hệ thống khác nhau. Cần xác nhận miền định danh và quy tắc ánh xạ.

**Bỏ sót một phần khóa ghép.** Chỉ nối theo một thành phần có thể ghép chéo những bản ghi thuộc các phạm vi khác nhau.

**Nhầm INNER JOIN với LEFT JOIN.** INNER JOIN loại các hàng không có liên hệ; LEFT JOIN giữ hàng phía trái và điền NULL cho phía phải. Chọn sai kiểu nối làm thay đổi tính đầy đủ.

**Đặt bộ lọc sai vị trí trong OUTER JOIN.** Điều kiện ở WHERE có thể loại các hàng được bổ sung NULL, khiến kết quả không còn giữ phía ngoài như mong muốn.

**Cộng hoặc đếm sau phép nối làm nhân bản hàng.** Khi nhiều quan hệ con cùng có nhiều hàng cho một thực thể cha, hãy cân nhắc tổng hợp riêng từng phía trước khi nối.

**Dùng DISTINCT để che lỗi.** DISTINCT không sửa điều kiện nối sai và có thể xóa những bản ghi trùng hợp lệ.

**Bỏ qua NULL và bản ghi mồ côi.** Không có hàng khớp có thể do quan hệ không tồn tại, khóa bị thiếu, sai định dạng hoặc dữ liệu đến chưa đồng bộ. Cần xác định nguyên nhân thay vì tự động loại bỏ.

**Giả định thứ tự kết quả.** JOIN không bảo đảm thứ tự. Nếu đầu ra cần sắp xếp, phải có ORDER BY với đủ tiêu chí.

## 14. Kết luận

Kết nối dữ liệu là việc biểu diễn đúng các mối liên hệ giữa những tập bản ghi. Hãy bắt đầu từ lược đồ, khóa, ràng buộc tham chiếu và lực lượng quan hệ; sau đó chọn kiểu JOIN phù hợp với câu hỏi về tính khớp và tính đầy đủ. Với quan hệ nhiều-nhiều, dùng quan hệ kết hợp; khi chỉ cần kiểm tra có hoặc không có liên hệ, cân nhắc EXISTS hoặc NOT EXISTS.

Đặc tả nối tốt phải làm rõ điều kiện ghép, cách xử lý NULL, số hàng dự kiến, cấp độ của kết quả và quy tắc tổng hợp. Khi những điểm này rõ ràng, SQL hoặc công cụ khai báo khác có thể diễn đạt quan hệ chính xác, còn engine có thể tối ưu chiến lược thực thi mà vẫn giữ đúng ý nghĩa dữ liệu.
