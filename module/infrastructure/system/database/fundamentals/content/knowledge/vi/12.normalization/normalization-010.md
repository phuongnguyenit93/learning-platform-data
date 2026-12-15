# Phụ thuộc đa trị và giới thiệu dạng chuẩn thứ tư (4NF)

Một khóa học **SQL cơ bản** có hai giảng viên đủ điều kiện giảng dạy và ba cuốn sách được khuyến nghị. Danh sách giảng viên và danh sách sách **độc lập**: việc một giảng viên được phân công cho khóa học không quyết định cuốn sách nào được khuyến nghị; ngược lại, sách được khuyến nghị không phụ thuộc vào người giảng dạy.

Nếu hệ thống lưu cả ba thông tin trong bảng `(course_id, instructor_id, book_id)`, khóa học đó cần **6 hàng** để biểu diễn đầy đủ hai danh sách: 2 giảng viên × 3 sách. Khi thêm sách thứ tư, hệ thống phải tạo thêm hai hàng; khi thêm giảng viên thứ ba, lại phải tạo thêm ba hàng. Những hàng lặp này xuất hiện dù **không có phụ thuộc hàm thông thường nào khiến một cột mô tả phải lặp**.

Đây là tình huống giúp ta hiểu **phụ thuộc đa trị (multivalued dependency — MVD)** và **dạng chuẩn thứ tư (Fourth Normal Form — 4NF)**. 4NF mở rộng tư duy chuẩn hóa: không chỉ xem “thuộc tính nào xác định thuộc tính nào” mà còn hỏi **“có đang ghép hai tập giá trị độc lập vào cùng một quan hệ hay không?”**.

Bài học thuộc chương **Chuẩn hóa dữ liệu** của module **DATABASE_FUNDAMENTALS**. Kiến thức về khóa, quan hệ, phụ thuộc hàm, SQL, giao dịch, ràng buộc toàn vẹn và truy vấn sẽ giúp ta thực hiện phân rã đúng, tránh nhân bản ghi và giữ được ý nghĩa nghiệp vụ.

Sau bài học, bạn có thể:

- Phân biệt phụ thuộc hàm `X → Y` với phụ thuộc đa trị `X ↠ Y`.
- Nhận diện tình huống hai thuộc tính đa trị **độc lập có điều kiện theo cùng một đối tượng**.
- Giải thích vì sao một quan hệ có thể đạt **BCNF nhưng chưa đạt 4NF**.
- Phát biểu điều kiện 4NF và phân biệt MVD tầm thường với MVD không tầm thường.
- Phân rã một quan hệ vi phạm 4NF thành các bảng riêng và giải thích điều kiện **ghép không mất mát**.
- Nhận diện trường hợp **không được phân rã** vì quan hệ giữa các giá trị thực sự mang ý nghĩa nghiệp vụ.
- Viết DDL và truy vấn PostgreSQL, kiểm tra các bất thường thêm–sửa–xóa và tránh lỗi đếm sai sau `JOIN`.

## 1. Bài toán: một khóa học có hai danh sách độc lập

Giả sử trung tâm đào tạo có các thực thể:

- **Khóa học:** `C01` — SQL cơ bản.
- **Giảng viên đủ điều kiện:** `T01` — An, `T02` — Bình.
- **Sách khuyến nghị:** `B01` — Nhập môn SQL, `B02` — Mô hình quan hệ, `B03` — SQL thực hành.

**Quy tắc nghiệp vụ đã được xác nhận cho ví dụ:** giảng viên được gán cho khóa học một cách **độc lập** với danh sách sách. Mọi giảng viên trong tập đủ điều kiện cùng dùng được **toàn bộ danh sách** sách khuyến nghị; không có “cuốn sách riêng” của từng giảng viên.

Một thiết kế ban đầu có thể là:

| course_id | instructor_id | book_id |
| --- | --- | --- |
| C01 | T01 | B01 |
| C01 | T01 | B02 |
| C01 | T01 | B03 |
| C01 | T02 | B01 |
| C01 | T02 | B02 |
| C01 | T02 | B03 |

Giả sử `(course_id, instructor_id, book_id)` là khóa chính. Không có hai hàng trùng hoàn toàn. Dù vậy, dữ liệu đang mô tả **hai tập liên kết độc lập**:

```text
C01 → tập giảng viên: {T01, T02}
C01 → tập sách:       {B01, B02, B03}

Tập các bộ ba được lưu:
{C01} × {T01, T02} × {B01, B02, B03}
```

Số hàng là:

\[
2 \times 3 = 6
\]

Nếu có \(m\) giảng viên và \(n\) sách trong cùng một khóa, bảng gộp cần \(m \times n\) hàng khi **mọi tổ hợp đều hợp lệ và đều được biểu diễn**. Với 10 giảng viên và 20 sách, đó là 200 hàng thay vì 10 + 20 hàng liên kết ở hai bảng riêng.

**Điểm mấu chốt:** vấn đề không nằm ở việc tên giảng viên hay tên sách bị lặp. Chúng ta thậm chí đã dùng **ID** thay vì tên; sự dư thừa vẫn tồn tại do **hai danh sách độc lập bị tích Descartes với nhau**.

## 2. Bất thường thêm, sửa và xóa do các tập giá trị bị ghép chung

Hãy coi bảng ba cột ở mục 1 là **nguồn dữ liệu chuẩn duy nhất**.

### 2.1. Bất thường khi thêm một giảng viên

Trung tâm bổ sung giảng viên `T03` vào khóa C01. Muốn bảng tiếp tục biểu diễn đầy đủ mọi tổ hợp giảng viên–sách, phải thêm:

```text
(C01, T03, B01)
(C01, T03, B02)
(C01, T03, B03)
```

Ta muốn ghi **một sự thật**: “T03 đủ điều kiện dạy C01”, nhưng phải tạo **ba hàng**. Nếu bỏ quên `(C01, T03, B03)`, bảng trở nên không đầy đủ theo quy tắc độc lập đã xác nhận.

### 2.2. Bất thường khi thêm sách

Khi thêm sách `B04`, hệ thống phải thêm `(C01, T01, B04)` và `(C01, T02, B04)` — hoặc thêm cả các tổ hợp với T03 nếu T03 đã được thêm trước đó.

Nếu một khóa học **có giảng viên nhưng chưa chọn sách**, bảng ba cột với cả ba ID `NOT NULL` cũng **không thể lưu được danh sách giảng viên**. Ta bị buộc phải có sách để ghi một sự thật vốn độc lập với sách.

### 2.3. Bất thường khi xóa

Giả sử muốn bỏ sách B01 khỏi danh sách khuyến nghị. Cần xóa **mọi hàng của C01 có B01**; nếu chỉ xóa `(C01, T01, B01)`, bảng còn `(C01, T02, B01)` và làm nảy sinh một tổ hợp thiếu, không phù hợp với ý nghĩa độc lập.

Ngược lại, xóa tất cả hàng của một giảng viên có thể khiến hệ thống mất thông tin về sách khi đó là giảng viên cuối cùng. **Vòng đời một danh sách đang phụ thuộc không cần thiết vào danh sách kia**.

### 2.4. Bất thường “sửa” mang dạng nào?

Trong thiết kế này, thay một sự thật về quan hệ giảng viên–khóa học thường buộc thao tác **hàng loạt** các tổ hợp. Ví dụ chuyển giảng viên T01 sang T04 phải cập nhật nhiều hàng liên quan C01. Nếu cập nhật không đầy đủ, sẽ có những tổ hợp giả hoặc thiếu. Đây là vấn đề duy trì tính nhất quán, dù các bảng chỉ lưu ID và không chép thông tin mô tả.

