# Tích Descartes và nguy cơ tăng số lượng tổ hợp

Giả sử một nền tảng học tập có **4 học viên** và **3 buổi học chuyên đề**. Nếu đặt mỗi học viên cạnh từng buổi học, ta tạo được **4 × 3 = 12 cặp**. Nhưng nếu hệ thống chỉ ghi nhận **4 lượt đăng ký**, thì tám cặp còn lại không phải sự kiện đăng ký thật. Một câu truy vấn ghép bảng không đúng điều kiện có thể khiến báo cáo ghi nhầm rằng học viên đã tham dự những buổi họ chưa từng đăng ký.

Trong **đại số quan hệ**, phép tạo tất cả các tổ hợp từ hai quan hệ được gọi là **tích Descartes** (*Cartesian product*), ký hiệu **`×`**. SQL diễn đạt phép này rõ ràng bằng `CROSS JOIN`. Đây là một toán tử hợp lệ và đôi khi rất hữu ích, nhưng khi số bản ghi tăng, số cặp được tạo có thể bùng nổ; khi sử dụng sai, nó còn gây **sai nghĩa dữ liệu**.

Bài học thuộc chương **Đại số quan hệ** trong mô-đun **DATABASE_FUNDAMENTALS**. Nội dung kết nối kiến thức về bảng, khóa, ràng buộc tham chiếu, SQL cơ bản, chỉ mục, tối ưu truy vấn và vận hành cơ sở dữ liệu. Ví dụ thực hành dùng PostgreSQL; nguyên lý nhân số bộ áp dụng rộng rãi cho các hệ quan hệ, còn kế hoạch thực thi cụ thể tùy DBMS và dữ liệu.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, người học có thể:

1. Phát biểu định nghĩa `R × S` và tính số bộ tạo ra từ hai hoặc nhiều quan hệ.
2. Phân biệt **tổ hợp có thể tạo** với **mối quan hệ nghiệp vụ có thật**.
3. Viết và đọc `CROSS JOIN`, kiểu liệt kê nhiều bảng trong `FROM` và `INNER JOIN ... ON ...`.
4. Nhận ra lỗi **thiếu điều kiện nối**, lỗi nối thiếu khóa ghép và hậu quả đối với số hàng, kết quả thống kê.
5. Đánh giá nguy cơ tăng tổ hợp, chi phí truyền dữ liệu, xử lý và lưu trữ trung gian; không nhầm kết quả logic với kế hoạch vật lý.
6. Biết khi nào tích Descartes là dụng ý hợp lệ, chẳng hạn tạo lưới lịch, cấu hình thử nghiệm hoặc tìm cặp **chưa** liên kết.
7. Dùng SQL, `COUNT(*)`, `NOT EXISTS` và `EXPLAIN` để kiểm tra tính đúng và phạm vi truy vấn trước khi chạy trên dữ liệu lớn.

## 2. Định nghĩa của tích Descartes trong đại số quan hệ

Cho hai quan hệ:

- `R(A, B)` chứa `m` bộ.
- `S(C, D)` chứa `n` bộ.

**Tích Descartes** `R × S` là quan hệ chứa mọi bộ tạo bởi việc ghép **một bộ từ R** với **một bộ từ S**. Một hàng R sẽ được kết hợp với **mọi hàng** S, không yêu cầu hai hàng có khóa hay điều kiện tương thích nào.

Khi tên thuộc tính hai quan hệ được phân biệt rõ ràng (đổi tên nếu trùng), lược đồ kết quả là sự kết hợp các thuộc tính của R và S:

```text
R(A, B) × S(C, D)  →  T(A, B, C, D)
```

Nếu R có ba bộ `r1, r2, r3` và S có hai bộ `s1, s2`, kết quả gồm sáu bộ:

| Bộ từ R | Bộ từ S | Bộ kết hợp |
|---|---|---|
| r1 | s1 | (r1, s1) |
| r1 | s2 | (r1, s2) |
| r2 | s1 | (r2, s1) |
| r2 | s2 | (r2, s2) |
| r3 | s1 | (r3, s1) |
| r3 | s2 | (r3, s2) |

### 2.1. Công thức số bộ

Nếu `|R| = m` và `|S| = n`:

```text
|R × S| = |R| × |S| = m × n
```

Ví dụ `|R|=4` và `|S|=3` thì `|R × S|=12`. Với ba quan hệ:

```text
|R × S × T| = |R| × |S| × |T|
```

Tổng quát, với `k` quan hệ có số bộ lần lượt là `n₁, n₂, …, nₖ`, tích Descartes chứa `n₁ × n₂ × … × nₖ` tổ hợp. Nếu mỗi quan hệ đều có `n` bộ, con số là `nᵏ`: tăng rất nhanh khi thêm chiều.

**Trường hợp biên:**

- Nếu một đầu vào rỗng (có **0 bộ**), tích Descartes cũng **rỗng**.
- Nếu một đầu vào chỉ có **1 bộ**, đầu kia được ghép đúng một lần với bộ đó.
- Phép tích không sắp xếp bộ; dù ví dụ viết theo thứ tự, **đại số quan hệ không bảo đảm thứ tự kết quả**.
- Tích Descartes không tự loại những tổ hợp “vô nghĩa” trong nghiệp vụ: phép toán chỉ biết cách ghép bộ.

### 2.2. Cần phân biệt tên thuộc tính

Nếu hai quan hệ đều có `id` hoặc `status`, kết quả phải phân biệt được thuộc tính phía trái/phải. Trong đại số, dùng **đổi tên** `ρ`; trong SQL, dùng bí danh bảng và tên cột có phạm vi:

```sql
SELECT s.student_id, w.workshop_id
FROM training_cartesian.students AS s
CROSS JOIN training_cartesian.workshops AS w;
```

