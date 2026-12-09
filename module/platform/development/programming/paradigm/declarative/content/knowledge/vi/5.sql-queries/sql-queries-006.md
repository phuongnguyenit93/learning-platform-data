# DISTINCT, phép toán tập hợp và ảnh hưởng của dữ liệu trùng

Khi truy vấn dữ liệu, một hàng giống hàng khác chưa chắc là dữ liệu thừa. Hai giao dịch có thể có cùng số tiền nhưng là hai lần mua khác nhau; hai người có thể trùng tên nhưng là hai cá nhân; một bản ghi có thể xuất hiện nhiều lần vì phép JOIN ghép một đối tượng với nhiều đối tượng liên quan. Muốn xử lý đúng, cần hiểu **dữ liệu trùng đang trùng ở cấp độ nào và câu hỏi nghiệp vụ cần giữ hay loại những lần xuất hiện nào**.

SQL hỗ trợ các phép toán tập hợp và từ khóa **DISTINCT** để kiểm soát trùng lặp. Tuy nhiên, ngữ nghĩa truy vấn SQL thường là đa tập (bag/multiset), trong đó một hàng có thể xuất hiện nhiều lần. Việc loại trùng làm thay đổi số hàng, kết quả tổng hợp và đôi khi cả ý nghĩa nghiệp vụ. Vì vậy, DISTINCT và các phép toán tập hợp cần được dùng như một phần của đặc tả kết quả.

## 1. Tập hợp và đa tập: hai cách hiểu về dữ liệu

Trong toán học, một **tập hợp** (set) chỉ quan tâm phần tử nào có mặt. Một phần tử không được tính nhiều lần. Ví dụ:

\[
A = \{1, 2, 3\}
\]

Việc viết phần tử 2 thêm lần nữa không làm thay đổi tập hợp:

\[
\{1, 2, 2, 3\} = \{1, 2, 3\}
\]

Một **đa tập** (multiset/bag) quan tâm cả số lần xuất hiện của từng phần tử. Có thể biểu diễn đa tập bằng số lượng (multiplicity):

\[
M = \{1^1, 2^2, 3^1\}
\]

Trong đó số mũ thể hiện số lần phần tử xuất hiện. Với đa tập, hai bản ghi có cùng giá trị vẫn có thể đại diện cho hai lần phát sinh riêng biệt.

SQL thường giữ ngữ nghĩa đa tập cho kết quả truy vấn. Ví dụ:

~~~sql
SELECT city
FROM customers;
~~~

Nếu có 100 khách hàng ở cùng một thành phố, thành phố đó có thể xuất hiện 100 lần trong kết quả. Truy vấn trả một giá trị cho mỗi hàng đầu vào; nó không tự động loại các giá trị giống nhau.

Muốn chuyển kết quả thành các giá trị phân biệt, cần chỉ rõ:

~~~sql
SELECT DISTINCT city
FROM customers;
~~~

Kết quả khi đó có một hàng cho mỗi giá trị thành phố khác nhau theo quy tắc so sánh của hệ quản trị cơ sở dữ liệu.

Điểm quan trọng là phải phân biệt:

- **Trùng giá trị hiển thị:** hai hàng có cùng các giá trị ở những cột đang xem.
- **Trùng định danh:** hai hàng có cùng khóa nghiệp vụ hoặc khóa định danh theo quy tắc của hệ thống.
- **Trùng sự kiện:** cùng một sự kiện được ghi nhận nhiều lần do gửi lại, đồng bộ lặp hoặc lỗi nhập dữ liệu.
- **Nhiều lần phát sinh hợp lệ:** hai hàng giống nhau ở một số thuộc tính nhưng đại diện cho hai sự kiện riêng.

Không thể kết luận một hàng là dư thừa chỉ vì các cột đang hiển thị giống nhau.

## 2. DISTINCT loại trùng ở cấp độ nào?

