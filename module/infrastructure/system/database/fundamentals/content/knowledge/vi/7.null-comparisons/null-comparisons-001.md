# NULL biểu diễn điều gì và khi nào nên cho phép thiếu giá trị

Trong một ứng dụng bán hàng, khách có thể chưa nhập **số điện thoại**, đơn hàng có thể **chưa được giao** và nhân viên hỗ trợ có thể **chưa xác minh** địa chỉ. Nếu lưu số điện thoại rỗng thành `0`, ngày giao hàng chưa có thành `1970-01-01` hoặc tình trạng chưa biết thành `false`, hệ thống sẽ tạo ra các khẳng định không có thật.

SQL cung cấp dấu chỉ đặc biệt **`NULL`** để biểu diễn trường hợp **không có giá trị SQL được biết hoặc được cung cấp cho một thuộc tính**. Nhưng dùng `NULL` sai chỗ cũng có thể khiến báo cáo, phép so sánh, JOIN và ràng buộc toàn vẹn cho kết quả bất ngờ.

Bài học thuộc chương **NULL và phép so sánh** trong học phần **DATABASE_FUNDAMENTALS**. Khái niệm này liên kết trực tiếp với mô hình quan hệ, kiểu dữ liệu, khóa và ràng buộc, truy vấn SQL, chuẩn hóa, giao dịch và chất lượng dữ liệu trong các hệ quản trị cơ sở dữ liệu.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích ý nghĩa của `NULL`, phân biệt với `0`, chuỗi rỗng, `FALSE` và các giá trị đánh dấu tự đặt.
2. Nhận diện ba tình huống nghiệp vụ: **chưa biết**, **chưa có tại thời điểm hiện tại** và **không áp dụng**.
3. Giải thích vì sao phép so sánh thông thường với `NULL` cho kết quả **UNKNOWN** trong logic ba giá trị của SQL.
4. Viết đúng các điều kiện `IS NULL`, `IS NOT NULL`, `IS DISTINCT FROM` và các biểu thức `COALESCE`, `NULLIF`, `CASE`.
5. Dự đoán ảnh hưởng của `NULL` tới `WHERE`, `JOIN`, phép tổng hợp và các ràng buộc cơ sở dữ liệu.
6. Quyết định thuộc tính nào nên cho phép `NULL`, thuộc tính nào cần `NOT NULL` và khi nào phải mô hình hóa trạng thái thiếu dữ liệu thành thông tin riêng.

## 2. NULL biểu diễn điều gì?

### 2.1. NULL là dấu chỉ thiếu giá trị, không phải một giá trị dữ liệu bình thường

Xét một dòng khách hàng:

| customer_id | full_name | phone |
|---:|---|---|
| 101 | Nguyễn An | 0901234567 |
| 102 | Trần Bình | `NULL` |

Dòng thứ hai nói rằng ở cột `phone`, cơ sở dữ liệu **không có số điện thoại để sử dụng**. Nó **không** khẳng định khách có số `0`, có số gồm một chuỗi rỗng, hay chắc chắn không sở hữu điện thoại.

`NULL` là một dấu chỉ do ngôn ngữ SQL xử lý đặc biệt. Nó có thể xuất hiện trong các cột thuộc nhiều kiểu khác nhau, nhưng không được diễn giải như một số, ngày hoặc chuỗi cụ thể. Cách gọi thường gặp là *NULL marker*.

Để hiểu đúng dữ liệu, nên hỏi: **“Thiếu theo nghĩa nào?”** Cùng một `NULL` có thể che giấu những tình huống rất khác nhau:

| Tình huống | Ví dụ | Ý nghĩa nghiệp vụ |
|---|---|---|
| **Chưa biết (unknown)** | Chưa biết số điện thoại của khách. | Có thể sẽ bổ sung khi xác minh. |
| **Chưa xảy ra/chưa được thiết lập (not yet available)** | `delivered_at` của đơn đang vận chuyển. | Sự kiện giao hàng chưa diễn ra. |
| **Không áp dụng (not applicable)** | `company_tax_code` đối với khách cá nhân khi mô hình chỉ lưu mã số thuế doanh nghiệp. | Thuộc tính không có ý nghĩa cho loại thực thể này. |
| **Chưa được cung cấp (not provided)** | Khách chọn bỏ qua trường số điện thoại tùy chọn. | Người dùng không nhập; chưa thể kết luận họ có hay không có số. |
| **Dữ liệu bị thiếu do lỗi thu thập** | Nguồn sự kiện không gửi `amount` dù hợp đồng yêu cầu. | Đây có thể là lỗi chất lượng dữ liệu, không phải trường hợp thiếu hợp lệ. |

SQL chỉ có **một dấu `NULL` thông thường**, nên nó không tự lưu được các lý do trên. Khi lý do thiếu dữ liệu ảnh hưởng tới quy trình, quyết định hoặc thống kê, phải lưu thêm trường trạng thái/lý do hoặc thiết kế mô hình thích hợp.

### 2.2. NULL khác 0, chuỗi rỗng, FALSE và “N/A”

| Biểu diễn | Ý nghĩa có thể có | Có tương đương `NULL` không? |
|---|---|---|
| `0` | Số lượng bằng không, điểm số bằng không, số dư bằng không. | **Không**; đây là một số cụ thể. |
| `''` | Chuỗi có độ dài bằng 0. | **Không** trong PostgreSQL và nhiều DBMS; Oracle xử lý chuỗi rỗng ở một số kiểu ký tự theo cách riêng. |
| `FALSE` | Khẳng định một điều kiện là sai. | **Không**; thiếu xác nhận không có nghĩa đã xác nhận sai. |
| `'N/A'` | Chuỗi ký tự do ứng dụng quy ước là “không áp dụng”. | **Không**; DBMS coi đây là văn bản nếu không có quy tắc riêng. |
| `'UNKNOWN'` | Chuỗi trạng thái do nghiệp vụ quy định. | **Không**; có thể là một mã trạng thái hợp lệ. |
| `'1900-01-01'` | Một ngày cụ thể được dùng làm giá trị giả. | **Không**; dễ gây sai báo cáo thời gian. |
| `NULL` | Không có giá trị SQL xác định tại cột/biểu thức đó. | Dấu chỉ thiếu giá trị. |

