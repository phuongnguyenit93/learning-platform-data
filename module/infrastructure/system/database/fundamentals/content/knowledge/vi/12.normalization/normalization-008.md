# Dạng chuẩn Boyce–Codd (BCNF) và quan hệ với khóa ứng viên

Giả sử một trường đào tạo lưu thông tin **sinh viên – học phần – giảng viên** trong một bảng. Mỗi sinh viên đăng ký một học phần với một giảng viên; đồng thời, theo quy tắc của hệ thống giả định, **mỗi giảng viên chỉ phụ trách đúng một học phần**. Khi hàng trăm sinh viên cùng học với một giảng viên, mã học phần sẽ lặp lại rất nhiều lần. Nếu tên hoặc mã học phần mà giảng viên phụ trách bị sửa không đồng bộ, cơ sở dữ liệu có thể tự mâu thuẫn.

Chuẩn hóa dữ liệu nghiên cứu cách phân rã bảng để giảm các **bất thường khi thêm, sửa, xóa** (*insertion, update, deletion anomalies*) dựa trên các **phụ thuộc hàm** (*functional dependencies*, FD). Trong đó, **dạng chuẩn Boyce–Codd (Boyce–Codd Normal Form, BCNF)** đưa ra một yêu cầu mạnh: mọi thuộc tính hoặc nhóm thuộc tính **xác định một cách không tầm thường** thuộc tính khác phải là **siêu khóa** của quan hệ.

Bài học thuộc chương **Chuẩn hóa dữ liệu** trong học phần **DATABASE_FUNDAMENTALS**. BCNF kết nối chặt chẽ với mô hình quan hệ, khóa ứng viên, khóa chính, ràng buộc toàn vẹn, cấu trúc bảng và truy vấn SQL. Hiểu BCNF cũng giúp cân nhắc giữa tính đúng đắn của dữ liệu, khả năng kiểm tra constraint, chi phí JOIN và nhu cầu vận hành.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **phụ thuộc hàm**, **vế xác định (determinant)**, **siêu khóa**, **khóa ứng viên** và **thuộc tính khóa (prime attribute)**.
2. Tính **bao đóng thuộc tính** để kiểm tra siêu khóa và tìm khóa ứng viên từ tập phụ thuộc hàm.
3. Phát biểu chính xác điều kiện BCNF và phân biệt với **dạng chuẩn thứ ba (3NF)**.
4. Nhận diện một quan hệ **đạt 3NF nhưng không đạt BCNF**, kể cả khi tất cả thuộc tính đều nằm trong một khóa ứng viên nào đó.
5. Thực hiện phân rã BCNF, giải thích **phân rã không mất mát thông tin (lossless join)** và **bảo toàn phụ thuộc hàm (dependency preservation)**.
6. Nhận biết trường hợp phân rã BCNF làm **mất khả năng kiểm tra một phụ thuộc bằng ràng buộc trên từng bảng riêng lẻ**.
7. Đọc ví dụ PostgreSQL và lựa chọn giữa BCNF, 3NF hoặc mô hình nghiệp vụ khác khi thiết kế hệ thống.

## 2. Vì sao cần BCNF?

Xét quan hệ gồm ba thuộc tính:

~~~text
DANG_KY(SinhVien, HocPhan, GiangVien)
~~~

Giả sử nghiệp vụ quy định đồng thời:

- Một sinh viên trong một học phần được phân công **đúng một** giảng viên: `(SinhVien, HocPhan) → GiangVien`.
- Mỗi giảng viên phụ trách **chỉ một** học phần trong phạm vi bảng này: `GiangVien → HocPhan`.
- Một học phần **có thể** do nhiều giảng viên giảng dạy; mỗi giảng viên có thể dạy nhiều sinh viên.

Dữ liệu minh họa:

| SinhVien | HocPhan | GiangVien |
|---|---|---|
| SV01 | DB101 | GV01 |
| SV02 | DB101 | GV01 |
| SV03 | DB101 | GV01 |
| SV01 | ALG101 | GV03 |
| SV04 | DB101 | GV02 |

Trong bảng này, `GiangVien → HocPhan` khiến học phần mà `GV01` phụ trách được nhắc lại ba lần. Hệ quả:

| Bất thường | Tình huống | Rủi ro |
|---|---|---|
| **Sửa (update)** | Chuyển GV01 sang dạy học phần khác. | Phải sửa tất cả dòng có GV01; nếu bỏ sót sẽ có một giảng viên gắn với hai học phần trái quy tắc. |
| **Thêm (insert)** | Trường có GV05 phụ trách SEC101 nhưng chưa có sinh viên đăng ký. | Không thể ghi riêng sự kiện “GV05 phụ trách SEC101” vào bảng đăng ký mà không tạo bản ghi đăng ký giả. |
| **Xóa (delete)** | Xóa lượt đăng ký cuối cùng của GV03. | Có thể mất luôn thông tin rằng GV03 phụ trách ALG101. |

Nguyên nhân là **một sự kiện về giảng viên và học phần** được lưu lặp trong bảng chuyên lưu **lượt đăng ký của sinh viên**. BCNF giúp nhận diện phụ thuộc `GiangVien → HocPhan` để tách thông tin phù hợp.

> **Quan trọng:** các phụ thuộc hàm ở trên là **giả định nghiệp vụ của bài toán**, không phải quy luật chung của trường học. Nếu một giảng viên được dạy nhiều học phần trong cùng phạm vi, `GiangVien → HocPhan` **không đúng**, và phân tích khóa/BCNF phải làm lại.

## 3. Nền tảng: phụ thuộc hàm, siêu khóa và khóa ứng viên

### 3.1. Phụ thuộc hàm X → Y có nghĩa gì?

Cho lược đồ quan hệ `R` và hai tập thuộc tính `X`, `Y` của `R`. Ký hiệu:

\[
X \rightarrow Y
\]

có nghĩa: trong **mọi trạng thái dữ liệu hợp lệ theo quy tắc nghiệp vụ**, nếu hai dòng có cùng giá trị ở **toàn bộ thuộc tính X**, thì chúng phải có cùng giá trị ở **toàn bộ thuộc tính Y**.

Ví dụ:

~~~text
MaSinhVien → HoTen, NgaySinh
MaHang     → TenHang, DonViTinh
(MaDon, SoDong) → MaHang, SoLuong, DonGia
~~~