Tên có tiền tố `s.` và `w.` cho biết cột thuộc bảng nào. Chỉ vì hai bảng có cột cùng tên **không** có nghĩa `CROSS JOIN` tự dùng tên đó làm điều kiện nối.

## 3. Ví dụ xuyên suốt: học viên, buổi học và lượt đăng ký

Ta xét ba quan hệ trong hệ thống đào tạo.

**Students**

| student_id | student_name | city |
|---:|---|---|
| 1 | An | Hà Nội |
| 2 | Bình | TP. Hồ Chí Minh |
| 3 | Chi | Hà Nội |
| 4 | Dũng | Đà Nẵng |

**Workshops**

| workshop_id | workshop_title |
|---|---|
| W01 | SQL nhập môn |
| W02 | Chỉ mục |
| W03 | Giám sát DB |

**Registrations**

| student_id | workshop_id |
|---:|---|
| 1 | W01 |
| 1 | W02 |
| 2 | W01 |
| 3 | W03 |

Như vậy, An đăng ký W01 và W02; Bình đăng ký W01; Chi đăng ký W03; Dũng chưa có lượt đăng ký.

### 3.1. Mọi cặp có thể có: 4 × 3 = 12

`Students × Workshops` tạo đủ 12 tổ hợp:

| Học viên | W01: SQL nhập môn | W02: Chỉ mục | W03: Giám sát DB |
|---|---|---|---|
| An | **Đã đăng ký** | **Đã đăng ký** | Chưa đăng ký |
| Bình | **Đã đăng ký** | Chưa đăng ký | Chưa đăng ký |
| Chi | Chưa đăng ký | Chưa đăng ký | **Đã đăng ký** |
| Dũng | Chưa đăng ký | Chưa đăng ký | Chưa đăng ký |

Chữ “Đã đăng ký” xuất phát từ **bảng Registrations**; phép tích Descartes tự nó **không phân biệt** các ô được đánh dấu với các ô còn lại. Nếu lấy toàn bộ 12 cặp làm “số lượt đăng ký”, kết quả sai gấp **3 lần** so với 4 lượt thực tế.

### 3.2. Hai kiểu câu hỏi khác nhau

| Câu hỏi | Nguồn dữ liệu cần dùng | Kết quả |
|---|---|---|
| **Có thể tạo bao nhiêu cặp học viên–buổi học?** | `Students × Workshops` | 12 |
| **Có bao nhiêu lượt đăng ký thật?** | `Registrations` | 4 |
| **An đã đăng ký buổi nào?** | `Registrations` nối `Workshops` và lọc An | W01, W02 |
| **Cặp nào chưa đăng ký?** | Tích Descartes **trừ** các cặp thuộc Registrations | 8 |
| **Mỗi học viên có thể nhận lịch gợi ý cho mọi buổi?** | Tích Descartes, rồi áp dụng điều kiện hợp lệ khác | Tối đa 12 cặp ban đầu |

Chỉ dùng đúng phép toán khi đã xác định **ý nghĩa của một hàng trong kết quả**.

## 4. Tạo dữ liệu thực hành bằng PostgreSQL

Để chạy các câu SQL trong bài, sử dụng database thử nghiệm nơi bạn có quyền tạo schema. Tên riêng `training_cartesian` tránh nhầm với bảng sản xuất; giả định schema chưa có sẵn.

### 4.1. Bảng, khóa chính và khóa ngoại

```sql
CREATE SCHEMA training_cartesian;

CREATE TABLE training_cartesian.students (
    student_id BIGINT PRIMARY KEY,
    student_name TEXT NOT NULL,
    city TEXT NOT NULL
);

CREATE TABLE training_cartesian.workshops (
    workshop_id TEXT PRIMARY KEY,
    workshop_title TEXT NOT NULL
);

CREATE TABLE training_cartesian.registrations (
    student_id BIGINT NOT NULL
        REFERENCES training_cartesian.students(student_id),
    workshop_id TEXT NOT NULL
        REFERENCES training_cartesian.workshops(workshop_id),
    PRIMARY KEY (student_id, workshop_id)
);
```

Khóa chính ghép của `registrations` bảo đảm mỗi học viên có nhiều nhất một lượt đăng ký cho **cùng một workshop** trong mô hình ví dụ. FK bảo đảm học viên và buổi học có thật. Các ràng buộc này **không làm cho CROSS JOIN trở thành JOIN theo khóa**; truy vấn vẫn phải thể hiện đúng điều kiện liên kết.

### 4.2. Thêm dữ liệu

```sql
INSERT INTO training_cartesian.students
    (student_id, student_name, city)
VALUES
    (1, 'An', 'Hà Nội'),
    (2, 'Bình', 'TP. Hồ Chí Minh'),
    (3, 'Chi', 'Hà Nội'),
    (4, 'Dũng', 'Đà Nẵng');

INSERT INTO training_cartesian.workshops
    (workshop_id, workshop_title)
VALUES
    ('W01', 'SQL nhập môn'),
    ('W02', 'Chỉ mục'),
    ('W03', 'Giám sát DB');

INSERT INTO training_cartesian.registrations
    (student_id, workshop_id)
VALUES
    (1, 'W01'),
    (1, 'W02'),
    (2, 'W01'),
    (3, 'W03');
```

Các ví dụ tiếp theo giả định dữ liệu chưa bị thay đổi và các `INSERT` trên đều thành công.

## 5. Viết phép tích Descartes trong SQL

### 5.1. Dạng tường minh: CROSS JOIN

```sql
SELECT
    s.student_id,
    s.student_name,
    w.workshop_id,
    w.workshop_title
FROM training_cartesian.students AS s
CROSS JOIN training_cartesian.workshops AS w
ORDER BY s.student_id, w.workshop_id;
```

