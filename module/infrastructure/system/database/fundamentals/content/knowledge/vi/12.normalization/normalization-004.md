# Bao đóng thuộc tính và cách tìm khóa ứng viên trong ví dụ nhỏ

Khi thiết kế cơ sở dữ liệu quan hệ, ta phải chọn các cột có thể **định danh duy nhất mỗi hàng**. Có bảng chỉ cần một mã định danh, nhưng cũng có bảng phải kết hợp nhiều cột; đôi khi lại tồn tại **nhiều cách định danh tối thiểu khác nhau**. Để lựa chọn có căn cứ, người thiết kế cần hiểu **phụ thuộc hàm (functional dependency)**, **bao đóng thuộc tính (attribute closure)** và **khóa ứng viên (candidate key)**.

Ví dụ, hệ thống đào tạo lưu dữ liệu học viên, khóa học, giảng viên và đăng ký. Một học viên có thể học nhiều khóa, một khóa có thể có nhiều học viên. Do đó, `student_id` không định danh duy nhất một **lượt đăng ký**; `course_id` cũng không. Nhưng cặp `(student_id, course_id)` có thể định danh một hàng nếu nghiệp vụ quy định một học viên đăng ký mỗi khóa **tối đa một lần**.

Làm sao **chứng minh** cặp đó là một khóa tối thiểu từ các quy tắc dữ liệu, thay vì chỉ đoán qua vài hàng hiện có? Công cụ cốt lõi là tính **bao đóng của tập thuộc tính**.

Bài thuộc chương **Chuẩn hóa dữ liệu** của **DATABASE_FUNDAMENTALS**. Mục tiêu là nắm nền tảng thiết kế quan hệ, bảng, khóa, ràng buộc toàn vẹn và chuẩn hóa; kết nối các kết quả suy luận với SQL, transaction, truy cập đồng thời và cách vận hành dữ liệu. Phần lý thuyết dùng ký hiệu quen thuộc của mô hình quan hệ; ví dụ triển khai ở cuối dùng **PostgreSQL**.

## 1. Từ tập thuộc tính đến phụ thuộc hàm

Giả sử một quan hệ `R` có tập thuộc tính:

```text
R(A, B, C, D)
```

Một hàng (bộ giá trị) của quan hệ có giá trị tại mỗi thuộc tính `A`, `B`, `C`, `D`. Khi viết `AB`, ta dùng ký pháp rút gọn cho tập `{A, B}`, **không phải chuỗi ký tự "AB"**.

### 1.1. Định nghĩa phụ thuộc hàm

**Phụ thuộc hàm** `X → Y` (với `X`, `Y` là tập thuộc tính của cùng một lược đồ quan hệ) có nghĩa:

> Trong mọi trạng thái dữ liệu hợp lệ theo quy tắc nghiệp vụ, nếu hai hàng có cùng giá trị ở **toàn bộ thuộc tính của X**, thì chúng cũng phải có cùng giá trị ở **toàn bộ thuộc tính của Y**.

Ví dụ:

```text
student_id → student_name
course_id  → course_title
```

Quy tắc thứ nhất nói: **một mã học viên xác định một tên học viên** trong ngữ cảnh lược đồ này. Quy tắc thứ hai nói: **một mã khóa học xác định một tiêu đề khóa học**. Cả hai là giả định nghiệp vụ của ví dụ; nếu hệ thống lưu lịch sử đổi tên trong nhiều hàng cùng mã, phải điều chỉnh mô hình và phụ thuộc tương ứng.

Điều **không** được suy ra:

```text
student_name → student_id
```

Hai học viên có thể cùng tên. Tương tự, phụ thuộc `student_id → student_name` **không có nghĩa** tên học viên gây ra hoặc tính toán được từ mã theo một hàm phần mềm cụ thể; nó là quy tắc về **tính xác định của giá trị trong dữ liệu hợp lệ**.

### 1.2. Các phụ thuộc có nhiều thuộc tính ở vế trái

Với quan hệ đăng ký:

```text
ENROLLMENT(student_id, course_id, enrolled_at, status)

(student_id, course_id) → (enrolled_at, status)
```

Nếu một cặp học viên–khóa học chỉ có một hàng đăng ký, cặp đó quyết định thời điểm và trạng thái đăng ký. Nhưng nói chung:

```text
student_id ↛ status
course_id  ↛ status
```

vì một học viên có thể có trạng thái khác nhau ở các khóa, và một khóa có nhiều học viên với trạng thái khác nhau.

**Lưu ý về mô hình:** nếu học viên được học lại cùng một khóa **nhiều lượt**, cặp `(student_id, course_id)` không còn định danh mỗi lượt. Phải thêm `attempt_no`, `enrollment_id` hoặc định danh phiên/lần học phù hợp. Phụ thuộc hàm là **quy tắc thực sự của nghiệp vụ**, không phải thứ cố định theo tên cột.

### 1.3. Phụ thuộc hàm và bản ghi hiện tại khác nhau

Bảng dữ liệu mẫu chỉ có một học viên tên An có thể khiến `student_name → student_id` **trông như đang đúng**. Nhưng không thể dựa vào vài hàng để kết luận đó là quy tắc lâu dài: một học viên An khác có thể xuất hiện.

Hãy phân biệt:

- **Phụ thuộc hàm được giả định/khẳng định**: phải đúng trong **mọi trạng thái hợp lệ** của quan hệ.
- **Tình cờ đúng trong mẫu dữ liệu hiện có**: chưa đủ để coi là quy tắc lược đồ.
- **Ràng buộc được DBMS thực thi**: `PRIMARY KEY`, `UNIQUE` và các cơ chế khác bảo vệ những phần thích hợp của quy tắc khi ghi.

Trong lý thuyết quan hệ, việc suy luận phụ thuộc hàm thường xét giá trị xác định theo miền dữ liệu; **SQL `NULL` và quy tắc `UNIQUE` nullable** có ngữ nghĩa riêng. Khi triển khai khóa định danh, cần kiểm tra `NOT NULL` và ràng buộc duy nhất, không đồng nhất máy móc phép suy luận FD với kết quả so sánh `NULL` trong SQL.

## 2. Ba khái niệm không được nhầm: bao đóng, siêu khóa và khóa ứng viên

Cho tập thuộc tính của quan hệ là `U` và tập phụ thuộc hàm đã biết là `F`.

### 2.1. Bao đóng thuộc tính `X⁺`

**Bao đóng của tập thuộc tính X theo F**, viết `X⁺` hoặc `X⁺_F`, là **tập tất cả các thuộc tính mà X có thể xác định được** bằng cách áp dụng và suy ra các phụ thuộc trong `F`.

Ví dụ:

```text
U = {A, B, C, D}
F = { A → B, B → C, C → D }

A⁺ = {A, B, C, D}
B⁺ = {B, C, D}
C⁺ = {C, D}
D⁺ = {D}
```

Từ `A`, ta suy ra `B`; từ `B` suy ra `C`; từ `C` suy ra `D`. Vì vậy `A⁺` có đủ cả bốn thuộc tính, mặc dù trong `F` **không viết trực tiếp** `A → D`.

### 2.2. Siêu khóa (*superkey*)

Một tập thuộc tính `X` là **siêu khóa** của quan hệ `R(U)` nếu nó xác định được **tất cả thuộc tính của quan hệ**:

```text
X là siêu khóa ⇔ X⁺ = U
```

Ở ví dụ trên:

- `A` là siêu khóa vì `A⁺ = {A,B,C,D}`.
- `AB` cũng là siêu khóa vì đã có `A` thì thêm `B` không làm mất khả năng xác định.
- `ABC` và `ABCD` cũng là siêu khóa.
- `B` **không** là siêu khóa vì `B⁺` thiếu `A`.

**Siêu khóa có thể chứa thuộc tính thừa.** Việc nó phân biệt được mỗi hàng chưa có nghĩa nó là tập định danh nhỏ nhất.

### 2.3. Khóa ứng viên (*candidate key*)

Một tập `K` là **khóa ứng viên** nếu đồng thời:

1. **Đủ sức xác định tất cả thuộc tính**: `K⁺ = U` (là siêu khóa).
2. **Tối thiểu theo phép bao hàm tập hợp**: không có tập con thực sự nào của `K` là siêu khóa.

Trong ví dụ `F = {A → B, B → C, C → D}`:

- `A` là khóa ứng viên: `A⁺ = U` và `A` không thể bỏ bớt thuộc tính nào.
- `AB` là siêu khóa nhưng **không** là khóa ứng viên, vì bỏ `B` đi còn `A` vẫn là siêu khóa.

**Tối thiểu không có nghĩa ít thuộc tính nhất so với tất cả khóa khác**. Khóa ứng viên là tập không chứa **bất kỳ thuộc tính thừa nào trong chính nó**. Một lược đồ có thể có các khóa ứng viên với số lượng thuộc tính khác nhau.

### 2.4. Khóa chính và khóa thay thế

- **Candidate key**: một lựa chọn định danh **tối thiểu** hợp lệ về logic.
- **Primary key**: một khóa ứng viên được người thiết kế chọn làm khóa chính trong bảng SQL, có tính duy nhất và không `NULL`.
- **Alternate key**: những khóa ứng viên khác không được chọn làm khóa chính.
- **Surrogate key**: một khóa định danh được tạo thêm (như `id` sinh tự động) thay vì dùng trực tiếp thuộc tính nghiệp vụ. Nó có thể là khóa chính, nhưng không xóa bỏ các quy tắc duy nhất nghiệp vụ cần bảo vệ.

Nếu có hai candidate key `K1` và `K2`, ta thường chỉ chọn **một** làm `PRIMARY KEY`; khóa còn lại cần ràng buộc phù hợp (ví dụ `UNIQUE` + `NOT NULL` nếu muốn giữ đúng nghĩa khóa).

## 3. Các quy tắc suy diễn phụ thuộc hàm: nền tảng của bao đóng

Các **tiên đề Armstrong** là những quy tắc suy diễn đúng cho phụ thuộc hàm.

### 3.1. Phản xạ (*reflexivity*)

Nếu `Y ⊆ X` thì:

```text
X → Y
```

Ví dụ `AB → A`. Biết giá trị của `A` và `B` hiển nhiên biết `A`.

### 3.2. Bổ sung (*augmentation*)

Nếu `X → Y` thì với mọi `Z`:

```text
XZ → YZ
```

Ví dụ có `A → B` thì `AC → BC`. Thêm cùng một tập thuộc tính vào hai vế không làm phụ thuộc mất tính đúng đắn.

### 3.3. Bắc cầu (*transitivity*)

Nếu `X → Y` và `Y → Z` thì:

```text
X → Z
```

Ví dụ `A → B`, `B → C` suy ra `A → C`.

Từ ba tiên đề có thể suy ra những quy tắc thực hành:

| Quy tắc | Dạng | Ví dụ |
| --- | --- | --- |
| Hợp (*union*) | `X → Y` và `X → Z` suy ra `X → YZ` | `A → B`, `A → C` suy ra `A → BC` |
| Tách (*decomposition*) | `X → YZ` suy ra `X → Y` và `X → Z` | `A → BC` suy ra `A → B`, `A → C` |
| Bắc cầu giả (*pseudotransitivity*) | `X → Y` và `WY → Z` suy ra `WX → Z` | `A → B`, `CB → D` suy ra `CA → D` |

**Để tính bao đóng, không cần tự liệt kê toàn bộ các phụ thuộc suy diễn được.** Thuật toán ở mục tiếp theo áp dụng trực tiếp các phụ thuộc trong `F` cho đến khi không còn thêm thuộc tính mới.

### Ký hiệu quan trọng

- `X, Y, Z` là **tập thuộc tính**; có thể gồm một hoặc nhiều tên.
- `XY` là hợp tập `X ∪ Y`.
- `X → Y` là một phụ thuộc hàm, không phải phép gán hay suy ra một giá trị trong chương trình.
- `F⁺` là tập **tất cả phụ thuộc có thể suy diễn** từ `F`.
- `X⁺` là tập **tất cả thuộc tính** mà `X` xác định được theo `F`.

`F⁺` và `X⁺` **khác loại đối tượng**: cái thứ nhất chứa các phụ thuộc hàm; cái thứ hai chứa những thuộc tính. Khi tìm khóa, thường cần `X⁺`, không cần liệt kê toàn bộ `F⁺`.

## 4. Thuật toán tính bao đóng `X⁺`

Ý tưởng đơn giản: bắt đầu từ những gì đã biết trong `X`, sau đó lặp qua các phụ thuộc hàm. Hễ **đã biết đủ toàn bộ vế trái** của một phụ thuộc, ta được **thêm toàn bộ vế phải** vào tập đã biết. Làm cho đến khi không thể thêm nữa.

### 4.1. Giả mã

```text
INPUT:
    U: tập thuộc tính của quan hệ
    F: tập phụ thuộc hàm X_i → Y_i
    X: tập thuộc tính cần tính bao đóng

CLOSURE := X

REPEAT
    changed := FALSE

    FOR EACH (L → R) IN F:
        IF L ⊆ CLOSURE:
            new_attrs := R \ CLOSURE
            IF new_attrs ≠ ∅:
                CLOSURE := CLOSURE ∪ new_attrs
                changed := TRUE

UNTIL changed = FALSE

OUTPUT: CLOSURE
```

Ở đây `R \ CLOSURE` là phép **hiệu hai tập hợp**, lấy những thuộc tính ở vế phải chưa nằm trong bao đóng.

Điều kiện quan trọng là **toàn bộ vế trái** phải nằm trong bao đóng. Với phụ thuộc `CD → E`, việc chỉ biết `C` mà chưa biết `D` **không đủ** để thêm `E`.

### 4.2. Vì sao thuật toán kết thúc?

`CLOSURE` chỉ có thể **tăng**, không bao giờ bỏ thuộc tính đã biết. Tất cả thuộc tính đều thuộc tập hữu hạn `U`. Mỗi bước thay đổi thêm ít nhất một thuộc tính chưa có; sau nhiều nhất `|U| − |X|` lần thêm thuộc tính theo nghĩa tập hợp, không còn gì mới. Số **lượt quét F** thực tế còn phụ thuộc thứ tự xét phụ thuộc, nhưng vẫn hữu hạn.

### 4.3. Vì sao phải lặp lại?

Xét:

```text
U = {A, B, C, D}
F = {
    C → D,
    B → C,
    A → B
}
```

Nếu bắt đầu `A⁺ = {A}` và quét phụ thuộc **theo thứ tự đang liệt kê**, vòng đầu chỉ gặp `A → B` ở cuối, thêm `B`. Vòng sau mới dùng được `B → C`, vòng tiếp theo mới dùng `C → D`. **Một lần quét không nhất thiết đủ.**

Một cách viết thứ tự khác có thể thêm cả `B,C,D` trong một lượt, nhưng **kết quả bao đóng cuối cùng phải như nhau** nếu thực hiện cho tới điểm cố định (*fixed point*).

### 4.4. Ví dụ từng vòng đơn giản

```text
R(A, B, C, D, E)
F = { A → B, B → C, CD → E }
X = {A, D}
```

| Bước | Phụ thuộc áp dụng | Bao đóng hiện tại |
| --- | --- | --- |
| Khởi tạo | Chưa dùng phụ thuộc nào | `{A,D}` |
| 1 | `A → B` | `{A,B,D}` |
| 2 | `B → C` | `{A,B,C,D}` |
| 3 | `CD → E` vì đã có cả C và D | `{A,B,C,D,E}` |
| Kết thúc | Không thêm được thuộc tính mới | `{A,B,C,D,E}` |

Vậy `(AD)⁺ = U` và `AD` là **siêu khóa**. Để khẳng định là **khóa ứng viên**, cần kiểm tra tiếp **tính tối thiểu**: `A⁺` có đủ `U` không? `D⁺` có đủ `U` không? Với tập `F` đang xét, cả hai đều thiếu thuộc tính nên `AD` là khóa ứng viên.

