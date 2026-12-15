# Phép chọn hàng và phép chiếu thuộc tính

Một hệ thống đào tạo lưu danh sách học viên trong bảng gồm **mã học viên**, **họ tên**, **thành phố**, **tuổi** và **trạng thái hoạt động**. Người quản lý hỏi hai câu:

- “Hãy tìm **những học viên đang hoạt động**.” Đây là yêu cầu **lọc hàng** theo một điều kiện.
- “Hãy cho tôi biết hệ thống có học viên ở **những thành phố nào**.” Đây là yêu cầu **lấy một thuộc tính** và, nếu xét theo tập hợp, chỉ giữ các giá trị khác nhau.

Trong **đại số quan hệ (relational algebra)**, hai thao tác nền tảng tương ứng là **phép chọn (selection, ký hiệu σ)** và **phép chiếu (projection, ký hiệu π)**. Phép chọn quyết định **hàng nào được giữ**; phép chiếu quyết định **thuộc tính nào có mặt trong kết quả**. Kết hợp chúng cho phép diễn đạt phần lớn nhu cầu truy vấn cơ bản trước khi chuyển sang SQL.

Bài học thuộc chương **Đại số quan hệ** của module **DATABASE_FUNDAMENTALS**. Những khái niệm này kết nối mô hình quan hệ với `SELECT`, `WHERE`, `DISTINCT`, chỉ mục, tối ưu truy vấn, khóa và ngữ nghĩa dữ liệu trùng.

Sau bài học, bạn có thể:

- Phát biểu phép chọn σ và phép chiếu π bằng **ký hiệu toán học** cùng ý nghĩa trên quan hệ.
- Dự đoán **lược đồ, số hàng và giá trị** sau mỗi phép toán.
- Phân biệt phép chiếu theo **ngữ nghĩa tập hợp** với `SELECT` mặc định của SQL theo **ngữ nghĩa đa tập (bag/multiset)**.
- Viết SQL tương đương bằng `WHERE`, danh sách cột và `DISTINCT` khi cần.
- Ghép nhiều phép chọn–chiếu, xác định thứ tự hợp lệ và giải thích một số phép biến đổi tương đương.
- Nhận diện các sai lầm liên quan `NULL`, dữ liệu trùng, khóa, chỉ mục và thứ tự kết quả.

## 1. Nhắc lại nền tảng: quan hệ, bộ và thuộc tính

Trong mô hình quan hệ, một **quan hệ** là một tập các **bộ (tuple)** có cùng cấu trúc thuộc tính. Ta thường trình bày quan hệ dưới dạng bảng để dễ đọc:

- **Quan hệ (relation):** tập các bộ có cùng lược đồ, ví dụ `Students`.
- **Bộ (tuple):** một phần tử/hàng của quan hệ, ví dụ học viên có `student_id = 1`.
- **Thuộc tính (attribute):** tên thành phần của mỗi bộ, ví dụ `city`.
- **Lược đồ (schema):** tập thuộc tính cùng các miền giá trị/ràng buộc, ví dụ `Students(student_id, full_name, city, age, is_active)`.
- **Lực lượng (cardinality):** số bộ của quan hệ, ký hiệu \(|R|\).
- **Bậc (degree/arity):** số thuộc tính của quan hệ.

Trong đại số quan hệ cổ điển:

1. Quan hệ là **tập hợp**: không có hai bộ hoàn toàn giống nhau.
2. Không có **thứ tự hàng được bảo đảm**.
3. Đại số cơ bản giả định các giá trị thuộc miền xác định; khái niệm `NULL` và logic ba trị của SQL là phần mở rộng/thực tế triển khai cần xử lý riêng.
4. Các toán tử nhận quan hệ làm đầu vào và tạo **quan hệ mới** làm đầu ra; nhờ vậy có thể **lồng ghép các phép toán**.

Một bảng SQL có thể cho phép hàng trùng nếu không có ràng buộc phù hợp, và `SELECT` mặc định thường giữ các hàng trùng trong kết quả. Đây là khác biệt cần nhớ khi chuyển ký hiệu đại số sang câu lệnh SQL.

## 2. Bộ dữ liệu xuyên suốt

Xét quan hệ `Students` sau:

| student_id | full_name | city | age | is_active |
| ---: | --- | --- | ---: | --- |
| 1 | An | Hà Nội | 20 | true |
| 2 | Bình | Đà Nẵng | 22 | true |
| 3 | Chi | Hà Nội | 20 | false |
| 4 | Dung | Huế | 25 | true |
| 5 | Hà | Hà Nội | 22 | true |
| 6 | Lan | Huế | 20 | false |

Trong bài này, `student_id` là **khóa chính**, nên sáu hàng là sáu bộ phân biệt. `city` có thể trùng vì nhiều học viên ở cùng thành phố. Đúng như vậy, “trùng giá trị của một thuộc tính” **không phải** “trùng toàn bộ bộ”.

Để thực hành trên PostgreSQL, tạo bảng và nạp dữ liệu:

```sql
CREATE TABLE students (
    student_id INTEGER PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    city VARCHAR(100) NOT NULL,
    age SMALLINT NOT NULL CHECK (age >= 0),
    is_active BOOLEAN NOT NULL
);

INSERT INTO students (student_id, full_name, city, age, is_active)
VALUES
    (1, 'An',   'Hà Nội', 20, TRUE),
    (2, 'Bình', 'Đà Nẵng', 22, TRUE),
    (3, 'Chi',  'Hà Nội', 20, FALSE),
    (4, 'Dung', 'Huế', 25, TRUE),
    (5, 'Hà',   'Hà Nội', 22, TRUE),
    (6, 'Lan',  'Huế', 20, FALSE);
```

Dữ liệu cố ý có nhiều học viên cùng thành phố, cùng độ tuổi và cùng trạng thái để phân biệt rõ **phép chọn hàng** với **phép chiếu thuộc tính**.

Các ký hiệu dưới đây sử dụng `R = Students` để ngắn gọn.

## 3. Phép chọn σ: giữ những bộ thỏa điều kiện

Phép chọn (*selection*) có ký hiệu:

\[
\sigma_{p}(R)
\]

Trong đó:

- \(R\) là quan hệ đầu vào.
- \(p\) là **vị từ/điều kiện lọc** có thể đánh giá trên mỗi bộ.
- Kết quả gồm **những bộ của \(R\) mà \(p\) đúng**.

Định nghĩa theo tập hợp:

\[
\sigma_{p}(R)=\{\,t\in R\mid p(t)=\mathrm{true}\,\}.
\]

Phép chọn **không tự bỏ cột**: các bộ đầu ra giữ nguyên toàn bộ thuộc tính như quan hệ đầu vào.

### Ví dụ A — học viên đang hoạt động

