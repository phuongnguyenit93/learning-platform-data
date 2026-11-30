# Biến trong mã nguồn, vị trí lưu trữ và giá trị khi thực thi

Hãy xem hai dòng Python:

~~~python
progress = [1, 2]
backup = progress
~~~

Nếu sau đó gọi `progress.append(3)`, vì sao `backup` cũng “thấy” phần tử 3? `backup` có phải là một bản sao của `progress` không? Hai biến này chiếm hai ô nhớ hay cùng một ô? Nếu dùng một chương trình C thay thế, câu trả lời có khác không? Và nếu trình biên dịch giữ một giá trị trong **thanh ghi CPU** thay vì RAM, liệu biến đó còn “có địa chỉ” như cách ta hình dung?

Những câu hỏi này xuất hiện vì ba khái niệm thường bị trộn:

- **Biến/tên trong mã nguồn**: cách lập trình viên gọi hoặc ràng buộc một giá trị.
- **Vị trí lưu trữ khi thực thi**: nơi trạng thái được giữ theo mô hình ngôn ngữ và cách triển khai.
- **Giá trị tại một thời điểm**: dữ liệu mà biểu thức đọc được, có thể thay đổi sau các lệnh.

Trong chương **Chương trình và bộ nhớ** của mô-đun **COMPUTER_SCIENCE_FUNDAMENTALS**, bài học liên kết **biểu diễn thông tin, mô hình tính toán, cấu trúc dữ liệu, thuật toán và độ phức tạp** với cách chương trình hoạt động trên **CPU, bộ nhớ ảo, hệ điều hành, mạng và cơ sở dữ liệu**. Ta dùng Python 3 để nhìn rõ ngữ nghĩa tham chiếu, dùng một số ví dụ C để hiểu ô nhớ và con trỏ, đồng thời phân biệt **mô hình học tập** với **chi tiết triển khai**.

Mục tiêu sau bài học:

1. Phân biệt **tên biến, binding, địa chỉ, vị trí, đối tượng và giá trị**.
2. Lập vết các phép gán, tái gán và thay đổi đối tượng mutable.
3. Hiểu **phạm vi tên (scope)**, **thời gian sống (lifetime)**, **stack frame**, **heap**, vùng dữ liệu toàn cục và thanh ghi.
4. Nhận diện **aliasing, shallow/deep copy, tham số hàm, closure** và các lỗi do dùng chung trạng thái.
5. Hiểu vì sao **địa chỉ trong tiến trình không đồng nghĩa địa chỉ RAM vật lý**, và vì sao một biến có thể bị tối ưu hóa.
6. Áp dụng kiến thức vào **kiểm thử, phân tích bộ nhớ, tính đúng và an toàn đồng thời**.

## 1. Ba lớp cần phân biệt: tên, vị trí và giá trị

Xét:

~~~python
score = 70
score = score + 5
~~~

Ta có thể phát biểu ba điều khác nhau:

- `score` là **tên** xuất hiện trong mã nguồn.
- Khi chạy, runtime cung cấp một **cơ chế lưu trữ/ràng buộc** để tra cứu ý nghĩa của tên đó.
- Ở thời điểm sau lệnh đầu, biểu thức `score` có giá trị 70; sau lệnh thứ hai, nó có giá trị 75.

Trong ngôn ngữ cho phép biến trỏ/tham chiếu đối tượng, **tên** có thể được ràng buộc lại sang **đối tượng khác**. Trong ngôn ngữ dùng ô lưu trữ có kiểu tĩnh, **biến** thường được mô hình hóa bằng một **vùng lưu trữ** giữ giá trị thuộc kiểu đó.

Không nên mặc định cả hai ngữ nghĩa này đều là “một chiếc hộp duy nhất trên RAM”.

### 1.1. Một sơ đồ khái niệm

~~~text
MÃ NGUỒN
    score = 70
      |
      | tên để chương trình tham chiếu
      v
RÀNG BUỘC KHI THỰC THI (binding)
    score ----> giá trị/đối tượng được chọn
                     |
                     v
               biểu diễn bằng bit
               ở nơi runtime quản lý
~~~

Biểu đồ không khẳng định Python phải dành riêng một ô RAM cho tên `score`, hoặc đối tượng 70 có đúng một bản sao. Trình biên dịch và runtime có thể tối ưu.

### 1.2. Giá trị khác biểu diễn của giá trị

Số nguyên \(70\) là một **giá trị trừu tượng**. Trong máy tính, nó được biểu diễn bằng một dãy bit cùng quy ước về độ dài, dấu và cách giải mã. Cùng một giá trị số học có thể được biểu diễn khác nhau giữa:

- Số nguyên có dấu 32 bit.
- Số nguyên có dấu 64 bit.
- Số nguyên độ chính xác tùy ý của Python.
- Chuỗi ký tự `"70"`.
- Giá trị được mã hóa trong JSON hoặc giao thức mạng.

Vì vậy:

\[
\text{giá trị logic}\ne\text{chuỗi bit độc lập với kiểu và định dạng}.
\]

Muốn diễn giải bit đúng phải biết **kiểu dữ liệu và quy ước biểu diễn**.

### 1.3. Một tên có thể nhận các giá trị khác nhau theo thời gian

~~~python
level = "beginner"
level = "intermediate"
level = "advanced"
~~~

Tên `level` không định danh vĩnh viễn chuỗi `"beginner"`. Nó lần lượt được ràng buộc sang các giá trị/đối tượng khác trong quá trình thực thi.

Trong mô hình lập vết, hãy ghi rõ **thời điểm**:

| Mốc | Lệnh vừa thực hiện | Kết quả đọc `level` |
| --- | --- | --- |
| \(t_1\) | `level = "beginner"` | `"beginner"` |
| \(t_2\) | `level = "intermediate"` | `"intermediate"` |
| \(t_3\) | `level = "advanced"` | `"advanced"` |

## 2. Một mô hình hình thức nhỏ: môi trường và bộ lưu trữ

Để hiểu những ngôn ngữ có biến tham chiếu ô lưu trữ, tài liệu ngữ nghĩa lập trình thường tách:

- **Environment** \(\rho\): ánh xạ từ **tên biến** tới **vị trí trừu tượng**.
- **Store** \(\sigma\): ánh xạ từ **vị trí trừu tượng** tới **giá trị**.

\[
\rho:\mathrm{Name}\to\mathrm{Location},
\qquad
\sigma:\mathrm{Location}\to\mathrm{Value}.
\]

Nếu \(\rho(x)=\ell_1\), \(\sigma(\ell_1)=8\), thì việc đọc tên `x` được mô hình hóa bằng:

\[
\sigma(\rho(x))=8.
\]

### 2.1. Phép gán là phép cập nhật store trong mô hình ô nhớ

Với một ngôn ngữ mà `x := 10` là phép ghi vào **vị trí của x**, sau phép gán:

\[
\sigma'=\sigma[\ell_1\mapsto10].
\]

Ánh xạ môi trường \(\rho\) có thể **giữ nguyên**, còn store thay đổi giá trị tại vị trí \(\ell_1\).

~~~text
Trước:
 Environment           Store
 x ----------> L1      L1: 8
 y ----------> L2      L2: 3

Sau lệnh x := 10:
 Environment           Store
 x ----------> L1      L1: 10
 y ----------> L2      L2: 3
~~~

Đây là mô hình thích hợp để suy luận về **biến mutable giữ trong ô nhớ**. Nó không phải mô tả bắt buộc của **mọi phép gán trong Python**, nơi cách nhìn trực tiếp hơn là **tên được ràng buộc sang đối tượng**.

### 2.2. Mô hình binding trực tiếp trong Python

Với Python, có thể mô tả một namespace bằng ánh xạ:

\[
\mathrm{Name}\longrightarrow\mathrm{Object}.
\]

~~~python
x = [8]
y = x
x = [10]
~~~

Trước lần gán cuối, `x` và `y` cùng tham chiếu một list chứa 8. Sau đó, `x` tham chiếu một list mới chứa 10, trong khi `y` vẫn trỏ tới list đầu.

~~~text
Sau x = [8]; y = x:
   x ----+
         +----> List A: [8]
   y ----+

Sau x = [10]:
   x ---------> List B: [10]
   y ---------> List A: [8]
~~~

Nếu lệnh là `x[0] = 10` thay vì `x = [10]`, **List A bị thay đổi** và `y` cùng nhìn thấy giá trị 10.

### 2.3. Vì sao phải dùng hai cách mô tả?

**Ngữ nghĩa ngôn ngữ** quy định giá trị và hiệu ứng người lập trình có thể quan sát. Còn “binding”, “location” và “object” là các mô hình trừu tượng giúp mô tả chính xác ngữ nghĩa đó.

Khi suy luận về C, việc biến có **kiểu, kích thước và vùng lưu trữ** là trọng tâm. Khi suy luận về Python, việc **tên và nhiều tham chiếu trỏ đến cùng object** thường quan trọng hơn.

Không nên khẳng định:

> “Mọi biến đều là một cái hộp RAM và mọi phép gán đều ghi đè bit trong hộp đó.”

Khẳng định ấy không đúng cho mọi ngôn ngữ và cũng bỏ qua tối ưu hóa trình biên dịch.

## 3. Phép gán: trạng thái trước và sau

Trong mã mệnh lệnh:

~~~python
completed = 4
completed = completed + 1
~~~

`=` là **phép gán**, không phải đẳng thức toán học. Lệnh thứ hai:

1. Đánh giá vế phải với `completed` hiện tại là 4.
2. Tính `4 + 1` thành 5.
3. Ràng buộc lại tên `completed` để lần đọc tiếp theo cho giá trị 5.

Ta có thể ghi:

\[
completed_{\text{after}}
=completed_{\text{before}}+1.
\]

### 3.1. Lập vết nhiều biến

~~~python
x = 2
y = 5
x = x + y
y = x - y
~~~

| Bước | Lệnh | `x` sau bước | `y` sau bước |
| ---: | --- | ---: | ---: |
| 1 | `x = 2` | 2 | Chưa gán |
| 2 | `y = 5` | 2 | 5 |
| 3 | `x = x + y` | 7 | 5 |
| 4 | `y = x - y` | 7 | 2 |

Vết thực thi không chỉ nêu kết quả cuối mà còn chỉ ra **khi nào mỗi giá trị trở nên có thể đọc**.

### 3.2. Đổi thứ tự lệnh có thể đổi kết quả

Nếu thay hai lệnh cuối thành:

~~~python
y = x - y
x = x + y
~~~

với \(x=2,y=5\), `y` trở thành -3 rồi `x` trở thành -1. Đây là chương trình khác. **Quan hệ đọc–ghi** quyết định khi nào hai bước có thể đổi chỗ.

### 3.3. “Chưa có giá trị” không phải mặc định bằng 0

Trong Python:

~~~python
def example():
    print(total)    # Lỗi nếu total là tên cục bộ chưa được gán
    total = 10
~~~

Nếu gọi `example()`, Python ném `UnboundLocalError` vì `total` được xác định là tên cục bộ nhưng chưa có binding tại thời điểm đọc. Không có quy tắc “biến chưa khởi tạo tự bằng 0”.

Trong C, đọc một biến cục bộ kiểu cơ bản **chưa được khởi tạo** có thể dẫn tới hành vi không xác định trong những tình huống theo chuẩn ngôn ngữ; không được coi các byte tình cờ tìm thấy là một giá trị đáng tin.

## 4. Kiểu dữ liệu chi phối cách hiểu một giá trị

Xét cùng kí hiệu `42`:

~~~python
a = 42
b = 42.0
c = "42"

assert a == b
assert a != c
assert type(a) is int
assert type(b) is float
assert type(c) is str
~~~

Trong Python:

- `a` tham chiếu đến đối tượng có kiểu `int`.
- `b` tham chiếu đến đối tượng có kiểu `float`.
- `c` tham chiếu đến đối tượng có kiểu `str`.

