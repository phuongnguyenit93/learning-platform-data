# Giá trị, biến, tên và trạng thái trong chương trình

## 1. Từ một dòng lệnh đến trạng thái của chương trình

Xét ba dòng Python:

~~~python
score = 7
score = score + 2
passed = score >= 8
~~~

Kết quả cuối cùng là `score` biểu diễn giá trị 9 và `passed` biểu diễn giá trị `True`. Tuy nhiên, nếu chỉ nói “chương trình lưu ba dòng” thì chưa giải thích được **vì sao** kết quả thay đổi. Ta cần phân biệt:

- **Giá trị (value):** dữ liệu mà phép tính thao tác, như 7, 9, `True`, chuỗi `"Đạt"` hoặc một danh sách.
- **Tên (name/identifier):** ký hiệu trong mã nguồn dùng để chỉ tới một thực thể hay giá trị theo ngữ nghĩa ngôn ngữ, như `score`.
- **Biến (variable):** khái niệm cho phép truy cập hoặc theo dõi dữ liệu có thể khác nhau theo thời gian. Tùy ngôn ngữ, biến có thể được mô hình hóa như **vị trí lưu trữ có tên** hoặc như **liên kết giữa tên và đối tượng**.
- **Phép gán (assignment):** thao tác thay đổi liên kết hoặc nội dung của vị trí lưu trữ, tùy ngôn ngữ.
- **Trạng thái chương trình (program state):** tập thông tin cần thiết để xác định những bước tiếp theo của chương trình trong mô hình xét, chẳng hạn giá trị các biến, đối tượng trong bộ nhớ, ngăn xếp lời gọi và vị trí lệnh hiện tại.

Bài này thuộc chương **Nền tảng lập trình** trong module khoa học máy tính cơ bản. Mục tiêu không chỉ là thuộc cú pháp biến mà là hiểu cách **tư duy logic, biểu diễn thông tin, thuật toán và trạng thái thực thi** liên kết với nhau. Những khái niệm này tiếp tục xuất hiện khi học cấu trúc dữ liệu, hệ điều hành, mạng, cơ sở dữ liệu, tính đúng chương trình và xử lý đồng thời.

Sau bài học, bạn có thể:

1. Phân biệt tên, giá trị, đối tượng, kiểu, vị trí lưu trữ và trạng thái.
2. Giải thích phép gán, đọc biến, cập nhật và những sai lầm về dấu `=`.
3. Phân biệt **gán lại tên** với **thay đổi đối tượng** và hiểu aliasing.
4. Hiểu phạm vi (scope), thời gian sống (lifetime), tham số hàm và biến cục bộ.
5. Theo dõi trạng thái qua các bước lệnh, vòng lặp và lời gọi hàm.
6. Nhận diện các bẫy về tham chiếu, sao chép, giá trị mặc định, closure, dữ liệu chia sẻ.
7. Thiết kế chương trình dễ kiểm thử bằng bất biến và hạn chế tác dụng phụ không cần thiết.

## 2. Giá trị là gì?

**Giá trị** là một phần dữ liệu mà chương trình có thể tạo, đọc, so sánh, lưu hoặc truyền cho hàm. Ví dụ:

| Ví dụ Python | Ý nghĩa dữ liệu | Một cách phân loại |
| --- | --- | --- |
| `42` | Số nguyên bốn mươi hai | `int` |
| `3.5` | Số gần đúng dạng dấu phẩy động | `float` |
| `True` | Giá trị đúng | `bool` |
| `"xin chào"` | Chuỗi ký tự | `str` |
| `None` | Giá trị đặc biệt biểu thị không có giá trị thông thường | `NoneType` |
| `[2, 4, 6]` | Danh sách ba phần tử | `list` |
| `{"id": 7, "active": True}` | Ánh xạ khóa–giá trị | `dict` |
| `(1, 2)` | Bộ hai phần tử | `tuple` |

Một **literal** là cách viết trực tiếp một số loại giá trị trong mã nguồn, như `7`, `"abc"` hoặc `True`. Một giá trị cũng có thể **được tính ra** từ biểu thức:

~~~python
base = 10
price = base * 1.08   # biểu thức tạo ra giá trị số
label = "CS" + "-101" # biểu thức tạo ra chuỗi mới
~~~

**Không phải mọi giá trị đều có một tên do người lập trình đặt.** Biểu thức `2 + 3` tạo ra kết quả 5 mà không bắt buộc phải gắn với tên.

### 2.1. Biểu diễn của giá trị và giá trị có thể phân biệt nhau

Trong hệ thống số nhị phân, số nguyên 13 có thể được biểu diễn bằng chuỗi bit `00001101` trong một vùng 8 bit không dấu. Một giá trị số học **không phải** bản thân chuỗi ký tự `"13"`, cũng không đồng nhất với cách biểu diễn nhị phân của nó.

~~~python
a = 13
b = "13"

print(a == b)       # False: số nguyên khác chuỗi
print(a + 2)        # 15
print(b + "2")      # '132'
~~~

Một chuỗi là dữ liệu văn bản; một số nguyên là giá trị số học. Cần **chuyển đổi kiểu có chủ đích** nếu muốn biến chuỗi thành số.

### 2.2. Giá trị và kiểu

**Kiểu (type)** cho biết một tập giá trị và những phép toán hoặc hành vi có ý nghĩa đối với chúng trong một mô hình ngôn ngữ.

- Với số nguyên có thể cộng, nhân, so sánh.
- Với chuỗi có thể nối và tìm đoạn con.
- Với danh sách có thể lấy phần tử theo chỉ số, thêm/xóa nếu cấu trúc có thể thay đổi.
- Với giá trị Boolean có thể dùng điều kiện và các phép toán logic.

Ngôn ngữ khác nhau có thể quy định **cùng ký hiệu nhưng hành vi khác nhau**. Ví dụ `+` có thể cộng số hoặc nối chuỗi; tùy ngôn ngữ, cộng hai kiểu khác nhau sẽ bị từ chối hoặc dẫn đến chuyển đổi tự động.

## 3. Tên, biến và liên kết không phải lúc nào cũng là một thứ

Xét:

~~~python
temperature = 28
~~~

Ở mức mã nguồn, `temperature` là một **tên hợp lệ**. Trong Python, lệnh gán liên kết tên đó với một **đối tượng số nguyên** có giá trị 28 trong một namespace thích hợp.

Trong C:

~~~c
int temperature = 28;
~~~

`temperature` là một biến kiểu `int` có **vùng lưu trữ và kiểu** đã được khai báo; phép gán đặt giá trị 28 vào vùng đó.

Cả hai giúp viết biểu thức `temperature + 2`, nhưng **mô hình đối tượng và lưu trữ không hệt nhau**.

### 3.1. Hai mô hình hữu ích để hình dung

**Mô hình vị trí lưu trữ** (gần với biến kiểu `int` của C):

~~~text
Tên: temperature
       |
       v
+----------------+
| ô lưu trữ int  |
| giá trị: 28    |
+----------------+
~~~

**Mô hình liên kết tên–đối tượng** (phù hợp để học Python):

~~~text
Tên temperature ------> Đối tượng int(28)
~~~

Nếu chạy `temperature = 30`:

- Trong mô hình C, nội dung ô `int` được ghi thành 30.
- Trong mô hình Python, tên `temperature` được liên kết lại với một đối tượng biểu diễn 30; đối tượng 28 trước đó không bị “sửa thành” 30.

Không nên xem sơ đồ học tập này là bản vẽ chính xác của mọi tối ưu hóa ở runtime. Trình biên dịch có thể giữ giá trị trong thanh ghi hoặc tối ưu mất một số phép ghi; ta đang mô tả **ngữ nghĩa mà chương trình quan sát được**.

### 3.2. Biến có nhất thiết thay đổi được?

Một **tên** có thể được liên kết lại hoặc không, tùy ngôn ngữ và khai báo. Một **đối tượng** có thể thay đổi hoặc bất biến, đó là một trục độc lập.

Ví dụ trong JavaScript:

~~~javascript
const items = [1, 2];
items.push(3);       // hợp lệ: sửa chính mảng
// items = [4, 5];   // TypeError: không gán lại binding const
~~~

`const` ngăn **gán lại liên kết**, không tự làm đối tượng mảng thành bất biến sâu.

Trong Python, không có từ khóa biến hằng tương đương `const` ở cấp độ ràng buộc chung; quy ước tên viết hoa như `MAX_RETRIES` là quy ước về ý định, không tự ngăn gán lại. Chú thích kiểu `Final` giúp công cụ kiểm tra tĩnh nêu ý định, nhưng không mặc nhiên khóa runtime.

### 3.3. Tên có thể trỏ tới cùng một đối tượng

~~~python
x = [10, 20]
y = x
~~~

Sơ đồ:

~~~text
Tên x -----+
           |
           v
       [10, 20]
           ^
           |
Tên y -----+
~~~

Cả hai tên có thể quan sát **cùng một danh sách**. Hai tên không có nghĩa hai bản sao dữ liệu. Nội dung này được gọi là **aliasing**, sẽ được phân tích ở mục sau.

## 4. Phép gán: chuyển trạng thái, không phải đẳng thức toán học

Trong toán học, biểu thức:

\[
x=x+1
\]

là một đẳng thức **vô nghiệm** trên các số nguyên thông thường. Trong nhiều ngôn ngữ lập trình, cú pháp:

~~~python
x = x + 1
~~~

là **một lệnh cập nhật**. Để đọc đúng:

1. Đánh giá vế phải `x + 1` bằng giá trị `x` trong trạng thái **trước** khi gán.
2. Gán/đặt lại liên kết của `x` với kết quả theo ngữ nghĩa ngôn ngữ.
3. Tiếp tục chương trình trong trạng thái **sau** lệnh gán.

Ví dụ:

~~~text
Trước: x = 5
Đọc vế phải: 5 + 1 = 6
Sau: x = 6
~~~

Phép gán là một **chuyển trạng thái** từ trạng thái trước sang trạng thái sau, không phải một định lý nói `5=6`.

### 4.1. Mô hình ánh xạ trạng thái đơn giản

Nếu mô hình hóa trạng thái của các biến số nguyên bằng một ánh xạ:

\[
\sigma:\text{Name}\longrightarrow\text{Value},
\]

thì trước bước gán, `σ(x)=5`; sau `x = x + 1`:

\[
\sigma'(x)=\sigma(x)+1=6.
\]

Các tên khác giữ giá trị như trước, trừ khi phép đánh giá có tác dụng phụ hoặc ngôn ngữ có những cơ chế cập nhật liên quan.