Các phụ thuộc trên chỉ đúng nếu hệ thống **định nghĩa** mã sinh viên, mã hàng và số dòng theo những quy tắc ấy. Một tên như `MaHang` không tự bảo đảm giá trị duy nhất nếu doanh nghiệp cho phép trùng mã theo cửa hàng.

**Vế trái `X`** được gọi là **determinant** – nhóm thuộc tính xác định. Một determinant có thể là **khóa** hoặc **không phải khóa**. Chính sự khác nhau này là trọng tâm của BCNF.

### 3.2. Phụ thuộc tầm thường và không tầm thường

FD `X → Y` là **tầm thường (trivial)** nếu `Y ⊆ X`:

~~~text
(SinhVien, HocPhan) → SinhVien
(A, B) → A
~~~

Các FD này đúng theo định nghĩa, không tạo vấn đề BCNF.

FD `X → Y` là **không tầm thường** nếu có ít nhất một thuộc tính của `Y` không thuộc `X`:

~~~text
GiangVien → HocPhan
(SinhVien, HocPhan) → GiangVien
~~~

Với FD có nhiều thuộc tính ở vế phải, có thể xét từng thuộc tính `X → A`. Khi kiểm tra BCNF, điều quan trọng là có **một phụ thuộc không tầm thường với determinant không phải siêu khóa** hay không.

### 3.3. Siêu khóa (superkey)

Một tập thuộc tính `K` là **siêu khóa** của quan hệ `R` nếu giá trị trên `K` có thể nhận diện duy nhất một dòng trong **mọi trạng thái hợp lệ**. Theo ngôn ngữ FD:

\[
K \rightarrow R
\]

nghĩa là `K` xác định được toàn bộ các thuộc tính của `R`.

Ví dụ quan hệ `SAN_PHAM(ProductId, SKU, TenSanPham)` với giả định `ProductId` duy nhất:

- `{ProductId}` là siêu khóa.
- `{ProductId, TenSanPham}` cũng là siêu khóa, dù có thêm thuộc tính **dư**.
- `{TenSanPham}` không nhất thiết là siêu khóa vì nhiều sản phẩm có thể cùng tên.

Một sai lầm thường gặp là cho rằng BCNF yêu cầu **mọi vế trái của FD đều phải là khóa ứng viên**. Điều kiện đúng là **siêu khóa**; siêu khóa được phép chứa thuộc tính dư.

### 3.4. Khóa ứng viên (candidate key)

**Khóa ứng viên** là **siêu khóa tối thiểu**: bỏ đi bất kỳ thuộc tính nào của nó thì nhóm thuộc tính còn lại không còn là siêu khóa.

Ví dụ:

~~~text
R(A, B, C)
FD: A → B, C
~~~

`{A}` là một khóa ứng viên; `{A, B}` là siêu khóa nhưng không tối thiểu, do chỉ cần `A`.

Một quan hệ có thể có **nhiều khóa ứng viên**. Chỉ **một** trong số chúng thường được chọn làm **khóa chính (PRIMARY KEY)**; những khóa ứng viên còn lại cần được bảo vệ bằng các ràng buộc phù hợp, chẳng hạn `UNIQUE` và `NOT NULL` trong SQL.

**Thuộc tính khóa (prime attribute)** là thuộc tính thuộc **ít nhất một khóa ứng viên**. Thuộc tính không nằm trong khóa ứng viên nào là **non-prime**. Khái niệm prime quan trọng khi phân biệt **3NF** với **BCNF**.

## 4. Tính bao đóng thuộc tính để tìm khóa

### 4.1. Bao đóng X⁺

**Bao đóng của tập thuộc tính X** theo tập FD `F`, ký hiệu `X⁺`, là tập tất cả thuộc tính có thể suy ra từ `X` nhờ các FD trong `F`.

Quy trình tính:

1. Bắt đầu với `X⁺ = X`.
2. Tìm FD `U → V` mà tất cả thuộc tính của `U` đã nằm trong `X⁺`.
3. Thêm các thuộc tính `V` vào `X⁺`.
4. Lặp lại đến khi không thêm được thuộc tính mới.

Nếu `X⁺` chứa **mọi thuộc tính của R**, `X` là **siêu khóa**. Muốn biết `X` có là **khóa ứng viên**, tiếp tục kiểm tra tính **tối thiểu**.

### 4.2. Ví dụ chi tiết với quan hệ đăng ký

Đặt tên ngắn:

~~~text
R(S, C, I)
S = SinhVien
C = HocPhan
I = GiangVien

F = {
    (S, C) → I,
    I → C
}
~~~

**Bao đóng của `{I}`:**

~~~text
I⁺ = {I}
I → C  => I⁺ = {I, C}
Không suy ra được S.
~~~

Vậy `{I}` **không phải siêu khóa**.

**Bao đóng của `{S, C}`:**

~~~text
{S, C}⁺ = {S, C}
(S, C) → I  => {S, C}⁺ = {S, C, I}
~~~

Vì bao đóng chứa toàn bộ `R` và `S` riêng, `C` riêng đều không xác định toàn bộ `R`, `{S, C}` là **khóa ứng viên**.

**Bao đóng của `{S, I}`:**

~~~text
{S, I}⁺ = {S, I}
I → C  => {S, I}⁺ = {S, I, C}
~~~

`{S, I}` cũng là **khóa ứng viên**, vì bỏ `S` hoặc `I` sẽ không còn xác định đủ thuộc tính.

Kết quả:

| Tập thuộc tính | Bao đóng | Vai trò |
|---|---|---|
| `{S}` | `{S}` | Không phải siêu khóa. |
| `{C}` | `{C}` | Không phải siêu khóa. |
| `{I}` | `{I, C}` | Không phải siêu khóa. |
| `{S, C}` | `{S, C, I}` | **Khóa ứng viên**. |
| `{S, I}` | `{S, C, I}` | **Khóa ứng viên**. |
| `{C, I}` | `{C, I}` | Không phải siêu khóa. |
| `{S, C, I}` | `{S, C, I}` | Siêu khóa nhưng **không tối thiểu**. |

Hai khóa ứng viên là `{S, C}` và `{S, I}`. Cả ba thuộc tính `S`, `C`, `I` đều là **prime** vì mỗi thuộc tính có mặt trong ít nhất một khóa ứng viên.