```text
σ_{is_active = true}(Students)
```

Kết quả:

| student_id | full_name | city | age | is_active |
| ---: | --- | --- | ---: | --- |
| 1 | An | Hà Nội | 20 | true |
| 2 | Bình | Đà Nẵng | 22 | true |
| 4 | Dung | Huế | 25 | true |
| 5 | Hà | Hà Nội | 22 | true |

Từ 6 bộ còn **4 bộ**, nhưng lược đồ **vẫn gồm năm thuộc tính**.

SQL tương ứng:

```sql
SELECT student_id, full_name, city, age, is_active
FROM students
WHERE is_active = TRUE;
```

Trong PostgreSQL có thể viết `WHERE is_active` vì cột là kiểu `BOOLEAN`. Để bài học dễ so sánh với ký hiệu đại số, ta viết điều kiện `is_active = TRUE` tường minh.

### Ví dụ B — học viên sống tại Hà Nội

```text
σ_{city = 'Hà Nội'}(Students)
```

Kết quả gồm học viên **An (1)**, **Chi (3)** và **Hà (5)**. Lược đồ vẫn là `(student_id, full_name, city, age, is_active)`.

```sql
SELECT student_id, full_name, city, age, is_active
FROM students
WHERE city = 'Hà Nội';
```

Điều kiện `city = 'Hà Nội'` chỉ quyết định **có giữ hàng không**; nó không làm `city` biến mất khỏi kết quả.

## 4. Biểu thức điều kiện của phép chọn

Vị từ \(p\) có thể là phép so sánh hoặc tổ hợp nhiều điều kiện.

| Ký hiệu đại số | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `=` | `city = 'Huế'` | Bằng giá trị đã cho. |
| `≠` | `city ≠ 'Huế'` | Khác giá trị đã cho. |
| `<`, `≤` | `age ≤ 20` | Nhỏ hơn / không lớn hơn. |
| `>`, `≥` | `age ≥ 21` | Lớn hơn / không nhỏ hơn. |
| `∧` | `is_active = true ∧ age ≥ 21` | Hai điều kiện **đồng thời đúng**. |
| `∨` | `city = 'Huế' ∨ city = 'Đà Nẵng'` | Ít nhất một điều kiện đúng. |
| `¬` | `¬(is_active = true)` | Phủ định điều kiện. |

Trong SQL, các ký hiệu thường được viết bằng `<>`, `<=`, `>=`, `AND`, `OR` và `NOT`.

### Ví dụ C — đang hoạt động và từ 21 tuổi

```text
σ_{is_active = true ∧ age ≥ 21}(Students)
```

Kết quả gồm **Bình (22)**, **Dung (25)** và **Hà (22)**:

```sql
SELECT student_id, full_name, city, age, is_active
FROM students
WHERE is_active = TRUE AND age >= 21;
```

Lọc “đang hoạt động **hoặc** ở Huế” thì khác:

```sql
SELECT student_id, full_name, city, age, is_active
FROM students
WHERE is_active = TRUE OR city = 'Huế';
```

Kết quả gồm **An, Bình, Dung, Hà, Lan** (5 hàng): Lan không hoạt động nhưng ở Huế.

### Dùng ngoặc để giữ đúng ý nghĩa

```sql
-- Đang hoạt động và (ở Hà Nội hoặc Huế).
WHERE is_active = TRUE
  AND (city = 'Hà Nội' OR city = 'Huế')
```

Khác với:

```sql
-- (Đang hoạt động và ở Hà Nội) hoặc ở Huế.
WHERE is_active = TRUE
  AND city = 'Hà Nội'
  OR city = 'Huế'
```

Trong SQL, `AND` thường có độ ưu tiên cao hơn `OR`, nhưng nên dùng **ngoặc** thay vì trông chờ người đọc nhớ quy tắc. Câu sau nhận cả **Lan ở Huế, không hoạt động**, còn câu trước không nhận Lan.

## 5. Đặc tính của phép chọn: không đổi lược đồ, chỉ lọc hàng

Với một quan hệ \(R\) và điều kiện \(p\) trên các thuộc tính của \(R\):

\[
\operatorname{schema}(\sigma_p(R))=\operatorname{schema}(R)
\]

và:

\[
0\le|\sigma_p(R)|\le|R|.
\]

Giải thích:

- **Bậc không đổi:** nếu quan hệ có 5 thuộc tính, kết quả sau phép chọn vẫn có 5.
- **Số bộ không tăng:** chỉ giữ hoặc bỏ các bộ sẵn có.
- **Không tạo giá trị mới:** phép chọn không tính toán thêm một cột mới.
- **Không thay đổi dữ liệu gốc:** đây là một phép toán truy vấn, không phải lệnh `DELETE` hay `UPDATE`.
- **Không bảo đảm thứ tự:** kết quả là một quan hệ; SQL cũng không tự bảo đảm thứ tự nếu thiếu `ORDER BY`.

Một điều kiện luôn đúng trả lại toàn bộ quan hệ. Một điều kiện không có bộ nào thỏa trả về **quan hệ rỗng nhưng vẫn có lược đồ** của đầu vào.

Ví dụ:

```sql
SELECT *
FROM students
WHERE age > 100;
```

Không có học viên trong dữ liệu mẫu thỏa điều kiện, nên kết quả có **0 hàng**, nhưng cấu trúc các cột trong kết quả vẫn tồn tại.

## 6. Phép chiếu π: lấy một tập thuộc tính

Phép chiếu (*projection*) có ký hiệu:

\[
\pi_{A_1,A_2,\ldots,A_k}(R).
\]

Trong đó \(A_1,\ldots,A_k\) là **các thuộc tính cần giữ lại** của quan hệ \(R\).

Với đại số quan hệ theo ngữ nghĩa tập hợp, định nghĩa có thể viết:

\[
\pi_A(R)=\{\,t[A]\mid t\in R\,\},
\]

trong đó \(t[A]\) là bộ thu được khi chỉ giữ những thuộc tính thuộc tập \(A\).

**Điểm cốt lõi:** sau khi bỏ một số thuộc tính, những bộ từng khác nhau có thể trở thành **giống hệt nhau**. Vì kết quả của đại số quan hệ là **tập hợp**, các bộ trùng hoàn toàn trong phép chiếu chỉ xuất hiện **một lần**.

### Ví dụ D — những thành phố có học viên

```text
π_{city}(Students)
```

Ở bảng nguồn, `city` có các giá trị:

```text
Hà Nội
Đà Nẵng
Hà Nội
Huế
Hà Nội
Huế
```

Kết quả phép chiếu theo tập hợp chỉ có:

| city |
| --- |
| Hà Nội |
| Đà Nẵng |
| Huế |

Số bộ kết quả là **3**, không phải 6.

SQL diễn đạt sát ngữ nghĩa tập hợp:

```sql
SELECT DISTINCT city
FROM students;
```

Nếu bỏ `DISTINCT`:

```sql
SELECT city
FROM students;
```

SQL mặc định cho **6 hàng** (trừ khi có cấu trúc truy vấn khác làm thay đổi số hàng), gồm các giá trị thành phố lặp lại. Đây là điểm phân biệt đặc biệt quan trọng giữa **π cổ điển** và `SELECT` mặc định của SQL.

## 7. Chiếu nhiều thuộc tính: trùng phải xét trên cả bộ cột

Xét:

```text
π_{city, is_active}(Students)
```

Mỗi bộ kết quả có **hai** thuộc tính. Từ sáu hàng nguồn:

```text
(Hà Nội, true)    -- An
(Đà Nẵng, true)   -- Bình
(Hà Nội, false)   -- Chi
(Huế, true)       -- Dung
(Hà Nội, true)    -- Hà
(Huế, false)      -- Lan
```

Hai bộ của An và Hà đều trở thành `(Hà Nội, true)`, nên chỉ giữ **một** bộ đó.

Kết quả có **5 bộ**:

| city | is_active |
| --- | --- |
| Hà Nội | true |
| Đà Nẵng | true |
| Hà Nội | false |
| Huế | true |
| Huế | false |

SQL:

```sql
SELECT DISTINCT city, is_active
FROM students;
```

**`DISTINCT` áp dụng trên toàn bộ tập cột được chọn**, không có nghĩa “mỗi cột phải có giá trị duy nhất riêng”.

Ví dụ có hai bộ `(Hà Nội, true)` và `(Hà Nội, false)`: mặc dù cùng `city`, chúng **không trùng** vì `is_active` khác nhau.

### Nếu chiếu cả khóa chính

```text
π_{student_id, city}(Students)
```

Kết quả vẫn có **6 bộ**, bởi `student_id` phân biệt từng học viên.

Điều này không có nghĩa phép chiếu luôn giữ số hàng. **Có giữ khóa phân biệt hàng hay không** là yếu tố quan trọng quyết định việc các bộ có thể trùng nhau sau phép chiếu.

## 8. Đặc tính của phép chiếu: thay lược đồ, có thể giảm số bộ

Với tập thuộc tính \(A\) hợp lệ của \(R\):

\[
\operatorname{schema}(\pi_A(R))=A
\]

và:

\[
0\le|\pi_A(R)|\le|R|.
\]

Theo mô hình tập hợp, phép chiếu có thể giảm số bộ do **loại trùng sau khi bỏ thuộc tính**.

| Phép toán | Thuộc tính kết quả | Số bộ với dữ liệu mẫu |
| --- | --- | ---: |
| `Students` | `student_id, full_name, city, age, is_active` | 6 |
| `π_city(Students)` | `city` | 3 |
| `π_city,is_active(Students)` | `city, is_active` | 5 |
| `π_student_id,city(Students)` | `student_id, city` | 6 |
| `π_is_active(Students)` | `is_active` | 2 |

Để thực hiện phép chiếu theo ngữ nghĩa tập hợp, SQL thường cần `SELECT DISTINCT ...`.

**Quan trọng:** Một quan hệ không có thứ tự cột theo nghĩa một danh sách trình bày bắt buộc như giao diện SQL; ký hiệu π nêu **những thuộc tính trong lược đồ kết quả**. Khi viết SQL, thứ tự cột trong danh sách `SELECT` lại quyết định thứ tự hiển thị các cột trong kết quả tabular do driver trả về. Đây là khác biệt giữa mô hình toán học và cách truy cập bằng SQL.

## 9. Phân biệt nhanh phép chọn và phép chiếu

| Tiêu chí | Phép chọn σ | Phép chiếu π |
| --- | --- | --- |
| Mục tiêu | Lọc **các hàng**. | Lấy **các thuộc tính/cột**. |
| Ký hiệu | `σ_p(R)` | `π_A(R)` |
| Dựa vào | Vị từ đúng/sai trên mỗi bộ. | Danh sách thuộc tính cần giữ. |
| Lược đồ kết quả | **Giữ nguyên** lược đồ đầu vào. | Chỉ gồm các thuộc tính được chiếu. |
| Số bộ | Không lớn hơn số bộ đầu vào. | Không lớn hơn số bộ đầu vào theo ngữ nghĩa tập hợp. |
| Loại trùng? | Không làm phát sinh cơ chế loại trùng riêng. | Bộ trùng sau khi bỏ thuộc tính **được loại** trong đại số quan hệ cổ điển. |
| SQL gần tương ứng | `WHERE` | Danh sách cột trong `SELECT`, thêm `DISTINCT` nếu cần đúng ngữ nghĩa tập hợp. |

Có thể ghi nhớ bằng một hình dung:

```text
Quan hệ đầu vào R:    6 hàng × 5 thuộc tính

σ_(is_active = true):
  ↓ Giảm hàng
  4 hàng × 5 thuộc tính

π_(city):
  → Giảm thuộc tính
  3 hàng × 1 thuộc tính (theo ngữ nghĩa tập hợp)
```

Hai thao tác đều tạo quan hệ mới, nên có thể **kết hợp** để trả lời những câu hỏi phức tạp hơn.

## 10. Kết hợp: chọn hàng rồi chiếu thuộc tính

Yêu cầu: **“Hãy liệt kê các thành phố có học viên đang hoạt động.”**

Ta cần:

1. Giữ học viên đang hoạt động bằng phép chọn.
2. Giữ lại thuộc tính thành phố bằng phép chiếu.
3. Loại các thành phố trùng nhau theo ngữ nghĩa tập hợp.

Biểu thức:

\[
\pi_{\mathrm{city}}\bigl(\sigma_{\mathrm{is\_active=true}}(\mathrm{Students})\bigr).
\]

Đọc **từ trong ra ngoài**:

```text
Students
  ↓ σ_(is_active = true)
  {An, Bình, Dung, Hà}
  ↓ π_(city)
  {Hà Nội, Đà Nẵng, Huế}
```

SQL:

```sql
SELECT DISTINCT city
FROM students
WHERE is_active = TRUE;
```

Với dữ liệu mẫu, số hàng trung gian sau chọn là **4**, còn kết quả phép chiếu là **3** thành phố.

### Ví dụ E — tên học viên Hà Nội đang hoạt động

```text
π_{full_name}(
    σ_{city = 'Hà Nội' ∧ is_active = true}(Students)
)
```

Kết quả theo tập hợp là:

| full_name |
| --- |
| An |
| Hà |

SQL:

```sql
SELECT DISTINCT full_name
FROM students
WHERE city = 'Hà Nội'
  AND is_active = TRUE;
```

Nếu cần **định danh từng học viên**, nên chiếu thêm `student_id`:

```sql
SELECT student_id, full_name
FROM students
WHERE city = 'Hà Nội'
  AND is_active = TRUE;
```

Điều này tránh nhầm hai người **trùng tên** thành một đối tượng nếu kết quả chỉ giữ tên. Phải xác định đầu ra dùng để **liệt kê tên khác nhau** hay **liệt kê từng người thực tế**.

## 11. Thứ tự phép toán có thể làm biểu thức không hợp lệ

Giả sử muốn tìm học viên `age >= 21` nhưng chỉ hiển thị `full_name`.

Cách đúng:

```text
π_{full_name}(σ_{age ≥ 21}(Students))
```

Phép chọn cần thuộc tính `age` để kiểm tra, sau đó mới chiếu lấy `full_name`.

Nếu đảo thứ tự:

```text
σ_{age ≥ 21}(π_{full_name}(Students))
```

thì **không hợp lệ**: kết quả trung gian của `π_full_name` **không còn thuộc tính `age`**, nên phép chọn bên ngoài không thể đánh giá điều kiện.

Trong SQL, có thể viết:

```sql
SELECT full_name
FROM students
WHERE age >= 21;
```

SQL này hợp lệ vì điều kiện `WHERE` được xét trên dữ liệu đầu vào trước khi xác định danh sách cột kết quả ở `SELECT` theo ngữ nghĩa truy vấn. Không nên hiểu cú pháp `SELECT full_name FROM ... WHERE age ...` là “SQL xóa hết cột khác trước rồi mới chạy `WHERE`”.

### Chọn xong rồi chiếu sẽ cho gì?

Với dữ liệu mẫu:

```text
σ_{age ≥ 21}(Students)  → Bình (22), Dung (25), Hà (22)
π_{full_name}(...)      → {Bình, Dung, Hà}
```

SQL theo tập hợp:

```sql
SELECT DISTINCT full_name
FROM students
WHERE age >= 21;
```

Điểm cần rút ra: **một phép chọn phải có sẵn các thuộc tính được nhắc tới trong vị từ** tại thời điểm nó được áp dụng.

## 12. Một số phép biến đổi tương đương của phép chọn

Trong đại số quan hệ cổ điển, nhiều phép toán có thể **viết lại** mà không đổi kết quả. Những phép biến đổi này giúp giải thích ý tưởng tối ưu hóa truy vấn.

### 12.1. Tách điều kiện AND thành hai phép chọn liên tiếp

\[
\sigma_{p\land q}(R)
=
\sigma_p\bigl(\sigma_q(R)\bigr).
\]

Ví dụ:

```text
σ_{city = 'Hà Nội' ∧ is_active = true}(Students)

=

σ_{city = 'Hà Nội'}(
    σ_{is_active = true}(Students)
)
```

Cả hai đều nhận các học viên **An** và **Hà**, kèm toàn bộ thuộc tính.

### 12.2. Hai phép chọn có thể đổi thứ tự trong đại số tập hợp

\[
\sigma_p(\sigma_q(R))
=
\sigma_q(\sigma_p(R)).
\]

Ví dụ, lọc `age >= 21` trước rồi lọc `city = 'Hà Nội'` cho cùng tập kết quả như làm theo thứ tự ngược: **Hà (5)**.

Trong SQL, bộ tối ưu có thể sắp xếp lại cách thực thi các vị từ, nhưng **không nên dựa vào thứ tự viết điều kiện `WHERE` để bảo đảm thứ tự đánh giá những biểu thức có lỗi/tác dụng phụ**. Với thao tác an toàn như so sánh cột, hai cách diễn đạt thường tương đương về giá trị kết quả.

### 12.3. Gộp các phép chiếu lồng nhau

Nếu \(A\subseteq B\subseteq \operatorname{schema}(R)\):

\[
\pi_A(\pi_B(R))=\pi_A(R).
\]

Ví dụ:

```text
π_{city}(
    π_{student_id, city, age}(Students)
)

=

π_{city}(Students)
```

Kết quả là tập `{Hà Nội, Đà Nẵng, Huế}`. Phép chiếu ngoài chỉ cần `city`, nên việc chiếu trung gian thêm `student_id` và `age` không làm đổi kết quả cuối.

**Giới hạn:** nếu chiếu trung gian **không giữ** thuộc tính mà phép chiếu ngoài cần, biểu thức không hợp lệ. Ví dụ `π_age(π_city(Students))` không có ý nghĩa vì `age` đã bị bỏ.

## 13. Khi nào có thể hoán đổi phép chọn và phép chiếu?

Một phép biến đổi hữu ích là đẩy phép chọn qua phép chiếu. Nhưng cần điều kiện rất rõ:

> **Tất cả thuộc tính dùng trong vị từ chọn phải còn có mặt sau phép chiếu.**

Nếu \(p\) chỉ dùng các thuộc tính trong \(A\):

\[
\sigma_p(\pi_A(R))
=
\pi_A(\sigma_p(R)).
\]

Ví dụ:

```text
σ_{city = 'Hà Nội'}(
    π_{city, age}(Students)
)

=

π_{city, age}(
    σ_{city = 'Hà Nội'}(Students)
)
```

Kết quả cả hai là tập:

```text
(Hà Nội, 20)
(Hà Nội, 22)
```

Do An và Chi đều có `(Hà Nội, 20)`, phép chiếu theo ngữ nghĩa tập hợp chỉ giữ một bộ này.

### Phản ví dụ: điều kiện dùng cột đã bỏ

```text
σ_{is_active = true}(π_{city}(Students))
```

**Không hợp lệ** vì `is_active` không nằm trong kết quả `π_city`.

Biểu thức hợp lệ:

```text
π_{city}(σ_{is_active = true}(Students))
```

Nhưng **không** thể đơn giản đổi thành “chiếu `city` trước rồi chọn” khi phép chọn còn cần `is_active`.

Đây là một trong những lý do bộ tối ưu truy vấn phải hiểu **các thuộc tính cần dùng** trước khi quyết định loại bỏ cột ở một giai đoạn thực thi.

## 14. SQL `SELECT` mặc định không hoàn toàn giống π cổ điển

Khác biệt quan trọng nhất khi áp dụng đại số quan hệ vào SQL là **ngữ nghĩa tập hợp so với đa tập**.

### 14.1. Quan hệ toán học không có bộ trùng

Phép chiếu cổ điển:

```text
π_{city}(Students)
```

trả ba thành phố khác nhau.

### 14.2. SQL thường giữ hàng trùng

```sql
SELECT city
FROM students;
```

trả sáu hàng, vì `SELECT` mặc định dùng ngữ nghĩa tương tự **`ALL`**: có thể giữ lại nhiều hàng giống nhau sau khi chọn ít cột.

Trong SQL, biểu thức viết tường minh là:

```sql
SELECT ALL city
FROM students;
```

Trong đa số trường hợp, kết quả tương đương `SELECT city ...` khi không có `DISTINCT`.

### 14.3. `DISTINCT` gần tương ứng với phép chiếu theo tập hợp

```sql
SELECT DISTINCT city
FROM students;
```

trả một hàng cho mỗi giá trị thành phố khác nhau. Với nhiều cột:

```sql
SELECT DISTINCT city, is_active
FROM students;
```

`DISTINCT` so sánh **cả bộ cột kết quả**, không chỉ cột đầu.

**Cần tránh nhầm:** `SELECT DISTINCT city, is_active` không có nghĩa “giữ duy nhất một hàng cho mỗi thành phố”. Nó giữ một hàng cho **mỗi cặp khác nhau** `(city, is_active)`.

### 14.4. Vì sao SQL cần giữ trùng?

Nhiều truy vấn nghiệp vụ cần biết **số lượt xuất hiện**, không chỉ tập giá trị khác nhau. Ví dụ muốn liệt kê thành phố của **từng học viên** để thống kê tần suất, sáu hàng trong `SELECT city` vẫn có ý nghĩa. SQL chọn ngữ nghĩa đa tập mặc định để hỗ trợ những nhu cầu này; khi cần tập giá trị khác nhau, dùng `DISTINCT` có chủ đích.

## 15. `NULL` và logic ba trị: giới hạn của phép tương ứng

Đại số quan hệ cổ điển không dựa vào dấu hiệu thiếu dữ liệu `NULL` như SQL thực tế. SQL có ba kết quả logic thường gặp khi so sánh:

- **`TRUE`**
- **`FALSE`**
- **`UNKNOWN`**, ví dụ so sánh thông thường với `NULL`.

`WHERE` chỉ giữ những hàng mà điều kiện cho **`TRUE`**. Những hàng có điều kiện `FALSE` hoặc `UNKNOWN` đều bị loại.

Ví dụ PostgreSQL với một dữ liệu minh họa riêng:

```sql
WITH contacts(contact_id, city) AS (
    VALUES
        (1, 'Hà Nội'::TEXT),
        (2, NULL::TEXT),
        (3, 'Huế'::TEXT)
)
SELECT contact_id, city
FROM contacts
WHERE city <> 'Hà Nội';
```

Kết quả **chỉ có liên hệ 3** ở Huế. Liên hệ 2 với `city IS NULL` không được giữ, vì `NULL <> 'Hà Nội'` cho `UNKNOWN` chứ không phải `TRUE`.

Nếu nghiệp vụ muốn cả những giá trị **không biết**:

```sql
WITH contacts(contact_id, city) AS (
    VALUES
        (1, 'Hà Nội'::TEXT),
        (2, NULL::TEXT),
        (3, 'Huế'::TEXT)
)
SELECT contact_id, city
FROM contacts
WHERE city <> 'Hà Nội'
   OR city IS NULL;
```

Kết quả gồm liên hệ **2** và **3**.

### Không dùng `= NULL` để tìm dữ liệu thiếu

```sql
-- Không tìm các giá trị thiếu theo ý định:
WHERE city = NULL

-- Đúng:
WHERE city IS NULL
```

### `DISTINCT` và `NULL`

SQL `SELECT DISTINCT city` thường gộp nhiều hàng `NULL` thành **một nhóm kết quả `NULL`**, dù trong điều kiện so sánh thông thường `NULL = NULL` không cho `TRUE`.

Đây là quy tắc riêng của loại trùng và nhóm trong SQL, không thể suy thẳng từ logic hai trị của đại số quan hệ cổ điển. Khi thiết kế truy vấn thực tế, phải phân biệt rõ:

1. **Lọc theo điều kiện:** `WHERE` và logic ba trị.
2. **Loại hàng trùng:** `DISTINCT` và quy tắc so sánh các bộ kết quả.
3. **Giá trị thiếu có nghĩa gì:** quyết định nghiệp vụ về dữ liệu chưa biết, không áp dụng hoặc chưa thu thập.

## 16. Đưa phép chọn vào tình huống có nhiều bảng

Trong thực tế, một câu hỏi có thể dùng quan hệ trung gian tạo bởi **phép nối (join)**, rồi tiếp tục chọn và chiếu. Bài này chỉ giới thiệu ở mức kết hợp, không thay thế bài học riêng về phép nối.

Giả sử tạo bảng đăng ký sau khi đã có `students`:

```sql
CREATE TABLE enrollments (
    student_id INTEGER NOT NULL REFERENCES students(student_id),
    course_code VARCHAR(12) NOT NULL,
    PRIMARY KEY (student_id, course_code)
);

INSERT INTO enrollments (student_id, course_code)
VALUES
    (1, 'SQL101'),
    (1, 'DB201'),
    (2, 'SQL101'),
    (4, 'SQL101'),
    (5, 'DB201');
```

Hỏi: **“Những học viên ở Hà Nội đã đăng ký ít nhất một khóa học là ai?”**

Một cách diễn đạt bằng đại số quan hệ (các thuộc tính trùng tên được định danh theo quan hệ nguồn):

```text
π_{Students.student_id, Students.full_name}(
    σ_{Students.city = 'Hà Nội'}(
        Students ⋈_{Students.student_id = Enrollments.student_id} Enrollments
    )
)
```

Kết quả theo tập hợp: **(1, An)** và **(5, Hà)**.

SQL:

```sql
SELECT DISTINCT s.student_id, s.full_name
FROM students AS s
JOIN enrollments AS e
  ON e.student_id = s.student_id
WHERE s.city = 'Hà Nội';
```

Vì học viên An có **hai lượt đăng ký**, kết quả sau `JOIN` chứa **hai hàng** mang thông tin An. Phép chiếu theo tập hợp hoặc `DISTINCT` loại bản sao để liệt kê **mỗi học viên một lần**.

Nếu cần chỉ hỏi **“học viên nào có ít nhất một đăng ký?”**, có thể dùng `EXISTS` để diễn tả điều kiện tồn tại mà không tạo các hàng trùng từ phép nối:

```sql
SELECT s.student_id, s.full_name
FROM students AS s
WHERE s.city = 'Hà Nội'
  AND EXISTS (
      SELECT 1
      FROM enrollments AS e
      WHERE e.student_id = s.student_id
  );
```

Cả hai truy vấn trả An và Hà trên dữ liệu mẫu. `EXISTS` không phải là ký hiệu σ/π thuần túy, mà là một cách diễn đạt SQL phù hợp với **ý định lọc theo sự tồn tại**.

## 17. Đẩy phép chọn và giảm cột: trực giác tối ưu truy vấn