## 3. Nhắc lại phụ thuộc hàm: `X → Y`

**Phụ thuộc hàm (functional dependency, FD)** `X → Y` có nghĩa: với mọi hai hàng hợp lệ, **nếu cùng giá trị X thì phải cùng giá trị Y**.

Ví dụ bảng `courses(course_id, title)` có quy tắc:

```text
course_id → title
```

Mỗi mã khóa học xác định đúng một tên hiện hành.

Với quan hệ gộp `CourseInstructorBook(course_id, instructor_id, book_id)`, **không có** phụ thuộc:

```text
course_id → instructor_id   -- KHÔNG đúng: C01 có nhiều giảng viên.
course_id → book_id         -- KHÔNG đúng: C01 có nhiều sách.
```

Khóa học C01 có nhiều giá trị `instructor_id` và nhiều giá trị `book_id`, nên không thể dùng FD để mô tả các tập đa trị ấy.

Trong **mô hình ví dụ**, nếu không có thêm quy tắc nghiệp vụ khác, một bộ ba duy nhất được nhận diện bởi **toàn bộ ba cột**:

```text
(course_id, instructor_id, book_id) là khóa ứng viên.
```

Không có FD không tầm thường nào với vế trái không phải siêu khóa. Vì vậy bảng có thể **đạt BCNF** theo các FD đã giả định, nhưng vẫn lưu nhiều tổ hợp dư thừa. Đây là động lực để học một dạng phụ thuộc mới.

## 4. Phụ thuộc đa trị `X ↠ Y` là gì?

Một **phụ thuộc đa trị** `X ↠ Y` trong quan hệ \(R\) nói rằng, **với mỗi giá trị X**, tập các giá trị Y liên quan **không phụ thuộc** vào những thuộc tính còn lại của quan hệ (ngoài X và Y).

Đặt:

- `X = course_id`
- `Y = instructor_id`
- `Z = book_id`

Ta giả định:

```text
course_id ↠ instructor_id
course_id ↠ book_id
```

Diễn giải:

> Với một khóa học cụ thể, tập giảng viên của khóa là độc lập với tập sách. Nếu một giảng viên thuộc khóa và một sách thuộc khóa, **tổ hợp của chúng phải xuất hiện** trong quan hệ ba cột, vì bảng này chỉ là biểu diễn ghép của hai danh sách độc lập.

### So sánh FD và MVD

| Tiêu chí | Phụ thuộc hàm `X → Y` | Phụ thuộc đa trị `X ↠ Y` |
| --- | --- | --- |
| Ý nghĩa | Một giá trị X xác định **một giá trị Y**. | Một giá trị X xác định **một tập Y**, độc lập với phần thuộc tính còn lại. |
| Ví dụ | `course_id → course_title`. | `course_id ↠ instructor_id` khi giảng viên và sách độc lập. |
| Số Y trong mỗi X | Nhiều nhất một (theo quan hệ FD). | Có thể có nhiều. |
| Bản chất | Ràng buộc **bằng nhau** của các giá trị. | Ràng buộc **hoán đổi/tổ hợp đầy đủ** giữa các tập giá trị. |
| Dạng chuẩn quan tâm | 2NF, 3NF, BCNF. | Đặc biệt là 4NF. |

**Một FD `X → Y` kéo theo MVD `X ↠ Y`**, nhưng chiều ngược lại **không đúng**. Với khóa C01 có T01 và T02, `course_id ↠ instructor_id` có thể đúng trong khi `course_id → instructor_id` sai.

### MVD không chỉ có nghĩa “một–nhiều”

Câu “mỗi khóa học có nhiều giảng viên” chỉ mô tả một liên kết **1–N**. Để khẳng định một **MVD không tầm thường trong bảng có nhiều thuộc tính**, cần thêm thông tin: tập giảng viên **độc lập với phần còn lại** của hàng, ví dụ sách khuyến nghị.

Một bảng hai cột `course_instructors(course_id, instructor_id)` có quan hệ 1–N hoàn toàn bình thường. Trong quan hệ chỉ có hai thuộc tính này, MVD `course_id ↠ instructor_id` là **tầm thường** theo định nghĩa hình thức và **không phải vi phạm 4NF**.

## 5. Định nghĩa hình thức qua phép hoán đổi các bộ

Xét quan hệ \(R(X,Y,Z)\), trong đó \(X\), \(Y\), \(Z\) là các nhóm thuộc tính **không chồng lấn**, hợp lại thành toàn bộ thuộc tính của \(R\). MVD \(X \twoheadrightarrow Y\) có thể được mô tả như sau:

Nếu có hai bộ:

```text
t1 = (x, y1, z1)
t2 = (x, y2, z2)
```

thì quan hệ phải có hai bộ hoán đổi:

```text
t3 = (x, y1, z2)
t4 = (x, y2, z1)
```

Điều kiện này được xét trong **mọi trạng thái quan hệ hợp lệ**, không phải chỉ trong một bảng mẫu hữu hạn.

Ví dụ:

```text
Có:  (C01, T01, B01)
Có:  (C01, T02, B02)

Nếu course_id ↠ instructor_id:
Phải có: (C01, T01, B02)
Phải có: (C01, T02, B01)
```

Bởi vì trong phạm vi C01, việc chọn giảng viên không giới hạn việc chọn sách, và ngược lại.

### Nhìn theo tập các cặp

Với mỗi giá trị `x`, gọi:

- \(Y_x\) là tập giảng viên tương ứng với `x`.
- \(Z_x\) là tập sách tương ứng với `x`.

Nếu hai tập độc lập theo MVD, tập bộ ba của `x` bằng tích Descartes:

\[
R_x = \{x\} \times Y_x \times Z_x.
\]

Do đó nếu \(Y_x\) có \(m\) giá trị và \(Z_x\) có \(n\) giá trị, bảng gộp phải có \(m n\) bộ cho `x`, miễn cả hai tập đều không rỗng.

**Lưu ý ngữ nghĩa:** ta không nên kết luận MVD chỉ từ việc tình cờ thấy đủ tổ hợp trong dữ liệu thử. Tính độc lập phải là **quy tắc nghiệp vụ** được người có thẩm quyền xác nhận. Dữ liệu hiện tại có thể tình cờ “đầy đủ” nhưng về sau xuất hiện sách chỉ dùng cho một giảng viên.

## 6. MVD tầm thường và không tầm thường

Trong quan hệ `R`, MVD `X ↠ Y` được gọi là **tầm thường (trivial)** nếu:

1. `Y` là tập con của `X`; **hoặc**
2. `X ∪ Y` bao phủ **toàn bộ thuộc tính của R**.

Ví dụ trong `R(course_id, instructor_id)`, phụ thuộc:

```text
course_id ↠ instructor_id
```

là tầm thường vì hai nhóm thuộc tính đã bao phủ toàn bộ quan hệ. Điều này giải thích vì sao bảng liên kết hai cột, với PK ghép thích hợp, có thể đạt 4NF dù mỗi khóa học có nhiều giảng viên.

Trong `R(course_id, instructor_id, book_id)`:

```text
course_id ↠ instructor_id
```

là **không tầm thường**:

- `instructor_id` không nằm trong `course_id`.
- `course_id + instructor_id` chưa bao phủ `book_id`.

Tương tự, `course_id ↠ book_id` cũng không tầm thường. Khi một MVD như vậy tồn tại, ta cần xét **vế trái có phải siêu khóa không** để kiểm tra 4NF.

### Quy tắc bù (*complementation*)

Nếu các nhóm thuộc tính là \(R = X \cup Y \cup Z\) với \(Z = R - (X \cup Y)\), thì:

\[
X \twoheadrightarrow Y
\quad \Longleftrightarrow \quad
X \twoheadrightarrow Z.
\]

