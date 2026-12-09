# JOIN, điều kiện kết nối và các dạng quan hệ tùy chọn

Trong SQL, dữ liệu thường được chia thành nhiều bảng để mỗi bảng mô tả một loại thực thể hoặc sự kiện. Khi cần trả lời một câu hỏi đi qua nhiều bảng, ta dùng **JOIN** để kết hợp các dòng theo điều kiện liên hệ. Câu truy vấn mô tả kết quả cần lấy; hệ quản trị cơ sở dữ liệu quyết định cách tìm và ghép các dòng đó.

Hiểu JOIN không chỉ là nhớ cú pháp INNER JOIN hay LEFT JOIN. Trước khi viết truy vấn, cần hiểu hai bảng liên hệ theo khóa nào, quan hệ có dạng một-một, một-nhiều hay nhiều-nhiều, một dòng có thể không có dòng tương ứng hay không, và điều gì sẽ xảy ra khi giá trị kết nối là NULL.

Bài này đi từ mô hình quan hệ giữa các bảng đến điều kiện ON, các dạng JOIN, vị trí đặt điều kiện lọc, các mẫu truy vấn thường gặp, cách đọc kết quả và cách kiểm tra truy vấn đúng.

## 1. Vì sao cần JOIN?

Giả sử hệ thống bán hàng lưu khách hàng và đơn hàng ở hai bảng riêng:

**Customer**

| customer_id | full_name |
|---:|---|
| 101 | Nguyễn An |
| 102 | Trần Bình |
| 103 | Lê Chi |

**Orders**

| order_id | customer_id | total_amount | status |
|---:|---:|---:|---|
| 5001 | 101 | 250000 | PAID |
| 5002 | 101 | 400000 | PENDING |
| 5003 | 102 | 800000 | PAID |
| 5004 | 999 | 120000 | PAID |

Nếu cần xem tên khách hàng cùng mã đơn và số tiền, ta phải kết hợp hai bảng. Orders.customer_id đóng vai trò khóa ngoại tham chiếu Customer.customer_id.

~~~sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id,
    o.total_amount
FROM Customer AS c
JOIN Orders AS o
    ON o.customer_id = c.customer_id;
~~~

Kết quả:

| customer_id | full_name | order_id | total_amount |
|---:|---|---:|---:|
| 101 | Nguyễn An | 5001 | 250000 |
| 101 | Nguyễn An | 5002 | 400000 |
| 102 | Trần Bình | 5003 | 800000 |

Đơn hàng 5004 không xuất hiện vì không có khách hàng 999 trong Customer và truy vấn đang dùng INNER JOIN. Khách hàng 103 cũng không xuất hiện vì chưa có đơn hàng khớp. Dòng 5004 được cố ý đưa vào ví dụ để minh họa dữ liệu mồ côi; nếu khóa ngoại được khai báo và thực thi trong cơ sở dữ liệu, dòng này sẽ bị từ chối khi ghi.

~~~mermaid
flowchart LR
    C["Customer"] -->|"customer_id"| J["JOIN theo điều kiện"]
    O["Orders"] -->|"customer_id"| J
    J --> R["Các cặp dòng khớp"]
~~~

JOIN là phép kết hợp dữ liệu theo một điều kiện. Điều kiện đó thường so sánh khóa chính với khóa ngoại, nhưng cũng có thể là điều kiện trên nhiều cột, khoảng giá trị hoặc một biểu thức khác.

## 2. Mô hình quan hệ trước khi viết JOIN

JOIN đúng phụ thuộc vào việc hiểu cấu trúc dữ liệu và cardinality giữa các bảng.

### 2.1. Một-một (one-to-one)

Một dòng ở bảng A liên hệ với tối đa một dòng ở bảng B và ngược lại. Ví dụ, mỗi tài khoản người dùng có tối đa một hồ sơ mở rộng. Quan hệ này thường được bảo đảm bằng cách đặt khóa ngoại kèm ràng buộc UNIQUE, hoặc dùng chung khóa chính.

~~~sql
SELECT u.user_id, u.username, p.display_name
FROM Users AS u
JOIN UserProfile AS p
    ON p.user_id = u.user_id;
~~~

Nếu quan hệ thực sự là một-một, mỗi user khớp tối đa một profile. Tuy nhiên, cú pháp JOIN không tự bảo đảm điều đó; ràng buộc dữ liệu mới là nơi thực thi tính duy nhất.