**Thói quen nên có:** luôn viết rõ tập khởi tạo, phụ thuộc đã kích hoạt, tập sau bước thêm và điểm dừng. Chỉ ghi đáp số `AD⁺ = ABCDE` khiến người đọc khó biết bạn đã áp dụng nhầm quy tắc hay chưa.

## 5. Kiểm tra một tập có phải khóa ứng viên không

Với một tập `K` được đề xuất, làm **hai phép kiểm tra độc lập**.

**Kiểm tra đủ:** tính `K⁺`. Nếu `K⁺ ≠ U` thì `K` không phải siêu khóa, nên chắc chắn **không** là khóa ứng viên.

**Kiểm tra tối thiểu:** nếu `K⁺ = U`, lần lượt bỏ **từng thuộc tính** `a` của `K` rồi tính `(K − {a})⁺`. Nếu **bất kỳ** phép bỏ một thuộc tính nào vẫn có bao đóng bằng `U`, `K` chứa thuộc tính thừa và không phải khóa ứng viên.

Vì bao đóng có tính **đơn điệu** (nếu `X ⊆ Y` thì `X⁺ ⊆ Y⁺`), việc không thể bỏ **bất cứ một thuộc tính riêng lẻ nào** mà vẫn là siêu khóa đủ để kết luận không có **tập con thực sự** nào là siêu khóa.

### 5.1. Phân biệt siêu khóa với khóa ứng viên bằng phản ví dụ

```text
R(A, B, C)
F = { A → B, B → C }
```

Ta có:

```text
A⁺  = {A,B,C}
AB⁺ = {A,B,C}
B⁺  = {B,C}
```

- `A` là khóa ứng viên.
- `AB` là **siêu khóa** nhưng **không** phải khóa ứng viên: bỏ `B` vẫn còn `A` xác định tất cả.
- `B` không là siêu khóa vì không xác định được `A`.

Nói “`AB` xác định được mọi cột nên là khóa ứng viên” là **kết luận thiếu bước tối thiểu**.

### 5.2. Thuộc tính nguyên tố (*prime attribute*)

Một thuộc tính là **nguyên tố (prime)** nếu nó nằm trong **ít nhất một khóa ứng viên**. Những thuộc tính không nằm trong bất kỳ khóa ứng viên nào là *non-prime*.

Khái niệm này quan trọng khi học dạng chuẩn thứ ba (3NF): một số quy tắc chuẩn hóa xét **thuộc tính ở vế phải có phải nguyên tố không**. Đừng nhầm “nguyên tố” với “thuộc khóa chính đã chọn”; một thuộc tính nằm trong **alternate key** vẫn là prime.

## 6. Tìm toàn bộ khóa ứng viên: ví dụ 5 thuộc tính

Ta xét một ví dụ đủ nhỏ để liệt kê toàn bộ nhưng đủ phong phú để thấy **nhiều khóa ứng viên**.

```text
R(A, B, C, D, E)

F = {
    A  → B,
    B  → C,
    CD → E,
    E  → A
}
```

Câu hỏi: **Tất cả candidate key của R là gì?**

### 6.1. Tìm thuộc tính bắt buộc có trong mọi khóa

Xem toàn bộ **vế phải** của các phụ thuộc:

```text
RHS(F) = {B, C, E, A}
U      = {A, B, C, D, E}

U \ RHS(F) = {D}
```

`D` **không xuất hiện ở bất kỳ vế phải nào**. Không có phụ thuộc nào giúp suy ra `D` từ những thuộc tính khác. Vì vậy, **mọi siêu khóa và mọi khóa ứng viên đều bắt buộc chứa `D`**.

Đây là một **mẹo tìm khóa rất hữu ích**: thuộc tính **không xuất hiện ở vế phải của bất kỳ phụ thuộc nào** phải nằm trong mọi khóa. Nhưng đừng suy ngược rằng **mọi** thuộc tính xuất hiện ở vế phải đều có thể tùy ý bỏ; cần kiểm tra bao đóng.

### 6.2. Kiểm tra `D` một mình

```text
D⁺ = {D}
```

Không có phụ thuộc nào có vế trái nằm trong `{D}`, nên `D` không phải siêu khóa.

Ta thử thêm lần lượt một thuộc tính khác vào `D`.

### 6.3. Tính `(AD)⁺`

```text
Bắt đầu: {A,D}
A → B:   {A,B,D}
B → C:   {A,B,C,D}
CD → E:  {A,B,C,D,E}

(AD)⁺ = U
```

Tính tối thiểu:

- `A⁺ = {A,B,C}`: thiếu `D,E`.
- `D⁺ = {D}`: thiếu nhiều thuộc tính.

Vậy **`AD` là khóa ứng viên**.

### 6.4. Tính `(BD)⁺`

```text
Bắt đầu: {B,D}
B → C:   {B,C,D}
CD → E:  {B,C,D,E}
E → A:   {A,B,C,D,E}

(BD)⁺ = U
```

- `B⁺ = {B,C}`, không đủ.
- `D⁺ = {D}`, không đủ.

Vậy **`BD` là khóa ứng viên**.

### 6.5. Tính `(CD)⁺`

```text
Bắt đầu: {C,D}
CD → E:  {C,D,E}
E → A:   {A,C,D,E}
A → B:   {A,B,C,D,E}

(CD)⁺ = U
```

- `C⁺ = {C}`.
- `D⁺ = {D}`.

Vậy **`CD` là khóa ứng viên**.

### 6.6. Tính `(DE)⁺`

```text
Bắt đầu: {D,E}
E → A:   {A,D,E}
A → B:   {A,B,D,E}
B → C:   {A,B,C,D,E}

(DE)⁺ = U
```

- `D⁺ = {D}`.
- `E⁺ = {E,A,B,C}`, vẫn thiếu `D`.

Vậy **`DE` là khóa ứng viên**.

### 6.7. Tại sao danh sách này đầy đủ?

Ta đã chứng minh:

1. **Mọi khóa phải có `D`**.
2. `D` một mình **không** là siêu khóa.
3. Với từng thuộc tính còn lại `A`, `B`, `C`, `E`, cặp gồm `D` và thuộc tính đó **đều là khóa ứng viên**.

Mọi tập có `D` và **từ hai thuộc tính khác** trở lên đều chứa ít nhất một trong các khóa vừa tìm như một tập con, nên **không thể là tối thiểu**. Một tập không có `D` thì không thể là siêu khóa.

Do đó, **toàn bộ khóa ứng viên** là:

```text
CandidateKeys(R) = { AD, BD, CD, DE }
```

Bảng đối chiếu:

| Tập `X` | `X⁺` | Siêu khóa? | Khóa ứng viên? |
| --- | --- | --- | --- |
| `D` | `{D}` | Không | Không |
| `A` | `{A,B,C}` | Không | Không |
| `B` | `{B,C}` | Không | Không |
| `C` | `{C}` | Không | Không |
| `E` | `{A,B,C,E}` | Không | Không |
| `AD` | `{A,B,C,D,E}` | Có | **Có** |
| `BD` | `{A,B,C,D,E}` | Có | **Có** |
| `CD` | `{A,B,C,D,E}` | Có | **Có** |
| `DE` | `{A,B,C,D,E}` | Có | **Có** |
| `ABD` | `{A,B,C,D,E}` | Có | Không, vì chứa `AD`/`BD` |

**Điểm học quan trọng:** tìm thấy một khóa như `AD` chưa chứng minh rằng nó là **khóa duy nhất**. Đề hỏi “tìm các khóa ứng viên” phải tiếp tục tìm tất cả các tập tối thiểu khác.

### 6.8. Sơ đồ suy luận cho ví dụ

```mermaid
flowchart TD
    D["D bắt buộc trong mọi khóa<br/>vì D không ở RHS"] --> M{"D một mình đủ?"}
    M -->|Không| P["Ghép D với từng thuộc tính khác"]
    P --> AD["AD⁺ = ABCDE"]
    P --> BD["BD⁺ = ABCDE"]
    P --> CD["CD⁺ = ABCDE"]
    P --> DE["DE⁺ = ABCDE"]
    AD --> K["Kiểm tra tối thiểu và đầy đủ"]
    BD --> K
    CD --> K
    DE --> K
    K --> A["Khóa ứng viên: AD, BD, CD, DE"]
```