Trong bảng ba cột, từ `course_id ↠ instructor_id` suy ra phụ thuộc bù `course_id ↠ book_id`. Điều này hợp lý: hai tập được mô tả là độc lập với nhau.

## 7. Vì sao BCNF vẫn có thể chưa đủ?

**BCNF (Boyce–Codd Normal Form)** tập trung vào **phụ thuộc hàm**. Một quan hệ đạt BCNF nếu đối với mỗi FD không tầm thường `X → Y`, `X` là một **siêu khóa (superkey)**.

**4NF** mở rộng điều kiện tương tự cho **phụ thuộc đa trị**:

> Một quan hệ đạt **dạng chuẩn thứ tư (4NF)** khi với **mọi MVD không tầm thường `X ↠ Y`** đúng trên quan hệ, **`X` phải là siêu khóa**.

Trong bảng `CourseInstructorBook`:

- Khóa ứng viên là `(course_id, instructor_id, book_id)` trong ví dụ.
- `course_id` **không phải siêu khóa**: có nhiều hàng cùng `course_id = 'C01'`.
- Có MVD không tầm thường `course_id ↠ instructor_id` theo giả định độc lập.
- Vì vế trái không phải siêu khóa, bảng **vi phạm 4NF**.

Dù vậy, nếu không có FD không tầm thường nào với vế trái không phải siêu khóa, bảng **vẫn đạt BCNF**. Đây là ví dụ điển hình:

```text
Không có vi phạm FD cần sửa theo BCNF
≠
Không còn dư thừa do các tập giá trị độc lập
```

### 4NF mạnh hơn BCNF như thế nào?

Vì FD là một trường hợp đặc biệt của MVD, 4NF còn phải thỏa các điều kiện mà BCNF đặt cho FD. Do đó **đạt 4NF thì đạt BCNF**, nhưng **đạt BCNF không bảo đảm đạt 4NF**.

| Dạng chuẩn | Trọng tâm của bài học | Dư thừa điển hình |
| --- | --- | --- |
| 1NF | Giá trị thuộc tính được biểu diễn theo cấu trúc quan hệ phù hợp. | Danh sách nhiều giá trị độc lập bị nhồi vào một ô. |
| 2NF | Phụ thuộc hàm bộ phận vào khóa ứng viên. | Thuộc tính của khóa học bị chép trong từng đăng ký có khóa ghép. |
| 3NF | Phụ thuộc hàm và khóa ứng viên theo điều kiện 3NF. | Tên khoa lặp theo mã khoa trong bảng nhân viên. |
| BCNF | Mọi vế trái của FD không tầm thường là siêu khóa. | Các FD gây dư thừa mà 3NF còn cho phép trong một số mô hình. |
| **4NF** | Mọi vế trái của MVD không tầm thường là siêu khóa. | Hai tập đa trị độc lập bị lưu thành toàn bộ tổ hợp. |

Các dạng chuẩn cao hơn có tiêu chí hình thức riêng; không nên dùng bảng trên như một quy trình phân rã cơ học mà bỏ qua ý nghĩa nghiệp vụ.

## 8. Phân rã đạt 4NF: tách hai quan hệ độc lập

Từ quan hệ:

```text
CourseInstructorBook(course_id, instructor_id, book_id)
```

ta phân rã thành:

```text
CourseInstructors(course_id, instructor_id)
CourseBooks(course_id, book_id)
```

Mỗi hàng trong `CourseInstructors` biểu diễn **một giảng viên thuộc danh sách đủ điều kiện của một khóa**. Mỗi hàng trong `CourseBooks` biểu diễn **một sách thuộc danh sách khuyến nghị của một khóa**.

| course_id | instructor_id |
| --- | --- |
| C01 | T01 |
| C01 | T02 |

| course_id | book_id |
| --- | --- |
| C01 | B01 |
| C01 | B02 |
| C01 | B03 |

Bây giờ chỉ cần:

\[
2 + 3 = 5
\]

hàng liên kết thay vì 6 tổ hợp. Với 10 giảng viên và 20 sách, cần 30 hàng thay vì 200 hàng, chưa kể hàng của các thực thể giảng viên/sách được lưu ở bảng riêng trong cả hai thiết kế.

### Bản chất của phép tách

```mermaid
flowchart TD
    A["Quan hệ gộp<br/>CourseInstructorBook<br/>(course_id, instructor_id, book_id)"]
    A -->|"Chiếu course_id, instructor_id"| B["CourseInstructors<br/>PK (course_id, instructor_id)"]
    A -->|"Chiếu course_id, book_id"| C["CourseBooks<br/>PK (course_id, book_id)"]
    B --> D["Mỗi giảng viên được ghi 1 lần / khóa"]
    C --> E["Mỗi sách được ghi 1 lần / khóa"]
```

Trong thiết kế mới:

- Thêm T03 vào C01: **một hàng** ở `CourseInstructors`.
- Thêm B04 vào C01: **một hàng** ở `CourseBooks`.
- Bỏ B01 khỏi C01: **một hàng** bị xóa ở `CourseBooks`.
- Có giảng viên nhưng chưa có sách: vẫn biểu diễn được danh sách giảng viên.
- Có sách nhưng chưa có giảng viên: vẫn biểu diễn được danh sách sách.

Cách phân rã này giải phóng **vòng đời riêng của hai tập**, phù hợp với giả định nghiệp vụ độc lập.

## 9. Khi nào phép phân rã là ghép không mất mát?

Trong lý thuyết quan hệ, phép phân rã \(R(X,Y,Z)\) thành \(R_1(X,Y)\) và \(R_2(X,Z)\) là **ghép không mất mát (lossless-join decomposition)** theo các ràng buộc đã giả định nếu có thể tái dựng chính xác `R` bằng phép nối tự nhiên:

\[
R = \pi_{X,Y}(R) \bowtie \pi_{X,Z}(R).
\]

Với ví dụ:

```text
R1 = {(C01,T01), (C01,T02)}
R2 = {(C01,B01), (C01,B02), (C01,B03)}

R1 JOIN R2 trên course_id
= sáu bộ ba của R ban đầu.
```

**Lý do phép ghép đúng:** MVD bảo đảm rằng **mọi tổ hợp của hai tập** cho cùng một `course_id` là bộ hợp lệ trong quan hệ gốc. Vì vậy, khi ghép hai phép chiếu, không sinh tổ hợp giả.

Nếu **không** có MVD, phép ghép có thể tạo **hàng giả (spurious tuples)**. Đó là lý do cần xác nhận tính độc lập trước khi phân rã, không chỉ vì thấy hai thuộc tính đều có nhiều giá trị.

### Điểm tinh tế khi một tập rỗng

Nếu khóa C01 có giảng viên nhưng **chưa có sách**, quan hệ ba cột không thể lưu bộ ba nào cho C01 mà vẫn giữ ba ID `NOT NULL`. Sau khi tách bảng, `CourseInstructors` có thể lưu giảng viên và `CourseBooks` để trống.

Lúc này phép `INNER JOIN` hai bảng trả **không có hàng** cho C01. Đây không phải lỗi phân rã: thiết kế mới **biểu diễn được thêm trạng thái nghiệp vụ hợp lệ** mà bảng gộp trước đó không biểu diễn được. Khi hiển thị hai danh sách, thường nên đọc chúng **độc lập** thay vì luôn ghép thành bộ ba.

## 10. Ví dụ PostgreSQL: tạo bảng và chuyển dữ liệu

Phần này dùng cú pháp **PostgreSQL**, có thể chạy trong database thử nghiệm trống. Trước tiên tạo các thực thể độc lập.