Mô hình này phù hợp để học **thuật toán tuần tự trên các giá trị đơn giản**. Với đối tượng có thể sửa và tham chiếu, ta cần thêm một **bộ nhớ đối tượng (heap/store)** vào mô hình, bởi việc sửa đối tượng có thể ảnh hưởng nhiều tên cùng lúc.

### 4.2. Thứ tự câu lệnh có ảnh hưởng

~~~python
x = 2
y = x
x = 9

print(x)  # 9
print(y)  # 2
~~~

`y = x` lấy liên kết/giá trị hiện có theo ngữ nghĩa Python; sau đó `x` được liên kết lại với 9. Đối tượng số nguyên được xem là **bất biến**, nên việc đổi liên kết `x` không đổi số nguyên mà `y` đang chỉ tới.

Với danh sách thì khác vì có thể thay **nội dung đối tượng**:

~~~python
x = [2]
y = x
x[0] = 9

print(x)  # [9]
print(y)  # [9]
~~~

Sự khác biệt không phải “Python gán số theo giá trị nhưng gán list theo tham chiếu” theo một cơ chế truyền đối số đặc biệt; trong Python, tên luôn liên kết với **đối tượng**, nhưng số nguyên bất biến còn danh sách có thể bị sửa.

## 5. Đọc biến, biến chưa khởi tạo và các lỗi tên

Trong chương trình, **đọc** một biến đòi phải có giá trị hoặc liên kết hợp lệ ở thời điểm đó.

~~~python
def total_price(price: int, quantity: int) -> int:
    return price * quantity
~~~

Hai tham số `price` và `quantity` có giá trị khi hàm được gọi hợp lệ.

Ngược lại:

~~~python
def broken(flag: bool) -> int:
    if flag:
        result = 10
    return result
~~~

Khi `flag=False`, đường thực thi chưa thực hiện gán `result` trước lệnh `return`. Trong Python, do `result` được gán ở một nhánh trong thân hàm, nó được xem là tên cục bộ, và đường chạy trên gây `UnboundLocalError`.

### 5.1. Khai báo không đồng nghĩa khởi tạo trong mọi ngôn ngữ

Ở một số ngôn ngữ, chương trình bắt buộc khởi tạo biến trước khi đọc hoặc có kiểm tra ở thời điểm biên dịch. Ở C, đọc một biến tự động chưa khởi tạo có thể dẫn đến hành vi không được bảo đảm, và một số trường hợp thuộc **undefined behavior** theo quy tắc ngôn ngữ.

~~~c
int n;
/* Không đọc n ở đây khi nó chưa được khởi tạo. */
n = 5;
~~~

Không nên giả định “biến vừa khai báo có giá trị 0” ở mọi vị trí và mọi ngôn ngữ. Các biến có **static storage duration** của C có quy tắc khởi tạo khác với biến cục bộ tự động chưa có initializer.

### 5.2. Tên chưa được định nghĩa khác tên có giá trị None

~~~python
x = None
print(x)          # None

# print(y)        # NameError nếu y chưa tồn tại trong phạm vi tìm tên
~~~

Tên `x` có liên kết hợp lệ tới đối tượng `None`. Còn `y` chưa có liên kết thì không thể đọc. “Giá trị rỗng/không có dữ liệu” và “tên chưa được định nghĩa” là hai tình huống khác nhau.

### 5.3. Tại sao đặt tên rõ ràng giúp đúng đắn?

So sánh:

~~~python
a = 24
b = 60
c = a * b
~~~

với:

~~~python
hours_per_day = 24
minutes_per_hour = 60
minutes_per_day = hours_per_day * minutes_per_hour
~~~

Cả hai có thể tính cùng một số, nhưng tên ở ví dụ sau cung cấp **ý nghĩa nghiệp vụ, đơn vị và quan hệ**. Chúng giảm khả năng vô tình cộng một giá trị tính bằng giây với một giá trị tính bằng phút.

Tên tốt không thay kiểm tra kiểu hay thử nghiệm, nhưng tạo nền cho **đặc tả và bảo trì**.

## 6. Toán tử, biểu thức và tác dụng phụ

**Biểu thức (expression)** là đoạn cú pháp được đánh giá để tạo kết quả hoặc hành vi tùy ngôn ngữ. **Câu lệnh (statement)** chỉ đạo một thao tác như gán, rẽ nhánh, lặp hoặc trả về.

~~~python
subtotal = 200 + 50  # biểu thức số học bên phải
if subtotal >= 250:  # biểu thức điều kiện
    print("Đủ ngưỡng") # câu lệnh gọi hàm có tác dụng phụ I/O
~~~

Trong Python, phép gán thường là một câu lệnh; biểu thức điều kiện mang kết quả Boolean hoặc được diễn giải theo quy tắc truthiness.

### 6.1. Tác dụng phụ (side effect)

Một hàm có **tác dụng phụ** nếu khi thực thi nó thay đổi trạng thái có thể quan sát bên ngoài kết quả trả về, như:

- Sửa danh sách được truyền vào.
- Ghi tệp hoặc cơ sở dữ liệu.
- Gửi dữ liệu qua mạng.
- Thay đổi biến toàn cục.
- In ra terminal.

~~~python
def pure_square(x: int) -> int:
    return x * x

def record_square(x: int, output: list[int]) -> int:
    result = x * x
    output.append(result)  # sửa list
    return result
~~~

`pure_square` là một hàm **thuần trong mô hình số nguyên và tính toán hiện tại**: cùng đầu vào cho cùng đầu ra và không thay đổi trạng thái bên ngoài. `record_square` vừa trả giá trị vừa làm thay đổi danh sách `output`.

Những tính chất này có ý nghĩa khi viết test, song song hóa hoặc lập luận về thuật toán.

### 6.2. Điều kiện ngắn mạch (short-circuit)

~~~python
items = []
if items and items[0] > 0:
    print("Phần tử đầu tiên dương")
~~~

Trong Python, `and` đánh giá toán hạng trái trước và **không đánh giá toán hạng phải** nếu bên trái đã falsy. Vì `items` rỗng là falsy, `items[0]` không bị truy cập, tránh `IndexError`.

Tuy nhiên, biểu thức có tác dụng phụ cần được xem kỹ: bỏ đánh giá vế phải có thể làm thay đổi lượng I/O hoặc số lần cập nhật.

### 6.3. Thứ tự đánh giá phụ thuộc ngôn ngữ

Đừng suy rằng mọi ngôn ngữ đánh giá tất cả toán hạng theo cùng thứ tự. Python quy định nhiều thứ tự đánh giá từ trái sang phải; C/C++ có những quy tắc sequencing khác và một số biểu thức với các sửa đổi không được sắp thứ tự hợp lệ có thể gây hành vi không xác định.

Hướng lập trình an toàn là **tránh đặt nhiều thay đổi trạng thái phụ thuộc nhau trong cùng biểu thức khó đọc**. Nếu thứ tự quan trọng, hãy tách thành những câu lệnh rõ ràng.

## 7. Gán lại tên khác với sửa đối tượng

Một tên có thể thay đổi liên kết trong khi đối tượng cũ vẫn tồn tại. Ngược lại, một đối tượng có thể bị sửa nội dung mà liên kết tên không đổi.

### 7.1. Rebinding: thay đối tượng mà tên trỏ đến

~~~python
items = [1, 2]
alias = items
items = [3, 4]

print(items)  # [3, 4]
print(alias)  # [1, 2]
~~~

Lệnh `items = [3,4]` tạo một danh sách mới và liên kết `items` với nó. `alias` vẫn trỏ tới danh sách ban đầu.

~~~text
Trước:
items ----+
          +---> [1, 2]
alias ----+

Sau:
items --------> [3, 4]
alias --------> [1, 2]
~~~

### 7.2. Mutation: sửa chính đối tượng

~~~python
items = [1, 2]
alias = items
items.append(3)

print(items)  # [1, 2, 3]
print(alias)  # [1, 2, 3]
~~~

`append` thay đổi danh sách ban đầu, nên cả hai tên cùng quan sát thay đổi.

**Quy tắc để suy luận:** với một lệnh, hãy hỏi “nó thay đổi **liên kết tên** hay thay đổi **nội dung đối tượng**?”. Nếu là thay đổi đối tượng, hãy tìm tất cả tên/đường dẫn có thể cùng tham chiếu đến đối tượng đó.

### 7.3. Phép gán tăng cường có thể khác theo kiểu

~~~python
x = 5
y = x
x += 1

print(x, y)  # 6 5
~~~

`int` trong Python bất biến, nên `x += 1` dẫn tới liên kết `x` với giá trị mới.

~~~python
x = [1, 2]
y = x
x += [3]

print(x)  # [1, 2, 3]
print(y)  # [1, 2, 3]
~~~

Với Python `list`, phép `+=` thường mở rộng **chính danh sách hiện có**, nên `y` cũng thấy thay đổi.

Không nên thay đổi `x = x + [3]` và `x += [3]` một cách máy móc nếu chương trình có alias. Hai biểu thức có thể khác nhau về **identity và tác dụng phụ** đối với list.

## 8. Bằng nhau về giá trị và cùng một đối tượng

Với đối tượng, cần phân biệt:

- **Equality (`==` trong Python):** hai đối tượng có được coi là bằng nhau về nội dung/ngữ nghĩa không?
- **Identity (`is` trong Python):** hai biểu thức có trỏ tới **cùng một đối tượng** không?

~~~python
a = [1, 2]
b = [1, 2]
c = a

print(a == b)  # True: nội dung bằng nhau
print(a is b)  # False: hai list được tạo riêng
print(a is c)  # True: cùng đối tượng
~~~

### 8.1. Không dùng is để so sánh số hoặc chuỗi thông thường

~~~python
x = 1000
y = 1000

print(x == y)  # so sánh giá trị, đúng
# Không dựa vào x is y để kiểm tra hai số có bằng nhau không.
~~~

Runtime có thể **tái sử dụng/intern** một số đối tượng trong những ngữ cảnh nhất định; không được dựa vào `is` để so sánh số nguyên hoặc chuỗi có cùng nội dung.

Một trường hợp phổ biến dùng `is` đúng mục đích:

~~~python
value = None
if value is None:
    print("Không có dữ liệu")
~~~

`None` là singleton trong Python, nên kiểm tra identity thích hợp.

### 8.2. Tham chiếu chia sẻ: dễ gây lỗi qua nhiều hàm

~~~python
def add_tag(tags: list[str]) -> None:
    tags.append("new")

original = ["urgent"]
alias = original
add_tag(original)

print(alias)  # ['urgent', 'new']
~~~

