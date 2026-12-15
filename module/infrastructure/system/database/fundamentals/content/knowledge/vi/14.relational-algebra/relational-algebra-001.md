# Đại số quan hệ và vai trò nền tảng cho việc truy vấn

Khi viết câu lệnh `SELECT`, người dùng thường diễn đạt *muốn nhận dữ liệu gì*; còn hệ quản trị cơ sở dữ liệu (DBMS) cần biến yêu cầu đó thành những phép xử lý cụ thể trên tập hàng. Ví dụ: “Tìm tên học viên ở Hà Nội đã đăng ký khóa SQL” có thể được phân tích thành **lọc học viên theo thành phố**, **kết hợp với đăng ký và khóa học**, rồi **chỉ lấy tên**. Những phép này có ngôn ngữ toán học riêng: **đại số quan hệ** (*relational algebra*).

Đại số quan hệ là một hệ các **toán tử trên quan hệ**, với kết quả của một phép toán lại là một quan hệ. Nó cung cấp nền tảng để diễn đạt truy vấn, suy luận về kết quả và biến đổi biểu thức thành những cách thực hiện tương đương. SQL hiện đại không phải bản sao nguyên xi của đại số quan hệ cổ điển; tuy nhiên, nhiều phần trong SQL và quá trình tối ưu truy vấn được giải thích rất rõ bằng tư duy đại số.

Bài học thuộc chương **Đại số quan hệ** của mô-đun **DATABASE_FUNDAMENTALS**, nơi người học xây dựng nền tảng về DBMS, mô hình quan hệ và phi quan hệ, bảng, khóa, ràng buộc, chuẩn hóa, SQL cơ bản, giao dịch, chỉ mục và vận hành dữ liệu. Hiểu các toán tử giúp người học đọc truy vấn và kế hoạch thực thi có hệ thống, thay vì chỉ ghi nhớ cú pháp.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **quan hệ**, **bộ (tuple)**, **thuộc tính (attribute)**, **lược đồ quan hệ** và tính **đóng (closure)** của đại số quan hệ.
2. Đọc và viết các biểu thức dùng **chọn** `σ`, **chiếu** `π`, **hợp** `∪`, **hiệu** `−`, **tích Descartes** `×` và **đổi tên** `ρ`.
3. Sử dụng các toán tử dẫn xuất/thường gặp như **giao** `∩`, **kết nối** `⋈`, **bán kết nối**, **phản kết nối** và **chia** `÷`.
4. Ghép nhiều toán tử để trả lời câu hỏi nghiệp vụ và chuyển các biểu thức cơ bản sang SQL.
5. Phân biệt **ngữ nghĩa tập hợp** của đại số quan hệ cổ điển với **ngữ nghĩa nhiều bộ trùng**, `NULL` và thứ tự của SQL.
6. Hiểu vai trò của các phép biến đổi tương đương trong **tối ưu hóa truy vấn** và nhận ra giới hạn khi áp dụng chúng.

## 2. Mô hình quan hệ: nền tảng trước khi tính toán

### 2.1. Quan hệ và lược đồ

Một lược đồ quan hệ có thể viết `Students(student_id, student_name, city)`. Mỗi hàng là một **bộ giá trị (tuple)**; mỗi cột là một **thuộc tính** có miền giá trị tương ứng. Tại một thời điểm, một quan hệ là **tập các bộ** phù hợp với lược đồ.

Trong đại số quan hệ cổ điển:

- **Tập hợp không chứa các bộ trùng nhau**: một bộ xuất hiện hoặc không xuất hiện.
- Thứ tự các bộ **không mang ý nghĩa**; không có khái niệm “hàng đầu tiên” nếu chưa bổ sung phép sắp xếp ngoài mô hình cổ điển.
- Thuộc tính có miền giá trị và tên rõ ràng; khái niệm toán học cơ bản thường được trình bày **không có `NULL` của SQL**.
- Khi một phép toán trả về một quan hệ mới, biểu thức khác có thể tiếp tục dùng quan hệ đó làm đầu vào: đây là **tính đóng (closure)**.

**Bậc quan hệ** (*degree*) là số thuộc tính; **số lượng bộ** (*cardinality* trong ngữ cảnh quan hệ) là số hàng. Đây là cách dùng thuật ngữ khác với cardinality của liên kết trong ER, nơi người ta nói tới 1:1, 1:N hay N:M.

### 2.2. Bộ dữ liệu xuyên suốt

Xét một nền tảng học tập với ba quan hệ:

**Students**

| student_id | student_name | city |
|---:|---|---|
| 1 | An | Hà Nội |
| 2 | Bình | TP. Hồ Chí Minh |
| 3 | Chi | Hà Nội |
| 4 | Dũng | Đà Nẵng |

**Courses**

| course_id | course_title | credits |
|---|---|---:|
| C01 | SQL cơ bản | 3 |
| C02 | Mạng máy tính | 2 |
| C03 | Hệ điều hành | 3 |

**Enrollments**

| student_id | course_id |
|---:|---|
| 1 | C01 |
| 1 | C02 |
| 2 | C01 |
| 3 | C01 |
| 3 | C02 |
| 3 | C03 |

Giả định:

- `Students.student_id` và `Courses.course_id` là **khóa chính**.
- `Enrollments(student_id, course_id)` có **khóa chính ghép**; mỗi học viên đăng ký một khóa tối đa một lần.
- Hai cột của `Enrollments` đồng thời là **khóa ngoại** đến các bảng tương ứng.
- Học viên Dũng chưa đăng ký khóa nào.

Đây là dữ liệu **minh họa**. Ta sẽ dùng cùng một tập hàng để kiểm chứng kết quả của các phép toán, thay vì thay dữ liệu liên tục giữa các ví dụ.

### 2.3. Toán tử và quy ước ký hiệu

Ta ký hiệu `σ_điều_kiện(R)` là chọn hàng, `π_danh_sách_thuộc_tính(R)` là chọn cột. Dấu `⋈` là nối; có thể đặt điều kiện bên dưới dấu nối: `R ⋈_(R.a = S.a) S`. Dấu ngoặc giúp làm rõ thứ tự đánh giá. Trong các công thức dạng văn bản, ta dùng chỉ số dưới theo cách dễ đọc, không ràng buộc vào một công cụ ký hiệu đại số cụ thể.

