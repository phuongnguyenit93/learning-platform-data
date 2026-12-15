# Logic ba giá trị: TRUE, FALSE và UNKNOWN

> **Chương:** NULL và phép so sánh  
> **Phạm vi:** `DATABASE_FUNDAMENTALS` — nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn, chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục và các nguyên tắc chọn, kết nối, vận hành dữ liệu.

## 1. Vì sao một điều kiện SQL có thể không đúng cũng không sai?

Giả sử trung tâm đào tạo lưu điểm đánh giá ứng viên. Một số ứng viên đã được chấm, một số chưa có kết quả:

| candidate_id | full_name | score |
|---:|---|---:|
| 101 | Linh | 85 |
| 102 | An | 70 |
| 103 | Bình | `NULL` |
| 104 | Chi | 95 |
| 105 | Dũng | `NULL` |

Điều kiện `score >= 80` trả lời như thế nào cho Bình? Ta **chưa có điểm**, nên không thể khẳng định điều kiện đúng, cũng không thể khẳng định nó sai. Trong SQL, kết quả của phép so sánh này là **UNKNOWN** (không xác định).

Đây là nền tảng của **logic ba giá trị** (*three-valued logic*, 3VL): bên cạnh `TRUE` (đúng) và `FALSE` (sai), một biểu thức điều kiện SQL còn có thể nhận `UNKNOWN`. Từ `UNKNOWN` không đồng nghĩa với `FALSE`: sự khác biệt ảnh hưởng trực tiếp đến `WHERE`, `JOIN`, `HAVING`, `CHECK`, `NOT IN`, các phép phủ định và báo cáo.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao phép so sánh thông thường với `NULL` cho kết quả `UNKNOWN`.
2. Sử dụng đúng bảng chân trị của `NOT`, `AND` và `OR` với ba giá trị.
3. Phân biệt `=`, `<>`, `IS NULL`, `IS NOT NULL` và phép so sánh nhận biết `NULL`.
4. Dự đoán chính xác hàng nào được giữ trong `WHERE`, `ON`, `HAVING` và điều kiện `CHECK`.
5. Tránh lỗi `NOT IN` có `NULL`, dùng `NOT EXISTS` khi phù hợp và đếm dữ liệu thiếu đúng cách.
6. Viết truy vấn thể hiện rõ ý nghĩa nghiệp vụ của “chưa biết”, “không có”, “chưa nhập” và giá trị thực.

## 2. Hiểu đúng `NULL` trước khi làm phép so sánh

`NULL` là **dấu hiệu không có giá trị dữ liệu** trong một ô/cột. Tùy mô hình nghiệp vụ, điều đó có thể nghĩa là chưa biết, chưa được ghi nhận, chưa áp dụng hoặc không có dữ liệu tại thời điểm này. SQL không tự phân biệt các nguyên nhân đó: ứng dụng phải quy định ý nghĩa của từng cột.

Ví dụ, `score = NULL` trong dữ liệu minh họa có thể được thiết kế để nghĩa là **chưa có kết quả chấm**. Nó không có nghĩa điểm bằng 0, không có nghĩa điểm dưới 80 và cũng không có nghĩa ứng viên trượt.

| Giá trị của `score` | Có thể kết luận `score >= 80`? | Lý do |
|---|---|---|
| `85` | `TRUE` | Có điểm và 85 lớn hơn hoặc bằng 80 |
| `70` | `FALSE` | Có điểm và 70 nhỏ hơn 80 |
| `NULL` | `UNKNOWN` | Không có giá trị để so sánh |

**`NULL` khác số 0, chuỗi rỗng và chữ `'NULL'`.** Ví dụ, trong nhiều DBMS, `''` là một chuỗi rỗng thực sự; `'NULL'` là chuỗi gồm bốn chữ cái; `0` là một số. Một số DBMS có quy tắc riêng đối với chuỗi rỗng, vì vậy khi chuyển hệ phải kiểm tra cách biểu diễn dữ liệu thiếu.

Ở mức logic, `UNKNOWN` là **kết quả của biểu thức điều kiện**. Trong hệ có kiểu `BOOLEAN`, biểu thức điều kiện không xác định có thể được biểu diễn bằng giá trị SQL `NULL` của kiểu boolean; không cần tạo một “kiểu dữ liệu thứ ba” tên UNKNOWN cho cột.

## 3. Phép so sánh thông thường gặp `NULL`

Các toán tử như `=`, `<>` (khác), `<`, `<=`, `>`, `>=` dùng để so sánh các giá trị. Với các kiểu dữ liệu thông thường và ngữ nghĩa SQL chuẩn, nếu một toán hạng là `NULL`, kết quả so sánh là `UNKNOWN`.

| Biểu thức điều kiện | Kết quả logic |
|---|---|
| `85 >= 80` | `TRUE` |
| `70 >= 80` | `FALSE` |
| `NULL >= 80` | `UNKNOWN` |
| `NULL = 80` | `UNKNOWN` |
| `NULL <> 80` | `UNKNOWN` |
| `NULL = NULL` | `UNKNOWN` |
| `NULL <> NULL` | `UNKNOWN` |

Điểm dễ nhầm nhất là **`NULL = NULL` không cho `TRUE`**. Hai vị trí đều không có giá trị không đủ để khẳng định hai giá trị có bằng nhau hay không. Tương tự, `NULL <> NULL` không cho `TRUE`.

### 3.1. Không kiểm tra `NULL` bằng dấu bằng

Sai về ý nghĩa:

```sql
-- Không tìm được dòng có score NULL bằng cách này.
SELECT candidate_id, full_name
FROM candidates
WHERE score = NULL;
```

Đúng:

```sql
SELECT candidate_id, full_name
FROM candidates
WHERE score IS NULL;
```