Vì phép chọn có thể giảm số hàng và phép chiếu có thể giảm số thuộc tính, việc áp dụng chúng **sớm khi hợp lệ** có thể giảm dữ liệu trung gian.

Ví dụ với `Students` có một triệu hàng và `Enrollments` có nhiều triệu hàng:

- Nếu chỉ cần học viên ở Hà Nội, có thể lọc `Students.city = 'Hà Nội'` trước khi nối.
- Nếu chỉ cần `student_id` và `full_name`, các thuộc tính không cần thiết cho kết quả hoặc các phép toán sau có thể được bỏ khỏi dữ liệu trung gian.
- **Nhưng** vẫn phải giữ `student_id` cho điều kiện `JOIN` và `city` cho điều kiện lọc cho đến khi các phép toán cần chúng hoàn tất.

Một cách nhìn:

```mermaid
flowchart TD
    A["Students (nhiều bộ, nhiều thuộc tính)"]
    B["Enrollments"]
    A --> C["σ: city = Hà Nội"]
    C --> D["Giữ các thuộc tính cần cho JOIN và kết quả"]
    D --> E["JOIN theo student_id"]
    B --> E
    E --> F["π: student_id, full_name"]
    F --> G["Kết quả theo tập hợp"]
```

Đây là **trực giác đại số**, không phải lời hứa rằng DBMS chắc chắn thực thi các bước đúng theo thứ tự viết trong sơ đồ. Bộ tối ưu có thể đổi thứ tự vật lý, kết hợp phép toán và chọn thuật toán khác để giảm chi phí.

### Điều kiện phải thuộc đúng bảng nếu đẩy xuống dưới JOIN

Ví dụ điều kiện `s.city = 'Hà Nội'` chỉ dùng cột của `Students`, nên thường có thể áp dụng lên `Students` trước một **inner join** mà không đổi ngữ nghĩa.

Nhưng điều kiện dùng `Enrollments.course_code` không thể áp dụng lên riêng `Students` vì `Students` không có cột đó.

Với **outer join**, các phép biến đổi không còn đơn giản như inner join do hàng không khớp và `NULL` sinh ra bởi phép nối. Không được tự ý đẩy điều kiện qua `LEFT JOIN` nếu chưa chứng minh kết quả vẫn tương đương.

## 18. Chỉ mục và tính chọn lọc của điều kiện

Trong DBMS thật, phép chọn `WHERE` có thể dùng **chỉ mục (index)** để tìm nhanh các hàng thỏa điều kiện, nhưng điều đó phụ thuộc dữ liệu và bộ tối ưu.

Ví dụ:

```sql
CREATE INDEX idx_students_city
ON students(city);
```

Truy vấn:

```sql
SELECT student_id, full_name
FROM students
WHERE city = 'Hà Nội';
```

có khả năng tận dụng chỉ mục trên `city` nếu bộ tối ưu nhận thấy có lợi. Với bảng chỉ sáu hàng, **quét toàn bảng** có thể rẻ hơn, nên không nên khẳng định chắc chắn chỉ mục sẽ được dùng.

**Tính chọn lọc (selectivity)** mô tả mức độ điều kiện loại bỏ hàng. Ví dụ trong dữ liệu mẫu:

- `city = 'Hà Nội'` giữ 3/6 hàng.
- `is_active = TRUE` giữ 4/6 hàng.
- `age > 100` giữ 0/6 hàng.

Tùy thống kê và phân bố, điều kiện giữ rất ít hàng có thể khiến tra cứu chỉ mục hấp dẫn hơn; song độ chọn lọc **không phải yếu tố duy nhất** quyết định kế hoạch thực thi.

### Tránh biến đổi cột khi không cần

Ví dụ:

```sql
WHERE city = 'Hà Nội'
```

thường thuận lợi hơn cho chỉ mục thông thường trên `city` so với:

```sql
WHERE LOWER(city) = LOWER('Hà Nội')
```

vì hàm áp dụng trên cột có thể khiến chỉ mục đơn giản trên `city` không dùng trực tiếp được. Nếu cần tìm kiếm không phân biệt hoa–thường, hãy thiết kế **collation/kiểu dữ liệu/chỉ mục biểu thức** theo DBMS và quy tắc ngôn ngữ.

**Chỉ mục làm phép chọn nhanh hơn trong một số trường hợp; nó không thay đổi ý nghĩa toán học của σ.**

## 19. Những phép SQL thường bị nhầm với chọn hoặc chiếu

Không phải mọi câu lệnh có chữ `SELECT` đều chỉ là một phép chiếu đơn giản.

| SQL | Ý nghĩa | Liên hệ với đại số |
| --- | --- | --- |
| `WHERE city = 'Huế'` | Lọc bộ theo điều kiện. | Gần với **σ**. |
| `SELECT DISTINCT city` | Lấy tập các thành phố khác nhau. | Gần với **π_city** cổ điển. |
| `SELECT city` | Trả các giá trị thành phố và giữ lặp. | Chiếu theo **đa tập** của SQL. |
| `SELECT COUNT(*)` | Tính số hàng. | **Phép tổng hợp**, không phải π cổ điển. |
| `GROUP BY city` | Tạo nhóm theo thành phố để tổng hợp. | Đại số mở rộng/nhóm, không chỉ là π. |
| `ORDER BY city` | Quy định thứ tự hiển thị kết quả SQL. | Không phải tính chất của quan hệ thuần túy. |
| `LIMIT 10` | Lấy tối đa mười hàng theo cơ chế truy vấn. | Không phải σ/π cổ điển; cần `ORDER BY` để xác định mười hàng theo thứ tự có chủ đích. |
| `SELECT age + 1 AS next_age` | Tạo giá trị được tính toán. | Chiếu mở rộng/tính biểu thức, không đơn thuần chỉ giữ một thuộc tính sẵn có. |
| `JOIN` | Kết hợp quan hệ theo điều kiện. | Toán tử khác; có thể kết hợp với σ và π. |

### `ORDER BY` không tự là phép chọn hoặc phép chiếu

```sql
SELECT DISTINCT city
FROM students
ORDER BY city;
```

`DISTINCT` giúp tạo tập giá trị thành phố khác nhau; `ORDER BY` phục vụ **thứ tự trình bày**. Không có `ORDER BY`, không được dựa vào thứ tự vật lý hay thứ tự thấy ở một lần chạy.

### `GROUP BY` không phải lúc nào cũng thay được `DISTINCT`

```sql
SELECT city, COUNT(*) AS student_count
FROM students
GROUP BY city;
```

Truy vấn này không chỉ giữ các giá trị `city` khác nhau mà còn **tính số học viên của từng thành phố**. Đây là phép tổng hợp trên nhóm, có ý nghĩa bổ sung ngoài π.

## 20. Dữ liệu trùng trong kết quả không chứng minh dữ liệu nguồn sai

