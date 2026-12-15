# Bậc của quan hệ và số lượng bộ trong quan hệ

> **Chương:** Mô hình quan hệ  
> **Phạm vi:** `DATABASE_FUNDAMENTALS` — nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa, ràng buộc toàn vẹn, chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục và nguyên tắc vận hành dữ liệu.

## 1. Nhìn một bảng dữ liệu bằng hai câu hỏi khác nhau

Một trung tâm đào tạo dùng cơ sở dữ liệu quan hệ để quản lý sinh viên. Bảng `students` có dữ liệu:

| student_id | full_name | cohort_year |
|---|---|---:|
| S001 | An | 2025 |
| S002 | Bình | 2025 |
| S003 | Chi | 2026 |
| S004 | Dũng | 2026 |

Khi quan sát bảng này, ta có thể hỏi hai câu:

- **Mỗi sinh viên được mô tả bằng bao nhiêu thuộc tính?** Có ba thuộc tính: `student_id`, `full_name`, `cohort_year`. Đó là **bậc của quan hệ** (*degree*, còn gọi là *arity*).
- **Hiện có bao nhiêu sinh viên được biểu diễn bằng các bộ dữ liệu?** Có bốn bộ. Đó là **số lượng bộ**, hay **lực lượng của quan hệ** (*cardinality*).

Vậy ở thời điểm đang quan sát, quan hệ `Students` có **bậc 3** và **lực lượng 4**. Hai con số trả lời hai câu hỏi hoàn toàn khác nhau: **cấu trúc có bao nhiêu thuộc tính** và **trạng thái dữ liệu có bao nhiêu bộ**.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định đúng bậc và lực lượng của một quan hệ từ lược đồ và dữ liệu mẫu.
2. Phân biệt lược đồ quan hệ, bộ dữ liệu, thuộc tính và tập giá trị của thuộc tính.
3. Dự đoán bậc và số bộ sau những phép chọn, chiếu, tích Descartes và nối.
4. Dùng SQL để đếm hàng, đếm giá trị khác `NULL`, đếm giá trị phân biệt và nhận diện việc phép nối nhân số dòng.
5. Phân biệt quan hệ theo lý thuyết tập hợp với bảng/kết quả truy vấn theo ngữ nghĩa SQL, đồng thời tránh nhầm với số lượng trong liên kết thực thể.

## 2. Quan hệ, lược đồ, thuộc tính và bộ

Trong mô hình quan hệ, **quan hệ** (*relation*) là một tập các **bộ** (*tuple*) có cùng tập thuộc tính. Mỗi thuộc tính có tên và miền giá trị (*domain*) tương ứng. Ở mô hình lý thuyết, một bộ chỉ định giá trị của từng thuộc tính; mọi bộ trong cùng quan hệ tuân theo cùng một lược đồ.

Ta có thể viết lược đồ:

```text
Students(student_id, full_name, cohort_year)
```

Trong đó:

| Thành phần | Trong ví dụ `Students` | Ý nghĩa |
|---|---|---|
| Tên quan hệ | `Students` | Định danh tập các bộ |
| Thuộc tính | `student_id`, `full_name`, `cohort_year` | Những đặc tính được mô tả |
| Miền giá trị | Mã sinh viên, chuỗi tên, năm nguyên | Các giá trị hợp lệ theo kiểu/ràng buộc |
| Một bộ (*tuple*) | `(S001, An, 2025)` | Một tổ hợp giá trị theo lược đồ |
| Thể hiện quan hệ (*relation instance*) | Bốn bộ đang có | Dữ liệu thực tại một thời điểm |
| Lược đồ quan hệ (*relation schema*) | Danh sách thuộc tính và kiểu/ràng buộc | Phần mô tả cấu trúc tương đối ổn định |

Nếu ký hiệu các miền giá trị là `D₁`, `D₂`, `D₃`, quan hệ `Students` được mô hình hóa như một tập con của tích Descartes:

\[
Students \subseteq D_{student\_id}\times D_{full\_name}\times D_{cohort\_year}.
\]

Điều này có nghĩa mỗi bộ có một giá trị tương ứng với từng thuộc tính; **không có nghĩa** mọi tổ hợp giá trị có thể tạo ra đều là sinh viên hợp lệ. Chỉ những bộ thực sự thuộc quan hệ và thỏa ràng buộc mới xuất hiện.

Trong lý thuyết quan hệ thuần túy:

- Không có hai bộ **hoàn toàn giống nhau** trong cùng một quan hệ vì quan hệ là **tập hợp**.
- Thứ tự trình bày các hàng không mang ý nghĩa. Muốn có thứ tự hiển thị trong SQL, phải dùng `ORDER BY`.
- Thuộc tính có tên; cách trình bày bộ theo thứ tự cột là một quy ước thuận tiện, không phải bản chất thứ tự hàng.
- Mỗi thuộc tính có miền giá trị. Số giá trị có thể có trong miền này **khác** số bộ hiện đang có trong quan hệ.

Trong một DBMS quan hệ sử dụng SQL, bảng thường thể hiện ý tưởng về quan hệ nhưng có thêm các chi tiết thực hành như `NULL`, cơ chế lưu trữ, quyền truy cập và ngữ nghĩa **đa tập** của kết quả truy vấn. Ta sẽ phân biệt chúng ở phần sau.