## 3. Nhóm toán tử cơ bản

Một cơ sở toán tử thường được dùng để xây dựng các phép khác gồm **chọn (σ)**, **chiếu (π)**, **hợp (∪)**, **hiệu (−)**, **tích Descartes (×)** và **đổi tên (ρ)**. Một số tài liệu gọi **năm toán tử** đầu (không kể đổi tên) là nhóm cơ bản, nhưng đổi tên rất quan trọng để diễn đạt tự nối và tránh nhập nhằng thuộc tính. Những toán tử như giao và nối có thể được định nghĩa từ các phép cơ bản.

| Toán tử | Ký hiệu | Tác dụng | Hình thức SQL gần tương ứng |
|---|---|---|---|
| **Chọn** (*selection*) | `σ_p(R)` | Giữ những bộ thỏa điều kiện `p` | `WHERE` |
| **Chiếu** (*projection*) | `π_A,B(R)` | Chọn thuộc tính A, B; loại bộ trùng theo tập hợp | `SELECT DISTINCT A, B` |
| **Hợp** (*union*) | `R ∪ S` | Các bộ thuộc R hoặc S | `UNION` |
| **Hiệu** (*difference*) | `R − S` | Bộ thuộc R nhưng không thuộc S | `EXCEPT` trong PostgreSQL |
| **Tích Descartes** | `R × S` | Ghép từng bộ R với từng bộ S | `CROSS JOIN` |
| **Đổi tên** (*rename*) | `ρ_T(R)` | Đổi tên quan hệ hoặc thuộc tính trong biểu thức | Bí danh `AS`, danh sách bí danh cột |

Các cặp tương ứng là **gần đúng về ý tưởng**: SQL có thêm `NULL`, nhiều bộ trùng, biểu thức tính toán và kiểu dữ liệu. Vì vậy cần xem kỹ phần 11 trước khi chuyển đổi các công thức một cách máy móc.

## 4. Phép chọn (selection): giữ các bộ thỏa điều kiện

Ký hiệu:

```text
σ_(city = 'Hà Nội')(Students)
```

Kết quả:

| student_id | student_name | city |
|---:|---|---|
| 1 | An | Hà Nội |
| 3 | Chi | Hà Nội |

Phép chọn:

- Giữ nguyên **tập thuộc tính** của quan hệ đầu vào.
- Chỉ giữ những bộ thỏa điều kiện.
- Có thể dùng `AND`, `OR`, `NOT` và so sánh, theo quy tắc logic của mô hình.

SQL tương ứng:

```sql
SELECT student_id, student_name, city
FROM training_ra.students
WHERE city = 'Hà Nội';
```

Để chọn các khóa học có ít nhất 3 tín chỉ:

```text
σ_(credits >= 3)(Courses)
```

Kết quả gồm `C01` và `C03`. **Điều kiện chọn không phải là điều kiện nối**: nó có thể áp dụng ngay trên một quan hệ đơn.

## 5. Phép chiếu (projection): chỉ giữ thuộc tính cần thiết

Muốn lấy danh sách các thành phố đang có học viên:

```text
π_city(Students)
```

Kết quả theo ngữ nghĩa **tập hợp**:

| city |
|---|
| Hà Nội |
| TP. Hồ Chí Minh |
| Đà Nẵng |

Mặc dù `Students` có **hai** người ở Hà Nội, phép chiếu chỉ trả về **một** bộ `('Hà Nội')`.

SQL cần dùng `DISTINCT` nếu muốn tương đương chính xác:

```sql
SELECT DISTINCT city
FROM training_ra.students;
```

Ngược lại:

```sql
SELECT city
FROM training_ra.students;
```

theo SQL mặc định trả **bốn hàng**, trong đó “Hà Nội” lặp hai lần. Đây là khác biệt quan trọng giữa quan hệ toán học và **bag/multiset** của SQL.

### 5.1. Ghép phép chọn với phép chiếu

“Tên các học viên ở Hà Nội”:

```text
π_student_name(σ_(city = 'Hà Nội')(Students))
```

Kết quả: **An**, **Chi**. Trong SQL:

```sql
SELECT DISTINCT student_name
FROM training_ra.students
WHERE city = 'Hà Nội';
```

Biểu thức được đọc **từ trong ra ngoài**: chọn các bộ theo thành phố trước, sau đó chỉ giữ cột tên. `π` là **chọn cột**, không có nghĩa “lựa chọn phương án A/B” trong giao diện.

## 6. Phép hợp, giao và hiệu trên các tập bộ

Các toán tử tập hợp cần những quan hệ **tương thích để hợp (union-compatible)**: cùng số thuộc tính, các thuộc tính tương ứng có miền/kiểu tương thích để so sánh; tùy cách định nghĩa đại số, cần đồng nhất hoặc đổi tên các thuộc tính trước khi áp dụng. Trong SQL, các cột được ghép theo **vị trí** trong `UNION`, `INTERSECT` và `EXCEPT`; phải bảo đảm cùng số cột và kiểu tương thích.

Ví dụ tạo hai quan hệ một cột:

```text
HanoiIDs = π_student_id(σ_(city = 'Hà Nội')(Students))
         = {1, 3}

SQLIDs = π_student_id(σ_(course_id = 'C01')(Enrollments))
       = {1, 2, 3}
```

### 6.1. Hợp (union)

```text
HanoiIDs ∪ SQLIDs = {1, 2, 3}
```

Diễn giải: mã học viên **ở Hà Nội hoặc đã đăng ký C01 (hoặc cả hai)**.

```sql
SELECT student_id
FROM training_ra.students
WHERE city = 'Hà Nội'
UNION
SELECT student_id
FROM training_ra.enrollments
WHERE course_id = 'C01';
```

`UNION` theo mặc định loại các hàng trùng. `UNION ALL` giữ các hàng trùng và **không trực tiếp tương đương** với phép hợp tập hợp cổ điển.