Giả sử viết:

```sql
SELECT full_name
FROM students;
```

Nếu hai học viên cùng tên “An”, SQL có thể trả hai hàng `An`. Điều đó có thể **hoàn toàn đúng** nếu họ là hai người khác nhau.

Thêm `DISTINCT`:

```sql
SELECT DISTINCT full_name
FROM students;
```

sẽ chỉ giữ một lần tên “An”, nhưng **không có nghĩa** hệ thống đã hợp nhất hai người thành một thực thể. Đây là phép chiếu theo tên, không phải quy trình khử trùng danh tính.

Cần phân biệt:

1. **Bản ghi trùng thật sự trong dữ liệu nguồn:** có thể do nhập lặp hoặc không có ràng buộc nghiệp vụ.
2. **Hai thực thể khác nhau có thuộc tính trùng:** ví dụ hai học viên có cùng `city` hay `full_name`.
3. **Hàng trùng sau khi chiếu ít cột:** bỏ ID khiến các bộ trở nên giống nhau.
4. **Hàng bị nhân khi `JOIN` quan hệ 1–N:** một học viên có hai lượt đăng ký, nên xuất hiện hai hàng trong kết quả nối.
5. **Tập kết quả được yêu cầu duy nhất theo một khóa:** khi đó cần xác định chính xác **khóa của đơn vị muốn liệt kê**.

`DISTINCT` là công cụ định dạng ngữ nghĩa tập hợp của **kết quả truy vấn**. Nó **không** thay thế `PRIMARY KEY`, `UNIQUE`, kiểm tra dữ liệu nguồn hoặc việc xác định grain của báo cáo.

## 21. Các lỗi điển hình khi dùng σ và π

| Nhầm lẫn | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “σ chỉ lấy vài cột.” | σ lọc **hàng**, không bỏ thuộc tính. | Dùng π để chọn cột. |
| “π lấy những hàng đạt điều kiện.” | π chọn **thuộc tính**, không xét điều kiện lọc. | Dùng σ trước π khi muốn lọc. |
| “`SELECT city` luôn bằng `π_city`.” | SQL mặc định giữ trùng. | Dùng `SELECT DISTINCT city` khi cần ngữ nghĩa tập hợp. |
| “`DISTINCT city, age` bảo đảm mỗi thành phố một hàng.” | `DISTINCT` xét cặp `(city, age)`. | Xác định tổ hợp cột cần duy nhất; cân nhắc nhóm/tổng hợp nếu muốn một hàng mỗi thành phố. |
| “Chiếu bỏ `age` rồi vẫn lọc `age >= 21` được.” | Vị từ không còn cột cần đọc. | Chọn trước, hoặc giữ `age` cho đến khi lọc xong. |
| “Có chỉ mục thì mọi `WHERE` đều chạy qua chỉ mục.” | Bộ tối ưu xét chi phí, thống kê và quy mô dữ liệu. | Xem kế hoạch thực thi, chỉ mục và tính chọn lọc. |
| “`WHERE city <> 'Hà Nội'` bao gồm `NULL`.” | So sánh với `NULL` cho `UNKNOWN`. | Nếu cần giá trị thiếu, thêm `OR city IS NULL`. |
| “Không có `ORDER BY` thì hàng giữ nguyên thứ tự nhập.” | Quan hệ và SQL không bảo đảm thứ tự mặc định. | Dùng `ORDER BY` theo thuộc tính/cột phân biệt phù hợp. |
| “`DISTINCT` sửa được lỗi dữ liệu trùng trong bảng.” | Chỉ sửa **kết quả truy vấn** hiện tại. | Thiết kế khóa/ràng buộc và xử lý nguyên nhân dữ liệu trùng. |
| “Một phép chiếu không bao giờ đổi số hàng.” | Bỏ thuộc tính có thể khiến bộ trùng rồi bị loại trong đại số tập hợp. | Tính số **bộ khác nhau** trên tập thuộc tính được chiếu. |
| “Đẩy mọi điều kiện qua mọi phép `JOIN` đều an toàn.” | Với outer join và `NULL`, biến đổi có thể đổi kết quả. | Chứng minh tương đương theo loại join và vị từ trước khi viết lại. |
| “Chọn/chiếu luôn phải chạy theo thứ tự câu SQL viết ra.” | Bộ tối ưu có thể dùng kế hoạch tương đương khác. | Phân biệt ngữ nghĩa truy vấn và thứ tự thực thi vật lý. |

## 22. Quy trình chuyển yêu cầu sang biểu thức đại số và SQL

Có thể áp dụng quy trình bảy bước:

1. **Xác định quan hệ nguồn:** ví dụ `Students`.
2. **Viết câu hỏi bằng ngôn ngữ nghiệp vụ:** “thành phố của học viên từ 21 tuổi”.
3. **Tìm vị từ chọn:** `age >= 21`.
4. **Tìm tập thuộc tính cần xuất:** chỉ `city`.
5. **Dựng đại số từ trong ra ngoài:** `π_city(σ_age≥21(Students))`.
6. **Chuyển sang SQL, xác định yêu cầu về trùng:** `SELECT DISTINCT city FROM students WHERE age >= 21`.
7. **Kiểm thử trên dữ liệu nhỏ:** xác minh hàng được lọc đúng, tập cột đúng, số bộ và ý nghĩa `NULL`/trùng đúng.

Ví dụ:

```text
Yêu cầu:
  "Những thành phố có học viên đang hoạt động và từ 21 tuổi?"

Quan hệ:
  Students

Vị từ:
  is_active = true ∧ age ≥ 21

Thuộc tính kết quả:
  city

Đại số:
  π_{city}(σ_{is_active = true ∧ age ≥ 21}(Students))
```

SQL:

```sql
SELECT DISTINCT city
FROM students
WHERE is_active = TRUE
  AND age >= 21;
```

Với dữ liệu mẫu, bộ trung gian gồm Bình (Đà Nẵng), Dung (Huế), Hà (Hà Nội); kết quả là **ba thành phố: Đà Nẵng, Huế, Hà Nội**.

### Bảng kiểm khi tự đánh giá

- [ ] Vị từ σ có sử dụng **chỉ những thuộc tính tồn tại** ở thời điểm lọc.
- [ ] π giữ **đủ thuộc tính** để trả lời đúng câu hỏi.
- [ ] Đã xác định đầu ra là **tập giá trị khác nhau** hay **danh sách từng bản ghi/lượt**.
- [ ] Nếu có ID, quyết định rõ có cần giữ ID để phân biệt thực thể không.
- [ ] Trong SQL, đã dùng `DISTINCT` nếu phải loại bộ trùng theo tập hợp.
- [ ] Đã xét `NULL`, collation và ngữ nghĩa so sánh của DBMS khi cần.
- [ ] Không dựa vào thứ tự ngầm; thêm `ORDER BY` nếu người dùng cần thứ tự.
- [ ] Nếu có `JOIN`, đã kiểm tra bội số và nguyên nhân các hàng lặp.
- [ ] Nếu tối ưu, chỉ đổi thứ tự phép toán khi **có căn cứ tương đương**.