## 3. Bậc của quan hệ (*degree/arity*)

**Bậc** là số **thuộc tính** của một lược đồ quan hệ. Nếu:

\[
R(A_1,A_2,\ldots,A_n)
\]

thì:

\[
\operatorname{degree}(R)=n.
\]

Ví dụ:

| Quan hệ | Lược đồ | Bậc |
|---|---|---:|
| `Students` | `(student_id, full_name, cohort_year)` | 3 |
| `Courses` | `(course_id, course_title)` | 2 |
| `Enrollments` | `(student_id, course_id)` | 2 |
| `AcademicYears` | `(year)` | 1 |

Một quan hệ có bậc 1 gọi là **quan hệ một ngôi** (*unary relation*); bậc 2 là **hai ngôi** (*binary relation*); bậc 3 là **ba ngôi** (*ternary relation*). Trong ngữ cảnh này, những từ đó mô tả **số thuộc tính của quan hệ**.

### 3.1. Bậc thuộc về cấu trúc, không phụ thuộc số sinh viên

Lược đồ `Students(student_id, full_name, cohort_year)` có bậc 3 trong các trường hợp:

- Chưa nhập sinh viên nào.
- Mới nhập 4 sinh viên.
- Đã nhập 40.000 sinh viên.

Thêm hoặc xóa **bộ** không thay đổi bậc. Bậc chỉ thay đổi khi thiết kế tập thuộc tính của quan hệ thay đổi, chẳng hạn thêm `email` vào lược đồ:

```text
Trước: Students(student_id, full_name, cohort_year)         -> bậc 3
Sau:   Students(student_id, full_name, cohort_year, email)  -> bậc 4
```

Trong SQL, một thao tác thay đổi lược đồ như `ALTER TABLE ... ADD COLUMN` có thể thêm cột; việc thêm cột không tự làm tăng số hàng.

### 3.2. Cùng bậc không có nghĩa là cùng ý nghĩa

`Courses(course_id, course_title)` và `Enrollments(student_id, course_id)` đều có bậc 2 nhưng khác tên thuộc tính, miền giá trị và ý nghĩa nghiệp vụ.

Không thể kết luận hai quan hệ có thể hợp nhất (*UNION*) chỉ vì cùng bậc. Các toán hạng của phép hợp trong đại số quan hệ còn phải **tương thích về thuộc tính và miền giá trị** theo quy tắc của mô hình đang dùng; trong SQL, các cột tương ứng phải tương thích kiểu theo quy tắc của DBMS.

### 3.3. Bậc của bảng và bậc của kết quả truy vấn

Một câu truy vấn có thể trả về **ít hoặc nhiều cột hơn** bảng nguồn:

```sql
-- 1 cột trong kết quả: bậc 1
SELECT cohort_year FROM students;

-- 2 cột trong kết quả: bậc 2
SELECT student_id, full_name FROM students;

-- 3 cột trong kết quả: bậc 3
SELECT student_id, full_name, cohort_year FROM students;

-- 1 cột kết quả, dù có tính tổng hợp: bậc 1
SELECT COUNT(*) AS total_students FROM students;
```

Đếm **biểu thức đầu ra trong danh sách `SELECT`** để biết số cột của kết quả thực tế, sau khi xét các quy tắc mở rộng `*`, phép nối và tên cột trùng nhau. Đừng lấy số cột của bảng nguồn gán cho mọi truy vấn.

## 4. Lực lượng của quan hệ (*cardinality*): số bộ tại một thời điểm

**Lực lượng** của một quan hệ là số bộ hiện thuộc quan hệ đó. Ký hiệu:

\[
|R| = \text{số bộ của }R.
\]

Với dữ liệu `Students` lúc đầu:

\[
|Students|=4,\qquad \operatorname{degree}(Students)=3.
\]

Nếu thêm `(S005, Hà, 2026)`, lực lượng tăng thành **5** nhưng bậc vẫn **3**. Nếu xóa `S003`, lực lượng giảm đi một. Nếu bảng trống, lực lượng bằng **0**, còn bậc của lược đồ vẫn bằng **3**.

### 4.1. Lực lượng không phải sức chứa tối đa

Giá trị `|Students| = 4` chỉ nói có **bốn bộ hiện tại**. Nó không nói database chỉ có thể lưu bốn bộ hoặc miền `student_id` chỉ có bốn giá trị.

Một bảng có thể tăng về số bộ khi người dùng nhập liệu. Dung lượng lưu trữ thực tế còn phụ thuộc kích thước từng bộ, kiểu dữ liệu, chỉ mục, các cấu trúc quản trị và giới hạn của hệ thống, không chỉ số bộ.

### 4.2. Mỗi thời điểm hoặc mỗi giao dịch có thể thấy một lực lượng khác nhau

Các DBMS có giao dịch và cơ chế điều khiển truy cập đồng thời. Ví dụ, trong lúc một giao dịch đang thêm sinh viên nhưng chưa `COMMIT`, một kết nối khác có thể chưa nhìn thấy bộ mới, tùy mức cô lập và ảnh chụp dữ liệu của truy vấn. Vì vậy, khi hỏi “hiện có bao nhiêu hàng?”, cần xác định **trạng thái dữ liệu mà giao dịch/truy vấn quan sát được**.