Câu lệnh sẽ xuất **12 hàng**, gồm tất cả các cặp học viên–buổi học. Việc `ORDER BY` giúp kiểm tra kết quả dễ dàng; bản thân phép tích không có thứ tự hàng.

Kết quả rút gọn:

| student_id | student_name | workshop_id |
|---:|---|---|
| 1 | An | W01 |
| 1 | An | W02 |
| 1 | An | W03 |
| 2 | Bình | W01 |
| 2 | Bình | W02 |
| 2 | Bình | W03 |
| 3 | Chi | W01 |
| 3 | Chi | W02 |
| 3 | Chi | W03 |
| 4 | Dũng | W01 |
| 4 | Dũng | W02 |
| 4 | Dũng | W03 |

Tổng số hàng có thể xác nhận bằng:

```sql
SELECT COUNT(*) AS combination_count
FROM training_cartesian.students AS s
CROSS JOIN training_cartesian.workshops AS w;
-- Kết quả: 12
```

### 5.2. Dạng liệt kê nhiều bảng trong FROM

Trong PostgreSQL và nhiều hệ SQL, cú pháp dùng dấu phẩy sau cũng tạo tích Descartes nếu không có điều kiện liên hệ:

```sql
SELECT s.student_id, w.workshop_id
FROM training_cartesian.students AS s,
     training_cartesian.workshops AS w;
```

Nó tương đương về tập cặp với câu `CROSS JOIN` phía trên. Tuy nhiên, cách viết dấu phẩy dễ **bỏ quên điều kiện nối** khi truy vấn ngày càng có nhiều bảng. Ưu tiên dùng `JOIN ... ON ...` cho liên kết có ý nghĩa và `CROSS JOIN` khi muốn sinh mọi tổ hợp.

### 5.3. INNER JOIN với điều kiện luôn đúng

Trong PostgreSQL, cách viết sau cũng không hạn chế cặp nào:

```sql
SELECT s.student_id, w.workshop_id
FROM training_cartesian.students AS s
INNER JOIN training_cartesian.workshops AS w
    ON TRUE;
```

Vì `TRUE` đúng với mọi cặp, kết quả cũng là 12 tổ hợp. Do đó, **có từ khóa JOIN không đồng nghĩa truy vấn có điều kiện liên hệ thực sự**.

## 6. Phân biệt CROSS JOIN với JOIN theo quan hệ nghiệp vụ

Để liệt kê **lượt đăng ký đã xảy ra**, phải dựa vào `Registrations` thay vì coi mọi cặp học viên–buổi học đều là đăng ký.

### 6.1. JOIN theo khóa đúng

```sql
SELECT
    s.student_id,
    s.student_name,
    w.workshop_id,
    w.workshop_title
FROM training_cartesian.registrations AS r
JOIN training_cartesian.students AS s
    ON s.student_id = r.student_id
JOIN training_cartesian.workshops AS w
    ON w.workshop_id = r.workshop_id
ORDER BY s.student_id, w.workshop_id;
```

Kết quả **4 hàng**:

| student_id | student_name | workshop_id |
|---:|---|---|
| 1 | An | W01 |
| 1 | An | W02 |
| 2 | Bình | W01 |
| 3 | Chi | W03 |

Về đại số quan hệ, phép nối theo điều kiện `θ` có thể được định nghĩa từ tích Descartes và phép chọn:

```text
R ⋈_θ S = σ_θ(R × S)
```

Phương trình mô tả **ngữ nghĩa logic**: tạo các cặp rồi giữ những cặp thỏa điều kiện. DBMS **không nhất thiết thực hiện vật lý** theo đúng hai bước đó; nó có thể dùng hash join, merge join, nested-loop join hoặc một kế hoạch tối ưu khác.

### 6.2. Quên điều kiện với bảng thứ ba

Xét truy vấn sai khi ghép `Students` đúng với `Registrations` nhưng lại ghép **mọi workshop** với mỗi đăng ký:

```sql
-- SAI nếu mục tiêu là danh sách đăng ký thực.
SELECT
    s.student_name,
    r.workshop_id AS registered_workshop,
    w.workshop_id AS displayed_workshop
FROM training_cartesian.students AS s
JOIN training_cartesian.registrations AS r
    ON r.student_id = s.student_id
CROSS JOIN training_cartesian.workshops AS w
ORDER BY s.student_id, r.workshop_id, w.workshop_id;
```

Sau JOIN đầu tiên có **4 hàng đăng ký**. CROSS JOIN với ba workshop tiếp theo cho **4 × 3 = 12 hàng**, mặc dù chỉ có 4 đăng ký thật. Ví dụ, một hàng có thể chứa:

```text
student_name = An
registered_workshop = W01
displayed_workshop = W03
```

An đăng ký W01, nhưng điều đó **không nói rằng An đăng ký W03**. Nếu chỉ chọn cột `student_name, displayed_workshop`, báo cáo có thể biến tổ hợp giả thành một thông tin tưởng như hợp lệ. Đây là lỗi **sai ngữ nghĩa**, không chỉ là lỗi hiệu năng.

Sửa bằng điều kiện:

```sql
JOIN training_cartesian.workshops AS w
    ON w.workshop_id = r.workshop_id
```

Đoạn trên là **phần JOIN để thay thế**, không phải câu truy vấn độc lập. Điều kiện bám vào **khóa liên kết nghiệp vụ** giữa hai bảng, thay vì chỉ lựa chọn một cặp có tên cột giống nhau.

### 6.3. Lọc hai bảng chưa chắc tạo được quan hệ thật

Giả sử chỉ lọc học viên ở Hà Nội và buổi W01:

```sql
SELECT s.student_name, w.workshop_title
FROM training_cartesian.students AS s
CROSS JOIN training_cartesian.workshops AS w
WHERE s.city = 'Hà Nội'
  AND w.workshop_id = 'W01';
```

Kết quả có **2 cặp**: An–W01 và Chi–W01. Nhưng chỉ **An** thực sự đăng ký W01. Phép lọc làm giảm số tổ hợp xuống `2 × 1 = 2`, **không tự chứng minh** từng cặp thuộc `Registrations`.

Để bảo đảm mối quan hệ, cần thêm điều kiện tồn tại lượt đăng ký:

```sql
SELECT s.student_name, w.workshop_title
FROM training_cartesian.students AS s
CROSS JOIN training_cartesian.workshops AS w
WHERE s.city = 'Hà Nội'
  AND w.workshop_id = 'W01'
  AND EXISTS (
      SELECT 1
      FROM training_cartesian.registrations AS r
      WHERE r.student_id = s.student_id
        AND r.workshop_id = w.workshop_id
  );
```

Kết quả là **An–SQL nhập môn**. Tuy nhiên, nếu mục tiêu chỉ là lượt đăng ký, truy vấn JOIN trực tiếp từ `Registrations` thường rõ nghĩa hơn.

## 7. Bùng nổ số hàng khi tăng quy mô

Công thức `m × n` tưởng đơn giản nhưng nhanh chóng tạo lượng dữ liệu rất lớn.

| Số hàng bảng R | Số hàng bảng S | Số tổ hợp `R × S` |
|---:|---:|---:|
| 10 | 20 | 200 |
| 100 | 100 | 10.000 |
| 1.000 | 1.000 | 1.000.000 |
| 5.000 | 5.000 | 25.000.000 |
| 10.000 | 10.000 | 100.000.000 |
| 100.000 | 100.000 | **10.000.000.000** |
| 1.000.000 | 1.000.000 | **1.000.000.000.000** |

Số hàng tăng theo **tích**, không phải tổng. Hai bảng mỗi bảng 100.000 hàng có thể tạo **10 tỷ tổ hợp**, vượt xa số lượng một báo cáo thông thường có thể truyền hoặc xử lý hợp lý.

### 7.1. Ba bảng trở lên

Nếu một truy vấn kết hợp tất cả:

```text
1.000 khách × 1.000 sản phẩm × 1.000 địa điểm
= 1.000.000.000 tổ hợp (1 tỷ)
```

Mỗi bảng mới được ghép tự do có thể nhân thêm bội số rất lớn:

```mermaid
flowchart LR
    A["Customers: 1.000"] --> B["× Products: 1.000"]
    B --> C["1.000.000 cặp"]
    C --> D["× Locations: 1.000"]
    D --> E["1.000.000.000 tổ hợp"]
```

Nếu dùng mỗi tổ hợp làm một “giao dịch bán hàng”, kết quả không chỉ lớn mà hoàn toàn **bịa ra giao dịch không tồn tại**. Để biết giao dịch thật, phải dựa trên bảng lưu sự kiện và các khóa liên kết tương ứng.

### 7.2. Ước lượng chi phí dữ liệu

Giả sử **mỗi hàng kết quả** của một truy vấn có kích thước truyền/tạm lưu trung bình khoảng **100 byte**. Với 10 tỷ hàng, tổng dữ liệu tính thô là:

```text
10.000.000.000 hàng × 100 byte/hàng
= 1.000.000.000.000 byte ≈ 1 TB (hệ thập phân)
```

Đây chỉ là **ước lượng kích thước kết quả** với giả định 100 byte/hàng, **không phải** khẳng định DBMS nhất thiết cấp phát 1 TB RAM: bộ máy có thể xử lý dòng, dùng đĩa tạm, tối ưu, hoặc dừng theo cấu trúc truy vấn. Dù vậy, truyền lượng kết quả ấy tới ứng dụng vẫn có thể rất tốn băng thông và thời gian.

### 7.3. Bùng nổ không luôn bắt nguồn từ CROSS JOIN viết tường minh

Kết quả lớn cũng có thể xuất hiện khi:

- Cú pháp `FROM A, B` thiếu điều kiện liên hệ.
- Viết `JOIN ... ON TRUE` mà không có mục đích tạo mọi cặp.
- Nối theo cột **không duy nhất** dẫn tới quan hệ nhiều–nhiều có số kết quả lớn.
- Nối theo **một phần của khóa ghép**, khiến các bản ghi khác tenant/kỳ/trạng thái ghép lẫn nhau.
- Dùng nhiều phép JOIN liên tiếp nhưng **một bảng thiếu khóa nối**.
- Dùng điều kiện nối quá rộng, ví dụ dựa vào tên hiển thị thay vì định danh ổn định.

Không phải mọi quan hệ nhiều–nhiều đều sai: có những nghiệp vụ cần tạo nhiều bộ kết quả hợp lệ. Điều cần kiểm tra là **tính đúng của điều kiện** và **độ lớn dự kiến của kết quả**.

## 8. Lỗi nối thiếu thành phần của khóa ghép

Trong ứng dụng nhiều tenant, giả sử bảng `orders` và `order_items` đều dùng khóa gồm `tenant_id` và `order_id`. Hai tenant khác nhau có thể cùng sử dụng `order_id = 10`.

| tenant_id | order_id | Ghi chú |
|---:|---:|---|
| 1 | 10 | Đơn của tenant 1 |
| 2 | 10 | Đơn của tenant 2 |

Nếu nối chỉ theo `order_id`:

```sql
-- SAI trong mô hình có định danh đơn trong phạm vi từng tenant:
SELECT o.tenant_id, o.order_id, i.product_id
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id;
```