**Điểm then chốt:** `I → C` là FD hợp lệ nhưng `I` **không** phải siêu khóa. Vì vậy, đây là một vi phạm BCNF, dù `C` là thành viên của khóa ứng viên.

## 5. Phát biểu chính xác điều kiện BCNF

Một lược đồ quan hệ `R` đạt **BCNF** đối với tập phụ thuộc hàm `F` nếu với **mọi** FD không tầm thường `X → Y` được suy ra từ `F`, **`X` là siêu khóa của `R`**.

Có thể phát biểu ngắn:

> **BCNF: Mọi determinant của một phụ thuộc hàm không tầm thường phải là siêu khóa.**

Khi xét từng FD `X → A`, hãy làm lần lượt:

1. FD có **không tầm thường** không? Nếu `A ∈ X` thì FD đơn thuộc tính này là tầm thường, không gây vi phạm.
2. Tính `X⁺` theo các FD nghiệp vụ.
3. `X⁺` có bao trùm mọi thuộc tính của `R` không?
4. Nếu **không**, `X → A` vi phạm BCNF. Nếu **có**, FD đó thỏa điều kiện BCNF.

Ví dụ:

~~~text
R(A, B, C)
F: A → B, C
~~~

`A` là khóa ứng viên, nên mọi FD không tầm thường ở dạng có vế trái `A` hoặc một siêu khóa chứa `A` đều thỏa BCNF. Nếu không có phụ thuộc nghiệp vụ khác vi phạm, `R` đạt BCNF.

Ngược lại:

~~~text
R(A, B, C)
F: A → B,  B → C
~~~

`A⁺ = {A, B, C}` nên `A` là khóa ứng viên. Nhưng `B⁺ = {B, C}` không chứa `A`; do đó `B → C` vi phạm BCNF.

BCNF là **tính chất của lược đồ cùng các phụ thuộc hàm dự kiến trong mọi trạng thái hợp lệ**, không phải thuộc tính có thể khẳng định chỉ bằng cách nhìn vào tên bảng, khóa chính đã khai báo hoặc vài dòng dữ liệu hiện tại.

## 6. BCNF khác dạng chuẩn thứ ba (3NF) ở đâu?

### 6.1. Đối chiếu định nghĩa

Giả sử quan hệ đã có các giá trị thuộc tính nguyên tử theo cách hiểu của mô hình và ta đang xét phụ thuộc hàm.

Với mọi FD không tầm thường `X → A`, trong đó `A` là **một thuộc tính**:

- **3NF:** chấp nhận nếu **`X` là siêu khóa** **hoặc** **`A` là thuộc tính prime** (thuộc ít nhất một khóa ứng viên).
- **BCNF:** chấp nhận **chỉ nếu `X` là siêu khóa**. Không có ngoại lệ vì thuộc tính vế phải là prime.

| Tiêu chí | 3NF | BCNF |
|---|---|---|
| Kiểm tra dựa trên | Các FD, siêu khóa, thuộc tính prime. | Các FD và siêu khóa. |
| FD không tầm thường có determinant là siêu khóa | Hợp lệ. | Hợp lệ. |
| FD không tầm thường có determinant không phải siêu khóa, nhưng vế phải là prime | **Có thể hợp lệ**. | **Vi phạm**. |
| Mức độ hạn chế dư thừa do FD | Mạnh, nhưng có ngoại lệ cho thuộc tính prime. | Mạnh hơn 3NF đối với FD. |
| Phân rã có luôn đồng thời không mất mát và bảo toàn mọi FD? | Có thuật toán tổng hợp 3NF tạo phân rã không mất mát, bảo toàn FD. | Phân rã BCNF không mất mát có thể **không bảo toàn FD**. |

Mỗi quan hệ đạt BCNF đều đạt 3NF theo định nghĩa FD ở trên, nhưng điều ngược lại **không đúng**.

### 6.2. Ví dụ “3NF nhưng không BCNF”

Trở lại `R(S, C, I)` với:

~~~text
(S, C) → I
I → C
~~~

Khóa ứng viên:

~~~text
{S, C}
{S, I}
~~~

Xét từng FD:

| FD | Determinant là siêu khóa? | Vế phải là prime? | 3NF | BCNF |
|---|---|---|---|---|
| `(S,C) → I` | **Có** | Có | Đạt | Đạt |
| `I → C` | **Không** | **Có** | **Đạt** | **Vi phạm** |

Vì mọi thuộc tính `S`, `C`, `I` đều là prime trong ví dụ, quan hệ có thể đạt **3NF**. Nhưng `I → C` vẫn vi phạm BCNF vì một giảng viên không định danh được duy nhất dòng đăng ký: nhiều sinh viên có thể cùng học với giảng viên ấy.

**Đây là điểm khác biệt quan trọng nhất:** BCNF không miễn trừ một determinant không phải siêu khóa chỉ vì thuộc tính mà nó xác định nằm trong một khóa ứng viên khác.

### 6.3. Vì sao ngoại lệ của 3NF vẫn hữu ích?

Một phép phân rã về BCNF có thể làm khó việc kiểm tra **tất cả phụ thuộc hàm** chỉ bằng các ràng buộc của từng bảng. 3NF có thể chấp nhận một lượng dư thừa có kiểm soát để **giữ các phụ thuộc gần nhau** và hỗ trợ thực thi bằng khóa/ràng buộc thích hợp.

Đó không phải là lý do bỏ qua BCNF, mà là một **đánh đổi thiết kế**: giảm dư thừa và bất thường khi cập nhật **so với** khả năng thực thi ràng buộc mà không cần kiểm tra liên bảng phức tạp.

## 7. Phân rã quan hệ thành BCNF: ví dụ từng bước

### 7.1. Chọn phụ thuộc vi phạm

Quan hệ ban đầu:

~~~text
R(SinhVien, HocPhan, GiangVien)
F = {
    (SinhVien, HocPhan) → GiangVien,
    GiangVien → HocPhan
}
~~~

FD vi phạm là:

~~~text
GiangVien → HocPhan
~~~

Vì `GiangVien⁺ = {GiangVien, HocPhan}`, chưa xác định được `SinhVien`, nên `GiangVien` **không phải siêu khóa**.