```sql
CREATE TABLE courses (
    course_id VARCHAR(12) PRIMARY KEY,
    title VARCHAR(200) NOT NULL
);

CREATE TABLE instructors (
    instructor_id VARCHAR(12) PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE books (
    book_id VARCHAR(12) PRIMARY KEY,
    title VARCHAR(200) NOT NULL
);

INSERT INTO courses (course_id, title)
VALUES ('C01', 'SQL cơ bản');

INSERT INTO instructors (instructor_id, full_name)
VALUES ('T01', 'An'), ('T02', 'Bình');

INSERT INTO books (book_id, title)
VALUES
    ('B01', 'Nhập môn SQL'),
    ('B02', 'Mô hình quan hệ'),
    ('B03', 'SQL thực hành');
```

Tạo **bảng gộp để minh họa vấn đề**, với PK ba cột và FK để tránh ID không tồn tại:

```sql
CREATE TABLE course_instructor_book_flat (
    course_id VARCHAR(12) NOT NULL REFERENCES courses(course_id),
    instructor_id VARCHAR(12) NOT NULL
        REFERENCES instructors(instructor_id),
    book_id VARCHAR(12) NOT NULL REFERENCES books(book_id),
    PRIMARY KEY (course_id, instructor_id, book_id)
);

INSERT INTO course_instructor_book_flat
    (course_id, instructor_id, book_id)
VALUES
    ('C01', 'T01', 'B01'),
    ('C01', 'T01', 'B02'),
    ('C01', 'T01', 'B03'),
    ('C01', 'T02', 'B01'),
    ('C01', 'T02', 'B02'),
    ('C01', 'T02', 'B03');
```

Khóa chính ngăn hàng trùng, nhưng **không tự bảo đảm có đủ mọi tổ hợp**: DBMS vẫn cho phép ta xóa một bộ ba mà không vi phạm PK, dù ý nghĩa MVD bị phá vỡ.

### Tạo hai bảng sau phân rã

```sql
CREATE TABLE course_instructors (
    course_id VARCHAR(12) NOT NULL
        REFERENCES courses(course_id),
    instructor_id VARCHAR(12) NOT NULL
        REFERENCES instructors(instructor_id),
    PRIMARY KEY (course_id, instructor_id)
);

CREATE TABLE course_books (
    course_id VARCHAR(12) NOT NULL
        REFERENCES courses(course_id),
    book_id VARCHAR(12) NOT NULL REFERENCES books(book_id),
    PRIMARY KEY (course_id, book_id)
);
```

Dùng `SELECT DISTINCT` để lấy các cặp liên kết từ bảng gộp đã kiểm tra:

```sql
INSERT INTO course_instructors (course_id, instructor_id)
SELECT DISTINCT course_id, instructor_id
FROM course_instructor_book_flat;

INSERT INTO course_books (course_id, book_id)
SELECT DISTINCT course_id, book_id
FROM course_instructor_book_flat;
```

Các bảng liên kết có **khóa ghép** và FK, nên:

- Một khóa học có nhiều giảng viên/sách.
- Một giảng viên hoặc sách có thể liên quan nhiều khóa học.
- Không có cùng một cặp `(course_id, instructor_id)` hai lần.
- Không có cùng một cặp `(course_id, book_id)` hai lần.
- Không thể ghi ID giảng viên/sách/khóa học không tồn tại khi FK đang được thực thi.

**Trong ứng dụng thật, không nên giữ cả bảng gộp và hai bảng mới như ba nguồn dữ liệu cùng được cập nhật.** Bảng gộp ở đây chỉ dùng cho bài thực hành chuyển đổi. Sau khi đối soát và chuyển luồng đọc/ghi, cần chọn rõ nguồn dữ liệu chuẩn.

## 11. Thử thao tác trên thiết kế 4NF

Với hai bảng độc lập, thêm giảng viên hoặc sách không cần tạo các tổ hợp nhân nhau.

### Thêm giảng viên mới

```sql
INSERT INTO instructors (instructor_id, full_name)
VALUES ('T03', 'Chi');

INSERT INTO course_instructors (course_id, instructor_id)
VALUES ('C01', 'T03');
```

Thêm **một hàng liên kết** là đủ, dù C01 đã có ba cuốn sách.

### Thêm sách mới

```sql
INSERT INTO books (book_id, title)
VALUES ('B04', 'SQL nâng cao');

INSERT INTO course_books (course_id, book_id)
VALUES ('C01', 'B04');
```

Số sách của C01 tăng thêm một, không phải thêm một hàng cho **mỗi giảng viên**.

### Bỏ một sách khỏi danh sách khóa học

```sql
DELETE FROM course_books
WHERE course_id = 'C01'
  AND book_id = 'B01';
```

Thao tác này **không xóa thực thể sách B01 khỏi `books`** và không ảnh hưởng tập giảng viên. B01 vẫn có thể được khuyến nghị cho khóa học khác.

### Truy vấn riêng từng tập

```sql
SELECT ci.course_id, i.instructor_id, i.full_name
FROM course_instructors AS ci
JOIN instructors AS i
  ON i.instructor_id = ci.instructor_id
WHERE ci.course_id = 'C01'
ORDER BY i.instructor_id;

SELECT cb.course_id, b.book_id, b.title
FROM course_books AS cb
JOIN books AS b
  ON b.book_id = cb.book_id
WHERE cb.course_id = 'C01'
ORDER BY b.book_id;
```

Đây là hai truy vấn phù hợp với hai câu hỏi **“Ai có thể dạy?”** và **“Có những sách nào?”**. Không cần `JOIN` hai danh sách với nhau nếu giao diện chỉ muốn hiển thị chúng độc lập.

## 12. Khi nào `JOIN` hai bảng 4NF làm xuất hiện lại các bộ ba?

Nếu thật sự muốn tái tạo tổ hợp của hai tập **độc lập**, có thể dùng:

```sql
SELECT ci.course_id,
       ci.instructor_id,
       cb.book_id
FROM course_instructors AS ci
JOIN course_books AS cb
  ON cb.course_id = ci.course_id
WHERE ci.course_id = 'C01'
ORDER BY ci.instructor_id, cb.book_id;
```

**Trước khi thực hiện các `INSERT`/`DELETE` ở mục 11**, khi C01 có 2 giảng viên và 3 sách, truy vấn trả 6 bộ ba như dữ liệu gốc. **Sau** khi thêm T03, B04 rồi xóa B01, các tập đã thay đổi nên kết quả là 3 giảng viên × 3 sách = **9 hàng**, không còn sáu hàng ban đầu.

Lợi ích của chuẩn hóa là **không phải lưu sẵn** chín bộ ba. Chúng được tạo khi có yêu cầu **ghép hai tập**.

### `JOIN` không có nghĩa mỗi bộ ba là “phân công sách cho giảng viên”

Nếu mô hình chỉ khẳng định **mỗi giảng viên thuộc khóa** và **mỗi sách thuộc khóa**, kết quả kết hợp không tự có nghĩa **giảng viên T01 phải dạy bằng sách B01**. Đó là hai loại quan hệ khác nhau:

- **Giảng viên thuộc khóa**: `CourseInstructor`.
- **Sách thuộc khóa**: `CourseBook`.
- **Giảng viên được giao một sách cụ thể trong một khóa**: có thể cần **quan hệ ba ngôi** riêng nếu nghiệp vụ có yêu cầu.

Đừng chuyển một phép `JOIN` tạo ra tổ hợp toán học thành một **sự kiện nghiệp vụ** mà hệ thống chưa hề ghi nhận.

## 13. Cảnh báo quan trọng: hai tập có thật sự độc lập không?

Hãy đổi quy tắc nghiệp vụ: mỗi giảng viên **tự chọn sách để giảng dạy** trong cùng khóa, nên không phải mọi giảng viên dùng mọi sách.