Hàm không trả về danh sách mới; nó **sửa đối tượng do phía gọi cung cấp**. Nếu phía gọi mong không có thay đổi trạng thái, đây là lỗi hợp đồng, dù code không có ngoại lệ.

## 9. Sao chép dữ liệu: một tên mới không phải bản sao mới

Nếu cần xử lý dữ liệu mà **không sửa nguồn**, trước hết phải xác định việc tạo bản sao sẽ sao chép ở mức nào.

### 9.1. Gán hai tên cho cùng đối tượng

~~~python
original = [10, 20]
other = original

other[0] = 99
print(original)  # [99, 20]
~~~

`other = original` **không sao chép** nội dung list. Hai tên trỏ tới cùng một đối tượng.

### 9.2. Sao chép nông (shallow copy)

~~~python
original = [[1], [2]]
shallow = original.copy()

print(shallow is original)       # False
print(shallow[0] is original[0]) # True

shallow.append([3])
print(original)                 # [[1], [2]]

shallow[0].append(9)
print(original)                 # [[1, 9], [2]]
~~~

`copy()` tạo **list ngoài mới**, nhưng các phần tử bên trong vẫn là những tham chiếu cũ. Thêm một phần tử vào list ngoài mới không làm tăng độ dài list gốc; sửa list con được chia sẻ thì cả hai thấy tác động.

### 9.3. Sao chép sâu (deep copy)

~~~python
from copy import deepcopy

original = [[1], [2]]
independent = deepcopy(original)

independent[0].append(9)
print(original)     # [[1], [2]]
print(independent)  # [[1, 9], [2]]
~~~

`deepcopy` cố gắng sao chép đệ quy đồ thị đối tượng theo những quy tắc của thư viện; nó có cơ chế ghi nhớ để xử lý tham chiếu trùng và nhiều cấu trúc vòng.

Tuy nhiên, **không phải mọi tài nguyên đều sao chép sâu được theo nghĩa độc lập hoàn toàn**: file handle, socket, kết nối cơ sở dữ liệu, khóa và các đối tượng do thư viện quản lý có thể có cách sao chép đặc biệt hoặc không được hỗ trợ. Cần hiểu hợp đồng kiểu đối tượng, không mặc định gọi `deepcopy` sẽ tạo bản sao đúng cho mọi thứ.

### 9.4. Chi phí bộ nhớ và thuật toán

- `other = original`: gán một liên kết, thông thường O(1).
- `original.copy()` với `n` phần tử: sao chép `n` tham chiếu, thường **O(n)** thời gian/bộ nhớ cho list ngoài.
- `deepcopy`: chi phí phụ thuộc toàn bộ đồ thị đối tượng có thể truy cập, không chỉ độ dài list ngoài.

Đây là ví dụ cho thấy một quyết định về **ngữ nghĩa trạng thái** cũng làm thay đổi **độ phức tạp tài nguyên**.

## 10. Phạm vi của tên (scope): ở đâu một tên được tìm thấy?

**Scope (phạm vi)** xác định vùng chương trình mà một khai báo hoặc liên kết tên có thể được tham chiếu theo quy tắc của ngôn ngữ.

Trong Python, một cách nhớ thường dùng cho tra cứu tên không được gán tại vị trí đọc là **LEGB**:

1. **L — Local:** phạm vi của hàm hiện tại.
2. **E — Enclosing:** những phạm vi hàm bao quanh.
3. **G — Global:** namespace cấp module.
4. **B — Builtins:** tên có sẵn như `len`, `range`.

~~~python
value = "module"

def outer():
    value = "outer"

    def inner():
        value = "inner"
        return value

    return inner()

print(outer())  # inner
print(value)    # module
~~~

Tên `value` bên trong `inner` là tên cục bộ **che khuất (shadow)** những tên cùng chữ ở phạm vi bên ngoài. Shadowing không tự sửa giá trị của các biến cùng tên ở phạm vi khác.

### 10.1. Tên cục bộ và UnboundLocalError

~~~python
count = 10

def broken():
    print(count)
    count = 20
~~~

Trong Python, vì thân `broken` chứa phép gán `count=20`, `count` được xem là biến cục bộ trong hàm (nếu không khai báo `global`). Do đó đọc `count` trước khi nó được gán sẽ gây `UnboundLocalError`, dù module có `count=10`.

Sửa theo mục đích:

- Nếu chỉ cần đọc giá trị global, **không gán** cùng tên trong hàm.
- Nếu cần tạo giá trị mới cục bộ, đặt một tên khác.
- Nếu thật sự phải thay trạng thái module, dùng `global` một cách có chủ đích và cân nhắc tác động phụ.

### 10.2. global thay liên kết trong namespace module

~~~python
counter = 0

def increment_global():
    global counter
    counter += 1

increment_global()
print(counter)  # 1
~~~

Từ khóa `global` chỉ rõ phép gán `counter` trong hàm là gán tới **namespace cấp module**. Nó không phải một cơ chế đồng bộ luồng hoặc thay đổi tính chất nguyên tử của phép tăng.

### 10.3. nonlocal cho tên ở hàm bao quanh

~~~python
def make_counter():
    count = 0

    def increment():
        nonlocal count
        count += 1
        return count

    return increment


next_number = make_counter()
print(next_number())  # 1
print(next_number())  # 2
~~~

`nonlocal` cho biết phép gán `count` trong `increment` cập nhật liên kết ở phạm vi hàm bao quanh gần nhất thích hợp, không tạo tên cục bộ mới.

Nếu thay `count += 1` mà **không có `nonlocal`**, Python sẽ xem `count` là cục bộ của `increment` và lỗi khi đọc trước khi gán.

### 10.4. Scope không giống lifetime

Một tên có thể **không nhìn thấy từ một vị trí mã nguồn** nhưng đối tượng được liên kết với nó vẫn còn sống qua một closure hoặc một tham chiếu khác.

Ví dụ, `count` trong `make_counter` không thể được truy cập trực tiếp bằng tên từ bên ngoài, nhưng closure `next_number` vẫn giữ khả năng truy cập trạng thái đã được tạo.

## 11. Lifetime: khi nào vùng dữ liệu hoặc đối tượng còn tồn tại?

**Lifetime (thời gian sống)** là khoảng thời gian một thực thể lưu trữ hoặc đối tượng tồn tại theo ngữ nghĩa ngôn ngữ/runtime.

Đừng đồng nhất các khái niệm:

- **Scope:** phạm vi mã mà tên được tìm thấy.
- **Lifetime:** thời gian đối tượng/vùng lưu trữ còn tồn tại.
- **Reachability:** có đường tham chiếu từ những gốc runtime được xét tới đối tượng không?
- **Ownership:** khái niệm/quy tắc về quyền quản lý hoặc sửa một tài nguyên trong một số ngôn ngữ.

### 11.1. Hàm trả đối tượng còn sống sau lời gọi

~~~python
def create_group():
    group = ["A", "B"]
    return group

students = create_group()
print(students)  # ['A', 'B']
~~~

Tên cục bộ `group` không còn dùng trong một lần gọi sau khi hàm trả về, nhưng danh sách vẫn được tham chiếu bởi `students`. Vì vậy không thể suy rằng “hàm kết thúc thì mọi đối tượng tạo trong hàm đều biến mất”.

### 11.2. Stack frame và heap ở mức mô hình

Khi gọi hàm, runtime thường quản lý thông tin như tham số, biến cục bộ, địa chỉ quay về và trạng thái thực thi trong một **activation record / stack frame**, hoặc cấu trúc tương đương theo cài đặt.

Những đối tượng có thời gian sống vượt khỏi một lời gọi có thể được quản lý trong **heap hoặc bộ nhớ đối tượng**. Nhưng cách bố trí thực tế phụ thuộc ngôn ngữ và trình biên dịch: tối ưu hóa có thể đặt dữ liệu trong thanh ghi, vùng stack hoặc cấu trúc khác.

~~~text
Lời gọi hàm
  |
  +-- frame: tên và trạng thái thực thi hiện tại
  |
  +-- tham chiếu ------> đối tượng có thể sống lâu hơn lời gọi
~~~

Đây là sơ đồ giải thích, không phải cam kết mọi ngôn ngữ đều có heap và stack giống hệt nhau.

### 11.3. Thu gom rác và quản lý tài nguyên

Python có cơ chế quản lý vòng đời đối tượng, trong CPython thường có **reference counting** kết hợp bộ thu gom chu trình; các runtime Python khác có thể có cơ chế khác.

Không nên dựa vào thời điểm một đối tượng trở nên không còn tham chiếu để đóng file, hoàn thành giao dịch hoặc giải phóng khóa. Với tài nguyên bên ngoài, nên dùng **quản lý tài nguyên tường minh**:

~~~python
with open("example.txt", "w", encoding="utf-8") as f:
    f.write("Một dòng ví dụ")
~~~

Ví dụ này chỉ minh họa cú pháp Python và không yêu cầu chạy hoặc tạo tệp trong bài học. `with` giúp đóng file khi rời khối trong những tình huống được hỗ trợ bởi context manager.

**Thu gom bộ nhớ** không thay cho việc quản lý đúng socket, file, transaction hoặc lock.

## 12. Truyền tham số: Python, C và các quy tắc dễ nhầm

Khi gọi một hàm, dữ liệu được đưa tới tham số của hàm. Những ngôn ngữ khác nhau có ngữ nghĩa truyền đối số khác nhau.

### 12.1. Python: tham số là tên cục bộ liên kết tới đối tượng được truyền

~~~python
def change_number(x: int) -> None:
    x = 99

number = 5
change_number(number)
print(number)  # 5
~~~

Tham số `x` ban đầu liên kết tới đối tượng số nguyên mà `number` truyền vào; `x=99` chỉ **gán lại tên cục bộ `x`**, không thay liên kết `number` trong phía gọi.

~~~python
def change_list(items: list[int]) -> None:
    items.append(99)

values = [5]
change_list(values)
print(values)  # [5, 99]
~~~

Ở đây tham số `items` và `values` cùng trỏ đến **một đối tượng list**; `append` sửa đối tượng ấy.

Một cách diễn đạt dễ hiểu là **call by sharing** hoặc **pass object references by value** ở mức mô hình. Không nên mô tả Python như có hai cơ chế truyền tham số khác nhau chỉ vì `int` và `list` cho kết quả quan sát khác nhau.

### 12.2. Rebinding bên trong hàm không sửa list của phía gọi

~~~python
def replace_list(items: list[int]) -> None:
    items = [100, 200]

values = [5]
replace_list(values)
print(values)  # [5]
~~~

Nếu muốn bên gọi nhận danh sách mới, hãy **trả về** và gán lại rõ ràng:

~~~python
def replace_list(items: list[int]) -> list[int]:
    return [100, 200]

values = [5]
values = replace_list(values)
print(values)  # [100, 200]
~~~

### 12.3. C: đối số được truyền theo giá trị

Trong C, tham số thông thường nhận **bản sao của giá trị đối số**:

~~~c
void set_to_99(int x) {
    x = 99;
}

int main(void) {
    int number = 5;
    set_to_99(number);
    /* number vẫn là 5 */
    return 0;
}
~~~

Nếu muốn hàm sửa giá trị của biến ở bên gọi, có thể truyền **địa chỉ** bằng con trỏ:

~~~c
void set_to_99(int *p) {
    *p = 99;
}

int main(void) {
    int number = 5;
    set_to_99(&number);
    /* number giờ là 99 */
    return 0;
}
~~~

Ngay cả trong ví dụ con trỏ, **giá trị con trỏ** cũng được sao chép vào tham số `p`; phép `*p=99` sửa vùng nhớ mà con trỏ chỉ đến. Đây là khác biệt giữa **gán lại tham số con trỏ** và **ghi qua con trỏ**.

### 12.4. Hiểu hợp đồng thay vì ghi nhớ khẩu hiệu

Để hiểu một lời gọi hàm, hãy hỏi:

1. Những đối tượng nào được **chia sẻ** giữa hàm và phía gọi?
2. Hàm có thể **gán lại tham số** hay **sửa đối tượng/vùng lưu trữ**?
3. Những thay đổi nào bên ngoài hàm có thể quan sát?
4. Hàm có trả về một giá trị hoặc một đối tượng mới không?

Các câu hỏi này chính xác và hữu ích hơn quy tắc mơ hồ “kiểu đơn giản truyền theo giá trị, kiểu phức tạp truyền theo tham chiếu”.

## 13. Closure: hàm cũng có thể mang theo trạng thái

Một **closure** là hàm có thể truy cập những liên kết từ phạm vi từ vựng nơi nó được tạo, ngay cả sau khi lời gọi hàm bao quanh đã hoàn tất.

~~~python
def make_multiplier(factor: int):
    def multiply(x: int) -> int:
        return factor * x
    return multiply


double = make_multiplier(2)
triple = make_multiplier(3)

print(double(5))  # 10
print(triple(5))  # 15
~~~

`multiply` đọc `factor` từ phạm vi bao quanh. Mỗi lần gọi `make_multiplier` có thể tạo một closure mang liên kết với một giá trị `factor` khác.

### 13.1. Closure có trạng thái thay đổi được

~~~python
def make_counter():
    count = 0

    def next_value():
        nonlocal count
        count += 1
        return count

    return next_value


c1 = make_counter()
c2 = make_counter()

print(c1())  # 1
print(c1())  # 2
print(c2())  # 1
~~~

Hai lần gọi `make_counter` tạo **hai trạng thái riêng** cho `count`. Tuy nhiên, nếu nhiều nơi cùng giữ tham chiếu tới **cùng một closure `c1`**, chúng chia sẻ trạng thái của `c1`.

### 13.2. Bẫy late binding trong vòng lặp

~~~python
functions = []
for i in range(3):
    functions.append(lambda: i)

print([f() for f in functions])  # [2, 2, 2]
~~~

Trong Python, các lambda này đọc tên `i` tại **thời điểm được gọi**, không chụp giá trị `i` tại mỗi lượt lặp theo cách người mới thường tưởng. Khi vòng lặp kết thúc, `i=2`, nên cả ba trả 2.

Nếu cần lưu giá trị tại mỗi lượt, có thể dùng tham số mặc định:

~~~python
functions = []
for i in range(3):
    functions.append(lambda i=i: i)

print([f() for f in functions])  # [0, 1, 2]
~~~

Giá trị mặc định được **đánh giá khi biểu thức định nghĩa hàm được thực thi**, nên nó giữ giá trị `i` tương ứng ở thời điểm tạo mỗi lambda.

## 14. Giá trị mặc định có thể thay đổi: một lỗi trạng thái rất phổ biến

### 14.1. Một list mặc định được tạo một lần

~~~python
def add_item(item, items=[]):
    items.append(item)
    return items

print(add_item("A"))  # ['A']
print(add_item("B"))  # ['A', 'B'] - có thể gây bất ngờ
~~~

Trong Python, biểu thức tạo list mặc định `[]` được đánh giá khi **định nghĩa hàm được thực thi**, không phải mỗi lần gọi. Các lần gọi bỏ qua `items` sử dụng lại cùng một đối tượng list mặc định; trạng thái của lần trước được mang sang lần sau.

### 14.2. Cách viết phù hợp khi cần danh sách mới cho mỗi lần gọi

~~~python
def add_item(item, items=None):
    if items is None:
        items = []
    items.append(item)
    return items

print(add_item("A"))  # ['A']
print(add_item("B"))  # ['B']
~~~

Quy tắc `items=None` rồi tạo list mới là một cách tránh chia sẻ vô ý. Nếu phía gọi **cố ý truyền một list**, hàm này vẫn **sửa chính list đó**, và hợp đồng phải nêu rõ.

Một thiết kế hoàn toàn không sửa đầu vào có thể dùng:

~~~python
def append_copy(item, items=None):
    base = [] if items is None else list(items)
    base.append(item)
    return base
~~~

Ở đây nếu `items` là một list, ta tạo **bản sao nông** của list ngoài; các đối tượng con bên trong vẫn có thể được chia sẻ.

## 15. Phân biệt tính bất biến của tên, đối tượng và cấu trúc lồng nhau

Có ba câu hỏi khác nhau:

1. **Tên có được gán lại không?**
2. **Đối tượng mà tên trỏ đến có được sửa nội dung không?**
3. **Những đối tượng nằm bên trong có được sửa không?**

Xét:

~~~python
record = ("An", [8, 9])
# record[0] = "Binh"    # TypeError: tuple không cho gán vị trí

record[1].append(10)
print(record)           # ('An', [8, 9, 10])
~~~

`tuple` không cho thay tham chiếu tại vị trí `record[1]`, nhưng nó đang chứa một **list có thể thay đổi**. Vì vậy tính bất biến của container ngoài không có nghĩa toàn bộ **đồ thị đối tượng** bên trong bất biến sâu.

### 15.1. Giá trị bất biến giúp giảm bề mặt lỗi

Khi dùng số nguyên, chuỗi hoặc tuple chứa những thành phần bất biến, ta thường dễ lập luận hơn:

- Một hàm khác không thể sửa âm thầm chính một đối tượng số nguyên.
- Giá trị có thể dùng làm khóa cho một số cấu trúc nếu đáp ứng thêm điều kiện hashable.
- Những thay đổi cần được biểu diễn bằng **giá trị/đối tượng mới**, dễ theo dõi đường cập nhật.

Tuy nhiên, **immutable không đồng nghĩa không có trạng thái**: một tên vẫn có thể được gán lại sang giá trị mới, một chương trình vẫn có trạng thái ở bộ phận khác, và dữ liệu bất biến vẫn có thể được lưu trong biến thay đổi được.

### 15.2. Tối ưu tài nguyên với dữ liệu bất biến

Chia sẻ các đối tượng bất biến có thể tiết kiệm bộ nhớ và thuận tiện trong hệ thống đồng thời, vì bên đọc không phải lo đối tượng bị sửa nội dung qua một alias khác. Nhưng nếu mỗi cập nhật phải tạo một cấu trúc mới rất lớn, chi phí bộ nhớ/thời gian có thể tăng; có thể dùng **cấu trúc dữ liệu bền vững (persistent data structure)** với chia sẻ cấu trúc để cân bằng.

Việc lựa chọn giữa cập nhật tại chỗ và tạo giá trị mới liên quan trực tiếp đến **độ phức tạp, khả năng kiểm thử và đồng thời**.

## 16. Kiểu động và kiểu tĩnh: kiểm tra nào xảy ra ở đâu?

Trong Python, **tên không được cố định một kiểu giá trị** bởi khai báo thông thường:

~~~python
value = 10
value = "mười"
~~~

Hai lệnh là hợp lệ theo ngữ nghĩa Python. Nhưng những phép toán sau đó vẫn cần dùng **giá trị có kiểu phù hợp**:

~~~python
value = "mười"
# value + 1     # TypeError
~~~

Python là ngôn ngữ **định kiểu động (dynamically typed)**: đối tượng mang kiểu, và các phép toán được kiểm tra/giải quyết theo ngữ nghĩa runtime.

Trong một ngôn ngữ định kiểu tĩnh như C:

~~~c
int value = 10;
/* value = "mười";  // Không tương thích kiểu như một phép gán int thông thường */
~~~

Biến `value` có kiểu đã khai báo; nhiều lỗi không tương thích được phát hiện khi biên dịch.

### 16.1. Chú thích kiểu trong Python không khóa runtime

~~~python
age: int = 20
age = "twenty"  # Python runtime không tự ngăn chỉ vì annotation
~~~

Một **type checker tĩnh** có thể cảnh báo gán sai kiểu này, nhưng nếu chỉ chạy Python thông thường, annotation không mặc nhiên áp đặt cơ chế từ chối phép gán.

Muốn kiểm tra dữ liệu đầu vào từ mạng/tệp, vẫn cần **validation runtime** hoặc một thư viện/kiểu có hợp đồng kiểm tra phù hợp.

### 16.2. Chuyển đổi kiểu rõ ràng

~~~python
raw_age = "21"
age = int(raw_age)
print(age + 1)  # 22
~~~

Cú pháp `int("21")` chuyển chuỗi hợp lệ thành số nguyên. Nếu chuỗi không thể phân tích thành số, có thể ném `ValueError`, cần được xử lý ở ranh giới dữ liệu ngoài.

Đừng mặc định những biến số được lưu trong JSON, CSV hay trường form HTML đã có đúng kiểu Python mong muốn; dữ liệu vận chuyển qua mạng thường cần **giải mã, xác thực và chuyển đổi**.

## 17. Tên biến tốt là một phần của đặc tả

Các tên như `time`, `price`, `count` có ích hơn `a`, `b`, `c`, nhưng đôi khi vẫn chưa đủ rõ. Khi hệ thống có nhiều đơn vị hoặc miền dữ liệu, nên làm rõ ý nghĩa:

~~~python
duration_seconds = 90
timeout_milliseconds = 5000
score_out_of_10 = 8.5
student_id = "STU-104"
is_completed = True
~~~

Những tên này gợi ý:

- Đơn vị đo (giây, mili-giây).
- Miền giá trị (điểm từ 0 đến 10).
- Loại định danh (mã học viên).
- Ý nghĩa Boolean (đã hoàn thành hay chưa).