## 7. Chiến lược tìm khóa ứng viên cho ví dụ nhỏ

Cách liệt kê mọi tập con của `U` chắc chắn có thể tìm được đáp án, nhưng số tập con là `2^n` với `n` thuộc tính. Khi số thuộc tính tăng, cách thử toàn bộ nhanh chóng trở nên tốn kém.

Trong bài tập nhỏ, nên áp dụng các bước sau.

### Bước 1 — Viết đúng tập thuộc tính và tập FD

```text
U = {A, B, C, D, E}
F = { A → B, B → C, CD → E, E → A }
```

Dùng **tập hợp**, không lặp ký hiệu. Phải ghi rõ nếu `AB` nghĩa là hai thuộc tính `A` và `B`.

### Bước 2 — Tìm các thuộc tính không xuất hiện ở vế phải

```text
M = U \ RHS(F)
```

Tất cả thuộc tính trong `M` phải nằm trong mọi candidate key. Nếu `M = ∅`, không có nghĩa “không có khóa ứng viên”; chỉ có nghĩa mẹo này **không bắt buộc được thuộc tính nào** ngay từ đầu.

### Bước 3 — Tính `M⁺`

- Nếu `M⁺ = U`, thì `M` là khóa ứng viên (trừ trường hợp đặc biệt tập thuộc tính rỗng theo mô hình lý thuyết; bài tập thông thường sử dụng quan hệ có thuộc tính định danh).
- Nếu `M⁺ ≠ U`, cần thêm các thuộc tính chưa có, tìm từ tập ứng viên còn lại.

Trong ví dụ mục 6, `M = {D}` và `D⁺ = {D}` nên phải thử thêm.

### Bước 4 — Thử các phần bổ sung nhỏ nhất trước

Xét những tập có dạng:

```text
M ∪ S
```

với `S` là tập con của những thuộc tính còn lại. Thử `|S| = 0, 1, 2, ...` theo thứ tự tăng dần. Tính bao đóng; khi đủ `U`, kiểm tra tối thiểu.

### Bước 5 — Loại tập chứa khóa đã biết

Nếu tìm được `AD` là khóa ứng viên, mọi tập như `ABD`, `ACD`, `ADE` đều không thể là **khóa ứng viên**, vì chứa `AD` làm tập con. Ta có thể **cắt tỉa** chúng khỏi quá trình liệt kê khóa tối thiểu.

Không được cắt tỉa một tập chỉ vì nó “có nhiều thuộc tính”; cần biết nó có **chứa một khóa ứng viên đã tìm** hay không.

### Bước 6 — Chứng minh tính đầy đủ

Khi báo đáp án, nên có lý do vì sao **không còn khóa ứng viên nào khác**: thuộc tính bắt buộc nào đã bao phủ mọi trường hợp, các tổ hợp nhỏ đã thử, và các tổ hợp lớn bị loại do chứa khóa nhỏ hơn.

Giả mã ý tưởng tìm toàn bộ khóa ở bài tập nhỏ:

```text
INPUT: U, F

M := U \ union_of_all_RHS(F)
candidate_keys := ∅

FOR size FROM 0 TO |U \ M|:
    FOR EACH subset S ⊆ (U \ M) WITH |S| = size:
        K := M ∪ S

        IF K contains any already-known candidate key:
            CONTINUE

        IF closure(K, F) = U:
            IF no single attribute in K can be removed
               while retaining closure = U:
                add K to candidate_keys

OUTPUT: candidate_keys
```

Vì ta duyệt theo **số thuộc tính tăng dần**, việc bỏ tập chứa khóa đã biết giúp giảm số ca cần tính. Tuy nhiên số candidate key có thể rất nhiều theo kích thước lược đồ; không có mẹo nào bảo đảm bài toán luôn chỉ cần vài phép thử.

## 8. Ví dụ nghiệp vụ: tìm khóa của bảng đăng ký khóa học

Xét một bảng tổng hợp phẳng có các thuộc tính:

```text
R(
    student_id,       S
    course_id,        C
    student_name,     SN
    course_title,     CT
    instructor_id,    I
    instructor_name   IN
)
```

Để viết gọn:

```text
U = {S, C, SN, CT, I, IN}
```

Giả sử nghiệp vụ quy định:

1. Mỗi `student_id` xác định một `student_name`.
2. Mỗi `course_id` xác định `course_title` và **một** `instructor_id` được phân công trong lược đồ đơn giản này.
3. Mỗi `instructor_id` xác định `instructor_name`.
4. Mỗi học viên đăng ký một khóa **tối đa một lần**.

Từ đó có các FD:

```text
F = {
    S → SN,
    C → CT,
    C → I,
    I → IN
}
```

Câu hỏi: **Tập thuộc tính nào định danh duy nhất một hàng đăng ký?**

### 8.1. Tìm thuộc tính bắt buộc

Các thuộc tính xuất hiện ở vế phải:

```text
RHS(F) = {SN, CT, I, IN}
U \ RHS(F) = {S, C}
```

Cả `S` và `C` **không thể được suy ra từ các thuộc tính khác theo F**. Vì vậy **mọi khóa ứng viên phải chứa cả S và C**.

### 8.2. Tính bao đóng `(SC)⁺`

```text
Khởi tạo: {S,C}
S → SN:   {S,C,SN}
C → CT:   {S,C,SN,CT}
C → I:    {S,C,SN,CT,I}
I → IN:   {S,C,SN,CT,I,IN}

(SC)⁺ = U
```

Ta đã có siêu khóa. Kiểm tra tối thiểu:

```text
S⁺ = {S,SN}
C⁺ = {C,CT,I,IN}
```

Không tập nào đủ `U`. Vì `S,C` đồng thời là tập bắt buộc có trong mọi khóa, ta kết luận:

```text
CandidateKeys(R) = { (S,C) }
```

**Kết quả này dựa trên quy tắc nghiệp vụ** “mỗi học viên đăng ký một khóa tối đa một lần”. Nếu mỗi khóa có nhiều **lớp mở theo kỳ**, phụ thuộc `course_id → instructor_id` có thể sai; cần dùng `offering_id` hoặc một định danh khác. Nếu học viên học lại, `(S,C)` không còn đủ để định danh **từng lượt**. Thuật toán đúng không cứu được **tập FD đầu vào sai**.

### 8.3. Ví dụ dữ liệu phù hợp

| S | C | SN | CT | I | IN |
| ---: | ---: | --- | --- | ---: | --- |
| 101 | 201 | An | SQL nhập môn | 7 | Mai |
| 101 | 202 | An | Chuẩn hóa dữ liệu | 8 | Lan |
| 102 | 201 | Bình | SQL nhập môn | 7 | Mai |

`S=101` xuất hiện hai lần, vì học viên An học hai khóa. `C=201` xuất hiện hai lần, vì khóa SQL có hai học viên. Nhưng cặp `(101,201)` chỉ xuất hiện một lần trong bảng.

**Đừng kết luận `S → C` chỉ vì trong dữ liệu thật ngày đầu một học viên mới đăng ký một khóa.** Khi nghiệp vụ cho phép đăng ký nhiều khóa, phụ thuộc đó không được coi là ràng buộc.

## 9. Kết quả tìm khóa giúp phát hiện bất thường dữ liệu

Bảng phẳng ở mục 8 chứa lặp:

- `student_name` lặp ở mọi hàng đăng ký của cùng `student_id`.
- `course_title` và `instructor_id` lặp ở mọi hàng đăng ký của cùng `course_id`.
- `instructor_name` lặp ở mọi hàng có cùng `instructor_id`.