Giá trị số 42 và 42.0 có thể so sánh bằng nhau theo quy tắc giữa `int` và `float`, nhưng **khác kiểu và có biểu diễn trong bộ nhớ khác nhau**. Chuỗi `"42"` là hai ký tự, không phải số nguyên 42.

### 4.1. Kiểu tĩnh và kiểu động

Trong ngôn ngữ có **kiểu tĩnh**, phép khai báo:

~~~c
int score = 70;
score = 75;
~~~

thường có nghĩa `score` là một đối tượng `int` trong phạm vi tương ứng; không thể trực tiếp gán nó một chuỗi như một giá trị `int` hợp lệ.

Trong Python:

~~~python
score = 70
score = "seventy"
~~~

Tên `score` được ràng buộc lần lượt sang **các đối tượng có kiểu khác nhau**; việc kiểm tra kiểu của phép toán thường diễn ra khi thực thi.

**Lưu ý:** “kiểu tĩnh” không có nghĩa mọi giá trị phải được biết trước khi chạy, và “kiểu động” không có nghĩa dữ liệu không có kiểu. Cả hai đều có **quy tắc về kiểu**, khác ở thời điểm và cơ chế kiểm tra.

### 4.2. Phụ thuộc vào độ rộng biểu diễn

Trong C, kích thước `int`, `long` và các kiểu khác phụ thuộc nền tảng theo các ràng buộc của chuẩn. Trong Python, `int` hỗ trợ số nguyên lớn trong giới hạn tài nguyên.

~~~python
large = 2**100
assert large > 2**64
~~~

Điều này không có nghĩa giá trị ấy chiếm **một ô nhớ 64 bit**: số lớn có thể cần nhiều từ dữ liệu nội bộ. Khi so chi phí thuật toán, đôi khi phải tính **độ dài bit của số**, không giả định mọi phép cộng số nguyên đều có chi phí hằng số với giá trị tùy ý lớn.

## 5. Biến tham chiếu, danh tính đối tượng và aliasing

**Aliasing** xảy ra khi hai hoặc nhiều tên/tham chiếu cho phép truy cập **cùng một thực thể có thể thay đổi**.

~~~python
course_a = {"completed": ["L1"]}
course_b = course_a

assert course_a is course_b

course_b["completed"].append("L2")
assert course_a["completed"] == ["L1", "L2"]
~~~

Không có hai bản sao độc lập của dictionary. Có hai tên cùng tham chiếu **một object**.

### 5.1. Giá trị bằng nhau không đồng nghĩa cùng một object

~~~python
a = [1, 2]
b = [1, 2]

assert a == b
assert a is not b
~~~

Trong Python:

- `==` hỏi **có bằng nhau theo định nghĩa so sánh giá trị** không.
- `is` hỏi **có cùng một đối tượng** không.

Đối với list, `==` so sánh các phần tử, còn hai biểu thức `[1, 2]` riêng trong ví dụ tạo hai list khác nhau.

### 5.2. Thay đối tượng và thay binding là hai hiệu ứng

~~~python
a = ["L1"]
b = a

a = a + ["L2"]    # Tạo một list mới và gán a

assert a == ["L1", "L2"]
assert b == ["L1"]
assert a is not b
~~~

Trong khi:

~~~python
a = ["L1"]
b = a

a += ["L2"]       # Với list, mở rộng object tại chỗ

assert b == ["L1", "L2"]
assert a is b
~~~

Đây là lý do `a = a + [...]` và `a += [...]` **không nhất thiết có cùng tác dụng lên các alias**. Quy tắc chính xác phụ thuộc kiểu đối tượng và cách kiểu đó triển khai các toán tử.

### 5.3. Không suy luận danh tính từ số ID

`id(obj)` trong Python trả một số nguyên định danh object và phân biệt những object **đồng thời còn sống**. Trong CPython, số này thường liên quan đến địa chỉ object, nhưng **không có bảo đảm ngôn ngữ rằng nó là địa chỉ RAM vật lý**, hay rằng ID của object đã bị giải phóng sẽ không bao giờ được dùng lại.

Không dùng `id` để tạo khóa nghiệp vụ bền vững, mã định danh qua tiến trình hoặc cơ chế lưu trữ lâu dài.

### 5.4. Bất biến không có nghĩa mọi thành phần bên trong đều bất biến

Tuple trong Python không cho phép đổi phần tử ở vị trí của tuple, nhưng có thể chứa object mutable:

~~~python
item = (["L1"], "course-1")
item[0].append("L2")

assert item[0] == ["L1", "L2"]
~~~

Tuple giữ cùng tham chiếu đến list; **list bên trong vẫn có thể sửa**. Phải phân biệt **cấu trúc ngoài bất biến** với **tính bất biến sâu** của toàn bộ đồ thị đối tượng.

## 6. Truyền tham số: tên trong hàm trỏ tới gì?

Trong Python, đối số là các object; khi gọi hàm, **tham số cục bộ được ràng buộc tới những object được truyền**. Đôi khi cách này được gọi là *call by sharing* hoặc *pass-by-object-reference*. Nó khác với cách hiểu sai rằng Python sao chép sâu mọi object hoặc một hàm có thể tự thay biến của người gọi chỉ bằng cách gán lại tham số.

### 6.1. Gán lại tham số không gán lại biến người gọi

~~~python
def replace_local(items: list[int]) -> None:
    items = [9, 9]  # Ràng buộc lại tên cục bộ


values = [1, 2]
replace_local(values)
assert values == [1, 2]
~~~

Đối tượng list đầu vào không bị sửa. Tên cục bộ `items` tham chiếu một list mới; tên `values` trong người gọi vẫn tham chiếu object cũ.

### 6.2. Sửa object truyền vào có thể quan sát bên ngoài

~~~python
def append_item(items: list[int]) -> None:
    items.append(9)


values = [1, 2]
append_item(values)
assert values == [1, 2, 9]
~~~

Lời gọi `append` thay đổi object mà cả tham số `items` và biến `values` có thể truy cập.

### 6.3. C có mô hình truyền đối số khác

C thường được mô tả là **truyền tham trị**: đối số được dùng để khởi tạo một đối tượng tham số riêng. Nhưng nếu đối số là **con trỏ**, bản sao con trỏ vẫn có thể chỉ đến cùng vùng nhớ với người gọi:

~~~c
void increment(int *value) {
    if (value != NULL) {
        *value += 1;
    }
}

int main(void) {
    int score = 10;
    increment(&score);
    return score == 11 ? 0 : 1;
}
~~~

`increment` nhận **một bản sao giá trị con trỏ**; khi dùng `*value`, nó truy cập **đối tượng gốc** được con trỏ chỉ tới. Do đó “truyền tham trị” không ngăn hàm sửa dữ liệu của người gọi qua một con trỏ hợp lệ.

### 6.4. Thiết kế giao diện có hợp đồng tác dụng phụ

Một tên như `sorted_copy(values)` thường gợi ý tạo kết quả mới, còn `sort_in_place(values)` gợi ý sửa đầu vào. Dù đặt tên thế nào, tài liệu API nên nói rõ:

- Có được phép sửa đối số không?
- Có tạo bản sao nông hay sâu không?
- Đối tượng trả về có cùng danh tính với đầu vào không?
- Sau ngoại lệ, đầu vào có thể đã sửa một phần không?

Đây là cách biến hiểu biết về tham chiếu thành **hợp đồng có thể kiểm thử**.

## 7. Scope: tên biến được tìm trong phạm vi nào?

**Scope (phạm vi tên)** quy định vị trí trong mã nguồn mà một tên được nhận diện và cách tìm tên đó.

Trong Python, một cách ghi nhớ phổ biến là các vùng **LEGB** khi phân giải tên:

1. **Local** — vùng hàm hiện tại.
2. **Enclosing** — các hàm bao ngoài.
3. **Global** — namespace của module.
4. **Builtins** — các tên dựng sẵn.

### 7.1. Tên giống nhau trong hai phạm vi

~~~python
status = "global"


def display_status():
    status = "local"
    return status


assert display_status() == "local"
assert status == "global"
~~~

Hai tên `status` trong hai phạm vi không phải cùng một binding chỉ vì viết giống nhau.

### 7.2. `global` và `nonlocal`

~~~python
attempts = 0


def record_attempt():
    global attempts
    attempts += 1


record_attempt()
assert attempts == 1
~~~

`global` cho biết phép gán trong hàm nhắm tới tên trong namespace module. Điều này giúp minh họa, nhưng **trạng thái toàn cục mutable** thường làm chương trình khó kiểm thử độc lập nếu nhiều nơi có thể sửa nó.

`nonlocal` cho phép tái gán binding ở một phạm vi hàm bao ngoài:

~~~python
def make_counter():
    count = 0

    def increment():
        nonlocal count
        count += 1
        return count

    return increment


counter = make_counter()
assert counter() == 1
assert counter() == 2
~~~

`count` vẫn được truy cập bởi closure dù lời gọi `make_counter()` đã kết thúc. Điều này dẫn đến câu hỏi quan trọng: **lifetime của giá trị có luôn trùng với lifetime của lần gọi hàm tạo ra nó?** Câu trả lời là không.

### 7.3. Scope khác visibility của object

Một tên cục bộ có thể hết phạm vi truy cập, nhưng object mà nó từng tham chiếu vẫn sống nếu có tham chiếu khác. Scope là câu hỏi **tên được dùng ở đâu**, lifetime là câu hỏi **dữ liệu còn tồn tại đến khi nào**.

### 7.4. Tên không có nghĩa là một vị trí lưu trữ cố định

Trong Python, cùng một tên `item` trong vòng `for` được ràng buộc lại theo từng lần lặp:

~~~python
for item in ["L1", "L2", "L3"]:
    last = item

assert last == "L3"
assert item == "L3"
~~~

Sau vòng lặp trên, tên `item` vẫn được ràng buộc đến phần tử cuối trong phạm vi đang xét. Các ngôn ngữ khác có quy tắc phạm vi biến vòng lặp khác; không nên suy diễn từ Python sang tất cả.

## 8. Lifetime: dữ liệu còn tồn tại trong bao lâu?

**Lifetime** là khoảng thời gian một đối tượng hoặc vùng lưu trữ được coi là còn tồn tại và có thể được sử dụng hợp lệ theo ngữ nghĩa của ngôn ngữ.

Một số trường hợp:

| Loại trạng thái | Ví dụ | Điểm cần hiểu |
| --- | --- | --- |
| Cục bộ trong một lời gọi | Biến tạm dùng để tính tổng | Tên cục bộ không còn được truy cập theo phạm vi sau khi hàm xong |
| Object được trả ra | List tạo trong hàm rồi `return` | Có thể sống tiếp vì người gọi giữ tham chiếu |
| Closure | Biến `count` trong `make_counter` | Môi trường của hàm lồng có thể được giữ lâu hơn lời gọi ngoài |
| Trạng thái module | Cấu hình hoặc cache ở namespace module | Thường gắn với vòng đời của module/tiến trình, có các ngoại lệ do runtime |
| Cấp phát động ở C | Vùng nhớ từ `malloc` | Tồn tại đến khi được giải phóng hợp lệ, hoặc theo điều kiện kết thúc chương trình |
| Dữ liệu đã commit xuống CSDL | Bản ghi đăng ký | Có thể tồn tại vượt qua vòng đời của tiến trình tạo ra nó |

### 8.1. Object trả từ hàm vẫn dùng được

~~~python
def build_progress():
    completed = ["L1", "L2"]
    return completed


result = build_progress()
assert result == ["L1", "L2"]
~~~

Tên cục bộ `completed` của lời gọi đã hết phạm vi khi hàm kết thúc, nhưng object list được trả về và vẫn có tham chiếu `result`. Cách hiểu **“mọi giá trị tạo trong hàm đều bị xóa khi hàm return”** là sai trong Python.

### 8.2. Lifetime và khả năng tới được

Trong các runtime có **garbage collection**, object thường có thể được giải phóng khi không còn **được giữ sống theo quy tắc runtime**. Một object có thể vẫn sống lâu hơn dự kiến vì còn bị tham chiếu từ:

- Cache toàn cục.
- Danh sách lịch sử Undo.
- Closure.
- Callback hoặc event listener.
- Một cấu trúc dữ liệu lớn chưa được dọn.

Đây là một nguyên nhân của **memory retention**: chương trình không còn cần dữ liệu theo nghiệp vụ, nhưng vẫn giữ tham chiếu khiến runtime chưa thể thu hồi.

### 8.3. Lifetime và phạm vi truy cập không đồng nghĩa

Một tên cục bộ không còn truy cập được từ mã hiện tại không bảo đảm object đã được hủy ngay. Ngược lại, một con trỏ trong C có thể vẫn chứa một địa chỉ cũ sau khi vùng nhớ được `free`, nhưng object được trỏ tới **không còn lifetime hợp lệ** để truy cập.

Phân biệt **còn bit của địa chỉ** với **còn quyền sử dụng đối tượng** là nền tảng của an toàn bộ nhớ.

## 9. Stack frame, heap, dữ liệu toàn cục và thanh ghi

Một sơ đồ dạy học quen thuộc về không gian địa chỉ của tiến trình:

~~~text
Không gian địa chỉ ảo của một tiến trình (minh họa)

    +-------------------------------------+
    | Các vùng mapping / thư viện         |
    +-------------------------------------+
    | Stack / các vùng cho luồng          |
    | Khung lời gọi, dữ liệu tạm          |
    +-------------------------------------+
    | Heap / vùng cấp phát động           |
    | Object, cấu trúc dữ liệu            |
    +-------------------------------------+
    | Dữ liệu toàn cục / tĩnh             |
    +-------------------------------------+
    | Mã máy / vùng chỉ đọc                |
    +-------------------------------------+

    Sơ đồ không theo tỷ lệ, không phản ánh
    địa chỉ hay thứ tự vùng ở mọi hệ điều hành.
~~~

Đây là **mô hình khái niệm**, không phải luật rằng tất cả chương trình và kiến trúc có bố trí giống hệt. Layout thực tế phụ thuộc **hệ điều hành, runtime, ABI, ASLR, bộ cấp phát, bảo vệ bộ nhớ và tối ưu hóa**.

### 9.1. Stack và stack frame

Khi gọi hàm, nhiều hệ thống lưu một **khung lời gọi** gồm thông tin quay về, tham số, biến cục bộ hoặc dữ liệu tạm, tùy calling convention và tối ưu hóa.

~~~text
main()
  |
  +---> enroll()
           |
           +---> validate()
                    |
                    +---> parse_course_id()

Khi parse_course_id() trả về, quyền điều khiển
quay lại validate(), rồi enroll(), rồi main().
~~~

Những lời gọi lồng nhau thường có thứ tự hoàn tất **LIFO**. Nhưng không nên khẳng định **mọi biến cục bộ đều thực sự nằm trên stack vật lý**: trình biên dịch có thể giữ chúng trong thanh ghi, loại bỏ, hoặc cấp phát ở nơi khác theo ngữ nghĩa ngôn ngữ.

### 9.2. Heap

**Heap** trong ngữ cảnh bộ nhớ là khu vực/cơ chế cấp phát động cho các object có vòng đời không nhất thiết khớp với một khung lời gọi.

Trong Python, list và dict thường được runtime quản lý như các object cấp phát động; một tên cục bộ có thể chỉ giữ **tham chiếu** đến object đó.

~~~python
def make_items():
    return ["L1", "L2"]


items = make_items()
assert items[0] == "L1"
~~~

List vẫn tồn tại sau khi hàm kết thúc. `items` không cần là bản sao nội dung của list đặt trong một vùng “stack cục bộ”.

### 9.3. Dữ liệu tĩnh và toàn cục

Trong C, các đối tượng có **static storage duration** có lifetime kéo dài trong quá trình thực thi chương trình theo các quy tắc chuẩn. Trong Python, biến ở namespace module được ràng buộc theo quá trình chạy/import module, nhưng có thể bị gán lại và không nhất thiết tương ứng một ô dữ liệu tĩnh kiểu C.

### 9.4. Thanh ghi CPU

CPU có **thanh ghi** giữ các giá trị đang xử lý như toán hạng, chỉ số hoặc địa chỉ. Trình biên dịch có thể đặt một biến nguồn vào thanh ghi, thậm chí không dành riêng một vị trí lưu trữ dài hạn cho nó. Một số biểu thức bị tính trước hoặc loại bỏ khi kết quả không cần.

Điều đó giúp giải thích vì sao **một tên trong mã nguồn không bảo đảm ánh xạ một–một với một địa chỉ RAM**.

## 10. C: object tự động, con trỏ và cấp phát động

C làm rõ hơn sự khác nhau giữa **giá trị**, **địa chỉ** và **thời gian sống của vùng lưu trữ**.

### 10.1. Biến cục bộ kiểu `int` và địa chỉ

~~~c
#include <stdio.h>

int main(void) {
    int score = 70;
    int *pointer = &score;

    printf("score = %d\n", score);
    printf("address = %p\n", (void *)&score);

    *pointer = 75;
    printf("score = %d\n", score);
    return 0;
}
~~~

Các ký hiệu:

- `score`: đối tượng có kiểu `int`, giá trị ban đầu 70.
- `&score`: địa chỉ của object `score` theo ngữ nghĩa C.
- `pointer`: một **đối tượng con trỏ** giữ giá trị địa chỉ phù hợp.
- `*pointer`: phép **giải tham chiếu** để truy cập object đang được chỉ tới.

Sau `*pointer = 75`, đọc `score` cho 75. Đây là một dạng **aliasing**: truy cập cùng đối tượng qua tên trực tiếp hoặc qua con trỏ.

### 10.2. Địa chỉ không phải số nguyên tùy ý

Không được xem mọi số nguyên như địa chỉ hợp lệ rồi tự giải tham chiếu. Trong C, hợp lệ của một con trỏ phụ thuộc vùng nhớ, kiểu, alignment, lifetime của object và nhiều quy tắc khác. Ép số nguyên không có nguồn gốc phù hợp thành con trỏ rồi đọc từ đó có thể dẫn tới hành vi không xác định hoặc lỗi bảo vệ bộ nhớ.

`%p` trong `printf` được dùng để hiển thị con trỏ theo cách triển khai; không nên suy luận từ chuỗi in ra rằng đó là **địa chỉ RAM vật lý**.

### 10.3. Cấp phát động an toàn với `malloc`/`free`

~~~c
#include <stdlib.h>

int main(void) {
    int *score = malloc(sizeof *score);
    if (score == NULL) {
        return 1;          /* Không cấp phát được */
    }

    *score = 70;
    *score += 5;

    int result = *score;
    free(score);
    score = NULL;          /* Không giữ con trỏ cũ trong biến này */

    return result == 75 ? 0 : 1;
}
~~~

Ý nghĩa:

1. `malloc` yêu cầu một vùng nhớ đủ chứa một `int`.
2. Khi thành công, trả con trỏ đến vùng cấp phát.
3. Chương trình khởi tạo giá trị trước khi đọc.
4. `free` kết thúc quyền sử dụng vùng cấp phát theo hợp đồng.
5. Tên `score` được gán `NULL` để tránh vô tình dùng lại con trỏ cũ **trong chính biến ấy**.

Việc đặt `score = NULL` **không làm các bản sao khác của con trỏ trở nên hợp lệ** và cũng không tự cập nhật những alias. Nếu `other = score` trước `free`, `other` có thể trở thành **dangling pointer** sau khi giải phóng.

### 10.4. Tránh rò rỉ và dùng sau giải phóng

Các lỗi cần nhận biết:

- **Memory leak:** vùng được cấp phát nhưng không còn cách thu hồi theo chương trình, thường do mất con trỏ có quyền quản lý.
- **Use-after-free:** truy cập vùng nhớ sau khi lifetime của object đã kết thúc.
- **Double-free:** giải phóng không hợp lệ một vùng đã giải phóng trước đó.
- **Buffer overflow:** ghi vượt ngoài vùng object được phép truy cập.

Những lỗi này không chỉ làm chương trình sụp đổ; chúng còn có thể là lỗ hổng bảo mật. Không có quy tắc “nếu chưa crash thì con trỏ còn hợp lệ”.

## 11. Mảng, địa chỉ liên tiếp và phép dịch chỉ số

Trong C, các phần tử của một mảng có cùng kiểu được đặt **liên tiếp theo quy tắc biểu diễn mảng**. Ví dụ:

~~~c
int scores[3] = {70, 80, 90};
int first = scores[0];
int second = scores[1];
~~~

Với `sizeof(int)=4` trên một hệ thống cụ thể, địa chỉ đầu của các phần tử có thể cách nhau 4 byte. Nhưng **không được giả định mọi hệ thống đều có `int` 4 byte**.

### 11.1. Công thức địa chỉ trong mô hình mảng liên tiếp

Nếu phần tử có kích thước \(w\) byte và phần tử đầu có địa chỉ cơ sở \(B\), phần tử thứ \(i\) ở:

\[
\operatorname{addr}(a[i])=B+i\cdot w
\]

trong mô hình tuyến tính phù hợp, với \(0\le i<n\).

Ví dụ \(B=1000\), \(w=4\):

~~~text
Phần tử         a[0]       a[1]       a[2]
Địa chỉ         1000       1004       1008
Giá trị           70         80         90
~~~

Đây là **giả lập địa chỉ** phục vụ hiểu cách tính offset, không phải địa chỉ đo từ chương trình thật.

### 11.2. Vì sao truy cập theo chỉ số thường \(O(1)\)?

Với mảng hỗ trợ truy cập trực tiếp, vị trí phần tử được tính từ \(B\), \(i\) và kích thước phần tử bằng số phép toán hằng số. Do đó, trong mô hình RAM với chỉ số hợp lệ, truy cập `a[i]` là \(O(1)\).

Nhưng:

- Dữ liệu có thể chưa nằm trong CPU cache.
- Phải nạp trang bộ nhớ từ nơi khác hoặc chờ thiết bị.
- Kiểm tra biên có thể cần thêm thao tác.
- Giá trị phần tử có thể là object có kích thước phức tạp.

Vì vậy \(O(1)\) không có nghĩa **mọi lần truy cập có độ trễ bằng nhau**.

### 11.3. List Python không phải mảng `int` C

Trong CPython phổ biến, `list` quản lý một mảng **tham chiếu đến các đối tượng Python**, không phải tự động lưu mỗi số nguyên Python như một `int` C liên tiếp.

~~~python
scores = [70, 80, 90]
assert scores[1] == 80
~~~

Các ô tham chiếu có thể nằm liên tiếp trong một vùng dữ liệu nội bộ; những object số nguyên có thể nằm ở vị trí khác. Đây là một **chi tiết triển khai hữu ích để hình dung** của CPython, không phải cam kết layout của mọi trình thông dịch Python.

### 11.4. Đệm bộ nhớ, alignment và endianness

Biểu diễn một cấu trúc có thể có **padding** để phù hợp yêu cầu alignment. Thứ tự các byte của một giá trị nhiều byte phụ thuộc **endianness** của nền tảng hoặc giao thức.

Ví dụ, số 32-bit `0x12345678` có thể nằm theo thứ tự byte:

~~~text
Big-endian:     12 34 56 78
Little-endian:  78 56 34 12
~~~

Khi trao đổi dữ liệu qua mạng hoặc ghi tệp nhị phân, cần **định dạng dữ liệu công khai**. Không nên gửi nguyên byte của một `struct` C rồi mặc định máy khác có cùng padding, độ rộng kiểu và thứ tự byte.

## 12. Object, tham chiếu và danh tính trong Python

Python có một **mô hình đối tượng**: giá trị mà chương trình thao tác là các object có danh tính, kiểu và giá trị. Những tên trong namespace được ràng buộc với object.