### 6.2. Giao (intersection)

```text
HanoiIDs ∩ SQLIDs = {1, 3}
```

Diễn giải: học viên **vừa ở Hà Nội vừa đăng ký C01**.

```sql
SELECT student_id
FROM training_ra.students
WHERE city = 'Hà Nội'
INTERSECT
SELECT student_id
FROM training_ra.enrollments
WHERE course_id = 'C01';
```

Trong tập hợp, có thể xây dựng giao từ hiệu:

```text
R ∩ S = R − (R − S)
```

### 6.3. Hiệu (difference)

```text
SQLIDs − HanoiIDs = {2}
```

Diễn giải: người đã đăng ký C01 **nhưng không ở Hà Nội**. Đổi thứ tự phép hiệu cho kết quả khác:

```text
HanoiIDs − SQLIDs = ∅
```

Trong PostgreSQL:

```sql
SELECT student_id
FROM training_ra.enrollments
WHERE course_id = 'C01'
EXCEPT
SELECT student_id
FROM training_ra.students
WHERE city = 'Hà Nội';
```

`EXCEPT` trả tập hàng từ truy vấn bên trái không xuất hiện ở truy vấn bên phải. Không nhầm **hiệu** với `NOT IN` ở SQL: `NULL` trong danh sách của `NOT IN` có thể khiến kết quả bất ngờ theo logic ba giá trị.

## 7. Tích Descartes (Cartesian product)

`R × S` tạo **mọi cặp kết hợp** một bộ từ R với một bộ từ S. Nếu `|R| = m` và `|S| = n`, số bộ trong tích là `m × n` (xét các bộ có thể phân biệt theo toàn bộ thuộc tính đã đặt tên rõ).

Với dữ liệu mẫu:

```text
Students × Courses
4 học viên × 3 khóa học = 12 bộ
```

Ví dụ một vài bộ:

| student_id | student_name | course_id | course_title |
|---:|---|---|---|
| 1 | An | C01 | SQL cơ bản |
| 1 | An | C02 | Mạng máy tính |
| 2 | Bình | C03 | Hệ điều hành |

**Không phải tất cả 12 bộ là đăng ký thực tế**. Tích Descartes chỉ liệt kê các tổ hợp có thể tạo về mặt toán học.

SQL:

```sql
SELECT s.student_id, s.student_name,
       c.course_id, c.course_title
FROM training_ra.students AS s
CROSS JOIN training_ra.courses AS c;
```

Một phép nối theo điều kiện có thể được hiểu từ tích Descartes và chọn:

```text
R ⋈_θ S = σ_θ(R × S)
```

Trong thực thi, DBMS **không bắt buộc** materialize toàn bộ tích Descartes rồi lọc. Bộ tối ưu có thể chọn **hash join**, **merge join**, **nested-loop join** hoặc phương án khác tùy dữ liệu và chỉ mục.

## 8. Phép đổi tên (rename) và truy vấn cùng một bảng nhiều lần

Khi hai quan hệ có các cột trùng tên, cần phân biệt cột thuộc bên nào. Toán tử đổi tên `ρ` giúp đặt một tên khác cho quan hệ hoặc các thuộc tính.

Ví dụ: tìm các **cặp học viên khác nhau cùng đăng ký một khóa học**. Ta cần hai bản sử dụng của `Enrollments`:

```text
E1 = ρ_E1(Enrollments)
E2 = ρ_E2(Enrollments)

π_(E1.student_id, E2.student_id, E1.course_id)
(
  σ_(E1.course_id = E2.course_id
     AND E1.student_id < E2.student_id)
  (E1 × E2)
)
```

Trong SQL, bí danh đảm nhiệm vai trò phân biệt hai bản tham chiếu:

```sql
SELECT DISTINCT
       e1.student_id AS student_a,
       e2.student_id AS student_b,
       e1.course_id
FROM training_ra.enrollments AS e1
JOIN training_ra.enrollments AS e2
  ON e1.course_id = e2.course_id
 AND e1.student_id < e2.student_id
ORDER BY course_id, student_a, student_b;
```

Điều kiện `e1.student_id < e2.student_id` vừa loại cặp một người với chính mình, vừa tránh kết quả trùng theo thứ tự đảo ngược `(1,2)` và `(2,1)`. Vì cùng một học viên có thể học nhiều khóa chung với người khác, kết quả có thể có cùng cặp học viên ở các `course_id` khác nhau.

## 9. Kết nối (join): ghép thông tin từ nhiều quan hệ

**Phép kết nối (join)** trả các bộ ghép đáp ứng một điều kiện. Nó là một thao tác trung tâm trong cơ sở dữ liệu quan hệ vì mô hình chuẩn hóa thường đặt các thuộc tính vào nhiều bảng liên quan.

### 9.1. Kết nối theo điều kiện (theta join)

Muốn ghép đăng ký với tên học viên:

```text
Students ⋈_(Students.student_id = Enrollments.student_id) Enrollments
```

Các bộ thu được có thông tin học viên đi kèm từng lần đăng ký. Điều kiện `=` khiến đây cũng là một **equi-join** (nối bằng). Theta join tổng quát có thể dùng điều kiện so sánh khác như `<`, `>` hoặc điều kiện kết hợp.

```sql
SELECT s.student_id, s.student_name, e.course_id
FROM training_ra.students AS s
JOIN training_ra.enrollments AS e
  ON e.student_id = s.student_id
ORDER BY s.student_id, e.course_id;
```

Với **inner join**, học viên Dũng chưa có đăng ký **không xuất hiện**.

### 9.2. Kết nối tự nhiên (natural join) và rủi ro

Phép **natural join** `Students ⋈ Enrollments` theo định nghĩa ghép trên **mọi thuộc tính cùng tên** và chỉ giữ một bản của mỗi thuộc tính chung. Trong ví dụ, hai quan hệ chỉ chung cột `student_id` nên thao tác mang nghĩa mong muốn.