Giả sử dữ liệu hợp lệ là:

| course_id | instructor_id | book_id |
| --- | --- | --- |
| C02 | T01 | B01 |
| C02 | T02 | B02 |

Ý nghĩa:

- T01 được giao B01 trong khóa C02.
- T02 được giao B02 trong khóa C02.
- **Không có** sự phân công T01–B02 hoặc T02–B01.

Nếu phân rã thành:

```text
CourseInstructors:
(C02, T01), (C02, T02)

CourseBooks:
(C02, B01), (C02, B02)
```

rồi `JOIN` trên `course_id`, kết quả là:

| course_id | instructor_id | book_id | Có trong quan hệ gốc? |
| --- | --- | --- | --- |
| C02 | T01 | B01 | Có |
| C02 | T01 | B02 | **Không** |
| C02 | T02 | B01 | **Không** |
| C02 | T02 | B02 | Có |

Hai hàng mới là **bộ giả (spurious tuples)**. Phép phân rã đã **làm mất thông tin về cặp phân công giảng viên–sách thực tế**.

Trong nghiệp vụ này, **không thể khẳng định** `course_id ↠ instructor_id` cho quan hệ ba cột theo nghĩa đã dùng trong ví dụ độc lập. Vì vậy, không được dùng phép phân rã 4NF tương ứng như một cách thay thế hoàn toàn bảng phân công ba ngôi.

Một thiết kế phù hợp hơn có thể là:

```sql
-- Minh họa cấu trúc quan hệ ba ngôi có ý nghĩa thực.
CREATE TABLE course_book_assignments (
    course_id VARCHAR(12) NOT NULL REFERENCES courses(course_id),
    instructor_id VARCHAR(12) NOT NULL
        REFERENCES instructors(instructor_id),
    book_id VARCHAR(12) NOT NULL REFERENCES books(book_id),
    PRIMARY KEY (course_id, instructor_id, book_id)
);
```

Một hàng ở đây đại diện **một phân công thực sự**, không phải tổ hợp của hai danh sách độc lập.

**Kết luận cốt lõi:** MVD là một **ràng buộc ngữ nghĩa**, không phải kết quả của việc nhận thấy hai cột có nhiều giá trị. Nếu các giá trị có liên hệ với nhau, việc tách sai sẽ tạo dữ liệu giả khi `JOIN` trở lại.

## 14. Phụ thuộc đa trị và quan hệ nhiều–nhiều khác nhau thế nào?

Hai khái niệm dễ bị đánh đồng:

1. **Quan hệ nhiều–nhiều (N–N):** một thực thể A liên quan nhiều B và một B liên quan nhiều A. Ta thường biểu diễn bằng **một bảng liên kết**.
2. **MVD không tầm thường:** trong một quan hệ có nhiều nhóm thuộc tính, **tập Y của mỗi X độc lập với các thuộc tính còn lại Z**.

Bảng `course_instructors(course_id, instructor_id)` là một bảng liên kết N–N hoàn toàn bình thường. Hai cột này tạo nên toàn bộ quan hệ. Không cần phân rã thêm chỉ vì một khóa học có nhiều giảng viên.

Vấn đề 4NF chỉ xuất hiện khi ta ghép **hai tập độc lập** thành một bảng ba cột (hoặc nhiều nhóm thuộc tính), làm phát sinh **tất cả tổ hợp**.

### Ví dụ khác: kỹ năng và ngôn ngữ

Một nhân viên có:

```text
Kỹ năng:  {SQL, Python}
Ngôn ngữ: {Việt, Anh, Nhật}
```

Nếu kỹ năng và ngôn ngữ **độc lập**, bảng `employee_skills(employee_id, skill_id)` và `employee_languages(employee_id, language_id)` phù hợp hơn bảng `employee_skill_language(employee_id, skill_id, language_id)` có 2 × 3 = 6 hàng cho một người.

Nhưng nếu nghiệp vụ là **“nhân viên có thể dùng kỹ năng nào bằng ngôn ngữ nào”**, một quan hệ ba ngôi có thể là sự thật riêng và không được xóa chỉ vì nhìn giống một tích Descartes.

## 15. Kiểm tra MVD với dữ liệu: phát hiện dấu hiệu, không suy ra định luật

Trong bảng gộp ba cột với khóa chính cả ba cột, nếu MVD `course_id ↠ instructor_id` đúng, thì với mỗi khóa học có ít nhất một giảng viên và một sách:

\[
\operatorname{count}(\text{bộ ba})
=
\operatorname{count}(\text{giảng viên khác nhau})
\times
\operatorname{count}(\text{sách khác nhau}).
\]

Một truy vấn PostgreSQL kiểm tra dấu hiệu **thiếu tổ hợp**:

```sql
SELECT course_id,
       COUNT(*) AS stored_pairs,
       COUNT(DISTINCT instructor_id) AS instructor_count,
       COUNT(DISTINCT book_id) AS book_count,
       COUNT(DISTINCT instructor_id)
         * COUNT(DISTINCT book_id) AS expected_pairs
FROM course_instructor_book_flat
GROUP BY course_id
HAVING COUNT(*) <>
       COUNT(DISTINCT instructor_id)
         * COUNT(DISTINCT book_id);
```

Giả định bảng có PK ba cột và tất cả cột `NOT NULL` như mục 10:

- Nếu số bộ ba **ít hơn** tích số lượng giảng viên–sách, quan hệ hiện tại **không đầy đủ theo giả định độc lập**.
- Nếu số bộ ba **bằng** tích, dữ liệu của khóa ấy **phù hợp với phép tổ hợp đầy đủ ở thời điểm kiểm tra**.

**Nhưng không được suy ra:** “truy vấn không trả hàng ⇒ MVD là quy tắc nghiệp vụ đúng”. Một bảng có thể tình cờ đủ mọi tổ hợp hôm nay và ngày mai vẫn có cặp giảng viên–sách **không được phép**. Dữ liệu chỉ là bằng chứng phụ, còn **định nghĩa nghiệp vụ** quyết định phụ thuộc đúng hay sai.

Kiểm thử phải gồm **phản ví dụ**: hỏi người quản lý liệu một giảng viên được phép có sách riêng, một sách có giới hạn giảng viên, hoặc chỉ một số tổ hợp được phê duyệt hay không.

## 16. `JOIN` sau phân rã và nguy cơ đếm sai

Dù bảng đã đạt 4NF, một truy vấn không đúng **grain** vẫn có thể nhân hàng. Giả sử khóa C01 có 2 giảng viên và 3 sách. Nếu nối cả hai bảng rồi đếm:

```sql
-- Đếm sai mục tiêu nếu muốn "số giảng viên" và "số sách".
SELECT c.course_id,
       COUNT(ci.instructor_id) AS counted_instructors,
       COUNT(cb.book_id) AS counted_books
FROM courses AS c
LEFT JOIN course_instructors AS ci
  ON ci.course_id = c.course_id
LEFT JOIN course_books AS cb
  ON cb.course_id = c.course_id
WHERE c.course_id = 'C01'
GROUP BY c.course_id;
```

**Trước các thay đổi dữ liệu ở mục 11**, truy vấn này trả **6** cho cả hai cột, không phải 2 giảng viên và 3 sách. Mỗi giảng viên bị đếm theo số sách; mỗi sách bị đếm theo số giảng viên.

Một cách sửa là đếm khóa khác nhau:

```sql
SELECT c.course_id,
       COUNT(DISTINCT ci.instructor_id) AS instructor_count,
       COUNT(DISTINCT cb.book_id) AS book_count
FROM courses AS c
LEFT JOIN course_instructors AS ci
  ON ci.course_id = c.course_id
LEFT JOIN course_books AS cb
  ON cb.course_id = c.course_id
WHERE c.course_id = 'C01'
GROUP BY c.course_id;
```