Những giá trị này **không phụ thuộc đầy đủ vào khóa ghép `(S,C)`**. Ví dụ `S → SN` và `C → CT` là những **phụ thuộc bộ phận** vào một phần của khóa ứng viên. `I → IN` tạo một đường phụ thuộc **bắc cầu** từ `C` sang tên giảng viên.

Các dạng bất thường có thể xảy ra:

| Bất thường | Tình huống |
| --- | --- |
| **Cập nhật (update anomaly)** | Giảng viên Mai đổi tên hiển thị; phải sửa nhiều hàng đăng ký, dễ bỏ sót |
| **Chèn (insert anomaly)** | Muốn tạo khóa mới chưa có học viên, nhưng bảng phẳng buộc có một hàng với `student_id` |
| **Xóa (delete anomaly)** | Xóa lượt đăng ký cuối của khóa học có thể làm mất luôn thông tin khóa và giảng viên |
| **Dư thừa** | Cùng tên học viên, khóa và giảng viên được lưu lặp trên nhiều hàng |

Tìm được khóa ứng viên không phải đích cuối; nó là nền tảng để đánh giá **phụ thuộc hàm nào đặt thông tin ở sai mức chi tiết** và nên tách các bảng ra sao.

### 9.1. Tách thành bảng theo thực thể

Với giả định nghiệp vụ của ví dụ, có thể dùng:

```text
STUDENTS(S, SN)
    S → SN
    PK: S

INSTRUCTORS(I, IN)
    I → IN
    PK: I

COURSES(C, CT, I)
    C → CT, I
    PK: C
    FK: I → INSTRUCTORS(I)

ENROLLMENTS(S, C)
    PK: (S,C)
    FK: S → STUDENTS(S)
    FK: C → COURSES(C)
```

Lúc này:

- Đổi tên học viên cập nhật **một hàng** trong `STUDENTS`.
- Đổi tên giảng viên cập nhật **một hàng** trong `INSTRUCTORS`.
- Đổi tiêu đề khóa học cập nhật **một hàng** trong `COURSES`.
- Một đăng ký mới chỉ thêm **một cặp khóa** vào `ENROLLMENTS`.

Đây là ví dụ phân rã quan hệ giúp giảm dư thừa. **Phân rã đúng** còn phải xem xét **nối không mất thông tin (lossless join)** và **bảo toàn phụ thuộc (dependency preservation)** khi nghiên cứu chuẩn hóa đầy đủ; không phải cứ tách nhiều bảng là tự động đúng.

### 9.2. Minh họa với PostgreSQL

Các lệnh SQL sau dành cho schema học tập chưa có những bảng cùng tên:

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    student_name TEXT NOT NULL
);

CREATE TABLE instructors (
    instructor_id BIGINT PRIMARY KEY,
    instructor_name TEXT NOT NULL
);

CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    course_title TEXT NOT NULL,
    instructor_id BIGINT NOT NULL
                  REFERENCES instructors(instructor_id)
);

CREATE TABLE enrollments (
    student_id BIGINT NOT NULL
               REFERENCES students(student_id),
    course_id BIGINT NOT NULL
              REFERENCES courses(course_id),
    PRIMARY KEY (student_id, course_id)
);
```

Chèn dữ liệu:

```sql
INSERT INTO students (student_id, student_name) VALUES
    (101, 'An'),
    (102, 'Bình');

INSERT INTO instructors (instructor_id, instructor_name) VALUES
    (7, 'Mai'),
    (8, 'Lan');

INSERT INTO courses (
    course_id, course_title, instructor_id
) VALUES
    (201, 'SQL nhập môn', 7),
    (202, 'Chuẩn hóa dữ liệu', 8);

INSERT INTO enrollments (student_id, course_id) VALUES
    (101, 201),
    (101, 202),
    (102, 201);
```

Truy vấn tổng hợp lại các cột giống ví dụ bảng phẳng:

```sql
SELECT
    e.student_id,
    e.course_id,
    s.student_name,
    c.course_title,
    i.instructor_id,
    i.instructor_name
FROM enrollments AS e
JOIN students AS s
    ON s.student_id = e.student_id
JOIN courses AS c
    ON c.course_id = e.course_id
JOIN instructors AS i
    ON i.instructor_id = c.instructor_id
ORDER BY e.student_id, e.course_id;
```

Kết quả chính là ba dòng mẫu ở mục 8. Các bảng đã được phân rã nhưng có thể tái lập dữ liệu hiển thị bằng các phép `JOIN` dựa trên khóa; những ràng buộc PK/FK/`NOT NULL` giữ các liên kết hợp lệ trong thiết kế này.

**Lưu ý về `NULL`:** trong ví dụ, `courses.instructor_id` là `NOT NULL`. Nếu khóa học có thể chưa được phân công giảng viên, cần cho phép `NULL` và cân nhắc `LEFT JOIN` thay cho `JOIN` để không làm mất khóa học trong kết quả.

## 10. Liên hệ khóa ứng viên với chuẩn hóa 2NF, 3NF và BCNF

Nội dung chính của bài là **tính bao đóng và tìm khóa ứng viên**. Tuy nhiên, kết quả tìm khóa được dùng trực tiếp trong việc đánh giá các dạng chuẩn.

### 10.1. 1NF và giá trị trong cột

Trong giáo trình nhập môn, **1NF** thường được diễn đạt là mỗi ô lưu một giá trị theo miền dữ liệu và không sử dụng nhóm cột lặp/một danh sách tách bằng dấu phẩy để biểu diễn nhiều giá trị độc lập. Đây là nền tảng thực hành giúp dữ liệu dễ truy vấn và ràng buộc; các kiểu JSON/array hiện đại có những điểm cần giải thích riêng tùy miền giá trị.

**1NF không phải phép thử dựa trên bao đóng**. Một bảng có mỗi ô một giá trị vẫn có thể bị dư thừa do các phụ thuộc hàm.

### 10.2. 2NF và phụ thuộc bộ phận

Với quan hệ có khóa ghép `(S,C)`:

```text
S  → SN
C  → CT
C  → I
```

`SN`, `CT`, `I` là các thuộc tính không thuộc khóa ứng viên trong ví dụ này. Một số thuộc tính không khóa phụ thuộc vào **chỉ một phần** của khóa ghép. Đây là dấu hiệu vi phạm yêu cầu **không có phụ thuộc bộ phận của thuộc tính không nguyên tố vào một khóa ứng viên** trong 2NF.

Nếu một bảng có nhiều candidate key, phải xét **tất cả candidate key**, không chỉ primary key mà ta thích dùng.

### 10.3. 3NF và các phụ thuộc bắc cầu

Trong ví dụ:

```text
C → I
I → IN
```

suy ra `C → IN`. Tên giảng viên thuộc về thực thể giảng viên, không nên lặp trực tiếp trong mỗi hàng đăng ký của học viên.

Một tiêu chí hình thức của **3NF** là: với mỗi FD không tầm thường `X → A` (vế phải là một thuộc tính) trong `F⁺`, phải thỏa **ít nhất một** điều kiện: `X` là siêu khóa, hoặc `A` là **thuộc tính nguyên tố** (nằm trong ít nhất một candidate key). Việc tìm đầy đủ các khóa ứng viên giúp biết chính xác thuộc tính nào là nguyên tố.

Trong thực hành nhập môn, việc tách `students`, `courses`, `instructors`, `enrollments` giúp đặt sự thật vào đúng thực thể. Nhưng khi giải bài 3NF khó, phải dùng **định nghĩa hình thức**, không chỉ dựa vào trực giác “thấy cột lặp”.

### 10.4. BCNF đòi hỏi mạnh hơn

Một quan hệ ở **Boyce–Codd Normal Form (BCNF)** khi với mọi phụ thuộc hàm **không tầm thường** `X → Y` của quan hệ, `X` phải là **siêu khóa**.

Để kiểm tra, lại cần **bao đóng X⁺**. Nếu `X⁺` không bao phủ toàn bộ thuộc tính quan hệ, `X` không phải siêu khóa. Vì vậy BCNF liên hệ rất trực tiếp với thuật toán tính bao đóng.

Đừng vội suy rằng mọi phân rã đạt BCNF đều luôn **bảo toàn mọi phụ thuộc** theo cách dễ kiểm tra riêng trên từng bảng. Khi thiết kế nghiêm túc, cần cân nhắc cả lossless join và dependency preservation.

## 11. Ví dụ thứ hai: không có thuộc tính bắt buộc dễ thấy

Xét:

```text
R(A, B, C, D)