### 7.2. Tách thành hai quan hệ

Với FD vi phạm `X → Y`, một bước phân rã BCNF thường dùng:

\[
R_1 = X \cup Y,\qquad R_2 = R - (Y - X)
\]

Các tập thuộc tính trong công thức mang ý nghĩa **phép hợp và hiệu tập hợp**, không phải phép toán trên các giá trị dữ liệu.

Áp dụng `X = {GiangVien}` và `Y = {HocPhan}`:

~~~text
R1(GiangVien, HocPhan)
R2(SinhVien, GiangVien)
~~~

Ý nghĩa:

- `R1` lưu sự kiện **giảng viên phụ trách học phần nào**.
- `R2` lưu sự kiện **sinh viên được phân công cho giảng viên nào**.
- Thuộc tính chung của hai quan hệ là `GiangVien`.

Sơ đồ:

~~~mermaid
flowchart TD
    A["R(SinhVien, HocPhan, GiangVien)"] --> B{"FD vi phạm BCNF:<br/>GiangVien → HocPhan"}
    B --> C["R1(GiangVien, HocPhan)<br/>PK: GiangVien"]
    B --> D["R2(SinhVien, GiangVien)<br/>PK: SinhVien + GiangVien"]
    C --> E["JOIN qua GiangVien"]
    D --> E
~~~

Với tập FD đã giả định, `R1` có khóa ứng viên `GiangVien`, còn `R2` có khóa ứng viên `(SinhVien, GiangVien)`. Nếu không có các FD khác bị bỏ sót, **cả hai đạt BCNF**.

### 7.3. Minh họa dữ liệu sau phân rã

**R1 – PHAN_CONG_GIANG_VIEN**

| GiangVien | HocPhan |
|---|---|
| GV01 | DB101 |
| GV02 | DB101 |
| GV03 | ALG101 |

**R2 – SINH_VIEN_GIANG_VIEN**

| SinhVien | GiangVien |
|---|---|
| SV01 | GV01 |
| SV02 | GV01 |
| SV03 | GV01 |
| SV01 | GV03 |
| SV04 | GV02 |

Để khôi phục những bộ dữ liệu đăng ký ban đầu, nối theo giảng viên:

~~~sql
SELECT
    a.student_id,
    t.course_code,
    a.instructor_id
FROM student_instructors AS a
JOIN instructor_courses AS t
  ON t.instructor_id = a.instructor_id;
~~~

Trong ví dụ, câu lệnh SQL giả định hai bảng được tạo theo mục 9. Kết quả JOIN có thể khôi phục các dòng ban đầu mà không phải lặp `course_code` cho từng sinh viên.

## 8. Hai tính chất phân rã phải phân biệt

### 8.1. Phân rã không mất mát thông tin (lossless join)

Một phân rã `R → (R1, R2)` là **không mất mát** nếu với **mọi quan hệ R hợp lệ** thỏa các FD, khi chiếu dữ liệu R lên R1 và R2 rồi nối tự nhiên (natural join), ta thu lại **đúng R**, không sinh thêm bộ giả (*spurious tuples*) và không làm mất bộ.

Với phân rã nhị phân theo FD, một điều kiện đủ và cũng là điều kiện đặc trưng theo tập FD là:

\[
(R_1 \cap R_2) \rightarrow R_1
\quad\text{hoặc}\quad
(R_1 \cap R_2) \rightarrow R_2
\]

Trong ví dụ:

~~~text
R1 ∩ R2 = {GiangVien}
GiangVien → {GiangVien, HocPhan} = R1
~~~

Vì vậy, phân rã là **không mất mát** theo FD đã cho. Cùng một giảng viên luôn tương ứng một học phần, nên JOIN không tạo ra học phần “tự do lựa chọn” cho giảng viên đó.

**Đừng suy luận ngược:** một phép JOIN tình cờ trả về đúng dữ liệu mẫu không chứng minh phân rã không mất mát với **mọi dữ liệu hợp lệ**. Phải dựa trên khóa và FD nghiệp vụ.

### 8.2. Bảo toàn phụ thuộc hàm (dependency preservation)

Một phân rã **bảo toàn phụ thuộc** nếu có thể suy ra mọi FD của quan hệ gốc từ **tập hợp các FD được chiếu và thực thi trên từng quan hệ con**, không cần nối nhiều bảng để kiểm tra.

Trong ví dụ:

- `GiangVien → HocPhan` được bảo toàn ngay trong `R1`.
- `(SinhVien, GiangVien)` là khóa của `R2`.
- Nhưng `(SinhVien, HocPhan) → GiangVien` **không còn được bảo toàn chỉ từ các FD nội bộ của R1 và R2**.

Tại sao? Giả sử `R1` cho phép **hai giảng viên khác nhau phụ trách cùng học phần**:

~~~text
R1:
GV01 → DB101
GV02 → DB101
~~~

Và `R2` chứa:

~~~text
R2:
SV01 → GV01
SV01 → GV02
~~~

Mỗi bảng con vẫn có thể hợp lệ theo khóa và FD nội bộ của nó. Nhưng JOIN tạo:

~~~text
(SV01, DB101, GV01)
(SV01, DB101, GV02)
~~~

Hai dòng có cùng `(SinhVien, HocPhan)` nhưng **khác GiangVien**, vi phạm phụ thuộc của quan hệ gốc:

~~~text
(SinhVien, HocPhan) → GiangVien
~~~

Kết luận:

> **Không mất mát** không đồng nghĩa với **bảo toàn mọi phụ thuộc hàm**.

Đối với các trạng thái gốc hợp lệ, phân rã không mất mát vẫn cho phép khôi phục đúng dữ liệu. Vấn đề ở đây là sau phân rã, **những trạng thái mới được các bảng con chấp nhận** có thể JOIN thành một quan hệ **vi phạm quy tắc gốc** nếu không có cơ chế kiểm tra bổ sung.

### 8.3. BCNF không bảo đảm cả hai tính chất cùng lúc

Thuật toán phân rã BCNF dựa trên các FD vi phạm có thể được thiết kế để giữ tính **lossless** ở mỗi bước. Tuy nhiên, **không phải mọi lược đồ và tập FD đều có phân rã BCNF vừa không mất mát vừa bảo toàn toàn bộ FD**.