Để tìm các giá trị đã có điểm:

```sql
SELECT candidate_id, full_name
FROM candidates
WHERE score IS NOT NULL;
```

`IS NULL` và `IS NOT NULL` là **phép kiểm tra trạng thái thiếu giá trị**, mỗi phép trả về `TRUE` hoặc `FALSE`. Chúng không dùng toán tử bằng thông thường để so với một “giá trị tên NULL”.

### 3.2. Cẩn thận với phủ định của phép so sánh

Với điểm `NULL`:

```text
score >= 80          → UNKNOWN
NOT (score >= 80)    → UNKNOWN
score < 80           → UNKNOWN
```

Vì thế, `NOT (score >= 80)` **không tương đương với “tất cả ứng viên chưa đạt từ 80 điểm, kể cả chưa chấm”**. Nó chỉ tìm những người có điểm và không thỏa `score >= 80`. Nếu nghiệp vụ cần lấy cả ứng viên chưa chấm, phải nói rõ điều đó trong điều kiện.

## 4. Ba bảng chân trị cần thuộc

Trong bảng chân trị, viết tắt `T` = `TRUE`, `F` = `FALSE`, `U` = `UNKNOWN`.

### 4.1. Toán tử `NOT`

| P | `NOT P` |
|---|---|
| T | F |
| F | T |
| U | U |

Phủ định **không làm mất tính không xác định**. Khi chưa biết một điều kiện đúng hay sai, ta cũng chưa biết phủ định của nó đúng hay sai.

### 4.2. Toán tử `AND` và `OR`

| P | Q | `P AND Q` | `P OR Q` |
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

Hai quy tắc rất hữu ích:

- **`FALSE AND UNKNOWN = FALSE`**: chỉ cần một điều kiện chắc chắn sai thì toàn bộ phép `AND` chắc chắn sai.
- **`TRUE OR UNKNOWN = TRUE`**: chỉ cần một điều kiện chắc chắn đúng thì toàn bộ phép `OR` chắc chắn đúng.

Ngược lại, **`TRUE AND UNKNOWN = UNKNOWN`** và **`FALSE OR UNKNOWN = UNKNOWN`**, vì kết quả cuối vẫn phụ thuộc điều chưa biết.

### 4.3. Ví dụ từ điểm ứng viên

Với Bình có `score = NULL`:

```text
P: score >= 80                  → UNKNOWN
Q: score IS NULL                → TRUE

P AND Q                         → UNKNOWN
P OR Q                          → TRUE
NOT P                           → UNKNOWN
```

Không nên đồng nhất “không thể chứng minh P đúng” với “P sai”. Đây chính là lý do SQL cần logic ba giá trị.

### 4.4. Một số luật logic hai giá trị cần thận trọng

Trong logic hai giá trị, `P OR NOT P` luôn đúng. Nhưng nếu `P = UNKNOWN`:

```text
P OR NOT P   = UNKNOWN OR UNKNOWN  = UNKNOWN
P AND NOT P  = UNKNOWN AND UNKNOWN = UNKNOWN
```

Do đó, `WHERE P OR NOT P` không nhất thiết lấy tất cả các hàng. Nếu `P` là so sánh với cột có `NULL`, các hàng chưa biết có thể bị loại khỏi cả hai nhánh.

Trong SQL, không nên tự áp dụng mọi suy luận từ logic đúng/sai thông thường mà quên trường hợp `UNKNOWN`.

## 5. Tạo dữ liệu mẫu để kiểm tra

Các câu SQL từ đây dùng cú pháp gần với PostgreSQL. Ví dụ được thiết kế để có thể chạy tuần tự trên một database thử nghiệm. Với những DBMS khác, cần điều chỉnh cú pháp và hàm theo tài liệu sản phẩm.

```sql
CREATE TABLE candidates (
    candidate_id INTEGER PRIMARY KEY,
    full_name VARCHAR(80) NOT NULL,
    score INTEGER CHECK (score BETWEEN 0 AND 100),
    review_note TEXT
);

INSERT INTO candidates (candidate_id, full_name, score, review_note)
VALUES
    (101, 'Linh', 85, NULL),
    (102, 'An',   70, 'Thiếu giấy tờ'),
    (103, 'Bình', NULL, 'Chưa chấm'),
    (104, 'Chi',  95, ''),
    (105, 'Dũng', NULL, NULL);
```

Cột `score` được phép `NULL` vì chưa có `NOT NULL`. Ràng buộc `CHECK (score BETWEEN 0 AND 100)` chỉ loại giá trị đã biết nhưng nằm ngoài khoảng; việc `NULL` đi qua `CHECK` sẽ được giải thích chi tiết ở phần sau.

Khi đã chạy dữ liệu mẫu, câu truy vấn:

```sql
SELECT candidate_id, full_name, score
FROM candidates
ORDER BY candidate_id;
```

trả đúng năm hàng như bảng đầu bài.

### 5.1. Xem các điều kiện có kết quả gì

Trong PostgreSQL, một biểu thức boolean chưa xác định hiển thị như giá trị `NULL` ở kết quả. Để phân loại rõ ba giá trị mà không dựa vào cách hiển thị `NULL`, ta dùng `CASE`:

```sql
SELECT
    candidate_id,
    full_name,
    score,
    CASE
        WHEN score >= 80 THEN 'TRUE'
        WHEN score < 80 THEN 'FALSE'
        ELSE 'UNKNOWN'
    END AS at_least_80
FROM candidates
ORDER BY candidate_id;
```

| candidate_id | full_name | score | at_least_80 |
|---:|---|---:|---|
| 101 | Linh | 85 | TRUE |
| 102 | An | 70 | FALSE |
| 103 | Bình | `NULL` | UNKNOWN |
| 104 | Chi | 95 | TRUE |
| 105 | Dũng | `NULL` | UNKNOWN |