### 2.1. DISTINCT trên một cột

Nếu câu hỏi là “có những trạng thái đơn hàng nào?”, ta chỉ cần các giá trị trạng thái phân biệt:

~~~sql
SELECT DISTINCT status
FROM orders;
~~~

Mỗi trạng thái xuất hiện tối đa một lần trong kết quả. Số hàng kết quả là số giá trị trạng thái khác nhau, không phải số đơn hàng.

### 2.2. DISTINCT trên nhiều cột

DISTINCT áp dụng cho **toàn bộ tổ hợp các biểu thức trong danh sách SELECT**, không độc lập trên từng cột:

~~~sql
SELECT DISTINCT city, country
FROM customers;
~~~

Truy vấn trả mỗi cặp (city, country) một lần. Nếu hai khách hàng cùng ở Hà Nội, Việt Nam, cặp này chỉ xuất hiện một lần. Nếu cùng tên thành phố nhưng khác quốc gia, hai cặp vẫn khác nhau.

Điều này khác với yêu cầu “lấy một thành phố bất kỳ cho mỗi quốc gia”. DISTINCT không chọn một hàng đại diện theo từng nhóm; nó loại các hàng có cùng toàn bộ tổ hợp giá trị được chọn.

### 2.3. DISTINCT và NULL

Trong kết quả DISTINCT, các hàng có cùng tổ hợp giá trị, kể cả trường hợp giá trị NULL ở cùng vị trí, được xem là trùng theo ngữ nghĩa loại trùng của SQL. Vì thế:

~~~sql
SELECT DISTINCT phone_number
FROM customers;
~~~

có thể chỉ trả một hàng NULL dù nhiều khách hàng chưa cung cấp số điện thoại.

Điều này không có nghĩa phép so sánh thông thường NULL = NULL trả về TRUE. Trong biểu thức điều kiện, phép so sánh với NULL thường cho UNKNOWN. DISTINCT và phép so sánh bằng là hai ngữ cảnh ngữ nghĩa khác nhau.

### 2.4. DISTINCT không chọn hàng đại diện

Giả sử mỗi khách hàng có nhiều đơn hàng và ta muốn lấy đơn gần nhất của từng khách hàng. Truy vấn sau không giải quyết được yêu cầu:

~~~sql
SELECT DISTINCT customer_id, created_at
FROM orders;
~~~

Nó chỉ loại các cặp customer_id và created_at giống nhau. Một khách hàng có nhiều thời điểm đặt hàng khác nhau vẫn xuất hiện nhiều hàng.

Nếu cần chọn một hàng đại diện theo quy tắc “mới nhất”, phải diễn đạt quy tắc chọn hàng:

~~~sql
WITH ranked_orders AS (
    SELECT
        order_id,
        customer_id,
        created_at,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY created_at DESC, order_id DESC
        ) AS row_num
    FROM orders
)
SELECT order_id, customer_id, created_at
FROM ranked_orders
WHERE row_num = 1;
~~~

PARTITION BY chia các đơn theo khách hàng; ORDER BY xác định đơn nào được xếp trước; ROW_NUMBER đánh số từng đơn trong nhóm. Thêm order_id làm tiêu chí phụ giúp kết quả xác định khi nhiều đơn có cùng thời điểm. Nếu nghiệp vụ có tiêu chí ưu tiên khác, cần thay đổi thứ tự cho đúng.

## 3. DISTINCT và các phép tổng hợp

DISTINCT có thể được dùng bên trong một số hàm tổng hợp để thay đổi tập giá trị được tính.

~~~sql
SELECT
    COUNT(*) AS order_rows,
    COUNT(customer_id) AS rows_with_customer,
    COUNT(DISTINCT customer_id) AS unique_customers
FROM orders;
~~~

Ba biểu thức trả lời ba câu hỏi khác nhau:

- COUNT(*) đếm tất cả hàng.
- COUNT(customer_id) đếm hàng có customer_id khác NULL.
- COUNT(DISTINCT customer_id) đếm các giá trị customer_id phân biệt và không NULL.

Ví dụ, nếu dữ liệu có các customer_id A, A, B, NULL thì ba kết quả lần lượt là 4, 3 và 2.

### 3.1. SUM(DISTINCT ...) có thể làm sai ý nghĩa

Một lỗi phổ biến là dùng SUM(DISTINCT amount) để tránh cộng trùng sau JOIN:

~~~sql
SELECT SUM(DISTINCT amount)
FROM order_items;
~~~

Giả sử có hai dòng hàng hợp lệ, mỗi dòng đều có amount bằng 100. Tổng đúng là 200. SUM(DISTINCT amount) chỉ cộng giá trị 100 một lần, trả về 100.

SUM(DISTINCT expression) loại các **giá trị biểu thức trùng nhau**, không loại các bản ghi trùng theo mã giao dịch hoặc khóa dòng hàng. Nếu cần tránh nhân bản do JOIN, hãy sửa điều kiện nối hoặc tổng hợp ở đúng cấp độ trước khi nối. Đừng dùng DISTINCT trên số tiền để thay thế việc xác định danh tính của bản ghi.

### 3.2. COUNT(DISTINCT ...) trên nhiều thuộc tính

Nhu cầu đếm số cặp giá trị duy nhất có thể được biểu đạt bằng cách tạo tập các cặp rồi đếm:

~~~sql
SELECT COUNT(*)
FROM (
    SELECT DISTINCT customer_id, product_id
    FROM order_items
) AS customer_products;
~~~

Truy vấn con tạo mỗi cặp khách hàng và sản phẩm một lần; truy vấn ngoài đếm số cặp. Cú pháp COUNT(DISTINCT col1, col2) có thể khác nhau giữa các hệ quản trị, nên cách dùng truy vấn con thường dễ đọc và dễ chuyển đổi hơn.

## 4. UNION và UNION ALL

UNION kết hợp kết quả của hai truy vấn tương thích về số lượng cột và kiểu dữ liệu tương ứng.

### 4.1. UNION loại trùng

~~~sql
SELECT email FROM customers_2025
UNION
SELECT email FROM customers_2026;
~~~

UNION trả các hàng phân biệt trong kết quả kết hợp. Nếu cùng một email xuất hiện ở cả hai nguồn, email đó chỉ xuất hiện một lần trong kết quả.

Điều kiện tương thích của hai nhánh gồm:

- Cùng số lượng cột.
- Các cột ở cùng vị trí phải có kiểu dữ liệu có thể kết hợp theo quy tắc của hệ quản trị.
- Thứ tự cột phải mang cùng ý nghĩa.

UNION so sánh **toàn bộ hàng theo các cột ở vị trí tương ứng** để xác định trùng lặp. Nếu hai hàng có cùng email nhưng khác một cột khác trong danh sách SELECT, chúng vẫn là hai hàng khác nhau. Quy tắc so sánh còn chịu ảnh hưởng của kiểu dữ liệu và collation của hệ quản trị.

Tên cột kết quả thường lấy theo nhánh đầu tiên. Nếu cần tên rõ ràng, nên đặt bí danh ở nhánh đầu.

### 4.2. UNION ALL giữ số lần xuất hiện

~~~sql
SELECT email FROM customers_2025
UNION ALL
SELECT email FROM customers_2026;
~~~

UNION ALL giữ mọi hàng từ cả hai nhánh, bao gồm cả các giá trị giống nhau. Nếu email X xuất hiện hai lần ở nguồn đầu và ba lần ở nguồn sau, kết quả có năm lần xuất hiện của X.

### 4.3. Chọn UNION hay UNION ALL