### 2.2. Một-nhiều (one-to-many)

Một dòng ở bảng cha có thể liên hệ với nhiều dòng ở bảng con. Ví dụ, một khách hàng có nhiều đơn hàng:

~~~mermaid
flowchart TD
    C["Customer 101"] --> O1["Order 5001"]
    C --> O2["Order 5002"]
    C --> O3["Order 5005"]
~~~

Khi JOIN, thông tin khách hàng được lặp lại trên mỗi dòng đơn hàng phù hợp. Đây là kết quả tự nhiên của quan hệ một-nhiều, không phải lỗi trùng dữ liệu.

### 2.3. Nhiều-nhiều (many-to-many)

Một dòng ở A có thể liên hệ với nhiều dòng ở B, đồng thời một dòng ở B cũng có thể liên hệ với nhiều dòng ở A. Ví dụ, sinh viên đăng ký nhiều môn học và mỗi môn có nhiều sinh viên.

Quan hệ này thường được biểu diễn bằng bảng kết hợp:

**Student**

| student_id | student_name |
|---:|---|
| 1 | An |
| 2 | Bình |

**Course**

| course_id | course_name |
|---:|---|
| 10 | Cơ sở dữ liệu |
| 20 | Lập trình |

**Enrollment**

| student_id | course_id | enrolled_at |
|---:|---:|---|
| 1 | 10 | 2026-09-01 |
| 1 | 20 | 2026-09-02 |
| 2 | 10 | 2026-09-01 |

Ta JOIN qua Enrollment:

~~~sql
SELECT
    s.student_name,
    c.course_name,
    e.enrolled_at
FROM Student AS s
JOIN Enrollment AS e
    ON e.student_id = s.student_id
JOIN Course AS c
    ON c.course_id = e.course_id;
~~~

Bảng kết hợp có thể chứa thêm thuộc tính của chính mối quan hệ, như thời điểm đăng ký, điểm số hoặc trạng thái. Thông thường, cặp (student_id, course_id) được đặt làm khóa chính hoặc khóa duy nhất nếu mỗi sinh viên chỉ đăng ký một lần cho mỗi môn.

### 2.4. Cardinality quyết định hình dạng kết quả

Trước khi JOIN, hãy xác định mỗi dòng bên trái có thể khớp bao nhiêu dòng bên phải:

| Quan hệ | Số dòng khớp điển hình | Ảnh hưởng đến kết quả |
|---|---|---|
| Một-một | 0 hoặc 1 | Mỗi dòng bên trái tạo tối đa một cặp |
| Một-nhiều | 0 đến nhiều | Dòng bên trái có thể lặp theo số dòng bên phải |
| Nhiều-nhiều | 0 đến nhiều ở cả hai phía | Có thể tạo nhiều tổ hợp kết hợp |

Nếu không hiểu cardinality, một truy vấn có thể nhân số dòng ngoài dự kiến, làm sai tổng tiền, số lượng hoặc báo cáo.

## 3. Điều kiện kết nối: ON

ON mô tả điều kiện để hai dòng được xem là khớp nhau. Điều kiện phổ biến nhất là so sánh khóa ngoại với khóa được tham chiếu:

~~~sql
SELECT ...
FROM Orders AS o
JOIN Customer AS c
    ON o.customer_id = c.customer_id;
~~~

### 3.1. Kết nối bằng một thuộc tính

Khi hai bảng liên hệ qua một khóa đơn, điều kiện thường chỉ có một phép so sánh bằng. Cần kiểm tra hai phía có cùng ý nghĩa và kiểu dữ liệu tương thích. Không nên nối các cột chỉ vì tên giống nhau; phải xác nhận chúng đại diện cho cùng một định danh.

### 3.2. Kết nối bằng nhiều thuộc tính

Một số quan hệ dùng khóa ghép. Ví dụ, bảng giá theo sản phẩm và khu vực có thể có khóa (product_id, region_id):

~~~sql
SELECT p.product_id, p.name, pr.price
FROM Product AS p
JOIN ProductRegionPrice AS pr
    ON pr.product_id = p.product_id
   AND pr.region_id = 'VN-SOUTH';
~~~

Khi quan hệ thực sự dựa trên hai thuộc tính, cần đưa đủ điều kiện vào ON. Bỏ sót một phần khóa có thể ghép nhầm dòng và tạo tích tổ hợp lớn.

### 3.3. Kết nối bằng điều kiện không phải phép bằng