`CASE WHEN` đi vào một nhánh chỉ khi điều kiện của nhánh đó là `TRUE`. Khi `score` là `NULL`, cả `score >= 80` lẫn `score < 80` đều UNKNOWN, nên rơi vào `ELSE`. Ở đây `'UNKNOWN'` chỉ là **nhãn văn bản cho dễ nhìn**, khác với giá trị logic `UNKNOWN` thật sự.

## 6. `WHERE`: chỉ giữ hàng có điều kiện TRUE

Đây là quy tắc ứng dụng thực tế quan trọng nhất của 3VL:

| Kết quả của điều kiện `WHERE` | Hàng có được trả về? |
|---|---|
| `TRUE` | Có |
| `FALSE` | Không |
| `UNKNOWN` | Không |

Ví dụ tìm ứng viên đạt ít nhất 80 điểm:

```sql
SELECT candidate_id, full_name, score
FROM candidates
WHERE score >= 80
ORDER BY candidate_id;
```

Kết quả chỉ có **101 (Linh) và 104 (Chi)**. Bình và Dũng có điểm `NULL`, so sánh cho UNKNOWN nên không được trả về.

### 6.1. `NOT` không tự lấy được các hàng bị loại vì UNKNOWN

```sql
SELECT candidate_id, full_name, score
FROM candidates
WHERE NOT (score >= 80)
ORDER BY candidate_id;
```

Kết quả chỉ có **102 (An)**, không có 103 hoặc 105. Lý do:

```text
Linh: score >= 80 = TRUE     → NOT TRUE    = FALSE   → loại
An:   score >= 80 = FALSE    → NOT FALSE   = TRUE    → giữ
Bình: score >= 80 = UNKNOWN  → NOT UNKNOWN = UNKNOWN → loại
Chi:  score >= 80 = TRUE     → NOT TRUE    = FALSE   → loại
Dũng: score >= 80 = UNKNOWN  → NOT UNKNOWN = UNKNOWN → loại
```

Nếu yêu cầu là “người **chưa đạt** hoặc **chưa được chấm**”, hãy viết đủ hai nhánh:

```sql
SELECT candidate_id, full_name, score
FROM candidates
WHERE score < 80 OR score IS NULL
ORDER BY candidate_id;
```

Kết quả: **102, 103, 105**.

### 6.2. Một điều kiện tưởng như bao phủ mọi số vẫn bỏ qua NULL

```sql
SELECT candidate_id
FROM candidates
WHERE score >= 80 OR score < 80
ORDER BY candidate_id;
```

Kết quả: **101, 102, 104**. Hai ứng viên chưa có điểm không thuộc kết quả, vì `UNKNOWN OR UNKNOWN` vẫn là `UNKNOWN`. Nếu muốn mọi ứng viên, không cần điều kiện này; nếu cần mô tả tình trạng chấm, hãy phân loại `NULL` rõ ràng.

### 6.3. `IS TRUE`, `IS FALSE`, `IS UNKNOWN`

SQL và một số DBMS, trong đó có PostgreSQL, hỗ trợ các phép kiểm tra trực tiếp kết quả logic:

```sql
SELECT candidate_id
FROM candidates
WHERE (score >= 80) IS UNKNOWN
ORDER BY candidate_id;
```

Kết quả: **103, 105**. Với biểu thức so sánh `score >= 80` trong ví dụ, điều này tương đương `score IS NULL`.

```sql
-- PostgreSQL: giữ các hàng mà so sánh không phải TRUE,
-- tức FALSE hoặc UNKNOWN.
SELECT candidate_id
FROM candidates
WHERE (score >= 80) IS NOT TRUE
ORDER BY candidate_id;
```

Kết quả: **102, 103, 105**.

`IS NOT TRUE` khác với `NOT (...)`: cái đầu xác định điều kiện **không ở trạng thái TRUE**, nên bao gồm cả UNKNOWN; cái sau là phép phủ định 3VL và để UNKNOWN nguyên trạng.

## 7. `AND`, `OR` trong bộ lọc nghiệp vụ

Giả sử người quản lý muốn chọn các ứng viên **điểm từ 80 trở lên hoặc chưa chấm**:

```sql
SELECT candidate_id, full_name, score
FROM candidates
WHERE score >= 80 OR score IS NULL
ORDER BY candidate_id;
```

Kết quả: **101, 103, 104, 105**. Với dòng chưa chấm, vế `score >= 80` là UNKNOWN nhưng vế `score IS NULL` là TRUE, nên toàn biểu thức là TRUE.

Nếu dùng `AND`:

```sql
SELECT candidate_id
FROM candidates
WHERE score >= 80 AND score IS NULL;
```

Kết quả không có hàng nào. Với người đã có điểm, `score IS NULL` là FALSE; với người chưa có điểm, ta có `UNKNOWN AND TRUE = UNKNOWN`. Không trường hợp nào là TRUE.

### 7.1. Dùng ngoặc khi kết hợp nhiều điều kiện

Trong SQL, `NOT` có mức ưu tiên cao hơn `AND`, rồi đến `OR`. Vì vậy:

```sql
WHERE score >= 80 OR score IS NULL AND candidate_id > 103
```

được hiểu như:

```sql
WHERE score >= 80
   OR (score IS NULL AND candidate_id > 103)
```

Nếu yêu cầu là “chỉ xét ứng viên có ID > 103, đồng thời chấp nhận điểm đạt hoặc chưa chấm”, cần:

```sql
WHERE (score >= 80 OR score IS NULL)
  AND candidate_id > 103
```