Tuy nhiên, nếu sau này cả hai bảng đều có thêm `status` nhưng ý nghĩa khác nhau, natural join sẽ tự ghép thêm cả `status` và có thể làm mất hàng không mong muốn. Vì vậy, trong SQL sản xuất thường nên **viết điều kiện nối tường minh qua `JOIN ... ON ...`**, đặc biệt khi lược đồ phát triển.

**Không nhầm FK với JOIN:** khóa ngoại là **ràng buộc tham chiếu**; JOIN là **thao tác truy vấn**. Có thể JOIN mà không có FK, và có FK không có nghĩa mọi truy vấn tự động JOIN.

### 9.3. Kết nối ba bảng: từ mã đến tên khóa học

“Danh sách học viên và khóa họ đăng ký”:

```text
π_(student_name, course_title)
(
  (Students ⋈_(Students.student_id = Enrollments.student_id) Enrollments)
  ⋈_(Enrollments.course_id = Courses.course_id) Courses
)
```

SQL tương ứng:

```sql
SELECT DISTINCT s.student_name, c.course_title
FROM training_ra.students AS s
JOIN training_ra.enrollments AS e
  ON e.student_id = s.student_id
JOIN training_ra.courses AS c
  ON c.course_id = e.course_id
ORDER BY s.student_name, c.course_title;
```

Ở bước đầu, học viên được ghép với các đăng ký theo `student_id`. Ở bước tiếp theo, đăng ký được ghép với tên khóa theo `course_id`. Cuối cùng chỉ giữ hai thuộc tính cần hiển thị.

### 9.4. Bán kết nối và phản kết nối

**Bán kết nối trái** (*left semijoin*) `R ⋉ S` trả về **những bộ của R có ít nhất một bộ bên S khớp điều kiện**; kết quả chỉ chứa thuộc tính của R. Ví dụ tìm **học viên đã đăng ký ít nhất một khóa**.

```text
Students ⋉_(Students.student_id = Enrollments.student_id) Enrollments
```

Kết quả chứa An, Bình, Chi; không có Dũng. SQL diễn đạt rõ ý bằng `EXISTS`:

```sql
SELECT s.student_id, s.student_name, s.city
FROM training_ra.students AS s
WHERE EXISTS (
    SELECT 1
    FROM training_ra.enrollments AS e
    WHERE e.student_id = s.student_id
);
```

**Phản kết nối trái** (*left antijoin*) giữ những bộ của R **không có bộ S phù hợp**. Nó rất hữu ích cho câu hỏi phủ định: “Học viên nào chưa đăng ký khóa nào?”

```sql
SELECT s.student_id, s.student_name
FROM training_ra.students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM training_ra.enrollments AS e
    WHERE e.student_id = s.student_id
);
```

Kết quả: **Dũng**. Trong đại số tập hợp có thể diễn đạt bằng:

```text
π_(student_id)(Students)
−
π_(student_id)(Students ⋈_(Students.student_id = Enrollments.student_id) Enrollments)
```

Đây là một biểu thức trả **mã học viên**; muốn thêm tên có thể JOIN trở lại `Students` hoặc dùng biểu thức phản kết nối trả đủ thuộc tính. `EXISTS`/`NOT EXISTS` cũng giúp tránh một số bẫy `NULL` so với `NOT IN`.

### 9.5. Outer join là phần mở rộng so với đại số cổ điển

`LEFT JOIN` có thể giữ **cả học viên chưa đăng ký**, điền `NULL` cho cột phía không khớp:

```sql
SELECT s.student_id, s.student_name, e.course_id
FROM training_ra.students AS s
LEFT JOIN training_ra.enrollments AS e
  ON e.student_id = s.student_id
ORDER BY s.student_id, e.course_id;
```

Hàng của Dũng có `course_id = NULL`. **Outer join không thuộc bộ toán tử quan hệ cổ điển dựa trên tập bộ không có NULL**; nó là một phép mở rộng thực dụng của SQL/đại số quan hệ mở rộng. Những phép biến đổi tối ưu an toàn cho inner join **không phải lúc nào cũng an toàn** khi áp dụng với outer join.

## 10. Phép chia (division): câu hỏi “tất cả”

Phép chia quan hệ `÷` dùng cho những câu hỏi dạng **“đối tượng nào liên hệ với tất cả đối tượng trong một tập yêu cầu?”**.

Giả sử:

```text
R(student_id, course_id) = Enrollments
S(course_id) = {C01, C02}
```

Ta muốn tìm các học viên đã đăng ký **tất cả khóa bắt buộc C01 và C02**. Theo dữ liệu mẫu, An (1) và Chi (3) đăng ký cả hai khóa; Bình chỉ có C01; Dũng không có đăng ký.

```text
R ÷ S = {1, 3}
```

Với các tập thuộc tính tách nhau `X` và `Y`, `R(X,Y) ÷ S(Y)` trả những giá trị X mà **với mọi Y thuộc S, bộ (X,Y) phải thuộc R**.

### 10.1. Diễn đạt chia qua các toán tử cơ bản

```text
R(X,Y) ÷ S(Y)
  = π_X(R) − π_X( (π_X(R) × S) − R )
```

Ý tưởng:

1. Lấy các ứng viên X từ `π_X(R)`.
2. Tạo mọi cặp (X,Y) mà ứng viên **phải có** với các Y yêu cầu.
3. Lấy hiệu để tìm những cặp **còn thiếu** trong R.
4. Loại những ứng viên X có ít nhất một cặp còn thiếu.

Vì vậy phép chia có thể diễn đạt từ **chiếu, tích Descartes và hiệu**; nó không phải toán tử cơ sở bắt buộc của mọi hệ đại số.

### 10.2. SQL với hai lần NOT EXISTS

Giả sử danh sách bắt buộc chính là C01 và C02:

```sql
WITH required_courses(course_id) AS (
    VALUES ('C01'::TEXT), ('C02'::TEXT)
)
SELECT s.student_id, s.student_name
FROM training_ra.students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM required_courses AS r
    WHERE NOT EXISTS (
        SELECT 1
        FROM training_ra.enrollments AS e
        WHERE e.student_id = s.student_id
          AND e.course_id = r.course_id
    )
)
ORDER BY s.student_id;
```