F = {
    A → B,
    B → A,
    C → D,
    D → C
}
```

Các thuộc tính ở vế phải là `{A,B,C,D}`, nên:

```text
U \ RHS(F) = ∅
```

Mẹo tìm “thuộc tính bắt buộc” ở vế phải **không chỉ ra được cột nào**. Nhưng quan hệ vẫn có candidate key.

### 11.1. Tính bao đóng của thuộc tính đơn

```text
A⁺ = {A,B}
B⁺ = {A,B}
C⁺ = {C,D}
D⁺ = {C,D}
```

Không có tập một thuộc tính nào xác định toàn bộ `U`.

### 11.2. Ghép một thuộc tính từ mỗi nhóm

Muốn xác định `A,B`, ta cần có `A` hoặc `B` trong tập khởi đầu. Muốn xác định `C,D`, ta cần có `C` hoặc `D`.

Thử:

```text
(AC)⁺ = {A,B,C,D}
(AD)⁺ = {A,B,C,D}
(BC)⁺ = {A,B,C,D}
(BD)⁺ = {A,B,C,D}
```

Tất cả các cặp này đều **tối thiểu** vì không thuộc tính đơn nào là siêu khóa.

Các cặp `AB` và `CD` không phải siêu khóa: mỗi cặp chỉ xác định được nhóm của chính nó. Mọi tập 3–4 thuộc tính chứa ít nhất một cặp khóa đã tìm, nên không tối thiểu.

**Đáp án đầy đủ:**

```text
CandidateKeys(R) = { AC, AD, BC, BD }
```

Đây là phản ví dụ cho suy nghĩ sai rằng “không có thuộc tính nào nằm ngoài RHS thì quan hệ không có khóa”. **Luôn có thể lấy toàn bộ tập thuộc tính làm siêu khóa** trong mô hình quan hệ theo các phụ thuộc xét; từ tập hữu hạn đó có thể tìm tập con tối thiểu.

## 12. Một số trường hợp biên nên biết

### 12.1. Không có phụ thuộc hàm không tầm thường

```text
R(A, B, C)
F = ∅
```

Khi không có FD nào giúp suy ra một thuộc tính khác, ta có:

```text
A⁺   = {A}
AB⁺  = {A,B}
ABC⁺ = {A,B,C}
```

Chỉ tập `ABC` bao phủ toàn bộ thuộc tính, nên **`ABC` là khóa ứng viên duy nhất** trong mô hình giả định này.

**Không phải cứ không thấy phụ thuộc trong dữ liệu là F thực sự rỗng.** Cần hỏi chủ sở hữu nghiệp vụ về quy tắc định danh trước khi dùng kết luận trên.

### 12.2. Phụ thuộc tầm thường

Phụ thuộc `AB → A` là **tầm thường** vì vế phải là tập con của vế trái. Nó đúng theo phản xạ và không giúp thêm thuộc tính mới vào bao đóng của `AB`. Khi tính, có thể bỏ qua bước không làm thay đổi tập hiện tại.

### 12.3. Vế phải chứa nhiều thuộc tính

Với:

```text
A → BC
C → D
```

Có thể áp dụng `A → BC` trong **một bước** để thêm cả `B,C`. Hoặc tách thành `A → B` và `A → C`, kết quả bao đóng giống nhau.

### 12.4. Phụ thuộc vế trái nhiều thuộc tính

Với:

```text
AB → C
C  → D
```

`A⁺ = {A}` và `B⁺ = {B}`. Không được dùng `AB → C` nếu chỉ có `A` hoặc chỉ có `B`. Nhưng `(AB)⁺ = {A,B,C,D}`.

### 12.5. Không lấy bao đóng bằng cách nhìn số lần xuất hiện

Một thuộc tính nằm nhiều lần ở vế trái chưa chắc là khóa. Một thuộc tính xuất hiện ở vế phải có thể vẫn nằm trong một hoặc nhiều khóa ứng viên. **Chỉ tính bao đóng và kiểm tra tối thiểu mới đưa ra chứng minh đáng tin cậy**.

### 12.6. Không nhầm phụ thuộc hàm với phụ thuộc đa trị

Trong một lớp học, một học viên có thể có **nhiều số điện thoại** và **nhiều kỹ năng**. Việc “học viên có các số điện thoại” không có nghĩa `student_id → phone_number` như FD một giá trị, vì có nhiều số cho cùng một mã. Có thể cần mô hình bảng con hoặc lý thuyết **multivalued dependency** (4NF) khi nghiên cứu nâng cao. Bài này chỉ tìm khóa theo **phụ thuộc hàm F** đã được khai báo.

## 13. Mẹo xác minh kết quả bằng tư duy phản chứng

Khi tự làm bài, ngoài tính bao đóng từng bước, hãy thử những cách phản chứng nhanh sau.

**Muốn bác bỏ siêu khóa `X`:** tìm một thuộc tính `a` **không nằm trong `X⁺`**. Khi đó `X` không thể xác định toàn bộ `U` theo `F`.

**Muốn bác bỏ tính tối thiểu của `K`:** tìm một thuộc tính `a ∈ K` sao cho `(K−{a})⁺ = U`. Vậy `a` thừa; `K` là siêu khóa nhưng không phải khóa ứng viên.

**Muốn bác bỏ danh sách khóa không đầy đủ:** tìm một tập mới `K'` có `(K')⁺ = U` và không chứa khóa đã nêu làm tập con, đồng thời kiểm tra tối thiểu.

**Muốn xác nhận phụ thuộc `X → Y` được suy ra từ F:** kiểm tra:

```text
Y ⊆ X⁺
```

Ví dụ `A → D` có suy ra từ `{A→B, B→C, C→D}` không? Có, vì `D ∈ A⁺`.

**Muốn kiểm tra hai tập FD có tương đương không** (định hướng nâng cao): cần xác nhận mỗi phụ thuộc của tập thứ nhất được suy ra từ tập thứ hai và ngược lại, thường bằng các phép kiểm tra bao đóng. Không thể kết luận tương đương chỉ vì hai danh sách có cùng số phụ thuộc.

## 14. Những lỗi giải bài phổ biến

| Lỗi | Vì sao sai | Cách tự sửa |
| --- | --- | --- |
| Chỉ tính bao đóng một lượt | FD kích hoạt muộn có thể làm nảy sinh thuộc tính mới dùng ở vòng sau | Lặp tới khi không còn thay đổi |
| Áp dụng `CD → E` khi mới có `C` | Thiếu một phần vế trái | Chỉ kích hoạt nếu **mọi** thuộc tính vế trái thuộc bao đóng |
| Quên đưa `X` vào `X⁺` lúc khởi tạo | Bao đóng phải gồm thuộc tính đã biết | Bắt đầu chính xác từ `X` |
| Chỉ thấy `X⁺ = U` rồi gọi là khóa ứng viên | Mới chứng minh siêu khóa, chưa chứng minh tối thiểu | Bỏ từng thuộc tính để thử |
| Tìm một khóa rồi dừng | Quan hệ có thể có nhiều khóa ứng viên | Liệt kê mọi tập tối thiểu và chứng minh đầy đủ |
| Tưởng “khóa ứng viên” phải có ít cột nhất trong tất cả | Tối thiểu là **không có tập con nào là siêu khóa** | Áp dụng định nghĩa tập hợp |
| Dựa vào dữ liệu mẫu để khẳng định phụ thuộc hàm | Có thể chỉ trùng hợp trong vài hàng | Hỏi quy tắc nghiệp vụ và kiểm thử ca biên |
| Tự suy `name → id` vì hiện chưa trùng tên | Tên có thể trùng | Định danh theo khóa có quy tắc thực |
| Nhầm `X⁺` với `F⁺` | Một bên là thuộc tính, bên kia là tập phụ thuộc | Ghi rõ đầu ra cần tính |
| Tưởng thuộc tính không ở RHS là khóa một mình | Nó chỉ **bắt buộc có trong mọi khóa**, chưa chắc đủ | Tính bao đóng và thử phần bổ sung |
| Tưởng mọi thuộc tính có ở RHS đều không thể nằm trong khóa | Có thể có nhiều candidate key thay thế | Xem ví dụ `AD, BD, CD, DE` |
| Đổi khóa chính mà bỏ `UNIQUE` nghiệp vụ | Có thể xuất hiện bản ghi trùng thực tế | Bảo vệ các candidate key còn cần thiết bằng constraint thích hợp |
| Xem `NULL` như một giá trị định danh bình thường | SQL có ngữ nghĩa `NULL` và unique nullable khác | Dùng `NOT NULL` và kiểm tra DBMS |
| Giả định chỉ mục tự thể hiện mọi FD | Chỉ mục phục vụ truy cập và một số constraint, không thay toàn bộ quy tắc | Phân biệt logic nghiệp vụ với cài đặt vật lý |

## 15. Ứng dụng thuật toán vào việc chọn khóa và chỉ mục

### 15.1. Khóa logic không nhất thiết là khóa chính tối ưu về vật lý

Giả sử lược đồ có hai candidate key:

```text
R(A,B,C)
F = { A → B, B → A, AC → B, BC → A }
```

Với tập phụ thuộc này, cần `C` vì không có FD nào suy ra `C`; có thể dùng `A` hoặc `B` để xác định phía còn lại. Các khóa ứng viên là `AC` và `BC`. Một hệ thống có thể chọn `AC` làm `PRIMARY KEY` vì mẫu truy vấn thuận lợi hơn, còn `BC` đặt `UNIQUE` và `NOT NULL` phù hợp để giữ quy tắc định danh thay thế.

Chọn primary key còn xét:

- Tính ổn định của giá trị qua thời gian.
- Độ dài khóa và chi phí chỉ mục.
- Mức thuận tiện khi bảng khác tạo khóa ngoại đến nó.
- Tần suất truy vấn theo từng trường hoặc tổ hợp.
- Chính sách cập nhật mã nghiệp vụ và khả năng lặp theo thời gian.

**Tìm khóa ứng viên là bài toán logic. Chọn khóa chính và chỉ mục là quyết định thiết kế vật lý/vận hành dựa trên logic đó.**

### 15.2. Một khóa thay thế không làm phụ thuộc nghiệp vụ biến mất

Nếu thêm `enrollment_id` vào bảng đăng ký làm primary key, các cột `student_id` và `course_id` vẫn có thể cần `UNIQUE (student_id, course_id)` khi nghiệp vụ cấm hai lượt trùng cặp.

```sql
-- Phương án THAY THẾ cho một mô hình cho phép
-- dùng ID tự sinh, không áp dụng trực tiếp lên bảng enrollments mẫu.
CREATE TABLE enrollment_records (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    CONSTRAINT uq_student_course
        UNIQUE (student_id, course_id)
);
```

Nếu bỏ `UNIQUE` trong phương án này, DBMS có thể cho hai hàng `enrollment_id` khác nhau cùng `(student_id, course_id)`; khóa chính ID không tự bảo vệ quy tắc cặp.

Nếu hệ thống cho phép nhiều lượt học, phải thay **định nghĩa bản ghi và candidate key** theo `attempt_id` hoặc một bộ thuộc tính bổ sung. Không dùng `UNIQUE` cặp nếu nó mâu thuẫn yêu cầu học lại.

### 15.3. Transaction và đồng thời

Giả sử hai request cùng đăng ký `(student_id=101, course_id=201)`. Cả hai có thể đọc “chưa tồn tại” rồi cùng cố `INSERT`. Kiểm tra trước ở ứng dụng không thay `PRIMARY KEY` hoặc `UNIQUE`, vì hai transaction có thể chạy đồng thời.

DBMS sẽ kiểm tra ràng buộc trên thao tác ghi; ứng dụng cần xử lý lỗi trùng hoặc dùng cơ chế upsert phù hợp. Bao đóng chứng minh tính duy nhất **cần có**; ràng buộc được khai báo giúp **bảo vệ** tính duy nhất đó khi hệ thống hoạt động.

### 15.4. Cân nhắc chỉ mục

Khóa ghép `(student_id, course_id)` ở PostgreSQL được hỗ trợ bằng chỉ mục khóa chính. Truy vấn lọc theo `course_id` đơn lẻ có thể cần chỉ mục bổ sung như:

```sql
CREATE INDEX idx_enrollments_course_student
ON enrollments (course_id, student_id);
```

Nhưng với bảng rất nhỏ, PostgreSQL có thể chọn quét tuần tự; phải đo trên khối lượng và workload thực bằng `EXPLAIN`/công cụ phù hợp. **Một phụ thuộc hàm đúng không tự suy ra cần tạo một chỉ mục cho mỗi vế trái**, và một chỉ mục không duy nhất cũng không tự bảo vệ FD.

## 16. Bài tập tự tính bao đóng và khóa ứng viên

Các bài dưới đây đều là mô hình lý thuyết quan hệ, **không tự giả định phụ thuộc ngoài những phụ thuộc nêu trong đề**. Hãy làm theo trình tự: viết `U`, tính `RHS(F)`, tìm thuộc tính bắt buộc, tính bao đóng, thử tối thiểu và chứng minh danh sách đầy đủ.

### Bài 1 — Chuỗi phụ thuộc

```text
R(A,B,C,D)
F = { A → B, B → C, C → D }
```

Hãy tìm `A⁺`, `B⁺` và toàn bộ khóa ứng viên.

**Đáp án:** `A⁺={A,B,C,D}`; `B⁺={B,C,D}`. `A` là khóa ứng viên duy nhất: `A` không có ở RHS nên mọi khóa cần `A`, còn `A` một mình đã đủ.

### Bài 2 — Phụ thuộc có hai thuộc tính ở vế trái

```text
R(A,B,C,D)
F = { AB → C, C → D }
```

Tìm `A⁺`, `(AB)⁺`, khóa ứng viên.

**Đáp án:** `A⁺={A}`; `(AB)⁺={A,B,C,D}`. Vì `A,B` đều không xuất hiện ở RHS, mọi khóa cần cả hai; **`AB` là khóa ứng viên duy nhất**.

### Bài 3 — Hai khóa thay thế

```text
R(A,B,C,D)
F = { A → B, B → A, C → D }
```

Tìm mọi khóa ứng viên.

**Đáp án:** RHS gồm `B,A,D` nên `C` bắt buộc. `C⁺={C,D}` chưa đủ. `(AC)⁺={A,B,C,D}`; `(BC)⁺={A,B,C,D}`. Mỗi cặp tối thiểu, nên **`AC, BC`** là toàn bộ khóa.

### Bài 4 — Không có thuộc tính bắt buộc nhìn từ RHS

```text
R(A,B,C,D)
F = { A → B, B → A, C → D, D → C }
```

**Đáp án:** `AC, AD, BC, BD`. Phải chọn một thuộc tính từ nhóm `{A,B}` và một từ nhóm `{C,D}`.

### Bài 5 — Kích hoạt phụ thuộc nhiều điều kiện

```text
R(A,B,C,D,E)
F = { AB → C, C → D, AD → E }
```

Tìm `(AB)⁺` và khóa ứng viên.

**Đáp án theo thứ tự suy luận:**

```text
AB → C  : {A,B,C}
C → D   : {A,B,C,D}
AD → E  : {A,B,C,D,E}
```

`A` và `B` đều không ở vế phải nên phải thuộc mọi khóa. `AB` đã đủ, vậy **khóa ứng viên duy nhất là `AB`**.

### Bài 6 — Kiểm tra siêu khóa nhưng không tối thiểu

```text
R(A,B,C)
F = { A → B, B → C }
```

Hỏi `AB` có phải candidate key không? Vì sao?

**Đáp án:** không. `(AB)⁺=U` nên là siêu khóa; nhưng `A⁺=U`, vì vậy bỏ `B` vẫn đủ. **`A` mới là khóa ứng viên**.

### Bài 7 — Tìm tất cả khóa từ vòng phụ thuộc

```text
R(A,B,C,D,E)
F = { A → B, B → C, CD → E, E → A }
```

Không nhìn phần giải mục 6, tự tính `(AD)⁺`, `(BD)⁺`, `(CD)⁺`, `(DE)⁺` và kiểm tra tại sao không có khóa lớn hơn.

**Đáp án:** tất cả bốn bao đóng bằng `U`; tất cả đều tối thiểu; mọi khóa phải có `D` và mọi tập lớn chứa một cặp đã tìm, nên **AD, BD, CD, DE** là danh sách đầy đủ.

### Bài 8 — Phân biệt thuộc tính nguyên tố

Dùng bài 7. Thuộc tính nào là *prime*, thuộc tính nào là *non-prime*?

**Đáp án:** **cả năm thuộc tính A,B,C,D,E đều là prime**, vì mỗi thuộc tính xuất hiện trong ít nhất một khóa ứng viên. Không có non-prime attribute trong ví dụ này.

Đây là lý do khi đánh giá 3NF không thể chỉ nhìn xem thuộc tính có nằm trong **một khóa chính được chọn** hay không.

### Bài 9 — Kiểm tra FD có suy ra được không

```text
R(A,B,C,D)
F = { A → B, B → C, C → D }
```

Hỏi `A → D`, `B → D` và `D → A` có suy ra từ F không?

**Đáp án:** có `A → D` vì `D ∈ A⁺`; có `B → D` vì `D ∈ B⁺`; không suy được `D → A` vì `D⁺ = {D}`.

### Bài 10 — Dữ liệu đăng ký thực tế

Một trường học có:

```text
R(student_id, section_id, student_name, section_name, room_id)
```

Quy tắc: một `student_id` xác định `student_name`; một `section_id` xác định `section_name` và `room_id`; mỗi học viên chỉ có tối đa một đăng ký trên mỗi **section**. Tìm khóa ứng viên.

**Đáp án:** `(student_id, section_id)`. Hai cột ID không ở RHS; bao đóng cặp xác định đầy đủ tên học viên, tên section, phòng. Nếu học viên học lại **cùng section** nhiều lượt, quy tắc khóa phải thay đổi.

### Bài 11 — Một quan hệ có thể không có FD nào đã khai báo

```text
R(X,Y,Z)
F = ∅
```

**Đáp án:** chỉ **XYZ** là khóa ứng viên khi chỉ xét F đã cho. Không có FD nào giúp suy ra một thuộc tính còn thiếu.

### Bài 12 — Phân rã bảng phẳng

Dùng ví dụ `R(S,C,SN,CT,I,IN)` ở mục 8. Nêu các bảng nên tạo để tránh lặp tên học viên, khóa và giảng viên. Chỉ rõ PK/FK và truy vấn JOIN tái tạo kết quả phẳng.

**Gợi ý:** `STUDENTS(S,SN)`, `INSTRUCTORS(I,IN)`, `COURSES(C,CT,I)`, `ENROLLMENTS(S,C)`; khóa chính là `S`, `I`, `C` và `(S,C)`. Lấy dữ liệu bằng hai hoặc ba phép nối qua FK, như đoạn SQL ở mục 9.

### Bài 13 — Tìm lỗi trong một lời giải

Một lời giải viết:

```text
R(A,B,C,D)
F = { AB → C, C → D }