Tuy nhiên, nếu mục tiêu chỉ cần số lượng mỗi tập, có thể **tổng hợp riêng trước khi JOIN** để tránh tạo tích trung gian:

```sql
WITH instructor_counts AS (
    SELECT course_id, COUNT(*) AS instructor_count
    FROM course_instructors
    GROUP BY course_id
),
book_counts AS (
    SELECT course_id, COUNT(*) AS book_count
    FROM course_books
    GROUP BY course_id
)
SELECT c.course_id,
       COALESCE(ic.instructor_count, 0) AS instructor_count,
       COALESCE(bc.book_count, 0) AS book_count
FROM courses AS c
LEFT JOIN instructor_counts AS ic
  ON ic.course_id = c.course_id
LEFT JOIN book_counts AS bc
  ON bc.course_id = c.course_id
WHERE c.course_id = 'C01';
```

Cách này diễn đạt đúng **hai chỉ số độc lập**. `DISTINCT` trong truy vấn đầu không thay thế việc hiểu dữ liệu nào đại diện một giảng viên, một sách hay một bộ ba phân công.

**Phân biệt:** chuẩn hóa bảo vệ **cách lưu sự thật**; truy vấn tổng hợp đúng bảo vệ **cách đếm sự thật**. Một thiết kế đạt 4NF vẫn có thể có báo cáo sai nếu người viết SQL không hiểu bội số `JOIN`.

## 17. Kiểu dữ liệu, khóa, `NULL` và phạm vi tổ chức trong thiết kế 4NF

Phân rã theo MVD không có nghĩa bỏ qua các quy tắc của thiết kế quan hệ.

### 17.1. Khóa ghép phù hợp

Với hai bảng `course_instructors` và `course_books`, khóa ghép là hợp lý nếu:

- Một khóa học không muốn có **cùng một giảng viên** hai lần trong danh sách.
- Một khóa học không muốn có **cùng một cuốn sách** hai lần trong danh sách.
- Không cần lưu nhiều **lần thêm/xóa lịch sử** như những bản ghi riêng.

Nếu cần lưu lịch sử việc gán giảng viên nhiều lần, có thể thêm một thực thể `assignment_id` và thời điểm hiệu lực, rồi đặt ràng buộc cho **liên kết còn hoạt động**, tùy nghiệp vụ. Không phải mọi bảng liên kết đều bắt buộc có PK đúng hai cột mã.

### 17.2. `NULL` không phải cách lưu một tập chưa có phần tử

Trong bảng gộp, không nên đặt `book_id = NULL` như một “hàng giảng viên chưa có sách” nếu ý nghĩa thật sự là **chưa tồn tại liên kết khóa–sách**. Tạo nhiều hàng chứa `NULL` dễ khiến định danh và phép ghép phức tạp, nhất là khi các DBMS xử lý `UNIQUE` và `NULL` khác nhau.

Trong mô hình tách, **không có hàng `course_books` nào** là cách tự nhiên để biểu diễn danh sách sách đang rỗng, trong khi danh sách giảng viên vẫn có thể tồn tại.

### 17.3. Phạm vi tổ chức (*tenant scope*)

Nếu hệ thống phục vụ nhiều trung tâm, mã khóa học `C01` có thể chỉ duy nhất **trong từng tổ chức**. Khi ấy, cả hai quan hệ cần mang đủ khóa/phạm vi:

```text
course_instructors(organization_id, course_id, instructor_id)
course_books(organization_id, course_id, book_id)
```

MVD có thể là:

```text
(organization_id, course_id) ↠ instructor_id
```

và phụ thuộc bù cho `book_id`.

Cần có khóa ghép/FK đúng phạm vi để ngăn giảng viên hoặc khóa học thuộc tổ chức A bị liên kết nhầm với tổ chức B. Ràng buộc dữ liệu **không tự thay thế phân quyền truy cập** của người dùng.

### 17.4. Tính độc lập có thể thay đổi theo thời gian

Một khóa học có thể có danh sách giảng viên và sách **khác nhau theo học kỳ**. Nếu khóa học `C01` năm 2026 dùng bộ sách A và năm 2027 dùng bộ sách B, scope đúng của phụ thuộc có thể là `offering_id` hoặc `(course_id, term_id)`, không đơn thuần `course_id`.

Muốn phân rã đúng, trước hết phải chọn **đúng cấp độ một sự thật có hiệu lực**. Nếu dùng sai khóa, hai bảng tách có thể hợp cấu trúc nhưng vẫn trộn dữ liệu của các học kỳ khác nhau.

## 18. 4NF có phải đích cuối của chuẩn hóa không?

Không. 4NF xử lý một lớp phụ thuộc đặc biệt là **MVD không tầm thường**. Những trường hợp phức tạp hơn có thể liên quan **phụ thuộc kết nối (join dependency)** và **dạng chuẩn thứ năm (5NF)**.

Tóm tắt các mức khái niệm:

- **FD:** một giá trị X xác định một giá trị Y.
- **MVD:** một giá trị X xác định **tập Y độc lập** với những thuộc tính còn lại.
- **Join dependency:** một quan hệ có thể tái dựng chính xác từ phép nối các phép chiếu nhất định; trong trường hợp nhiều hơn hai phép chiếu, cấu trúc có thể phức tạp hơn phân rã MVD hai nhánh.

MVD không tầm thường trong bài này dẫn tới **phân rã thành hai phép chiếu** ghép không mất mát. 5NF xét những phụ thuộc kết nối không giải thích hết chỉ bằng khóa ứng viên và các phân rã theo MVD.

Đối với **DATABASE_FUNDAMENTALS**, điều quan trọng là học cách nhận diện **nhiều sự thật độc lập đang bị tích Descartes khi lưu**. Không cần cố gắng “đạt 5NF” cho mọi bảng nếu chưa tìm thấy phụ thuộc tương ứng và chưa kiểm chứng nghiệp vụ.

### Lợi ích và đánh đổi thực tế của 4NF

| Lợi ích | Đánh đổi/cần chú ý |
| --- | --- |
| Mỗi liên kết độc lập chỉ cần lưu một lần. | Một số màn hình cần `JOIN` hoặc nhiều truy vấn để hiển thị dữ liệu kết hợp. |
| Thêm/xóa một tập không buộc sửa tập còn lại. | Cần xác định rõ loại quan hệ và quy tắc độc lập từ nghiệp vụ. |
| Giảm nguy cơ thiếu tổ hợp trong bảng gộp. | Nếu thật sự có phân công theo từng cặp, tách sai sẽ làm mất thông tin. |
| Các bảng liên kết thường có PK/FK rõ ràng. | Nhiều bảng hơn, cần quản lý migration, chỉ mục và quyền truy cập. |
| Dễ lưu một tập rỗng trong khi tập kia vẫn có dữ liệu. | Báo cáo phải chú ý grain và bội số khi ghép các bảng. |

**Không phân rã theo 4NF chỉ để giảm số hàng bằng mọi giá.** Hãy xác minh hai tập **độc lập** và phép ghép các bảng sau tách có tái hiện được đúng quan hệ gốc hay không.

## 19. Quy trình nhận diện và sửa vi phạm 4NF

Khi thấy bảng có nhiều thuộc tính đa trị, có thể làm theo các bước:

1. **Xác định grain của một hàng:** một bộ ba có phải **một sự kiện phân công thật** hay chỉ là tổ hợp của hai danh sách?
2. **Liệt kê khóa ứng viên:** bộ giá trị nào định danh duy nhất một hàng?
3. **Xác nhận phụ thuộc hàm:** có vi phạm 2NF, 3NF hoặc BCNF trước không?
4. **Tìm các tập đa trị cùng phụ thuộc một scope:** ví dụ giảng viên và sách theo khóa học.
5. **Hỏi về tính độc lập:** việc có giảng viên T01 có ảnh hưởng sách B01 được phép xuất hiện không? Có tổ hợp nào bị cấm?
6. **Phát biểu MVD:** nếu độc lập, thử viết `course_id ↠ instructor_id` và phụ thuộc bù.
7. **Kiểm tra tính không tầm thường:** `Y` có nằm trong `X` hoặc `X∪Y` có bao phủ toàn quan hệ không?
8. **Kiểm tra siêu khóa:** `X` có xác định một hàng duy nhất không? Nếu không, đó là dấu hiệu vi phạm 4NF.
9. **Đề xuất hai phép chiếu:** `R1(X,Y)` và `R2(X,Z)` với khóa/FK thích hợp.
10. **Chứng minh ghép không mất mát theo ràng buộc:** thử tái dựng và tìm bộ giả; không chỉ dựa vào số hàng.
11. **Kiểm thử vòng đời riêng:** thêm/xóa Y không cần thao tác với Z; một tập rỗng có được biểu diễn không?
12. **Đo truy vấn và di chuyển:** kiểm tra báo cáo, chỉ mục, các đường ghi, dữ liệu lịch sử và kế hoạch đối soát.

### Bảng câu hỏi phỏng vấn nghiệp vụ

- “Mọi giảng viên được phép sử dụng mọi sách của khóa học, hay có sách chỉ dành cho một giảng viên?”
- “Nếu thêm giảng viên, có phải tự động liên kết họ với toàn bộ danh sách sách không?”
- “Có thể công bố sách khi chưa phân công giảng viên không?”
- “Việc xóa một sách có làm thay đổi danh sách giảng viên không?”
- “Quan hệ được xác định theo khóa học chung, từng lớp mở hay từng học kỳ?”
- “Các tổ hợp cụ thể có mang thông tin riêng như thời điểm phê duyệt, người giao việc, mức ưu tiên không?”

Nếu câu trả lời cho thấy **mỗi tổ hợp có ý nghĩa riêng**, hãy cân nhắc giữ quan hệ ba ngôi hoặc thực thể liên kết có thuộc tính của chính nó.

## 20. Di chuyển dữ liệu gộp sang hai bảng riêng

Khi chuẩn hóa một hệ thống đã chạy, không chỉ viết `CREATE TABLE` rồi xóa bảng cũ. Quy trình cần kiểm chứng **ý nghĩa** và **tính đầy đủ**.

### 20.1. Phân tích dữ liệu hiện hữu

Đầu tiên, xác nhận bằng nghiệp vụ rằng `course_id ↠ instructor_id` thật sự đúng. Nếu không, không được tiếp tục dùng phép tách thay thế hoàn toàn bộ ba.

Tiếp theo, kiểm tra thiếu tổ hợp bằng truy vấn ở mục 15. Với dữ liệu không đầy đủ, cần hỏi:

- Có phải có **tổ hợp bị quên** do hệ thống nhập liệu trước đây?
- Hay tổ hợp đó **không được phép** về mặt nghiệp vụ (nghĩa là MVD giả định sai)?
- Nếu không có sách hoặc giảng viên, dữ liệu đã được lưu ở nguồn khác chưa?

**Không tự “điền đủ tổ hợp” nếu chưa rõ quy tắc**, vì có thể tạo ra những phân công chưa từng tồn tại.

### 20.2. Tạo bảng mới và chép dữ liệu cặp

Sau khi kiểm tra, có thể dùng:

```sql
INSERT INTO course_instructors (course_id, instructor_id)
SELECT DISTINCT course_id, instructor_id
FROM course_instructor_book_flat;

INSERT INTO course_books (course_id, book_id)
SELECT DISTINCT course_id, book_id
FROM course_instructor_book_flat;
```

Đây là thao tác chuyển đổi minh họa cho một lần nạp vào các bảng đích trống. Trong hệ thống thật cần tính đến thao tác lặp, dữ liệu trùng, giao dịch và các bản ghi mới phát sinh trong lúc chuyển đổi.

### 20.3. Đối soát theo hai tập liên kết

Kiểm tra số lượng `course_id–instructor_id` và `course_id–book_id` ở bảng mới có khớp các phép chiếu khác nhau của bảng cũ. Sau đó, nếu MVD đã được xác nhận và bảng cũ biểu diễn đủ tổ hợp, kiểm tra phép `JOIN` tái tạo đúng bộ ba ban đầu.

Có thể đối chiếu hai chiều bằng các phép tập hợp của SQL; trong PostgreSQL, ví dụ một chiều:

```sql
-- Những bộ ba ở dữ liệu gốc nhưng không tái dựng được.
SELECT course_id, instructor_id, book_id
FROM course_instructor_book_flat

EXCEPT

SELECT ci.course_id, ci.instructor_id, cb.book_id
FROM course_instructors AS ci
JOIN course_books AS cb
  ON cb.course_id = ci.course_id;
```

Cần kiểm tra **chiều ngược** nữa để phát hiện **bộ ba được tái dựng nhưng không có trong dữ liệu cũ**. Nếu giả định MVD đúng và dữ liệu đầy đủ, cả hai chiều phải trống. Tuy nhiên, việc có “bộ ba mới” khi nguồn cũ chưa từng lưu đủ mọi tổ hợp có thể biểu hiện **bất thường từ nguồn**, chứ không tự chứng minh cách phân rã sai.

### 20.4. Chuyển luồng ghi và dừng hai nguồn sự thật

Sau đối soát:

- Điều chỉnh API để thao tác thêm/xóa giảng viên **chỉ cập nhật `course_instructors`**.
- Thao tác thêm/xóa sách **chỉ cập nhật `course_books`**.
- Sửa truy vấn đọc và báo cáo để tránh nhân hàng không cần thiết.
- Kiểm thử quyền truy cập, FK, khóa ghép và những tình huống đồng thời.
- Chuẩn bị phương án khôi phục trước khi loại bỏ bảng gộp cũ.

**Không vận hành ba bảng như ba nguồn dữ liệu độc lập lâu dài** nếu không có cơ chế đồng bộ rõ ràng. Làm như vậy sẽ tạo thêm chính vấn đề dư thừa mà 4NF muốn giảm.

## 21. Những nhầm lẫn phổ biến

| Nhận định dễ sai | Điều đúng cần nhớ |
| --- | --- |
| “Một khóa có nhiều giảng viên ⇒ bảng đó vi phạm 4NF.” | Một liên kết 1–N hoặc N–N hai cột có thể hoàn toàn đạt 4NF; cần MVD **không tầm thường** trong quan hệ xét. |
| “MVD là FD có nhiều giá trị Y.” | MVD là điều kiện **độc lập và hoán đổi tổ hợp**, không chỉ đếm nhiều giá trị. |
| “Nếu đã đạt BCNF thì không thể còn dữ liệu dư.” | Quan hệ vẫn có thể vi phạm 4NF vì MVD không được mô tả bởi FD. |
| “Thấy đủ tổ hợp trong dữ liệu thì chắc chắn có MVD.” | Không; đó có thể là ngẫu nhiên. MVD phải đúng trong **mọi trạng thái hợp lệ** theo nghiệp vụ. |
| “Hễ có ba FK thì phải tách thành hai bảng.” | Sai; một quan hệ ba ngôi có thể chứa **sự kiện phân công thực** không được phép tách. |
| “Sau khi tách, `JOIN` sinh nhiều hàng nghĩa là chuẩn hóa thất bại.” | Không nhất thiết; phép `JOIN` có thể tái dựng **tích tổ hợp hợp lệ** khi cần, còn lưu trữ không phải nhân dữ liệu. |
| “Khóa chính ba cột bảo đảm MVD.” | PK chỉ ngăn bộ ba trùng; không bắt buộc **mọi tổ hợp hợp lệ** phải có. |
| “Có thể dùng `NULL` để biểu diễn tập đa trị rỗng trong bảng gộp.” | Thường nên lưu tập liên kết ở **bảng riêng**, cho phép không có hàng của tập ấy. |
| “`COUNT(*)` sau hai `JOIN` luôn đếm đúng số giảng viên.” | `JOIN` hai tập đa trị có thể nhân hàng \(m\times n\). Cần đếm đúng grain hoặc tổng hợp riêng. |
| “Tách bảng là đủ cho mọi yêu cầu.” | Vẫn phải thiết kế PK/FK, tenant, lịch sử, trạng thái, giao dịch, truy vấn và kiểm soát truy cập. |

