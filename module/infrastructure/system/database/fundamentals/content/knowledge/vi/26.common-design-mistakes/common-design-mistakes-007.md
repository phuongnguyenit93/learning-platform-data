# Dùng NULL và giá trị giả khiến mất nghĩa dữ liệu

Một khách hàng chưa cung cấp số điện thoại. Một đơn hàng chưa được gán nhân viên phụ trách. Một sản phẩm không có ngày hết hạn vì sản phẩm đó không áp dụng hạn dùng. Nếu database lưu cả ba trường hợp bằng số 0, chuỗi "UNKNOWN" hoặc ngày 1900-01-01, ứng dụng sẽ khó phân biệt dữ liệu thật với dữ liệu được dùng để đánh dấu thiếu.

Một lỗi thiết kế phổ biến là dùng **giá trị giả (sentinel value)** để thay cho giá trị chưa biết hoặc không tồn tại, hoặc dùng NULL mà không xác định rõ ý nghĩa. Cả hai cách đều có thể làm sai truy vấn, thống kê, ràng buộc, báo cáo và quyết định nghiệp vụ. NULL có ngữ nghĩa riêng trong SQL; nó không phải số 0, chuỗi rỗng hay một giá trị mặc định.

Thiết kế tốt cần trả lời ba câu hỏi: trường dữ liệu có bắt buộc không, nếu chưa có giá trị thì vì sao, và hệ thống cần xử lý mỗi trạng thái đó như thế nào? Từ câu trả lời, ta chọn NULL, một trạng thái nghiệp vụ riêng, bảng quan hệ phù hợp hoặc giá trị mặc định có ý nghĩa thực sự.

Bài thuộc chương **Lỗi thiết kế thường gặp** của module **DATABASE_FUNDAMENTALS**. Các ví dụ sử dụng SQL và PostgreSQL, nhưng nguyên tắc áp dụng rộng rãi cho hệ quản trị quan hệ và các ứng dụng làm việc với dữ liệu có thể thiếu.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích ý nghĩa của NULL và phân biệt nó với 0, '', chuỗi chỉ có dấu cách và giá trị mặc định.
2. Hiểu logic ba giá trị của SQL: TRUE, FALSE và UNKNOWN.
3. Viết điều kiện đúng khi kiểm tra NULL, so sánh hai giá trị có thể thiếu và lọc dữ liệu.
4. Giải thích tác động của NULL tới JOIN, COUNT, phép tổng hợp, ORDER BY và các biểu thức.
5. Hiểu cách NOT NULL, CHECK, UNIQUE và FOREIGN KEY tương tác với NULL.
6. Nhận diện sentinel value và các lỗi do giá trị giả gây ra.
7. Thiết kế cách biểu diễn unknown, not applicable, pending, withheld và empty một cách rõ nghĩa.
8. Chuyển dữ liệu sentinel cũ sang mô hình phù hợp mà không làm mất thông tin.
9. Kiểm thử và giám sát dữ liệu thiếu để tránh lỗi quay trở lại.

## 2. NULL có nghĩa gì?

Trong SQL, NULL biểu thị việc không có một giá trị được lưu cho biểu thức hoặc cột tại vị trí đó. Tùy ngữ cảnh nghiệp vụ, điều này có thể có nghĩa là chưa biết, chưa được cung cấp, không có hoặc chưa được xác định. Vì các trạng thái này không luôn giống nhau, không nên mặc định rằng mọi NULL trong hệ thống đều mang cùng một ý nghĩa nghiệp vụ.

Ví dụ bảng khách hàng:

| customer_id | full_name | phone | birth_date |
|---:|---|---|---|
| 101 | An | 0900000001 | 1995-03-10 |
| 102 | Bình | NULL | 1990-07-21 |
| 103 | Chi | 0900000003 | NULL |

Ở đây:

- phone = NULL có thể có nghĩa khách hàng chưa cung cấp số điện thoại.
- birth_date = NULL có thể có nghĩa ngày sinh chưa được biết hoặc không được thu thập.

Hai cột đều có NULL, nhưng lý do thiếu dữ liệu có thể khác nhau. Nếu nghiệp vụ cần phân biệt lý do, chỉ dùng một NULL là chưa đủ.

### 2.1. NULL không phải một giá trị thông thường

NULL không phải là một giá trị có thể so sánh bằng toán tử = như số hoặc chuỗi. Biểu thức:

```sql
SELECT NULL = NULL;
```

không trả về TRUE; kết quả là UNKNOWN (trong PostgreSQL hiển thị là NULL). Hai giá trị không được biết không thể được kết luận là bằng nhau theo logic SQL thông thường.

Để kiểm tra một cột có NULL hay không, dùng:

```sql
SELECT *
FROM customers
WHERE phone IS NULL;
```

Để lấy hàng có số điện thoại đã có:

```sql
SELECT *
FROM customers
WHERE phone IS NOT NULL;
```

Không viết phone = NULL hoặc phone <> NULL để lọc dữ liệu thiếu.

### 2.2. NULL khác 0, chuỗi rỗng và dấu cách

| Biểu diễn | Ý nghĩa |
|---|---|
| NULL | Không có giá trị được lưu; lý do cụ thể phụ thuộc nghiệp vụ |
| 0 | Giá trị số 0 |
| '' | Chuỗi có độ dài bằng 0 |
| ' ' | Chuỗi có một hoặc nhiều ký tự khoảng trắng |
| '0' | Chuỗi ký tự số 0 |
| 'UNKNOWN' | Chuỗi văn bản có nội dung là UNKNOWN |
| -1 | Giá trị số âm một |
| 1900-01-01 | Một ngày lịch cụ thể |

Nếu số lượng tồn kho là 0, điều đó có nghĩa sản phẩm đã hết hàng. Nếu số lượng tồn kho là NULL, có thể hệ thống chưa kiểm kê hoặc chưa đồng bộ. Hai trường hợp phải được xử lý khác nhau.