Đọc từ trong ra:

- Truy vấn trong cùng kiểm tra liệu học viên **có** đăng ký khóa r không.
- `NOT EXISTS` ở giữa xác định một khóa bắt buộc **bị thiếu**.
- `NOT EXISTS` ở ngoài giữ học viên **không thiếu bất kỳ khóa bắt buộc nào**.

Kết quả là **An** và **Chi**.

**Trường hợp tập S rỗng:** câu “đã đăng ký tất cả khóa trong tập rỗng” đúng về mặt logic với mọi học viên nếu miền ứng viên là `Students`. Truy vấn `NOT EXISTS` phía trên sẽ trả cả bốn học viên. Trong khi đó, định nghĩa chia cổ điển `R ÷ S` với tập ứng viên `π_X(R)` chỉ trả những X đã xuất hiện trong R; khi S rỗng, Dũng không nằm trong `π_X(Enrollments)`. Đây là khác biệt do **lựa chọn miền ứng viên**, không phải nghịch lý. Cần xác định rõ tập đối tượng cần xét trong yêu cầu nghiệp vụ.

## 11. Đại số quan hệ mở rộng: tính toán, nhóm và sắp xếp

Đại số quan hệ cổ điển tập trung vào các toán tử trên quan hệ. Nhiều hệ truy vấn thực tế mở rộng thêm:

- **Phép chiếu mở rộng**: tạo thuộc tính tính toán, ví dụ `credits * 2 AS workload`.
- **Nhóm và tổng hợp**: `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`, thường ký hiệu bằng `γ` trong tài liệu đại số mở rộng.
- **Outer join**, **semijoin**, **antijoin**, **sắp xếp** và **giới hạn số hàng** tùy hệ biểu thức.
- **Hàm cửa sổ (window functions)** của SQL, không đồng nhất với các phép tập hợp cơ bản.

Ví dụ đếm số khóa học mỗi học viên đăng ký, **kể cả người chưa có đăng ký**:

```sql
SELECT s.student_id, s.student_name,
       COUNT(e.course_id) AS enrolled_course_count
FROM training_ra.students AS s
LEFT JOIN training_ra.enrollments AS e
  ON e.student_id = s.student_id
GROUP BY s.student_id, s.student_name
ORDER BY s.student_id;
```

Kết quả:

| student_id | student_name | enrolled_course_count |
|---:|---|---:|
| 1 | An | 2 |
| 2 | Bình | 1 |
| 3 | Chi | 3 |
| 4 | Dũng | 0 |

Phải dùng `COUNT(e.course_id)` nếu muốn Dũng nhận 0: với `LEFT JOIN`, `COUNT(*)` sẽ đếm **một hàng đã được bổ sung NULL** của Dũng và cho 1, trái với số đăng ký thực tế. `GROUP BY`, `ORDER BY` và xử lý `NULL` cần được xem là các **mở rộng/ngữ nghĩa SQL**, không phải phép chiếu đơn thuần.

## 12. Ghép biểu thức: từ câu hỏi nghiệp vụ tới truy vấn

Xét yêu cầu: **“Liệt kê tên các học viên ở Hà Nội đăng ký khóa SQL cơ bản.”**

Một biểu thức đại số có thể viết:

```text
π_student_name
(
  (σ_(city = 'Hà Nội')(Students)
    ⋈_(Students.student_id = Enrollments.student_id)
    Enrollments)
    ⋈_(Enrollments.course_id = Courses.course_id)
  σ_(course_title = 'SQL cơ bản')(Courses)
)
```

Ta có thể hiểu thành bốn bước:

1. Chỉ giữ học viên ở Hà Nội: An, Chi.
2. Chỉ giữ khóa học “SQL cơ bản”: C01.
3. Nối với đăng ký theo mã học viên và mã khóa học.
4. Chiếu cột tên và loại kết quả trùng theo ngữ nghĩa tập hợp.

SQL tương ứng:

```sql
SELECT DISTINCT s.student_name
FROM training_ra.students AS s
JOIN training_ra.enrollments AS e
  ON e.student_id = s.student_id
JOIN training_ra.courses AS c
  ON c.course_id = e.course_id
WHERE s.city = 'Hà Nội'
  AND c.course_title = 'SQL cơ bản'
ORDER BY s.student_name;
```

Kết quả: **An**, **Chi**.

```mermaid
flowchart TB
    S["Students"] --> SF["Lọc city = Hà Nội"]
    C["Courses"] --> CF["Lọc course_title = SQL cơ bản"]
    E["Enrollments"] --> J1["JOIN theo student_id"]
    SF --> J1
    J1 --> J2["JOIN theo course_id"]
    CF --> J2
    J2 --> P["Chiếu student_name; loại trùng"]
    P --> O["An, Chi"]
```

**Đại số giúp tách yêu cầu thành phép toán có ý nghĩa.** DBMS có thể dùng một thứ tự thực thi vật lý khác nhưng phải giữ **kết quả quan sát được** của câu SQL theo các quy tắc ngôn ngữ.

## 13. Tại sao đại số quan hệ quan trọng đối với tối ưu truy vấn?

Nhiều biểu thức có **kết quả logic tương đương**, nhưng chi phí thực hiện khác nhau. Bộ tối ưu của DBMS có thể dựa vào các quy tắc biến đổi đại số, thông tin khóa, thống kê, chỉ mục và chi phí dự kiến để chọn kế hoạch thực thi.

### 13.1. Đẩy phép chọn xuống gần nguồn dữ liệu

Nếu điều kiện `p` chỉ dùng thuộc tính của R, với **inner join**:

```text
σ_p(R ⋈_θ S) ≡ (σ_p(R)) ⋈_θ S
```

Ví dụ lọc học viên Hà Nội trước khi JOIN với hàng triệu đăng ký thường làm giảm số bộ trung gian cần xử lý. Nhưng câu lệnh SQL có nhất thiết thực hiện đúng thứ tự văn bản hay không là quyết định của bộ tối ưu.