Một đơn của tenant 1 có thể ghép nhầm dòng sản phẩm của tenant 2. Khi đó chưa hẳn là tích Descartes **toàn bảng**, nhưng trong mỗi nhóm cùng `order_id`, truy vấn tạo **tổ hợp chéo không hợp lệ**.

Điều kiện đúng phải dùng **đủ định danh ghép**:

```sql
SELECT o.tenant_id, o.order_id, i.product_id
FROM orders AS o
JOIN order_items AS i
  ON i.tenant_id = o.tenant_id
 AND i.order_id = o.order_id;
```

Hai đoạn trên minh họa cấu trúc JOIN và **không thuộc bộ bảng training_cartesian đã tạo**. Chúng chỉ có thể chạy khi các bảng `orders` và `order_items` thực tế tồn tại với các cột tương ứng.

**Bài học:** Tránh suy rằng “đã có ON” tức là JOIN đúng. Phải kiểm tra điều kiện JOIN có dùng **đầy đủ khóa và phạm vi định danh** không.

## 9. Phân biệt ngữ nghĩa tập hợp và ngữ nghĩa SQL

Trong đại số quan hệ cổ điển, quan hệ là **tập các bộ không trùng**; trong SQL, truy vấn có thể trả các hàng trùng theo **bag/multiset semantics**.

### 9.1. Tính số hàng

Với một bảng SQL có `m` hàng và bảng khác có `n` hàng (kể cả những hàng giống hệt nhau), `CROSS JOIN` không có `WHERE` tạo **m × n hàng kết quả theo số lần xuất hiện**. Nếu các thuộc tính khóa được giữ lại, mỗi cặp bản ghi được phân biệt; nếu bỏ khóa khỏi danh sách cột, nhiều hàng kết quả có thể trông giống nhau.

Ví dụ:

```sql
SELECT s.city, w.workshop_id
FROM training_cartesian.students AS s
CROSS JOIN training_cartesian.workshops AS w;
```

Do An và Chi đều ở Hà Nội, bộ `('Hà Nội', 'W01')` xuất hiện **hai lần** trong kết quả SQL mặc định. Nếu thêm `DISTINCT`, tổng kết quả có **9 cặp (thành phố, workshop)** thay vì 12 cặp (học viên, workshop) — nhưng **không có cặp nào được kiểm chứng là lượt đăng ký**.

### 9.2. DISTINCT không phải cách sửa điều kiện JOIN sai

`SELECT DISTINCT` có thể làm giảm số hàng bằng cách loại bỏ các **bộ giống hệt nhau sau chiếu**, nhưng:

- Nó không bổ sung điều kiện liên kết nghiệp vụ còn thiếu.
- Nó có thể che dấu lỗi khi một báo cáo chỉ quan sát số hàng, không quan sát định danh gốc.
- Nó có thể loại các sự kiện khác nhau mà vô tình cùng giá trị ở những cột được chọn.
- Nó không nhất thiết tránh việc xử lý khối lượng dữ liệu trung gian lớn.

Đúng đắn phải đến từ **quan hệ và điều kiện JOIN**, không phải một lớp `DISTINCT` “chữa cháy”.

### 9.3. NULL và phép tích

`CROSS JOIN` không cần điều kiện so khớp nên một cột `NULL` ở đầu vào **không tự loại hàng khỏi phép tích**. Khi thêm `WHERE a = b`, các cặp có giá trị `NULL` ở hai phía có thể bị loại theo logic ba giá trị của SQL vì so sánh trả `UNKNOWN`.

Do đó, cần tách bạch: **tạo cặp** bằng CROSS JOIN và **lọc cặp** bằng điều kiện là hai bước logic khác nhau. Các ví dụ trong bài dùng PK và FK `NOT NULL` để tập trung vào bản chất số tổ hợp.

## 10. Điều gì xảy ra trong bộ tối ưu truy vấn?

Biểu thức đại số:

```text
σ_(R.key = S.key)(R × S)
```

về mặt logic tương đương với **inner equijoin**:

```text
R ⋈_(R.key = S.key) S
```

Nhưng DBMS **không buộc phải thực sự tạo toàn bộ R × S rồi mới lọc**. Bộ tối ưu có thể:

- Đẩy điều kiện lọc xuống từng bảng khi có thể;
- Tìm các hàng khớp bằng chỉ mục;
- Chọn hash join hoặc merge join khi phù hợp;
- Chọn nested-loop join khi một phía nhỏ hoặc có đường tra cứu hiệu quả;
- Thay thứ tự các inner join để giảm chi phí trung gian;
- Ước lượng số hàng (*estimated rows*) dựa trên thống kê và các điều kiện.

Tuy nhiên, nếu truy vấn **thật sự yêu cầu trả mọi tổ hợp**, DBMS vẫn phải tạo kết quả logic có số lượng tương ứng để đáp ứng truy vấn. Tối ưu vật lý không thể tự biến 10 tỷ cặp được yêu cầu thành 10 nghìn cặp mà vẫn giữ đúng kết quả.

### 10.1. Quan sát bằng EXPLAIN

Với dữ liệu thử, hai câu sau có ý nghĩa khác nhau:

```sql
-- Cần mọi cặp: 12 hàng logic.
EXPLAIN
SELECT s.student_id, w.workshop_id
FROM training_cartesian.students AS s
CROSS JOIN training_cartesian.workshops AS w;

-- Cần các lượt đăng ký thật: 4 hàng logic.
EXPLAIN
SELECT s.student_id, w.workshop_id
FROM training_cartesian.registrations AS r
JOIN training_cartesian.students AS s
  ON s.student_id = r.student_id
JOIN training_cartesian.workshops AS w
  ON w.workshop_id = r.workshop_id;
```

PostgreSQL trả kế hoạch dự kiến, bao gồm các phép quét, JOIN, ước lượng chi phí và số hàng. **Không suy rằng cách JOIN cụ thể trong kế hoạch là kết quả bắt buộc**: kế hoạch có thể thay đổi theo thống kê, số hàng, chỉ mục và cấu hình.