| Tiêu chí | UNION | UNION ALL |
|---|---|---|
| Trùng lặp | Loại hàng trùng trong kết quả kết hợp | Giữ mọi lần xuất hiện |
| Ý nghĩa | Hợp của các tập giá trị phân biệt | Ghép các luồng hàng |
| Chi phí | Thường cần bước loại trùng | Thường ít công việc hơn |
| Khi dùng | Cần danh sách giá trị duy nhất | Mỗi lần xuất hiện có ý nghĩa hoặc cần giữ nguyên dữ liệu nguồn |

Không nên mặc định UNION luôn tốt hơn vì kết quả gọn hơn. Nếu hai nguồn là hai luồng sự kiện độc lập, cùng một hàng có thể đại diện cho hai lần phát sinh hợp lệ. Loại trùng sẽ làm mất thông tin về số lần xuất hiện.

Ngược lại, nếu mục tiêu là danh sách định danh duy nhất để gửi thông báo một lần, UNION có thể đúng với hợp đồng hơn UNION ALL.

### 4.4. Thứ tự kết quả của UNION

UNION và UNION ALL không bảo đảm thứ tự hàng. Nếu cần sắp xếp, đặt ORDER BY ở cuối toàn bộ biểu thức kết hợp:

~~~sql
SELECT city FROM customers
UNION
SELECT city FROM suppliers
ORDER BY city;
~~~

ORDER BY áp dụng cho kết quả chung. Không nên dựa vào thứ tự tình cờ của từng nhánh hoặc thứ tự lưu trữ trong bảng.

## 5. INTERSECT và EXCEPT

Ngoài UNION, SQL còn có các phép toán tập hợp để lấy phần giao và phần khác biệt giữa hai kết quả.

### 5.1. INTERSECT

INTERSECT trả về các hàng xuất hiện trong cả hai kết quả:

~~~sql
SELECT customer_id FROM customers_2025
INTERSECT
SELECT customer_id FROM customers_2026;
~~~

Truy vấn tìm các khách hàng có mặt trong cả hai tập dữ liệu. INTERSECT theo ngữ nghĩa mặc định loại trùng và trả mỗi hàng phân biệt một lần.

### 5.2. EXCEPT

EXCEPT trả về các hàng thuộc kết quả bên trái nhưng không thuộc kết quả bên phải:

~~~sql
SELECT customer_id FROM customers_2025
EXCEPT
SELECT customer_id FROM customers_2026;
~~~

Truy vấn tìm khách hàng có trong tập năm 2025 nhưng không có trong tập năm 2026. Phép toán có tính thứ tự hai nhánh: đổi vị trí hai truy vấn sẽ đổi ý nghĩa.

Một số hệ quản trị dùng từ khóa khác, chẳng hạn MINUS, hoặc có khác biệt về mức hỗ trợ. Cần kiểm tra cú pháp của hệ quản trị đang dùng.

INTERSECT và EXCEPT cũng yêu cầu hai nhánh có cùng số cột và các kiểu dữ liệu tương ứng có thể kết hợp. Việc xác định hàng trùng dựa trên toàn bộ tổ hợp cột ở cùng vị trí, tương tự UNION. Với các phép so sánh hàng để loại trùng, NULL ở cùng vị trí được xử lý theo quy tắc “không phân biệt” của phép toán tập hợp, khác với phép so sánh thông thường bằng dấu =.

### 5.3. Ví dụ so sánh ba phép toán

Giả sử:

~~~text
A = {1, 1, 2, 3}
B = {2, 2, 3, 4}
~~~

Theo ngữ nghĩa tập hợp của các phép toán mặc định:

| Phép toán | Kết quả phân biệt | Ý nghĩa |
|---|---|---|
| A UNION B | {1, 2, 3, 4} | Có ở A hoặc B |
| A INTERSECT B | {2, 3} | Có ở cả A và B |
| A EXCEPT B | {1} | Có ở A và không có ở B |
| B EXCEPT A | {4} | Có ở B và không có ở A |