## 22. Bài tập tự kiểm tra

### Bài 1 — Đếm tổ hợp

Một khóa C10 có **4 giảng viên** và **5 sách**, hai tập độc lập và đều không rỗng. Nếu lưu bảng `(course_id, instructor_id, book_id)` đầy đủ thì có bao nhiêu hàng cho C10? Sau khi tách thành hai bảng liên kết, có bao nhiêu hàng?

**Gợi ý:** Bảng gộp có \(4\times5=20\) hàng. Hai bảng liên kết có tổng \(4+5=9\) hàng. Chưa tính các bản ghi của thực thể khóa học, giảng viên, sách.

### Bài 2 — MVD hay FD?

C01 có giảng viên T01 và T02, cùng dùng hai sách B01 và B02. Theo quy tắc hai danh sách độc lập, `course_id → instructor_id` và `course_id ↠ instructor_id` đúng hay sai?

**Gợi ý:** FD **sai** vì C01 có hai giảng viên. MVD **đúng** theo giả định độc lập và đủ mọi tổ hợp.

### Bài 3 — Nhận diện MVD tầm thường

Trong bảng `R(course_id, instructor_id)`, phụ thuộc `course_id ↠ instructor_id` có phải là lý do khiến bảng vi phạm 4NF?

**Gợi ý:** **Không.** MVD này **tầm thường** vì hai nhóm thuộc tính bao phủ toàn bộ `R`.

### Bài 4 — BCNF nhưng chưa đạt 4NF

Quan hệ `R(Course, Instructor, Book)` có PK cả ba cột, không có FD không tầm thường nào khác, và `Course ↠ Instructor` đúng. `Course` không phải siêu khóa. Quan hệ đạt BCNF và 4NF không?

**Gợi ý:** Có thể **đạt BCNF**, nhưng **không đạt 4NF** vì tồn tại MVD không tầm thường với vế trái không phải siêu khóa.

### Bài 5 — Điều kiện hoán đổi

Có hai hàng:

```text
(C01, T01, B01)
(C01, T02, B02)
```

Nếu MVD `course_id ↠ instructor_id` đúng, còn thiếu những bộ ba nào?

**Gợi ý:** Phải có `(C01, T01, B02)` và `(C01, T02, B01)`.

### Bài 6 — Phân rã có thể tạo bộ giả

Một lớp chỉ cho T01 dạy bằng B01 và T02 dạy bằng B02. Có nên thay bảng phân công `(class_id, instructor_id, book_id)` bằng hai bảng `class_instructors` và `class_books` rồi `JOIN` lại để biết ai dùng sách nào?

**Gợi ý:** **Không** nếu cần bảo toàn **phân công cụ thể**; `JOIN` sẽ tạo thêm cặp T01–B02 và T02–B01 chưa được giao.

### Bài 7 — Một tập rỗng

Khóa C01 đã có giảng viên T01 nhưng chưa chọn sách. Thiết kế nào dễ biểu diễn đúng: một bảng ba cột với cả ba FK `NOT NULL` hay hai bảng liên kết riêng?

**Gợi ý:** Hai bảng riêng. `course_instructors` có `(C01,T01)`, còn `course_books` không có hàng C01.

### Bài 8 — Đếm sau `JOIN`

C01 có 3 giảng viên và 2 sách. `JOIN` hai bảng liên kết theo `course_id` cho bao nhiêu hàng? `COUNT(ci.instructor_id)` ngay trên kết quả `JOIN` có trả đúng 3 giảng viên không?

**Gợi ý:** `JOIN` có 6 hàng. `COUNT(ci.instructor_id)` trả 6, **không phải** 3. Dùng `COUNT(DISTINCT ci.instructor_id)` hoặc đếm ở bảng `course_instructors` trước khi ghép.

### Bài 9 — Tại sao ràng buộc PK chưa đủ?

Bảng `course_instructor_book_flat` có PK ba cột. Nếu xóa một tổ hợp giữa giảng viên và sách, DBMS có tự từ chối vì MVD bị phá vỡ không?

**Gợi ý:** **Không.** PK chỉ cấm các bộ ba trùng; điều kiện “đủ mọi tổ hợp” là một quy tắc khác và không tự được PK thực thi.

### Bài 10 — Phụ thuộc theo học kỳ

Danh sách sách và giảng viên chỉ độc lập **trong từng đợt mở lớp**, không phải trên toàn bộ chương trình khóa học. Vế trái MVD nên dựa vào `course_id` hay `offering_id`?

**Gợi ý:** Dựa vào **`offering_id`** (hoặc khóa tổ hợp nhận diện đúng đợt mở lớp). Chọn sai scope làm trộn giảng viên và sách của các đợt khác nhau.

### Bài 11 — Ví dụ kỹ năng và ngôn ngữ

Một nhân viên có 2 kỹ năng và 3 ngôn ngữ. Doanh nghiệp chỉ quản lý hai **danh sách độc lập**, không quản lý “dùng kỹ năng bằng ngôn ngữ nào”. Hãy thiết kế bảng liên kết.

**Gợi ý:** `employee_skills(employee_id, skill_id)` và `employee_languages(employee_id, language_id)` với PK ghép trên từng cặp và FK đến thực thể liên quan.

### Bài 12 — Có cần luôn phân rã?

Một bảng `teaching_assignments(course_id, instructor_id, book_id, assigned_at)` ghi thời điểm **giảng viên được phân công dùng cuốn sách cụ thể**. Có nên tự động chia thành `course_instructors` và `course_books` không?

**Gợi ý:** **Không.** `assigned_at` và bộ ba có thể mô tả **một sự kiện có danh tính riêng**; hai phép chiếu không bảo toàn việc ai được giao sách nào và khi nào. Cần phân tích quan hệ thực trước khi quyết định.

---

**Ghi nhớ:** **Phụ thuộc đa trị `X ↠ Y`** diễn tả việc **tập Y cho mỗi X độc lập với phần thuộc tính còn lại**, qua điều kiện hoán đổi các tổ hợp. **4NF** yêu cầu với mọi MVD **không tầm thường**, vế trái phải là **siêu khóa**. Khi một bảng ghép hai danh sách độc lập thành \(m\times n\) bộ ba, phân rã thành **hai bảng liên kết** thường giảm dư thừa và bất thường thêm–xóa, đồng thời cho phép ghép không mất mát theo MVD. Nhưng nếu các bộ ba biểu diễn **những phân công thực tế có quan hệ với nhau**, phân rã máy móc sẽ tạo **bộ giả** và làm mất thông tin nghiệp vụ. Hãy xác nhận **tính độc lập, grain, phạm vi và vòng đời** trước khi áp dụng 4NF.