A → B? Không được đề cho.
A⁺ = ABCD vì AB → C.
Vậy A là khóa.
```

Sai ở đâu?

**Đáp án:** không được áp dụng `AB → C` khi bao đóng chỉ có `A`; chưa suy được `B`. Bao đóng đúng `A⁺={A}`, nên `A` không phải khóa. **`AB` là khóa ứng viên**.

### Bài 14 — Câu hỏi thiết kế, không chỉ tính toán

Một hệ thống dùng `enrollment_id` làm primary key, đồng thời yêu cầu mỗi cặp `(student_id, course_id)` có tối đa một đăng ký. Tại sao vẫn phải đặt một ràng buộc duy nhất theo cặp? Khi cho phép học lại, ràng buộc nào cần xem xét thay đổi?

**Gợi ý:** ID tự sinh chỉ bảo vệ duy nhất `enrollment_id`; nó không ngăn cặp sinh viên–khóa học lặp. Khi có nhiều lượt, cần xác định lại đơn vị bản ghi và thêm `attempt_no` hoặc `attempt_id` cùng quy tắc unique tương ứng.

## 17. Checklist làm bài bao đóng và tìm khóa

Trước khi chốt một lời giải, kiểm tra:

- [ ] Đã ghi đầy đủ tập thuộc tính `U` và tập FD `F` đúng với đề?
- [ ] Có phân biệt vế trái, vế phải là **tập thuộc tính**, không phải một chuỗi ký tự?
- [ ] `X⁺` được khởi tạo bằng **chính X**?
- [ ] Mỗi FD chỉ được áp dụng khi **toàn bộ vế trái** nằm trong bao đóng?
- [ ] Đã lặp cho tới khi **không còn thuộc tính mới**?
- [ ] Với mỗi tập được gọi là khóa, đã chứng minh **bao đóng bằng U**?
- [ ] Đã thử **bỏ từng thuộc tính** để kiểm tra tính tối thiểu?
- [ ] Đã xét khả năng tồn tại **nhiều khóa ứng viên**?
- [ ] Đã chứng minh danh sách khóa **đầy đủ**, thay vì chỉ tìm thấy một ví dụ?
- [ ] Những FD sử dụng có thật sự là **quy tắc nghiệp vụ**, không chỉ tình cờ đúng với dữ liệu mẫu?
- [ ] Khi triển khai SQL, đã chọn `PRIMARY KEY`, `UNIQUE`, `NOT NULL`, FK đúng nghĩa và xử lý dữ liệu `NULL` thích hợp?
- [ ] Nếu lược đồ thay đổi để lưu lịch sử hay nhiều lượt, đã xem xét **định danh và FD mới**?

## 18. Tổng kết

**Bao đóng thuộc tính `X⁺`** là tất cả những thuộc tính có thể suy ra từ `X` bằng tập phụ thuộc hàm `F`. Để tính, bắt đầu từ `X` và **lặp áp dụng những FD có vế trái đã nằm trong tập hiện tại**, cho tới khi đạt điểm cố định.

Một tập `K` là **siêu khóa** khi `K⁺ = U`. Nó chỉ trở thành **khóa ứng viên** khi **không có tập con thực sự nào** vẫn là siêu khóa. Vì vậy tìm candidate key luôn cần **hai bước: đủ và tối thiểu**.

Ba kỹ năng cần thành thạo:

1. **Tính bao đóng đúng:** hiểu thứ tự suy luận không quyết định đáp án, nhưng phải kiểm tra lại sau khi có thuộc tính mới.
2. **Tìm toàn bộ khóa:** bắt đầu với thuộc tính không xuất hiện ở vế phải, thử các tập bổ sung nhỏ trước, cắt tỉa tập chứa khóa đã biết và chứng minh danh sách đầy đủ.
3. **Đưa kết quả vào thiết kế:** khóa ứng viên giúp phân biệt sự thật nào xác định bởi học viên, khóa học, giảng viên hay chính lượt đăng ký; từ đó chọn bảng, PK/FK/UNIQUE và đánh giá chuẩn hóa.

Điều cốt lõi là **không suy khóa bằng cảm giác từ tên cột hoặc vài hàng mẫu**. Hãy viết những phụ thuộc hàm phản ánh đúng nghiệp vụ, tính bao đóng một cách có hệ thống và kiểm tra tính tối thiểu. Khi lược đồ quan hệ có khóa rõ ràng, việc áp dụng ràng buộc toàn vẹn, thiết kế truy vấn và chuẩn hóa sẽ có nền tảng logic vững chắc.