### 13.2. Gộp và hoán đổi các phép chọn

```text
σ_p(σ_q(R)) ≡ σ_(p AND q)(R)

σ_p(σ_q(R)) ≡ σ_q(σ_p(R))
```

Với điều kiện thuần túy không có tác dụng phụ trong mô hình cổ điển, có thể đổi thứ tự lọc mà không đổi tập kết quả. Các trường hợp SQL có hàm không xác định, lỗi biểu thức hoặc ngữ nghĩa ba giá trị cần được xét riêng, nên không nên tự ý ép thứ tự đánh giá bằng giả định dựa trên đại số cổ điển.

### 13.3. Đẩy phép chiếu nhưng phải giữ khóa nối

Nếu chỉ cần `student_name` ở đầu ra, ta có thể bỏ nhiều cột thừa **trong kết quả trung gian**, nhưng vẫn phải giữ `student_id` để nối Students với Enrollments và `course_id` để nối với Courses.

Ví dụ không thể thay Students bằng `π_student_name(Students)` trước khi nối theo `student_id`: ta đã làm mất khóa nối. Quy tắc đúng là chọn **các cột đầu ra cộng tất cả cột cần cho điều kiện nối/lọc** ở các bước trung gian.

Ngoài ra, phép chiếu tập hợp có loại bộ trùng; nếu tối ưu SQL với `DISTINCT`, `GROUP BY` hoặc đếm số hàng, việc đẩy/bỏ loại trùng cần được chứng minh dựa trên **ngữ nghĩa nhiều bộ trùng** và khóa.

### 13.4. Tính kết hợp và giao hoán của inner join

Trong đại số quan hệ tập hợp, các inner join phù hợp có thể được **đổi thứ tự** theo tính kết hợp/giao hoán, miễn các điều kiện nối và tên thuộc tính được diễn đạt chính xác:

```text
(R ⋈ S) ⋈ T  ≡  R ⋈ (S ⋈ T)
```

DBMS có thể chọn nối bảng nhỏ/lọc kỹ trước, thay vì cố tuân theo thứ tự các bảng được liệt kê. Tuy nhiên, **outer join** không có đầy đủ những phép biến đổi tương đương này do các hàng không khớp và `NULL` được tạo thêm.

### 13.5. Đại số logic khác kế hoạch vật lý

Một biểu thức `R ⋈ S` chỉ xác định **kết quả** cần có. DBMS còn phải quyết định:

- Dùng quét tuần tự hay chỉ mục?
- Dùng hash join, merge join hay nested loop?
- Có đẩy điều kiện lọc vào quá trình đọc dữ liệu không?
- Có sắp xếp, tạo bảng trung gian hoặc dùng bộ nhớ đệm không?

Trong PostgreSQL, `EXPLAIN` xem kế hoạch **dự kiến**; `EXPLAIN ANALYZE` thực thi truy vấn để đo thực tế, nên chỉ nên dùng khi đã hiểu tác động của câu SQL trên môi trường thích hợp.

```sql
EXPLAIN
SELECT s.student_name, c.course_title
FROM training_ra.students AS s
JOIN training_ra.enrollments AS e
  ON e.student_id = s.student_id
JOIN training_ra.courses AS c
  ON c.course_id = e.course_id
WHERE s.city = 'Hà Nội';
```

Với bộ dữ liệu rất nhỏ, bộ tối ưu có thể thích **sequential scan** hơn việc dùng chỉ mục; không thể kết luận chỉ mục “bị bỏ qua sai” chỉ từ một ví dụ nhỏ.

## 14. Đối chiếu đại số quan hệ cổ điển với SQL hiện đại

| Vấn đề | Đại số quan hệ cổ điển | SQL thường gặp |
|---|---|---|
| **Tập hay nhiều bộ trùng** | Quan hệ là **tập**; không có bộ trùng | `SELECT` mặc định có thể có bộ trùng; `DISTINCT` loại trùng |
| **Thứ tự hàng** | Không có thứ tự bảo đảm | Chỉ `ORDER BY` ở cấp kết quả phù hợp mới xác định thứ tự yêu cầu |
| **NULL** | Mô hình cổ điển thường không có NULL SQL | Có `NULL` và logic ba giá trị `TRUE/FALSE/UNKNOWN` |
| **Kết nối** | Phép nối xác định từ tập bộ và điều kiện | `INNER/LEFT/RIGHT/FULL JOIN`, `ON`, `USING`, `NATURAL` |
| **Hợp/hiệu/giao** | Dùng tập hợp | `UNION`, `EXCEPT`, `INTERSECT`; biến thể `ALL` nếu DBMS hỗ trợ |
| **Tổng hợp** | Không thuộc bộ toán tử cơ bản | `GROUP BY`, `HAVING`, `COUNT`, `SUM`, window functions |
| **Tính toán trên thuộc tính** | Không nhất thiết có trong đại số cơ bản | Biểu thức `SELECT`, hàm, ép kiểu |
| **Cập nhật dữ liệu** | Tập trung vào truy vấn/biến đổi quan hệ | `INSERT`, `UPDATE`, `DELETE`, `MERGE` (tùy DBMS) |
| **Khóa và ràng buộc** | Thuộc mô hình và lý thuyết toàn vẹn, không phải toán tử truy vấn | `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `CHECK` |

### 14.1. Bẫy logic ba giá trị với NULL

Trong SQL:

```sql
SELECT student_id
FROM training_ra.students
WHERE city <> 'Hà Nội';
```

Nếu có học viên `city IS NULL`, hàng đó **không được trả về** bởi `WHERE city <> 'Hà Nội'`, bởi vì biểu thức trả về `UNKNOWN` chứ không phải `TRUE`. Muốn bao gồm cả giá trị chưa biết, phải nêu rõ điều kiện:

```sql
WHERE city <> 'Hà Nội' OR city IS NULL
```

Đây là lý do không thể áp dụng mọi đồng nhất thức của logic tập hợp hai giá trị một cách vô điều kiện lên biểu thức SQL có `NULL`.

### 14.2. ORDER BY không phải đặc tính của quan hệ

Kết quả `π_city(Students)` là một **tập các thành phố**. Nó không có thứ tự “Hà Nội trước Đà Nẵng” về mặt quan hệ. Khi ứng dụng yêu cầu danh sách sắp xếp, câu SQL cần `ORDER BY city`. Không dựa vào thứ tự chèn, chỉ mục hoặc thứ tự hàng hiển thị trong một lần chạy để suy ra thứ tự luôn ổn định.

### 14.3. SQL mang tính khai báo; đại số biểu diễn các phép toán logic

Đại số quan hệ cung cấp cách **cấu thành truy vấn từ các toán tử**. SQL thường được xem là ngôn ngữ **khai báo**: nêu điều kiện và dữ liệu đầu ra, còn DBMS chọn kế hoạch thực thi. Việc một câu SQL có thể được diễn dịch thành biểu thức đại số **không có nghĩa** DBMS bắt buộc thao tác tuần tự từ toán tử trong cùng ra ngoài như một chương trình thủ công.

## 15. Thực hành trên PostgreSQL

Để các ví dụ SQL ở trên có thể chạy lại, tạo schema `training_ra` trong **cơ sở dữ liệu thử nghiệm**, với quyền tạo đối tượng phù hợp. Giả định schema chưa tồn tại; không dùng script trên cơ sở dữ liệu sản xuất.

### 15.1. Tạo ba bảng và khóa

```sql
CREATE SCHEMA training_ra;