JOIN cũng có thể dùng điều kiện khoảng hoặc bất đẳng thức. Ví dụ, ghép giao dịch với bảng bậc phí:

~~~sql
SELECT t.transaction_id, f.fee_rate
FROM Transactions AS t
JOIN FeeBand AS f
    ON t.amount >= f.min_amount
   AND t.amount < f.max_amount;
~~~

Mẫu này chỉ an toàn nếu các khoảng phí được thiết kế không chồng lấn và bao phủ đúng miền giao dịch. Nếu một giao dịch khớp nhiều bậc, JOIN tạo nhiều dòng và có thể làm sai phép tính sau đó.

### 3.4. Tránh nối thiếu điều kiện

Nếu viết nhiều bảng trong FROM mà không có điều kiện liên hệ, kết quả có thể là tích Descartes. Với hai bảng có lần lượt 100 và 200 dòng, tích Descartes có thể tạo 20.000 cặp dòng.

Trong SQL hiện đại, nên viết rõ CROSS JOIN khi thật sự muốn tích Descartes và dùng JOIN ... ON cho quan hệ kết nối. Cách viết tường minh giúp người đọc nhận ra ý định và dễ phát hiện thiếu điều kiện.

## 4. INNER JOIN

INNER JOIN chỉ giữ các cặp dòng thỏa điều kiện ON. Từ khóa INNER có thể được lược bỏ; JOIN mặc định là inner join.

~~~sql
SELECT c.customer_id, c.full_name, o.order_id
FROM Customer AS c
INNER JOIN Orders AS o
    ON o.customer_id = c.customer_id;
~~~

Khách hàng chưa có đơn hàng không xuất hiện. Đơn hàng có customer_id không tìm thấy khách hàng cũng không xuất hiện.

Dùng INNER JOIN khi yêu cầu nghiệp vụ chỉ quan tâm các đối tượng có quan hệ khớp ở cả hai phía, chẳng hạn danh sách đơn hàng kèm thông tin khách hàng hợp lệ.

## 5. OUTER JOIN và quan hệ tùy chọn

Trong mô hình dữ liệu, một quan hệ có thể là bắt buộc hoặc tùy chọn. Một khách hàng có thể chưa có đơn hàng; một nhân viên có thể chưa được gán phòng ban; một đơn hàng có thể chưa có mã vận chuyển. Khi cần giữ dòng ở một phía dù không có dòng khớp phía kia, dùng OUTER JOIN.

### 5.1. LEFT JOIN (LEFT OUTER JOIN)

LEFT JOIN giữ tất cả dòng của bảng bên trái. Nếu không tìm thấy dòng bên phải, các cột từ bảng bên phải được điền NULL.

~~~sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id,
    o.total_amount
FROM Customer AS c
LEFT JOIN Orders AS o
    ON o.customer_id = c.customer_id;
~~~

Kết quả có khách hàng 103 dù chưa có đơn hàng. Các cột order_id và total_amount của dòng đó là NULL.

~~~mermaid
flowchart LR
    A["LEFT: tất cả dòng bên trái"] --> B["Ghép dòng bên phải nếu khớp"]
    B --> C["Không khớp: cột bên phải = NULL"]
    C --> D["Kết quả vẫn giữ dòng bên trái"]
~~~

LEFT JOIN phù hợp khi cần lập báo cáo cho toàn bộ thực thể chính, kể cả những thực thể chưa có dữ liệu liên quan.

### 5.2. RIGHT JOIN (RIGHT OUTER JOIN)

RIGHT JOIN giữ tất cả dòng của bảng bên phải, bổ sung NULL cho cột bên trái khi không có dòng khớp.

~~~sql
SELECT c.customer_id, c.full_name, o.order_id
FROM Customer AS c
RIGHT JOIN Orders AS o
    ON o.customer_id = c.customer_id;
~~~

Truy vấn này giữ mọi đơn hàng, kể cả đơn 5004 có customer_id không khớp. Trong thực tế, có thể viết lại bằng cách đảo thứ tự bảng và dùng LEFT JOIN để giữ hướng đọc nhất quán.

### 5.3. FULL OUTER JOIN

FULL OUTER JOIN giữ mọi dòng của cả hai phía:

- Dòng khớp được ghép thành một dòng kết quả.
- Dòng chỉ có ở bên trái vẫn được giữ và cột bên phải là NULL.
- Dòng chỉ có ở bên phải vẫn được giữ và cột bên trái là NULL.