~~~python
course = {"id": "CS-101", "open": True}
alias = course

assert alias is course
assert alias["id"] == "CS-101"
~~~

### 12.1. Đối tượng có thể được chia sẻ bởi nhiều cấu trúc

~~~python
lesson = {"title": "Biến và bộ nhớ"}
catalog = [lesson]
featured = {"lesson": lesson}

lesson["title"] = "Biến, vị trí và giá trị"

assert catalog[0]["title"] == "Biến, vị trí và giá trị"
assert featured["lesson"]["title"] == "Biến, vị trí và giá trị"
~~~

`catalog`, `featured` và `lesson` đều giữ đường tham chiếu đến **cùng dictionary**. Đây là một **đồ thị đối tượng**, không phải một bảng trong đó mọi cấu trúc tự động sở hữu bản sao.

### 12.2. Garbage collection và tham chiếu

Trong CPython, cơ chế quản lý bộ nhớ thường bao gồm **đếm tham chiếu** và một bộ thu gom để xử lý những chu trình tham chiếu thích hợp. Những triển khai Python khác có thể dùng chiến lược khác.

Không nên viết mã phụ thuộc vào giả định “ngay khi `del x` thì object chắc chắn được thu hồi và tài nguyên ngoài được đóng lập tức”.

~~~python
items = ["L1"]
alias = items
del items

assert alias == ["L1"]
~~~

`del items` loại **binding tên `items`** ở phạm vi đó; object list vẫn có thể truy cập qua `alias`. Nếu cần đóng tệp, socket hoặc giao dịch đúng lúc, hãy dùng **context manager/đóng tường minh**, không trông chờ thời điểm garbage collection.

### 12.3. Bộ nhớ của object không bằng bộ nhớ của tên

Một danh sách lớn có thể được nhiều tên tham chiếu. Nếu tạo `backup = original`, việc gán **không tự sao chép hàng triệu phần tử**. Nếu dùng `backup = original.copy()`, sẽ tạo một container mới và sao chép tham chiếu các phần tử ở mức ngoài.

Chi phí bộ nhớ do đó phụ thuộc **số object thực sự được tạo** và cách dữ liệu được chia sẻ, không chỉ số tên biến.

## 13. Sao chép nông, sao chép sâu và đồ thị đối tượng

Giả sử hồ sơ khóa học chứa danh sách bài học:

~~~python
profile = {
    "course": "CS-101",
    "lessons": [{"id": "L1", "done": False}],
}
~~~

### 13.1. Gán tên: không tạo bản sao

~~~python
alias = profile
assert alias is profile
~~~

Mọi sửa đổi trên object `profile` cũng được quan sát qua `alias`.

### 13.2. Sao chép nông

~~~python
shallow = profile.copy()

assert shallow is not profile
assert shallow["lessons"] is profile["lessons"]

shallow["course"] = "CS-102"
assert profile["course"] == "CS-101"

shallow["lessons"][0]["done"] = True
assert profile["lessons"][0]["done"] is True
~~~

Dictionary ngoài là object mới, nhưng **danh sách và dictionary lồng bên trong vẫn được chia sẻ**.

### 13.3. Sao chép sâu

~~~python
import copy

original = {
    "course": "CS-101",
    "lessons": [{"id": "L1", "done": False}],
}

deep = copy.deepcopy(original)
deep["lessons"][0]["done"] = True

assert original["lessons"][0]["done"] is False
assert deep["lessons"][0]["done"] is True
~~~

`deepcopy` cố tạo các bản sao thích hợp của những object được tham chiếu theo cơ chế Python, có ghi nhớ để xử lý một số cấu trúc chia sẻ/chu trình. Nhưng nó **không thể được coi là nhân bản độc lập mọi tài nguyên** như socket, kết nối database, tiến trình hoặc lock. Một số kiểu tự định nghĩa còn có quy tắc sao chép riêng.

### 13.4. Chọn sao chép hay chia sẻ

| Phương án | Khi nào hữu ích | Đánh đổi |
| --- | --- | --- |
| Gán cùng tham chiếu | Cần phối hợp trên cùng một object | Các sửa đổi có thể lan tới nhiều người giữ tham chiếu |
| Shallow copy | Cần một container ngoài mới, phần tử bất biến hoặc cố ý chia sẻ | Object lồng mutable vẫn chia sẻ |
| Deep copy | Cần snapshot độc lập của cấu trúc có thể sao chép | Tốn thời gian/bộ nhớ và có giới hạn với tài nguyên đặc biệt |
| Dữ liệu bất biến / phiên bản hóa | Muốn giá trị ổn định, dễ so sánh phiên bản | Có thể có chi phí tạo bản mới hoặc cấu trúc hỗ trợ |

Trong ứng dụng Undo/Redo, **lưu alias** thay vì snapshot của trạng thái mutable là lỗi phổ biến: sửa hiện tại đồng thời sửa luôn “lịch sử”.

## 14. Closure: biến có thể tồn tại lâu hơn lời gọi tạo ra nó

Ở phần scope, ta đã thấy `nonlocal`. Xét thêm một ví dụ: tạo các bộ đếm độc lập.

~~~python
def make_counter(start: int = 0):
    count = start

    def increment(step: int = 1) -> int:
        nonlocal count
        count += step
        return count

    return increment


counter_a = make_counter()
counter_b = make_counter(100)

assert counter_a() == 1
assert counter_a(2) == 3
assert counter_b() == 101
assert counter_a() == 4
~~~

Lời gọi `make_counter()` đã kết thúc, nhưng hàm `increment` được trả về vẫn có thể truy cập binding `count` thuộc môi trường bao ngoài. Mỗi lần tạo counter có **một môi trường riêng** và do đó một tiến trình thay đổi trạng thái riêng.

### 14.1. Vì sao tên cục bộ không nhất thiết bị mất sau `return`?

Trong mô hình đơn giản “biến cục bộ nằm trên stack”, có thể tưởng tượng `count` sẽ biến mất cùng stack frame của `make_counter`. Nhưng một closure cần giữ môi trường có thể tiếp tục được tham chiếu; runtime phải thực hiện cách lưu trữ phù hợp với ngữ nghĩa đó.

Một triển khai có thể **đưa dữ liệu bị capture ra vùng quản lý có lifetime dài hơn**, hoặc tổ chức nó dưới dạng object môi trường. Đây là ví dụ việc **lifetime không thể được suy ra chỉ từ vị trí tên xuất hiện trong mã nguồn**.

### 14.2. Late binding trong closure của Python

Một lỗi nổi tiếng:

~~~python
funcs = []

for i in range(3):
    funcs.append(lambda: i)

assert [f() for f in funcs] == [2, 2, 2]
~~~

Các hàm được tạo trong vòng lặp này đều tra cứu cùng binding `i` trong phạm vi bao quanh khi được **gọi sau đó**; tới lúc gọi, `i` có giá trị cuối cùng 2.

Nếu muốn chụp **giá trị ở mỗi lần lặp**:

~~~python
funcs = []

for i in range(3):
    funcs.append(lambda i=i: i)

assert [f() for f in funcs] == [0, 1, 2]
~~~

Ở đây tham số mặc định được đánh giá khi tạo từng lambda, làm mỗi hàm giữ một giá trị mặc định riêng. Với object mutable, **giữ một tham chiếu tại thời điểm tạo** không tự tạo **bản sao sâu** của object đó; phải xét tiếp aliasing.

### 14.3. Closure cũng là một dạng trạng thái

Đối với `counter_a`, trạng thái `count` không được công bố trực tiếp nhưng thay đổi sau từng lời gọi. Khi kiểm thử, gọi hai lần liên tiếp có thể cho hai kết quả khác nhau trên **cùng đối tượng hàm**, vì trạng thái đã thay đổi.

Nếu cần một hàm **thuần** với cùng đầu vào cho cùng đầu ra, hãy truyền trạng thái vào và trả trạng thái mới thay vì giữ trạng thái ẩn trong closure.

## 15. Quản lý bộ nhớ: cấp phát, thu hồi và quyền sở hữu

Muốn một chương trình chạy bền vững, không chỉ cần tính kết quả đúng mà còn phải quản lý **vòng đời các object và tài nguyên**.

### 15.1. Ai có quyền sử dụng và giải phóng?

Trong C:

~~~c
int *numbers = malloc(10 * sizeof *numbers);
if (numbers == NULL) {
    /* Báo lỗi và thoát theo hợp đồng */
} else {
    /* Khởi tạo và sử dụng các phần tử hợp lệ. */
    free(numbers);
    numbers = NULL;
}
~~~

Chương trình có trách nhiệm bảo đảm:

- Không dùng vùng nhớ trước khi cấp phát thành công.
- Không đọc các giá trị chưa khởi tạo.
- Không truy cập vượt mười phần tử.
- Không `free` cùng vùng cấp phát sai cách nhiều lần.
- Không tiếp tục giải tham chiếu sau khi lifetime của vùng cấp phát chấm dứt.

Khái niệm **ownership** giúp trả lời ai chịu trách nhiệm giải phóng và ai được phép mượn/truy cập vùng nhớ. Các ngôn ngữ và thư viện có thể áp dụng quy tắc khác nhau.

### 15.2. Ownership và borrowing trong ngôn ngữ có hệ thống kiểu hỗ trợ

Một số ngôn ngữ, chẳng hạn Rust, thể hiện quyền sở hữu và quyền mượn trong hệ thống kiểu để ngăn nhiều tình huống sử dụng bộ nhớ sai **tại thời điểm biên dịch**.

Không nên đồng nhất:

- **Ownership**: quyền và trách nhiệm quản lý dữ liệu.
- **Mutability**: dữ liệu có được thay đổi hay không.
- **Aliasing**: có bao nhiêu đường tham chiếu đến dữ liệu.
- **Lifetime**: dữ liệu hợp lệ trong khoảng thời gian nào.

Chúng liên quan nhưng là các khái niệm khác nhau. Một đối tượng immutable vẫn có thể được nhiều nơi tham chiếu; một vùng được sở hữu duy nhất vẫn có thể mutable.

### 15.3. Garbage collection không phải phép màu

Trong các hệ thống có GC, runtime chịu phần việc thu hồi nhiều object không còn được giữ sống. Nhưng GC **không thay thế**:

- Quyết định giữ cache tới bao giờ.
- Đóng socket và kết nối.
- Kết thúc giao dịch.
- Giới hạn lịch sử Undo.
- Xóa các tham chiếu không còn cần.

Nếu một danh sách toàn cục cố ý giữ một triệu object, GC thường **không thể đoán rằng ứng dụng muốn bỏ chúng**. Về mặt runtime, chúng vẫn còn được tham chiếu.

### 15.4. Vòng tham chiếu

~~~python
a = []
b = []

a.append(b)
b.append(a)
~~~

Hai list tham chiếu nhau thành một chu trình. Khi không còn tham chiếu bên ngoài, runtime cần chiến lược xử lý chu trình nếu muốn thu hồi; **đếm tham chiếu thuần túy** không đủ để giải phóng mọi chu trình.

Khả năng và thời điểm thu gom phụ thuộc triển khai, các quy tắc về finalizer và trạng thái chương trình. Không nên xây logic nghiệp vụ dựa vào một thời điểm thu hồi xác định.

### 15.5. Tài nguyên ngoài bộ nhớ cần vòng đời riêng

~~~python
def read_course_file(path: str) -> str:
    with open(path, encoding="utf-8") as file:
        return file.read()
~~~

`with` làm rõ rằng file được đóng khi thoát khỏi khối theo hợp đồng của context manager. Tương tự, kết nối CSDL hoặc khóa có thể được quản lý trong một phạm vi rõ ràng.

**Thời điểm không còn object Python** không phải chính sách đủ tin cậy để giải phóng mọi tài nguyên bên ngoài.

## 16. Trình biên dịch có thể tối ưu hóa biến nguồn

Người học thường hình dung:

> “Mỗi khai báo biến tạo đúng một ô RAM, rồi mọi phép gán là ghi vào ô đó.”