CREATE TABLE training_ra.students (
    student_id BIGINT PRIMARY KEY,
    student_name TEXT NOT NULL,
    city TEXT NOT NULL
);

CREATE TABLE training_ra.courses (
    course_id TEXT PRIMARY KEY,
    course_title TEXT NOT NULL,
    credits INTEGER NOT NULL CHECK (credits > 0)
);

CREATE TABLE training_ra.enrollments (
    student_id BIGINT NOT NULL
        REFERENCES training_ra.students(student_id),
    course_id TEXT NOT NULL
        REFERENCES training_ra.courses(course_id),
    PRIMARY KEY (student_id, course_id)
);
```

**Chú ý:** Khóa chính ghép bảo đảm học viên không bị đăng ký trùng cùng khóa học trong ví dụ; khóa ngoại bảo đảm học viên và khóa học đều tồn tại. Các constraint thuộc **tính toàn vẹn lược đồ**, không phải những toán tử như `σ` và `π`.

### 15.2. Nhập dữ liệu minh họa

```sql
INSERT INTO training_ra.students (student_id, student_name, city)
VALUES
    (1, 'An', 'Hà Nội'),
    (2, 'Bình', 'TP. Hồ Chí Minh'),
    (3, 'Chi', 'Hà Nội'),
    (4, 'Dũng', 'Đà Nẵng');

INSERT INTO training_ra.courses (course_id, course_title, credits)
VALUES
    ('C01', 'SQL cơ bản', 3),
    ('C02', 'Mạng máy tính', 2),
    ('C03', 'Hệ điều hành', 3);

INSERT INTO training_ra.enrollments (student_id, course_id)
VALUES
    (1, 'C01'), (1, 'C02'),
    (2, 'C01'),
    (3, 'C01'), (3, 'C02'), (3, 'C03');