~~~sql
SELECT c.customer_id, c.full_name, o.order_id, o.customer_id AS order_customer_id
FROM Customer AS c
FULL OUTER JOIN Orders AS o
    ON o.customer_id = c.customer_id;
~~~

FULL OUTER JOIN hữu ích khi đối soát hai nguồn dữ liệu, tìm bản ghi thiếu ở một phía hoặc so sánh hai tập dữ liệu. Một số hệ quản trị không hỗ trợ trực tiếp cú pháp này; khi đó cần dùng cách viết thay thế phù hợp và kiểm tra kỹ quy tắc loại trùng.

### 5.4. So sánh các dạng JOIN chính

| Dạng JOIN | Dòng khớp | Dòng không khớp bên trái | Dòng không khớp bên phải |
|---|---|---|---|
| INNER JOIN | Giữ | Loại | Loại |
| LEFT JOIN | Giữ | Giữ, cột phải NULL | Loại |
| RIGHT JOIN | Giữ | Loại | Giữ, cột trái NULL |
| FULL OUTER JOIN | Giữ | Giữ, cột phải NULL | Giữ, cột trái NULL |

Điểm cần chọn là phía nào phải được giữ đầy đủ khi không có quan hệ tương ứng.

## 6. CROSS JOIN và SELF JOIN

### 6.1. CROSS JOIN

CROSS JOIN tạo mọi tổ hợp giữa dòng bên trái và dòng bên phải. Nếu bảng A có m dòng và bảng B có n dòng, kết quả có m × n dòng.

~~~sql
SELECT s.size_name, c.color_name
FROM Size AS s
CROSS JOIN Color AS c;
~~~

Ví dụ, kết hợp mọi kích cỡ với mọi màu để tạo danh sách biến thể sản phẩm. CROSS JOIN hữu ích khi muốn tạo tổ hợp có chủ đích. Nếu không có chủ đích đó, hãy kiểm tra điều kiện JOIN bị thiếu.

### 6.2. SELF JOIN

SELF JOIN là nối một bảng với chính nó bằng hai alias khác nhau. Ví dụ, bảng Employee có manager_id tham chiếu employee_id trong cùng bảng:

| employee_id | employee_name | manager_id |
|---:|---|---:|
| 1 | Lan | NULL |
| 2 | Minh | 1 |
| 3 | Huy | 1 |
| 4 | Mai | 2 |

Truy vấn lấy nhân viên và quản lý trực tiếp:

~~~sql
SELECT
    e.employee_name AS employee,
    m.employee_name AS manager
FROM Employee AS e
LEFT JOIN Employee AS m
    ON e.manager_id = m.employee_id;
~~~

LEFT JOIN giữ cả nhân viên đứng đầu chưa có quản lý. Alias e và m giúp phân biệt hai vai trò của cùng một bảng.

SELF JOIN thường dùng cho cây phân cấp, quan hệ cha-con, người quản lý, danh mục có danh mục cha hoặc các bản ghi liên quan với nhau trong cùng một tập.

## 7. ON và WHERE: vị trí đặt điều kiện làm thay đổi kết quả

Đây là một trong những điểm dễ gây lỗi nhất khi dùng OUTER JOIN.

Giả sử muốn liệt kê mọi khách hàng và các đơn hàng đã thanh toán nếu có.

**Cách 1: lọc trạng thái trong ON**

~~~sql
SELECT c.customer_id, c.full_name, o.order_id
FROM Customer AS c
LEFT JOIN Orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID';
~~~

Mọi khách hàng vẫn xuất hiện. Chỉ các đơn đã thanh toán mới được ghép; nếu không có đơn đã thanh toán, cột Orders là NULL.

**Cách 2: lọc trạng thái trong WHERE**

~~~sql
SELECT c.customer_id, c.full_name, o.order_id
FROM Customer AS c
LEFT JOIN Orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
~~~

Điều kiện WHERE được áp dụng sau bước tạo kết quả JOIN theo ngữ nghĩa truy vấn. Khách hàng không có đơn nào sẽ nhận dòng mở rộng với o.status là NULL; biểu thức o.status = 'PAID' không TRUE nên dòng bị loại. Khách hàng chỉ có đơn PENDING cũng bị loại vì dòng đơn đã khớp theo customer_id nhưng không qua điều kiện WHERE. Truy vấn này vì vậy chỉ giữ khách hàng có ít nhất một dòng đơn PAID và gần với INNER JOIN về kết quả trong trường hợp này.