### 17.1. Đặt tên và tránh che khuất builtins

Trong Python:

~~~python
numbers = [3, 5, 7]
total = sum(numbers)
~~~

Nếu gán `sum = 0` ở cùng phạm vi, ta sẽ che khuất tên builtin `sum` và sau đó `sum(numbers)` gây lỗi khi cố gọi một số nguyên như hàm.

Nên tránh dùng những tên như `list`, `dict`, `sum`, `str` cho biến khi không có lý do rõ ràng, đặc biệt trong mã học tập.

### 17.2. Không dùng tên để truyền thông tin bí mật

Tên biến có thể xuất hiện trong stack trace, log hoặc công cụ phân tích. Không được nhét mật khẩu, token hoặc dữ liệu cá nhân vào **tên ký hiệu** hoặc commit chúng như giá trị literal chỉ để tiện thử nghiệm. Dữ liệu nhạy cảm phải được quản lý bằng cơ chế cấu hình và bí mật phù hợp, không phải một biến có tên “secret” là đủ.

## 18. Theo dõi trạng thái từng bước (state tracing)

Một trong những kỹ năng cơ bản nhất khi học lập trình là **mô phỏng bằng tay** các câu lệnh và ghi lại trạng thái sau từng bước.

Xét:

~~~python
balance = 100
fee = 5
balance = balance - fee
fee = fee + 2
balance = balance - fee
~~~

Bảng theo dõi:

| Bước | Câu lệnh vừa thực hiện | `balance` | `fee` |
| ---: | --- | ---: | ---: |
| 0 | Chưa khởi tạo | Chưa có | Chưa có |
| 1 | `balance = 100` | 100 | Chưa có |
| 2 | `fee = 5` | 100 | 5 |
| 3 | `balance = balance - fee` | 95 | 5 |
| 4 | `fee = fee + 2` | 95 | 7 |
| 5 | `balance = balance - fee` | 88 | 7 |

Chìa khóa: tại **mỗi bước**, vế phải được đánh giá từ trạng thái hiện hành, sau đó phép gán làm thay đổi trạng thái cho bước kế tiếp.

### 18.1. Trạng thái gồm nhiều hơn các biến được in ra

Nếu chương trình còn giữ một danh sách:

~~~python
balance = 100
history = []
history.append(balance)
balance -= 5
history.append(balance)
~~~

Kết quả:

~~~text
balance = 95
history = [100, 95]
~~~

Một bảng chỉ ghi `balance` mà bỏ qua đối tượng `history` sẽ không mô tả đầy đủ trạng thái có thể quan sát được.

Ở mức mô hình chung, ta có thể dùng:

\[
State=(pc,\ environment,\ store,\ external\ state),
\]

trong đó:

- `pc` (*program counter*) chỉ vị trí lệnh/điều khiển đang thực hiện.
- `environment` ánh xạ những tên trong phạm vi tới vị trí hoặc đối tượng.
- `store` chứa những dữ liệu/đối tượng có thể thay đổi.
- `external\ state` đại diện một phần trạng thái bên ngoài được mô hình hóa như tệp, cơ sở dữ liệu, hàng đợi hoặc thông điệp.

Không phải mọi mô hình cần đủ bốn phần; một bài toán số học tuần tự có thể chỉ cần bảng các biến số nguyên.

### 18.2. Sơ đồ chuyển trạng thái

~~~text
S0: balance=100, fee=5
           |
           | balance = balance - fee
           v
S1: balance=95, fee=5
           |
           | fee = fee + 2
           v
S2: balance=95, fee=7
           |
           | balance = balance - fee
           v
S3: balance=88, fee=7
~~~

Khi học logic và kiểm chứng chương trình, các bước dạng `S_i → S_{i+1}` là nền tảng để nói về **tính đúng** của từng thao tác và cả chuỗi thực thi.

## 19. Vòng lặp: trạng thái, bất biến và tính kết thúc

Vòng lặp là nơi một số biến thay đổi nhiều lần; vì vậy cần phân biệt:

1. **Biến điều khiển**: chỉ số, bộ đếm, cờ dừng.
2. **Biến tích lũy**: tổng, tích, nghiệm tốt nhất.
3. **Dữ liệu đầu vào**: có thể không đổi hoặc bị sửa theo đặc tả.
4. **Bất biến**: mệnh đề phải đúng ở những điểm kiểm tra định trước.

Ví dụ tính tổng từ 1 đến `n`:

~~~python
def sum_1_to_n(n: int) -> int:
    if n < 0:
        raise ValueError("n phai khong am")

    i = 0
    total = 0

    while i < n:
        i += 1
        total += i

    return total
~~~

### 19.1. Lập bất biến

Ở đầu mỗi lần kiểm tra điều kiện:

\[
0\le i\le n,
\]

\[
total=\sum_{k=1}^{i}k=\frac{i(i+1)}{2}.
\]

**Khởi tạo:** `i=0`, `total=0`, tổng rỗng là 0.

**Duy trì:** giả sử đúng tại `i<n`. Thân vòng tăng `i` thành `i+1` và cộng chính giá trị đó vào `total`. Theo công thức tổng số nguyên liên tiếp:

\[
\frac{i(i+1)}{2}+(i+1)=\frac{(i+1)(i+2)}{2},
\]

nên bất biến tiếp tục đúng.

**Kết thúc:** khi điều kiện `i<n` sai và `i≤n` vẫn đúng, có `i=n`. Vậy:

\[
total=\frac{n(n+1)}{2}.
\]

**Tính kết thúc:** đại lượng `n-i` là số nguyên không âm ở đầu vòng và giảm 1 mỗi lượt cho đến 0, nên vòng lặp dừng.

Đây là minh họa của **đúng đắn toàn phần** trên đầu vào số nguyên `n≥0` theo ngữ nghĩa số nguyên Python và những giả định đã nêu.

### 19.2. Lỗi trạng thái khi quên cập nhật biến điều khiển

~~~python
i = 0
while i < 3:
    print(i)
    # Thiếu i += 1
~~~

Với điều kiện và trạng thái này, `i` không đổi, nên vòng lặp không có tiến triển tới điều kiện dừng. Một lỗi nhỏ trong việc cập nhật trạng thái khiến chương trình có thể chạy mãi.

**Độ đúng của phép tính** và **tính kết thúc** cần được xem như hai yêu cầu riêng.

### 19.3. Vòng lặp không nhất thiết cần biến thay đổi bên ngoài

Một hàm đệ quy cũng thể hiện tiến triển trạng thái thông qua **tham số của những lời gọi liên tiếp**, chẳng hạn `countdown(n-1)`. Trạng thái có thể nằm trong **ngăn xếp lời gọi**, không chỉ trong một biến được cập nhật bằng `+=`.

## 20. Hàm thuần, trạng thái được cô lập và khả năng kiểm thử

Khi một hàm chỉ phụ thuộc đầu vào và trả kết quả, ta dễ mô tả nó bằng quan hệ toán học hơn.

~~~python
def calculate_total(price: int, quantity: int) -> int:
    return price * quantity
~~~

Theo giả định đầu vào là số nguyên hợp lệ, `calculate_total(7,3)` luôn trả 21 và không sửa đối tượng bên ngoài.

Ngược lại:

~~~python
tax_rate = 0.1

def total_with_tax(price: float) -> float:
    return price * (1 + tax_rate)
~~~

Hàm phụ thuộc vào tên ở module `tax_rate`. Nếu tên đó được gán lại từ nơi khác, cùng `price` có thể cho kết quả khác. Nó không thuần theo mô hình trạng thái module thay đổi được.

### 20.1. Truyền phụ thuộc thành tham số

~~~python
def total_with_tax(price: float, tax_rate: float) -> float:
    return price * (1 + tax_rate)
~~~

Bây giờ các thông tin dùng tính toán được biểu diễn rõ trong tham số. Kết quả dễ tái lập và dễ kiểm thử.

### 20.2. Lợi ích của trạng thái cục bộ

- **Dễ hiểu:** biết chính xác dữ liệu nào ảnh hưởng kết quả.
- **Dễ kiểm thử:** không cần chuẩn bị và hoàn nguyên biến toàn cục ở mỗi test.
- **Dễ tái sử dụng:** hàm hoạt động với nhiều ngữ cảnh.
- **Dễ song song hóa:** ít rủi ro tranh chấp dữ liệu chia sẻ.
- **Dễ chứng minh:** điều kiện trước và sau thường mô tả bằng đầu vào/đầu ra rõ ràng.

Điều này không có nghĩa mọi chương trình phải hoàn toàn không có trạng thái. Ứng dụng thực tế cần lưu tiến độ, giao dịch, cache và kết nối; mục tiêu là **giữ tác dụng phụ rõ ràng và quản lý ranh giới của chúng**.

### 20.3. Tách logic thuần khỏi thao tác I/O

~~~python
def eligible(completed: bool, exam_score: float) -> bool:
    return completed and exam_score >= 7.0


def process_record(record: dict) -> bool:
    # Thao tác với dữ liệu bên ngoài là phần bao quanh.
    return eligible(record["completed"], record["exam_score"])
~~~

Hàm `eligible` dễ kiểm thử bằng bảng chân lý và các giá trị biên. Hàm `process_record` còn cần xử lý thiếu khóa, sai kiểu, dữ liệu không hợp lệ hoặc việc lấy bản ghi từ DB ở lớp gọi bên ngoài. Tách logic giúp mỗi lớp có **hợp đồng và kiểm thử phù hợp**.

## 21. Đối tượng có trạng thái: đóng gói hành vi và bất biến

Một đối tượng có thể gói nhiều giá trị liên quan thành **trạng thái nội bộ**, đồng thời cung cấp phương thức để cập nhật chúng theo quy tắc.

~~~python
class Wallet:
    def __init__(self, opening_balance: int = 0):
        if opening_balance < 0:
            raise ValueError("So du dau ky khong am")
        self._balance = opening_balance

    @property
    def balance(self) -> int:
        return self._balance

    def deposit(self, amount: int) -> None:
        if amount <= 0:
            raise ValueError("So tien nap phai duong")
        self._balance += amount

    def withdraw(self, amount: int) -> bool:
        if amount <= 0:
            raise ValueError("So tien rut phai duong")
        if amount > self._balance:
            return False
        self._balance -= amount
        return True


wallet = Wallet(100)
wallet.deposit(20)
print(wallet.withdraw(50))  # True
print(wallet.balance)       # 70
~~~

**Bất biến mong muốn:**

\[
balance\ge 0.
\]