Nếu tên đệm là chuỗi rỗng, có thể khách hàng chủ động xác nhận không có tên đệm. Nếu là NULL, có thể thông tin chưa được cung cấp. Không tự động coi chúng giống nhau nếu nghiệp vụ cần phân biệt.

## 3. Logic ba giá trị trong SQL

Nhiều ngôn ngữ lập trình dùng logic hai giá trị: TRUE hoặc FALSE. SQL dùng logic ba giá trị khi biểu thức có thể liên quan tới NULL:

- **TRUE:** điều kiện được xác nhận đúng.
- **FALSE:** điều kiện được xác nhận sai.
- **UNKNOWN:** không đủ thông tin để kết luận đúng hay sai.

### 3.1. So sánh với NULL

Giả sử discount_rate có thể là NULL:

```sql
SELECT
    10 > 5 AS known_true,
    10 < 5 AS known_false,
    NULL > 5 AS unknown_result;
```

Trong PostgreSQL, unknown_result hiển thị như NULL. Điều kiện có NULL thường tạo UNKNOWN.

### 3.2. AND và OR với UNKNOWN

Một số quy tắc quan trọng:

| A | B | A AND B | A OR B |
|---|---|---|---|
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |
| TRUE | FALSE | FALSE | TRUE |

Ví dụ:

```sql
SELECT
    TRUE AND NULL AS true_and_unknown,
    FALSE AND NULL AS false_and_unknown,
    TRUE OR NULL AS true_or_unknown,
    FALSE OR NULL AS false_or_unknown;
```

Điều này giải thích vì sao điều kiện kết hợp nhiều cột nullable có thể không trả về kết quả mà người viết mong đợi.

### 3.3. WHERE chỉ giữ hàng có điều kiện TRUE

Trong mệnh đề WHERE, hàng chỉ được giữ khi điều kiện là TRUE. Hàng có điều kiện FALSE hoặc UNKNOWN đều bị loại.

Ví dụ:

```sql
SELECT customer_id, credit_limit
FROM customers
WHERE credit_limit > 100000;
```

Nếu credit_limit là NULL, phép so sánh tạo UNKNOWN và hàng đó không xuất hiện. Điều này không có nghĩa hạn mức bằng 0 hoặc nhỏ hơn 100000; chỉ có nghĩa chưa có giá trị để đánh giá điều kiện.

Nếu nghiệp vụ muốn lấy cả hàng chưa có hạn mức, viết rõ:

```sql
SELECT customer_id, credit_limit
FROM customers
WHERE credit_limit > 100000
   OR credit_limit IS NULL;
```

### 3.4. NOT không biến UNKNOWN thành TRUE

```sql
SELECT
    NOT TRUE AS not_true,
    NOT FALSE AS not_false,
    NOT NULL AS not_unknown;
```

NOT UNKNOWN vẫn là UNKNOWN. Vì vậy:

```sql
SELECT *
FROM customers
WHERE NOT (credit_limit > 100000);
```

không lấy những hàng có credit_limit IS NULL. Nếu cần lấy giá trị không vượt ngưỡng cùng dữ liệu thiếu, phải viết điều kiện riêng:

```sql
SELECT *
FROM customers
WHERE credit_limit <= 100000
   OR credit_limit IS NULL;
```

### 3.5. NOT IN và NULL

Một lỗi tinh vi xuất hiện khi dùng NOT IN với tập con có NULL:

```sql
SELECT 10 NOT IN (1, 2, NULL);
```

Kết quả là UNKNOWN, không phải TRUE. Vì vậy truy vấn loại trừ có thể không trả hàng nào như dự kiến nếu subquery chứa NULL.

Ví dụ:

```sql
SELECT c.customer_id
FROM customers c
WHERE c.customer_id NOT IN (
    SELECT b.customer_id
    FROM blocked_customers b
);
```

Nếu blocked_customers.customer_id có NULL, điều kiện có thể trở thành UNKNOWN cho các ID không khớp. Có thể dùng NOT EXISTS:

```sql
SELECT c.customer_id
FROM customers c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers b
    WHERE b.customer_id = c.customer_id
);
```

Cần xác định semantics mong muốn và bảo đảm khóa so sánh được xử lý đúng. Với khóa nullable ở cả hai phía, điều kiện nối có thể cần thêm logic nghiệp vụ.

## 4. NULL trong biểu thức và phép tổng hợp

### 4.1. Phép tính số học

Phép tính thông thường với NULL thường tạo kết quả NULL:

```sql
SELECT
    100 + NULL AS addition,
    100 * NULL AS multiplication,
    NULL / 2 AS division;
```

Nếu giá trị thuế chưa biết, subtotal + tax không thể được kết luận là tổng tiền hoàn chỉnh. Thay tax bằng 0 có thể làm báo cáo trông đầy đủ nhưng sai ý nghĩa.

### 4.2. COUNT(*) và COUNT(column)

COUNT(*) đếm mọi hàng. COUNT(column) chỉ đếm hàng mà biểu thức column không phải NULL.

```sql
SELECT
    COUNT(*) AS all_customers,
    COUNT(phone) AS customers_with_phone,
    COUNT(*) FILTER (WHERE phone IS NULL) AS customers_without_phone
FROM customers;
```

Nếu thay NULL bằng chuỗi 'UNKNOWN', COUNT(phone) sẽ tính cả những hàng đó như một giá trị đã có. Báo cáo tỷ lệ khách hàng có số điện thoại sẽ sai.

### 4.3. SUM, AVG, MIN và MAX

Các hàm tổng hợp thông thường như SUM, AVG, MIN, MAX bỏ qua đầu vào NULL. Nếu không có giá trị đầu vào khác NULL, kết quả thường là NULL; COUNT trả 0.

```sql
SELECT
    COUNT(discount_rate) AS known_discount_count,
    SUM(discount_rate) AS total_discount_rate,
    AVG(discount_rate) AS average_discount_rate
FROM promotions;
```