Đó là một mô hình dạy học có ích cho thuật toán đơn giản, nhưng không phải cam kết của trình biên dịch hoặc runtime hiện đại.

### 16.1. Một ví dụ tính toán có thể không cần ô riêng

~~~c
int add_two(int x) {
    int y = x + 2;
    return y;
}
~~~

Một trình biên dịch tối ưu có thể sinh mã máy **tính x+2 và trả về trực tiếp** mà không tạo vùng RAM riêng cho `y`. Giá trị có thể nằm trong thanh ghi hoặc được tính theo cách khác.

Điều cốt lõi là chương trình phải giữ **hành vi quan sát được** theo ngữ nghĩa ngôn ngữ trong các điều kiện hợp lệ, chứ không nhất thiết giữ mỗi bước lưu trữ đúng như cách người mới học tưởng tượng.

### 16.2. Tối ưu loại bỏ phép gán không cần thiết

~~~python
def compute_score(base: int) -> int:
    provisional = base + 5
    final = provisional * 2
    return final
~~~

Về ngữ nghĩa, hai tên `provisional` và `final` giúp người đọc hiểu các bước. Nhưng một trình biên dịch/JIT có thể lựa chọn biểu diễn các bước bằng **ít vị trí lưu trữ hơn**, khi điều đó không làm đổi hành vi bắt buộc.

Không nên suy ra từ ví dụ Python rằng mọi trình thông dịch đều thực hiện tối ưu giống nhau. Đây là **khả năng của hệ thống biên dịch/thực thi**, không phải một bảo đảm cụ thể về bytecode hoặc assembly.

### 16.3. SSA: nhiều phiên bản của một biến

Trong các dạng biểu diễn trung gian của trình biên dịch, **Static Single Assignment (SSA)** đặt mỗi giá trị được định nghĩa trong một phiên bản tên riêng:

~~~text
Mã nguồn:
    x = 3
    x = x + 1
    x = x * 2

Cách biểu diễn khái niệm:
    x_1 = 3
    x_2 = x_1 + 1
    x_3 = x_2 * 2
~~~

SSA làm quan hệ **giá trị nào phụ thuộc giá trị nào** rõ hơn, hỗ trợ các phân tích và tối ưu hóa. Những tên `x_1`, `x_2` không có nghĩa runtime nhất thiết phải cấp phát ba ô RAM riêng.

### 16.4. Rẽ nhánh và phép hợp nhất giá trị

~~~text
if condition:
    x = 10
else:
    x = 20
use(x)
~~~

Trong SSA, trình biên dịch thường dùng một cơ chế hợp nhất như **phi function** tại điểm hai luồng điều khiển gặp nhau:

~~~text
nhánh True:  x_1 = 10
nhánh False: x_2 = 20
hợp nhất:   x_3 = phi(x_1, x_2)
~~~

`phi` ở đây là **ký hiệu của biểu diễn trung gian**, không phải hàm Python được gọi tại runtime trong mọi cách cài đặt.

### 16.5. Vì sao debugger có thể báo “optimized out”?

Khi chương trình biên dịch tối ưu cao, một tên trong mã nguồn có thể:

- Chỉ tồn tại trong một khoảng ngắn.
- Được giữ trong thanh ghi khác nhau theo thời điểm.
- Được tính lại khi cần.
- Bị loại bỏ nếu không ảnh hưởng kết quả.

Debugger có thể không hiển thị giá trị biến tại một vị trí cụ thể, dù tên đó xuất hiện trong mã. Đây không tự động là lỗi của debugger; nó có thể phản ánh **sự khác biệt giữa mô hình mã nguồn và mã máy tối ưu**.

## 17. Bộ nhớ ảo: địa chỉ chương trình không phải địa chỉ RAM vật lý

Trong hệ điều hành hiện đại, một tiến trình thường nhìn thấy **không gian địa chỉ ảo**. CPU cùng cơ chế quản lý bộ nhớ và hệ điều hành ánh xạ những địa chỉ ảo này đến các khung trang vật lý hoặc cơ chế lưu trữ liên quan, khi cần.

~~~text
Tiến trình A                  Bộ nhớ vật lý (minh họa)
-----------------           ------------------------
Địa chỉ ảo 0x1000 ----+
                      +----> khung trang vật lý X

Tiến trình B
-----------------
Địa chỉ ảo 0x1000 ---------> khung trang vật lý Y

Hai tiến trình có thể dùng cùng GIÁ TRỊ địa chỉ ảo
nhưng không nhất thiết truy cập cùng bộ nhớ vật lý.
~~~

Ngược lại, hệ điều hành cũng có thể tạo **vùng bộ nhớ chia sẻ** để nhiều tiến trình ánh xạ tới cùng trang vật lý theo cơ chế đã quy định.

### 17.1. Trang bộ nhớ và bảng ánh xạ

Các vùng bộ nhớ thường được quản lý theo **trang (page)**. Bảng trang và các cấu trúc phần cứng liên quan hỗ trợ dịch địa chỉ, kiểm tra quyền và xử lý truy cập không hợp lệ.

Một trang có thể có quyền như:

- Đọc.
- Ghi.
- Thực thi.

Nếu chương trình cố ghi vào vùng chỉ đọc hoặc truy cập một địa chỉ không được ánh xạ hợp lệ, hệ điều hành có thể gửi tín hiệu lỗi/trap hoặc thực hiện cơ chế xử lý khác. Tên và hành vi lỗi phụ thuộc nền tảng.

### 17.2. Page fault không luôn là lỗi ứng dụng

**Page fault** là sự kiện khi một truy cập cần xử lý bởi cơ chế quản lý bộ nhớ; nó có thể:

- Kích hoạt cấp phát trang theo nhu cầu.
- Nạp dữ liệu từ nơi lưu trữ nếu vùng ánh xạ cho phép.
- Phát hiện truy cập không hợp lệ và báo lỗi.

Vì vậy không nên đồng nhất **mọi page fault** với “chương trình sai con trỏ”; nhiều page fault được xử lý bình thường để tiếp tục thực thi.

### 17.3. ASLR và địa chỉ thay đổi giữa các lần chạy

**Address Space Layout Randomization (ASLR)** có thể thay đổi vị trí ánh xạ các vùng bộ nhớ giữa các lần chạy nhằm tăng khó khăn cho một số kiểu tấn công.

Do đó, giá trị số của một địa chỉ được in hôm nay không phải ID đáng tin cho một object ở lần chạy sau. Địa chỉ cũng không phải **khóa nghiệp vụ** để lưu trên CSDL.

### 17.4. Bộ nhớ ảo và cấp phát thực tế

Một yêu cầu cấp phát có thể được chấp nhận bởi allocator/runtime nhưng bộ nhớ vật lý chưa nhất thiết được cấp ngay theo cách người dùng tưởng. Hệ thống có thể áp dụng **cấp phát theo nhu cầu, paging và nhiều chính sách tài nguyên**.

Không nên kết luận “đã tạo một vùng 1 GiB trong địa chỉ ảo thì chắc chắn tiến trình đang chiếm đúng 1 GiB RAM vật lý”. Cần phân biệt **virtual size**, **resident memory**, lượng object thực dùng và giới hạn hệ thống.

## 18. CPU cache và tính cục bộ dữ liệu

Ngay cả khi hai cách lưu trữ có cùng độ phức tạp tiệm cận, tốc độ thực tế vẫn có thể rất khác do **tính cục bộ bộ nhớ (memory locality)**.

### 18.1. Mảng liên tiếp và danh sách liên kết

~~~text
Mảng:
  [A][B][C][D][E][F]
   ^  ^  ^  ^
  Các phần tử ở gần nhau

Danh sách liên kết:
  [A,next] ----> [B,next] ----> [C,next]
     ở X            ở Y           ở Z
  Các nút có thể phân tán trong bộ nhớ
~~~

Đọc mảng theo thứ tự có thể tận dụng cache và prefetching tốt hơn, vì dữ liệu gần nhau. Danh sách liên kết cần theo con trỏ đến nút tiếp theo; các nút có thể nằm xa nhau, làm độ trễ truy cập lớn hơn.

### 18.2. Độ phức tạp và thực nghiệm

Với mảng có \(n\) phần tử:

- Truy cập theo chỉ số trong mô hình RAM thường \(O(1)\).
- Quét một lượt thường \(O(n)\).

Nhưng biểu thức \(O(n)\) **không mô tả** số lần cache miss, độ rộng băng thông bộ nhớ, vectorization hay chi phí page fault.

Một chương trình có ít phép toán hơn nhưng truy cập bộ nhớ ngẫu nhiên có thể chạy chậm hơn chương trình quét tuyến tính, tùy dữ liệu và phần cứng.

### 18.3. Tại sao “dữ liệu giống nhau” chưa chắc dùng bộ nhớ giống nhau?

Một triệu số nguyên có thể được lưu:

- Dưới dạng `list` tham chiếu các object `int` Python.
- Trong mảng số có kiểu cố định của một thư viện.
- Trong tệp nhị phân memory-mapped.
- Trong bảng CSDL có chỉ mục và metadata.

Các lựa chọn có **mô hình object, overhead, layout, độ chính xác kiểu và cách truy cập khác nhau**. So sánh bộ nhớ phải chỉ ra **biểu diễn cụ thể**, không chỉ nói “một triệu số”.

## 19. Thực thi đồng thời: cùng dữ liệu, nhiều luồng đọc/ghi

Một chương trình đơn luồng có thể được suy luận theo chuỗi:

\[
S_0\to S_1\to S_2.
\]

Nhưng nếu hai luồng/tiến trình thao tác trên một trạng thái được chia sẻ, các phép đọc và ghi có thể **xen kẽ** theo những cách khác nhau.

### 19.1. Lost update

Giả sử biến dùng chung `completed_count = 0`. Hai tác vụ đều thực hiện logic:

~~~text
đọc completed_count
cộng 1
ghi completed_count
~~~

Một lịch thực thi:

~~~text
Tác vụ A: đọc 0
Tác vụ B: đọc 0
Tác vụ A: tính 1
Tác vụ B: tính 1
Tác vụ A: ghi 1
Tác vụ B: ghi 1
~~~

Kết quả là **1** dù có hai yêu cầu tăng. Đây là **lost update**.

### 19.2. Một dòng `+=` không tự bảo đảm nguyên tử

~~~python
completed_count += 1
~~~

Biểu thức này có thể bao gồm các thao tác đọc, tính và ghi ở mức thực thi. Không được dựa vào việc nó chỉ có một dòng mã hoặc vào chi tiết tình cờ của một phiên bản runtime để chứng minh nó là **một hành động nguyên tử** trước mọi luồng.

### 19.3. Khóa bảo vệ trạng thái trong cùng tiến trình

~~~python
import threading


class Counter:
    def __init__(self) -> None:
        self._value = 0
        self._lock = threading.Lock()

    def increment(self) -> None:
        with self._lock:
            self._value += 1

    def get(self) -> int:
        with self._lock:
            return self._value


counter = Counter()
counter.increment()
assert counter.get() == 1
~~~

Khi tất cả luồng cùng tuân thủ giao diện này đối với **cùng một instance**, khóa bảo vệ phép cập nhật đọc–sửa–ghi. Cơ chế này **không đồng bộ nhiều tiến trình độc lập** đang giữ các bản sao trạng thái, hoặc các máy khác nhau qua mạng.

### 19.4. Nếu giữ trạng thái trong cơ sở dữ liệu?

Khi số bài hoàn thành được lưu trong CSDL, cần xem xét:

- Giao dịch.
- Cập nhật nguyên tử.
- Ràng buộc duy nhất theo người học và bài học.
- Chính sách cô lập transaction.
- Cơ chế retry sau xung đột.

Không nên tính `completed_count` chỉ bằng cộng 1 trên một snapshot cũ nếu hai yêu cầu có thể cùng xử lý một bài học. **Lưu tập ID hoàn thành với unique constraint** có thể phản ánh nghiệp vụ “mỗi bài tính một lần” tốt hơn một bộ đếm cộng trừ không được bảo vệ.