Nếu chỉ gọi các phương thức theo hợp đồng với số nguyên phù hợp và không can thiệp trực tiếp vào thuộc tính nội bộ, bất biến này được giữ:

- Khởi tạo kiểm tra số dư không âm.
- Nạp chỉ tăng số dư bằng một số dương.
- Rút từ chối số tiền vượt quá số dư.

### 21.1. Đóng gói trong Python dựa nhiều vào quy ước

Tên `_balance` biểu thị thuộc tính **dùng nội bộ theo quy ước**, không phải một vùng bí mật tuyệt đối có runtime cấm mọi truy cập. Người gọi vẫn có thể cố tình sửa `wallet._balance`.

Nếu hệ thống cần bảo đảm mạnh hơn, có thể cần những ranh giới module, kiểm tra riêng, thiết kế bất biến hoặc cơ chế quyền truy cập/kiểu do ngôn ngữ khác cung cấp.

### 21.2. Bất biến lớp không tự bảo đảm tính đồng thời

Hai lời gọi `withdraw` đồng thời có thể cùng đọc số dư cũ và gây sai sót nếu những bước kiểm tra/trừ tiền không được thực hiện nguyên tử theo môi trường chạy. Ví dụ ở trên **chỉ minh họa ngữ nghĩa tuần tự**, không phải một ví điện tử an toàn giao dịch thực tế.

Đối với tiền thật hoặc số dư lưu ở DB, còn cần giao dịch, tính nhất quán, chống gửi trùng và xử lý lỗi vận hành.

## 22. Trạng thái chia sẻ và đồng thời

Giả sử hai luồng cùng cập nhật một biến đếm:

~~~text
counter = 0

Luồng A: đọc counter -> 0
Luồng B: đọc counter -> 0
Luồng A: ghi counter = 1
Luồng B: ghi counter = 1

counter cuối = 1, dù có hai lần tăng.
~~~

Đây là ví dụ **lost update**. Mỗi luồng thực hiện một phép tăng có vẻ hợp lý nếu xét riêng, nhưng khi xen kẽ, trạng thái cuối không đáp ứng điều kiện mong muốn.

### 22.1. Đọc–sửa–ghi khác một phép toán nguyên tử

Biểu thức `counter += 1` có thể được giải thích thành nhiều bước logic: đọc giá trị, tính kết quả, ghi giá trị mới. **Không được mặc định** toàn bộ là một bước nguyên tử chỉ vì được viết trên một dòng.

Cách xử lý có thể gồm:

- Dùng **lock/mutex** bảo vệ vùng cập nhật quan trọng.
- Dùng **atomic operation** do ngôn ngữ/runtime/hệ điều hành cung cấp.
- Dùng cơ chế truyền thông điệp thay vì chia sẻ dữ liệu có thể sửa.
- Đưa cập nhật vào một **giao dịch cơ sở dữ liệu** với ràng buộc và mức cô lập phù hợp.

Cần áp dụng đúng cơ chế cho nền tảng cụ thể. Không nên dựa vào GIL của một bản triển khai Python như một chứng minh nguyên tử của mọi thao tác ghép hoặc mọi cấu hình Python.

### 22.2. Hai vấn đề khác nhau: dữ liệu bị thay đổi và dữ liệu bị quan sát

Một thuật toán có thể cần **ảnh chụp nhất quán (snapshot)** của trạng thái, không chỉ tránh viết đè. Nếu một luồng đọc số dư rồi đọc lịch sử giao dịch tại hai thời điểm khác nhau, nó có thể thấy một cặp dữ liệu chưa từng tồn tại đồng thời theo quy tắc nghiệp vụ.

Đó là lý do hệ thống dữ liệu dùng các mức cô lập và giao thức cập nhật có tổ chức. Khái niệm “trạng thái chương trình” mở rộng thành **trạng thái chia sẻ giữa tác vụ**, không còn chỉ là các biến trong một hàm.

## 23. Trạng thái tạm thời, trạng thái lưu bền và trạng thái phân tán

Không phải mọi thay đổi trạng thái đều có cùng thời gian sống hoặc mức độ tin cậy.

| Loại trạng thái | Nơi thường được giữ | Ví dụ | Điều cần quan tâm |
| --- | --- | --- | --- |
| **Cục bộ trong hàm** | Frame hoặc cấu trúc runtime | `total` khi tính tổng | Scope, lifetime, khởi tạo |
| **Trong đối tượng** | Bộ nhớ của tiến trình | `wallet._balance` trong ví dụ | Aliasing, quyền sửa, bất biến |
| **Trong bộ nhớ đệm** | RAM/cache | Kết quả truy vấn mới nhất | Hết hạn, nhất quán, invalidation |
| **Trong tệp** | Lưu trữ bền vững | Tệp cấu hình đã ghi | Lỗi I/O, quyền ghi, đồng bộ dữ liệu |
| **Trong cơ sở dữ liệu** | Hệ quản trị dữ liệu | Tiến độ học viên | Giao dịch, ràng buộc, cạnh tranh |
| **Trong nhiều dịch vụ** | Nhiều tiến trình/máy | Trạng thái đơn hàng phân tán | Thông điệp trễ, retry, dữ liệu không đồng bộ |

### 23.1. Một biến trong RAM không tự là dữ liệu bền vững

~~~python
progress = {"lesson_id": 12, "completed": True}
~~~

Biến `progress` chỉ tồn tại trong tiến trình theo ngữ nghĩa runtime. Nếu tiến trình kết thúc, trạng thái này không tự được lưu vào DB hay tệp.

Để tiến độ học viên tồn tại qua lần đăng nhập sau, cần một thao tác lưu bền và xử lý lỗi tương ứng. Bằng chứng “đã gán `completed=True` trong RAM” **không đồng nghĩa** “bản ghi dữ liệu đã được commit thành công”.

### 23.2. Trạng thái và sự kiện khác nhau

Hệ thống có thể lưu **trạng thái hiện tại**:

~~~text
lesson.completed = true
~~~

hoặc lưu một **sự kiện**:

~~~text
StudentCompletedLesson(student_id, lesson_id, timestamp)
~~~

Trạng thái là ảnh chụp kết quả hiện hành; sự kiện mô tả một biến cố dùng để suy ra hoặc cập nhật trạng thái. Nếu sự kiện được xử lý nhiều lần do retry, hệ thống cần thiết kế tránh cộng điểm hoặc cấp chứng chỉ trùng.

### 23.3. Không có một “biến toàn cục” chung giữa mọi máy

Một biến module trong dịch vụ A thường chỉ thuộc tiến trình/instance A. Dịch vụ B hoặc instance khác không tự chia sẻ cùng vùng bộ nhớ này. Muốn phối hợp trạng thái, cần dùng DB, message queue, RPC, bộ nhớ chia sẻ thực sự hoặc một cơ chế đồng bộ phù hợp.

Đây là bước nối kiến thức biến và trạng thái ở cấp chương trình với **hệ điều hành, mạng và hệ thống phân tán**.

## 24. Debug trạng thái: quan sát đúng thứ mình cần biết

Một chương trình có thể cho kết quả sai vì **giá trị**, **liên kết tên**, **tác dụng phụ** hoặc **thứ tự thực thi** không giống giả định của người viết.

Một chiến lược debug hữu ích là:

1. Xác định **trạng thái mong đợi** trước và sau thao tác.
2. Đặt điểm quan sát tại ranh giới quan trọng (đầu hàm, cuối hàm, trước/sau vòng lặp, lúc lỗi).
3. Quan sát **giá trị** và, khi có đối tượng chia sẻ, quan sát cả **identity/quan hệ tham chiếu**.
4. So sánh trạng thái thực tế với **bất biến hoặc điều kiện sau** đã viết.
5. Dùng một đầu vào nhỏ nhất có thể tái hiện lỗi.

### 24.1. In giá trị không cho biết toàn bộ quan hệ alias

~~~python
a = [1, 2]
b = [1, 2]
c = a

print(a, b, c)  # [1, 2] [1, 2] [1, 2]
print(a == b)   # True
print(a is b)   # False
print(a is c)   # True
~~~

Nếu chỉ in nội dung, bạn không thể phân biệt `b` là bản sao hay một alias của `a`. Khi lỗi liên quan đến dữ liệu bị sửa “từ đâu đó”, câu hỏi identity thường có ích hơn.

Trong Python, hàm `id()` trả một định danh của đối tượng trong thời gian sống của nó theo ngữ nghĩa Python, nhưng **không được coi một giá trị `id()` là địa chỉ bộ nhớ ổn định trên mọi runtime**.

### 24.2. Snapshot để so sánh trước và sau

~~~python
from copy import deepcopy

data = {"marks": [7, 8]}
before = deepcopy(data)

data["marks"].append(9)

print(before)  # {'marks': [7, 8]}
print(data)    # {'marks': [7, 8, 9]}
~~~

Trong ví dụ này, `deepcopy` tạo một bản sao đủ độc lập cho cấu trúc dictionary/list đơn giản. Với tài nguyên đặc biệt như socket, transaction hoặc đối tượng có hành vi sao chép tùy chỉnh, không nên sử dụng `deepcopy` một cách mù quáng.

### 24.3. Debugger và bước thực thi

Các trình gỡ lỗi (*debugger*) thường hỗ trợ:

- **Breakpoint:** tạm dừng tại một dòng hoặc điều kiện.
- **Step over / step into:** đi qua dòng lệnh hoặc đi vào lời gọi hàm.
- **Watch:** theo dõi giá trị của một biểu thức/biến.
- **Call stack:** xem chuỗi lời gọi và các frame hiện tại.
- **Conditional breakpoint:** dừng khi một thuộc tính trạng thái được thỏa.

Đặc biệt, khi có nhiều luồng, việc dừng để quan sát có thể **thay đổi lịch chạy** và làm lỗi tranh chấp biến mất. Với lỗi đồng thời, cần kết hợp log, kiểm thử tái lập có kiểm soát và công cụ phân tích phù hợp.

### 24.4. Log phải tôn trọng dữ liệu nhạy cảm

Trạng thái có thể chứa token xác thực, điểm cá nhân hoặc thông tin thanh toán. Không nên log toàn bộ đối tượng chỉ để debug. Hãy ghi những trường tối thiểu cần thiết, dùng mã định danh/độ đo có kiểm soát và tuân quy định bảo vệ dữ liệu.

## 25. Kiểm thử và chứng minh một thao tác cập nhật trạng thái

Ví dụ một hàm tăng bộ đếm điểm khi hoàn thành một bài học.

~~~python
def add_completed_lesson(completed: int, delta: int = 1) -> int:
    if completed < 0 or delta <= 0:
        raise ValueError("completed >= 0 va delta > 0")
    return completed + delta