AVG tính trên những giá trị không NULL. Nếu NULL thực chất có nghĩa là chưa khảo sát, đây có thể là cách đúng. Nếu nghiệp vụ muốn coi thiếu dữ liệu là 0, phải quyết định điều đó một cách tường minh thay vì vô tình thay thế.

### 4.4. COALESCE có thể hữu ích nhưng không phải thuốc chữa mọi NULL

COALESCE trả về đối số đầu tiên khác NULL:

```sql
SELECT
    customer_id,
    COALESCE(display_name, full_name) AS name_to_display
FROM customers;
```

Đây là cách phù hợp khi giao diện có quy tắc fallback rõ ràng. Nhưng:

```sql
SELECT AVG(COALESCE(discount_rate, 0))
FROM promotions;
```

khác với:

```sql
SELECT AVG(discount_rate)
FROM promotions;
```

Câu đầu coi mọi discount chưa biết là 0 và đưa chúng vào mẫu số. Câu sau chỉ tính trên discount đã biết. Chọn câu nào là quyết định nghiệp vụ, không chỉ là lựa chọn cú pháp.

## 5. NULL trong JOIN và điều kiện so khớp

### 5.1. Equality JOIN không khớp NULL với NULL

```sql
SELECT *
FROM customers c
JOIN customer_preferences p
    ON c.customer_id = p.customer_id;
```

Nếu khóa nối ở một phía là NULL, phép = tạo UNKNOWN và hàng không khớp. Hai giá trị NULL cũng không khớp nhau trong equality join thông thường.

Khóa chính thường không cho phép NULL, nên khóa nối chính nên được thiết kế rõ. Nếu cột tham chiếu nullable vì quan hệ là tùy chọn, không có dòng con là một biểu diễn khác với dòng con có trường nullable.

### 5.2. LEFT JOIN và NULL sinh ra từ phía thiếu

```sql
SELECT
    c.customer_id,
    p.preference_id,
    p.language
FROM customers c
LEFT JOIN customer_preferences p
    ON p.customer_id = c.customer_id;
```

Nếu khách hàng chưa có dòng preferences, các cột từ p được trả thành NULL. Điều này không chứng minh bản ghi preferences có tồn tại với language = NULL; nó có thể có nghĩa không tìm thấy dòng tương ứng.

Khi cần phân biệt hai trường hợp, kiểm tra một khóa của bảng bên phải vốn được khai báo NOT NULL, ví dụ p.preference_id IS NULL để nhận diện không có dòng match.

### 5.3. Điều kiện ở WHERE có thể biến LEFT JOIN thành INNER JOIN

```sql
SELECT c.customer_id, p.language
FROM customers c
LEFT JOIN customer_preferences p
    ON p.customer_id = c.customer_id
WHERE p.language = 'vi';
```

Điều kiện WHERE loại các hàng không có preferences vì p.language = 'vi' là UNKNOWN khi p không có dòng. Nếu muốn giữ tất cả khách hàng nhưng chỉ nối preferences tiếng Việt, đặt điều kiện ở ON:

```sql
SELECT c.customer_id, p.language
FROM customers c
LEFT JOIN customer_preferences p
    ON p.customer_id = c.customer_id
   AND p.language = 'vi';
```

Vị trí đặt điều kiện làm thay đổi ngữ nghĩa kết quả.

## 6. NULL trong ràng buộc và chỉ mục

### 6.1. NOT NULL

Nếu trường bắt buộc phải có, hãy dùng NOT NULL:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    product_name TEXT NOT NULL,
    stock_quantity INTEGER NOT NULL CHECK (stock_quantity >= 0)
);
```

Không nên chỉ dựa vào giao diện để buộc người dùng nhập. Ràng buộc database bảo vệ dữ liệu từ mọi client, batch import và tác vụ nền.

### 6.2. CHECK và UNKNOWN

Trong PostgreSQL, một CHECK constraint được xem là đạt nếu biểu thức trả TRUE hoặc NULL/UNKNOWN. Vì vậy:

```sql
CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    age INTEGER CHECK (age >= 18)
);
```

cho phép age = NULL, vì NULL >= 18 là UNKNOWN và CHECK không từ chối nó. Nếu tuổi bắt buộc phải có, cần:

```sql
CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    age INTEGER NOT NULL CHECK (age >= 18)
);
```

CHECK kiểm tra miền giá trị; NOT NULL kiểm tra sự hiện diện. Hai ràng buộc có mục đích khác nhau.

### 6.3. UNIQUE và NULL

Trong PostgreSQL mặc định, UNIQUE cho phép nhiều hàng có NULL ở cột được ràng buộc, vì NULL không được coi là bằng một NULL khác theo semantics mặc định của unique constraint.

```sql
CREATE TABLE contacts (
    contact_id BIGINT PRIMARY KEY,
    external_reference TEXT UNIQUE
);
```

Có thể có nhiều hàng với external_reference IS NULL, nhưng hai giá trị reference không NULL trùng nhau sẽ bị từ chối.

Từ PostgreSQL 15, có thể khai báo UNIQUE NULLS NOT DISTINCT để coi các NULL như nhau cho mục đích duy nhất:

```sql
CREATE TABLE optional_codes (
    row_id BIGINT PRIMARY KEY,
    external_code TEXT UNIQUE NULLS NOT DISTINCT
);
```

Khi đó chỉ một hàng có external_code IS NULL được phép. Chỉ dùng khi nghiệp vụ thực sự yêu cầu quy tắc này; hãy kiểm tra phiên bản PostgreSQL đang chạy. Các hệ quản trị khác có thể có semantics UNIQUE với NULL khác nhau.

### 6.4. UNIQUE kết hợp nhiều cột

Ví dụ:

```sql
CREATE TABLE user_contacts (
    user_id BIGINT NOT NULL,
    contact_type TEXT NOT NULL,
    contact_value TEXT,
    UNIQUE (user_id, contact_type, contact_value)
);
```

Theo semantics mặc định của PostgreSQL, các hàng có contact_value IS NULL có thể không bị coi là trùng chỉ vì hai thành phần còn lại giống nhau. Nếu mỗi user chỉ được có một contact chưa biết cho một loại, cần thiết kế ràng buộc phù hợp, chẳng hạn partial unique index:

```sql
CREATE UNIQUE INDEX one_missing_contact_per_type
ON user_contacts (user_id, contact_type)
WHERE contact_value IS NULL;
```

Còn các giá trị thực được bảo vệ bằng unique constraint hoặc index tương ứng. Không nên dùng chuỗi giả 'UNKNOWN' để lách quy tắc uniqueness.

### 6.5. FOREIGN KEY và NULL

Một foreign key nullable có thể biểu diễn quan hệ tùy chọn:

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    assigned_employee_id BIGINT REFERENCES employees(employee_id)
);
```