`EXPLAIN (ANALYZE, BUFFERS)` có thể đo kế hoạch thực tế nhưng **thực thi câu SQL**. Chỉ dùng khi biết truy vấn an toàn và dữ liệu/tải phù hợp; đặc biệt cẩn trọng với câu lệnh có tác dụng ghi dữ liệu.

### 10.2. Giới hạn của LIMIT

`LIMIT 10` thường chỉ giới hạn **số hàng trả về** từ một truy vấn. Đôi khi DBMS có thể dừng sớm trong kế hoạch vật lý, nhưng **không có bảo đảm chung** rằng mọi chi phí bên dưới đều giảm về 10 hàng.

Đặc biệt:

```sql
SELECT COUNT(*)
FROM training_cartesian.students AS s
CROSS JOIN training_cartesian.workshops AS w
LIMIT 10;
```

`COUNT(*)` trả **một hàng tổng hợp** với giá trị 12 trong ví dụ; `LIMIT 10` không biến phép đếm thành “đếm tối đa 10 cặp”. Với `ORDER BY`, `GROUP BY`, tổng hợp hoặc các điều kiện khác, DBMS có thể phải xử lý đáng kể dữ liệu trước khi áp dụng giới hạn trả về.

Vì vậy, **sửa điều kiện JOIN** và thu hẹp miền đầu vào mới là giải pháp gốc khi số tổ hợp tăng ngoài ý muốn.

## 11. Khi nào tích Descartes là lựa chọn đúng?

Không phải cứ `CROSS JOIN` là sai. Nó thích hợp khi bài toán **thực sự yêu cầu mọi tổ hợp**, có phạm vi rõ ràng.

### 11.1. Tạo lưới lịch: ngày × ca làm

```sql
WITH days(day_name) AS (
    VALUES ('Thứ hai'), ('Thứ ba')
),
shifts(shift_name) AS (
    VALUES ('Sáng'), ('Chiều'), ('Tối')
)
SELECT d.day_name, s.shift_name
FROM days AS d
CROSS JOIN shifts AS s
ORDER BY d.day_name, s.shift_name;
```

Hai ngày × ba ca = **sáu ô lịch**, đúng theo yêu cầu tạo lưới trước khi gán nhân viên. Nếu bổ sung 100 địa điểm, kết quả sẽ thành 600 tổ hợp, vì vậy vẫn cần giới hạn phạm vi và lọc những tổ hợp không khả thi ở bước tiếp theo.

### 11.2. Kết hợp tùy chọn sản phẩm

Giả sử một sản phẩm có 4 kích cỡ và 5 màu, ta có thể tạo **20 tổ hợp** để kiểm tra danh sách biến thể **tiềm năng**. Nhưng nếu hãng chỉ sản xuất 12 biến thể, không thể dùng 20 tổ hợp để khẳng định có 20 mã hàng tồn kho. Cần lưu một bảng các **biến thể được chấp thuận** hoặc áp dụng quy tắc loại trừ hợp lệ.

### 11.3. Tạo cặp chưa có quan hệ

Từ mọi cặp học viên–buổi học, loại những cặp **đã đăng ký**. Đây là cách dùng tích Descartes có chủ đích để tìm **khoảng trống**:

```sql
SELECT
    s.student_id,
    s.student_name,
    w.workshop_id
FROM training_cartesian.students AS s
CROSS JOIN training_cartesian.workshops AS w
WHERE NOT EXISTS (
    SELECT 1
    FROM training_cartesian.registrations AS r
    WHERE r.student_id = s.student_id
      AND r.workshop_id = w.workshop_id
)
ORDER BY s.student_id, w.workshop_id;
```

Với dữ liệu mẫu, truy vấn trả **8 cặp chưa đăng ký**. Phải hiểu rằng kết quả nghĩa là **“chưa có lượt đăng ký”**, không phải **“lượt đăng ký mới đã được tạo”**.

Tương tự trong đại số quan hệ:

```text
π_(student_id, workshop_id)(Students × Workshops)
− Registrations
```

Hai vế phép hiệu phải có **lược đồ tương thích**. Công thức hợp lệ ở đây vì `Registrations` chỉ gồm hai thuộc tính `student_id, workshop_id` và mỗi giá trị tham chiếu đều có trong bảng gốc.

### 11.4. Thử nghiệm tổ hợp cấu hình

Trong kiểm thử, có thể kết hợp 3 hệ điều hành × 4 trình duyệt × 2 chế độ để tạo **24 kịch bản khả dĩ**. Tuy nhiên, cần loại các tổ hợp không tương thích và cân nhắc dùng kiểm thử cặp (*pairwise testing*) hoặc phương pháp chọn mẫu khi số chiều quá lớn.

Điểm chung của các ví dụ đúng: **mọi tổ hợp là đầu ra được yêu cầu**, không phải một dữ kiện nghiệp vụ bị suy ra từ hai tập độc lập.

## 12. Quy trình phát hiện và phòng tránh bùng nổ tổ hợp

Trước khi chạy truy vấn có nhiều bảng trên dữ liệu lớn:

1. **Đặt tên cho một hàng kết quả.** Một hàng có nghĩa “một đăng ký thực”, “một tổ hợp lịch tiềm năng” hay “một giao dịch”? Không được trộn các ý nghĩa.
2. **Liệt kê các bảng và khóa.** Tìm PK, FK, khóa ghép và phạm vi tenant/kỳ. Hỏi cột nào thực sự nhận diện quan hệ.
3. **Kiểm tra mọi liên kết.** Mỗi bảng thêm vào truy vấn phải có mục đích. Với `JOIN` cần điều kiện `ON` phù hợp; với `CROSS JOIN` cần lý do tạo tất cả cặp.
4. **Ước lượng số hàng trung gian.** Ví dụ 10.000 × 50.000 = 500 triệu. Nếu chỉ cần 1.000 đăng ký có thật, rõ ràng không nên dùng tích toàn bộ.
5. **Đẩy lọc có nghĩa xuống sớm** trong thiết kế logic: thu hẹp ngày, tenant, trạng thái, nhóm học viên. Bộ tối ưu có thể tự sắp xếp, nhưng xác định phạm vi đúng vẫn rất quan trọng.
6. **Dựa trên bảng lưu sự kiện thực.** Muốn báo cáo các lượt mua, đăng ký hay giao hàng thật, bắt đầu từ bảng sự kiện và JOIN thông tin mô tả qua khóa.
7. **Dùng EXPLAIN và thử trên dữ liệu đại diện.** So số hàng dự kiến với quy tắc nghiệp vụ; chú ý các bước có tăng hàng bất thường.
8. **Quan sát COUNT và tính duy nhất.** Kiểm tra `COUNT(*)`, số khóa khác nhau và cặp mã đầy đủ. Không dùng `DISTINCT` để che lỗi.
9. **Đánh giá chỉ mục và thống kê.** Chỉ mục trên FK/cột lọc có thể hỗ trợ JOIN nhưng không sửa được một điều kiện sai hoặc xóa nhu cầu tạo tất cả tổ hợp.
10. **Giám sát tải và giới hạn truy cập.** Với hệ sản xuất, nên có timeout, giới hạn tài nguyên và quy trình thử nghiệm an toàn, không đổ hàng tỷ kết quả về ứng dụng để kiểm tra thủ công.

### 12.1. Câu hỏi tự kiểm tra một JOIN

Khi nhìn thấy đoạn:

```sql
FROM A
JOIN B ON ...
JOIN C ON ...
```

hãy hỏi: “Nếu xóa điều kiện giữa B và C, số hàng có thể nhân bao nhiêu lần?”, “Có thể một bộ ở B ghép với nhiều bộ C một cách hợp lệ không?”, “Các cột `ON` có phải toàn bộ khóa đúng và cùng phạm vi không?”.

Đặc biệt với **khóa ghép** hoặc dữ liệu nhiều tenant, điều kiện `ON` đúng **một cột** có thể vẫn thiếu những thành phần quan trọng khác.

### 12.2. Đếm để kiểm tra dữ liệu ví dụ

```sql
-- Tích lý thuyết: 12.
SELECT COUNT(*) AS all_possible_pairs
FROM training_cartesian.students AS s
CROSS JOIN training_cartesian.workshops AS w;

-- Lượt đăng ký thật: 4.
SELECT COUNT(*) AS actual_registrations
FROM training_cartesian.registrations;

-- Số học viên tham gia ít nhất một workshop: 3.
SELECT COUNT(DISTINCT student_id) AS registered_students
FROM training_cartesian.registrations;
```

Mỗi số trả lời một **câu hỏi khác nhau**. Đừng lấy kết quả 12 của truy vấn thứ nhất làm số người hoặc số đăng ký thật.

## 13. Những hiểu lầm thường gặp

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “CROSS JOIN là một dạng lỗi SQL.” | Đây là toán tử hợp lệ để sinh mọi cặp, chỉ sai khi không phù hợp yêu cầu. |
| “Có khóa ngoại thì CROSS JOIN tự chỉ ghép các giá trị FK hợp lệ.” | FK là constraint; CROSS JOIN **không sử dụng điều kiện FK**. |
| “Mọi kết quả tích Descartes đều là quan hệ có thật.” | Chúng là **tổ hợp**, chưa phải sự kiện nghiệp vụ. |
| “Hai bảng 1.000 hàng cho 2.000 hàng khi ghép.” | Không điều kiện: `1.000 × 1.000 = 1.000.000` hàng. |
| “JOIN đã có ON nên không thể sinh tổ hợp sai.” | ON có thể luôn đúng, thiếu cột khóa ghép hoặc nối cột không duy nhất. |
| “SELECT DISTINCT sửa được lỗi quên điều kiện JOIN.” | DISTINCT chỉ loại hàng trùng theo cột hiển thị; **không xác minh liên kết**. |
| “LIMIT 10 luôn khiến truy vấn chỉ xử lý 10 cặp.” | Bộ tối ưu có thể dừng sớm ở vài trường hợp; không có bảo đảm khi có tổng hợp, sắp xếp và các bước khác. |
| “DBMS luôn tạo toàn bộ tích vào RAM trước khi lọc.” | Đó là mô tả logic; kế hoạch vật lý có thể tối ưu, xử lý theo dòng hoặc dùng thuật toán JOIN khác. |
| “JOIN ra nhiều hàng là chắc chắn sai.” | Quan hệ 1:N hoặc N:M có thể tạo nhiều hàng **đúng**; phải so với cardinality nghiệp vụ. |
| “Tích Descartes không thể hỗ trợ kiểm tra thiếu quan hệ.” | Lấy tập cặp có thể có **trừ** tập cặp thực tế là cách tìm những cặp còn thiếu. |

## 14. Bài tập vận dụng

### Bài 1. Tính kích thước tổ hợp

Một hệ thống có **2.000 học viên**, **40 workshop** và **5 địa điểm**. Nếu ghép tự do cả ba bảng, có bao nhiêu tổ hợp? Nếu mỗi tổ hợp được biểu diễn thô bằng 80 byte, dữ liệu đầu ra có kích thước ước lượng bao nhiêu byte? Nêu lý do đây chưa chắc là mức RAM PostgreSQL phải cấp phát.

### Bài 2. Phát hiện lỗi JOIN