## 23. Bài tập tự kiểm tra

Dùng bảng `Students` gồm sáu học viên ở mục 2. Trong câu trả lời, coi phép chiếu π theo **ngữ nghĩa tập hợp**.

### Bài 1 — Phép chọn đơn

Hãy tính:

```text
σ_{city = 'Huế'}(Students)
```

**Đáp án:** Có **2 bộ**, học viên **Dung (4)** và **Lan (6)**, giữ đủ năm thuộc tính.

### Bài 2 — Phép chiếu một thuộc tính

Hãy tính:

```text
π_{age}(Students)
```

**Đáp án:** Tập `{20, 22, 25}`, có **3 bộ** dù bảng nguồn có 6 hàng.

### Bài 3 — Phép chiếu hai thuộc tính

Hãy tính số bộ của:

```text
π_{city, is_active}(Students)
```

**Đáp án:** **5 bộ**. Hai học viên An và Hà có cùng cặp `(Hà Nội, true)`; cặp này chỉ xuất hiện một lần sau chiếu.

### Bài 4 — Chọn và chiếu

Viết đại số và SQL để lấy tên học viên đang hoạt động ở Hà Nội.

**Đáp án:**

```text
π_{full_name}(σ_{is_active = true ∧ city = 'Hà Nội'}(Students))
```

```sql
SELECT DISTINCT full_name
FROM students
WHERE is_active = TRUE
  AND city = 'Hà Nội';
```

Kết quả: **An** và **Hà**.

### Bài 5 — Đếm hàng của phép chọn

```text
σ_{age ≥ 21}(Students)
```

Có bao nhiêu bộ và gồm những ai?

**Đáp án:** **3 bộ**: Bình, Dung và Hà.

### Bài 6 — Thứ tự phép toán

Biểu thức sau có hợp lệ không?

```text
σ_{age > 20}(π_{full_name}(Students))
```

**Đáp án:** **Không**. `π_full_name` đã loại thuộc tính `age`, nên phép chọn ngoài không thể kiểm tra `age > 20`.

### Bài 7 — Hai truy vấn SQL khác nhau thế nào?

```sql
SELECT city FROM students;
SELECT DISTINCT city FROM students;
```

**Đáp án:** Câu đầu có **6 hàng**, gồm giá trị thành phố lặp. Câu sau có **3 hàng** tương ứng ba thành phố khác nhau theo ngữ nghĩa tập hợp.

### Bài 8 — Thử biến đổi tương đương

Hai biểu thức sau có tương đương trên dữ liệu quan hệ thông thường không?

```text
σ_{city = 'Hà Nội' ∧ age ≥ 21}(Students)

σ_{city = 'Hà Nội'}(σ_{age ≥ 21}(Students))
```

**Đáp án:** **Có.** Tách điều kiện `AND` thành hai phép chọn liên tiếp không đổi tập kết quả. Cả hai trả một học viên: **Hà (5)**.

### Bài 9 — Ngữ nghĩa của `DISTINCT` trên nhiều cột

Câu SQL này có trả đúng ba hàng không?

```sql
SELECT DISTINCT city, age
FROM students;
```

**Đáp án:** **Không.** Các cặp khác nhau là:

```text
(Hà Nội, 20)
(Đà Nẵng, 22)
(Huế, 25)
(Hà Nội, 22)
(Huế, 20)
```

Có **5 hàng**, vì `DISTINCT` xét cả cặp `(city, age)`.

### Bài 10 — Giá trị thiếu

Một bảng có ba giá trị `city`: `'Hà Nội'`, `NULL`, `'Huế'`. `WHERE city <> 'Hà Nội'` giữ những hàng nào?

**Đáp án:** Chỉ hàng `'Huế'`. `NULL <> 'Hà Nội'` cho `UNKNOWN`, nên hàng `NULL` không được giữ.

### Bài 11 — Tìm học viên có ít nhất một đăng ký

Với bảng `enrollments` ở mục 16, `SELECT DISTINCT s.student_id, s.full_name` sau `JOIN` và `WHERE s.city = 'Hà Nội'` trả ai?

**Đáp án:** **An (1)** và **Hà (5)**. An có hai lượt đăng ký nhưng vẫn chỉ một bộ kết quả khi chiếu theo cặp ID–tên và loại trùng.

### Bài 12 — Tính chọn lọc

Trong sáu hàng mẫu, chọn `is_active = TRUE` giữ bao nhiêu hàng? Chọn `city = 'Hà Nội'` giữ bao nhiêu?

**Đáp án:** Lần lượt là **4/6** và **3/6**. Đây là tỉ lệ trên bộ dữ liệu ví dụ, không đủ để dự đoán chắc chắn kế hoạch dùng chỉ mục của DBMS trên dữ liệu thật.

### Bài 13 — Xác định phép toán

Yêu cầu “trả về **số học viên mỗi thành phố**” có thể hoàn thành chỉ bằng σ và π cổ điển không?

**Đáp án:** **Không.** Cần phép **nhóm/tổng hợp**, ví dụ SQL `SELECT city, COUNT(*) FROM students GROUP BY city`. π chỉ xác định các bộ thuộc tính, không tự tính số lượng của từng nhóm.

### Bài 14 — Giữ đúng định danh

Hệ thống có hai học viên cùng tên `An` nhưng `student_id` khác nhau. Nếu phải **liệt kê từng học viên**, nên dùng `π_full_name` hay `π_student_id,full_name`?

**Đáp án:** Thường chọn **`π_student_id,full_name`**. Chỉ giữ tên có thể gộp hai thực thể khác nhau thành một bộ theo ngữ nghĩa tập hợp.

---

**Ghi nhớ:** **Phép chọn σ** giữ những **bộ thỏa điều kiện** mà không đổi lược đồ; **phép chiếu π** giữ các **thuộc tính được yêu cầu** và, theo đại số quan hệ tập hợp, loại các bộ trùng sau khi chiếu. Trong SQL, `WHERE` gần tương ứng với σ, còn `SELECT DISTINCT` gần tương ứng với π cổ điển; `SELECT` mặc định thường giữ trùng. Khi kết hợp hai phép toán, hãy **giữ những cột cần cho điều kiện cho đến khi lọc xong**, phân biệt dữ liệu trùng sau `JOIN` với lỗi dữ liệu nguồn, và lưu ý `NULL` cùng thứ tự hiển thị là những khác biệt quan trọng giữa mô hình toán học và SQL thực tế.