Ví dụ, **số lượng 0** là một số lượng hợp lệ và có ý nghĩa: kho đã hết hàng. **Số lượng `NULL`** có nghĩa chưa có số lượng xác định trong bản ghi; tùy nghiệp vụ, đây có thể là trường hợp cho phép hoặc là dữ liệu lỗi.

Không nên thay `NULL` bằng `0` chỉ vì ứng dụng dễ xử lý hơn. Khi tổng hợp doanh thu hoặc số lượng, quyết định đó sẽ làm dữ liệu “chưa biết” trở thành “biết chắc bằng không”.

### 2.3. Vì sao mô hình quan hệ và SQL có sự khác biệt?

Trong mô hình quan hệ cổ điển, một bộ được mô tả bằng các giá trị thuộc miền xác định của từng thuộc tính. SQL mở rộng cách làm việc với bảng để hỗ trợ **`NULL`**, đồng thời đưa vào **logic ba giá trị**.

Những nguyên tắc quen thuộc của logic hai giá trị không thể áp dụng máy móc. Với dữ liệu thiếu, một mệnh đề có thể **đúng**, **sai** hoặc **không xác định (UNKNOWN)**. Đó là lý do `NULL` cần được học cùng phép so sánh, thay vì chỉ như một “giá trị đặc biệt” trong bảng.

## 3. Logic ba giá trị: TRUE, FALSE và UNKNOWN

### 3.1. Phép so sánh thông thường với NULL

Các toán tử so sánh thông thường gồm `=`, `<>`, `!=` (nếu hệ quản trị hỗ trợ), `<`, `>`, `<=` và `>=`. Khi một toán hạng là `NULL`, kết quả so sánh thông thường là **UNKNOWN**, kể cả khi cả hai toán hạng đều là `NULL`.

| Biểu thức | Kết quả trong SQL |
|---|---|
| `5 = 5` | TRUE |
| `5 = 7` | FALSE |
| `5 = NULL` | UNKNOWN |
| `NULL = NULL` | UNKNOWN |
| `NULL <> NULL` | UNKNOWN |
| `NULL > 0` | UNKNOWN |
| `NULL IS NULL` | TRUE |
| `5 IS NULL` | FALSE |

**Vì sao `NULL = NULL` không cho TRUE?** Hai trường thiếu không chứng minh chúng chứa cùng một giá trị đã biết. SQL giữ kết quả so sánh là UNKNOWN; khi cần kiểm tra hai biểu thức có cùng trạng thái thiếu giá trị, sử dụng **phép kiểm tra NULL** chuyên biệt.

Ví dụ với PostgreSQL:

~~~sql
SELECT
    NULL = NULL AS ordinary_equality,
    NULL IS NULL AS null_test,
    5 IS NULL AS number_is_null;
~~~

Kết quả các cột lần lượt là **NULL (UNKNOWN)**, **TRUE**, **FALSE**. Trong kết quả của phép so sánh, UNKNOWN được SQL biểu diễn bằng giá trị boolean `NULL`.

### 3.2. Bảng chân trị AND, OR và NOT

Ký hiệu **T = TRUE**, **F = FALSE**, **U = UNKNOWN**:

| A | B | A AND B | A OR B |
|---|---|---|---|
| T | T | T | T |
| T | F | F | T |
| T | U | U | T |
| F | T | F | T |
| F | F | F | F |
| F | U | F | U |
| U | T | U | T |
| U | F | F | U |
| U | U | U | U |

Với phép phủ định:

| A | NOT A |
|---|---|
| T | F |
| F | T |
| U | U |

Chẳng hạn:

- `FALSE AND UNKNOWN` là `FALSE` vì một điều kiện sai đủ để cả phép AND sai.
- `TRUE OR UNKNOWN` là `TRUE` vì một điều kiện đúng đủ để phép OR đúng.
- `NOT UNKNOWN` vẫn là `UNKNOWN`.

Đặc biệt, biểu thức `x = 1 OR x <> 1` **không luôn TRUE**: nếu `x` là `NULL`, cả hai phía đều UNKNOWN nên kết quả là UNKNOWN. Khi viết điều kiện lọc, cần xét trường hợp `NULL` riêng nếu nó có ý nghĩa.

### 3.3. WHERE chỉ giữ các dòng có điều kiện TRUE

`WHERE` giữ một dòng khi biểu thức điều kiện là **TRUE**. Các dòng có điều kiện là **FALSE hoặc UNKNOWN** đều bị loại khỏi kết quả.

Giả sử bảng `customers` có ba dòng:

| customer_id | phone |
|---:|---|
| 101 | `'0901234567'` |
| 102 | `NULL` |
| 103 | `'0912345678'` |

Lệnh sau **không** trả về khách 102:

~~~sql
SELECT customer_id
FROM customers
WHERE phone <> '0901234567';
~~~

Với khách 102, `NULL <> '0901234567'` là UNKNOWN nên bị lọc đi. Muốn lấy cả những khách **chưa có số điện thoại**:

~~~sql
SELECT customer_id
FROM customers
WHERE phone <> '0901234567'
   OR phone IS NULL;
~~~

Khi câu hỏi là *“số điện thoại đã biết và khác số này”*, điều kiện ban đầu mới đúng; khi câu hỏi là *“mọi khách trừ người có đúng số này, kể cả khách chưa khai báo”*, cần điều kiện bổ sung. **Chọn điều kiện dựa trên ý nghĩa nghiệp vụ**, không chỉ trên cú pháp.

## 4. Các phép kiểm tra và hàm làm việc với NULL

Các ví dụ dưới đây sử dụng cú pháp **PostgreSQL**; phần lớn cấu trúc cơ bản cũng xuất hiện ở nhiều SQL DBMS, nhưng một số toán tử hoặc quy tắc có thể khác nhau.

### 4.1. IS NULL và IS NOT NULL

Để kiểm tra một cột có thiếu giá trị hay không:

~~~sql
SELECT customer_id, full_name
FROM customers
WHERE phone IS NULL;

SELECT customer_id, full_name
FROM customers
WHERE phone IS NOT NULL;
~~~

Không sử dụng:

~~~sql
-- Sai về mặt ý nghĩa: không tìm được các dòng NULL.
SELECT customer_id
FROM customers
WHERE phone = NULL;
~~~

Lệnh `phone = NULL` cho UNKNOWN khi đánh giá, nên không chọn được dòng theo ý định. Tương tự, `phone <> NULL` không phải cách tìm các dòng có giá trị.

### 4.2. IS DISTINCT FROM và IS NOT DISTINCT FROM

Trong PostgreSQL và những DBMS có hỗ trợ các toán tử chuẩn này, ta có thể so sánh hai biểu thức theo cách **xác định kết quả TRUE hoặc FALSE ngay cả khi có NULL**:

| a | b | `a IS DISTINCT FROM b` | `a IS NOT DISTINCT FROM b` |
|---|---|---|---|
| 5 | 5 | FALSE | TRUE |
| 5 | 7 | TRUE | FALSE |
| 5 | NULL | TRUE | FALSE |
| NULL | NULL | FALSE | TRUE |

Ví dụ:

~~~sql
SELECT
    NULL IS NOT DISTINCT FROM NULL AS both_missing,
    5 IS DISTINCT FROM NULL AS one_missing,
    5 IS DISTINCT FROM 5 AS equal_values;
~~~

Kết quả lần lượt là **TRUE**, **TRUE**, **FALSE**.

Toán tử này hữu ích khi kiểm tra **giá trị có thay đổi không** giữa hai bản ghi, hoặc khi xem hai trạng thái thiếu có được coi là tương đương trong một quy tắc nghiệp vụ. Không nên hiểu nó là bằng chứng hai giá trị bị thiếu thực sự giống nhau về thế giới bên ngoài.

### 4.3. COALESCE: lấy giá trị đầu tiên không NULL

`COALESCE(x1, x2, ...)` trả về biểu thức **không NULL đầu tiên** theo thứ tự tham số. Ví dụ dùng một văn bản thay thế để hiển thị:

~~~sql
SELECT
    customer_id,
    COALESCE(phone, 'Chưa cung cấp') AS phone_display
FROM customers;
~~~

Nếu `phone` là `NULL`, cột `phone_display` hiển thị `Chưa cung cấp`; bản ghi gốc **không bị sửa**.

Tùy yêu cầu báo cáo, ta cũng có thể viết:

~~~sql
WITH order_discounts(discount_amount) AS (
    VALUES (NULL::NUMERIC), (10::NUMERIC)
)
SELECT
    COALESCE(discount_amount, 0::NUMERIC) AS effective_discount
FROM order_discounts;
~~~

Chỉ dùng ví dụ này nếu nghiệp vụ quy định **không ghi nhận giảm giá tương đương giảm giá bằng 0**. Nếu `discount_amount` là `NULL` vì **chưa tính được mức giảm**, thay bằng 0 sẽ khiến kết quả bị hiểu sai.

### 4.4. NULLIF: trả về NULL khi hai biểu thức bằng nhau

`NULLIF(a, b)` trả về `NULL` nếu `a = b` là TRUE; nếu không thì trả về `a`. Ví dụ:

~~~sql
SELECT
    NULLIF('', '') AS empty_to_null,
    NULLIF('0901234567', '') AS kept_phone;
~~~

Biểu thức này phù hợp khi một nguồn đầu vào quy ước chuỗi rỗng là **chưa cung cấp**, nhưng phải xác nhận đó đúng là quy tắc dữ liệu. Trong quá trình nhập liệu:

~~~sql
-- Ví dụ PostgreSQL: chuẩn hóa chuỗi chỉ chứa khoảng trắng.
SELECT NULLIF(BTRIM('   '), '') AS normalized_phone;
~~~

Kết quả là `NULL`. Tuy nhiên, không nên tự động chuyển mọi chuỗi rỗng thành `NULL` đối với trường mà **chuỗi rỗng có ý nghĩa hợp lệ**.

### 4.5. CASE: thể hiện các trạng thái thiếu rõ ràng

`CASE` hữu ích để đặt nhãn dựa trên trạng thái nghiệp vụ:

~~~sql
SELECT order_id,
       CASE
           WHEN status = 'DELIVERED' THEN 'Đã giao'
           WHEN delivered_at IS NULL THEN 'Chưa có thời điểm giao'
           ELSE 'Cần kiểm tra trạng thái'
       END AS delivery_description
FROM orders;
~~~

Cách này cho phép diễn đạt điều kiện theo thứ tự ưu tiên. Tuy vậy, nếu ứng dụng đã có trạng thái giao hàng rõ ràng, **không nên chỉ suy ra trạng thái nghiệp vụ từ việc một cột có NULL hay không** khi còn nhiều khả năng như “đã hủy”, “không áp dụng” hoặc “dữ liệu bị thiếu”.

## 5. NULL ảnh hưởng thế nào đến thống kê và tổng hợp?

### 5.1. COUNT(*) khác COUNT(column)

Giả sử bảng `survey_scores` chứa:

| respondent_id | score |
|---:|---:|
| 1 | 4 |
| 2 | 5 |
| 3 | NULL |
| 4 | 0 |

Với PostgreSQL:

~~~sql
WITH survey_scores(respondent_id, score) AS (
    VALUES (1, 4), (2, 5), (3, NULL::INTEGER), (4, 0)
)
SELECT
    COUNT(*) AS total_rows,
    COUNT(score) AS answered_rows,
    COUNT(*) - COUNT(score) AS missing_scores,
    SUM(score) AS total_score,
    AVG(score::NUMERIC) AS average_answered
FROM survey_scores;
~~~

Kết quả:

| total_rows | answered_rows | missing_scores | total_score | average_answered |
|---:|---:|---:|---:|---:|
| 4 | 3 | 1 | 9 | 3.000000… |

Lý do:

- `COUNT(*)` đếm **mọi dòng**, kể cả dòng có cột `score` là NULL.
- `COUNT(score)` chỉ đếm dòng có `score IS NOT NULL`. Điểm **0** vẫn được đếm.
- `SUM(score)` và `AVG(score)` bỏ qua các giá trị NULL, nhưng vẫn tính giá trị 0.
- Trung bình ở đây là **9 / 3 = 3**, không phải 9 / 4 = 2,25.

Nếu `NULL` biểu thị “chưa trả lời”, tính trung bình trên những người **đã trả lời** có thể đúng. Nếu báo cáo cần **tỷ lệ hoàn thành**, còn phải nêu rõ một người chưa trả lời đang được xử lý như thế nào.

### 5.2. SUM và AVG trên tập chỉ chứa NULL

Trong SQL, với một tập dòng mà biểu thức tổng hợp chỉ có NULL, các hàm như `SUM` và `AVG` trả về **NULL**, còn `COUNT(column)` trả về **0**. Với tập không có dòng, `COUNT(*)` cũng trả về 0, trong khi `SUM` thường trả về NULL.

~~~sql
WITH survey_scores(respondent_id, score) AS (
    VALUES (1, 4), (2, 5), (3, NULL::INTEGER), (4, 0)
)
SELECT
    COUNT(*) AS rows_found,
    SUM(score) AS sum_score,
    AVG(score) AS avg_score
FROM survey_scores
WHERE respondent_id = -1;
~~~

Nếu không có bản ghi nào thỏa điều kiện, `rows_found = 0`, còn `sum_score` và `avg_score` là `NULL`. Khi báo cáo cần hiển thị tổng bằng 0 nếu không có dòng, có thể dùng `COALESCE(SUM(score), 0)` **nếu** quy tắc thống kê cho phép.

### 5.3. GROUP BY, DISTINCT và ORDER BY

Khi dùng `GROUP BY`, nhiều dòng có cùng giá trị nhóm NULL thường được gom vào **một nhóm NULL**; điều này **khác với phép so sánh `NULL = NULL`** trong `WHERE`.

~~~sql
SELECT region, COUNT(*) AS customers_count
FROM customers
GROUP BY region;
~~~

Kết quả có thể gồm một nhóm `region = NULL` đại diện các khách **chưa có vùng**, bên cạnh các vùng đã biết. `COUNT(DISTINCT region)` trong SQL không đếm các giá trị NULL, nhưng `SELECT DISTINCT region` có thể trả về **một dòng NULL** nếu có bất kỳ dòng nào thiếu vùng.

Thứ tự sắp xếp NULL có thể khác giữa các DBMS và kiểu sắp xếp. PostgreSQL cho phép quy định rõ:

~~~sql
SELECT customer_id, region
FROM customers
ORDER BY region ASC NULLS LAST;
~~~

Nên dùng quy tắc sắp xếp tường minh nếu vị trí các dòng thiếu dữ liệu ảnh hưởng tới báo cáo hoặc trải nghiệm người dùng.

## 6. NULL trong JOIN, IN và NOT IN

### 6.1. INNER JOIN trên khóa có NULL

Với điều kiện `a.customer_id = b.customer_id`, dòng có khóa nối `NULL` tạo kết quả UNKNOWN và **không khớp** như một cặp bằng nhau trong `INNER JOIN`. Nếu khóa cần bắt buộc có, hãy khai báo `NOT NULL`/khóa ngoại thích hợp.

`LEFT JOIN` giữ các dòng của bảng bên trái ngay cả khi không có dòng phù hợp bên phải. Những cột thuộc phía phải được trả về là `NULL` khi không khớp:

~~~sql
SELECT c.customer_id, c.full_name, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id;
~~~

Một cột bên phải là NULL sau `LEFT JOIN` có thể do **không có dòng phù hợp**, hoặc do **cột đó thực sự NULL trong dòng phù hợp**. Nếu cần phát hiện không có dòng, nên kiểm tra một cột bên phải vốn chắc chắn `NOT NULL`, thường là khóa chính:

~~~sql
SELECT c.customer_id, c.full_name
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL;
~~~

Đây là ví dụ liệt kê khách không có đơn hàng. Một cách khác thường rõ ý nghĩa hơn là dùng `NOT EXISTS`.

### 6.2. WHERE trên bảng bên phải có thể làm mất ý nghĩa LEFT JOIN

Ví dụ dưới đây chỉ giữ những dòng đã khớp với đơn có trạng thái `DELIVERED`:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'DELIVERED';
~~~

Những khách không có đơn sẽ bị loại vì `NULL = 'DELIVERED'` là UNKNOWN. Nếu mục tiêu là **giữ tất cả khách** và chỉ nối những đơn đã giao, đưa điều kiện lọc vào `ON`:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'DELIVERED';
~~~

Hai truy vấn trả lời **hai câu hỏi khác nhau**. Cần kiểm tra yêu cầu trước khi chọn vị trí đặt điều kiện.

### 6.3. Bẫy NOT IN khi tập so sánh có NULL

`NOT IN` dễ gây bất ngờ nếu danh sách hoặc truy vấn con chứa `NULL`:

~~~sql
SELECT
    1 NOT IN (2, NULL) AS one_not_in_list,
    2 NOT IN (2, NULL) AS two_not_in_list;
~~~

Trong PostgreSQL, kết quả lần lượt là `NULL` (UNKNOWN) và `FALSE`. Giá trị 1 khác 2 nhưng không thể xác định nó có khác phần tử chưa biết hay không.

Vì vậy, khi tìm khách **chưa có đơn hàng**, dùng `NOT EXISTS` thường dễ kiểm soát hơn:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
~~~

Nếu chọn `NOT IN (SELECT ...)`, phải hiểu rõ liệu cột truy vấn con **có thể chứa NULL** hay không. Không nên loại NULL một cách tùy tiện nếu việc loại bỏ thay đổi ý nghĩa của yêu cầu.

## 7. NULL và các ràng buộc toàn vẹn

### 7.1. NOT NULL và PRIMARY KEY

`NOT NULL` quy định mỗi dòng phải có một giá trị SQL cho thuộc tính:

~~~sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name   TEXT NOT NULL,
    email       TEXT NOT NULL,
    phone       TEXT
);
~~~

Trong ví dụ:

- `customer_id` là khóa chính: **duy nhất và không NULL**.
- `full_name`, `email` là thông tin được thiết kế là bắt buộc.
- `phone` không có `NOT NULL` nên có thể thiếu nếu nghiệp vụ cho phép.

Một cột `NOT NULL` vẫn có thể chứa chuỗi rỗng `''` trong PostgreSQL. Nếu muốn cấm chuỗi rỗng/toàn khoảng trắng, cần ràng buộc khác hoặc kiểm tra ở ứng dụng:

~~~sql
ALTER TABLE customers
ADD CONSTRAINT full_name_not_blank
CHECK (BTRIM(full_name) <> '');
~~~

`NOT NULL` chỉ giải quyết **sự tồn tại của giá trị**; nó không tự chứng minh giá trị đúng định dạng hoặc đúng nghiệp vụ.

### 7.2. UNIQUE và NULL

Trong PostgreSQL mặc định, ràng buộc `UNIQUE` cho phép nhiều dòng có `NULL` ở cùng cột, vì những dấu thiếu giá trị không bị xem như các giá trị bằng nhau để kiểm tra trùng lặp:

~~~sql
ALTER TABLE customers
ADD CONSTRAINT unique_customer_phone UNIQUE (phone);
~~~

Với ràng buộc mặc định này, nhiều khách **chưa khai báo số điện thoại** có thể cùng tồn tại, nhưng hai số điện thoại giống nhau và **không NULL** sẽ bị coi là trùng. Điều đó phù hợp nếu nghiệp vụ yêu cầu “**số điện thoại nào đã cung cấp phải là duy nhất**”.

Hành vi `UNIQUE` đối với NULL khác nhau giữa các DBMS. PostgreSQL phiên bản mới còn có cú pháp `UNIQUE NULLS NOT DISTINCT` để thay đổi cách kiểm tra NULL; chỉ dùng khi đúng nhu cầu nghiệp vụ và phiên bản hỗ trợ. Không nên suy đoán quy tắc NULL của một hệ quản trị từ tên ràng buộc chung.

### 7.3. FOREIGN KEY và NULL

Nếu một cột khóa ngoại cho phép NULL, nhiều DBMS cho phép bản ghi đó **không tham chiếu** bản ghi nào:

~~~sql
CREATE TABLE support_tickets (
    ticket_id   BIGINT PRIMARY KEY,
    customer_id BIGINT REFERENCES customers(customer_id),
    subject     TEXT NOT NULL
);
~~~

Điều này hữu ích khi một yêu cầu hỗ trợ có thể được tạo **trước khi xác định khách hàng**. Nếu mọi ticket bắt buộc phải gắn với khách hàng, dùng:

~~~sql
customer_id BIGINT NOT NULL REFERENCES customers(customer_id)
~~~

Với **khóa ngoại nhiều cột**, quy tắc xử lý NULL còn phụ thuộc lựa chọn `MATCH SIMPLE` hoặc `MATCH FULL` và hỗ trợ của DBMS. Không nên mặc định mọi tổ hợp có NULL đều được xử lý như khóa ngoại một cột.

### 7.4. CHECK và UNKNOWN

Trong SQL, `CHECK` thường từ chối bản ghi khi điều kiện là **FALSE**; điều kiện **TRUE hoặc UNKNOWN** được chấp nhận. Ví dụ:

~~~sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    stock      INTEGER CHECK (stock >= 0)
);
~~~

Nếu `stock` là NULL, biểu thức `stock >= 0` là UNKNOWN, nên ràng buộc `CHECK` **không tự cấm NULL**. Muốn tồn kho luôn có giá trị không âm:

~~~sql
CREATE TABLE products_strict (
    product_id BIGINT PRIMARY KEY,
    stock      INTEGER NOT NULL CHECK (stock >= 0)
);
~~~

Đây là ví dụ quan trọng khi thiết kế **miền giá trị và toàn vẹn dữ liệu**: ràng buộc phạm vi và ràng buộc không thiếu giá trị là hai yêu cầu khác nhau.

### 7.5. DEFAULT không tự thay mọi NULL bằng giá trị mặc định

Trong PostgreSQL, `DEFAULT` được áp dụng khi câu `INSERT` **bỏ qua cột** hoặc dùng từ khóa `DEFAULT`. Nếu ứng dụng **chủ động gửi `NULL`**, hệ quản trị không tự đổi NULL thành giá trị mặc định:

~~~sql
CREATE TABLE jobs (
    job_id BIGINT PRIMARY KEY,
    retry_count INTEGER NOT NULL DEFAULT 0
);

-- Hợp lệ: retry_count nhận giá trị mặc định 0.
INSERT INTO jobs(job_id) VALUES (1);

-- Bị từ chối: truyền NULL tường minh cho cột NOT NULL.
INSERT INTO jobs(job_id, retry_count) VALUES (2, NULL);
~~~

Nếu API có thể gửi giá trị thiếu, cần quy định rõ giữa **bỏ qua thuộc tính**, **gửi NULL** và **gửi giá trị 0**.

## 8. Khi nào nên cho phép thiếu giá trị?

Quyết định `NULL` nên xuất phát từ **quy tắc nghiệp vụ**, không chỉ từ việc lập trình viên muốn đơn giản hóa câu lệnh `INSERT`.

### 8.1. Trường hợp nên cân nhắc cho phép NULL

| Tình huống | Ví dụ | Lý do |
|---|---|---|
| **Thông tin thật sự tùy chọn** | Số điện thoại phụ, tên đệm, ghi chú đơn hàng. | Bản ghi vẫn có ý nghĩa khi không có thông tin này. |
| **Giá trị chưa tồn tại ở giai đoạn hiện tại** | `delivered_at` trước khi đơn được giao. | Không thể ghi thời điểm của một sự kiện chưa xảy ra. |
| **Quan hệ tùy chọn** | `assigned_agent_id` của ticket chưa được phân công. | Có thể chưa có bản ghi đích để tham chiếu. |
| **Chưa biết nhưng vẫn được phép tiếp nhận bản ghi** | Năm sinh khách chưa được xác minh. | Nghiệp vụ chấp nhận lưu khách trước và bổ sung sau. |
| **Một số trường không áp dụng cho mọi đối tượng** | `company_tax_code` cho khách cá nhân. | Có thể dùng NULL nếu không cần phân biệt nguyên nhân thiếu; đôi khi nên tách mô hình. |