Đây là một ứng dụng trực tiếp của khái niệm lực lượng trong các chủ đề giao dịch và truy cập đồng thời của `DATABASE_FUNDAMENTALS`.

### 4.3. Bậc và lực lượng độc lập nhau

| Thao tác | Bậc của `Students` | Lực lượng của `Students` |
|---|---:|---:|
| Bảng mới tạo, chưa có bộ | 3 | 0 |
| Thêm 4 bộ hợp lệ | 3 | 4 |
| Thêm 1 bộ hợp lệ nữa | 3 | 5 |
| Xóa 2 bộ | 3 | 3 |
| Thêm thuộc tính `email` | 4 | 3 |
| Cập nhật tên của một sinh viên | 4 | 3 |

Ví dụ giả định mỗi thao tác được thực hiện thành công và không có thao tác khác đồng thời thay đổi số bộ.

## 5. Chuẩn bị dữ liệu thực hành với SQL

Ba bảng sau tạo một mô hình nhỏ: sinh viên, khóa học và quan hệ đăng ký giữa sinh viên với khóa học. Cú pháp phù hợp với PostgreSQL và nhiều DBMS SQL có hỗ trợ tương ứng; một số sản phẩm có thể cần điều chỉnh nhỏ.

```sql
CREATE TABLE students (
    student_id VARCHAR(4) PRIMARY KEY,
    full_name VARCHAR(60) NOT NULL,
    cohort_year INTEGER NOT NULL CHECK (cohort_year >= 2000)
);

CREATE TABLE courses (
    course_id VARCHAR(3) PRIMARY KEY,
    course_title VARCHAR(100) NOT NULL
);

CREATE TABLE enrollments (
    student_id VARCHAR(4) NOT NULL,
    course_id VARCHAR(3) NOT NULL,
    PRIMARY KEY (student_id, course_id),
    FOREIGN KEY (student_id) REFERENCES students(student_id),
    FOREIGN KEY (course_id) REFERENCES courses(course_id)
);

INSERT INTO students (student_id, full_name, cohort_year) VALUES
    ('S001', 'An',   2025),
    ('S002', 'Bình', 2025),
    ('S003', 'Chi',  2026),
    ('S004', 'Dũng', 2026);

INSERT INTO courses (course_id, course_title) VALUES
    ('C01', 'Cơ sở dữ liệu'),
    ('C02', 'SQL cơ bản');

INSERT INTO enrollments (student_id, course_id) VALUES
    ('S001', 'C01'),
    ('S001', 'C02'),
    ('S002', 'C01'),
    ('S003', 'C01');
```

Các ràng buộc khóa chính bảo đảm mã sinh viên/khóa học không trùng và mỗi cặp đăng ký `(student_id, course_id)` xuất hiện tối đa một lần. Khóa ngoại bảo đảm mã sinh viên/khóa học trong đăng ký phải tồn tại ở bảng tương ứng. Những ràng buộc này hỗ trợ tính toàn vẹn khi dữ liệu phát triển.

Mối quan hệ có thể mô tả bằng sơ đồ:

```mermaid
erDiagram
    STUDENTS ||--o{ ENROLLMENTS : registers
    COURSES ||--o{ ENROLLMENTS : contains
    STUDENTS {
        string student_id PK
        string full_name
        int cohort_year
    }
    COURSES {
        string course_id PK
        string course_title
    }
    ENROLLMENTS {
        string student_id PK,FK
        string course_id PK,FK
    }
```

Tại thời điểm sau khi chạy toàn bộ lệnh:

| Bảng | Bậc (số cột) | Lực lượng (số hàng) | Ý nghĩa mỗi hàng |
|---|---:|---:|---|
| `students` | 3 | 4 | Một sinh viên |
| `courses` | 2 | 2 | Một khóa học |
| `enrollments` | 2 | 4 | Một cặp sinh viên–khóa học |

Đặc biệt, `enrollments` có **4 bộ** nhưng chỉ liên quan đến **3 sinh viên**: `S001` xuất hiện ở hai bộ đăng ký, còn `S004` chưa có bộ đăng ký nào. Đếm bộ đăng ký không đồng nghĩa đếm sinh viên.

## 6. Cách đếm hàng trong SQL và vì sao dễ nhầm

### 6.1. `COUNT(*)`: đếm hàng của kết quả trước khi tổng hợp

```sql
SELECT COUNT(*) AS total_students
FROM students;
```

Kết quả:

| total_students |
|---:|
| 4 |

`COUNT(*)` tính tất cả các hàng được xét, kể cả khi một số cột có thể là `NULL`. Ở ví dụ này, giá trị trả về là **4**, phù hợp với lực lượng hiện có của `students` do bảng sử dụng khóa chính và không có bộ trùng hoàn toàn.

**Phân biệt hai đối tượng được đếm:** quan hệ nguồn `students` có **4 bộ**; còn chính kết quả của truy vấn tổng hợp trên có **1 hàng và 1 cột**. Giá trị **4 trong ô** không phải số hàng của kết quả truy vấn.

Nếu bảng rỗng, `SELECT COUNT(*) FROM students` (không có `GROUP BY`) vẫn trả về **một hàng** chứa giá trị **0**.

### 6.2. `COUNT(column)`: đếm giá trị khác `NULL`