Trong điều kiện có nhiều `NULL`, dấu ngoặc giúp thể hiện ý định nghiệp vụ và tránh kết quả bất ngờ.

**Không được dựa vào thứ tự viết điều kiện để bảo đảm SQL đánh giá chúng theo thứ tự từng dòng.** DBMS có thể tối ưu hoặc sắp xếp lại cách thực thi các biểu thức. Đặc biệt khi một nhánh có thể chia cho 0 hoặc ép kiểu lỗi, phải xử lý trường hợp đặc biệt một cách an toàn ngay trong biểu thức hoặc bằng cách chuẩn hóa dữ liệu đầu vào.

## 8. `JOIN ... ON`: UNKNOWN cũng không tạo ra kết quả khớp

Trong một phép `INNER JOIN` dùng điều kiện `ON`, chỉ các cặp hàng có điều kiện nối **TRUE** mới khớp. Cặp có kết quả `FALSE` hoặc `UNKNOWN` đều không được coi là khớp.

Tạo hai bảng minh họa:

```sql
CREATE TABLE departments (
    department_id INTEGER PRIMARY KEY,
    department_name VARCHAR(50) NOT NULL
);

CREATE TABLE employees (
    employee_id INTEGER PRIMARY KEY,
    employee_name VARCHAR(50) NOT NULL,
    department_id INTEGER REFERENCES departments(department_id)
);

INSERT INTO departments VALUES
    (1, 'Kỹ thuật'),
    (2, 'Kế toán');

INSERT INTO employees VALUES
    (11, 'Mai', 1),
    (12, 'Nam', NULL),
    (13, 'Lan', 2);
```

Với `INNER JOIN`:

```sql
SELECT e.employee_name, d.department_name
FROM employees AS e
JOIN departments AS d
  ON e.department_id = d.department_id
ORDER BY e.employee_id;
```

Kết quả: **Mai – Kỹ thuật** và **Lan – Kế toán**. Nam có `department_id = NULL`, nên `NULL = 1` và `NULL = 2` đều UNKNOWN; không ghép được với bộ phận nào.

### 8.1. `LEFT JOIN` giữ hàng bên trái chưa khớp

```sql
SELECT e.employee_name, d.department_name
FROM employees AS e
LEFT JOIN departments AS d
  ON e.department_id = d.department_id
ORDER BY e.employee_id;
```

| employee_name | department_name |
|---|---|
| Mai | Kỹ thuật |
| Nam | `NULL` |
| Lan | Kế toán |

`LEFT JOIN` bổ sung một hàng cho Nam; các cột phía phải chưa khớp nhận giá trị `NULL`. Đây là **kết quả của nối ngoài**, không phải bằng chứng rằng có một bản ghi bộ phận mang tên NULL.

### 8.2. Điều kiện trong `ON` và `WHERE` có thể tạo kết quả khác

Ví dụ:

```sql
SELECT e.employee_name, d.department_name
FROM employees AS e
LEFT JOIN departments AS d
  ON e.department_id = d.department_id
WHERE d.department_name = 'Kỹ thuật';
```

Chỉ trả **Mai**. Với Nam, `d.department_name = 'Kỹ thuật'` là UNKNOWN và bị `WHERE` loại. Với Lan, điều kiện là FALSE.

Nếu đặt điều kiện tên bộ phận trong `ON`:

```sql
SELECT e.employee_name, d.department_name
FROM employees AS e
LEFT JOIN departments AS d
  ON e.department_id = d.department_id
 AND d.department_name = 'Kỹ thuật'
ORDER BY e.employee_id;
```

Kết quả có **cả ba nhân viên**: Mai có `Kỹ thuật`, còn Nam và Lan có tên bộ phận `NULL` trong kết quả nối. `ON` quyết định **hàng nào khớp**, còn `WHERE` lọc **kết quả sau nối**.

Đây là khác biệt cần kiểm tra khi viết báo cáo gồm cả những bản ghi chưa có thông tin liên kết.

## 9. `IN`, `NOT IN` và chiếc bẫy NULL

`x IN (a, b, ...)` kiểm tra xem có giá trị nào trong danh sách bằng `x` hay không. Khi một thành phần là `NULL`, kết quả có thể không xác định.

```sql
-- PostgreSQL: kết quả được hiển thị dưới dạng boolean hoặc NULL.
SELECT
    7 IN (7, NULL)       AS a,
    42 IN (7, NULL)      AS b,
    7 NOT IN (7, NULL)   AS c,
    42 NOT IN (7, NULL)  AS d;
```

| Biểu thức | Kết quả logic |
|---|---|
| `7 IN (7, NULL)` | TRUE (đã có phần tử khớp) |
| `42 IN (7, NULL)` | UNKNOWN (không khớp 7, nhưng không thể so với NULL) |
| `7 NOT IN (7, NULL)` | FALSE |
| `42 NOT IN (7, NULL)` | UNKNOWN |

**`NOT IN` đặc biệt dễ gây lỗi:** nếu truy vấn con trả về một `NULL`, những giá trị không khớp các giá trị cụ thể có thể nhận UNKNOWN và bị `WHERE` loại. Điều này khác với trực giác “không nằm trong những mã tôi thấy”.

### 9.1. Ví dụ truy vấn con có NULL

Giả sử có danh sách ứng viên bị chặn, nhưng một bản ghi chưa biết mã:

```sql
CREATE TABLE exclusions (candidate_id INTEGER);
INSERT INTO exclusions VALUES (102), (NULL);
```

Truy vấn:

```sql
SELECT c.candidate_id
FROM candidates AS c
WHERE c.candidate_id NOT IN (
    SELECT e.candidate_id
    FROM exclusions AS e
);
```

Không trả hàng nào:

- Ứng viên 102 khớp mã chặn 102 nên `NOT IN` là FALSE.
- Các ứng viên 101, 103, 104, 105 không khớp 102, nhưng danh sách còn `NULL`; kết quả `NOT IN` là UNKNOWN.
- `WHERE` loại cả FALSE và UNKNOWN.

### 9.2. Sử dụng `NOT EXISTS` khi kiểm tra không có dòng khớp

```sql
SELECT c.candidate_id
FROM candidates AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM exclusions AS e
    WHERE e.candidate_id = c.candidate_id
)
ORDER BY c.candidate_id;
```

Kết quả: **101, 103, 104, 105**.

`EXISTS` kiểm tra có **ít nhất một hàng** thỏa điều kiện trong truy vấn con hay không. Bản thân `EXISTS` cho kết quả TRUE/FALSE, dựa vào sự tồn tại của hàng; dòng `e.candidate_id = NULL` không khớp với ID đã biết của ứng viên, nên không biến mọi kết quả thành UNKNOWN như `NOT IN`.

Cách khác là loại `NULL` ra khỏi tập của `NOT IN`:

```sql
WHERE c.candidate_id NOT IN (
    SELECT e.candidate_id
    FROM exclusions AS e
    WHERE e.candidate_id IS NOT NULL
)
```

Với ví dụ này, hai cách cho cùng kết quả. Tuy nhiên, khi cột bên trái cũng có thể là `NULL`, hoặc khi logic nghiệp vụ thay đổi, cần xem xét ngữ nghĩa chính xác. **`NOT EXISTS` thường diễn đạt trực tiếp câu hỏi “không có bản ghi liên quan”** và giảm rủi ro từ `NULL` trong tập con.

## 10. `CHECK` lại chấp nhận UNKNOWN: vì sao?

Một trong những điểm khác biệt gây ngạc nhiên nhất của 3VL là:

- **`WHERE`** giữ hàng nếu điều kiện TRUE; loại FALSE và UNKNOWN.
- **`CHECK`** theo ngữ nghĩa SQL chấp nhận hàng nếu điều kiện **không phải FALSE**; tức TRUE hoặc UNKNOWN. Chỉ FALSE mới vi phạm ràng buộc `CHECK`.

Với lược đồ `candidates`:

```sql
score INTEGER CHECK (score BETWEEN 0 AND 100)
```

`score = NULL` làm `score BETWEEN 0 AND 100` thành UNKNOWN. Vì `CHECK` không coi UNKNOWN là vi phạm, hai dòng 103 và 105 có thể được thêm thành công.

| Giá trị `score` | `score BETWEEN 0 AND 100` | `CHECK` cho phép? |
|---:|---|---|
| 85 | TRUE | Có |
| 0 | TRUE | Có |
| 101 | FALSE | Không |
| -1 | FALSE | Không |
| `NULL` | UNKNOWN | Có, nếu cột không bị `NOT NULL` cấm |

Muốn yêu cầu **luôn có điểm và điểm hợp lệ**, cần thêm `NOT NULL`:

```sql
CREATE TABLE final_scores (
    candidate_id INTEGER PRIMARY KEY,
    score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100)
);
```

Khi đó `NULL` vi phạm `NOT NULL`; số ngoài đoạn 0–100 vi phạm `CHECK`. Hai ràng buộc giải quyết **hai yêu cầu khác nhau**.

### 10.1. Khóa ngoại nullable và UNIQUE cũng cần hiểu riêng

Một cột khóa ngoại có thể cho phép `NULL` nếu không khai báo `NOT NULL`; ở trường hợp khóa ngoại một cột thông thường, giá trị `NULL` không bắt buộc phải tham chiếu một hàng cụ thể trong bảng đích. Điều đó khác với việc có một “hàng mang khóa NULL”.

Đối với `UNIQUE`, cách xử lý nhiều `NULL` không hoàn toàn giống giữa các DBMS. Nhiều hệ cho phép nhiều giá trị `NULL` trong cột duy nhất; một số hệ hoặc cấu hình có quy tắc khác. Không thể chỉ dựa vào `NULL = NULL` là UNKNOWN để suy ra mọi DBMS cho phép vô hạn `NULL` trong một unique constraint.

Khi thiết kế khóa và tính duy nhất, luôn xác định **dữ liệu có được thiếu hay không** và kiểm tra hành vi chính xác của DBMS.

## 11. `COUNT`, hàm tổng hợp và `GROUP BY` với NULL

SQL có những quy tắc riêng đối với các phép tổng hợp:

- `COUNT(*)` đếm **mọi hàng**, kể cả hàng có giá trị `NULL`.
- `COUNT(column)` đếm hàng mà biểu thức `column` **khác `NULL`**.
- `SUM(column)`, `AVG(column)`, `MIN(column)`, `MAX(column)` thường bỏ qua các đầu vào `NULL`.
- `COUNT(DISTINCT column)` đếm số giá trị phân biệt **khác NULL**.
- Khi không có giá trị đầu vào khác `NULL`, nhiều hàm tổng hợp như `SUM` và `AVG` trả `NULL`, còn `COUNT` trả 0.

Với bảng `candidates`:

```sql
SELECT
    COUNT(*) AS all_candidates,
    COUNT(score) AS scored_candidates,
    COUNT(DISTINCT score) AS distinct_scores,
    SUM(score) AS total_score,
    AVG(score) AS average_score
FROM candidates;
```

Kết quả:

| all_candidates | scored_candidates | distinct_scores | total_score | average_score |
|---:|---:|---:|---:|---:|
| 5 | 3 | 3 | 250 | Khoảng 83,33 |

`AVG(score)` chỉ chia cho **ba người đã có điểm**, không chia cho cả năm. Nếu nghiệp vụ muốn báo cáo tỷ lệ đã chấm, cần dùng số đã chấm chia cho tổng số ứng viên; không được lặng lẽ coi điểm `NULL` là 0.