| Vị trí điều kiện | Ý nghĩa |
|---|---|
| ON | Xác định dòng nào được ghép với nhau |
| WHERE | Lọc các dòng của kết quả truy vấn |

Quy tắc thực hành: nếu muốn giữ mọi dòng của phía được OUTER JOIN bảo toàn và chỉ giới hạn loại dòng ghép từ phía còn lại, đặt điều kiện phù hợp trong ON. Nếu muốn loại cả dòng không khớp, điều kiện ở WHERE có thể là điều mong muốn. Hãy xác định kết quả nghiệp vụ trước khi chọn vị trí.

Không phải mọi điều kiện ở WHERE đều làm OUTER JOIN thành INNER JOIN. Ví dụ, WHERE o.order_id IS NULL thường được dùng có chủ đích để tìm các khách hàng không có đơn hàng.

## 8. NULL trong điều kiện kết nối

Trong SQL, so sánh NULL = NULL không trả về TRUE mà trả về UNKNOWN. Vì vậy, hai dòng có giá trị NULL ở cột kết nối thường không khớp nhau khi dùng phép bằng thông thường.

~~~sql
SELECT *
FROM A
JOIN B
    ON A.external_code = B.external_code;
~~~

Nếu cả A.external_code và B.external_code đều NULL, hai dòng đó không khớp qua điều kiện trên.

Nếu nghiệp vụ yêu cầu xem hai giá trị thiếu là tương ứng, cần biểu đạt rõ bằng cú pháp so sánh NULL-safe mà hệ quản trị hỗ trợ, hoặc viết điều kiện tường minh. Ví dụ theo chuẩn SQL có toán tử IS NOT DISTINCT FROM trong các hệ quản trị hỗ trợ:

~~~sql
SELECT *
FROM A
JOIN B
    ON A.external_code IS NOT DISTINCT FROM B.external_code;
~~~

Hãy cân nhắc cẩn thận: coi hai giá trị thiếu là bằng nhau có thể ghép nhiều dòng NULL với nhau và tạo kết quả rất lớn. Trong nhiều mô hình dữ liệu, khóa kết nối nên là NOT NULL để tránh sự nhập nhằng này.

## 9. EXISTS và NOT EXISTS: kiểm tra có quan hệ mà không cần lấy dòng ghép

Đôi khi câu hỏi chỉ là “khách hàng có ít nhất một đơn đã thanh toán không?”. Ta không cần lấy từng đơn hàng. Dùng EXISTS:

~~~sql
SELECT c.customer_id, c.full_name
FROM Customer AS c
WHERE EXISTS (
    SELECT 1
    FROM Orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
);
~~~

EXISTS trả về TRUE nếu truy vấn con tìm thấy ít nhất một dòng phù hợp. Kết quả có tối đa một dòng cho mỗi dòng Customer đầu vào, vì nó chỉ kiểm tra sự tồn tại chứ không nhân dòng theo số đơn.

Để tìm khách hàng chưa từng có đơn đã thanh toán:

~~~sql
SELECT c.customer_id, c.full_name
FROM Customer AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM Orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
);
~~~

NOT EXISTS thường là cách rõ ràng để diễn đạt anti-join. Có thể viết bằng LEFT JOIN rồi kiểm tra khóa bên phải IS NULL, nhưng phải chọn một cột chắc chắn không NULL ở dòng khớp, thường là khóa chính.

~~~sql
SELECT c.customer_id, c.full_name
FROM Customer AS c
LEFT JOIN Orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID'
WHERE o.order_id IS NULL;
~~~

Không nên thay NOT EXISTS bằng NOT IN một cách máy móc. Nếu tập kết quả của truy vấn con có NULL, NOT IN có thể cho UNKNOWN và loại kết quả ngoài dự kiến. Cần hiểu ngữ nghĩa NULL trước khi chọn cách viết.

## 10. JOIN, phép nhóm và nguy cơ nhân bản dữ liệu

Một lỗi phổ biến là JOIN nhiều bảng một-nhiều rồi mới tính tổng. Ví dụ, mỗi đơn hàng có nhiều dòng hàng và nhiều lần thanh toán. Nếu nối cả OrderLine lẫn Payment, mỗi dòng hàng có thể ghép với mỗi lần thanh toán của cùng đơn, làm số dòng nhân lên.