Với trường **không áp dụng**, `NULL` chỉ là một lựa chọn khi ứng dụng không cần phân biệt nó với “chưa biết”. Nếu khác biệt này quyết định luồng xử lý, nên có cấu trúc biểu diễn riêng.

### 8.2. Trường hợp thường nên dùng NOT NULL

- **Định danh chính** của bản ghi: khóa chính phải có và duy nhất.
- **Khóa ngoại bắt buộc** để bảo đảm bản ghi gắn với đối tượng chủ quản, chẳng hạn đơn hàng phải thuộc một khách hàng xác định.
- **Thông tin cốt lõi** mà hệ thống không thể xử lý đúng nếu thiếu: loại tiền tệ khi lưu số tiền đa tiền tệ, thời điểm tạo bản ghi nếu là dữ liệu sự kiện bắt buộc, trạng thái xử lý có quy tắc rõ.
- **Số đếm hoặc tổng đã biết** mà 0 là giá trị hợp lệ và có ý nghĩa, như `stock` của hàng đã nhập kho hoặc `retry_count`.
- **Trường phục vụ kiểm soát toàn vẹn** hoặc đối soát mà nghiệp vụ yêu cầu phải được xác minh trước khi chấp nhận.

Không phải mọi cột tiền đều tự động phải `NOT NULL`: một dòng bảng **đề nghị báo giá chưa hoàn tất** có thể chưa có giá. Tuy nhiên, dòng **thanh toán đã chốt** thường cần số tiền và loại tiền hợp lệ. Cần mô tả **giai đoạn và trạng thái nghiệp vụ** để đưa ra ràng buộc đúng.

### 8.3. Khi cần phân biệt nhiều lý do thiếu, hãy mô hình hóa chúng

Giả sử một biểu mẫu hỏi về mã số thuế. Nếu `tax_code` là NULL, người vận hành không biết:

1. Khách là cá nhân nên **không áp dụng**;
2. Khách là doanh nghiệp nhưng **chưa cung cấp**;
3. Khách đã cung cấp nhưng **đang chờ xác minh**.

Nếu quy trình và báo cáo cần phân biệt, có thể thêm `customer_type`, `tax_code_status` và các ràng buộc tương ứng:

~~~sql
CREATE TABLE customer_tax_profiles (
    customer_id BIGINT PRIMARY KEY REFERENCES customers(customer_id),
    customer_type VARCHAR(12) NOT NULL
        CHECK (customer_type IN ('PERSON', 'COMPANY')),
    tax_code TEXT,
    tax_code_status VARCHAR(16) NOT NULL
        CHECK (tax_code_status IN ('NOT_APPLICABLE',
                                  'MISSING', 'PENDING', 'VERIFIED')),
    CHECK (
        (customer_type = 'PERSON'
          AND tax_code IS NULL
          AND tax_code_status = 'NOT_APPLICABLE')
        OR
        (customer_type = 'COMPANY'
          AND tax_code_status IN ('MISSING', 'PENDING', 'VERIFIED'))
    ),
    CHECK (tax_code_status <> 'VERIFIED' OR tax_code IS NOT NULL)
);
~~~

Đây chỉ là thiết kế minh họa. Một hệ thống thật cần định nghĩa quy tắc cho từng trạng thái, kiểm tra định dạng mã số thuế và xác định liệu một công ty được phép ở trạng thái “chưa có mã” hay không. Bài học là **NULL không thể tự nói nguyên nhân bị thiếu**; thông tin có giá trị nghiệp vụ phải được mô hình hóa.

### 8.4. Ví dụ đầy đủ: ngày giao hàng chỉ có sau khi giao thành công

Ta thiết kế một bảng đơn hàng trong PostgreSQL với ba trạng thái `NEW`, `IN_TRANSIT`, `DELIVERED`:

~~~sql
CREATE TABLE orders (
    order_id     BIGINT PRIMARY KEY,
    customer_id  BIGINT NOT NULL REFERENCES customers(customer_id),
    status       VARCHAR(16) NOT NULL
                 CHECK (status IN ('NEW', 'IN_TRANSIT', 'DELIVERED')),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    delivered_at TIMESTAMPTZ,
    promo_code   TEXT,
    CHECK (
        (status = 'DELIVERED' AND delivered_at IS NOT NULL)
        OR
        (status IN ('NEW', 'IN_TRANSIT') AND delivered_at IS NULL)
    ),
    CHECK (promo_code IS NULL OR BTRIM(promo_code) <> '')
);
~~~

Ý nghĩa:

- `status` và `created_at` bắt buộc có giá trị.
- `delivered_at` được phép NULL **khi đơn chưa giao** và bắt buộc không NULL **khi đơn đã giao**; ràng buộc bảo vệ cả hai chiều trong mô hình ba trạng thái này.
- `promo_code` là tùy chọn; chuỗi rỗng/toàn khoảng trắng không được dùng thay cho NULL.
- `customer_id` phải trỏ đến khách hàng tồn tại.

Ví dụ chèn và truy vấn:

~~~sql
INSERT INTO orders(order_id, customer_id, status, delivered_at)
VALUES
    (1001, 101, 'NEW', NULL),
    (1002, 101, 'DELIVERED', '2026-12-02 10:00:00+07');

SELECT order_id
FROM orders
WHERE delivered_at IS NULL;
~~~

Truy vấn trả `1001`, vì đơn này chưa có thời điểm giao. Việc lưu `NULL` khác với đưa vào một ngày giả. Khi chuyển đơn sang trạng thái `DELIVERED`, ứng dụng cần cập nhật **cả trạng thái và thời gian giao** theo một thao tác nhất quán:

~~~sql
-- Đơn 1001 trước hết chuyển sang trạng thái đang vận chuyển.
UPDATE orders
SET status = 'IN_TRANSIT'
WHERE order_id = 1001
  AND status = 'NEW';

-- Chỉ đơn đang vận chuyển mới được đánh dấu đã giao.
UPDATE orders
SET status = 'DELIVERED',
    delivered_at = CURRENT_TIMESTAMP
WHERE order_id = 1001
  AND status = 'IN_TRANSIT';
~~~

Câu `UPDATE` thứ hai minh họa điều kiện chuyển từ `IN_TRANSIT` sang `DELIVERED`; nếu đơn 1001 vẫn là `NEW` thì nó **không cập nhật dòng nào**. Trong ví dụ, lệnh đầu đưa đơn 1001 từ `NEW` sang `IN_TRANSIT` để lệnh sau có thể hoàn thành. Ứng dụng cần kiểm tra số dòng ảnh hưởng và thực hiện đúng các bước chuyển trạng thái theo nghiệp vụ. Khi có nhiều bước thay đổi liên quan, cần phối hợp bằng **giao dịch** thích hợp.

### 8.5. Khi trường tùy chọn thực chất là một thực thể riêng

Không phải cứ một thuộc tính được phép NULL là thiết kế một cột nullable sẽ tối ưu. Nếu mỗi khách có thể có **nhiều số điện thoại**, lưu `phone1`, `phone2`, `phone3` với nhiều NULL khiến schema khó mở rộng. Có thể tách thành:

~~~sql
CREATE TABLE customer_phones (
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    phone       TEXT NOT NULL,
    phone_type  VARCHAR(20) NOT NULL,
    PRIMARY KEY (customer_id, phone)
);
~~~

Một khách không có số điện thoại thì **không có dòng** trong `customer_phones`. Điều này thường phù hợp hơn cho thuộc tính **lặp nhiều lần**. Tuy nhiên, việc tách bảng không giải quyết mọi vấn đề “chưa biết” hoặc “không áp dụng”; vẫn cần xác định trạng thái theo yêu cầu nghiệp vụ.

## 9. Nhập liệu, đổi schema và kiểm soát chất lượng

### 9.1. Phân biệt dữ liệu đầu vào thiếu, NULL và chuỗi rỗng

Một API gửi JSON có thể có ba dạng:

~~~json
{ "customer_id": 101 }
~~~

~~~json
{ "customer_id": 101, "phone": null }
~~~

~~~json
{ "customer_id": 101, "phone": "" }
~~~

Chúng có thể mang ba ý nghĩa khác nhau trong hợp đồng API:

- **Không có khóa `phone`:** bên gửi không cung cấp trường; ở API cập nhật từng phần, thường có nghĩa là **giữ nguyên** giá trị cũ.
- **Khóa `phone` có giá trị JSON `null`:** bên gửi muốn thể hiện thiếu giá trị; ở API cập nhật, có thể có nghĩa là **xóa** số điện thoại hiện có.
- **Khóa `phone` có chuỗi `""`:** bên gửi đã cung cấp một chuỗi rỗng, có thể không hợp lệ hoặc cần chuẩn hóa theo hợp đồng dữ liệu.

Đây là các **quy ước API**, không phải hành vi tự động của SQL. Ứng dụng phải định nghĩa và kiểm tra chúng rõ ràng, nhất là với thao tác PATCH.

Trong PostgreSQL, JSONB còn phân biệt **khóa tồn tại** với **khóa không tồn tại**:

~~~sql
SELECT
    '{"phone":null}'::JSONB ? 'phone' AS key_with_json_null,
    '{}'::JSONB ? 'phone' AS key_missing;
~~~

Kết quả lần lượt là `TRUE` và `FALSE`. Khi trích xuất bằng một số toán tử JSON của PostgreSQL, **giá trị JSON null** và **khóa vắng mặt** có thể cùng trở thành **SQL NULL**, nên cần kiểm tra sự tồn tại của khóa trước khi quyết định ý nghĩa.

### 9.2. Chuyển một cột nullable thành NOT NULL

Khi nghiệp vụ quyết định thông tin phải bắt buộc, không nên đổi schema mà chưa kiểm tra bản ghi cũ. Ví dụ muốn cột `email` của `customers` luôn có giá trị:

~~~sql
SELECT COUNT(*) AS missing_email_rows
FROM customers
WHERE email IS NULL;
~~~

Sau khi xác minh nguồn dữ liệu và **bổ sung giá trị thật, đúng nghiệp vụ** cho các dòng thiếu, mới cân nhắc:

~~~sql
ALTER TABLE customers
ALTER COLUMN email SET NOT NULL;
~~~

Việc đặt `NOT NULL` sẽ thất bại nếu còn dòng NULL. Cũng cần chuẩn bị việc cập nhật API, kiểm tra dữ liệu đến, các câu `INSERT` và chương trình nhập liệu. **Không tự điền email giả** để vượt qua ràng buộc.

Với bảng lớn, thao tác di trú có thể ảnh hưởng đến thời gian khóa và khả năng phục vụ; nên kiểm thử và chọn quy trình triển khai phù hợp với hệ quản trị và quy mô hệ thống.

### 9.3. Đo lường độ đầy đủ của dữ liệu

Một báo cáo chất lượng dữ liệu có thể thống kê tỉ lệ thiếu:

~~~sql
SELECT
    COUNT(*) AS total_customers,
    COUNT(phone) AS customers_with_phone,
    COUNT(*) - COUNT(phone) AS customers_without_phone,
    ROUND(
        100.0 * (COUNT(*) - COUNT(phone)) / NULLIF(COUNT(*), 0),
        2
    ) AS missing_phone_percent
FROM customers;
~~~

`NULLIF(COUNT(*), 0)` tránh phép chia cho 0 khi bảng không có dòng. Khi không có khách hàng, tỉ lệ thiếu sẽ là **NULL**, vì tỷ lệ trên mẫu số 0 không được xác định; hệ thống hiển thị nên giải thích là **không có dữ liệu để tính tỷ lệ**, thay vì mặc định tỷ lệ bằng 0%.