Đây là khác biệt thực tiễn quan trọng so với phương pháp tổng hợp về 3NF: có thể xây dựng **phân rã 3NF không mất mát và bảo toàn phụ thuộc hàm**. Khi chọn BCNF, người thiết kế cần đánh giá liệu những FD không được bảo toàn có thể kiểm soát bằng cách khác hay không.

## 9. Thực hành PostgreSQL và giới hạn của constraint

Các ví dụ SQL sau dùng **PostgreSQL** và chủ ý là những phiên bản thiết kế minh họa. Hành vi về `NULL`, `UNIQUE`, khóa ngoại nhiều cột và cú pháp có thể khác giữa các DBMS.

### 9.1. Phương án BCNF: hai bảng tách biệt

~~~sql
-- Quy tắc: một giảng viên phụ trách đúng một học phần.
CREATE TABLE instructor_courses (
    instructor_id TEXT PRIMARY KEY,
    course_code   TEXT NOT NULL
);

-- Quy tắc nội bộ: một cặp sinh viên–giảng viên
-- chỉ xuất hiện một lần.
CREATE TABLE student_instructors (
    student_id    TEXT NOT NULL,
    instructor_id TEXT NOT NULL
                  REFERENCES instructor_courses(instructor_id),
    CONSTRAINT pk_student_instructors
        PRIMARY KEY (student_id, instructor_id)
);

INSERT INTO instructor_courses (instructor_id, course_code)
VALUES ('GV01', 'DB101'),
       ('GV02', 'DB101'),
       ('GV03', 'ALG101');

INSERT INTO student_instructors (student_id, instructor_id)
VALUES ('SV01', 'GV01'),
       ('SV02', 'GV01'),
       ('SV03', 'GV01'),
       ('SV01', 'GV03'),
       ('SV04', 'GV02');
~~~

Giờ có thể thêm một giảng viên mới chưa có sinh viên:

~~~sql
INSERT INTO instructor_courses (instructor_id, course_code)
VALUES ('GV05', 'SEC101');
~~~

Đó là một cải thiện so với bảng gộp: thông tin phân công học phần **không phụ thuộc vào sự tồn tại của lượt đăng ký**.

Tuy nhiên, câu sau vẫn được chấp nhận trong phương án này:

~~~sql
INSERT INTO student_instructors (student_id, instructor_id)
VALUES ('SV01', 'GV02');
~~~

Vì GV01 và GV02 đều phụ trách DB101, sau khi JOIN thì SV01 có **hai giảng viên cho cùng học phần DB101**. Điều này vi phạm giả định mỗi cặp sinh viên–học phần có đúng một giảng viên, mặc dù cả **PRIMARY KEY** và **FOREIGN KEY** của các bảng con đều được đáp ứng.

Để ngăn điều đó, thiết kế BCNF phải bổ sung **quy tắc kiểm tra vượt qua một bảng**, hoặc xem lại mô hình nghiệp vụ. Không được kết luận “đã BCNF nên mọi ràng buộc gốc tự được bảo đảm”.

### 9.2. Phương án giữ phụ thuộc trong bảng đăng ký

Một phương án khác là giữ ba thuộc tính trên mỗi dòng đăng ký, đồng thời dùng bảng ánh xạ giảng viên–học phần để bảo đảm một giảng viên không bị ghi với hai học phần khác nhau.

Sử dụng lại `instructor_courses` từ mục 9.1, trước hết khai báo mục tiêu khóa ngoại ghép:

~~~sql
-- PostgreSQL yêu cầu cặp cột được tham chiếu có
-- khóa UNIQUE/PRIMARY KEY hoặc chỉ mục UNIQUE phù hợp.
-- UNIQUE dưới đây dư về tính duy nhất nếu instructor_id
-- đã là PRIMARY KEY, nhưng phục vụ FK ghép.
ALTER TABLE instructor_courses
ADD CONSTRAINT uq_instructor_courses_instructor_course
UNIQUE (instructor_id, course_code);

CREATE TABLE enrollments_3nf (
    student_id    TEXT NOT NULL,
    course_code   TEXT NOT NULL,
    instructor_id TEXT NOT NULL,

    CONSTRAINT pk_enrollments_3nf
        PRIMARY KEY (student_id, course_code),

    CONSTRAINT fk_enrollments_3nf_instructor_course
        FOREIGN KEY (instructor_id, course_code)
        REFERENCES instructor_courses(instructor_id, course_code)
);
~~~

Với các ràng buộc này:

- **`PRIMARY KEY(student_id, course_code)`** kiểm soát phụ thuộc `(SinhVien, HocPhan) → GiangVien` trong bảng đăng ký.
- **`instructor_courses.instructor_id` là PRIMARY KEY** nên `GiangVien → HocPhan` được biểu diễn trong bảng phân công.
- **Khóa ngoại ghép** bảo đảm cặp `(instructor_id, course_code)` trên một đăng ký khớp với phân công đã biết.

~~~sql
INSERT INTO enrollments_3nf
    (student_id, course_code, instructor_id)
VALUES ('SV01', 'DB101', 'GV01');

-- Thất bại vì cặp sinh viên–học phần đã tồn tại.
INSERT INTO enrollments_3nf
    (student_id, course_code, instructor_id)
VALUES ('SV01', 'DB101', 'GV02');

-- Thất bại vì GV03 được ghi nhận dạy ALG101,
-- không phải DB101.
INSERT INTO enrollments_3nf
    (student_id, course_code, instructor_id)
VALUES ('SV05', 'DB101', 'GV03');
~~~

Đây là một **phương án vật lý** để hỗ trợ kiểm soát nghiệp vụ trong SQL. Nếu xét riêng quan hệ `enrollments_3nf(S,C,I)` cùng các FD gốc, nó **vẫn không đạt BCNF** vì `I → C` với `I` không phải siêu khóa; việc bổ sung bảng ánh xạ không làm đổi định nghĩa BCNF của quan hệ ba thuộc tính.

Hệ quả là thông tin học phần vẫn được lặp trong các dòng `enrollments_3nf`. Bù lại, khóa chính ghép giúp DBMS từ chối hai giảng viên cho cùng cặp sinh viên–học phần. Việc chọn cách này hay dùng BCNF kết hợp kiểm tra liên bảng cần dựa trên dữ liệu thực tế, quy tắc nghiệp vụ và khả năng vận hành.