Giả sử đơn 5001 có hai dòng hàng và hai lần thanh toán. JOIN trực tiếp ba bảng Order, OrderLine và Payment có thể tạo bốn dòng cho đơn này. Khi SUM(OrderLine.quantity * OrderLine.unit_price), tổng tiền dòng hàng có thể bị nhân đôi.

Một cách xử lý là tổng hợp từng quan hệ con trước khi JOIN:

~~~sql
WITH line_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS items_total
    FROM OrderLine
    GROUP BY order_id
),
payment_totals AS (
    SELECT
        order_id,
        SUM(amount) AS paid_total
    FROM Payment
    GROUP BY order_id
)
SELECT
    o.order_id,
    lt.items_total,
    pt.paid_total
FROM Orders AS o
LEFT JOIN line_totals AS lt
    ON lt.order_id = o.order_id
LEFT JOIN payment_totals AS pt
    ON pt.order_id = o.order_id;
~~~

Mỗi CTE tạo tối đa một dòng cho mỗi order_id, do đó JOIN sau đó không nhân bản đơn theo số dòng hàng và số lần thanh toán. Cách làm này chỉ đúng nếu mức tổng hợp theo order_id phù hợp với câu hỏi. Nếu cần phân tích từng mặt hàng hoặc từng lần thanh toán, giữ mức chi tiết tương ứng và tính toán theo đúng grain.

Trước khi viết phép tổng hợp, hãy xác định **grain** (mức chi tiết) của mỗi bảng và của kết quả mong muốn: một dòng đại diện cho khách hàng, đơn hàng, dòng hàng hay lần thanh toán?

## 11. NATURAL JOIN và USING

Ngoài ON, SQL còn có cách viết USING khi hai bảng có cùng tên cột kết nối:

~~~sql
SELECT customer_id, full_name, order_id
FROM Customer
JOIN Orders USING (customer_id);
~~~

USING (customer_id) tương đương điều kiện nối theo cột customer_id chung và trong kết quả, cột kết nối được hiển thị một lần theo quy tắc của cú pháp này.

NATURAL JOIN tự động dùng tất cả cột cùng tên ở hai phía làm điều kiện nối. Cách viết này ngắn nhưng dễ tạo lỗi khi schema thay đổi: một cột mới trùng tên có thể vô tình trở thành điều kiện nối. Trong mã ứng dụng và truy vấn dài hạn, nên ưu tiên ON hoặc USING với danh sách cột tường minh.

## 12. Đọc kế hoạch thực thi và hiệu năng JOIN

SQL mô tả quan hệ cần kết hợp; query optimizer chọn thuật toán và thứ tự thực hiện. Một số chiến lược JOIN phổ biến:

| Thuật toán | Ý tưởng | Tình huống thường phù hợp |
|---|---|---|
| Nested-loop join | Với mỗi dòng bên ngoài, tìm dòng khớp ở phía trong | Một phía nhỏ, phía kia có chỉ mục phù hợp |
| Hash join | Tạo bảng băm từ một phía rồi dò bằng khóa ở phía kia | Kết nối bằng phép bằng trên tập dữ liệu tương đối lớn |
| Merge join | Đọc hai đầu vào đã được sắp xếp theo khóa và ghép tuần tự | Hai đầu vào đã có thứ tự phù hợp hoặc chi phí sort chấp nhận được |

Đây là các thuật toán phổ biến; hệ quản trị có thể dùng biến thể hoặc chiến lược khác. Không nên ép một thuật toán chỉ dựa vào tên JOIN. Hãy xem execution plan và số liệu thực tế.

Khi JOIN chậm, kiểm tra:

- Cột kết nối có kiểu tương thích hay có phép chuyển kiểu làm mất khả năng dùng index?
- Khóa ngoại và khóa được tham chiếu có chỉ mục phù hợp không?
- Điều kiện có chọn lọc thấp hoặc tạo quá nhiều dòng trung gian không?
- Cardinality estimate có lệch xa số dòng thực tế không?
- Có thiếu điều kiện JOIN khiến xuất hiện tích Descartes không?
- Có thể lọc hoặc tổng hợp dữ liệu ở mức phù hợp trước khi kết hợp không?

Không phải lúc nào thêm index cũng làm JOIN nhanh hơn. Index làm tăng chi phí ghi và chiếm bộ nhớ; optimizer sẽ cân nhắc scan hay index access theo kích thước và phân bố dữ liệu.