### 11.1. `GROUP BY` gom các giá trị NULL cùng nhóm

```sql
SELECT score, COUNT(*) AS occurrences
FROM candidates
GROUP BY score
ORDER BY score NULLS LAST;
```

Trong PostgreSQL, kết quả có bốn nhóm: điểm 70, 85, 95 (mỗi nhóm một hàng) và nhóm `NULL` (hai hàng đầu vào). Việc nhóm các giá trị `NULL` vào cùng một nhóm **không** chứng minh `NULL = NULL` là TRUE. SQL xác định quy tắc gom nhóm/loại trùng riêng, thường dựa trên việc các giá trị **không phân biệt** (*not distinct*) để lập nhóm.

`SELECT DISTINCT score FROM candidates` cũng trả một lần mỗi giá trị 70, 85, 95 và **một lần NULL**.

### 11.2. `HAVING` cũng chỉ giữ nhóm có điều kiện TRUE

```sql
SELECT
    (score IS NULL) AS unscored,
    COUNT(*) AS number_of_candidates,
    AVG(score) AS average_score
FROM candidates
GROUP BY (score IS NULL)
HAVING AVG(score) >= 80;
```

Nhóm `score IS NULL = FALSE` có ba giá trị điểm, trung bình khoảng 83,33 và thỏa `HAVING`. Nhóm `score IS NULL = TRUE` có hai hàng nhưng `AVG(score)` là `NULL`; so sánh với 80 cho UNKNOWN nên nhóm bị loại.

Vì vậy, giống `WHERE`, `HAVING` chỉ giữ các nhóm mà biểu thức lọc là TRUE.

## 12. `COALESCE` giúp thay thế NULL, nhưng có thể thay đổi ý nghĩa

`COALESCE(a, b, ...)` trả về giá trị **đầu tiên khác `NULL`** trong danh sách. Nó hữu ích để hiển thị nhãn hoặc áp dụng giá trị thay thế **khi nghiệp vụ cho phép**:

```sql
SELECT
    candidate_id,
    COALESCE(review_note, 'Chưa ghi chú') AS note_display
FROM candidates
ORDER BY candidate_id;
```

Ở dữ liệu mẫu:

- 101 và 105 có `review_note = NULL` nên hiển thị `Chưa ghi chú`.
- 104 có `review_note = ''` nên `COALESCE` trả về **chuỗi rỗng**, không phải `Chưa ghi chú`.

Nếu muốn coi cả chuỗi rỗng là thiếu, có thể dùng `NULLIF` để chuyển riêng chuỗi rỗng thành `NULL`, rồi dùng `COALESCE`:

```sql
SELECT
    candidate_id,
    COALESCE(NULLIF(review_note, ''), 'Chưa ghi chú') AS note_display
FROM candidates;
```

Tuy nhiên, **không nên mặc định thay điểm chưa chấm bằng 0**:

```sql
-- Phép tính này giả định ứng viên chưa chấm có điểm 0.
-- Chỉ dùng khi chính sách nghiệp vụ thật sự quy định như vậy.
SELECT AVG(COALESCE(score, 0))
FROM candidates;
```

Truy vấn cho **50** vì tính `(85 + 70 + 0 + 95 + 0) / 5`; khác `AVG(score)` khoảng 83,33. Hai kết quả đều tính đúng theo biểu thức SQL đã viết, nhưng **diễn giải nghiệp vụ hoàn toàn khác nhau**.

### 12.1. So sánh nhận biết NULL: `IS DISTINCT FROM`

Khi cần xem hai giá trị có khác nhau **kể cả trường hợp thiếu dữ liệu**, một số DBMS hỗ trợ:

```sql
-- PostgreSQL (và một số DBMS khác).
SELECT
    NULL IS DISTINCT FROM NULL     AS different_1,
    NULL IS DISTINCT FROM 80       AS different_2,
    80 IS NOT DISTINCT FROM 80     AS same_1,
    NULL IS NOT DISTINCT FROM NULL AS same_2;
```

| Biểu thức | Kết quả |
|---|---|
| `NULL IS DISTINCT FROM NULL` | FALSE |
| `NULL IS DISTINCT FROM 80` | TRUE |
| `80 IS NOT DISTINCT FROM 80` | TRUE |
| `NULL IS NOT DISTINCT FROM NULL` | TRUE |

Khác `=` và `<>`, hai phép này cung cấp **kết quả TRUE/FALSE ngay cả khi có NULL** theo ngữ nghĩa so sánh nhận biết thiếu giá trị. Chúng hữu ích khi đối chiếu dữ liệu cũ/mới hoặc phát hiện thay đổi của cột nullable.

**Tính tương thích:** tên toán tử và phạm vi hỗ trợ khác nhau theo sản phẩm và phiên bản. Ví dụ PostgreSQL hỗ trợ `IS DISTINCT FROM`; MySQL có toán tử so sánh bằng nhận biết `NULL` là `<=>`. Khi viết SQL đa hệ, phải kiểm tra cách biểu diễn tương đương ở DBMS đích.

## 13. Thiết kế trạng thái thiếu dữ liệu theo ý nghĩa nghiệp vụ

SQL có một dấu `NULL` chung, trong khi nghiệp vụ thường có nhiều trạng thái khác nhau:

| Ngữ cảnh | Cần phân biệt gì? | Cách mô hình hóa có thể chọn |
|---|---|---|
| Điểm ứng viên | Chưa chấm / đã chấm / không áp dụng | `score` nullable kết hợp trạng thái chấm rõ ràng nếu cần |
| Ngày thanh toán | Chưa thanh toán / đã thanh toán / miễn phí / đang hoàn tiền | Trạng thái thanh toán riêng; ngày thực tế có thể nullable |
| Số điện thoại | Không biết / khách từ chối cung cấp / đã xác thực | Cột số điện thoại và trạng thái xác minh/khai báo |
| Địa chỉ phụ | Không áp dụng / chưa nhập | Có thể dùng `NULL`; chỉ thêm trạng thái nếu sản phẩm cần phân biệt |
| Giá chiết khấu | Không có chiết khấu / chưa tính / 0% | Quy ước rõ về giá trị 0, `NULL` và trạng thái tính toán |

Không nên sử dụng `0`, `-1`, `''` hay chuỗi `'N/A'` để thay cho mọi loại thiếu dữ liệu nếu các giá trị đó có thể mang ý nghĩa thật. Các **sentinel value** không rõ ràng làm méo thống kê, ràng buộc và truy vấn.

### 13.1. Khi nào nên cho phép NULL?

Cho phép `NULL` khi thiếu giá trị là trạng thái được chấp nhận của dữ liệu. Ví dụ:

```sql
CREATE TABLE interviews (
    interview_id INTEGER PRIMARY KEY,
    candidate_id INTEGER NOT NULL REFERENCES candidates(candidate_id),
    scheduled_at TIMESTAMP,
    completed_at TIMESTAMP
);
```

Thời điểm hoàn thành có thể chưa có trước khi cuộc phỏng vấn diễn ra, nên cột `completed_at` nullable có thể hợp lý. Tuy nhiên, nếu cần phân biệt “bị hủy”, “chưa diễn ra” và “đã diễn ra nhưng quên nhập giờ”, chỉ nhìn `completed_at IS NULL` là chưa đủ. Cần thêm trường trạng thái phù hợp và quy tắc nhất quán.

### 13.2. Ràng buộc có điều kiện cần tính đến UNKNOWN

Giả sử bài toán quy định: khi một hồ sơ đã chấm xong, `score` phải có giá trị. Nếu chỉ viết `CHECK (status <> 'SCORED' OR score BETWEEN 0 AND 100)`, trường hợp `status = 'SCORED'` và `score = NULL` cho `FALSE OR UNKNOWN = UNKNOWN`, nên `CHECK` **vẫn chấp nhận**.

Đúng hơn, phải kiểm tra sự hiện diện một cách tường minh:

```sql
CREATE TABLE assessments (
    assessment_id INTEGER PRIMARY KEY,
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('PENDING', 'SCORED')),
    score INTEGER
        CHECK (score BETWEEN 0 AND 100),
    CONSTRAINT scored_must_have_score
        CHECK (status <> 'SCORED' OR score IS NOT NULL)
);
```

Với `status = 'SCORED'`, nếu `score IS NULL` thì vế phải FALSE và ràng buộc bị vi phạm. Với `PENDING`, điều kiện vế trái TRUE nên điểm có thể thiếu. Nếu nghiệp vụ còn quy định hồ sơ `PENDING` **không được có điểm**, cần thêm điều kiện tương ứng; không nên mặc nhiên suy ra từ ràng buộc này.

## 14. Những hiểu lầm thường gặp

**“NULL bằng NULL, vì cả hai cùng trống.”** Trong phép so sánh `=` thông thường, `NULL = NULL` cho UNKNOWN. Dùng `IS NULL` để kiểm tra thiếu hoặc phép so sánh nhận biết NULL khi cần đối chiếu hai giá trị.

**“UNKNOWN chính là FALSE.”** Không. `NOT UNKNOWN = UNKNOWN`; `TRUE OR UNKNOWN = TRUE`; `FALSE AND UNKNOWN = FALSE`. `WHERE` tình cờ loại cả FALSE và UNKNOWN, nhưng hai giá trị logic không giống nhau.

**“NOT(score >= 80) sẽ trả cả điểm NULL.”** Không. Với `score = NULL`, cả so sánh và phủ định đều UNKNOWN. Phải thêm `score IS NULL` khi muốn lấy người chưa chấm.

**“NOT IN là cách chắc chắn lấy mọi mã không thuộc danh sách.”** Nếu danh sách có NULL, các so sánh không khớp có thể trở thành UNKNOWN. Đánh giá `NOT EXISTS` hoặc lọc NULL từ danh sách.

**“CHECK(score > 0) bảo đảm luôn nhập score.”** Không. `CHECK` cho phép UNKNOWN; cần thêm `NOT NULL` để bắt buộc có giá trị.

**“LEFT JOIN xong lọc trên cột bên phải trong WHERE vẫn giữ mọi dòng bên trái.”** Không đúng nếu biểu thức lọc loại các giá trị NULL sinh ra từ nối ngoài. Cần phân biệt điều kiện khớp trong `ON` và điều kiện lọc trong `WHERE`.

**“COUNT(score) đếm mọi ứng viên.”** Nó chỉ đếm hàng có `score` khác NULL. `COUNT(*)` đếm tất cả hàng.

**“AVG(COALESCE(score,0)) luôn hợp lý hơn AVG(score).”** Đây là hai định nghĩa chỉ tiêu khác nhau. Thay NULL bằng 0 chỉ hợp lý khi nghiệp vụ thật sự coi chưa có điểm là điểm 0.

**“Hai giá trị NULL nằm chung GROUP BY thì có nghĩa NULL = NULL là TRUE.”** Gom nhóm/loại trùng dùng quy tắc riêng của SQL; điều đó không thay đổi kết quả của toán tử `=` thông thường.

## 15. Tự luyện tập

### Bài 1: Điền bảng chân trị

Cho `P = UNKNOWN`, `Q = FALSE`. Tính:

1. `NOT P`
2. `P AND Q`
3. `P OR Q`
4. `NOT (P OR Q)`