### 9.3. Nếu nghiệp vụ thực tế là lớp mở, hãy mô hình hóa đúng lớp mở

Một trường học thực tế có thể cho phép **một giảng viên dạy nhiều học phần**, hoặc **một học phần có nhiều lớp mở** trong các học kỳ. Khi đó, FD `GiangVien → HocPhan` của ví dụ không còn hợp lệ.

Thay vì cố giữ những FD không đúng, hãy phân biệt các thực thể:

~~~text
HOC_PHAN(course_id, ...)
GIANG_VIEN(instructor_id, ...)
LOP_MO(offering_id, course_id, instructor_id, semester_id, ...)
DANG_KY(student_id, offering_id, enrolled_at, ...)
~~~

Ở đây, nếu mỗi lớp mở có đúng một học phần và giảng viên, thì:

~~~text
offering_id → course_id, instructor_id, semester_id
~~~

Các khóa và FD khác phụ thuộc quy tắc mỗi lớp, học kỳ và cách phân công. **Xác định đúng thực thể và độ hạt (grain) của mỗi dòng** có thể giải quyết bài toán tốt hơn việc cố chuẩn hóa một lược đồ vốn đang mô tả sai thực tế.

## 10. Quy trình kiểm tra BCNF và phân rã

### 10.1. Thuật toán phân tích ở mức khái niệm

Với lược đồ `R` và tập FD đúng theo nghiệp vụ:

1. **Thu thập FD** từ hợp đồng dữ liệu, người hiểu nghiệp vụ và ràng buộc hiện có; không suy ra FD chỉ bằng cách quan sát vài dòng.
2. **Tính bao đóng**, tìm các khóa ứng viên và nhận diện siêu khóa.
3. **Kiểm tra mọi FD không tầm thường**. Nếu vế trái không phải siêu khóa, quan hệ đang xét **vi phạm BCNF**.
4. **Chọn một FD vi phạm** `X → Y` và tách `R` thành `R1 = X ∪ Y` cùng `R2 = R - (Y - X)`.
5. **Chiếu tập FD** lên từng lược đồ con; tiếp tục kiểm tra BCNF trên các quan hệ con.
6. **Xác minh lossless join** cho từng bước hoặc cho phân rã tổng thể.
7. **Kiểm tra dependency preservation**: những FD nào không thể kiểm soát chỉ bằng ràng buộc của một bảng con?
8. **Đánh giá triển khai**: khóa chính, khóa ứng viên khác, UNIQUE/NOT NULL, FOREIGN KEY, kiểm soát liên bảng, transaction, chỉ mục và chi phí JOIN.

Lưu ý khi phân rã có nhiều bước: tập FD áp dụng cho một quan hệ con là **hình chiếu của các FD suy ra được** lên thuộc tính của quan hệ đó, không chỉ các FD trong danh sách ban đầu có cùng vế trái/vế phải. Bỏ sót các FD suy diễn có thể dẫn đến kết luận chuẩn hóa sai.

### 10.2. Một ví dụ ngắn bảo toàn phụ thuộc

Xét:

~~~text
NHAN_VIEN(MaNV, MaPhong, DiaDiemPhong)
FD:
MaNV → MaPhong
MaPhong → DiaDiemPhong
~~~

Từ hai FD, suy ra `MaNV → DiaDiemPhong`. Khóa ứng viên là `MaNV`:

~~~text
MaNV⁺ = {MaNV, MaPhong, DiaDiemPhong}
MaPhong⁺ = {MaPhong, DiaDiemPhong}
~~~

`MaPhong → DiaDiemPhong` vi phạm BCNF vì `MaPhong` không xác định được `MaNV`.

Phân rã:

~~~text
PHONG_BAN(MaPhong, DiaDiemPhong)
NHAN_VIEN(MaNV, MaPhong)
~~~

- `PHONG_BAN` có khóa `MaPhong`.
- `NHAN_VIEN` có khóa `MaNV`.
- Hai quan hệ đạt BCNF theo các FD đang xét.
- Phân rã **lossless** vì thuộc tính giao `MaPhong` xác định toàn bộ `PHONG_BAN`.
- Các FD `MaNV → MaPhong` và `MaPhong → DiaDiemPhong` đều có thể thực thi trong từng bảng tương ứng nên **được bảo toàn**.

Ví dụ này cho thấy **không phải mọi phân rã BCNF đều mất bảo toàn phụ thuộc**. Rủi ro mất bảo toàn xuất hiện ở **một số cấu hình FD**, như ví dụ đăng ký học phần.

### 10.3. Quan sát dữ liệu để phát hiện nghi vấn

Trên dữ liệu cũ, có thể kiểm tra một FD được **nghi là đúng** bằng truy vấn tổng hợp. Giả sử một bảng nguồn tên `enrollment_import` có ba cột bắt buộc:

~~~sql
-- Giả định các cột instructor_id, course_code NOT NULL.
-- Tìm giảng viên xuất hiện với nhiều mã học phần.
SELECT instructor_id,
       COUNT(DISTINCT course_code) AS distinct_courses
FROM enrollment_import
GROUP BY instructor_id
HAVING COUNT(DISTINCT course_code) > 1;
~~~

Nếu trả về dòng, có bằng chứng dữ liệu **không thỏa `GiangVien → HocPhan`** trong phạm vi đang xét. Nhưng nếu không trả về dòng, điều đó chỉ nói dữ liệu **hiện có chưa cho thấy vi phạm**; không chứng minh FD sẽ đúng trong mọi trạng thái hợp lệ tương lai.

Tương tự, để phát hiện một sinh viên được gắn nhiều giảng viên cho cùng học phần:

~~~sql
SELECT student_id, course_code,
       COUNT(DISTINCT instructor_id) AS distinct_instructors
FROM enrollment_import
GROUP BY student_id, course_code
HAVING COUNT(DISTINCT instructor_id) > 1;
~~~

Với các cột nullable, cách đếm DISTINCT có thể bỏ qua NULL và việc hiểu phụ thuộc hàm trở nên phức tạp hơn. Khi thiết kế khóa, nên xác định trước **trường nào bắt buộc không NULL**, cách chuẩn hóa mã và phạm vi bản ghi hợp lệ.

## 11. Các đánh đổi khi áp dụng BCNF trong thực tế