## 20. Memory model: thứ tự nhìn thấy và đồng bộ

Khi nhiều luồng dùng dữ liệu chung, vấn đề không chỉ là **hai thao tác tăng bị xen kẽ**. CPU, compiler và runtime còn có thể tối ưu, lưu đệm hoặc sắp xếp thao tác trong phạm vi được ngôn ngữ cho phép.

### 20.1. Thứ tự mã nguồn không đủ để suy ra thứ tự quan sát giữa luồng

Giả sử hai biến:

~~~text
data = 0
ready = false
~~~

Một luồng có logic:

~~~text
data = 42
ready = true
~~~

Luồng khác:

~~~text
if ready:
    use(data)
~~~

Không thể khẳng định mô hình này luôn an toàn trong mọi ngôn ngữ chỉ vì **trong mã nguồn** lệnh ghi `data` đứng trước `ready`. Cần cơ chế **synchronization/happens-before** theo **memory model của ngôn ngữ và nền tảng**.

Trong C/C++, truy cập xung đột không được đồng bộ giữa các luồng có thể tạo **data race** với hậu quả nghiêm trọng theo quy tắc ngôn ngữ. Trong Java, C#, Rust, Python hay các runtime khác, cần dùng công cụ đồng bộ được tài liệu hóa, không tự suy diễn từ một sơ đồ chung.

### 20.2. Atomicity, visibility và ordering

Ba thuộc tính liên quan nhưng khác nhau:

- **Atomicity:** thao tác được quan sát như một đơn vị không thể bị xen ngang theo hợp đồng.
- **Visibility:** dữ liệu đã ghi bởi một luồng khi nào được luồng khác nhìn thấy?
- **Ordering:** những thao tác có thứ tự quan sát được như thế nào?

Một phép ghi nguyên tử trên một biến **không tự bảo đảm toàn bộ chuỗi nhiều biến là giao dịch nguyên tử**. Muốn bảo đảm bất biến giữa `count` và `total`, có thể phải đặt cả hai vào cùng vùng khóa, đối tượng immutable thay thế theo một cơ chế nguyên tử, hoặc một giao dịch phù hợp.

### 20.3. Khi nào sử dụng cơ chế nào?

| Bài toán | Cơ chế thường cân nhắc | Điều cần xác minh |
| --- | --- | --- |
| Nhiều luồng cùng tăng bộ đếm | Lock hoặc atomic counter | Ngữ nghĩa tăng và memory ordering |
| Một producer, một consumer | Queue đồng thời | Quy tắc đưa/lấy, đóng queue |
| Nhiều yêu cầu ghi một bản ghi CSDL | Transaction, CAS/version, constraint | Isolation, deadlock, retry |
| Nhiều tiến trình dùng chung dữ liệu | Shared memory + đồng bộ hoặc CSDL/IPC | Cơ chế đồng bộ xuyên tiến trình |
| Nhiều máy cập nhật cùng thực thể | Giao thức phân tán, transaction phù hợp | Tính nhất quán, timeout, idempotency |

Không có “một lock Python” tự động giải quyết tất cả các tầng.

## 21. Bộ nhớ, lưu trữ và dữ liệu qua ranh giới tiến trình

Khi một object được serialize ra JSON, ghi vào cơ sở dữ liệu hoặc gửi qua mạng, các **tham chiếu nội bộ trong tiến trình** không còn giữ nguyên ý nghĩa trừ khi giao thức được thiết kế để mô tả quan hệ đó.

### 21.1. Serialization truyền biểu diễn giá trị

~~~python
import json

course = {
    "id": "CS-101",
    "completed": ["L1"],
}

payload = json.dumps(course)
restored = json.loads(payload)

assert restored == course
assert restored is not course
assert restored["completed"] is not course["completed"]
~~~

`restored` có giá trị dữ liệu tương đương trong ví dụ, nhưng là **các container mới**. Object identity của Python không được mang nguyên sang JSON.

### 21.2. JSON không tự giữ mọi quan hệ tham chiếu

~~~python
shared = ["L1"]
data = {"a": shared, "b": shared}

restored = json.loads(json.dumps(data))

assert restored["a"] == restored["b"]
assert restored["a"] is not restored["b"]
~~~

Ban đầu `data["a"]` và `data["b"]` chỉ đến **cùng list**. Khi mã hóa rồi giải mã bằng JSON chuẩn như ví dụ, hai thuộc tính nhận **hai list riêng** có dữ liệu giống nhau.

Nếu nghiệp vụ cần bảo toàn **tham chiếu chia sẻ** hoặc các chu trình đồ thị, schema cần diễn đạt rõ **ID đối tượng và mối liên hệ**, không trông chờ định dạng JSON thông thường giữ identity trong bộ nhớ.

### 21.3. Logical ID khác địa chỉ bộ nhớ

Một khóa học có ID `"CS-101"` có thể:

- Được đọc thành một dict trong tiến trình A.
- Được đọc thành một object khác trong tiến trình B.
- Được serialize qua HTTP.
- Được ghi trong một hàng CSDL.

Các object trong RAM khác nhau nhưng cùng đại diện **một thực thể nghiệp vụ** qua định danh ổn định. **Địa chỉ Python `id(obj)` không phải `course_id`**.

### 21.4. Dữ liệu CSDL vượt quá lifetime của chương trình

Một bản ghi đã commit có thể tồn tại khi ứng dụng khởi động lại. Một biến cục bộ tên `course` chỉ là cách một lời gọi **tạm thời biểu diễn** dữ liệu đó. Sửa `course["title"]` trong RAM không nhất thiết sửa CSDL, trừ khi chương trình thực hiện thao tác ghi theo hợp đồng của lớp truy cập dữ liệu.

Trong ORM, cơ chế theo dõi thay đổi có thể làm việc ghi diễn ra sau đó khi flush/commit. Đó là **hành vi cụ thể của ORM và transaction**, không phải quy tắc của mọi dict hoặc object Python.

### 21.5. Cache và dữ liệu cũ

Hai tiến trình có thể giữ **hai bản sao** của cùng thực thể nghiệp vụ trong RAM ở hai thời điểm khác nhau. Nếu một nơi cập nhật CSDL, bản sao của nơi còn lại không tự biến đổi.

Do đó ngoài kiến thức về bộ nhớ, hệ thống cần quy tắc **cache invalidation, versioning, consistency và đồng bộ trạng thái**.

## 22. Phân tích chi phí lưu trữ: bao nhiêu bộ nhớ thực sự cần?

Khi phân tích một thuật toán, ta thường xét **độ phức tạp bộ nhớ phụ (auxiliary space)** theo kích thước đầu vào \(n\).

### 22.1. Bộ cộng dồn: trạng thái không tăng theo \(n\)

~~~python
def count_completed(flags: list[bool]) -> int:
    count = 0
    for flag in flags:
        if flag:
            count += 1
    return count
~~~

Ngoài danh sách đầu vào, hàm giữ một bộ đếm và biến lặp (giả định các giá trị và tham chiếu kích thước từ máy trong mô hình chi phí đơn giản).

\[
S_{\mathrm{aux}}(n)=O(1).
\]

Thời gian là \(\Theta(n)\) vì phải duyệt toàn bộ \(n\) phần tử trong trường hợp tổng quát.

### 22.2. Sao chép danh sách: bộ nhớ phụ tuyến tính

~~~python
def copy_scores(scores: list[int]) -> list[int]:
    return scores.copy()
~~~

Bản sao tạo một container mới với \(n\) ô tham chiếu, nên thường cần \(O(n)\) bộ nhớ bổ sung cho **cấu trúc list ngoài**. Nó không tự sao chép sâu các object bên trong.

### 22.3. Đệ quy và ngăn xếp lời gọi

~~~python
def recursive_sum(values: list[int], i: int = 0) -> int:
    if i == len(values):
        return 0
    return values[i] + recursive_sum(values, i + 1)
~~~

Với danh sách dài \(n\), có thể có \(\Theta(n)\) lời gọi lồng nhau, nên bộ nhớ quản lý lời gọi thường \(O(n)\) theo mô hình mỗi khung dùng \(O(1)\) dữ liệu điều khiển. Python có **giới hạn độ sâu đệ quy**, nên mã này có thể không chạy thành công với \(n\) rất lớn dù thuật toán toán học có tính dừng.

Nếu dùng vòng lặp:

~~~python
def iterative_sum(values: list[int]) -> int:
    total = 0
    for value in values:
        total += value
    return total
~~~

ta thường tránh được số khung lời gọi tăng tuyến tính. Tuy nhiên, với số nguyên Python lớn, kích thước **giá trị tích lũy** có thể tăng theo số bit và làm mô hình \(O(1)\) theo số lượng object/biến cần được diễn giải cẩn thận.

### 22.4. Bộ nhớ logic và bộ nhớ tiến trình

Số object do thuật toán tạo không bằng:

- RSS của toàn tiến trình.
- Tổng dung lượng virtual memory.
- Dung lượng cấp phát nhưng chưa thu hồi cho OS.
- Dung lượng CPU cache.
- Dung lượng file hoặc CSDL.

Một trình cấp phát có thể giữ lại vùng đã từng dùng để tái sử dụng. Vì vậy khi đo bộ nhớ, cần định nghĩa **đang đo phần nào** và không suy luận từ một chỉ số duy nhất.

### 22.5. `sys.getsizeof` không đo sâu toàn bộ object graph

~~~python
import sys

values = [[1, 2, 3], [4, 5, 6]]
outer_size = sys.getsizeof(values)

assert isinstance(outer_size, int)
assert outer_size > 0
~~~

`sys.getsizeof(values)` phản ánh kích thước được object khai báo theo giao diện đó, có thể thêm overhead GC liên quan, **không tự động cộng kích thước tất cả list con và int được tham chiếu**. Để đo đầy đủ phải xác định cách tính **các object chia sẻ**, nếu không rất dễ đếm trùng.

## 23. Công cụ quan sát và gỡ lỗi bộ nhớ

Hiểu mô hình biến và bộ nhớ giúp đặt đúng câu hỏi khi chạy debugger hoặc profiler.

### 23.1. Theo dõi identity và trạng thái trong Python

~~~python
values = ["L1"]
alias = values

print("Same object?", values is alias)
print("Before:", values, alias)

values.append("L2")
print("After:", values, alias)
~~~

Kết quả dự kiến cho thấy hai tên cùng tham chiếu một list và cả hai quan sát nội dung sau khi cập nhật.

Không cần in `id` mới chứng minh được alias trong ví dụ: toán tử `is` chính là phép kiểm tra **danh tính object**.

### 23.2. Snapshot các cấp phát của Python với `tracemalloc`

Một công cụ thư viện chuẩn của Python:

~~~python
import tracemalloc

tracemalloc.start()

items = [str(i) for i in range(1000)]
current, peak = tracemalloc.get_traced_memory()

print("Current traced bytes:", current)
print("Peak traced bytes:", peak)

del items
tracemalloc.stop()
~~~

`tracemalloc` theo dõi các khối cấp phát do những cơ chế mà nó quan sát được trong Python; nó **không phải số đo chính xác toàn bộ RAM vật lý của tiến trình** hoặc mọi cấp phát từ extension C. Số byte cụ thể khác nhau giữa phiên bản và môi trường.

### 23.3. Debugger và breakpoints

Khi gặp lỗi:

1. Dừng trước lệnh nghi ngờ.
2. Xem **giá trị và kiểu** của biến.
3. Xem có nhiều tên cùng tham chiếu object hay không.
4. Thực hiện từng bước.
5. Xem **trạng thái mới** sau lệnh.
6. Kiểm tra đường lỗi và tác dụng phụ đã xảy ra.

Đây là ứng dụng thực tế của mô hình:

\[
S_{\text{before}}
\xrightarrow{\text{statement}}
S_{\text{after}}.
\]