```

### 15.3. Bốn truy vấn kiểm chứng nhanh

| Câu hỏi | Toán tử trung tâm | Kết quả theo dữ liệu |
|---|---|---|
| Ai ở Hà Nội? | `σ`, `π` | An, Chi |
| Ai học C01 nhưng không ở Hà Nội? | `σ`, `π`, `−` | Bình |
| Ai chưa có bất kỳ đăng ký nào? | Phản kết nối / hiệu tập hợp | Dũng |
| Ai đăng ký cả C01 và C02? | `÷` hoặc `NOT EXISTS` lồng nhau | An, Chi |

Lưu ý rằng một mục tiêu SQL có thể có **nhiều biểu thức đại số tương đương**. Chẳng hạn “ai đã học C01” có thể viết bằng JOIN rồi chiếu, dùng bán kết nối, hoặc dùng `EXISTS`. Không có yêu cầu mỗi truy vấn phải được diễn đạt bằng đúng một phép duy nhất.

## 16. Các lỗi tư duy thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “Đại số quan hệ chỉ là tên khác của SQL.” | Đại số là hệ toán tử hình thức; SQL có ngữ nghĩa và tính năng mở rộng riêng. |
| “Phép chọn `σ` chọn cột.” | `σ` **lọc hàng**; `π` **chọn cột** và theo tập hợp loại trùng. |
| “Phép chiếu ra một cột vẫn giữ mọi hàng trùng.” | Trong đại số cổ điển, kết quả là tập; SQL cần `DISTINCT` để mô phỏng. |
| “JOIN chính là FK.” | JOIN là toán tử truy vấn; FK là ràng buộc tồn tại tham chiếu. |
| “CROSS JOIN luôn sai.” | Nó có mục đích, nhưng tạo nhiều tổ hợp; cần biết liệu mọi tổ hợp có ý nghĩa nghiệp vụ không. |
| “NATURAL JOIN luôn an toàn vì tự nối theo tên.” | Khi thêm cột trùng tên ngoài ý muốn, nó có thể đổi nghĩa truy vấn. |
| “UNION và UNION ALL như nhau.” | `UNION` loại trùng; `UNION ALL` giữ trùng. |
| “Nếu LEFT JOIN có hàng NULL tức là bảng gốc có sẵn NULL.” | NULL có thể do outer join bổ sung để biểu diễn thiếu hàng khớp. |
| “Đảo thứ tự các JOIN sẽ luôn đúng với mọi JOIN.” | Quy tắc inner join không áp dụng vô điều kiện cho outer join và các yếu tố SQL đặc biệt. |
| “DBMS thực thi biểu thức đúng từ trong ra ngoài.” | Bộ tối ưu có thể biến đổi và chọn kế hoạch vật lý tương đương. |
| “NOT IN luôn thay được NOT EXISTS.” | NULL và điều kiện tương quan có thể khiến hai truy vấn khác kết quả. |
| “Quan hệ có thứ tự theo khóa chính.” | Khóa xác định tính duy nhất; muốn có thứ tự trình bày phải dùng `ORDER BY`. |

## 17. Bài tập vận dụng

Vẫn dùng ba bảng `Students`, `Courses` và `Enrollments` cùng dữ liệu ở phần 2.

### Bài 1 — Chọn và chiếu

Viết biểu thức đại số quan hệ và SQL lấy **tên các khóa có ít nhất 3 tín chỉ**. Giải thích vì sao `SELECT DISTINCT` có thể cần nếu cột tên khóa không được bảo đảm duy nhất.

### Bài 2 — Hiệu và phản kết nối

Viết biểu thức lấy **mã các học viên chưa đăng ký C02** nhưng vẫn thuộc tập `Students`, kể cả học viên chưa học khóa nào. Sau đó viết SQL bằng `NOT EXISTS` và nêu kết quả với dữ liệu mẫu.

### Bài 3 — Nối và lọc

Liệt kê **tên học viên và tên khóa học** cho các đăng ký có `credits = 3`. Chỉ ra điều kiện nối và bước chiếu cuối.

### Bài 4 — Phép chia

Tập khóa bắt buộc gồm `{C01, C02, C03}`. Học viên nào đã đăng ký **tất cả ba khóa**? Viết diễn giải bằng `÷` hoặc `NOT EXISTS` hai lớp.

### Bài 5 — Biến đổi tối ưu

Giải thích vì sao:

```text
σ_(city = 'Hà Nội')(Students ⋈ Enrollments)
```

có thể biến đổi thành:

```text
(σ_(city = 'Hà Nội')(Students)) ⋈ Enrollments
```

trong trường hợp inner join tương ứng. Điều kiện lọc có thể được đẩy xuống bảng nào và vì sao không được bỏ `student_id` trước bước nối?

<details>
<summary>Gợi ý đối chiếu đáp án</summary>

**Bài 1.** Biểu thức: `π_course_title(σ_(credits >= 3)(Courses))`. SQL:

```sql
SELECT DISTINCT course_title
FROM training_ra.courses
WHERE credits >= 3;
```

Kết quả: “SQL cơ bản”, “Hệ điều hành”. `Courses.course_id` là khóa nhưng `course_title` trong schema minh họa **không khai báo UNIQUE**, vì vậy hai khóa có thể có cùng tên; chiếu quan hệ sẽ loại trùng theo tên.

**Bài 2.** Biểu thức:

```text
π_student_id(Students)
− π_student_id(σ_(course_id = 'C02')(Enrollments))
```

SQL:

```sql
SELECT s.student_id, s.student_name
FROM training_ra.students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM training_ra.enrollments AS e
    WHERE e.student_id = s.student_id
      AND e.course_id = 'C02'
);
```

Kết quả: **Bình (2)** và **Dũng (4)**. Nếu bắt đầu từ `Enrollments` thay vì Students, Dũng sẽ bị bỏ sót.

**Bài 3.** Chọn `σ_(credits=3)(Courses)` rồi nối `Enrollments` qua `course_id` và `Students` qua `student_id`, sau đó chiếu `(student_name, course_title)`. SQL:

```sql
SELECT DISTINCT s.student_name, c.course_title
FROM training_ra.enrollments AS e
JOIN training_ra.students AS s
  ON s.student_id = e.student_id
JOIN training_ra.courses AS c
  ON c.course_id = e.course_id
WHERE c.credits = 3;
```

Kết quả gồm (An, SQL cơ bản), (Bình, SQL cơ bản), (Chi, SQL cơ bản), (Chi, Hệ điều hành).

**Bài 4.** Chỉ **Chi (3)** đăng ký C01, C02 và C03. Ký hiệu:

```text
Enrollments ÷ {C01, C02, C03} = {3}
```

Có thể dùng truy vấn `NOT EXISTS` lồng nhau ở phần 10 sau khi thêm C03 vào CTE `required_courses`.

**Bài 5.** Điều kiện `city = 'Hà Nội'` chỉ phụ thuộc vào `Students`. Lọc trước có thể giảm số hàng cần JOIN mà không đổi kết quả inner join theo `student_id`. Vẫn phải giữ `student_id` để khớp đăng ký; `π_student_name(Students)` trước JOIN sẽ loại mất khóa cần thiết.

</details>

## 18. Tổng kết

- Đại số quan hệ là hệ các **toán tử hình thức trên quan hệ**, với kết quả vẫn là một quan hệ; tính đóng giúp tạo biểu thức truy vấn phức tạp.
- Nhóm nền tảng gồm **chọn (σ), chiếu (π), hợp (∪), hiệu (−), tích Descartes (×), đổi tên (ρ)**. Các phép **giao, nối, chia** có thể được suy ra hoặc bổ sung tùy hệ toán tử.
- Toán tử **chọn lọc bộ**, **chiếu lọc thuộc tính**, **JOIN ghép dữ liệu theo điều kiện**, **hiệu diễn đạt sự thiếu vắng**, **chia diễn đạt yêu cầu “tất cả”**.
- Đại số quan hệ cổ điển dùng **tập hợp không có bộ trùng và không có NULL SQL**; vì vậy cần thận trọng khi chuyển sang `DISTINCT`, `UNION ALL`, outer join và `NULL` của SQL.
- Nhiều biểu thức tương đương tạo cơ sở cho **biến đổi truy vấn**, đặc biệt đẩy chọn/chiếu và đổi thứ tự inner join. Kế hoạch vật lý vẫn do DBMS quyết định dựa trên thống kê, chỉ mục và chi phí.

Nắm đại số quan hệ giúp người học trả lời ba câu hỏi mỗi khi viết truy vấn: **“Dữ liệu nào được lọc?”, “Những quan hệ nào được kết hợp?”, “Kết quả cuối cùng cần những thuộc tính nào?”**. Từ đó, việc đọc SQL, kiểm chứng kết quả và phân tích tối ưu trở nên có căn cứ thay vì chỉ dựa vào thử và sai.