~~~

### 25.1. Điều kiện trước và sau

Đối với đầu vào số nguyên hợp lệ:

- **Điều kiện trước:** `completed≥0` và `delta>0`.
- **Điều kiện sau:** `result=completed+delta` và `result>completed`.
- **Không có mutation:** hàm không sửa một đối tượng trạng thái được truyền vào; giá trị `completed` của phía gọi không bị thay đổi do tham chiếu qua một đối tượng số nguyên.

Có thể diễn đạt bằng logic Hoare:

\[
\{completed\ge0\ \land\ delta>0\}
\quad
result:=completed+delta
\quad
\{result=completed+delta\ \land\ result>completed\}.
\]

Ở đây ký hiệu `:=` biểu thị thao tác gán trong đặc tả, tránh nhầm với đẳng thức toán học.

### 25.2. Test giá trị biên

~~~python
def test_add_completed_lesson():
    assert add_completed_lesson(0) == 1
    assert add_completed_lesson(5, 2) == 7
    assert add_completed_lesson(100, 1) == 101

    for x, y in [(-1, 1), (0, 0), (3, -2)]:
        try:
            add_completed_lesson(x, y)
        except ValueError:
            pass
        else:
            raise AssertionError("Đầu vào không hợp lệ đã được chấp nhận")
~~~

Các test này kiểm tra **những trường hợp đã chọn**, không tự chứng minh đúng cho mọi số nguyên. Mặt khác, phép cộng số nguyên Python theo mô hình đã nêu đủ đơn giản để lập luận hình thức về quan hệ kết quả.

### 25.3. Phân tích tĩnh bổ sung gì?

Một type checker có thể cảnh báo nếu người gọi truyền chuỗi thay vì số nguyên theo annotation. Một bộ phân tích luồng có thể kiểm tra xem hàm có gọi một nhánh cập nhật sai điều kiện không.

Nhưng **không phải mọi type checker tự kiểm tra miền giá trị** `completed≥0` hoặc tính kết thúc của mọi hàm. Với dữ liệu đến từ API hay DB, validation runtime vẫn có vai trò riêng.

### 25.4. Khi cập nhật dữ liệu bền vững

Nếu hoàn thành bài học được lưu vào DB, hàm trả về số mới **chưa đủ** để chứng minh hệ thống đã ghi thành công. Ngoài điều kiện trước/sau của phép cộng, cần kiểm tra giao dịch, idempotency, lỗi mạng, quyền học viên và quy tắc chống cập nhật trùng.

Đây là ví dụ tại sao cần phân biệt **trạng thái của một hàm thuần** với **trạng thái nghiệp vụ của hệ thống**.

## 26. Những ngộ nhận phổ biến và cách sửa

| Ngộ nhận | Giải thích đúng |
| --- | --- |
| “Tên biến chính là giá trị.” | Tên là ký hiệu/đường truy cập; giá trị hoặc đối tượng là dữ liệu mà tên có thể chỉ tới. |
| “Phép gán `x=x+1` là phương trình toán học.” | Trong lập trình đó là thao tác cập nhật trạng thái, không phải đẳng thức. |
| “Python gán số theo giá trị, list theo tham chiếu bằng hai cơ chế khác nhau.” | Tên Python liên kết với đối tượng; số nguyên bất biến còn list có thể sửa. |
| “Viết `b=a` là tạo bản sao dữ liệu.” | Thường chỉ tạo liên kết/chép giá trị; với Python list, hai tên cùng trỏ một đối tượng. |
| “`==` và `is` giống nhau.” | `==` so sánh equality, `is` kiểm tra identity. |
| “Bất biến của tuple nghĩa là mọi thứ bên trong không đổi.” | Tuple không cho gán lại phần tử, nhưng đối tượng con mutable vẫn có thể bị sửa. |
| “Tham số hàm thay đổi thì biến ở phía gọi luôn thay đổi.” | Rebinding tên cục bộ khác mutation dữ liệu được chia sẻ. |
| “Biến cục bộ luôn biến mất hoàn toàn khi hàm trả về.” | Closure hoặc tham chiếu được trả về có thể giữ đối tượng/trạng thái còn sống. |
| “List mặc định trong tham số Python được tạo lại mỗi lần gọi.” | Mặc định mutable thường được đánh giá một lần tại lúc định nghĩa hàm. |
| “Mọi vòng lặp đều cần biến toàn cục.” | Trạng thái có thể ở biến cục bộ, tham số đệ quy hoặc cấu trúc bất biến. |
| “Một dòng `counter+=1` luôn nguyên tử.” | Phụ thuộc mô hình thực thi và loại thao tác; với đồng thời phải có bảo đảm rõ. |
| “Đã gán dữ liệu vào dict nghĩa là đã lưu vào DB.” | Cập nhật RAM khác commit dữ liệu bền vững. |
| “Đặt tên `MAX` viết hoa trong Python khiến nó thành hằng số.” | Đây chủ yếu là quy ước, không phải khóa gán lại tại runtime. |
| “Có type annotation nghĩa là Python tự từ chối mọi kiểu sai khi gán.” | Annotation phục vụ công cụ và tài liệu; cần validation runtime nếu yêu cầu. |
| “Một test thành công chứng minh chương trình đúng với mọi trạng thái.” | Test chỉ quan sát các đầu vào và trạng thái đã kiểm tra, trừ khi bao phủ hết miền hữu hạn hợp lệ. |
| “Đặt tên `secret` làm dữ liệu trở nên an toàn.” | Bảo mật đòi cơ chế lưu, truy cập và bảo vệ dữ liệu, không phải chỉ là cách đặt tên. |

## 27. Bài tập thực hành có đáp án

### Bài 1. Theo dõi hai phép gán

**Đề:** Kết quả của đoạn mã sau?

~~~python
x = 3
y = x + 2
x = x * 2
print(x, y)
~~~

**Lời giải:** `y=5` được tính khi `x=3`. Sau đó `x=6`. Đầu ra: `6 5`. Việc cập nhật `x` không tự tính lại giá trị đã gán cho `y`.

### Bài 2. Phép gán có phải đẳng thức không?

**Đề:** Vì sao `count = count + 1` hợp lệ trong nhiều ngôn ngữ dù `count=count+1` vô lý như một đẳng thức số học?

**Lời giải:** Dấu `=` ở câu lệnh này có nghĩa **gán kết quả của biểu thức vế phải** vào biến/tên bên trái, tức chuyển trạng thái. Không phải kiểm tra hai biểu thức bằng nhau. Trong Python, so sánh bằng nhau dùng `==`.

### Bài 3. Giá trị khác tên

**Đề:** `price=120`. “price” là gì, “120” là gì?

**Lời giải:** `price` là **tên** dùng trong mã, còn `120` là một **giá trị số nguyên**, được biểu diễn bằng literal. Theo mô hình Python, tên `price` được liên kết tới đối tượng mang giá trị 120.

### Bài 4. Aliasing

**Đề:** Kết quả của đoạn sau?

~~~python
a = [2, 4]
b = a
a[1] = 9
print(b)
~~~

**Lời giải:** `[2,9]`, vì `a` và `b` trỏ tới **cùng list** và `a[1]=9` thay đổi đối tượng đó.

### Bài 5. Gán lại không phải mutation

**Đề:** Tại sao kết quả sau khác bài 4?

~~~python
a = [2, 4]
b = a
a = [2, 9]
print(b)
~~~

**Lời giải:** `b` vẫn là `[2,4]`. Lệnh `a=[2,9]` tạo list khác và **gán lại tên `a`**; không sửa list đang được `b` tham chiếu.

### Bài 6. Equality và identity

**Đề:** Cho `a=[1]`, `b=[1]`, `c=a`. Các phép `a==b`, `a is b`, `a is c` có kết quả gì?

**Lời giải:** Lần lượt `True`, `False`, `True`. Hai list có thể có nội dung bằng nhau mà là hai đối tượng khác; `c` được gán cùng đối tượng với `a`.

### Bài 7. Sao chép nông

**Đề:** Cho:

~~~python
a = [[1], [2]]
b = a.copy()
b[0].append(7)
print(a)
~~~

**Lời giải:** `[[1,7],[2]]`. `b` là list ngoài khác, nhưng list con tại vị trí 0 vẫn được chia sẻ. Muốn không sửa list con gốc, cần sao chép các list con hoặc dùng cách phù hợp như `deepcopy` với dữ liệu đơn giản.

### Bài 8. Phạm vi cục bộ

**Đề:** Chuyện gì xảy ra?

~~~python
total = 10

def f():
    total = 3
    return total

print(f())
print(total)
~~~

**Lời giải:** In lần lượt `3` rồi `10`. `total` trong `f` là biến cục bộ, che khuất tên cấp module mà không cập nhật nó.

### Bài 9. UnboundLocalError

**Đề:** Vì sao hàm sau lỗi?

~~~python
level = 2

def next_level():
    level = level + 1
    return level
~~~

**Lời giải:** Do có phép gán `level` trong hàm, Python xem đó là tên cục bộ. Vế phải cố đọc biến cục bộ trước khi được gán. Có thể sửa bằng cách truyền giá trị làm tham số:

~~~python
def next_level(level):
    return level + 1
~~~

Cách này tách rõ đầu vào–đầu ra, không cần trạng thái toàn cục.

### Bài 10. Tham số và số nguyên

**Đề:** Kết quả?

~~~python
def bump(x):
    x += 1

n = 5
bump(n)
print(n)
~~~

**Lời giải:** `5`. Phép cập nhật trong hàm chỉ làm thay đổi **liên kết tên tham số `x`** với số nguyên mới; số nguyên bất biến và liên kết `n` của phía gọi không đổi.

### Bài 11. Tham số và danh sách

**Đề:** Kết quả?

~~~python
def bump(items):
    items.append(1)

n = [5]
bump(n)
print(n)
~~~

**Lời giải:** `[5,1]`. `items` và `n` cùng tham chiếu một list, còn `append` sửa chính đối tượng ấy.

### Bài 12. Mutable default

**Đề:** Điều gì xảy ra?

~~~python
def f(x, history=[]):
    history.append(x)
    return history

print(f(1))
print(f(2))
~~~

**Lời giải:** Lần lượt `[1]` và `[1,2]` vì các lần gọi mặc định chia sẻ một list được tạo khi định nghĩa hàm. Nếu cần list mới, dùng tham số mặc định `None` và tạo `[]` trong thân hàm.

### Bài 13. Closure late binding

**Đề:** Kết quả?

~~~python
functions = []
for i in range(3):
    functions.append(lambda: i)

print([f() for f in functions])
~~~