### 23.4. Công cụ tìm lỗi bộ nhớ trong C/C++

Những môi trường phù hợp có thể dùng:

- **AddressSanitizer (ASan)** để giúp phát hiện nhiều lỗi truy cập vùng nhớ như dùng sau giải phóng và vượt biên.
- **UndefinedBehaviorSanitizer (UBSan)** để giúp phát hiện một số hành vi không xác định.
- **Valgrind/Memcheck** trên nền tảng được hỗ trợ để kiểm tra nhiều lỗi đọc/ghi và rò rỉ.
- **Debugger** để xem call stack, con trỏ và vùng nhớ.

Mỗi công cụ có giới hạn và có thể bỏ sót lỗi. Một lần chạy “không có cảnh báo” **không chứng minh chương trình an toàn với mọi đầu vào và mọi lịch thực thi**.

### 23.5. Kiểm thử aliasing và copy

~~~python
def test_shallow_copy_shares_nested_list():
    source = {"lessons": ["L1"]}
    copy_of_source = source.copy()

    copy_of_source["lessons"].append("L2")

    assert source["lessons"] == ["L1", "L2"]
    assert copy_of_source is not source


def test_deep_copy_independent_nested_list():
    import copy

    source = {"lessons": ["L1"]}
    snapshot = copy.deepcopy(source)
    snapshot["lessons"].append("L2")

    assert source["lessons"] == ["L1"]
    assert snapshot["lessons"] == ["L1", "L2"]
~~~

Các test này kiểm tra **ngữ nghĩa thao tác** trên dữ liệu cụ thể, không thay thế đặc tả của một hàm nghiệp vụ có thể giữ cả tài nguyên ngoài hoặc object tùy biến.

## 24. Case study: từ trạng thái trong RAM đến tiến độ học tập bền vững

Hãy thiết kế chức năng “đánh dấu bài học đã hoàn thành” trong nền tảng học tập.

**Yêu cầu:**

1. Mỗi khóa học có tập bài học hợp lệ \(L\).
2. Với mỗi người học, tập bài đã hoàn thành \(C\) phải thỏa \(C\subseteq L\).
3. Đánh dấu lặp lại cùng bài không tăng số bài đã hoàn thành.
4. Dữ liệu phải tồn tại sau khi tiến trình khởi động lại.
5. Hai yêu cầu đồng thời không được tạo hai lần hoàn thành cùng một cặp người học–bài học.

### 24.1. Mô hình trong bộ nhớ

~~~python
class CourseProgress:
    def __init__(self, lesson_ids: set[str]):
        self._all_lessons = frozenset(lesson_ids)
        self._completed: set[str] = set()

    def complete(self, lesson_id: str) -> bool:
        if lesson_id not in self._all_lessons:
            raise ValueError("Bài học không thuộc khóa học")
        if lesson_id in self._completed:
            return False

        self._completed.add(lesson_id)
        return True

    def completed_ids(self) -> frozenset[str]:
        return frozenset(self._completed)


progress = CourseProgress({"L1", "L2"})
assert progress.complete("L1") is True
assert progress.complete("L1") is False
assert progress.completed_ids() == frozenset({"L1"})
~~~

Ở mức object đơn luồng:

- `_all_lessons` tham chiếu tập ID hợp lệ bất biến.
- `_completed` tham chiếu tập mutable.
- `complete` thay đổi nội dung tập khi ID hợp lệ và chưa được ghi nhận.
- `completed_ids` tạo một `frozenset` để không trao quyền sửa tập nội bộ.

### 24.2. Cần phân biệt “trạng thái của object” và “trạng thái của hệ thống”

Nếu có hai worker:

~~~text
Worker A:
  completed = {}
  complete("L1") -> {"L1"}

Worker B:
  completed = {}
  complete("L1") -> {"L1"}
~~~

Hai worker có thể đều trả **đã thêm mới** theo bản sao RAM của chính mình, trong khi nghiệp vụ muốn một lần hoàn thành duy nhất. Bộ nhớ mỗi tiến trình **không tự đồng bộ**.

### 24.3. Lưu bằng khóa nghiệp vụ và ràng buộc duy nhất

Một mô hình CSDL khái niệm:

~~~sql
CREATE TABLE lesson_completions (
    learner_id VARCHAR(100) NOT NULL,
    course_id VARCHAR(100) NOT NULL,
    lesson_id VARCHAR(100) NOT NULL,
    completed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (learner_id, course_id, lesson_id)
);
~~~

Khóa chính ghép giúp biểu diễn ràng buộc **mỗi người học–khóa học–bài học có nhiều nhất một bản ghi**. Cần thêm các **khóa ngoại, điều kiện hợp lệ, quy tắc phân quyền và nghiệp vụ** phù hợp với schema thực tế.

Một cách tiếp cận thao tác ghi là dùng **insert có xử lý xung đột** của hệ CSDL tương ứng, trong một transaction thích hợp. Cú pháp cụ thể khác nhau giữa các hệ quản trị.

### 24.4. Vị trí lưu trữ có nhiều tầng

~~~text
HTTP request
    |
    v
Application service
    |
    | parse learner_id, course_id, lesson_id
    v
Domain validation
    |
    | đủ điều kiện, bài học tồn tại?
    v
Database transaction
    |
    | insert completion nếu chưa có
    | giữ unique constraint
    v
Commit / từ chối / xung đột
    |
    v
Response tới client
~~~

Trong mỗi tầng, một tên như `lesson_id` có thể là **biến cục bộ khác nhau**, tham chiếu các object chuỗi khác nhau nhưng mang **cùng giá trị định danh nghiệp vụ**. Tính đúng của hệ thống không dựa trên việc những tên ấy có cùng địa chỉ RAM.

### 24.5. Phân biệt trạng thái trước và sau commit

~~~text
Request được parse:
  mới biết các giá trị đầu vào

Validation thành công:
  biết yêu cầu thỏa điều kiện trên dữ liệu đã đọc

INSERT đã thực thi nhưng chưa commit:
  thay đổi còn phụ thuộc transaction

Commit thành công:
  đạt một mốc bền vững theo bảo đảm CSDL

Client nhận phản hồi:
  có thể biết kết quả nếu thông điệp được nhận

Client timeout:
  chưa chắc biết giao dịch đã commit chưa
~~~

Một câu lệnh `status = "done"` trong chương trình không thay thế **bảo đảm transaction, idempotency, timeout và đối soát**.

### 24.6. Bất biến và kiểm thử

Những tính chất cần kiểm tra:

\[
C\subseteq L,\qquad
0\le |C|\le |L|.
\]

Và trên CSDL:

- Không có hai bản ghi cùng khóa nghiệp vụ.
- ID bài học không hợp lệ bị từ chối.
- Đánh dấu lại không tăng tổng hoàn thành.
- Hai yêu cầu song song cùng ID không tạo hai kết quả hoàn thành phân biệt.
- Đăng ký/hoàn thành không được cấp quyền chỉ vì client tự gửi cờ `is_admin=True`.

Kiểm thử object RAM là cần nhưng **không đủ**; phải kiểm thử transaction và quyền truy cập ở tầng có thẩm quyền.

## 25. Những hiểu lầm thường gặp về biến và bộ nhớ

| Hiểu lầm | Vì sao sai | Cách hiểu chính xác hơn |
| --- | --- | --- |
| “Mọi biến tương ứng một ô RAM.” | Có ngôn ngữ dùng binding tới object; compiler có thể giữ giá trị trong thanh ghi hoặc tối ưu bỏ. | Phân biệt ngữ nghĩa tên với triển khai lưu trữ. |
| “Gán `b = a` sẽ tạo bản sao của object.” | Với Python list/dict, đó là binding thêm một tên tới cùng object. | Dùng copy có hợp đồng rõ khi cần dữ liệu độc lập. |
| “`==` và `is` giống nhau.” | Một phép so giá trị, một phép so danh tính. | Chọn đúng quan hệ cần kiểm tra. |
| “Biến local hết phạm vi nên object chắc chắn bị hủy.” | Object có thể được trả ra, lưu trong closure hoặc bị giữ tham chiếu khác. | Scope khác lifetime. |
| “Object immutable thì các object lồng bên trong cũng immutable.” | Tuple có thể chứa list mutable. | Phân biệt bất biến ngoài và bất biến sâu. |
| “Địa chỉ ảo in ra là địa chỉ RAM vật lý.” | Hệ điều hành sử dụng ánh xạ bộ nhớ ảo. | Phân biệt địa chỉ tiến trình và địa chỉ vật lý. |
| “`id` là ID bền vững.” | ID object có ý nghĩa trong runtime và có thể tái sử dụng theo quy tắc. | Dùng khóa nghiệp vụ/UUID khi cần danh tính lâu dài. |
| “Các biến local C luôn nằm trên stack.” | Trình biên dịch có thể dùng register hoặc tối ưu hóa. | Storage duration và layout thực tế là các khái niệm khác nhau. |
| “`free(p)` tự làm mọi alias trở thành NULL.” | Các bản sao con trỏ có thể còn giá trị địa chỉ cũ, nhưng không hợp lệ để giải tham chiếu. | Quản lý ownership và lifetime của object. |
| “Python có GC nên không có memory leak.” | Object có thể bị giữ sống bởi cache/lịch sử hoặc extension. | Quan sát đồ thị tham chiếu và chính sách lưu giữ. |
| “Hai dòng cập nhật là một giao dịch.” | Ngoại lệ hoặc luồng khác có thể xen giữa. | Dùng transaction/lock theo yêu cầu nguyên tử. |
| “`x += 1` luôn nguyên tử.” | Ngữ nghĩa phụ thuộc ngôn ngữ, runtime và kiểu dữ liệu. | Dùng đồng bộ được tài liệu hóa khi chia sẻ trạng thái. |
| “Serialize JSON giữ nguyên object identity.” | JSON truyền dữ liệu, không giữ các tham chiếu Python chung theo mặc định. | Mô hình hóa ID/quan hệ rõ khi cần. |
| “Bộ nhớ \(O(1)\) nghĩa là tiến trình không tăng RAM.” | Big-O phụ thuộc mô hình, không tính mọi overhead và tài nguyên. | Nêu rõ auxiliary space, object graph và phép đo. |
| “Đọc `None` nghĩa là địa chỉ 0.” | `None` là object đặc biệt của Python; NULL pointer là khái niệm C khác. | Không đồng nhất giá trị logic giữa các ngôn ngữ. |
| “Hàm return nghĩa là mọi tác dụng phụ đã bền vững.” | Ghi có thể vẫn ở buffer, chưa commit hoặc chưa tới dịch vụ đích. | Xác định mốc hoàn tất trong hợp đồng I/O. |

### 25.1. Phương pháp sửa lỗi hiểu sai

Khi một đoạn mã có biểu hiện bất ngờ, hãy lần lượt hỏi:

1. **Tên** nào đang được đọc hoặc gán?
2. **Giá trị** của biểu thức là gì tại thời điểm đó?
3. Tên trỏ tới **cùng hay khác object** với tên khác?
4. Lệnh **tái gán binding** hay **sửa nội dung object**?
5. **Scope** của tên là gì, **lifetime** của object tới đâu?
6. Trạng thái nằm trong **RAM, tệp, CSDL hay máy từ xa**?
7. Có **ngoại lệ, đồng thời hoặc thời điểm commit** ảnh hưởng không?

Đặt đúng câu hỏi thường giúp tìm nguyên nhân nhanh hơn việc chỉ thêm `print` vào mọi dòng.

## 26. Bài tập thực hành có đáp án và phân tích

### Bài 1 — Trước và sau phép gán

**Đề:** `x = 5; y = x; x = 8`. Sau cùng `x` và `y` bằng bao nhiêu?

**Gợi ý giải:** `x=8`, `y=5`. Với số nguyên Python, câu lệnh `y=x` ràng buộc `y` tới object giá trị 5; việc gán lại `x` không làm `y` tự đổi theo.

### Bài 2 — Aliasing list

**Đề:** Sau các lệnh:

~~~python
a = [1]
b = a
b.append(2)
~~~

giá trị của `a` là gì?

**Gợi ý giải:** `[1, 2]`, vì `a` và `b` cùng tham chiếu một list và `append` sửa list đó tại chỗ.

### Bài 3 — Gán lại khác cập nhật

**Đề:** So sánh:

~~~python
a = [1]
b = a
a = a + [2]
~~~

và:

~~~python
a = [1]
b = a
a += [2]
~~~

`b` có cùng giá trị ở hai trường hợp không?

**Gợi ý giải:** không. Trường hợp đầu `b=[1]` vì `a` gắn với list mới. Trường hợp sau `b=[1,2]` vì phép `+=` trên list hiện có sửa object được chia sẻ.

### Bài 4 — Đẳng trị và đồng nhất

**Đề:** Hai list `[4,5]` được tạo riêng. `a == b` và `a is b` cho gì?

**Gợi ý giải:** `a == b` đúng vì phần tử tương ứng bằng nhau; `a is b` sai vì hai list là hai object khác nhau.

### Bài 5 — Scope và shadowing

**Đề:** `name="module"` ở phạm vi module; trong hàm `f` có `name="local"` rồi `return name`. Sau khi gọi `f()`, tên ở module đã đổi chưa?

**Gợi ý giải:** không. Gán `name` trong hàm tạo binding cục bộ. Nếu không cố ý dùng `global name`, binding module không bị gán lại chỉ vì tên viết giống nhau.

### Bài 6 — Closure giữ trạng thái

**Đề:** Vì sao `counter=make_counter()` vẫn tăng mỗi lần gọi dù `make_counter` đã trả về?

**Gợi ý giải:** hàm lồng được trả ra giữ quyền truy cập môi trường bao ngoài chứa binding `count`. Object/môi trường cần thiết có thể sống lâu hơn lời gọi đã tạo nó.

### Bài 7 — Late binding

**Đề:** Vòng `for i in range(3): funcs.append(lambda: i)` tạo ba lambda, gọi sau khi vòng lặp kết thúc. Kết quả là gì?

**Gợi ý giải:** `[2,2,2]` vì cùng đọc binding `i` lúc gọi. Muốn `[0,1,2]`, có thể dùng `lambda i=i: i` để giữ giá trị mặc định riêng ở thời điểm tạo.

### Bài 8 — Bản sao nông

**Đề:** `source={"items":[1]}` và `clone=source.copy()`. Nếu `clone["items"].append(2)` thì `source["items"]` có đổi không?

**Gợi ý giải:** có, thành `[1,2]`. Dictionary ngoài khác nhau nhưng list bên trong vẫn được chia sẻ.

### Bài 9 — Stack frame và lifetime

**Đề:** Hàm `make_list()` tạo một list rồi trả về. Vì sao list còn dùng được ở người gọi?

**Gợi ý giải:** lifetime của object không bắt buộc kết thúc cùng tên cục bộ hoặc stack frame. Người gọi giữ tham chiếu tới object được trả về nên nó vẫn hợp lệ.

### Bài 10 — Địa chỉ mảng

**Đề:** Trong mô hình mảng liên tiếp, base \(B=4096\), mỗi phần tử 8 byte, địa chỉ phần tử thứ 5 khi đánh chỉ số từ 0 là gì?

**Gợi ý giải:** \(4096+5\cdot8=4136\). Đây là phép tính offset trong mô hình, không phải khẳng định một mảng thực có base đó.

### Bài 11 — Dùng sau `free`

**Đề:** Trong C, `p` được cấp phát bằng `malloc`, `q=p`, sau đó `free(p)`. Có thể đọc `*q` không?

**Gợi ý giải:** không. `q` là alias của vùng cấp phát đã hết lifetime; giải tham chiếu là không hợp lệ dù `q` vẫn chứa giá trị con trỏ cũ.

### Bài 12 — Bộ nhớ ảo

**Đề:** Hai tiến trình cùng in địa chỉ ảo `0x1000`. Chúng có chắc đang cùng sửa một byte RAM?

**Gợi ý giải:** không. Mỗi tiến trình có không gian địa chỉ ảo và ánh xạ riêng; cùng số địa chỉ ảo không suy ra cùng trang vật lý. Bộ nhớ chia sẻ phải được thiết lập bằng cơ chế riêng.

### Bài 13 — Truy cập list Python

**Đề:** Vì sao list Python chứa một triệu số có thể dùng nhiều bộ nhớ hơn một mảng số nguyên cố định cùng số phần tử?

**Gợi ý giải:** trong CPython thông dụng, list giữ **tham chiếu đến các object số nguyên** cùng overhead quản lý. Mảng số có kiểu cố định thường có thể lưu giá trị dày đặc hơn. Chi phí thực tế phụ thuộc kiểu, runtime và biểu diễn.

### Bài 14 — \(O(1)\) có luôn nhanh bằng nhau?

**Đề:** Hai phép truy cập mảng theo chỉ số đều \(O(1)\). Tại sao một lần có thể chậm hơn nhiều lần khác?

**Gợi ý giải:** cache hit/miss, page fault, locality, bảo vệ bộ nhớ, tình trạng hệ thống và nhiều yếu tố phần cứng ảnh hưởng độ trễ. Big-O không mô tả mọi hằng số hay chi phí I/O.

### Bài 15 — Lost update

**Đề:** Hai luồng cùng đọc bộ đếm 5, cùng tính 6 rồi ghi 6. Có bao nhiêu lần tăng hợp lệ đã được phản ánh?

**Gợi ý giải:** chỉ một lần trong kết quả cuối, dù hai yêu cầu đã xảy ra. Cần thao tác tăng được đồng bộ hoặc nguyên tử theo hợp đồng.

### Bài 16 — Atomicity và nhiều biến

**Đề:** Một hệ thống lưu `completed_count` và `last_completed_id`. Nếu cập nhật hai trường ở hai bước riêng, điều gì có thể xảy ra?

**Gợi ý giải:** một luồng khác hoặc lỗi giữa chừng có thể quan sát trạng thái chưa nhất quán. Cần xác định bất biến và dùng khóa/giao dịch hoặc cấu trúc phiên bản hóa phù hợp.

### Bài 17 — Serialization và identity

**Đề:** Một dict có hai khóa cùng tham chiếu một list. Sau `json.dumps` rồi `json.loads`, hai list kết quả có chắc là cùng object không?

**Gợi ý giải:** không. JSON thông thường mô tả các giá trị trong cấu trúc, không giữ quan hệ aliasing Python. Hai giá trị list có thể bằng nhau nhưng là hai object khác nhau.

### Bài 18 — ID nghiệp vụ và ID object

**Đề:** Vì sao không dùng `id(course)` để lưu khóa chính của bảng `courses`?

**Gợi ý giải:** `id` là định danh object trong runtime, có thể khác giữa các tiến trình/lần chạy và có thể được tái sử dụng theo quy tắc. Cần ID nghiệp vụ bền vững do hệ thống định nghĩa.

### Bài 19 — Độ phức tạp không gian

**Đề:** Một hàm duyệt \(n\) giá trị và chỉ giữ `sum` và `count`. Bộ nhớ phụ theo \(n\) là bao nhiêu trong mô hình kích thước từ máy?

**Gợi ý giải:** \(O(1)\). Nếu tạo một bản sao toàn bộ list đầu vào, bộ nhớ phụ có thể tăng thành \(O(n)\). Với số nguyên rất lớn, phải tính thêm số bit lưu giá trị.

### Bài 20 — Tiến độ lưu CSDL

**Đề:** Hai worker đều có một set RAM rỗng, đều ghi `"L1"` là bài hoàn thành. Vì sao object Python đúng chưa đủ bảo đảm không ghi trùng?

**Gợi ý giải:** hai tiến trình có bộ nhớ riêng, không thấy thay đổi của nhau. Cần ID nghiệp vụ và ràng buộc duy nhất/giao dịch ở nguồn lưu trữ có thẩm quyền, rồi xử lý xung đột phù hợp.

## 27. Checklist khi đọc hoặc thiết kế chương trình có trạng thái

~~~text
[ ] Tôi phân biệt tên trong mã nguồn với giá trị lúc chạy.
[ ] Tôi biết đang dùng mô hình biến-ô-nhớ hay tên-tham-chiếu-object.
[ ] Tôi nhận ra một phép gán tạo binding hay sửa object hiện có.
[ ] Tôi phân biệt == với is / bằng giá trị với cùng danh tính.
[ ] Tôi biết hai tên nào là alias của cùng object mutable.
[ ] Tôi đã xác định scope và lifetime không phải một khái niệm.
[ ] Tôi hiểu tham số hàm có thể chia sẻ object với người gọi.
[ ] Tôi có hợp đồng rõ khi hàm sửa đối số hoặc trả snapshot.
[ ] Tôi không dùng shallow copy khi cần độc lập ở cấu trúc lồng.
[ ] Tôi không giả định mọi biến nguồn đều có một ô RAM riêng.
[ ] Tôi biết stack, heap, global storage và register là các mô hình khác.
[ ] Tôi phân biệt địa chỉ ảo của tiến trình với địa chỉ vật lý.
[ ] Tôi không dùng id(obj) hoặc địa chỉ làm khóa nghiệp vụ bền vững.
[ ] Tôi không truy cập vùng C đã free hoặc vượt giới hạn mảng.
[ ] Tôi có cơ chế thu hồi vùng cấp phát và đóng tài nguyên ngoài.
[ ] Tôi không tin GC sẽ tự giải phóng cache hoặc lịch sử còn tham chiếu.
[ ] Tôi biết những trạng thái nào bị chia sẻ giữa luồng/tiến trình.
[ ] Tôi sử dụng đồng bộ khi đọc-sửa-ghi dữ liệu dùng chung.
[ ] Tôi không coi nhiều lệnh gán là một giao dịch nguyên tử.
[ ] Tôi nhận diện dữ liệu trong RAM khác dữ liệu đã commit ở CSDL.
[ ] Tôi xác định rõ tác dụng phụ sau timeout hoặc yêu cầu retry.
[ ] Tôi phân tích chi phí cấp phát, sao chép và locality khi cần.
[ ] Tôi biết chỉ số bộ nhớ đo được có giới hạn gì.
[ ] Tôi kiểm thử cả trạng thái trước/sau và các trường hợp thất bại.
~~~

**Kết luận:** Một biến trong mã nguồn là **phương tiện để biểu đạt và truy cập dữ liệu**, không phải một “ô RAM” có hình dạng cố định trong mọi ngôn ngữ. Khi thực thi, cần phân biệt **tên và binding**, **vị trí lưu trữ**, **object và giá trị**, **danh tính và sự bằng nhau**, **phạm vi tên và lifetime của dữ liệu**. Python giúp thấy rõ các quan hệ tham chiếu và aliasing; C giúp thấy trực tiếp địa chỉ, con trỏ và trách nhiệm quản lý vùng nhớ; trình biên dịch cùng hệ điều hành cho thấy lưu trữ thực tế còn chịu tối ưu hóa và bộ nhớ ảo.

Trong hệ thống thật, trạng thái có thể nằm ở **RAM của một tiến trình, vùng chia sẻ, tệp, CSDL hoặc dịch vụ từ xa**. Một phép gán cục bộ không đồng nghĩa một giao dịch bền vững, và hai phép cập nhật riêng lẻ không mặc nhiên nguyên tử khi thực thi đồng thời. Hiểu đúng những ranh giới này giúp ta **chứng minh thuật toán, chọn cấu trúc dữ liệu, phát hiện lỗi bộ nhớ, kiểm soát tác dụng phụ và thiết kế phần mềm đáng tin cậy**. Câu hỏi thực hành quan trọng nhất luôn là: **“Ở thời điểm này, tên nào tham chiếu đến dữ liệu nào, dữ liệu ấy nằm dưới quyền quản lý của ai, và thao tác tiếp theo có thể thay đổi những gì?”**