### 11.1. BCNF không đồng nghĩa mọi dữ liệu dư thừa đều biến mất

BCNF xử lý **dư thừa xuất phát từ phụ thuộc hàm** theo điều kiện đã định. Nó không tự giải quyết mọi kiểu dư thừa, mọi ràng buộc đa giá trị, mọi yêu cầu lưu lịch sử hoặc mọi vấn đề tích hợp.

Trong các hệ thống có **phụ thuộc đa trị** cần xem thêm **dạng chuẩn thứ tư (4NF)**. Với dữ liệu thời gian, quy tắc định danh có thể cần thêm mốc hiệu lực hoặc phiên bản; chỉ nhìn vào các cột và FD hiện tại có thể bỏ sót ngữ nghĩa lịch sử.

### 11.2. Chuẩn hóa khác tối ưu hóa truy vấn

Khi tách bảng:

- **Ghi dữ liệu** có thể ít lặp hơn; sửa thông tin thuộc một thực thể ở một nơi.
- **Truy vấn báo cáo** có thể cần thêm `JOIN`.
- **Các điều kiện toàn vẹn** có thể trở nên đơn giản hơn ở một số bảng nhưng khó hơn nếu FD không được bảo toàn.
- **Chỉ mục và thống kê** phải được thiết kế theo truy vấn thực tế, không chỉ theo tên khóa.

Một hệ thống có thể chọn BCNF cho lõi giao dịch, rồi dùng **view, materialized view hoặc bảng phục vụ phân tích** để giảm chi phí đọc. Những bản sao/biểu diễn phục vụ đọc cần quy tắc cập nhật và đối soát rõ ràng.

### 11.3. BCNF và giao dịch đồng thời

Nếu một FD gốc sau phân rã phải được kiểm tra bằng nhiều bảng, **kiểm tra ở ứng dụng rồi ghi** mà không bảo vệ giao dịch có thể gặp race condition: hai giao dịch cùng đọc một trạng thái hợp lệ rồi ghi những thay đổi khiến kết quả tổng thể vi phạm FD.

Giải pháp có thể cần thiết kế lại mô hình để constraint đơn giản hơn, dùng các ràng buộc đặc thù DBMS, trigger có thiết kế đồng thời phù hợp, khóa hoặc mức cô lập giao dịch thích hợp. **Không mặc định dùng trigger là đủ an toàn** nếu chưa xét thứ tự khóa và các thao tác chạy đồng thời.

### 11.4. Chọn 3NF khi bảo toàn phụ thuộc quan trọng hơn

Nếu việc phân rã BCNF làm mất khả năng kiểm tra một FD nghiệp vụ quan trọng bằng ràng buộc đơn giản, còn 3NF có thể giữ FD đó và giảm chi phí phối hợp, **3NF là một lựa chọn có thể hợp lý**.

Quyết định không nên chỉ dựa trên nhãn “3NF” hay “BCNF”, mà dựa trên:

- Các FD có thật sự đúng và bền vững trong vòng đời dữ liệu không?
- Có bao nhiêu khóa ứng viên và thuộc tính prime?
- Phân rã có **lossless** không?
- Những FD nào được **preserve** và FD nào cần kiểm tra bổ sung?
- Tải ghi, tải đọc và JOIN có ảnh hưởng thế nào?
- Có thể đảm bảo dữ liệu hợp lệ khi nhiều giao dịch cùng ghi không?

## 12. Các hiểu lầm thường gặp

| Hiểu lầm | Giải thích đúng |
|---|---|
| “Có PRIMARY KEY là bảng đã BCNF.” | PK chỉ chứng minh một tập thuộc tính là khóa; vẫn có thể có FD khác với determinant không phải siêu khóa. |
| “Mọi determinant phải là khóa ứng viên tối thiểu.” | BCNF yêu cầu **siêu khóa**, có thể chứa thuộc tính dư. |
| “Đã 3NF thì chắc chắn BCNF.” | Sai; 3NF có ngoại lệ khi vế phải FD là thuộc tính prime. |
| “3NF chỉ cần xem khóa chính.” | Phải xét **mọi khóa ứng viên** và thuộc tính prime, không chỉ PRIMARY KEY được chọn. |
| “Một vài dòng có giá trị duy nhất là bằng chứng về FD.” | FD phải là quy tắc đúng với **mọi trạng thái hợp lệ**, không chỉ một mẫu dữ liệu. |
| “Phân rã không mất mát nghĩa là giữ được mọi FD.” | Hai tính chất **lossless join** và **dependency preservation** khác nhau. |
| “Mọi phân rã BCNF đều mất bảo toàn phụ thuộc.” | Sai; có phân rã BCNF bảo toàn FD, nhưng không phải lúc nào cũng có thể bảo toàn tất cả. |
| “BCNF tự bảo vệ mọi ràng buộc sau phân rã.” | Nếu một FD không được bảo toàn, chỉ các khóa/FK của từng bảng có thể chưa đủ. |
| “Tạo UNIQUE ở vế trái của mọi FD là đủ.” | Nếu determinant không phải khóa, UNIQUE có thể **cấm sai những bản ghi hợp lệ**; ví dụ một giảng viên có nhiều sinh viên đăng ký. |
| “NULL không ảnh hưởng khi tính khóa.” | SQL có ngữ nghĩa NULL riêng; một UNIQUE nullable không tự bảo đảm khóa ứng viên đúng nghĩa. |
| “BCNF là lựa chọn tối ưu hiệu năng trong mọi trường hợp.” | Chuẩn hóa phục vụ cấu trúc và toàn vẹn; truy vấn, chỉ mục, JOIN và workload vẫn cần đánh giá. |

## 13. Bài tập tự kiểm tra

### Bài 1. Tìm khóa ứng viên

Cho `R(A, B, C)` với:

~~~text
F = {
    (A, B) → C,
    C → B
}
~~~

Hãy tính khóa ứng viên và xác định quan hệ có đạt BCNF không.

**Đáp án:** `{A,B}⁺ = {A,B,C}` và `{A,C}⁺ = {A,C,B}`; cả hai tối thiểu. Khóa ứng viên là `{A,B}` và `{A,C}`. `C⁺ = {C,B}` không chứa `A` nên `C` không là siêu khóa. FD `C → B` vi phạm BCNF.