Nếu assigned_employee_id là NULL, mặc định MATCH SIMPLE không yêu cầu phải tìm một nhân viên tương ứng. Nếu trường này bắt buộc, thêm NOT NULL. Nếu muốn phân biệt “chưa phân công” với “không cần nhân viên”, cần thêm trạng thái nghiệp vụ.

Không dùng 0 làm employee ID giả để biểu diễn chưa phân công. Cách đó có thể đòi hỏi tạo một hàng nhân viên giả, làm sai báo cáo và gây liên kết giả.

## 7. Giá trị giả (sentinel value) là gì?

Sentinel value là một giá trị đặc biệt được dành riêng để biểu thị một trạng thái khác với giá trị thông thường của miền dữ liệu. Ví dụ:

| Kiểu dữ liệu | Giá trị giả thường gặp | Ý định người thiết kế |
|---|---|---|
| Số lượng | -1 | Chưa biết số lượng |
| Giá tiền | 0 | Chưa có giá |
| ID | 0 hoặc -1 | Chưa gán đối tượng |
| Text | 'UNKNOWN', 'N/A', '?' | Chưa biết hoặc không áp dụng |
| Ngày | 1900-01-01, 1970-01-01 | Chưa có ngày |
| Boolean | false | Chưa xác định trạng thái |
| Tọa độ | 0, 0 | Không có vị trí |

Sentinel không phải lúc nào cũng sai. Một giao thức có thể quy định một mã đặc biệt nằm ngoài miền giá trị hợp lệ. Nhưng trong mô hình dữ liệu nghiệp vụ, dùng sentinel mà không có hợp đồng rõ ràng thường tạo ra dữ liệu mơ hồ và buộc mọi client phải nhớ quy ước riêng.

### 7.1. Sentinel làm mất một giá trị hợp lệ

Nếu 0 vừa có nghĩa “miễn phí” vừa có nghĩa “chưa biết giá”, hệ thống không thể phân biệt hai trường hợp.

Ví dụ:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    price NUMERIC(12, 2) NOT NULL DEFAULT 0
);
```

Nếu giá trị 0 có nghĩa chưa nhập, sản phẩm miễn phí sẽ bị báo cáo như chưa có giá. Nếu giá trị 0 là giá thật, hệ thống lại không biết sản phẩm nào chưa được định giá.

Thiết kế phù hợp hơn có thể là:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    price NUMERIC(12, 2),
    price_status TEXT NOT NULL
        CHECK (price_status IN ('PENDING', 'SET', 'NOT_APPLICABLE')),
    CHECK (
        (price_status = 'SET' AND price IS NOT NULL AND price >= 0)
        OR
        (price_status IN ('PENDING', 'NOT_APPLICABLE') AND price IS NULL)
    )
);
```

Ở đây giá 0 là giá hợp lệ khi price_status = 'SET'; trường hợp chưa định giá hoặc không áp dụng có trạng thái riêng. Ví dụ chỉ phù hợp khi nghiệp vụ thật sự cần phân biệt ba trạng thái này.

### 7.2. Sentinel làm sai thống kê

Giả sử bảng nhân viên dùng salary = -1 để biểu thị chưa nhập lương. Truy vấn:

```sql
SELECT AVG(salary)
FROM employees;
```

sẽ tính -1 vào trung bình. Nếu thay bằng NULL, AVG bỏ qua giá trị chưa biết:

```sql
SELECT AVG(NULLIF(salary, -1))
FROM employees;
```

NULLIF có thể giúp chuyển sentinel khi đọc dữ liệu cũ, nhưng đây chỉ là bước tương thích tạm thời. Cần xác minh -1 không phải giá trị hợp lệ trong miền nghiệp vụ trước khi áp dụng.

### 7.3. Sentinel làm sai điều kiện lọc

Nếu 1900-01-01 được dùng để chỉ “chưa biết ngày nghỉ việc”, truy vấn:

```sql
SELECT *
FROM employees
WHERE termination_date < DATE '2020-01-01';
```

sẽ coi tất cả nhân viên chưa biết ngày nghỉ việc như đã nghỉ từ năm 1900. Báo cáo nhân sự, thâm niên và phân tích lịch sử đều có thể sai.

Nếu cột nullable, điều kiện termination_date < DATE '2020-01-01' tự loại NULL vì kết quả UNKNOWN. Khi cần bao gồm nhân viên đang làm việc, viết điều kiện nghiệp vụ rõ ràng.

### 7.4. Sentinel tạo liên kết giả và phá ràng buộc

Nếu assigned_employee_id = 0 biểu thị chưa phân công, có thể xảy ra:

- Tạo một nhân viên ID 0 giả để thỏa FOREIGN KEY.
- Báo cáo đếm nhân viên có ID 0 như một người thật.
- JOIN tạo ra một hàng nhân viên giả.
- Mọi ứng dụng phải nhớ rằng ID 0 không phải định danh bình thường.

Nếu quan hệ là tùy chọn, NULL thường phù hợp hơn. Nếu có nhiều trạng thái, dùng trạng thái riêng.

### 7.5. Sentinel buộc mọi client phải biết quy ước ẩn