```sql
SELECT COUNT(cohort_year) AS years_present
FROM students;
```

Kết quả hiện tại là **4** vì lược đồ quy định `cohort_year NOT NULL`.

Nhưng khi đếm cột của một bảng khác có thể chứa `NULL`, `COUNT(column)` bỏ qua các hàng mà biểu thức cần đếm là `NULL`. Do đó:

- `COUNT(*)` đếm số hàng.
- `COUNT(column)` đếm số hàng có **giá trị khác `NULL`** ở cột đó.
- `COUNT(DISTINCT column)` đếm số **giá trị khác nhau và khác `NULL`** ở cột đó.

Đây là ba đại lượng có thể rất khác nhau.

### 6.3. `COUNT(DISTINCT ...)`: đếm giá trị phân biệt

```sql
SELECT COUNT(DISTINCT cohort_year) AS distinct_cohorts
FROM students;
```

Kết quả là **2**, vì chỉ có năm `2025` và `2026`. Đó là **số giá trị phân biệt của một thuộc tính**, không phải lực lượng của quan hệ `students`.

```sql
-- Trả về 2 hàng, mỗi năm một hàng.
SELECT DISTINCT cohort_year
FROM students
ORDER BY cohort_year;
```

| cohort_year |
|---:|
| 2025 |
| 2026 |

Ở truy vấn này, kết quả có **bậc 1** và **2 hàng**. Còn truy vấn:

```sql
SELECT cohort_year
FROM students
ORDER BY cohort_year;
```

trả về **4 hàng**, lần lượt là `2025`, `2025`, `2026`, `2026`. Đừng nhầm số năm phân biệt với số sinh viên. Cụm `ORDER BY` chỉ sắp xếp trình bày, không làm thay đổi số hàng.

### 6.4. `WHERE`: đếm phần dữ liệu thỏa điều kiện

```sql
SELECT COUNT(*) AS students_2025
FROM students
WHERE cohort_year = 2025;
```

Giá trị trả về **2**, bởi chỉ `S001` và `S002` thỏa điều kiện. Đây là số hàng của **tập được lọc**, không phải số hàng của toàn bộ bảng.

## 7. Quan hệ theo lý thuyết tập hợp và kết quả SQL không hoàn toàn giống nhau

Trong mô hình quan hệ toán học, quan hệ là **tập hợp** nên không chứa hai bộ trùng hệt nhau. Phép chiếu (*projection*) cũng tạo ra một tập hợp, do đó loại bỏ các bộ trùng sau khi bỏ bớt thuộc tính.

Chẳng hạn phép chiếu đại số quan hệ:

\[
\pi_{cohort\_year}(Students)
\]

chỉ có hai bộ `(2025)` và `(2026)`; bậc bằng 1, lực lượng bằng 2.

Trong SQL, truy vấn `SELECT cohort_year FROM students` **mặc định cho phép các hàng giống nhau** trong kết quả. SQL thường được mô tả là có ngữ nghĩa **đa tập** (*bag/multiset*) đối với kết quả truy vấn: `2025` có thể xuất hiện hai lần, `2026` xuất hiện hai lần. Cần `DISTINCT` khi muốn loại những dòng trùng của kết quả.

| Cách diễn đạt | Số cột | Số hàng/bộ | Vì sao? |
|---|---:|---:|---|
| Quan hệ gốc `Students` | 3 | 4 | Bốn sinh viên |
| Đại số quan hệ `π_cohort_year(Students)` | 1 | 2 | Phép chiếu tập hợp loại bộ trùng |
| SQL `SELECT cohort_year FROM students` | 1 | 4 | SQL giữ các lần xuất hiện giống nhau |
| SQL `SELECT DISTINCT cohort_year FROM students` | 1 | 2 | SQL chủ động loại bản ghi trùng trong kết quả |

Một bảng SQL không có khóa hay ràng buộc duy nhất có thể lưu nhiều hàng trùng hoàn toàn, dù điều đó không phù hợp với định nghĩa quan hệ như một tập hợp trong lý thuyết. Dùng khóa chính và khóa duy nhất giúp bảo vệ định danh bản ghi. Tuy nhiên, khóa chính **không làm mất các giá trị trùng hợp lệ của một cột khác**: hai sinh viên vẫn có thể cùng `cohort_year = 2025`.

Vì vậy, khi học thuật toán đại số quan hệ, hãy dùng ngữ nghĩa tập hợp; khi tính hàng của câu truy vấn SQL thực tế, hãy xét `DISTINCT`, `GROUP BY`, `JOIN`, `WHERE` và `NULL` đúng theo ngữ nghĩa SQL.

## 8. Bậc và lực lượng biến đổi ra sao qua đại số quan hệ?

Đại số quan hệ thao tác trên các quan hệ và tạo ra quan hệ kết quả. Có hai câu hỏi phải trả lời sau mỗi phép toán: **kết quả còn bao nhiêu thuộc tính?** và **có thể có bao nhiêu bộ?**

Đặt:

- `R` có bậc `n`, lực lượng `|R|`.
- `S` có bậc `m`, lực lượng `|S|`.

### 8.1. Phép chọn (*selection*, ký hiệu σ)

Phép chọn giữ lại những bộ thỏa một điều kiện, không bỏ hay thêm thuộc tính:

\[
\sigma_{cohort\_year=2025}(Students).
\]

Kết quả gồm `S001`, `S002`; do đó **bậc 3**, **lực lượng 2**.

Quy tắc tổng quát:

\[
\operatorname{degree}(\sigma_p(R))=\operatorname{degree}(R),
\qquad 0\leq |\sigma_p(R)|\leq |R|.
\]

Lực lượng có thể không đổi nếu mọi bộ đều thỏa, bằng 0 nếu không bộ nào thỏa hoặc nhỏ hơn lực lượng gốc nếu chỉ một phần thỏa.

### 8.2. Phép chiếu (*projection*, ký hiệu π)

Phép chiếu chỉ giữ một nhóm thuộc tính:

\[
\pi_{student\_id,full\_name}(Students).
\]

Kết quả giữ 2 thuộc tính và vẫn có 4 bộ vì cả bốn mã sinh viên khác nhau.

Nếu chiếu chỉ `cohort_year`, kết quả tập hợp chỉ có 2 bộ. Với phép chiếu theo lý thuyết tập hợp, nếu giữ `k` thuộc tính phân biệt từ quan hệ bậc `n`:

\[
\operatorname{degree}(\pi_{A_1,\ldots,A_k}(R))=k,
\qquad 0\leq |\pi_{A_1,\ldots,A_k}(R)|\leq |R|.
\]

Khi `R` không rỗng và phép chiếu chọn ít nhất một thuộc tính, kết quả không thể rỗng. Với SQL không có `DISTINCT`, số hàng của phép chiếu thông thường giữ nguyên số hàng đầu vào, kể cả khi các giá trị sau chiếu bị lặp.

### 8.3. Tích Descartes (*Cartesian product*, ký hiệu ×)

Phép tích ghép **mỗi bộ của R với mỗi bộ của S**. Với `Students` (bậc 3, có 4 bộ) và `Courses` (bậc 2, có 2 bộ):

\[
\operatorname{degree}(Students\times Courses)=3+2=5,
\qquad |Students\times Courses|=4\times2=8.
\]

Ví dụ đầu ra là tám cặp sinh viên–khóa học **có thể kết hợp**, không có nghĩa cả tám cặp đều là đăng ký thực tế:

```sql
SELECT s.student_id, s.full_name, s.cohort_year,
       c.course_id, c.course_title
FROM students AS s
CROSS JOIN courses AS c
ORDER BY s.student_id, c.course_id;
```

Quy tắc bậc cộng áp dụng khi thuộc tính hai quan hệ được đặt tên/phân biệt rõ ràng để tránh xung đột. Quy tắc lực lượng nhân áp dụng cho tích Descartes của hai tập hữu hạn. Trong SQL, `CROSS JOIN` trả số hàng là tích số hàng của hai phía, kể cả khi một phía rỗng thì kết quả bằng 0.

### 8.4. Phép nối (*join*) không có số bộ cố định

Phép nối kết hợp những bộ từ hai quan hệ theo điều kiện liên kết. Với `Students` và `Enrollments`, ta nối theo `student_id`:

```sql
SELECT s.student_id, s.full_name, e.course_id
FROM students AS s
JOIN enrollments AS e
  ON e.student_id = s.student_id
ORDER BY s.student_id, e.course_id;
```

Kết quả:

| student_id | full_name | course_id |
|---|---|---|
| S001 | An | C01 |
| S001 | An | C02 |
| S002 | Bình | C01 |
| S003 | Chi | C01 |

Kết quả `SELECT` có **3 cột và 4 hàng**. Sinh viên `S001` xuất hiện hai lần vì có hai đăng ký; `S004` không xuất hiện vì chưa đăng ký khóa nào.

Đối với phép nối tự nhiên (*natural join*) trong lý thuyết tập hợp, nếu hai quan hệ có `k` thuộc tính cùng tên và tương thích, kết quả chỉ giữ một bản của mỗi thuộc tính chung:

\[
\operatorname{degree}(R\bowtie S)=n+m-k.
\]

Do `Students` có bậc 3, `Enrollments` bậc 2 và cùng thuộc tính `student_id`, phép nối tự nhiên giữa chúng có **bậc 4**: `student_id`, `full_name`, `cohort_year`, `course_id`. Truy vấn SQL phía trên chỉ **chọn 3 cột** nên có bậc kết quả 3; hai kết quả khác nhau ở danh sách thuộc tính được giữ lại.

Về **số bộ**, phép nối phụ thuộc số cặp thỏa điều kiện. Kết quả có thể bằng 0, bằng số bộ của một phía hoặc lớn hơn số bộ của từng phía nếu một khóa ghép nhiều bộ. Không có quy tắc chung “số hàng JOIN bằng số hàng bảng nhỏ hơn”.

**Lưu ý về cú pháp:** `NATURAL JOIN` trong SQL tự dùng những cột có tên trùng nhau, có thể vô tình nối thêm điều kiện nếu schema thay đổi. Trong ứng dụng, `JOIN ... ON` với điều kiện tường minh thường dễ đọc và kiểm soát hơn.

### 8.5. Phép nối ngoài (*outer join*) có thể tạo hàng chứa `NULL`

Nếu muốn giữ cả sinh viên chưa đăng ký khóa nào, dùng `LEFT JOIN`:

```sql
SELECT s.student_id, s.full_name, e.course_id
FROM students AS s
LEFT JOIN enrollments AS e
  ON e.student_id = s.student_id
ORDER BY s.student_id, e.course_id;
```

Kết quả:

| student_id | full_name | course_id |
|---|---|---|
| S001 | An | C01 |
| S001 | An | C02 |
| S002 | Bình | C01 |
| S003 | Chi | C01 |
| S004 | Dũng | `NULL` |

Kết quả có **3 cột và 5 hàng**. `S004` được giữ lại và những cột từ bảng bên phải không có bộ khớp nhận `NULL`. Đây là ngữ nghĩa SQL của `LEFT JOIN`, cần phân biệt với các phép toán trên tập hợp không dùng `NULL` trong mô hình quan hệ thuần túy.

Một câu đếm minh họa rõ sự khác biệt:

```sql
SELECT
    COUNT(*) AS left_join_rows,
    COUNT(e.course_id) AS enrollment_rows,
    COUNT(DISTINCT s.student_id) AS distinct_students
FROM students AS s
LEFT JOIN enrollments AS e
  ON e.student_id = s.student_id;
```

| left_join_rows | enrollment_rows | distinct_students |
|---:|---:|---:|
| 5 | 4 | 4 |

Giải thích:

- `COUNT(*) = 5` vì bao gồm cả hàng sinh viên `S004` không có đăng ký.
- `COUNT(e.course_id) = 4` vì hàng của `S004` có `e.course_id = NULL`.
- `COUNT(DISTINCT s.student_id) = 4` vì có bốn sinh viên phân biệt xuất hiện trong kết quả.

### 8.6. Bảng ghi nhớ quy luật

| Phép toán | Bậc của kết quả | Lực lượng của kết quả |
|---|---|---|
| Chọn `σ_p(R)` | Giữ bậc của `R` | Không vượt `|R|` |
| Chiếu `π_A(R)` (tập hợp) | Số thuộc tính được chọn | Không vượt `|R|`; có thể giảm do bộ trùng bị loại |
| Tích `R × S` | `degree(R) + degree(S)` (thuộc tính được phân biệt) | `|R| × |S|` |
| Nối tự nhiên `R ⋈ S` | Tổng bậc trừ số thuộc tính chung được hợp nhất | Phụ thuộc dữ liệu và điều kiện khớp |
| Hợp `R ∪ S` (cùng lược đồ tương thích) | Cùng bậc với mỗi phía | Ít nhất bằng lực lượng phía lớn hơn, không vượt tổng hai phía |
| Hiệu `R − S` (cùng lược đồ tương thích) | Cùng bậc với `R` | Từ 0 tới `|R|` |

Các quy luật với `∪` và `−` ở bảng sử dụng **ngữ nghĩa tập hợp**. Các toán tử SQL như `UNION ALL` và `EXCEPT ALL` có quy tắc giữ số lần xuất hiện riêng.

## 9. Đếm đúng đối tượng khi JOIN và GROUP BY

Một báo cáo thường không chỉ muốn biết “có bao nhiêu hàng” mà muốn biết **bao nhiêu sinh viên**, **bao nhiêu lượt đăng ký** hoặc **bao nhiêu khóa học**. Những đại lượng này không giống nhau.

### 9.1. Đếm số sinh viên của từng khóa nhập học

```sql
SELECT cohort_year, COUNT(*) AS total_students
FROM students
GROUP BY cohort_year
ORDER BY cohort_year;
```

| cohort_year | total_students |
|---:|---:|
| 2025 | 2 |
| 2026 | 2 |

Kết quả có **bậc 2** và **lực lượng 2** (hai nhóm năm). Mỗi ô `total_students` là số sinh viên trong nhóm tương ứng.

### 9.2. JOIN có thể nhân số lần xuất hiện của một sinh viên

Nếu JOIN với `enrollments` rồi `COUNT(*)`:

```sql
SELECT s.cohort_year, COUNT(*) AS enrollment_count
FROM students AS s
JOIN enrollments AS e
  ON e.student_id = s.student_id
GROUP BY s.cohort_year
ORDER BY s.cohort_year;
```

| cohort_year | enrollment_count |
|---:|---:|
| 2025 | 3 |
| 2026 | 1 |

Kết quả **3 và 1 là số lượt đăng ký**, không phải tổng số sinh viên theo năm. Sinh viên `S001` đóng góp hai lần vì đăng ký hai khóa; sinh viên `S004` không xuất hiện trong `INNER JOIN`.

Muốn đếm **số sinh viên có đăng ký** theo năm:

```sql
SELECT s.cohort_year,
       COUNT(DISTINCT s.student_id) AS students_with_enrollment
FROM students AS s
JOIN enrollments AS e
  ON e.student_id = s.student_id
GROUP BY s.cohort_year
ORDER BY s.cohort_year;
```

Kết quả là `2025 → 2` và `2026 → 1`. Muốn đếm **toàn bộ sinh viên kể cả người chưa đăng ký**, truy vấn trực tiếp `students` như mục 9.1, hoặc dùng `LEFT JOIN` và chọn phép đếm phù hợp.

**Nguyên tắc:** trước khi viết `COUNT`, hãy nói rõ một dòng sau mỗi phép nối đang đại diện cho **thực thể nào**. Đếm hàng là phép toán kỹ thuật; đếm sinh viên hay đếm đăng ký là ý nghĩa nghiệp vụ.