### Bài 2. Vì sao quan hệ ở bài 1 có thể đạt 3NF?

**Đáp án:** `A`, `B`, `C` đều là thuộc tính prime vì thuộc một trong hai khóa ứng viên. FD `C → B` có determinant không phải siêu khóa nhưng `B` là prime; ngoại lệ của 3NF cho phép FD này. BCNF thì không.

### Bài 3. Tách BCNF

Với `R(A,B,C)` và `AB → C, C → B`, hãy đưa ra một phân rã BCNF theo `C → B`.

**Đáp án:** `R1(C,B)` và `R2(A,C)`. Thuộc tính giao là `C`, và `C → R1` nên phân rã lossless. Cả hai quan hệ con đạt BCNF theo các FD chiếu vào; tuy nhiên `AB → C` không còn được bảo toàn chỉ nhờ các FD nội bộ của `R1` và `R2`.

### Bài 4. Phân biệt khóa ứng viên và siêu khóa

Nếu `A` là khóa ứng viên của `R(A,B,C,D)`, `(A,B)` có phải siêu khóa không? Có phải khóa ứng viên không?

**Đáp án:** `(A,B)` là **siêu khóa** do chứa khóa ứng viên `A`. Nó **không phải khóa ứng viên** vì có thể bỏ `B` mà vẫn xác định toàn bộ quan hệ.

### Bài 5. Bảng đạt BCNF hay chưa?

Cho:

~~~text
EMPLOYEE(EmpId, DeptId, DeptLocation)
EmpId → DeptId
DeptId → DeptLocation
~~~

Giả sử nhiều nhân viên có thể cùng một phòng. Hỏi vì sao bảng không đạt BCNF, và nên tách thế nào?

**Đáp án:** `DeptId` không phải siêu khóa nhưng xác định `DeptLocation`. Tách `DEPARTMENT(DeptId,DeptLocation)` và `EMPLOYEE(EmpId,DeptId)`. Phân rã lossless và giữ được hai FD đang xét.

### Bài 6. Phân rã lossless nhưng không bảo toàn FD

Trong ví dụ sinh viên–giảng viên–học phần, một sinh viên được phân công cho **hai giảng viên dạy cùng học phần** sau khi tách thành hai bảng. Tại sao khóa của hai bảng không ngăn được?

**Đáp án:** `PRIMARY KEY(GiangVien)` ở bảng phân công học phần cho phép **nhiều giảng viên cùng một học phần**; `PRIMARY KEY(SinhVien,GiangVien)` ở bảng phân công sinh viên cho phép một sinh viên có nhiều giảng viên. Phụ thuộc `(SinhVien,HocPhan) → GiangVien` cần kiểm tra qua phép JOIN, nên không được bảo toàn bằng các constraint đơn bảng ấy.

### Bài 7. Dữ liệu mẫu có chứng minh FD không?

Một bảng ghi 10 giảng viên, mỗi giảng viên chỉ xuất hiện với một học phần. Có thể kết luận `GiangVien → HocPhan` luôn đúng không?

**Đáp án:** không. Cần kiểm tra chính sách nghiệp vụ, phạm vi thời gian và mọi trạng thái hợp lệ. Ví dụ một giảng viên có thể dạy hai học phần trong học kỳ sau, hoặc phụ thuộc đúng theo bộ `(GiangVien, HocKy)` chứ không phải `GiangVien` đơn lẻ.

### Bài 8. Chọn giữa BCNF và 3NF

Một FD quan trọng không được bảo toàn sau phân rã BCNF; để thực thi nó phải dùng trigger kiểm tra nhiều bảng trong giao dịch. Những câu hỏi nào cần đặt ra trước khi chấp nhận thiết kế?

**Gợi ý:** xác minh FD, bảo đảm lossless, so sánh với phương án 3NF, khả năng thực thi constraint ở DBMS, kiểm soát truy cập đồng thời, chi phí JOIN, khối lượng ghi và khả năng kiểm thử/di trú.

### Bài 9. Khi nào cần xem lại mô hình?

Một giảng viên dạy nhiều học phần, mỗi học phần mở nhiều lớp theo học kỳ. Vì sao không nên cố giữ FD `GiangVien → HocPhan`?

**Đáp án:** FD sai trong miền nghiệp vụ thật. Cần mô hình hóa học phần, lớp mở, giảng viên và lượt đăng ký theo đúng phạm vi, ví dụ `offering_id → course_id, instructor_id` nếu mỗi lớp mở chỉ có một giảng viên được phân công.

### Bài 10. Một kiểm tra BCNF ngắn

Cho `R(P,Q,R)`, phụ thuộc duy nhất có ý nghĩa là `P → Q,R`. `P` là khóa ứng viên. Nếu không có FD khác, quan hệ đạt BCNF không?

**Đáp án:** có. Các FD không tầm thường suy ra từ tập đã cho có determinant là `P` hoặc siêu khóa chứa `P`; chúng thỏa điều kiện BCNF.

## 14. Ghi nhớ

1. **BCNF** yêu cầu vế trái của **mọi phụ thuộc hàm không tầm thường** là **siêu khóa** của quan hệ.
2. **Siêu khóa** có thể chứa thuộc tính dư; **khóa ứng viên** là siêu khóa tối thiểu. Kiểm tra BCNF phải xét **mọi khóa ứng viên và FD**, không chỉ khóa chính.
3. **3NF** cho phép ngoại lệ khi thuộc tính vế phải FD là **prime**. Vì thế một quan hệ có thể **đạt 3NF nhưng không BCNF**.
4. **Bao đóng thuộc tính** giúp tìm khóa và kiểm tra determinant có phải siêu khóa; FD phải dựa vào **quy tắc nghiệp vụ**, không chỉ dữ liệu mẫu.
5. **Phân rã BCNF có thể không mất mát nhưng không bảo toàn mọi FD**. Cần xem xét những ràng buộc bị mất và cách thực thi chúng sau khi tách bảng.
6. Một thiết kế đáng tin cậy phải cân bằng **toàn vẹn dữ liệu, mô hình nghiệp vụ, khóa/ràng buộc, truy vấn JOIN, chỉ mục và tính đúng đắn khi ghi đồng thời**; chọn BCNF hay 3NF là một quyết định có lý do chứ không chỉ là nhãn chuẩn hóa.