Các kết quả trên không giữ số lần xuất hiện của từng phần tử. Khi cần quan tâm số lần xuất hiện, phải xem xét các biến thể ALL nếu hệ quản trị hỗ trợ.

## 6. Phép toán tập hợp có biến thể ALL

Một số hệ quản trị hỗ trợ UNION ALL, INTERSECT ALL và EXCEPT ALL. Các biến thể ALL xử lý số lần xuất hiện theo quy tắc đa tập:

- UNION ALL cộng số lần xuất hiện từ hai phía.
- INTERSECT ALL giữ số lần xuất hiện bằng giá trị nhỏ hơn giữa hai phía.
- EXCEPT ALL giữ phần số lần xuất hiện còn lại ở phía trái sau khi trừ số lần xuất hiện ở phía phải, không nhỏ hơn 0.

Ví dụ với phần tử 2:

~~~text
A có 2 lần xuất hiện của 2
B có 1 lần xuất hiện của 2
~~~

- UNION ALL có 3 lần xuất hiện của 2.
- INTERSECT ALL có 1 lần xuất hiện của 2.
- A EXCEPT ALL B còn 1 lần xuất hiện của 2.

Không phải hệ quản trị nào cũng hỗ trợ mọi biến thể ALL. Khi cần tính toán theo đa tập mà cú pháp không có sẵn, có thể nhóm từng phía theo khóa và số lần xuất hiện, sau đó kết hợp số đếm theo quy tắc nghiệp vụ.

## 7. Dữ liệu trùng phát sinh từ đâu?

Muốn xử lý trùng đúng, cần hiểu nguồn gốc của nó. Một số nguyên nhân thường gặp:

### 7.1. Bản ghi được gửi hoặc nhập lặp

Một ứng dụng gửi lại yêu cầu sau timeout; tiến trình đồng bộ chạy lại một lô dữ liệu; người dùng tải cùng tệp hai lần. Nếu hệ thống không có khóa chống lặp (idempotency key) hoặc quy tắc nhận diện sự kiện, cùng một giao dịch có thể được ghi nhiều lần.

Trong trường hợp này, loại trùng theo định danh sự kiện có thể đúng. Nhưng cần xác định khóa sự kiện và chính sách chọn bản ghi chuẩn, ví dụ bản ghi có phiên bản mới nhất hoặc bản ghi đã được xác nhận.

### 7.2. Hai sự kiện khác nhau có cùng giá trị

Hai khách hàng có cùng tên, hai đơn hàng có cùng tổng tiền hoặc hai lần thanh toán có cùng số tiền không đồng nghĩa với cùng một bản ghi. Nếu dùng DISTINCT trên các cột không phải định danh, ta có thể gộp nhầm các sự kiện độc lập.

### 7.3. JOIN làm tăng số hàng

Một khách hàng có nhiều đơn hàng sẽ xuất hiện nhiều lần sau khi nối khách hàng với đơn hàng. Nếu nối tiếp với các dòng hàng, số lần xuất hiện tiếp tục tăng theo quan hệ một-nhiều. Đây là kết quả theo lực lượng quan hệ, không nhất thiết là dữ liệu trùng cần loại bỏ.

### 7.4. Khác biệt định dạng

Hai mã có thể khác nhau vì khoảng trắng, chữ hoa/thường, ký tự Unicode tương đương hoặc quy tắc chuẩn hóa. Trước khi loại trùng, cần định nghĩa phép chuẩn hóa và kiểm tra nguy cơ hai định danh riêng bị nhập thành một.

### 7.5. Nguồn dữ liệu có phạm vi chồng lấn

Hai hệ thống có thể cùng lưu một khách hàng hoặc cùng xuất bản một sự kiện. Khi hợp nhất, cần biết định danh toàn cục, nguồn ưu tiên và quy tắc giải quyết xung đột.

## 8. Phân biệt phát hiện trùng và chọn bản ghi chuẩn