Một ứng dụng có thể coi 'N/A' là thiếu, ứng dụng khác coi đó là tên khách hàng thật. Một báo cáo lọc price > 0 có thể loại giá miễn phí. Một tác vụ ETL có thể coi -1 là số hợp lệ.

Quy ước không nằm trong schema hoặc hợp đồng sẽ dễ bị quên. Giá trị giả vì vậy tạo ra lỗi liên hệ thống và khó phát hiện.

## 8. Phân biệt các trạng thái thiếu dữ liệu

NULL có thể là lựa chọn lưu trữ hợp lý, nhưng một cột nullable không tự giải thích tại sao giá trị thiếu.

Các trạng thái thường gặp:

| Trạng thái nghiệp vụ | Ý nghĩa | Cách biểu diễn có thể phù hợp |
|---|---|---|
| Unknown | Chưa biết giá trị thật | Cột nullable; thêm reason nếu cần |
| Not provided | Người dùng chưa cung cấp | NULL + trạng thái nguồn |
| Not collected | Hệ thống chưa thu thập | NULL + collection_status |
| Pending | Đang chờ quy trình xác định | Trạng thái quy trình riêng |
| Not applicable | Thuộc tính không áp dụng | Trạng thái riêng hoặc mô hình hóa phù hợp |
| Withheld | Có giá trị nhưng không được tiết lộ | Trạng thái/permission riêng, không giả vờ là dữ liệu không tồn tại |
| No related record | Không có quan hệ hoặc dòng con | Không có hàng liên quan; FK nullable nếu quan hệ tùy chọn |
| Empty by choice | Người dùng chủ động để trống | Chuỗi rỗng chỉ khi rỗng là một giá trị có ý nghĩa |

Không phải hệ thống nào cũng cần phân biệt tất cả trạng thái. Chỉ tạo thêm trạng thái khi quy trình hoặc quyết định nghiệp vụ cần sử dụng chúng.

### 8.1. Dùng status/reason khi cần phân biệt lý do

Ví dụ thông tin ngày sinh:

```sql
CREATE TABLE customer_profiles (
    customer_id BIGINT PRIMARY KEY,
    birth_date DATE,
    birth_date_status TEXT NOT NULL
        CHECK (
            birth_date_status IN (
                'KNOWN',
                'NOT_PROVIDED',
                'WITHHELD',
                'NOT_APPLICABLE'
            )
        ),
    CHECK (
        (birth_date_status = 'KNOWN' AND birth_date IS NOT NULL)
        OR
        (birth_date_status <> 'KNOWN' AND birth_date IS NULL)
    )
);
```

Ràng buộc bảo đảm:

- Nếu trạng thái KNOWN, ngày sinh phải có giá trị.
- Nếu trạng thái khác KNOWN, ngày sinh phải là NULL.

Cần đánh giá có nên lưu WITHHELD trong cùng bảng với người có quyền đọc rộng hay không. Nếu trạng thái tiết lộ thông tin nhạy cảm, phải áp dụng phân quyền phù hợp. Trạng thái không thay thế kiểm soát truy cập.

### 8.2. Dùng bảng con khi thuộc tính có quy trình riêng

Nếu một khách hàng có thể có nhiều số điện thoại, mỗi số có loại, trạng thái xác minh và thời gian hiệu lực, không nên tạo nhiều cột phone1, phone2, phone3 rồi dùng chuỗi giả cho ô trống.

Có thể mô hình hóa:

```sql
CREATE TABLE customer_phones (
    phone_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    phone_number TEXT NOT NULL,
    phone_type TEXT NOT NULL,
    verified_at TIMESTAMPTZ,
    is_primary BOOLEAN NOT NULL DEFAULT FALSE
);
```

Nếu khách hàng chưa có số điện thoại, đơn giản là chưa có hàng trong bảng con. verified_at IS NULL có thể biểu thị số chưa xác minh, còn không có hàng có nghĩa chưa ghi nhận số nào. Hai khái niệm được tách rõ.

### 8.3. Khi nào nên dùng DEFAULT?

DEFAULT phù hợp khi có một giá trị mặc định thực sự có ý nghĩa nghiệp vụ, ví dụ trạng thái đơn hàng mới là PENDING hoặc số lần thử ban đầu là 0.

```sql
CREATE TABLE import_jobs (
    job_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    status TEXT NOT NULL DEFAULT 'PENDING',
    retry_count INTEGER NOT NULL DEFAULT 0
        CHECK (retry_count >= 0)
);
```

Ở đây PENDING và 0 là trạng thái/giá trị thật theo quy trình. DEFAULT không nên dùng để biến dữ liệu chưa biết thành một giá trị giả chỉ để tránh NULL.

## 9. Những lỗi SQL thường gặp với NULL

### 9.1. Dùng = NULL

Sai:

```sql
SELECT *
FROM customers
WHERE phone = NULL;
```

Đúng:

```sql
SELECT *
FROM customers
WHERE phone IS NULL;
```

### 9.2. Dùng COALESCE để thay tất cả thiếu bằng 0

Có thể gây sai báo cáo:

```sql
SELECT SUM(COALESCE(discount_amount, 0))
FROM order_items;
```

Nếu NULL nghĩa là chưa tính discount, phép tính có thể bị báo cáo như discount bằng 0. Cần quyết định liệu dữ liệu thiếu có được xem như 0 theo nghiệp vụ hay phải được báo riêng.

### 9.3. Dùng NOT IN với subquery có NULL

Không an toàn nếu tập con có thể chứa NULL:

```sql
SELECT *
FROM products p
WHERE p.product_id NOT IN (
    SELECT product_id
    FROM discontinued_products
);
```

Có thể viết bằng NOT EXISTS để tránh tác động của NULL trong tập con:

```sql
SELECT *
FROM products p
WHERE NOT EXISTS (
    SELECT 1
    FROM discontinued_products d
    WHERE d.product_id = p.product_id
);
```

### 9.4. So sánh hai giá trị nullable