## 10. Những khái niệm cùng tên nhưng khác nghĩa

### 10.1. “Cardinality” của quan hệ so với “cardinality” của thuộc tính

Trong bài này, **lực lượng của quan hệ** là số bộ, ví dụ `|Students| = 4`.

Trong phân tích dữ liệu và tối ưu hóa chỉ mục, người ta cũng nói **cardinality của một cột**, thường ám chỉ số **giá trị phân biệt** của cột. Với `cohort_year`, số giá trị phân biệt là 2 trong khi bảng có 4 hàng.

Hai cách dùng xuất hiện trong các ngữ cảnh khác nhau. Nếu chỉ thấy câu “cardinality = 2”, hãy hỏi: đang nói tới **số bộ của quan hệ** hay **số giá trị phân biệt của một thuộc tính**?

### 10.2. Lực lượng của quan hệ so với lực lượng liên kết trong ER

Trong mô hình thực thể–liên kết (*Entity–Relationship*, ER), các ký hiệu **1:1**, **1:N** hay **N:M** mô tả **số đối tượng có thể liên kết với nhau** theo ràng buộc nghiệp vụ.

Ví dụ một sinh viên có thể đăng ký nhiều khóa học và một khóa học có thể có nhiều sinh viên: liên kết `Students`–`Courses` là **N:M** và thường được hiện thực bằng bảng `enrollments`.

Điều này **không** nói `enrollments` hiện có N hay M hàng, và cũng không nói bảng đó có bậc N hay M. Trong dữ liệu mẫu, `enrollments` có **bậc 2** và **lực lượng 4**, còn liên kết nghiệp vụ là **N:M**.

Tương tự, trong ngữ cảnh mô hình ER, “bậc của một liên kết” đôi khi chỉ **số kiểu thực thể tham gia** liên kết (một ngôi, hai ngôi, ba ngôi). Đừng dùng ý nghĩa đó để thay thế định nghĩa **bậc của quan hệ trong mô hình quan hệ**, vốn là số thuộc tính.

### 10.3. Số cột và số bộ không quyết định kích thước lưu trữ

Hai bảng cùng bậc 3 và cùng lực lượng 100.000 có thể tốn dung lượng rất khác nhau nếu một bảng chứa ba số nguyên còn bảng kia chứa các chuỗi dài. Chỉ mục, độ rộng bộ, mã hóa, nén, MVCC và cấu trúc lưu trữ của DBMS còn tác động tới không gian và thời gian xử lý.

Bậc và lực lượng là đặc trưng **logic** quan trọng, nhưng không đủ để suy ra hiệu năng hay chi phí lưu trữ vật lý.

## 11. Ứng dụng trong tối ưu truy vấn

Bộ tối ưu hóa truy vấn (*query optimizer*) cần ước lượng có bao nhiêu hàng đi qua các phép lọc và nối để chọn cách thực thi. Ví dụ, một bộ lọc chỉ giữ 1% số hàng có thể dẫn tới kế hoạch truy cập khác so với bộ lọc giữ 90%.

Một số công cụ dùng từ `rows`, `estimated rows`, `actual rows` trong kế hoạch thực thi. Cần phân biệt:

- **Bậc:** số thuộc tính đầu ra của bước truy vấn.
- **Lực lượng thực tế:** số hàng/bộ thực sự được đọc hoặc tạo ra tại một thời điểm và theo ngữ nghĩa thực thi.
- **Lực lượng ước lượng:** số hàng bộ tối ưu hóa dự đoán dựa trên thống kê và giả định.
- **Số dòng trả về cuối cùng:** số hàng sau toàn bộ `WHERE`, `JOIN`, `GROUP BY`, `DISTINCT`, `LIMIT` và các bước khác của truy vấn SQL.

Ước lượng sai có thể khiến DBMS chọn cách nối hoặc sử dụng chỉ mục kém hiệu quả. Thống kê có thể cần được cập nhật theo cơ chế của DBMS. Dù vậy, **đếm chính xác toàn bộ hàng của bảng lớn** không phải lúc nào cũng là thao tác miễn phí; chi phí phụ thuộc hệ quản trị, cách lưu dữ liệu và điều kiện truy vấn.

## 12. Những lỗi tư duy thường gặp

**“Bảng có 3 cột và 4 hàng thì bậc bằng 4.”** Sai. Bậc là **3** vì có ba thuộc tính; lực lượng là **4** vì có bốn bộ.

**“Một quan hệ rỗng có bậc 0.”** Sai. Quan hệ rỗng vẫn có lược đồ. `Students` trống có lực lượng 0, nhưng bậc vẫn 3.

**“Hai quan hệ cùng bậc có thể UNION bất cứ lúc nào.”** Sai. Còn phải xem thuộc tính/kiểu và ngữ nghĩa dữ liệu có tương thích hay không.

**“SELECT một cột luôn trả về số hàng bằng số giá trị khác nhau.”** Sai với SQL mặc định. `SELECT cohort_year` trả 4 hàng; `SELECT DISTINCT cohort_year` mới trả 2 hàng.