DISTINCT chỉ trả các tổ hợp giá trị phân biệt. Nó không trả lời bản ghi nào là bản ghi đúng nếu nhiều bản ghi cùng khóa nhưng khác thuộc tính.

Để phát hiện khóa bị lặp:

~~~sql
SELECT transaction_id, COUNT(*) AS occurrences
FROM transactions
GROUP BY transaction_id
HAVING COUNT(*) > 1;
~~~

Truy vấn này cho biết transaction_id nào xuất hiện nhiều lần. Nó không tự quyết định bản ghi nào cần giữ.

Nếu quy tắc là giữ bản ghi mới nhất theo từng transaction_id:

~~~sql
WITH ranked AS (
    SELECT
        transaction_id,
        status,
        amount,
        updated_at,
        ROW_NUMBER() OVER (
            PARTITION BY transaction_id
            ORDER BY updated_at DESC, ingestion_id DESC
        ) AS rn
    FROM transaction_events
)
SELECT transaction_id, status, amount, updated_at
FROM ranked
WHERE rn = 1;
~~~

Truy vấn xếp hạng từng bản ghi trong nhóm cùng transaction_id. Thứ tự phụ ingestion_id giúp phá hòa khi updated_at bằng nhau, giả sử ingestion_id có tính duy nhất và có ý nghĩa ưu tiên. Nếu không có tiêu chí phá hòa ổn định, bản ghi được chọn có thể thay đổi giữa các lần chạy.

Nếu cần giữ tất cả bản ghi mới nhất khi đồng hạng, có thể dùng RANK hoặc DENSE_RANK và lọc hạng 1. Lựa chọn hàm xếp hạng phụ thuộc vào việc hợp đồng muốn đúng một hàng hay mọi hàng cùng đạt mức ưu tiên cao nhất.

## 9. DISTINCT, GROUP BY và lựa chọn cách diễn đạt

Để lấy các giá trị phân biệt:

~~~sql
SELECT DISTINCT category_id
FROM products;
~~~

có thể diễn đạt tương tự bằng:

~~~sql
SELECT category_id
FROM products
GROUP BY category_id;
~~~

Hai truy vấn này thường cho cùng tập giá trị trong trường hợp chỉ chọn các biểu thức nhóm. Tuy nhiên, GROUP BY còn dùng để tính tổng hợp:

~~~sql
SELECT category_id, COUNT(*) AS product_count
FROM products
GROUP BY category_id;
~~~

Nên dùng DISTINCT khi mục tiêu chính là loại các hàng trùng trong danh sách chiếu. Dùng GROUP BY khi muốn tạo nhóm và tính các giá trị tổng hợp cho từng nhóm. Cả hai có thể được tối ưu theo nhiều cách tùy engine và kế hoạch truy vấn.

Không nên dùng GROUP BY chỉ để ép kết quả còn một hàng nếu chưa định nghĩa cách xử lý các cột khác. Mỗi cột không tổng hợp trong SELECT phải phù hợp với quy tắc nhóm của hệ quản trị.

## 10. Chi phí và cách engine loại trùng

Loại trùng cần xác định những hàng nào được xem là giống nhau. Engine có thể dùng các chiến lược như:

- **Sort and unique:** sắp xếp theo các cột cần so sánh, sau đó loại các hàng liền kề giống nhau.
- **Hash aggregate/hash distinct:** băm các tổ hợp giá trị để phát hiện những tổ hợp đã gặp.
- **Kế hoạch kết hợp:** bộ tối ưu có thể tận dụng thứ tự sẵn có, chỉ mục hoặc kết quả trung gian để giảm công việc.

Đây là các cách thực thi phổ biến; lựa chọn thực tế tùy hệ quản trị, thống kê, kích thước dữ liệu, bộ nhớ và cấu trúc chỉ mục.

Một số yếu tố ảnh hưởng chi phí:

- Số hàng đầu vào và số tổ hợp giá trị duy nhất.
- Số lượng và độ rộng các cột trong DISTINCT.
- Kiểu dữ liệu và chi phí so sánh hoặc băm.
- Bộ nhớ khả dụng và khả năng phải ghi dữ liệu trung gian ra đĩa.
- Vị trí của phép loại trùng trong toàn bộ kế hoạch truy vấn.

DISTINCT trên nhiều cột rộng thường cần so sánh hoặc lưu trữ nhiều thông tin hơn DISTINCT trên một khóa hẹp. Tuy vậy, không nên tối ưu bằng cách bỏ điều kiện nghiệp vụ cần thiết. Trước tiên hãy xác định đúng kết quả; sau đó mới xem EXPLAIN hoặc công cụ kế hoạch truy vấn để đánh giá chi phí.

## 11. Kiểm thử ngữ nghĩa trùng lặp

Một bài kiểm thử tốt cần có dữ liệu đại diện cho nhiều loại trùng:

| Dữ liệu | Câu hỏi cần kiểm tra |
|---|---|
| Hai hàng giống toàn bộ cột được chọn | DISTINCT có gộp đúng không? |
| Hai hàng cùng một tên nhưng khác định danh | Có bị gộp nhầm không? |
| Hai giao dịch khác mã nhưng cùng số tiền | Tổng tiền có giữ cả hai không? |
| Nhiều hàng cùng khóa nghiệp vụ | Quy tắc phát hiện và chọn bản ghi chuẩn có đúng không? |
| Nhiều NULL ở cột được chọn | DISTINCT và COUNT xử lý đúng theo ngữ nghĩa không? |
| Một hàng xuất hiện ở cả hai nhánh UNION | UNION và UNION ALL có kết quả như hợp đồng không? |
| JOIN một-nhiều và nhiều-nhiều | Số hàng và tổng hợp có bị nhân bản không? |
| Hai bản ghi cùng thời điểm cập nhật | Tiêu chí phá hòa có xác định bản ghi đại diện không? |

Có thể kiểm thử bằng các thuộc tính:

- Thêm một hàng giống hệt vào đầu vào không làm thay đổi kết quả DISTINCT trên cùng các cột.
- Thêm một sự kiện mới có định danh khác nhưng cùng số tiền phải làm tổng tiền tăng theo giá trị sự kiện đó.
- Đổi thứ tự các hàng đầu vào không làm thay đổi tập kết quả của UNION, INTERSECT hoặc EXCEPT.
- Với UNION ALL, thêm một hàng vào một nhánh phải làm số lần xuất hiện tương ứng tăng thêm một.
- Nếu chọn một bản ghi mới nhất theo khóa, thêm bản ghi cũ hơn không được thay đổi bản ghi đại diện.

Khi kiểm thử thứ tự đầu ra, cần có ORDER BY riêng. Các phép toán tập hợp và DISTINCT không tự bảo đảm thứ tự.

## 12. Những sai lầm thường gặp

**Dùng DISTINCT để sửa mọi kết quả có nhiều hàng.** Nhiều hàng có thể là kết quả hợp lệ của quan hệ một-nhiều hoặc nhiều-nhiều. Hãy xác định cấp độ hàng trước khi loại trùng.

**Nhầm trùng giá trị với trùng thực thể.** Hai đơn hàng cùng tổng tiền vẫn là hai đơn hàng nếu mã đơn khác nhau. Loại trùng theo amount sẽ làm mất giao dịch.

**Dùng SUM(DISTINCT amount) để chữa JOIN nhân bản.** Cách này loại các giá trị tiền giống nhau dù thuộc những dòng hàng khác nhau. Hãy sửa phép nối hoặc tổng hợp trước khi nối.

**Dùng UNION khi cần giữ mọi sự kiện.** UNION loại hàng trùng trong kết quả kết hợp. Nếu mỗi hàng là một lần phát sinh cần bảo toàn, dùng UNION ALL.