Nếu muốn so sánh hai giá trị theo nghĩa “bằng nhau kể cả khi cả hai cùng NULL”, PostgreSQL có toán tử:

```sql
SELECT
    NULL IS NOT DISTINCT FROM NULL AS both_missing_equal,
    10 IS NOT DISTINCT FROM NULL AS one_missing;
```

IS NOT DISTINCT FROM trả TRUE nếu hai giá trị bằng nhau hoặc cả hai đều NULL; nó cho kết quả TRUE/FALSE thay vì UNKNOWN. Toán tử ngược là IS DISTINCT FROM.

Dùng khi semantics nghiệp vụ thật sự coi hai giá trị thiếu là tương đương trong phép so sánh. Không mặc định dùng để thay = ở mọi nơi.

### 9.5. Lọc NULL trong ORDER BY

Trong PostgreSQL, mặc định NULL được xếp cuối khi ASC và đầu khi DESC. Có thể chỉ định rõ:

```sql
SELECT customer_id, birth_date
FROM customers
ORDER BY birth_date ASC NULLS LAST;
```

Quy tắc này ảnh hưởng tới phân trang và kết quả sắp xếp. Nếu cột sort có NULL và dùng keyset pagination, predicate cursor phải xử lý NULL một cách rõ ràng; không áp dụng phép so sánh < hoặc > đơn giản mà không xét trạng thái NULL.

## 10. Chuyển dữ liệu sentinel cũ sang mô hình đúng

Nhiều hệ thống kế thừa đã lưu -1, 0, 'N/A' hoặc ngày giả trong nhiều năm. Không nên chạy UPDATE thay thế ngay trên production trước khi xác minh ý nghĩa và tác động.

### 10.1. Khảo sát phân bố giá trị

Ví dụ tìm sentinel trong cột ngày:

```sql
SELECT
    termination_date,
    COUNT(*) AS row_count
FROM employees
GROUP BY termination_date
ORDER BY row_count DESC;
```

Tìm giá trị nghi là sentinel:

```sql
SELECT COUNT(*) AS suspected_sentinel_rows
FROM employees
WHERE termination_date = DATE '1900-01-01';
```

Trước khi kết luận, kiểm tra hợp đồng nguồn, lịch sử dữ liệu, ứng dụng ghi và các báo cáo đang sử dụng giá trị đó. Ngày 1900-01-01 có thể là dữ liệu thật trong một số miền nghiệp vụ.

### 10.2. Kiểm tra tất cả consumer

Tìm và rà soát:

- Truy vấn SQL và view.
- Stored procedure/function.
- ORM mapping và validation.
- API contract và client.
- Báo cáo, BI và export.
- Job import/ETL.
- Trigger và constraint.
- Dashboard hoặc quy tắc cảnh báo.

Nếu chỉ đổi database mà không sửa consumer, ứng dụng cũ có thể tiếp tục ghi sentinel hoặc xử lý NULL sai.

### 10.3. Chuẩn bị migration có thể kiểm soát

Một quy trình an toàn:

1. Sao lưu và xác minh có thể khôi phục.
2. Ghi lại số lượng hàng đang dùng sentinel.
3. Xác định giá trị sentinel có chắc chắn không hợp lệ trong miền dữ liệu.
4. Cập nhật ứng dụng để đọc và ghi mô hình mới.
5. Thêm cột trạng thái/reason nếu nghiệp vụ cần phân biệt.
6. Chuyển dữ liệu theo batch hoặc transaction phù hợp.
7. Kiểm tra constraint, index và báo cáo.
8. Đối soát số hàng trước/sau.
9. Theo dõi consumer và lỗi sau triển khai.
10. Chỉ xóa logic tương thích cũ khi không còn client sử dụng.

### 10.4. Ví dụ chuyển sentinel sang NULL

Giả sử đã xác minh -1 không bao giờ là số lượng hợp lệ và có nghĩa “chưa kiểm kê”:

```sql
BEGIN;

UPDATE inventory
SET quantity = NULL
WHERE quantity = -1;

COMMIT;
```

Sau đó, nếu quantity là giá trị tùy chọn, có thể giữ nullable và thêm constraint cho các giá trị đã biết:

```sql
ALTER TABLE inventory
ADD CONSTRAINT inventory_quantity_nonnegative
CHECK (quantity >= 0);
```

Vì CHECK cho phép UNKNOWN, quantity = NULL vẫn đạt constraint. Nếu quantity bắt buộc phải có trước khi bán, không thể chỉ thêm CHECK; cần xác định trạng thái kiểm kê và quy trình hoàn tất trước khi đặt NOT NULL.

### 10.5. Tránh migration làm mất phân biệt

Nếu sentinel có nhiều ý nghĩa, không chuyển tất cả thành NULL ngay. Ví dụ 'N/A' có thể đang đại diện cho:

- Chưa thu thập.
- Người dùng từ chối cung cấp.
- Không áp dụng.
- Không tìm thấy dữ liệu nguồn.

Hãy dùng nguồn khác hoặc quy tắc nghiệp vụ để phân loại. Nếu không đủ bằng chứng, giữ giá trị gốc trong vùng migration/audit và đánh dấu trạng thái chưa xác định; không tự bịa ý nghĩa.

## 11. Kiểm thử và giám sát dữ liệu thiếu

### 11.1. Kiểm thử theo từng trạng thái

Với mỗi cột nullable, tạo test cho:

- Giá trị hợp lệ thông thường.
- NULL.
- 0 hoặc giá trị biên nếu miền cho phép.
- Chuỗi rỗng và chuỗi chỉ có dấu cách nếu là text.
- Sentinel cũ trong quá trình migration.
- Giá trị không hợp lệ.
- Trạng thái nghiệp vụ không tương thích với giá trị.

Ví dụ với birth_date_status, cần thử KNOWN + NULL và NOT_PROVIDED + ngày có giá trị; cả hai phải bị constraint từ chối.

### 11.2. Theo dõi tỷ lệ NULL

```sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(phone) AS rows_with_phone,
    COUNT(*) FILTER (WHERE phone IS NULL) AS rows_without_phone,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE phone IS NULL)
        / NULLIF(COUNT(*), 0),
        2
    ) AS missing_phone_percent
FROM customers;
```

Tỷ lệ NULL tăng đột ngột có thể chỉ ra lỗi import, form không gửi trường hoặc tích hợp bị hỏng. Nhưng tỷ lệ cao không tự động có nghĩa dữ liệu xấu; cần so với mục tiêu thu thập và kỳ vọng nghiệp vụ.

### 11.3. Theo dõi sentinel và chuỗi giả

Có thể kiểm tra:

```sql
SELECT COUNT(*) AS suspicious_phone_rows
FROM customers
WHERE phone IN ('UNKNOWN', 'N/A', '?', '0');
```

Danh sách sentinel phải được xây dựng từ hợp đồng dữ liệu thực tế. Không tìm và thay mọi chuỗi có từ "unknown" một cách mù quáng; người dùng có thể có tên hoặc nội dung hợp lệ chứa từ đó.

### 11.4. Data quality rules

Đưa quy tắc chất lượng vào pipeline:

- Trường bắt buộc không được NULL.
- Trường tùy chọn phải dùng đúng semantics.
- Không dùng sentinel ngoài miền đã định nghĩa.
- Trạng thái và giá trị phải nhất quán.
- Tỷ lệ thiếu không vượt ngưỡng nghiệp vụ.
- Báo cáo phải phân biệt chưa biết với giá trị 0.
- Import phải ghi nhận số hàng bị thiếu, sai kiểu hoặc bị cách ly.

## 12. Những sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Dùng = NULL | Điều kiện trả UNKNOWN, không lọc được hàng | Dùng IS NULL/IS NOT NULL |
| Coi NULL là 0 | Mất phân biệt giữa chưa biết và giá trị 0 thật | Giữ NULL hoặc có trạng thái riêng |
| Dùng -1 làm thiếu dữ liệu | Sai AVG, MIN, range và miền giá trị | Dùng NULL và reason/status nếu cần |
| Dùng 'UNKNOWN' trong cột text | Chuỗi giả có thể bị coi là dữ liệu thật | Chuẩn hóa trạng thái thiếu |
| Dùng ngày 1900 làm chưa biết | Sai lọc thời gian và thống kê | Dùng NULL hoặc trạng thái riêng |
| Dùng DEFAULT để che thiếu dữ liệu | Giá trị giả được ghi như giá trị thật | Chỉ đặt default có ý nghĩa nghiệp vụ |
| Dùng CHECK mà không NOT NULL | NULL vẫn có thể qua CHECK | Kết hợp NOT NULL nếu bắt buộc |
| Không hiểu UNIQUE với NULL | Cho phép hoặc từ chối duplicate ngoài ý muốn | Chọn semantics và index phù hợp |
| Dùng NOT IN khi subquery có NULL | Có thể không trả hàng mong muốn | Dùng NOT EXISTS hoặc lọc NULL có chủ đích |
| COALESCE mọi NULL thành 0 | Sai trung bình và báo cáo | Chỉ thay khi nghiệp vụ định nghĩa |
| Gộp mọi lý do thiếu thành một NULL | Không biết pending, withheld hay not applicable | Thêm status/reason nếu cần |
| Chuyển sentinel không khảo sát | Có thể biến dữ liệu thật thành thiếu | Phân tích nguồn và consumer trước migration |

## 13. Quy trình thiết kế một cột có thể thiếu

### Bước 1. Xác định miền giá trị hợp lệ

Ví dụ quantity có thể từ 0 trở lên. 0 là giá trị hợp lệ, không được dùng làm sentinel.

### Bước 2. Xác định trường có bắt buộc không

Nếu mọi bản ghi hợp lệ đều phải có quantity, dùng NOT NULL và kiểm tra đầu vào. Nếu có giai đoạn chưa kiểm kê, cần mô hình hóa trạng thái đó.

### Bước 3. Định nghĩa ý nghĩa của thiếu

Hỏi nghiệp vụ có cần phân biệt unknown, not provided, not applicable, withheld hoặc pending không.

### Bước 4. Chọn mô hình

- Nullable column khi chỉ cần biểu diễn chưa có giá trị.
- Nullable + status/reason khi cần biết lý do thiếu.
- Bảng con khi thuộc tính có nhiều giá trị hoặc vòng đời riêng.
- DEFAULT khi giá trị mặc định là một trạng thái thật.
- Không dùng sentinel nằm trong miền dữ liệu hợp lệ.

### Bước 5. Đặt ràng buộc ở database

Dùng NOT NULL, CHECK, UNIQUE, FOREIGN KEY và policy phù hợp để bảo vệ invariants.

### Bước 6. Thiết kế truy vấn và báo cáo

Dùng IS NULL, COUNT(column), COALESCE và điều kiện JOIN đúng semantics. Xác định rõ thiếu dữ liệu được tính, loại trừ hay báo riêng.

### Bước 7. Kiểm thử và giám sát

Kiểm tra các trạng thái, migration và tỷ lệ thiếu; cảnh báo khi dữ liệu thay đổi bất thường.

## 14. Bài tập tự kiểm tra

### Bài 1. NULL và 0

Một bảng tồn kho có quantity = 0 và quantity = NULL.

**Hỏi:** Hai hàng có ý nghĩa gì khác nhau?

**Đáp án:** 0 là đã biết số lượng bằng không; NULL là chưa có giá trị được lưu, có thể chưa kiểm kê hoặc chưa đồng bộ. Không tự coi NULL là hết hàng.

### Bài 2. So sánh NULL

Kết quả của SELECT NULL = NULL là gì?

**Đáp án:** UNKNOWN (PostgreSQL hiển thị NULL), không phải TRUE. Dùng IS NULL để kiểm tra thiếu dữ liệu.

### Bài 3. WHERE và UNKNOWN