**“JOIN luôn trả về ít hàng hơn bảng nguồn.”** Sai. Một bộ bên trái có thể khớp nhiều bộ bên phải, khiến một giá trị xuất hiện nhiều lần; nối ngoài còn có các hàng không khớp.

**“COUNT(*) bằng COUNT(cột) trong mọi trường hợp.”** Sai nếu cột có thể là `NULL`, đặc biệt sau `LEFT JOIN`.

**“Cardinality 1:N là số bộ của bảng N.”** Sai. `1:N` trong mô hình ER mô tả ràng buộc liên kết, không cung cấp số hàng hiện tại.

**“Bậc 3, lực lượng 10.000 đủ để dự đoán dung lượng.”** Sai. Còn phụ thuộc độ rộng hàng, kiểu dữ liệu, chỉ mục và cách DBMS lưu trữ.

## 13. Tự luyện tập

### Bài 1: Xác định bậc và lực lượng

Cho quan hệ:

| item_id | item_name | unit_price | in_stock |
|---|---|---:|---|
| P1 | Bút | 5000 | true |
| P2 | Vở | 12000 | true |
| P3 | Thước | 8000 | false |

**Hỏi:** Quan hệ có bậc bao nhiêu và lực lượng bao nhiêu? Nếu xóa hết hàng thì bậc còn bao nhiêu?

*Đáp án:* Bậc **4**, lực lượng **3**; khi xóa hết hàng, bậc vẫn **4**, lực lượng **0**.

### Bài 2: Chọn và chiếu

Từ `Students`, xét:

\[
\sigma_{cohort\_year=2026}(Students)
\quad\text{và}\quad
\pi_{cohort\_year}(Students).
\]

**Hỏi:** Bậc và lực lượng của mỗi kết quả theo đại số quan hệ?

*Đáp án:* Phép chọn có **bậc 3, lực lượng 2** (`S003`, `S004`). Phép chiếu có **bậc 1, lực lượng 2** (các bộ `2025`, `2026`).

### Bài 3: Tích Descartes

`Courses` có bậc 2, lực lượng 2. `Students` có bậc 3, lực lượng 4. Giả sử tên thuộc tính phân biệt rõ.

**Hỏi:** Tích `Students × Courses` có bậc và lực lượng bao nhiêu? Nó có phải bảng đăng ký thật không?

*Đáp án:* Bậc **5**, lực lượng **8**. Đây là toàn bộ tổ hợp có thể ghép, không có nghĩa có tám đăng ký. Đăng ký thật được ghi trong `Enrollments`.

### Bài 4: JOIN và COUNT

Sau khi chạy `LEFT JOIN` từ `students` sang `enrollments`, có 5 hàng, trong đó `S004` không có đăng ký. Hãy giải thích vì sao:

```sql
COUNT(*)                   -- 5
COUNT(e.course_id)         -- 4
COUNT(DISTINCT s.student_id) -- 4
```

*Đáp án:* `COUNT(*)` đếm cả hàng không khớp; `COUNT(e.course_id)` bỏ qua giá trị `NULL` ở hàng `S004`; `COUNT(DISTINCT s.student_id)` chỉ tính các mã sinh viên khác nhau.

### Bài 5: Đọc yêu cầu nghiệp vụ

Trung tâm muốn báo cáo “Số sinh viên từng khóa nhập học”, nhưng truy vấn sau cho kết quả 3 sinh viên năm 2025:

```sql
SELECT s.cohort_year, COUNT(*)
FROM students AS s
JOIN enrollments AS e
  ON e.student_id = s.student_id
GROUP BY s.cohort_year;
```

**Hỏi:** Sai lệch nằm ở đâu và có thể sửa thế nào?

*Đáp án:* Truy vấn đếm **bộ đăng ký**, khiến `S001` được tính hai lần, đồng thời bỏ qua `S004` chưa đăng ký. Để đếm **mọi sinh viên theo năm**, truy vấn trực tiếp bảng `students` và `GROUP BY cohort_year`. Nếu chỉ muốn đếm **sinh viên đã có đăng ký**, sử dụng `COUNT(DISTINCT s.student_id)` trên `INNER JOIN`.

## 14. Ghi nhớ

- **Bậc (*degree/arity*)** = **số thuộc tính** trong lược đồ quan hệ.
- **Lực lượng (*cardinality*)** = **số bộ** của quan hệ tại một thời điểm.
- Thêm/xóa **hàng** thường làm thay đổi lực lượng; thêm/xóa **thuộc tính** làm thay đổi bậc.
- Trong đại số quan hệ, các bộ là tập hợp và phép chiếu loại bộ trùng; trong SQL, `SELECT` thường giữ các dòng lặp, trừ khi dùng `DISTINCT` hoặc phép toán loại trùng khác.
- Sau khi `JOIN`, cần xác định mỗi hàng đại diện cho đối tượng nào trước khi `COUNT(*)`, `COUNT(column)` hoặc `COUNT(DISTINCT column)`.
- Những thuật ngữ *cardinality* của thuộc tính, *cardinality* của liên kết ER và lực lượng của quan hệ có **ngữ cảnh khác nhau**.

Hai khái niệm nhỏ này là nền tảng để đọc lược đồ bảng, hiểu truy vấn SQL, lý giải biến đổi dữ liệu trong đại số quan hệ và phân tích kết quả thực thi truy vấn trong hệ quản trị cơ sở dữ liệu.