Cho câu SQL:

```sql
SELECT s.student_name, w.workshop_title
FROM training_cartesian.students AS s
JOIN training_cartesian.registrations AS r
  ON r.student_id = s.student_id
JOIN training_cartesian.workshops AS w
  ON TRUE;
```

Câu SQL trả bao nhiêu hàng theo dữ liệu mẫu? Vì sao không thể dùng nó để kết luận học viên thực sự đăng ký workshop nào? Hãy sửa điều kiện nối cuối.

### Bài 3. Tìm các cặp chưa đăng ký

Với 4 học viên, 3 buổi học và 4 lượt đăng ký, có bao nhiêu **cặp chưa đăng ký**? Viết một câu truy vấn sử dụng `CROSS JOIN` và `NOT EXISTS`. Giải thích tại sao truy vấn không tạo bản ghi mới trong `Registrations`.

### Bài 4. Lọc hai nguồn có đủ không?

Tại sao truy vấn lấy tất cả học viên Hà Nội × workshop W01 cho **2 cặp**, trong khi dữ liệu có **1 lượt đăng ký W01 của học viên ở Hà Nội**? Cần thêm điều kiện nào để kết quả có nghĩa “đã đăng ký”?

### Bài 5. Khóa ghép

Hai bảng đơn hàng và dòng hàng có các cột `tenant_id` và `order_id`. Vì sao chỉ nối theo `order_id` có thể làm sai dữ liệu khi các tenant dùng các dải ID riêng? Viết điều kiện `ON` đúng.

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** Số tổ hợp là `2.000 × 40 × 5 = 400.000`. Kích thước kết quả ước lượng `400.000 × 80 = 32.000.000 byte ≈ 32 MB` hệ thập phân. Đây là giả định kích thước dữ liệu đầu ra, **không phải đo bộ nhớ**: PostgreSQL có thể xử lý theo dòng, lựa chọn kế hoạch khác hoặc dùng vùng lưu trữ tạm.

**Bài 2.** JOIN đầu trả **4 hàng đăng ký**, rồi `JOIN ... ON TRUE` với 3 workshop tạo **12 hàng**. Điều kiện đúng cho mối liên kết cuối là:

```sql
JOIN training_cartesian.workshops AS w
  ON w.workshop_id = r.workshop_id
```

Đoạn này thay phần JOIN cuối trong câu gốc. Kết quả sau sửa chỉ còn **4 hàng**, mỗi hàng tương ứng một đăng ký thật.

**Bài 3.** Có `4 × 3 − 4 = 8` cặp chưa đăng ký. Truy vấn tham khảo:

```sql
SELECT s.student_id, w.workshop_id
FROM training_cartesian.students AS s
CROSS JOIN training_cartesian.workshops AS w
WHERE NOT EXISTS (
    SELECT 1
    FROM training_cartesian.registrations AS r
    WHERE r.student_id = s.student_id
      AND r.workshop_id = w.workshop_id
);
```

Đây là `SELECT` chỉ đọc dữ liệu; nó **không chạy INSERT**, nên không tạo đăng ký mới.

**Bài 4.** Hai học viên ở Hà Nội là An và Chi; mỗi người kết hợp với W01 nên có 2 cặp. Nhưng bảng `Registrations` chỉ có (An, W01), không có (Chi, W01). Cần `JOIN` với bảng Registrations qua cả `student_id` và `workshop_id` hoặc kiểm tra `EXISTS` trên cặp khóa.

**Bài 5.** Mã `order_id = 10` có thể xuất hiện ở hai tenant khác nhau. Nếu chỉ nối qua ID đơn, dòng hàng tenant 2 có thể bị gán sang đơn tenant 1. Điều kiện:

```sql
ON i.tenant_id = o.tenant_id
AND i.order_id = o.order_id
```

</details>

## 15. Tổng kết

- **Tích Descartes `R × S`** tạo **mọi bộ ghép** giữa hai quan hệ, với số bộ `|R| × |S|`; nhiều quan hệ tạo tích của tất cả số lượng đầu vào.
- Trong SQL, `CROSS JOIN`, kiểu `FROM R, S` không điều kiện và `INNER JOIN ... ON TRUE` có thể diễn đạt việc tạo mọi tổ hợp.
- **Tổ hợp có thể tạo không đồng nghĩa sự kiện có thật**. Muốn số đăng ký, đơn hàng hoặc giao dịch thực tế, phải sử dụng bảng sự kiện và điều kiện khóa đúng.
- Thiếu điều kiện JOIN, nối thiếu khóa ghép hoặc nối theo cột không duy nhất có thể làm **tăng số hàng** và tạo các kết quả sai nghĩa nghiệp vụ.
- `SELECT DISTINCT` và `LIMIT` không phải cách chữa điều kiện liên kết sai; bộ tối ưu có thể giảm chi phí vật lý nhưng không được thay đổi kết quả logic.
- Tích Descartes hữu ích cho **lưới lịch, tổ hợp thử nghiệm, biến thể tiềm năng và tập cặp chưa liên kết**, với điều kiện có chủ đích và phạm vi kiểm soát.
- Hãy dự đoán cardinality, kiểm tra `EXPLAIN`, dùng đầy đủ khóa và xác nhận ý nghĩa của từng hàng trước khi chạy truy vấn nhiều bảng trên dữ liệu lớn.

Câu hỏi giúp phát hiện lỗi sớm là: **“Mỗi hàng kết quả chứng minh một quan hệ nghiệp vụ đã xảy ra, hay chỉ là một tổ hợp mà SQL có thể tạo ra?”** Trả lời được câu đó sẽ giúp dùng tích Descartes đúng chỗ và tránh cả kết quả sai lẫn chi phí truy vấn ngoài dự kiến.