Chỉ số “không có số điện thoại” cũng cần bối cảnh: nếu trường này **tùy chọn**, số NULL lớn chưa chắc là lỗi. Nếu trường này **bắt buộc với một nhóm khách**, nên đo tỷ lệ thiếu trong chính nhóm đó.

## 10. Những sai lầm thường gặp

| Nhận định sai | Điều đúng cần ghi nhớ |
|---|---|
| “`NULL = NULL` là TRUE.” | So sánh bằng thông thường cho UNKNOWN; dùng `IS NULL` hoặc `IS NOT DISTINCT FROM` theo nhu cầu. |
| “`phone <> '090...'` lấy cả dòng phone NULL.” | Dòng NULL cho UNKNOWN và bị `WHERE` loại bỏ. |
| “`NULL` giống 0, chuỗi rỗng hoặc FALSE.” | Chúng có ý nghĩa khác nhau; không tự thay thế nhau. |
| “`COUNT(column)` đếm tất cả các dòng.” | Chỉ đếm các dòng mà biểu thức không NULL; `COUNT(*)` mới đếm mọi dòng. |
| “`SUM` sẽ trả 0 khi bảng không có dòng.” | Thường trả NULL; chỉ thay bằng 0 khi quy tắc báo cáo phù hợp. |
| “`CHECK(stock >= 0)` tự cấm NULL.” | UNKNOWN được chấp nhận trong CHECK; phải thêm `NOT NULL` nếu cột bắt buộc. |
| “`DEFAULT 0` tự biến mọi NULL thành 0.” | PostgreSQL chỉ áp dụng default khi bỏ qua cột hoặc dùng DEFAULT; gửi NULL tường minh là khác. |
| “Mọi lý do thiếu dữ liệu đều biểu diễn đầy đủ bằng một NULL.” | Nếu cần biết vì sao thiếu, phải có trạng thái hoặc cấu trúc mô hình bổ sung. |
| “`NOT IN` luôn giống `NOT EXISTS`.” | Khi danh sách/truy vấn con có NULL, kết quả có thể khác đáng kể. |
| “Thêm `WHERE right.col = ...` sau LEFT JOIN vẫn giữ mọi dòng trái.” | Điều kiện ở WHERE có thể loại các dòng không khớp bên phải. |

## 11. Câu hỏi tự kiểm tra

**Câu 1.** Một bảng khảo sát có các giá trị `score`: `5`, `0`, `NULL`, `3`. Giá trị của `COUNT(*)`, `COUNT(score)` và `AVG(score)` là bao nhiêu?

**Đáp án:** `COUNT(*) = 4`, `COUNT(score) = 3`, `AVG(score) = (5 + 0 + 3) / 3 = 8/3`. Giá trị 0 vẫn tham gia tổng hợp; NULL không tham gia AVG.

**Câu 2.** Tại sao `WHERE phone = NULL` không lọc được các khách chưa nhập số điện thoại? Sửa thế nào?

**Đáp án:** phép so sánh `= NULL` cho UNKNOWN nên bị `WHERE` loại. Dùng `WHERE phone IS NULL`.

**Câu 3.** Khi nào cột `delivered_at` nên là nullable, và khi nào phải có giá trị?

**Gợi ý:** trước khi giao, chưa có thời điểm giao. Khi trạng thái đơn là đã giao, cần có thời điểm hợp lệ; kết hợp kiểm tra `status` với `delivered_at`.

**Câu 4.** Một công ty dùng `tax_code = NULL` cho cả “chưa có mã” và “không phải doanh nghiệp”. Nếu nhân viên cần xử lý hai nhóm khác nhau, thiết kế nên thay đổi gì?

**Gợi ý:** thêm thông tin phân loại khách và trạng thái/lý do thiếu mã; đặt các ràng buộc phù hợp, không chỉ dựa vào NULL.

**Câu 5.** Với `x = 1` và `y = NULL`, `x NOT IN (1, NULL)` và `2 NOT IN (1, NULL)` có kết quả gì?

**Đáp án:** biểu thức thứ nhất là FALSE vì tìm thấy 1 trong danh sách; biểu thức thứ hai là UNKNOWN do không thể loại trừ giá trị NULL. Trong `WHERE`, cả hai đều không giữ dòng.

**Câu 6.** Tại sao cột `phone TEXT UNIQUE` vẫn có thể nhận nhiều dòng NULL ở PostgreSQL mặc định?

**Đáp án:** các NULL được xử lý là dấu thiếu giá trị và mặc định không bị coi là trùng nhau trong ràng buộc UNIQUE. Các số điện thoại đã biết giống nhau mới bị ràng buộc này chặn.

**Câu 7.** Cần tính tỷ lệ khách chưa có email trong bảng không có dòng. Vì sao báo cáo nên hiển thị “không có dữ liệu” thay vì 0%?

**Gợi ý:** không có mẫu số để tính tỷ lệ; 0% hàm ý đã quan sát một tập khách và không ai thiếu email, là kết luận khác.

## 12. Ghi nhớ

1. **NULL là dấu chỉ thiếu giá trị SQL**, không phải số 0, chuỗi rỗng, FALSE hoặc một mã nghiệp vụ tự đặt.
2. So sánh thông thường với NULL cho **UNKNOWN**; `WHERE` chỉ giữ điều kiện TRUE. Dùng `IS NULL`, `IS NOT NULL` và toán tử so sánh xử lý NULL phù hợp.
3. `COUNT(*)` đếm mọi dòng; `COUNT(column)`, `SUM(column)` và `AVG(column)` bỏ qua giá trị NULL theo cách khác nhau.
4. `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY` và `DEFAULT` có **ngữ nghĩa khác nhau** đối với NULL; phải hiểu hành vi DBMS đang sử dụng.
5. **Chỉ cho phép NULL khi thiếu giá trị là trạng thái hợp lệ** đối với bản ghi. Nếu lý do thiếu ảnh hưởng tới nghiệp vụ, hãy mô hình hóa trạng thái đó thành dữ liệu có cấu trúc và ràng buộc rõ ràng.