**Lời giải:** `[2,2,2]` trong ngữ nghĩa Python ở ví dụ. Mỗi lambda đọc tên `i` khi được gọi sau khi vòng lặp kết thúc. Cách tạo các giá trị 0,1,2 là `lambda i=i: i` ở thời điểm tạo từng lambda.

### Bài 14. Chứng minh vòng lặp

**Đề:** Với hàm `sum_1_to_n` ở mục 19, hãy nêu bất biến và đại lượng chứng minh dừng.

**Lời giải:** Ở đầu vòng, `0≤i≤n` và `total=i(i+1)/2`. Đại lượng `n-i` là số nguyên không âm, giảm 1 mỗi lượt. Khi `i=n`, hậu điều kiện `total=n(n+1)/2` được suy ra.

### Bài 15. Sao chép dữ liệu và chi phí

**Đề:** Với list gồm `n` tham chiếu, thao tác `b=a.copy()` có thời gian và bộ nhớ phụ thế nào theo `n`?

**Lời giải:** Thường **O(n)** thời gian và **O(n)** bộ nhớ để sao chép các tham chiếu của list ngoài; không sao chép sâu toàn bộ các đối tượng con. Trong khi đó `b=a` thường O(1) vì chỉ sao chép liên kết tới cùng đối tượng.

### Bài 16. Bất biến đối tượng

**Đề:** Một ví điện tử có số dư không âm. Vì sao cho phép mọi nơi viết trực tiếp `wallet.balance=-100` gây nguy hiểm?

**Lời giải:** Việc cập nhật không thông qua các phương thức xác thực phá bất biến `balance≥0`. Cần kiểm soát đường cập nhật, lập hợp đồng, kiểm tra dữ liệu và với hệ thống thật còn cần giao dịch, đồng thời và phân quyền.

### Bài 17. Cập nhật đồng thời

**Đề:** Hai luồng cùng tăng `counter`, nhưng kết quả chỉ tăng 1. Vì sao?

**Lời giải:** Hai thao tác đọc–sửa–ghi có thể xen kẽ; cả hai cùng đọc giá trị cũ rồi ghi cùng giá trị mới, gây **lost update**. Cần đồng bộ hoặc thao tác nguyên tử trong nền tảng phù hợp.

### Bài 18. RAM khác DB

**Đề:** Một endpoint gán `student["completed"]=True` trong một dict rồi trả HTTP 200. Có đủ để chứng minh kết quả đã được lưu lâu dài trong cơ sở dữ liệu không?

**Lời giải:** Chưa. Đây chỉ chứng minh dict trong bộ nhớ đã bị sửa trong một đường chạy. Cần bước ghi bền vững và kiểm tra giao dịch/commit, xử lý lỗi và điều kiện đồng thời.

### Bài 19. Kiểu và validation

**Đề:** Với `score: float = 7.5`, câu lệnh `score="bảy"` có bị Python runtime từ chối chỉ vì annotation không?

**Lời giải:** Không. Type checker tĩnh có thể cảnh báo, nhưng annotation không phải cơ chế khóa kiểu tự động lúc gán trong Python. Dữ liệu từ API vẫn cần validation runtime nếu thuộc tính kiểu và miền là bắt buộc.

### Bài 20. Phân biệt tính đúng và khả năng kiểm thử

**Đề:** Một hàm đọc biến global `tax_rate` rồi trả tiền thuế. Vì sao truyền `tax_rate` làm tham số có thể tốt hơn?

**Lời giải:** Điều kiện ảnh hưởng kết quả trở nên rõ ràng, giảm phụ thuộc trạng thái ẩn, giúp test tái lập và chứng minh quan hệ giữa đầu vào–đầu ra. Tuy nhiên, nếu toàn hệ thống phải dùng một mức thuế cấu hình, vẫn cần cơ chế lấy cấu hình đúng và quản lý thay đổi ở ranh giới nghiệp vụ.

## 28. Checklist trước khi sử dụng hoặc cập nhật một biến

Khi đọc mã có nhiều tên và đối tượng, hãy kiểm tra:

1. **Tên này tồn tại trong scope nào?** Local, enclosing, module hay builtin?
2. **Giá trị hiện hành là gì?** Nó được tạo hoặc cập nhật ở bước nào?
3. **Đang đọc, gán lại hay sửa đối tượng?** Ba thao tác có tác động khác nhau.
4. **Đối tượng mutable hay immutable?** Có alias khác cùng quan sát mutation không?
5. **Có cần bản sao không?** Sao chép nông đủ hay cần dữ liệu con độc lập?
6. **Tham số hàm có thể sửa dữ liệu phía gọi không?** Hợp đồng đã nêu rõ chưa?
7. **Có trạng thái ẩn nào tác động kết quả không?** Global, closure, cache, clock hoặc I/O?
8. **Biến đã được khởi tạo trên mọi đường thực thi chưa?**
9. **Kiểu và miền giá trị được bảo đảm ở đâu?** Type checker, runtime validation hay giả định của người gọi?
10. **Đơn vị đo và tên biến có rõ không?** Giây khác mili-giây, điểm khác phần trăm.
11. **Có bất biến nào phải giữ sau khi cập nhật không?** Số dư, chỉ số, tổng, trạng thái nghiệp vụ?
12. **Thứ tự đánh giá và tác dụng phụ có rõ không?** Có phụ thuộc vào một chi tiết ngôn ngữ ít người biết?
13. **Trạng thái có cần sống qua lời gọi hàm hoặc lần chạy ứng dụng không?** Heap/object khác lưu bền DB.
14. **Có nhiều luồng/tiến trình cùng truy cập không?** Cần cơ chế đồng bộ hay snapshot?
15. **Có lỗi khi dữ liệu rỗng, thiếu, trùng hoặc sai kiểu không?**
16. **Cần quan sát bằng gì?** Bảng trace, debugger, unit test, bất biến, log có kiểm soát.
17. **Thay đổi này ảnh hưởng tài nguyên ra sao?** Sao chép nông, sao chép sâu, mutation tại chỗ, tạo đối tượng mới?
18. **Tên này có được đặt sao cho người khác hiểu ý định không?**

## 29. Bảng thuật ngữ cốt lõi

| Thuật ngữ | Cách hiểu ngắn gọn |
| --- | --- |
| **Value** | Dữ liệu được dùng trong tính toán, chẳng hạn số, chuỗi hoặc cấu trúc tổng hợp |
| **Literal** | Cách viết trực tiếp một giá trị hoặc cấu trúc giá trị trong mã |
| **Name / Identifier** | Ký hiệu dùng để tham chiếu tới một thực thể theo quy tắc ngôn ngữ |
| **Variable** | Cơ chế giữ/truy cập dữ liệu có thể thay đổi theo trạng thái, tùy mô hình ngôn ngữ |
| **Binding / Rebinding** | Liên kết hoặc liên kết lại tên với đối tượng/giá trị |
| **Assignment** | Phép gán cập nhật liên kết hoặc vị trí lưu trữ |
| **Object** | Thực thể dữ liệu có giá trị/kiểu/identity theo mô hình đối tượng của ngôn ngữ |
| **Identity** | Quan hệ hai tham chiếu có trỏ tới cùng một đối tượng hay không |
| **Equality** | Quan hệ hai giá trị/đối tượng được coi là bằng nhau theo ngữ nghĩa |
| **Mutation** | Thay đổi nội dung của một đối tượng hoặc trạng thái có thể sửa |
| **Aliasing** | Nhiều tên/đường dẫn cùng tham chiếu tới một vị trí hoặc đối tượng |
| **Shallow copy** | Sao chép lớp ngoài, thường chia sẻ các đối tượng con |
| **Deep copy** | Sao chép các thành phần bên trong theo quy tắc của kiểu/thư viện |
| **Scope** | Phạm vi mã mà một tên có thể được tra cứu |
| **Lifetime** | Khoảng thời gian một đối tượng/vùng lưu trữ tồn tại |
| **Closure** | Hàm có quyền truy cập những liên kết từ phạm vi từ vựng bao quanh |
| **State** | Thông tin đủ để mô tả trạng thái thực thi trong mô hình đã chọn |
| **Side effect** | Thay đổi trạng thái có thể quan sát ngoài kết quả trả về |
| **Pure function** | Hàm có kết quả phụ thuộc đầu vào và không có tác dụng phụ quan sát được trong mô hình |
| **Invariant** | Mệnh đề được duy trì tại những điểm xác định trong chương trình |
| **Atomicity** | Bảo đảm một thao tác hoặc nhóm thao tác được quan sát như một đơn vị không bị xen kẽ theo mô hình |
| **Persistent state** | Trạng thái tồn tại lâu dài nhờ cơ chế lưu trữ có hợp đồng về độ bền |
| **Type checking** | Kiểm tra những quan hệ kiểu theo hệ kiểu và phạm vi của công cụ/ngôn ngữ |

## 30. Tổng kết: hiểu biến là hiểu cách chương trình tiến triển

**Giá trị** là dữ liệu. **Tên** là cách mã nguồn nhắc tới dữ liệu hoặc thực thể. **Biến và phép gán** biểu diễn sự thay đổi theo thời gian, nhưng mô hình cụ thể khác nhau giữa ngôn ngữ: đôi khi là ghi vào một ô nhớ, đôi khi là liên kết lại tên với đối tượng.

**Trạng thái chương trình** không chỉ là vài biến số nguyên. Nó còn có thể bao gồm đối tượng mutable được chia sẻ, closure, ngăn xếp lời gọi, dữ liệu trong bộ nhớ, giao dịch cơ sở dữ liệu và thông điệp trong hệ thống phân tán. Khi hai tên cùng chỉ một đối tượng, mutation có thể tạo tác động ở nơi khác; khi hai tác vụ cùng cập nhật, một thao tác đúng riêng lẻ có thể tạo kết quả sai do xen kẽ.

Muốn viết phần mềm đáng tin cậy, hãy **phân biệt gán lại tên với sửa đối tượng**, khai báo rõ điều kiện trước/sau, quản lý phạm vi và trạng thái chia sẻ, viết hàm thuần khi phù hợp, kiểm tra đầu vào và xác định bất biến cho từng thao tác quan trọng.

Từ những khái niệm nhỏ này, người học có thể tiếp cận **thuật toán, cấu trúc dữ liệu, chứng minh độ đúng, tối ưu tài nguyên và thiết kế hệ thống** với một mô hình tư duy nhất quán: mỗi câu lệnh đọc một trạng thái, thực hiện một phép tính hoặc tác dụng phụ, rồi đưa chương trình sang trạng thái kế tiếp theo những quy tắc có thể phân tích và kiểm chứng.