*Đáp án:* Lần lượt **UNKNOWN, FALSE, UNKNOWN, UNKNOWN**. Chú ý `FALSE` quyết định kết quả `AND`, nhưng không quyết định kết quả `OR` khi vế còn lại UNKNOWN.

### Bài 2: Đọc kết quả WHERE

Với bảng `candidates` có điểm 85, 70, NULL, 95, NULL, hãy dự đoán ID trả về:

```sql
SELECT candidate_id
FROM candidates
WHERE NOT (score < 80)
ORDER BY candidate_id;
```

*Đáp án:* **101, 104**. Điểm 70 bị loại vì so sánh `score < 80` TRUE rồi phủ định FALSE; hai điểm NULL bị loại vì phủ định UNKNOWN vẫn UNKNOWN.

### Bài 3: Tìm cả người chưa đạt và chưa chấm

Viết điều kiện lấy người có `score < 80` **hoặc** chưa có điểm.

*Đáp án:*

```sql
WHERE score < 80 OR score IS NULL
```

Kết quả **102, 103, 105**.

### Bài 4: CHECK và NULL

Đoạn DDL:

```sql
CREATE TABLE tests (
    id INTEGER PRIMARY KEY,
    mark INTEGER CHECK (mark BETWEEN 0 AND 10)
);
```

Một dòng `(1, NULL)` có thể được thêm không? Làm sao buộc `mark` luôn có giá trị?

*Đáp án:* **Có thể** thêm dòng đó vì điều kiện CHECK cho UNKNOWN và `mark` chưa có `NOT NULL`. Muốn bắt buộc giá trị, khai báo `mark INTEGER NOT NULL CHECK (mark BETWEEN 0 AND 10)`.

### Bài 5: Chiếc bẫy NOT IN

Vì sao điều kiện `candidate_id NOT IN (102, NULL)` không trả về 101 mặc dù 101 khác 102?

*Đáp án:* `101 <> 102` là TRUE, nhưng `101 <> NULL` là UNKNOWN; toàn bộ kiểm tra `NOT IN` trở thành UNKNOWN, nên `WHERE` loại hàng. Nếu kiểm tra không có dòng liên quan, cân nhắc `NOT EXISTS`.

### Bài 6: JOIN và kết quả thiếu liên kết

Có ba nhân viên: Mai thuộc bộ phận 1, Nam chưa có bộ phận (`NULL`), Lan thuộc bộ phận 2. `LEFT JOIN` tới bảng bộ phận trả mấy hàng? Nếu thêm `WHERE d.department_name = 'Kỹ thuật'` thì mấy hàng còn lại?

*Đáp án:* `LEFT JOIN` ban đầu trả **3 hàng**. Thêm điều kiện `WHERE` chỉ giữ **Mai** vì Nam nhận UNKNOWN ở phép so sánh và Lan nhận FALSE.

### Bài 7: Đếm ứng viên đúng cách

Với năm ứng viên mẫu có ba người đã chấm, dự đoán:

```sql
SELECT COUNT(*), COUNT(score), AVG(score)
FROM candidates;
```

*Đáp án:* **5**, **3**, và trung bình **250/3 ≈ 83,33**. Hai điểm NULL không tham gia AVG.

### Bài 8: Viết ràng buộc tránh UNKNOWN

Thiết kế có cột `status` và `score`; khi `status = 'SCORED'` phải có `score`. Vì sao `CHECK (status <> 'SCORED' OR score >= 0)` chưa đủ? Viết cách khắc phục.

*Đáp án:* Khi đã chấm nhưng điểm NULL, điều kiện thành `FALSE OR UNKNOWN = UNKNOWN` và CHECK chấp nhận. Cần `CHECK (status <> 'SCORED' OR score IS NOT NULL)`, đồng thời ràng buộc miền điểm như `CHECK (score BETWEEN 0 AND 100)`.

## 16. Ghi nhớ

- `NULL` là dấu hiệu thiếu giá trị; phép so sánh thông thường có `NULL` thường cho **UNKNOWN**, kể cả `NULL = NULL`.
- Logic SQL có ba giá trị **TRUE, FALSE, UNKNOWN**. `NOT UNKNOWN` vẫn UNKNOWN; hai vế `AND`/`OR` tuân theo bảng chân trị riêng.
- **`WHERE` và `HAVING` chỉ giữ TRUE**. Trong `INNER JOIN`, điều kiện `ON` chỉ tạo cặp khớp khi TRUE.
- **`CHECK` chỉ từ chối FALSE**, nên `NOT NULL` và các kiểm tra sự hiện diện có thể cần thiết.
- Dùng `IS NULL` / `IS NOT NULL` để kiểm tra thiếu giá trị; cân nhắc `IS [NOT] DISTINCT FROM` khi cần so sánh nhận biết NULL.
- `NOT IN` có thể cho kết quả không mong muốn khi danh sách chứa `NULL`; `NOT EXISTS` thường rõ ràng cho câu hỏi “không có dòng khớp”.
- `COUNT(*)` và `COUNT(column)` đếm những đối tượng khác nhau; `AVG(column)` bỏ qua NULL còn `AVG(COALESCE(column,0))` thay đổi cách tính.
- Luôn quy định rõ **ý nghĩa nghiệp vụ của dữ liệu thiếu**, thay vì tự coi NULL là 0, FALSE hoặc chuỗi rỗng.

Hiểu logic ba giá trị giúp bạn viết câu SQL chính xác, thiết kế ràng buộc toàn vẹn đáng tin cậy, đọc kết quả JOIN và tổng hợp đúng, cũng như tránh những lỗi dữ liệu khó phát hiện trong ứng dụng cơ sở dữ liệu.