**Dùng UNION ALL khi hợp đồng yêu cầu danh sách duy nhất.** Kết quả có thể chứa cùng một định danh nhiều lần. Hãy xác định rõ tiêu chí duy nhất và phạm vi loại trùng.

**Cho rằng DISTINCT chọn bản ghi mới nhất.** DISTINCT không có quy tắc ưu tiên giữa các bản ghi khác nhau. Dùng hàm cửa sổ hoặc phép chọn có thứ tự xác định.

**Bỏ qua NULL.** DISTINCT, COUNT(DISTINCT ...) và các phép so sánh thông thường có quy tắc khác nhau với NULL. Cần đọc đúng ngữ nghĩa từng biểu thức.

**Dựa vào thứ tự tình cờ.** Kết quả của DISTINCT, UNION, INTERSECT và EXCEPT không có thứ tự được bảo đảm nếu thiếu ORDER BY.

## 13. Quy trình quyết định có nên loại trùng

Trước khi thêm DISTINCT hoặc chọn một phép toán tập hợp, hãy trả lời lần lượt:

1. Một hàng trong kết quả đại diện cho điều gì: giá trị, thực thể, sự kiện hay quan hệ?
2. Khóa nào xác định hai hàng là cùng một thực thể hoặc cùng một sự kiện?
3. Các hàng giống nhau có thể là những lần phát sinh hợp lệ không?
4. Phạm vi loại trùng là một cột, một tổ hợp cột, một khóa nghiệp vụ hay toàn bộ hàng?
5. Nếu nhiều bản ghi cùng khóa nhưng khác dữ liệu, quy tắc chọn bản ghi chuẩn là gì?
6. Phép toán cần hợp nhất giá trị phân biệt hay giữ nguyên số lần xuất hiện?
7. Kết quả có yêu cầu thứ tự hoặc tiêu chí phá hòa không?
8. Có thể kiểm thử quy tắc bằng dữ liệu trùng, NULL và trường hợp biên không?

Một quyết định rõ ràng có thể được viết thành hợp đồng ngắn:

~~~text
Đơn vị kết quả:
  Một hàng cho mỗi transaction_id.

Định nghĩa trùng:
  Các bản ghi có cùng transaction_id thuộc cùng một giao dịch.

Quy tắc chọn:
  Giữ phiên bản có updated_at mới nhất.
  Nếu thời điểm bằng nhau, chọn ingestion_id lớn nhất.

Kết quả:
  Mỗi transaction_id xuất hiện tối đa một lần.

Thứ tự:
  updated_at giảm dần, transaction_id tăng dần.
~~~

Mẫu này buộc ta xác định rõ khóa, quy tắc chọn và thứ tự. DISTINCT đơn thuần chỉ phù hợp khi các cột được chọn chính là tiêu chí xác định giá trị phân biệt mà nghiệp vụ cần.

## 14. Kết luận

SQL thường xử lý kết quả theo ngữ nghĩa đa tập, nên dữ liệu trùng có thể được giữ lại qua phép chiếu, JOIN và các thao tác kết hợp. DISTINCT tạo các hàng phân biệt theo toàn bộ danh sách biểu thức được chọn. UNION loại trùng, UNION ALL giữ số lần xuất hiện; INTERSECT và EXCEPT biểu diễn phần giao và phần khác biệt giữa hai kết quả.

Để chọn đúng phép toán, cần xác định hàng đại diện cho giá trị, thực thể, sự kiện hay quan hệ; hiểu nguồn gốc của các lần xuất hiện; và quy định khóa hoặc quy tắc chọn bản ghi chuẩn. Khi DISTINCT và các phép toán tập hợp phản ánh đúng hợp đồng dữ liệu, kết quả vừa có ý nghĩa nghiệp vụ vừa có thể được engine tối ưu mà không làm mất thông tin cần thiết.