Một hàng có credit_limit = NULL. Truy vấn WHERE credit_limit > 100000 có trả hàng đó không?

**Đáp án:** Không. Điều kiện là UNKNOWN và WHERE chỉ giữ hàng có điều kiện TRUE.

### Bài 4. NOT IN

Subquery của NOT IN trả về các ID 1, 2 và NULL.

**Hỏi:** Vì sao kết quả có thể rỗng ngoài dự kiến?

**Đáp án:** So sánh với NULL tạo UNKNOWN; NOT IN có thể trở thành UNKNOWN cho các giá trị không khớp. Dùng NOT EXISTS với điều kiện so khớp phù hợp.

### Bài 5. COUNT

Bảng có 100 khách hàng, trong đó 80 hàng có phone và 20 hàng NULL.

**Hỏi:** COUNT(*) và COUNT(phone) trả về gì?

**Đáp án:** COUNT(*) = 100; COUNT(phone) = 80. COUNT(column) bỏ qua NULL.

### Bài 6. CHECK

Cột age INTEGER CHECK (age >= 18) có cho phép NULL trong PostgreSQL không?

**Đáp án:** Có. Biểu thức CHECK trả UNKNOWN khi age là NULL và được xem là đạt. Thêm NOT NULL nếu tuổi bắt buộc.

### Bài 7. UNIQUE

Một cột có UNIQUE trong PostgreSQL mặc định có thể chứa nhiều NULL không?

**Đáp án:** Có. Mặc định các NULL không bị coi là trùng cho unique constraint. Từ PostgreSQL 15 có thể dùng UNIQUE NULLS NOT DISTINCT nếu muốn coi NULL là không phân biệt.

### Bài 8. Sentinel ngày

Một hệ thống dùng 1900-01-01 cho ngày nghỉ việc chưa biết.

**Hỏi:** Truy vấn nhân viên nghỉ trước năm 2020 bị sai thế nào?

**Đáp án:** Ngày giả bị coi là ngày thật và thỏa điều kiện nhỏ hơn 2020. Dùng NULL hoặc trạng thái riêng sau khi xác minh và chuyển đổi dữ liệu cũ.

### Bài 9. COALESCE

Một báo cáo dùng AVG(COALESCE(discount_rate, 0)).

**Hỏi:** Kết quả khác AVG(discount_rate) thế nào?

**Đáp án:** Câu đầu đưa cả hàng thiếu discount vào trung bình với giá trị 0; câu sau bỏ qua NULL. Chọn theo định nghĩa nghiệp vụ.

### Bài 10. LEFT JOIN

Một khách hàng không có dòng trong customer_preferences.

**Hỏi:** Vì sao cột preference trong kết quả LEFT JOIN là NULL?

**Đáp án:** Vì không có hàng bên phải khớp, database tạo giá trị NULL cho các cột bên phải. Cần kiểm tra khóa NOT NULL của bảng phải để phân biệt không có hàng với hàng tồn tại có trường NULL.

### Bài 11. Trạng thái thiếu

Một ngày sinh có thể đã biết, chưa cung cấp hoặc người dùng từ chối tiết lộ.

**Hỏi:** Một cột birth_date NULL có đủ không?

**Đáp án:** Chỉ đủ nếu ứng dụng không cần phân biệt lý do. Nếu quy trình cần biết lý do, thêm status/reason và constraint đảm bảo status phù hợp với giá trị.

### Bài 12. Trắc nghiệm

Thiết kế nào đúng nhất khi giá trị 0 là hợp lệ nhưng dữ liệu có thể chưa biết?

A. Dùng 0 cho cả hai trường hợp.

B. Dùng -1 cho chưa biết dù miền nghiệp vụ có thể mở rộng.

C. Dùng NULL cho chưa biết, giữ 0 là giá trị thật; thêm trạng thái riêng nếu cần phân biệt lý do thiếu.

D. Dùng chuỗi 'UNKNOWN' trong cột số.

**Đáp án:** **C**. Thiết kế giữ nguyên miền giá trị và ngữ nghĩa; trạng thái bổ sung chỉ được thêm khi nghiệp vụ cần.

## 15. Tổng kết

NULL và sentinel value không phải hai cách viết tương đương cho “không có dữ liệu”. NULL có semantics riêng trong SQL; sentinel là một giá trị cụ thể được quy ước mang ý nghĩa khác với chính giá trị đó.

- **NULL khác 0, chuỗi rỗng, dấu cách và giá trị mặc định.** Giữ sự phân biệt nếu nghiệp vụ cần.
- **SQL dùng logic ba giá trị.** So sánh với NULL thường tạo UNKNOWN; dùng IS NULL/IS NOT NULL.
- **NULL ảnh hưởng truy vấn và thống kê.** WHERE, JOIN, NOT IN, COUNT, AVG và phép tính có thể cho kết quả khác dự kiến.
- **Ràng buộc cần được thiết kế cùng nhau.** CHECK có thể cho phép UNKNOWN; dùng NOT NULL khi trường bắt buộc. Hiểu semantics UNIQUE và FOREIGN KEY với NULL.
- **Sentinel có thể làm sai dữ liệu.** Giá trị giả có thể nằm trong miền hợp lệ, làm sai thống kê, lọc, JOIN và báo cáo.
- **Không phải mọi trạng thái thiếu đều giống nhau.** Chỉ thêm status/reason khi cần phân biệt unknown, pending, not applicable, withheld hoặc not provided.
- **Migration cần khảo sát và đối soát.** Xác minh sentinel, rà soát mọi consumer, chuyển đổi có kiểm soát và kiểm tra sau triển khai.

Một mô hình dữ liệu tốt bảo toàn ý nghĩa của giá trị thật và cả trạng thái chưa có giá trị. Khi thiết kế đúng từ đầu, truy vấn và báo cáo trở nên rõ ràng, ràng buộc bảo vệ được nghiệp vụ và các hệ thống tích hợp không phải đoán những quy ước ẩn.