## 13. Quy trình thiết kế và kiểm tra một truy vấn JOIN

Trước khi viết truy vấn, trả lời lần lượt:

1. **Kết quả cần ở grain nào?** Một dòng cho khách hàng, đơn hàng hay từng dòng chi tiết?
2. **Những quan hệ nào tham gia?** Bảng chính và bảng liên quan là gì?
3. **Khóa kết nối nào đúng?** Khóa chính, khóa ngoại hay khóa ghép?
4. **Cardinality là gì?** Một-một, một-nhiều hay nhiều-nhiều?
5. **Dòng không khớp có được giữ không?** Chọn INNER, LEFT, RIGHT hay FULL OUTER JOIN.
6. **Điều kiện thuộc ON hay WHERE?** Đặc biệt với OUTER JOIN.
7. **NULL có ý nghĩa gì?** Là không có quan hệ, dữ liệu thiếu hay một trạng thái nghiệp vụ?
8. **Có cần EXISTS/NOT EXISTS không?** Nếu chỉ kiểm tra sự tồn tại, tránh nhân dòng không cần thiết.
9. **Có nguy cơ nhân bản trước khi GROUP BY không?** Kiểm tra grain và số dòng sau từng JOIN.
10. **Kế hoạch thực thi có hợp lý không?** Xem execution plan và đo trên dữ liệu gần thực tế.

### Bộ kiểm thử nhỏ

Khi kiểm thử JOIN, nên tạo dữ liệu bao phủ ít nhất các trường hợp:

- Một dòng có một dòng khớp.
- Một dòng có nhiều dòng khớp.
- Một dòng không có dòng khớp ở phía còn lại.
- Có khóa ngoại không hợp lệ nếu hệ thống cho phép dữ liệu đó trong môi trường kiểm thử.
- Khóa kết nối có NULL nếu schema cho phép.
- Hai bảng có nhiều dòng trùng giá trị hiển thị sau projection.
- Dữ liệu có nhiều quan hệ một-nhiều cùng tham gia để phát hiện nhân dòng.

Đếm số dòng và đối chiếu tổng hợp trước, sau JOIN. Với các báo cáo tiền hoặc số lượng, nên tính đáp án độc lập trên dữ liệu mẫu nhỏ để phát hiện nhân bản.

## 14. Bài tập tự kiểm tra

### Bài 1: Chọn loại JOIN

Customer có khách hàng chưa từng đặt hàng. Hãy viết truy vấn liệt kê toàn bộ khách hàng và mã đơn nếu có. Giải thích vì sao INNER JOIN không đáp ứng yêu cầu.

### Bài 2: Tìm khách hàng chưa có đơn đã thanh toán

Viết hai cách: dùng NOT EXISTS và dùng LEFT JOIN ... IS NULL. So sánh cách nào dễ đọc hơn trong trường hợp của bạn.

### Bài 3: ON hay WHERE?

Viết truy vấn giữ toàn bộ khách hàng nhưng chỉ ghép đơn hàng trạng thái PAID. Sau đó chuyển điều kiện trạng thái sang WHERE và mô tả những dòng nào bị loại.

### Bài 4: Nhiều-nhiều

Với Student, Course và Enrollment, viết truy vấn lấy tên sinh viên và tên môn học. Xác định khóa chính của Enrollment và điều gì xảy ra nếu thiếu điều kiện nối Course.

### Bài 5: Nhân bản khi tổng hợp

Một đơn hàng có nhiều OrderLine và nhiều Payment. Viết truy vấn tính tổng giá trị hàng và tổng thanh toán. So sánh kết quả khi JOIN trực tiếp với cách tổng hợp mỗi bảng con theo order_id trước.

## 15. Ghi nhớ

JOIN là cách mô tả quan hệ giữa các tập dòng. Điều kiện ON nói dòng nào khớp; loại JOIN quyết định dòng không khớp có được giữ lại hay không; WHERE lọc kết quả sau khi các phép kết hợp được áp dụng theo ngữ nghĩa SQL.

Hãy luôn bắt đầu từ mô hình dữ liệu và câu hỏi nghiệp vụ. Khi biết khóa, cardinality, grain, khả năng thiếu quan hệ và cách xử lý NULL, bạn sẽ chọn được JOIN phù hợp, tránh nhân dòng ngoài ý muốn và giải thích được vì sao engine trả về kết quả đó.
