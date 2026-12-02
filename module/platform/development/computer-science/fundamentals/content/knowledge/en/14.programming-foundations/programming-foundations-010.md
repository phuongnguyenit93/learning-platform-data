# Đọc mã, lần vết thực hiện và dự đoán kết quả trước khi chạy

## 1. Đọc mã là mô phỏng chính xác một chương trình, không phải đoán ý định

Xét đoạn Python:

~~~python
x = 2
y = x + 3
x = 10
print(x, y)
~~~

Kết quả là:

~~~text
10 5
~~~

Không phải `10 13`, vì `y = x + 3` đã được tính khi `x` còn bằng 2. Sau đó thay đổi `x` không làm Python tự tính lại `y`.

Ví dụ nhỏ này thể hiện kỹ năng **đọc mã và lần vết thực hiện** (*code reading / execution tracing*): xác định **lệnh nào được thực thi, vào thời điểm nào, với trạng thái nào**, rồi suy ra kết quả quan sát được. Kỹ năng này có ý nghĩa trong:

- Hiểu chương trình người khác viết trước khi sửa.
- Phát hiện lỗi sai một đơn vị, nhánh điều kiện sai hoặc cập nhật biến thiếu.
- Giải thích vòng lặp, hàm, đệ quy và cấu trúc dữ liệu.
- Dự đoán vì sao một test thất bại, thay vì chỉ thử sửa ngẫu nhiên.
- Hiểu chương trình tác động lên tệp, cơ sở dữ liệu hoặc mạng như thế nào.
- Phân tích số bước, độ phức tạp và bất biến thuật toán.

Trong module **COMPUTER_SCIENCE_FUNDAMENTALS** và chương **Nền tảng lập trình**, bài này nối tư duy tính toán, biểu diễn dữ liệu, logic, thuật toán, cấu trúc dữ liệu và tính đúng với một phương pháp rất thực dụng: **trước khi chạy, ta có thể mô phỏng chương trình bằng các quy tắc xác định**.

### Mục tiêu sau bài học

Bạn sẽ có khả năng:

1. Phân biệt **mã nguồn, trạng thái, thứ tự thực thi, kết quả trả về, đầu ra in ra và tác dụng phụ**.
2. Thiết lập **bảng lần vết** và cập nhật đúng ở từng bước.
3. Đánh giá biểu thức, điều kiện và phép gán theo ngữ nghĩa Python đã cho.
4. Lần vết `for`, `while`, `break`, `continue` và vòng lặp lồng nhau.
5. Theo dõi hàm, phạm vi tên, tham số, giá trị trả về, lời gọi đệ quy.
6. Nhận ra ảnh hưởng của **đối tượng có thể thay đổi, aliasing, slicing và sao chép**.
7. Dự đoán đường ngoại lệ và các trường hợp chương trình không đến được lệnh `print`.
8. Biết khi nào dự đoán **không thể có một kết quả duy nhất** nếu thiếu dữ liệu, phụ thuộc môi trường hoặc có đồng thời.
9. Kiểm tra dự đoán bằng test, debugger và bất biến mà không nhầm một vài lần chạy với chứng minh tổng quát.

> **Quy ước:** Ví dụ thực hành chủ yếu dùng **Python 3**, các phép toán số nguyên trong miền nhỏ, chương trình chạy tuần tự và dữ liệu đầu vào được ghi rõ. Khi so sánh với C/JavaScript hoặc có tương tác hệ thống, bài sẽ nêu những khác biệt quan trọng. Dự đoán được trình bày bằng cách **lý luận từ mã**, không dựa vào việc thực thi mã để có đáp án.

## 2. Sáu câu hỏi phải trả lời trước khi đoán đầu ra

Khi nhìn vào một đoạn code, hãy đặt các câu hỏi sau theo thứ tự.

| Câu hỏi | Điều phải xác định | Ví dụ |
| --- | --- | --- |
| **Ngôn ngữ gì?** | Python, C, JavaScript... và ngữ nghĩa cần thiết | `/` trong Python 3 khác `//` |
| **Bắt đầu ở đâu?** | Dòng đầu, hàm được gọi hay một điểm tiếp tục | Khai báo hàm chưa làm thân hàm chạy |
| **Đầu vào là gì?** | Tham số, dữ liệu đọc, trạng thái ban đầu | `n=4` khác `n=0` |
| **Thứ tự nào?** | Rẽ nhánh, vòng lặp, lời gọi, ngoại lệ | `if` có thể bỏ qua cả khối |
| **Điều gì thay đổi?** | Tên, nội dung đối tượng, danh sách, file... | `a=b` khác `a.append(x)` |
| **Đang hỏi kết quả nào?** | Giá trị `return`, văn bản `print`, trạng thái cuối hay lỗi | Một hàm có thể trả số nhưng không in gì |

### 2.1. Không trộn lẫn giá trị trả về với dòng in ra

~~~python
def double(n):
    return n * 2

result = double(5)
~~~

Đoạn này tính `result=10` nhưng **không in gì**. Nếu chương trình chỉ gồm những dòng này, **stdout rỗng**.

~~~python
def double(n):
    print(n * 2)

result = double(5)
print(result)
~~~

Kết quả in:

~~~text
10
None
~~~

Vì `double(5)` gọi `print(10)` rồi kết thúc mà không có `return` tường minh, nên trả về `None`. Sau đó `print(result)` in `None`.

**Quy tắc:** lập **hai cột riêng** cho *trạng thái/giá trị trả về* và *đầu ra in ra*. Đừng lấy kết quả của một biểu thức làm đầu ra nếu không có hành vi xuất tương ứng.

### 2.2. Mô hình máy thực thi tối giản

Ta có thể hình dung một chương trình tuần tự qua bốn phần:

~~~text
                 MÃ NGUỒN
                    |
                    v
         Vị trí lệnh đang chạy (pc)
                    |
          đọc dữ liệu/đánh giá biểu thức
                    |
                    v
     Trạng thái: tên, giá trị, đối tượng
                    |
                    +----> Tác dụng phụ: stdout, file, DB...
                    |
                    v
             Vị trí lệnh kế tiếp
~~~

Một trạng thái đơn giản có thể được ký hiệu:

\[
S=(pc,\ \sigma,\ H,\ O),
\]

trong đó:

- `pc` là vị trí điều khiển đang thực hiện.
- `σ` là ánh xạ các tên đang có liên kết trong phạm vi.
- `H` là trạng thái những đối tượng có thể thay đổi hoặc bộ nhớ liên quan.
- `O` là đầu ra/tác dụng phụ đã quan sát đến thời điểm đó.

Với bài toán chỉ có vài số nguyên, ta thường chỉ cần bảng `pc` và giá trị các biến. Với danh sách được chia sẻ qua nhiều tên, cần theo dõi thêm **đối tượng nào đang được tham chiếu**.

## 3. Bảng lần vết: phương pháp cốt lõi

Đọc bằng mắt một đoạn 15 dòng dễ khiến ta vô tình dùng giá trị tương lai cho phép tính quá khứ. **Bảng lần vết (trace table)** buộc ta ghi lại đúng trạng thái sau từng lệnh.

Xét:

~~~python
a = 4
b = 2
a = a + b
b = a - b
print(a, b)
~~~

Bảng:

| Bước | Lệnh thực hiện | `a` sau lệnh | `b` sau lệnh | Đầu ra mới |
| ---: | --- | ---: | ---: | --- |
| 0 | Bắt đầu | Chưa có | Chưa có | — |
| 1 | `a = 4` | 4 | Chưa có | — |
| 2 | `b = 2` | 4 | 2 | — |
| 3 | `a = a + b` | 6 | 2 | — |
| 4 | `b = a - b` | 6 | 4 | — |
| 5 | `print(a, b)` | 6 | 4 | `6 4` |

**Đầu ra:**

~~~text
6 4
~~~

Ở bước 4, `b = a-b` dùng `a=6`, **không dùng a=4**. Mỗi bước đọc trạng thái **ngay trước bước đó**.

### 3.1. Cách dựng bảng nhanh nhưng không bỏ sót

1. Viết các cột cho **biến liên quan**; thêm `i`, `condition`, `output` nếu có vòng lặp hoặc in.
2. Ghi **trạng thái ban đầu**, kể cả “chưa định nghĩa”.
3. Tìm **lệnh kế tiếp thật sự chạy**; không tự chuyển sang dòng bên dưới nếu có rẽ nhánh, `return` hay ngoại lệ.
4. Đánh giá **vế phải** bằng giá trị hiện hành.
5. Cập nhật tên hoặc đối tượng **mà lệnh thực sự thay đổi**.
6. Ghi sự kiện **in ra, trả về, ném lỗi** ở bước xảy ra.
7. Dừng khi đã thoát khỏi chương trình/hàm hoặc khi xác định chương trình không kết thúc trong mô hình.

### 3.2. Trạng thái cuối và thứ tự in là hai bài toán riêng

~~~python
x = 1
print(x)
x += 2
print(x)
~~~

Trạng thái cuối `x=3`. Nhưng đầu ra là:

~~~text
1
3
~~~

Không phải chỉ có một dòng `3`. Dòng `print` tạo một **sự kiện tại thời điểm cụ thể**, không được tính lại sau khi `x` đổi.

### 3.3. Tránh dùng bảng quá lớn

Với vòng lặp 1 triệu lượt, không cần ghi 1 triệu dòng để hiểu thuật toán. Hãy:

- Ghi các lượt đầu để xác định mẫu.
- Tìm **bất biến**, **công thức cập nhật** hoặc **quy luật tổng quát**.
- Ghi lượt cuối và kiểm chứng điều kiện dừng.
- Chỉ mở rộng chi tiết khi có đường biên hoặc hành vi bất thường.

Bảng là công cụ chống nhầm lẫn; **suy luận quy luật** mới giúp mở rộng sang mọi đầu vào.

## 4. Đọc biểu thức: ưu tiên toán tử, kiểu và thứ tự đánh giá

Trước khi cập nhật biến, phải tính đúng vế phải. Không thể mặc định biểu thức được tính từ trái sang phải như một chuỗi không có cấu trúc.

### 4.1. Thứ tự ưu tiên phép toán cơ bản trong Python

~~~python
a = 2 + 3 * 4
b = (2 + 3) * 4
c = 17 // 5
d = 17 % 5
e = 17 / 5

print(a, b, c, d, e)
~~~

Đầu ra:

~~~text
14 20 3 2 3.4
~~~

- Phép nhân `*` được ưu tiên trước phép cộng `+` nếu không có dấu ngoặc.
- Dấu ngoặc thay đổi nhóm phép tính.
- `//` là chia lấy thương theo quy tắc **floor** trong Python.
- `%` trả phần dư theo quy tắc của ngôn ngữ.
- `/` là phép chia trả kết quả kiểu số thực trong ví dụ này.

Với số âm, `//` **không phải phép làm tròn về 0**:

~~~python
print(-7 // 3)  # -3
print(-7 % 3)   # 2
~~~

Vì `-7 = (-3)*3 + 2`. Đây là chi tiết ngôn ngữ rất dễ nhầm khi chuyển từ C hoặc Java, nơi phép chia số nguyên có thể dùng quy tắc khác.

### 4.2. Đánh giá thứ tự: tránh suy từ ký hiệu sang mọi ngôn ngữ

Ở Python, các biểu thức và đối số thường được đánh giá theo thứ tự được ngôn ngữ quy định. Trong C/C++, có những biểu thức chứa cập nhật xen kẽ có quy tắc *sequencing* khác; một số dạng còn dẫn tới hành vi không xác định.

**Không được lấy một kết quả “chạy thử thấy vậy” trong một ngôn ngữ để khẳng định cùng thứ tự cho ngôn ngữ khác.** Khi bài không ghi ngôn ngữ, cần hỏi hoặc xác định rõ mô hình trước khi dự đoán.

### 4.3. Boolean và so sánh

~~~python
x = 8
a = x >= 5      # True
b = x == 8      # True
c = x != 8      # False
d = 2 < x < 10  # True

print(a, b, c, d)
~~~

Đầu ra:

~~~text
True True False True
~~~

Trong Python, `2 < x < 10` là **so sánh chuỗi (chained comparison)**, tương đương về ý nghĩa quan hệ với `2 < x and x < 10`, nhưng Python có quy tắc đánh giá toán hạng giúp tránh đánh giá lại biểu thức giữa trong một so sánh chuỗi thông thường.

Phép gán `=` và phép so sánh `==` khác nhau. Không thể coi `if x = 5:` là câu lệnh Python hợp lệ.

### 4.4. Điều kiện ngắn mạch (short-circuit)

~~~python
x = 0
a = (x != 0) and (10 / x > 2)
b = (x == 0) or (10 / x > 2)

print(a, b)
~~~

Đầu ra:

~~~text
False True
~~~

Không có `ZeroDivisionError` ở đây, vì:

- Với `and`, nếu vế trái là falsy, Python **không đánh giá vế phải**.
- Với `or`, nếu vế trái là truthy, Python **không đánh giá vế phải**.

Cần nhớ rằng `and` và `or` trong Python trả về **một toán hạng**, không nhất thiết một `bool`:

~~~python
print(0 or 7)         # 7
print("" or "guest")   # guest
print([] and 10 / 0)  # []
~~~

Dòng cuối an toàn vì `[]` falsy và vế phải không được đánh giá.

### 4.5. Phân biệt kiểu trước khi dự đoán dấu cộng

~~~python
print(2 + 3)       # 5
print("2" + "3")   # 23
# print("2" + 3)   # TypeError
~~~

Giá trị `23` trong dòng thứ hai là một **chuỗi** được in ra, không phải phép cộng ra số 23. Khi đọc `print`, dấu nháy không tự xuất hiện trong đầu ra của một chuỗi đơn lẻ, trừ khi được yêu cầu qua `repr` hoặc một cách định dạng khác.

## 5. Phép gán: đọc giá trị cũ, rồi mới tạo trạng thái mới

Xét:

~~~python
count = 3
count = count + 1
count *= 2
print(count)
~~~

Bảng:

| Lệnh | `count` sau lệnh |
| --- | ---: |
| `count = 3` | 3 |
| `count = count + 1` | 4 |
| `count *= 2` | 8 |

Đầu ra:

~~~text
8
~~~

`count = count + 1` **không phải đẳng thức toán học**; là một thao tác **đánh giá vế phải rồi gán lại**.

### 5.1. Gán theo chuỗi và gán đồng thời

~~~python
x = y = 5
print(x, y)    # 5 5
~~~

Trong Python, hai tên được liên kết với giá trị/đối tượng đã đánh giá từ vế phải.

Quan trọng hơn:

~~~python
x, y = 2, 9
x, y = y, x
print(x, y)
~~~

Đầu ra:

~~~text
9 2
~~~

Ở phép gán giải nén (*unpacking*), vế phải được đánh giá trước khi các mục tiêu được gán theo quy tắc Python. Nếu mô phỏng nó như hai lệnh `x = y` rồi `y = x`, ta sẽ kết luận sai.

### 5.2. Gán lại tên không nhất thiết sửa đối tượng cũ

~~~python
a = [1, 2]
b = a
a = [3, 4]
print(b)
~~~

Kết quả:

~~~text
[1, 2]
~~~

Tên `a` trỏ tới một list mới, còn `b` giữ tham chiếu tới list cũ. Nếu thay câu `a = [3,4]` bằng `a[0] = 3`, kết quả sẽ khác. Phần sau sẽ theo dõi loại trạng thái có **nhiều tên cùng trỏ một đối tượng**.

### 5.3. Không giả định mọi biến đều được khởi tạo tự động

~~~python
def f(flag):
    if flag:
        value = 10
    return value
~~~

Lời gọi `f(False)` đi tới `return value` mà chưa gán tên cục bộ `value`, gây `UnboundLocalError`. Trong các ngôn ngữ khác, việc đọc biến chưa khởi tạo có thể được phát hiện khi biên dịch hoặc dẫn tới hành vi không được bảo đảm.

Khi lần vết, ghi **“chưa được định nghĩa”** khác với ghi **`None`**, số 0 hay chuỗi rỗng.

## 6. Nhánh if/elif/else: chỉ thực thi đường được chọn

~~~python
score = 75

if score >= 90:
    grade = "A"
elif score >= 70:
    grade = "B"
else:
    grade = "C"

print(grade)
~~~

Bảng điều kiện:

| Kiểm tra | Giá trị | Hành động |
| --- | --- | --- |
| `score >= 90` | False | Bỏ nhánh A, xét `elif` |
| `score >= 70` | True | Đặt `grade = "B"` |
| `else` | Không xét | Vì đã chọn nhánh trước |

Đầu ra:

~~~text
B
~~~

**Không** tiếp tục đánh giá `else` chỉ vì nó nằm dưới `elif`. Trong chuỗi `if/elif/else`, chỉ **một nhánh đầu tiên thỏa điều kiện** được thực thi.

### 6.1. Hai if độc lập khác một if/elif

~~~python
x = 8

if x > 5:
    print("A")

if x > 3:
    print("B")
~~~

Đầu ra:

~~~text
A
B
~~~

Vì đây là **hai lệnh if độc lập**, cả hai đều có thể thực thi. Nếu đổi `if` thứ hai thành `elif` cùng một chuỗi, nhánh thứ hai sẽ bị bỏ qua sau khi nhánh đầu đúng.

### 6.2. Tác dụng của thụt lề

~~~python
x = 1
if x == 2:
    print("A")
    print("B")
print("C")
~~~

Đầu ra chỉ có:

~~~text
C
~~~

Hai lệnh trong khối `if` bị bỏ qua, còn `print("C")` nằm **ngoài** khối. Trong Python, thụt lề là một phần của cú pháp, không chỉ trang trí.

### 6.3. Điều kiện có thể thay đổi trong khi chạy

~~~python
n = 5
if n > 3:
    n = n - 3
if n > 3:
    print("Lớn")
else:
    print("Không lớn")
~~~

Sau `if` đầu, `n=2`, nên điều kiện `n>3` ở `if` thứ hai là False. Đầu ra:

~~~text
Không lớn
~~~

Đừng đánh giá mọi điều kiện bằng **giá trị ban đầu**. Mỗi lần xét điều kiện phải dùng **trạng thái ở đúng thời điểm đó**.

## 7. Vòng for: đếm lần lặp và thời điểm cập nhật

Ví dụ:

~~~python
total = 0
for i in range(1, 5):
    total += i
    print(i, total)

print("Kết thúc:", total)
~~~

`range(1,5)` sinh `1,2,3,4`, **không có 5**. Bảng:

| Lượt | `i` | `total` trước | Cập nhật | `total` sau |
| ---: | ---: | ---: | --- | ---: |
| 1 | 1 | 0 | `0+1` | 1 |
| 2 | 2 | 1 | `1+2` | 3 |
| 3 | 3 | 3 | `3+3` | 6 |
| 4 | 4 | 6 | `6+4` | 10 |

Đầu ra:

~~~text
1 1
2 3
3 6
4 10
Kết thúc: 10
~~~

### 7.1. range(start, stop, step)

- `range(5)`: `0,1,2,3,4`.
- `range(2,7)`: `2,3,4,5,6`.
- `range(1,8,3)`: `1,4,7`.
- `range(5,0,-2)`: `5,3,1`.
- `range(3,3)`: rỗng; thân vòng **không chạy**.
- `range(4,1)`: rỗng nếu `step` mặc định là 1.

~~~python
for i in range(5, 0, -2):
    print(i, end=" ")
print("done")
~~~

Đầu ra:

~~~text
5 3 1 done
~~~

Lưu ý có dấu cách sau `1` vì `print(i, end=" ")` ghi một dấu cách sau mỗi số; `print("done")` ghi chữ `done` rồi xuống dòng.

### 7.2. Biến vòng lặp tồn tại sau for trong Python, nhưng không phải mọi ngôn ngữ

~~~python
for i in range(3):
    pass
print(i)  # 2
~~~

Trong Python, `i` vẫn được liên kết với 2 sau khi vòng lặp `for` kết thúc bình thường. Nếu vòng lặp **không có lượt nào** và `i` chưa tồn tại trong phạm vi, đọc `i` sau vòng lặp gây lỗi tên chưa định nghĩa.

Một ngôn ngữ có **block scope** có thể có hành vi khác. Vì vậy muốn lần vết chuẩn, hãy biết ngôn ngữ và phạm vi của tên.

### 7.3. Độ phức tạp là tổng số lượt, không phải số dòng

Nếu vòng `for` chạy `n` lượt và mỗi lượt làm một lượng công việc hằng số, thời gian là `O(n)`. Nếu bên trong có một thuật toán `O(n)` khác thì chi phí có thể là `O(n^2)`. Lần vết vài lượt đầu giúp nhìn cấu trúc, còn phân tích độ phức tạp đòi **đếm tổng số thao tác**.

## 8. Vòng while: điều kiện được kiểm tra lại với trạng thái mới

~~~python
x = 10
while x > 1:
    print(x)
    x //= 2

print("stop", x)
~~~

Bảng trạng thái:

| Lần kiểm tra | `x` trước điều kiện | `x > 1` | Hành động |
| ---: | ---: | --- | --- |
| 1 | 10 | True | In 10, `x=5` |
| 2 | 5 | True | In 5, `x=2` |
| 3 | 2 | True | In 2, `x=1` |
| 4 | 1 | False | Bỏ thân vòng, tiếp tục sau vòng |

Đầu ra:

~~~text
10
5
2
stop 1
~~~

### 8.1. Giá trị sau vòng và giá trị cuối được in có thể khác

Ví dụ trên in giá trị trước khi chia đôi. Nếu đảo thứ tự:

~~~python
x = 10
while x > 1:
    x //= 2
    print(x)
~~~

Đầu ra là:

~~~text
5
2
1
~~~

Đây là lỗi suy luận thường gặp: chỉ nhìn hai câu lệnh mà quên **thứ tự của chúng**.

### 8.2. Vòng lặp không có tiến triển

~~~python
x = 2
while x > 0:
    print(x)
~~~

Vì `x` không đổi, điều kiện luôn đúng; trong mô hình chạy tuần tự không có can thiệp, vòng lặp **không kết thúc** và tiếp tục in `2` vô hạn về mặt logic (trừ khi quá trình bị dừng bởi môi trường).

Nếu được hỏi “đầu ra cuối cùng là gì?”, câu trả lời đúng là **không có đầu ra hoàn chỉnh hữu hạn**; không nên tự giả định chương trình in một lần rồi thoát.

### 8.3. Bất biến và biến thiên: cách rút gọn trace dài

Với:

~~~python
n = 5
i = 0
total = 0
while i < n:
    i += 1
    total += i
print(total)
~~~

Một bất biến ở đầu vòng là:

\[
0\le i\le n,\qquad total=\frac{i(i+1)}{2}.
\]

Ban đầu đúng tại `i=0`; mỗi lượt tăng `i` và cộng chính `i` mới vào tổng, giữ bất biến. Khi thoát, `i=n=5`, do đó:

\[
total=\frac{5\cdot6}{2}=15.
\]

Đại lượng `n-i` là một **biến thiên không âm giảm 1** ở mỗi lượt, giúp chứng minh vòng lặp kết thúc. Đây là bước chuyển từ **lần vết đầu vào cụ thể** sang **chứng minh cho mọi n hợp lệ**.

## 9. break, continue và else của vòng lặp: đúng vị trí thoát

Hai lệnh này thay đổi luồng điều khiển **trong vòng lặp gần nhất**:

- `break`: thoát ngay khỏi vòng lặp hiện tại.
- `continue`: bỏ phần còn lại của thân vòng ở lượt hiện tại, chuyển tới lần kiểm tra/giá trị lặp kế tiếp.

### 9.1. Bài toán với continue và break

~~~python
values = [1, 2, 3, 4, 5]
total = 0

for value in values:
    if value % 2 == 0:
        continue
    if value > 3:
        break
    total += value
    print(value, total)

print("total =", total)
~~~

Bảng lần vết:

| `value` | Chẵn? | Lớn hơn 3? | Tác động | Tổng sau |
| ---: | --- | --- | --- | ---: |
| 1 | Không | Không | Cộng 1, in `1 1` | 1 |
| 2 | Có | Không xét | `continue` | 1 |
| 3 | Không | Không | Cộng 3, in `3 4` | 4 |
| 4 | Có | Không xét | `continue` | 4 |
| 5 | Không | Có | `break` | 4 |

Đầu ra:

~~~text
1 1
3 4
total = 4
~~~

Sai lầm dễ gặp là vẫn đánh giá `value > 3` sau khi đã gặp `continue`, hoặc cộng `value=5` trước khi thực hiện `break`.

### 9.2. for-else của Python

Trong Python, khối `else` gắn với `for`/`while` được chạy khi vòng lặp **kết thúc bình thường**, tức không bị thoát bởi `break`. Điều này khác `else` của một lệnh `if`.

~~~python
for x in [2, 4, 6]:
    if x % 2 == 1:
        print("Có số lẻ")
        break
else:
    print("Không có số lẻ")
~~~

Đầu ra:

~~~text
Không có số lẻ
~~~

Bởi không có `break`. Nhưng:

~~~python
for x in [2, 3, 4]:
    if x % 2 == 1:
        print("Có số lẻ")
        break
else:
    print("Không có số lẻ")
~~~

Đầu ra:

~~~text
Có số lẻ
~~~

Nếu vòng lặp rỗng, `else` vẫn chạy, vì không hề có `break`. Lệnh `continue` **không** chặn `else` nếu vòng sau cùng vẫn kết thúc bình thường.

### 9.3. break ở vòng lồng nhau chỉ thoát một mức

~~~python
for i in range(2):
    for j in range(3):
        if j == 1:
            break
        print(i, j)
~~~

Đầu ra:

~~~text
0 0
1 0
~~~

`break` chỉ thoát **vòng trong**, vòng ngoài tiếp tục lượt `i` tiếp theo. Nếu ngộ nhận rằng `break` thoát tất cả vòng, sẽ bỏ mất dòng `1 0`.

## 10. Vòng lặp lồng nhau: lập bảng hai chỉ số

~~~python
for i in range(2):
    for j in range(3):
        print(i, j)
~~~

Bảng:

| Lượt | `i` | `j` | Dòng in |
| ---: | ---: | ---: | --- |
| 1 | 0 | 0 | `0 0` |
| 2 | 0 | 1 | `0 1` |
| 3 | 0 | 2 | `0 2` |
| 4 | 1 | 0 | `1 0` |
| 5 | 1 | 1 | `1 1` |
| 6 | 1 | 2 | `1 2` |

Mỗi lượt của vòng ngoài **chạy lại toàn bộ vòng trong**. Có tổng `2×3=6` lần in.

### 10.1. Số lượt vòng trong có thể phụ thuộc vòng ngoài

~~~python
count = 0
for i in range(4):
    for j in range(i):
        count += 1
print(count)
~~~

Bảng theo `i`:

| `i` | Giá trị `j` | Số lần tăng |
| ---: | --- | ---: |
| 0 | Không có | 0 |
| 1 | 0 | 1 |
| 2 | 0, 1 | 2 |
| 3 | 0, 1, 2 | 3 |
| **Tổng** | — | **6** |

Đầu ra:

~~~text
6
~~~

Với `i` từ 0 đến `n−1`, tổng số lần:

\[
0+1+\cdots+(n-1)=\frac{n(n-1)}{2}.
\]

Độ phức tạp là `Θ(n^2)`, dù vòng trong không chạy `n` lượt ở **mọi** lần vòng ngoài.

### 10.2. Hai con trỏ có thể là O(n) dù có vòng while bên trong

~~~python
left = 0
for right in range(len(a)):
    while left < right and some_condition(a, left, right):
        left += 1
~~~

Không thể kết luận ngay `O(n^2)` chỉ vì có hai vòng lồng nhau. Nếu `left` chỉ tăng và không bao giờ giảm, tổng số lần `left += 1` trên **toàn chương trình** không vượt quá `n`; nếu kiểm tra điều kiện có chi phí O(1), tổng vẫn có thể O(n).

Để phân tích chính xác, phải theo dõi **số lần thay đổi trạng thái con trỏ**, không chỉ cấu trúc thụt lề.

## 11. Hàm: theo dõi tham số, frame, return và điểm quay lại

Xét:

~~~python
def add_bonus(score, bonus):
    updated = score + bonus
    return updated

x = 70
y = add_bonus(x, 5)
print(x, y)
~~~

Trong lúc định nghĩa hàm, Python tạo một đối tượng hàm và liên kết tên `add_bonus`; **thân hàm chưa được chạy**. Khi gọi `add_bonus(x,5)`:

1. Đánh giá các đối số, ở đây là `70` và `5`.
2. Tạo môi trường thực thi cho lời gọi, liên kết `score=70`, `bonus=5`.
3. Tính `updated=75`.
4. Gặp `return updated`, kết thúc lời gọi và trao giá trị 75 về biểu thức gọi.
5. Bên gọi gán `y=75` rồi thực hiện lệnh tiếp theo.

Bảng:

| Nơi thực thi | Hành động | Trạng thái liên quan |
| --- | --- | --- |
| Ngoài hàm | `x=70` | `x=70` |
| Ngoài hàm | Gọi `add_bonus(x,5)` | Chuẩn bị đối số 70, 5 |
| Trong hàm | Liên kết tham số | `score=70`, `bonus=5` |
| Trong hàm | `updated=score+bonus` | `updated=75` |
| Trong hàm | `return updated` | Trả 75 |
| Ngoài hàm | `y=75` | `x=70`, `y=75` |
| Ngoài hàm | `print(x,y)` | In `70 75` |

Đầu ra:

~~~text
70 75
~~~

### 11.1. return dừng lời gọi hiện tại

~~~python
def classify(x):
    if x < 0:
        return "negative"
    print("Đã qua kiểm tra âm")
    return "nonnegative"

print(classify(-2))
~~~

Đầu ra chỉ có:

~~~text
negative
~~~

Khi `x<0`, hàm trả về ngay, nên không thực hiện `print("Đã qua kiểm tra âm")`. Sau khi hàm trả, `print` **ở bên gọi** in chuỗi `negative`.

### 11.2. Một hàm có thể in và trả về đồng thời

~~~python
def f(x):
    print("inside", x)
    return x * 2

print("result", f(3))
~~~

Đầu ra:

~~~text
inside 3
result 6
~~~

Trước khi `print("result", f(3))` có đủ các đối số để in, Python cần **gọi `f(3)`**, khiến dòng `inside 3` được in. Sau đó `f` trả 6 và lệnh `print` bên ngoài in `result 6`.

Không nên sắp xếp dòng in theo **vị trí văn bản của chữ print** mà bỏ qua trình tự đánh giá các lời gọi.

### 11.3. Biến cục bộ và biến ngoài hàm

~~~python
x = 10

def compute():
    x = 2
    return x + 1

y = compute()
print(x, y)
~~~

Đầu ra:

~~~text
10 3
~~~

Tên `x` trong `compute` là **cục bộ**, không đổi liên kết tên `x` cấp module.

### 11.4. Hàm không có return tường minh

~~~python
def ping():
    print("ping")

value = ping()
print(value)
~~~

Đầu ra:

~~~text
ping
None
~~~

Trong Python, một lời gọi hàm kết thúc bình thường mà không gặp `return` có giá trị trả về `None`. Cần ghi điều này khi đoạn code gán kết quả lời gọi cho biến.

## 12. Alias và đối tượng có thể sửa: chỉ theo dõi tên là chưa đủ

Đây là một trong những nguồn sai lầm lớn nhất khi dự đoán code Python.

~~~python
a = [1, 2]
b = a
b.append(3)
print(a, b)
~~~

Đầu ra:

~~~text
[1, 2, 3] [1, 2, 3]
~~~

Bảng tên–đối tượng:

~~~text
Bước 1: a ------> L1: [1, 2]
Bước 2: b ------> L1: [1, 2]
        a ------> L1
Bước 3: b.append(3) sửa L1: [1, 2, 3]
Bước 4: cả a và b đều quan sát L1
~~~

**Lỗi dự đoán:** tự tạo một bản sao `[1,2]` cho `b` khi gặp `b=a`. Phép gán này **không sao chép list**.

### 12.1. Phân biệt gán lại tên và sửa list

~~~python
a = [1, 2]
b = a
a = a + [3]
print(a, b)
~~~

Đầu ra:

~~~text
[1, 2, 3] [1, 2]
~~~

Với list Python, `a + [3]` tạo **list mới**; sau đó tên `a` liên kết với list mới, `b` vẫn trỏ tới list cũ.

Nhưng:

~~~python
a = [1, 2]
b = a
a += [3]
print(a, b)
~~~

Đầu ra:

~~~text
[1, 2, 3] [1, 2, 3]
~~~

Với list, `+=` thường mở rộng chính đối tượng, nên `b` cũng thấy thay đổi. Vì vậy hai cách viết gần giống nhau không nhất thiết tương đương khi có alias.

### 12.2. Hàm sửa đối tượng phía gọi

~~~python
def increase_first(items):
    items[0] += 10

numbers = [5, 8]
increase_first(numbers)
print(numbers)
~~~

Đầu ra:

~~~text
[15, 8]
~~~

Tham số `items` liên kết tới list mà `numbers` trỏ đến; phép `items[0] += 10` thay giá trị phần tử ở list đó. Hàm không cần trả list mới thì sửa đổi vẫn được quan sát.

### 12.3. Gán lại tham số không thay liên kết bên gọi

~~~python
def replace(items):
    items = [99]
    return items

numbers = [5, 8]
new_numbers = replace(numbers)
print(numbers, new_numbers)
~~~

Đầu ra:

~~~text
[5, 8] [99]
~~~

`items=[99]` liên kết lại tên **cục bộ** trong hàm. Đối tượng `numbers` không bị sửa.

**Quy tắc lần vết:** vẽ cả **tên** và **đối tượng có identity riêng**, thay vì ghi list giống như giá trị sao chép ở mỗi biến.

## 13. Sao chép nông, slice và đối tượng lồng nhau

### 13.1. Sao chép lớp ngoài

~~~python
a = [[1], [2]]
b = a[:]
b.append([3])
b[0].append(9)
print(a)
print(b)
~~~

Đầu ra:

~~~text
[[1, 9], [2]]
[[1, 9], [2], [3]]
~~~

Phân tích:

1. `b=a[:]` tạo **list ngoài mới**, nhưng hai phần tử ban đầu là tham chiếu đến cùng các list con.
2. `b.append([3])` thêm list con mới **chỉ vào b**.
3. `b[0].append(9)` sửa list con thứ nhất được chia sẻ.
4. Cả `a[0]` và `b[0]` cùng thấy số 9.

Sơ đồ:

~~~text
a --> list ngoài A ----> L1: [1, 9]
                  +----> L2: [2]

b --> list ngoài B ----> L1: [1, 9]
                  +----> L2: [2]
                  +----> L3: [3]
~~~

### 13.2. Lát cắt không phải view trong Python list

~~~python
a = [10, 20, 30, 40]
b = a[1:3]
b[0] = 99
print(a, b)
~~~

Đầu ra:

~~~text
[10, 20, 30, 40] [99, 30]
~~~

`a[1:3]` tạo list mới gồm hai tham chiếu. Vì các phần tử là số nguyên bất biến, phép `b[0]=99` chỉ thay liên kết phần tử bên trong list mới, không đổi `a[1]`.

Tuy nhiên, một số thư viện mảng khác có kiểu **view** dùng chung vùng dữ liệu; không thể lấy ngữ nghĩa slicing của Python list để suy ra mọi thư viện.

### 13.3. Lỗi hàng dùng chung trong ma trận

~~~python
grid = [[0] * 3] * 2
grid[0][1] = 7
print(grid)
~~~

Đầu ra:

~~~text
[[0, 7, 0], [0, 7, 0]]
~~~

Vì `[[0]*3]*2` lặp lại **tham chiếu tới cùng list hàng**. Cách tạo hai hàng độc lập:

~~~python
grid = [[0] * 3 for _ in range(2)]
grid[0][1] = 7
print(grid)  # [[0, 7, 0], [0, 0, 0]]
~~~

### 13.4. Equality và identity

~~~python
a = [1]
b = [1]
c = a

print(a == b)
print(a is b)
print(a is c)
~~~

Đầu ra:

~~~text
True
False
True
~~~

`==` so sánh theo ngữ nghĩa bằng nhau của list; `is` kiểm tra **cùng đối tượng**. Không nên dùng `is` để suy ra hai số nguyên hoặc chuỗi có bằng nhau về giá trị hay không; một số runtime có thể tái sử dụng đối tượng trong những trường hợp đặc biệt.

## 14. Truyền đối số và scope: bên trong hàm có những tên nào?

Xét:

~~~python
rate = 2

def calculate(x):
    rate = 5
    return x * rate

print(calculate(3))
print(rate)
~~~

Đầu ra:

~~~text
15
2
~~~

`rate` trong hàm được gán cục bộ thành 5, không đổi `rate` cấp module.

### 14.1. global và nonlocal có tác dụng khác nhau

~~~python
total = 0

def add(x):
    global total
    total += x

add(3)
add(4)
print(total)  # 7
~~~

`global` khiến phép gán trong hàm cập nhật tên cấp module.

Với closure:

~~~python
def make_counter():
    count = 0

    def next_value():
        nonlocal count
        count += 1
        return count

    return next_value

f = make_counter()
g = make_counter()

print(f())
print(f())
print(g())
~~~

Đầu ra:

~~~text
1
2
1
~~~

Mỗi lời gọi `make_counter` tạo một phạm vi `count` riêng. `nonlocal` cập nhật liên kết của `count` ở phạm vi bao quanh lời gọi tương ứng.

### 14.2. UnboundLocalError khi đọc tên cục bộ trước gán

~~~python
x = 10

def f():
    print(x)
    x = 5

# f()  # UnboundLocalError
~~~

Vì có phép gán `x` trong thân hàm, Python coi `x` là tên cục bộ của hàm (trừ khai báo đặc biệt phù hợp). Lệnh `print(x)` đọc tên cục bộ trước khi nó được gán. Một người chỉ nhìn `x=10` bên ngoài dễ dự đoán sai rằng hàm sẽ in 10.

### 14.3. Giá trị mặc định được đánh giá khi định nghĩa hàm

~~~python
def append_item(x, saved=[]):
    saved.append(x)
    return saved

print(append_item(1))
print(append_item(2))
~~~

Đầu ra:

~~~text
[1]
[1, 2]
~~~

`saved=[]` tạo **một list mặc định** tại thời điểm định nghĩa hàm, được các lời gọi bỏ qua tham số này dùng lại. Nếu muốn một list mới mỗi lần gọi:

~~~python
def append_item(x, saved=None):
    if saved is None:
        saved = []
    saved.append(x)
    return saved
~~~

**Lần vết đúng** cần ghi cả trạng thái của đối tượng nằm trong **giá trị mặc định**, dù nó không xuất hiện như một biến toàn cục.

## 15. Đệ quy: mỗi lời gọi có một frame riêng

**Đệ quy (recursion)** là khi một hàm gọi chính nó hoặc qua một chuỗi hàm khác. Muốn dự đoán đầu ra, cần phân biệt:

1. **Pha đi xuống:** những lời gọi nào được tạo và với tham số nào?
2. **Điểm dừng:** lời gọi cơ sở không gọi sâu hơn.
3. **Pha quay lại:** các lệnh sau lời gọi đệ quy được tiếp tục theo **thứ tự ngược với lần gọi**.

### 15.1. Ví dụ trước và sau lời gọi

~~~python
def visit(n):
    if n == 0:
        print("base")
        return
    print("in", n)
    visit(n - 1)
    print("out", n)

visit(3)
~~~

Cây lời gọi tuyến tính:

~~~text
visit(3)
  in 3
  visit(2)
    in 2
    visit(1)
      in 1
      visit(0)
        base
      out 1
    out 2
  out 3
~~~

Đầu ra:

~~~text
in 3
in 2
in 1
base
out 1
out 2
out 3
~~~

**Sai lầm thường gặp:** in `out 3` ngay sau `in 3`, như thể lời gọi `visit(2)` được bỏ qua. Thực tế, mỗi frame **tạm dừng tại lời gọi con** rồi tiếp tục khi con trả về.

### 15.2. Lần vết giá trị trả về

~~~python
def factorial(n):
    if n <= 1:
        return 1
    return n * factorial(n - 1)

print(factorial(4))
~~~

Trình tự:

~~~text
factorial(4) cần 4 * factorial(3)
factorial(3) cần 3 * factorial(2)
factorial(2) cần 2 * factorial(1)
factorial(1) trả 1
factorial(2) trả 2 * 1 = 2
factorial(3) trả 3 * 2 = 6
factorial(4) trả 4 * 6 = 24
~~~

Đầu ra:

~~~text
24
~~~

Hàm này được dùng với `n≥0`; nếu yêu cầu factorial cho mọi số nguyên, cần xác định rõ hợp đồng. Với đầu vào rất lớn, Python có giới hạn độ sâu đệ quy trong những phiên bản/môi trường thường dùng, nên ví dụ không bảo đảm xử lý mọi `n` mà không có ngoại lệ.

### 15.3. Đệ quy có phân nhánh: đếm lời gọi, không chỉ đếm giá trị

~~~python
def f(n):
    if n <= 1:
        return n
    return f(n - 1) + f(n - 2)

print(f(4))
~~~

Cây gọi:

~~~text
f(4)
├─ f(3)
│  ├─ f(2)
│  │  ├─ f(1) = 1
│  │  └─ f(0) = 0
│  └─ f(1) = 1
└─ f(2)
   ├─ f(1) = 1
   └─ f(0) = 0
~~~

`f(4)=3`. Nhưng `f(2)` và `f(1)` xuất hiện nhiều lần. Nếu cần phân tích độ phức tạp, phải tính **tất cả lời gọi**, không chỉ số giá trị khác nhau của `n`.

### 15.4. Nhận biết lỗi thiếu điểm dừng

~~~python
def bad(n):
    return bad(n + 1)
~~~

Trong mô hình lời gọi đệ quy không giới hạn, hàm này không có trường hợp cơ sở và **không kết thúc**. Trên Python thực, thường gặp `RecursionError` khi vượt giới hạn đệ quy, chứ không phải chương trình tính được kết quả số.

Khi dự đoán, phân biệt **không có giá trị trả về bình thường** với **ngoại lệ do runtime áp đặt giới hạn**.

## 16. Ngoại lệ: luồng thực thi có thể bỏ qua nhiều lệnh

Trong Python, một lỗi như chia cho 0 có thể **ném ngoại lệ**. Nếu không có nơi xử lý phù hợp, luồng bình thường dừng và những câu lệnh sau điểm lỗi **không chạy**.

~~~python
print("A")
x = 10 // 0
print("B")
~~~

Nếu bỏ qua traceback cụ thể và chỉ xét `stdout` trước ngoại lệ:

~~~text
A
~~~

Chương trình gây `ZeroDivisionError` tại phép chia; `print("B")` không được thực thi. Nội dung traceback được gửi đến kênh lỗi và có thể phụ thuộc môi trường, nên không nên đoán nguyên văn traceback nếu câu hỏi chỉ yêu cầu dòng in của chương trình.

### 16.1. try/except/finally

~~~python
def demo():
    try:
        print("try")
        x = 10 / 0
        print("after")
    except ZeroDivisionError:
        print("except")
    finally:
        print("finally")
    print("end")

demo()
~~~

Đầu ra:

~~~text
try
except
finally
end
~~~

Trình tự:

1. Vào `try`, in `try`.
2. Gặp `ZeroDivisionError`, bỏ lệnh `print("after")`.
3. Chạy `except ZeroDivisionError`, in `except`.
4. Chạy `finally`, in `finally`.
5. Sau khi xử lý xong, chạy `print("end")`.

`finally` được thực hiện khi thoát khối `try` theo các đường thông thường mà Python hỗ trợ, kể cả khi có `return` hoặc ngoại lệ, nhưng không nên hứa nó luôn chạy nếu tiến trình bị giết cứng, máy mất điện hoặc runtime bị kết thúc đột ngột.

### 16.2. finally chạy trước khi lời gọi hoàn tất return

~~~python
def f():
    try:
        print("A")
        return 5
    finally:
        print("B")

print(f())
~~~

Đầu ra:

~~~text
A
B
5
~~~

Giá trị 5 đã được chuẩn bị để trả về, nhưng `finally` phải chạy trước khi lời gọi hoàn tất. Không nên dự đoán dòng 5 xuất hiện trước dòng B.

### 16.3. Không gộp ngoại lệ vào kết quả trả về

~~~python
def get_first(a):
    return a[0]

print(get_first([]))
~~~

Đoạn code gây `IndexError`, **không in `None`**, cũng không in `[]`. Khi đọc mã có thể phát sinh ngoại lệ, hãy ghi rõ **điểm thực thi cuối cùng đã đạt**, loại lỗi và các lệnh còn lại bị bỏ qua.

### 16.4. Đầu ra stdout và stderr khác nhau

`print` mặc định ghi vào stdout, còn traceback/diagnostics thường được gửi tới stderr. Nếu đề bài yêu cầu **“output chính xác trên terminal”**, môi trường có thể ghép hai luồng theo cách khác nhau. Một lời giải nghiêm túc nên nói rõ đang dự đoán **dòng do print tạo**, hay bao gồm cả thông báo lỗi runtime và thứ tự giữa các luồng.

## 17. List, dictionary, set và comprehension: đọc đúng giá trị được duyệt

### 17.1. Duyệt giá trị khác duyệt chỉ số

~~~python
a = [4, 7, 4]
for x in a:
    print(x, end=" ")
~~~

Ở đây `x` nhận **giá trị** 4, 7, 4, không phải chỉ số. Dữ liệu in là `4 7 4 ` với một dấu cách ở cuối, vì `end=" "`.

Ngược lại:

~~~python
for i in range(len(a)):
    print(i, a[i])
~~~

In ba dòng:

~~~text
0 4
1 7
2 4
~~~

### 17.2. Sửa phần tử và sửa độ dài là hai việc khác nhau

~~~python
a = [1, 2, 3]
for i in range(len(a)):
    a[i] *= 2
print(a)  # [2, 4, 6]
~~~

Vòng lặp chỉ thay giá trị ở các chỉ số cố định. Nhưng khi xóa phần tử **trong khi đang duyệt list**, các phần tử phía sau có thể dịch vị trí:

~~~python
a = [2, 4, 6]
for x in a:
    if x % 2 == 0:
        a.remove(x)
print(a)  # [4]
~~~

Lần vết: đọc 2, xóa 2 khiến list thành `[4,6]`; iterator tới vị trí tiếp theo là chỉ số 1, đọc 6, xóa 6, list thành `[4]`. Phần tử 4 bị **bỏ qua**. Để lọc dữ liệu, thường dễ suy luận hơn với list mới:

~~~python
a = [2, 4, 6]
a = [x for x in a if x % 2 != 0]
print(a)  # []
~~~

### 17.3. Dictionary dùng khóa, không dùng chỉ số số học theo vị trí

~~~python
scores = {"An": 7, "Binh": 9}
scores["An"] += 1
scores["Chi"] = 8

print(scores["An"], len(scores))
print(list(scores))
~~~

Đầu ra trong Python 3.7 trở lên:

~~~text
8 3
['An', 'Binh', 'Chi']
~~~

`dict` bảo đảm giữ thứ tự chèn ở các phiên bản này; cập nhật giá trị khóa `"An"` **không đổi vị trí chèn** của khóa đó. Đây là quy tắc riêng của Python, không phải ngữ nghĩa mặc định của mọi cấu trúc map trong mọi ngôn ngữ.

### 17.4. Set không bảo đảm thứ tự khi duyệt

~~~python
s = {3, 1, 3, 2}
print(len(s), 3 in s)  # 3 True
print(sorted(s))       # [1, 2, 3]
~~~

Set có ba giá trị phân biệt. Không nên dự đoán chính xác thứ tự được hiển thị bởi `print(s)`, vì set Python không có hợp đồng thứ tự chèn. `sorted(s)` mới tạo danh sách theo thứ tự tăng dần trong ví dụ này.

### 17.5. List comprehension là một dạng duyệt và tích lũy

~~~python
nums = [1, 2, 3, 4]
squares = [x * x for x in nums if x % 2 == 0]
print(squares)  # [4, 16]
~~~

Đọc từ trái sang phải theo cấu trúc: duyệt từng `x`; giữ `x` chẵn; tạo giá trị `x*x`; thêm vào list mới.

~~~python
pairs = [(i, j) for i in range(2) for j in range(2)]
print(pairs)
~~~

Đầu ra:

~~~text
[(0, 0), (0, 1), (1, 0), (1, 1)]
~~~

Đây là hai vòng lặp lồng nhau: `i` ở ngoài, `j` ở trong.

### 17.6. Generator là tính toán trì hoãn

~~~python
def emit(x):
    print("make", x)
    return x * 2

g = (emit(x) for x in [1, 2])
print("created")
print(next(g))
print(next(g))
~~~

Đầu ra:

~~~text
created
make 1
2
make 2
4
~~~

Tạo generator **không gọi ngay `emit` cho mọi phần tử**. `next(g)` kích hoạt đánh giá phần tử kế tiếp. Nếu thay generator bằng list comprehension, thời điểm in sẽ khác.

## 18. Truthiness, identity và số thực

### 18.1. Điều kiện không bắt buộc nhận đúng giá trị bool

~~~python
print(bool(""))       # False
print(bool("False"))  # True
print(bool([]))       # False
print(bool([0]))      # True
~~~

Các giá trị rỗng thường falsy; chuỗi `"False"` không rỗng nên truthy dù nội dung chữ là “False”.

~~~python
x = []
if x:
    print("A")
else:
    print("B")
~~~

Đầu ra:

~~~text
B
~~~

### 18.2. Equality khác identity

~~~python
a = [1, 2]
b = [1, 2]
c = a

print(a == b)  # True
print(a is b)  # False
print(a is c)  # True
~~~

`==` so sánh giá trị theo quy tắc của đối tượng; `is` kiểm tra **cùng đối tượng**. Dùng `is None` thích hợp để kiểm tra singleton `None`, nhưng không dùng `is` để so sánh giá trị số/chuỗi thông thường.

### 18.3. Số thực có sai số biểu diễn

~~~python
print(0.1 + 0.2 == 0.3)  # False
~~~

Trong Python float nhị phân thông thường, các số thập phân này không được biểu diễn chính xác tuyệt đối; kết quả cộng và giá trị float của 0.3 có thể khác nhau ở những bit thấp. Muốn dự đoán phép so sánh float, phải biết **kiểu số và ngữ nghĩa làm tròn**, không chỉ toán học trên số thực lý tưởng.

### 18.4. So sánh dãy theo thứ tự từ trái sang phải

~~~python
print([1, 2] < [1, 3])  # True
print((2, 5) > (2, 4))  # True
~~~

Khi các phần tử đầu bằng nhau, Python tiếp tục so sánh phần tử tương ứng kế tiếp. Với những kiểu phần tử không hỗ trợ so sánh thứ tự, phép `<` hoặc `>` có thể gây `TypeError`, không nên gán một kết quả Boolean tùy tiện.

## 19. print, input và yêu cầu dự đoán chuỗi chính xác

### 19.1. Khoảng trắng, separator và ký tự xuống dòng

~~~python
print("A", "B")
print("C", end="!")
print("D")
~~~

Đầu ra:

~~~text
A B
C!D
~~~

`print` mặc định phân tách các đối số bằng một dấu cách và kết thúc bằng xuống dòng. `end="!"` thay ký tự kết thúc nên dòng `"D"` xuất hiện ngay sau dấu chấm than.

~~~python
print(1, 2, 3, sep="-", end="END\n")
~~~

Đầu ra:

~~~text
1-2-3END
~~~

Nếu đề yêu cầu **chuỗi stdout chính xác**, cần đếm cả khoảng trắng và xuống dòng, không chỉ số hoặc từ nhìn thấy.

### 19.2. f-string dùng giá trị tại thời điểm nó được đánh giá

~~~python
x = 4
print(f"x={x}, double={x * 2}")
x = 10
~~~

Đầu ra:

~~~text
x=4, double=8
~~~

Lệnh `x=10` ở phía sau không tính lại chuỗi đã in.

### 19.3. input thường trả về chuỗi

Giả sử `input()` được cung cấp văn bản `"12"`:

~~~python
raw = input()
print(raw + "3")
~~~

Sẽ in `123`, vì nối hai chuỗi. Nếu thay bằng:

~~~python
raw = input()
number = int(raw)
print(number + 3)
~~~

sẽ in `15`. Nếu đầu vào là `"abc"`, `int(raw)` ném `ValueError`; không có số được in từ lệnh cuối.

Với `input("Enter: ")`, chương trình còn **ghi lời nhắc** vào stdout; việc terminal hiển thị lại (echo) chữ người dùng nhập là hành vi của môi trường, cần phân biệt với các ký tự chương trình tự in.

### 19.4. Print một list khác print nhiều đối số

~~~python
print(["A", "B"])
print("A", "B")
~~~

Đầu ra:

~~~text
['A', 'B']
A B
~~~

Dòng thứ nhất in biểu diễn list gồm dấu ngoặc và dấu nháy chuỗi; dòng thứ hai in hai đối số được ngăn cách bằng dấu cách.

## 20. Ngoại lệ làm thay đổi số lượt và đầu ra thực sự

~~~python
def parse_positive(text):
    n = int(text)
    if n <= 0:
        raise ValueError("Expected positive")
    return n

for text in ["2", "0", "5"]:
    print("reading", text)
    n = parse_positive(text)
    print("value", n)
~~~

Lần vết:

1. `text="2"`: in `reading 2`; đổi chuỗi thành số 2; in `value 2`.
2. `text="0"`: in `reading 0`; đổi thành 0; hàm ném `ValueError`.
3. Không có `except` để xử lý, nên các lệnh tiếp theo và phần tử `"5"` **không được thực hiện**.

Stdout trước ngoại lệ:

~~~text
reading 2
value 2
reading 0
~~~

Lệnh tạo ngoại lệ có thể sinh traceback trên stderr, nhưng dạng văn bản chính xác phụ thuộc runtime và môi trường.

Tương tự:

~~~python
a = [10, 20]
for i in range(3):
    print(a[i])
~~~

In 10 và 20 rồi gây `IndexError` ở `a[2]`. **Dự kiến ba lượt lặp** không đồng nghĩa **ba lần print thành công**.

Một ngoại lệ không tự hoàn tác những tác dụng phụ đã xảy ra như ghi log, sửa đối tượng hay lưu tệp. Giao dịch DB muốn rollback cần có phạm vi giao dịch và xử lý tương ứng.

## 21. Khi bài toán không đủ dữ liệu để dự đoán duy nhất

### 21.1. Ngẫu nhiên và đồng hồ

~~~python
import random
print(random.randint(1, 6))
~~~

Không có seed/trạng thái bộ sinh số ngẫu nhiên, chỉ biết kết quả nằm trong **1..6**. Không có lý do để chọn cụ thể số 4.

~~~python
from datetime import datetime
print(datetime.now())
~~~

Đầu ra phụ thuộc thời điểm chạy, múi giờ và môi trường. Không nên bịa một chuỗi ngày giờ.

### 21.2. Dữ liệu bên ngoài

Lệnh đọc file, cơ sở dữ liệu hoặc mạng phụ thuộc vào **trạng thái chưa được cung cấp**. Nếu đề không nêu nội dung file hoặc kết quả API, có thể đưa ra kết luận dạng điều kiện: “Nếu file chứa X thì in Y”, chứ không thể khẳng định một đáp án chắc chắn.

### 21.3. Set và container không có thứ tự duyệt xác định

Không dự đoán chính xác một thứ tự in cụ thể cho set Python chỉ dựa vào thứ tự viết literal; nếu cần thứ tự, dùng `sorted`.

### 21.4. Đồng thời có thể tạo nhiều lịch xen kẽ

~~~text
counter = 0

Task A: đọc counter; cộng 1; ghi counter
Task B: đọc counter; cộng 1; ghi counter
~~~

Nếu đọc–sửa–ghi không có bảo đảm nguyên tử và các bước được phép xen kẽ, có lịch dẫn tới `counter=1` và lịch dẫn tới `counter=2` trong mô hình tuần tự nhất quán đơn giản. Nhưng với ngôn ngữ khác, chẳng hạn C/C++ có data race không nguyên tử, hành vi có thể **không được định nghĩa**, không nên cố giới hạn kết quả vào {1,2}.

### 21.5. Lỗi cú pháp và hành vi không xác định

Một đoạn mã không biên dịch/không parse được **không thực thi đến các lệnh print**. Trong C, truy cập ngoài mảng có thể là **undefined behavior**, không có một kết quả được tiêu chuẩn bảo đảm.

Một câu trả lời đọc mã đúng có thể là **một giá trị**, **một tập kết quả có điều kiện**, **một ngoại lệ**, **không kết thúc**, hoặc **không xác định nếu thiếu giả định**.

## 22. Cùng ký hiệu nhưng quy tắc khác nhau giữa các ngôn ngữ

| Tình huống | Python 3 | C / JavaScript |
| --- | --- | --- |
| `7 / 2` | `3.5` | C với hai `int` cho 3; JavaScript với Number cho 3.5 |
| Chia lấy phần nguyên | `7 // 2` cho 3 | C không dùng `//` cho phép chia; đó là bắt đầu comment |
| `a[-1]` | List Python lấy phần tử cuối nếu có | Trong C không có ý nghĩa tự động là phần tử cuối |
| `"2" + 3` | `TypeError` | JavaScript nối chuỗi thành `"23"` |
| Kiểu Boolean trong điều kiện | Truthiness của Python | Quy tắc ép kiểu và kiểu dữ liệu khác nhau |
| Truy cập ngoài mảng | Python list ném `IndexError` | Trong C có thể là undefined behavior |
| So sánh bằng nhau | `==` theo ngữ nghĩa Python | JavaScript có `==` và `===` với quy tắc khác nhau |
| Thứ tự đánh giá | Theo quy tắc Python | C/C++ có những quy tắc sequencing riêng |

Ví dụ C:

~~~c
#include <stdio.h>
int main(void) {
    int a = 7, b = 2;
    printf("%d\n", a / b);  /* 3 */
    return 0;
}
~~~

Ví dụ JavaScript:

~~~javascript
let x = "2";
let y = 3;
console.log(x + y); // in chuỗi "23"
~~~

**Không áp dụng nguyên xi một bảng ưu tiên toán tử hoặc quy tắc kiểu cho nhiều ngôn ngữ.** Cần đọc đúng tài liệu ngữ nghĩa của ngôn ngữ đang xét.

## 23. Ca thực tế: lần vết tiến độ của một học viên

Giả sử một dịch vụ quản lý tiến độ dùng dictionary trong bộ nhớ:

~~~python
student = {
    "completed": 2,
    "required": 4,
    "logs": []
}

def finish_lesson(record, lesson_id):
    record["completed"] += 1
    record["logs"].append(lesson_id)
    return record["completed"] >= record["required"]

print(finish_lesson(student, "CS-03"))
print(finish_lesson(student, "CS-04"))
print(student["completed"])
print(student["logs"])
~~~

Trạng thái ban đầu: `completed=2`, `required=4`, `logs=[]`.

| Lời gọi | Completed trước | Completed sau | Logs sau | Return |
| --- | ---: | ---: | --- | --- |
| `finish_lesson(student,"CS-03")` | 2 | 3 | `["CS-03"]` | False |
| `finish_lesson(student,"CS-04")` | 3 | 4 | `["CS-03","CS-04"]` | True |

Đầu ra:

~~~text
False
True
4
['CS-03', 'CS-04']
~~~

**Vì sao dict ngoài hàm thay đổi?** Tên `record` trong hàm và `student` ngoài hàm cùng tham chiếu một dictionary. Các câu lệnh cập nhật **nội dung đối tượng**, không phải chỉ gán lại tham số cục bộ.

**Giới hạn của ví dụ:** Nó không kiểm tra yêu cầu hoàn thành trùng, xác thực quyền, giao dịch DB, lỗi mạng hay xử lý đồng thời. Lần vết chứng minh được **đoạn code thực thi như thế nào với trạng thái đã nêu**, không tự bảo đảm quy tắc nghiệp vụ toàn hệ thống.

## 24. Quy trình 10 bước dự đoán kết quả trước khi thực thi

Lần vết một đoạn code chưa biết kết quả sẽ dễ dàng hơn nếu thực hiện theo quy trình thống nhất.

### Bước 1. Xác định chính xác câu hỏi

Đề hỏi **giá trị một biến**, **những dòng được in**, **return**, **ngoại lệ**, **số lần lặp** hay **tính đúng cho mọi đầu vào**? Đây là các yêu cầu khác nhau; không thể dùng một đáp án duy nhất cho tất cả.

### Bước 2. Khóa ngôn ngữ và dữ liệu đầu vào

Ghi cụ thể Python 3 hay C/JavaScript, các tham số, nội dung list/dict/file, trạng thái ban đầu, thứ tự có được bảo đảm không và giả định về đồng thời. Nếu thiếu dữ liệu, viết **điều kiện phụ thuộc**, không tự bịa.

### Bước 3. Xác định những ranh giới điều khiển

Đánh dấu các lệnh `if`, `for`, `while`, `break`, `continue`, `return`, `raise`, `try`, và điểm gọi hàm. Định nghĩa một hàm **không phải** là chạy thân hàm.

### Bước 4. Lập bảng trạng thái ban đầu

| Tên/thực thể | Trạng thái trước | Ghi chú |
| --- | --- | --- |
| `n` | 4 | Số nguyên |
| `values` | `[2,3,5]` | Đối tượng list mutable |
| `i` | Chưa có | Sẽ được tạo bởi vòng lặp |
| `total` | 0 | Biến tích lũy |
| `stdout` | Rỗng | Chưa có lệnh in |

Nếu có alias, vẽ đối tượng `L1`, `L2` và các mũi tên từ tên tới đối tượng.

### Bước 5. Lần từng câu lệnh thật sự chạy

Với mỗi bước: xác định lệnh tiếp theo; đánh giá biểu thức; xét nhánh; cập nhật tên/đối tượng; ghi sự kiện in, trả về hoặc lỗi. Không nhảy tới dòng sau nếu `return` đã kết thúc hàm hoặc ngoại lệ chưa được xử lý.

### Bước 6. Ghi đủ các lượt và điều kiện dừng

Với vòng lặp, dùng các cột:

~~~text
Lượt | i | Điều kiện | Giá trị trước | Thao tác | Giá trị sau | Output
~~~

Đừng quên **lần kiểm tra cuối có điều kiện False**; không nên tự thêm một lượt chỉ vì dấu `<=` bị đọc nhầm thành `<`.

### Bước 7. Dùng stack cho lời gọi hàm

~~~text
Hàm ngoài: x=5
   |
   +--> f(x=5): local=...
           |
           +--> g(...): trả ...
           |
           +--> f tiếp tục và return ...
   |
   +--> Hàm ngoài tiếp tục
~~~

Đặc biệt với đệ quy, chia rõ **pha đi xuống** và **pha quay lại**.

### Bước 8. Theo dõi đối tượng mutable riêng với tên

~~~text
a ---> L1: [1,2]
b ---/
c ---> L2: [1,2]
~~~

`a==c` có thể True, nhưng `a is c` False. Sửa L1 ảnh hưởng `a` và `b`, không ảnh hưởng L2.

### Bước 9. Kết luận loại kết thúc

Chương trình **kết thúc bình thường**, **trả kết quả**, **ném ngoại lệ**, **không kết thúc**, hay **phụ thuộc môi trường**? Nếu in một phần rồi lỗi, phải ghi **đầu ra trước lỗi**, không lắp thêm những dòng chưa từng chạy.

### Bước 10. Kiểm tra lại bằng một lập luận độc lập

Đối chiếu:

- Công thức tổng, tích hoặc số lần lặp.
- Bất biến, biến thiên và điều kiện kết thúc.
- Miền chỉ số hợp lệ khi truy cập mảng.
- Kiểu, truthiness và thứ tự đánh giá.
- Kích thước và alias của danh sách sau mutation.
- Đường đi của ngoại lệ và return.
- Giả định về thứ tự, thời gian và dữ liệu bên ngoài.

**Đọc mã giỏi không chỉ là ra đúng số cuối; phải giải thích được vì sao những bước khác không thể xảy ra.**

## 25. Dùng test và debugger sau khi đã có dự đoán

### 25.1. Test để so sánh dự đoán và quan sát

~~~python
def accumulate(n: int) -> int:
    total = 0
    for i in range(n):
        total += i
    return total
~~~

Trước khi chạy, dự đoán:

- `accumulate(0)=0`.
- `accumulate(1)=0`.
- `accumulate(4)=0+1+2+3=6`.
- Với `n≥0`, `accumulate(n)=n(n-1)/2`.

Các test minh họa:

~~~python
assert accumulate(0) == 0
assert accumulate(1) == 0
assert accumulate(4) == 6
~~~

Một vài test thành công chỉ xác nhận **các trường hợp đã thử**; công thức tổng hoặc một chứng minh bất biến mới giúp phát biểu tổng quát theo giả định.

### 25.2. Debugger để so sánh từng bước

Debugger thường cho phép:

- **Breakpoint:** dừng trước một dòng.
- **Step into:** đi vào lời gọi hàm.
- **Step over:** chạy qua lời gọi như một bước ở cấp bên gọi.
- **Watch:** xem giá trị biểu thức/biến theo thời điểm.
- **Call stack:** quan sát frame nào đang thực hiện.
- **Object inspection:** xem nội dung list/dict và quan hệ tham chiếu.

Hãy viết **bảng dự đoán trước**, rồi đối chiếu với debugger. Bước đầu tiên mà trạng thái thực khác dự đoán thường tiết lộ ngữ nghĩa đã hiểu sai.

### 25.3. Oracle độc lập và kiểm thử thuộc tính

Khi kiểm thử tìm kiếm nhị phân, có thể dùng một vòng duyệt tuyến tính làm **oracle** trên đầu vào nhỏ, tránh lặp lại cùng lỗi trong thuật toán cần kiểm tra.

Các thuộc tính hữu ích: sắp xếp phải giữ đa tập các phần tử; tổng nối hai mảng bằng tổng từng mảng; hàm thuần không sửa đầu vào; chỉ số truy cập phải nằm trong miền hợp lệ. Property-based testing có thể sinh nhiều đầu vào và thu nhỏ phản ví dụ.

### 25.4. Lần vết, kiểm thử, phân tích tĩnh và chứng minh không tương đương

- **Lần vết** giải thích một đường thực thi cụ thể hoặc phát hiện một quy luật cần chứng minh.
- **Kiểm thử** quan sát hành vi trên những trường hợp đã chạy.
- **Phân tích tĩnh** có thể cảnh báo lỗi kiểu, đọc biến chưa gán, đường truy cập không an toàn theo mô hình.
- **Chứng minh hình thức** có thể xác lập tính chất cho toàn bộ miền đầu vào trong mô hình và giả định đã nêu.

Không biến một lần chạy đúng thành tuyên bố mọi đầu vào đều đúng; cũng không suy rằng static analyzer không cảnh báo nghĩa là mọi yêu cầu nghiệp vụ đều được chứng minh.

## 26. Bảng ngộ nhận thường khiến lần vết sai

| Ngộ nhận | Ví dụ | Cách sửa |
| --- | --- | --- |
| Dùng giá trị cuối cho câu lệnh trước | `y=x; x=9` rồi tưởng y=9 | Ghi trạng thái sau từng câu lệnh |
| Nhầm `return` với `print` | Hàm trả 5 nhưng không in | Theo dõi return và stdout riêng |
| Thấy `print` trong `def` là nghĩ đã in | Hàm chưa được gọi | Vẽ đường gọi hàm |
| Bỏ qua kiểu dữ liệu | `"2"+"3"` bị coi là 5 | Ghi kiểu của biểu thức |
| Quên short-circuit | Đánh giá cả vế chia cho 0 đã bị bỏ | Xét toán hạng theo thứ tự |
| Nhầm `range` chứa stop | `range(3)` được xem có 3 | Viết ra dãy chỉ số |
| Quên điều kiện dừng cuối | Vòng lặp được thêm một lượt giả | Ghi cả điều kiện False |
| Nhầm `continue` và `break` | `continue` bị coi thoát hẳn | Vẽ luồng điều khiển |
| Quên `for-else` trong Python | Tưởng else chỉ chạy nếu vòng rỗng | Kiểm tra có `break` hay không |
| Quên pha quay lại đệ quy | In `out` ngay sau `in` | Vẽ stack |
| Coi `b=a` là sao chép list | Sửa b nhưng nghĩ a giữ nguyên | Theo dõi alias |
| Coi `a[:]` là deep copy | Sửa list con mà nghĩ a không đổi | Phân biệt list ngoài và list con |
| Bỏ qua ngoại lệ | Cho rằng sau `1/0` vẫn in | Ghi điểm lỗi |
| Đoán thứ tự set | Chọn thứ tự như literal | Không kết luận khi không được bảo đảm |
| Tự đoán input | Không có input nhưng giả định `n=5` | Nêu rõ dữ liệu còn thiếu |
| Suy quy tắc Python sang C | `a[-1]` là cuối mảng C | Khóa ngôn ngữ |
| Nhìn vòng lồng nhau luôn suy `O(n^2)` | Hai con trỏ tổng cộng chỉ tăng O(n) | Đếm số cập nhật |
| Quên mutation khi hàm trả về | `dict` đã bị sửa qua tham số | Ghi trạng thái đối tượng |
| Coi test thành công là chứng minh | Một đầu vào cho kết quả đúng | Phân biệt thực nghiệm với tổng quát |

**Mẹo khi bí:** thay vì cố đoán kết quả cuối ngay, hãy hỏi “Lệnh nào sẽ chạy tiếp?”, “Nó đọc trạng thái nào?”, “Nó sửa tên hay đối tượng nào?”, “Điều kiện nào chặn đường sau?”.

## 27. Bài tập lần vết có lời giải

Đối với mỗi bài, hãy thử tự điền **bảng trạng thái** và dự đoán kết quả **trước khi đọc đáp án**. Các ví dụ dùng Python 3, trừ khi ghi rõ cách khác.

### Bài 1. Giá trị được tính vào thời điểm nào?

**Đề:**

~~~python
x = 3
y = x * 2
x = x + 4
print(x, y)
~~~

**Lời giải:** `y=6` được tính khi `x=3`; sau đó `x=7`. Kết quả:

~~~text
7 6
~~~

### Bài 2. Gán đồng thời

**Đề:**

~~~python
a, b = 2, 5
a, b = b, a + b
print(a, b)
~~~

**Lời giải:** Vế phải được đánh giá bằng **trạng thái cũ** `a=2,b=5`, tạo cặp `(5,7)` rồi mới gán cho `a,b`. In:

~~~text
5 7
~~~

Nếu tự chuyển thành `a=b; b=a+b`, kết quả sẽ khác và không còn mô tả đúng chương trình.

### Bài 3. Điều kiện được xét lại sau cập nhật

**Đề:**

~~~python
n = 7
if n > 5:
    n -= 5
if n > 5:
    print("A")
else:
    print("B")
~~~

**Lời giải:** Sau nhánh đầu `n=2`, điều kiện sau False, in:

~~~text
B
~~~

### Bài 4. Short-circuit tránh lỗi

**Đề:**

~~~python
x = 0
result = x != 0 and 10 / x > 2
print(result)
~~~

**Lời giải:** Vế trái False nên vế phải không được đánh giá; không có phép chia cho 0. In:

~~~text
False
~~~

### Bài 5. range với bước âm

**Đề:**

~~~python
for i in range(6, 0, -2):
    print(i, end="-")
~~~

**Lời giải:** `range` sinh 6,4,2; dừng trước 0. Các lần print tạo đúng các ký tự `6-4-2-`, **không tự thêm xuống dòng** vì `end="-"`.

### Bài 6. while và thứ tự cập nhật

**Đề:**

~~~python
x = 9
while x > 2:
    x //= 2
    print(x)
~~~

**Lời giải:** Lượt 1: từ 9 thành 4 rồi in 4; lượt 2: từ 4 thành 2 rồi in 2; điều kiện `2>2` False. In:

~~~text
4
2
~~~

### Bài 7. continue và break

**Đề:**

~~~python
total = 0
for i in range(1, 7):
    if i == 2:
        continue
    if i == 5:
        break
    total += i
print(total)
~~~

**Lời giải:** Cộng các số 1,3,4; bỏ 2 bởi `continue`; khi gặp 5 thì `break`, không xét 6. Tổng `1+3+4=8`:

~~~text
8
~~~

### Bài 8. for-else

**Đề:**

~~~python
for i in range(3):
    if i == 5:
        break
else:
    print("complete")
~~~

**Lời giải:** Các `i` là 0,1,2; không có `break`; khối `else` gắn với vòng `for` chạy:

~~~text
complete
~~~

### Bài 9. Lời gọi hàm có print và return

**Đề:**

~~~python
def f(x):
    print("inside", x)
    return x + 1

print("outside", f(4))
~~~

**Lời giải:** Đánh giá đối số `f(4)` trước khi `print` ngoài in. Trong hàm in `inside 4`, trả 5; sau đó in `outside 5`:

~~~text
inside 4
outside 5
~~~

### Bài 10. Hàm không có return

**Đề:**

~~~python
def show(x):
    print(x + 1)

y = show(2)
print(y)
~~~

**Lời giải:** `show` in 3 nhưng không return tường minh nên trả `None`. Đầu ra:

~~~text
3
None
~~~

### Bài 11. Gán lại tham số

**Đề:**

~~~python
def replace(a):
    a = [9]
    return a

values = [1, 2]
new_values = replace(values)
print(values, new_values)
~~~

**Lời giải:** `a=[9]` chỉ liên kết lại tên tham số cục bộ, không sửa list gốc. In:

~~~text
[1, 2] [9]
~~~

### Bài 12. Sửa đối tượng qua alias

**Đề:**

~~~python
a = [2, 4]
b = a
b[0] = 7
print(a, b)
~~~

**Lời giải:** Cả hai tên trỏ tới cùng list, phần tử đầu bị đổi thành 7:

~~~text
[7, 4] [7, 4]
~~~

### Bài 13. Sao chép nông list lồng nhau

**Đề:**

~~~python
a = [[1], [2]]
b = a[:]
b[0].append(3)
b.append([4])
print(a)
print(b)
~~~

**Lời giải:** List ngoài độc lập, nhưng list con đầu tiên được chia sẻ. In:

~~~text
[[1, 3], [2]]
[[1, 3], [2], [4]]
~~~

### Bài 14. List nhân bản hàng

**Đề:**

~~~python
grid = [[0] * 2] * 3
grid[1][0] = 5
print(grid)
~~~

**Lời giải:** Cả ba vị trí ngoài cùng tham chiếu cùng một list hàng. In:

~~~text
[[5, 0], [5, 0], [5, 0]]
~~~

### Bài 15. Hàm với tên cục bộ

**Đề:**

~~~python
x = 10
def f():
    x = 3
    return x * 2
print(f(), x)
~~~

**Lời giải:** `x` trong hàm là tên cục bộ, trả 6; `x` ngoài vẫn 10. In:

~~~text
6 10
~~~

### Bài 16. Đệ quy: in lúc vào và lúc ra

**Đề:**

~~~python
def walk(n):
    if n == 0:
        return
    print("enter", n)
    walk(n - 1)
    print("exit", n)

walk(2)
~~~

**Lời giải:** Pha đi xuống in `enter 2`, `enter 1`; sau khi `walk(0)` trả, pha đi lên in `exit 1` rồi `exit 2`:

~~~text
enter 2
enter 1
exit 1
exit 2
~~~

### Bài 17. Ngoại lệ và finally

**Đề:**

~~~python
def f():
    try:
        print("A")
        return 8
    finally:
        print("B")

print(f())
~~~

**Lời giải:** `finally` chạy trước khi return hoàn tất. Đầu ra:

~~~text
A
B
8
~~~

### Bài 18. Lỗi giữa vòng lặp

**Đề:**

~~~python
a = [10, 20]
for i in range(3):
    print(a[i])
print("done")
~~~

**Lời giải:** In 10, rồi 20. Khi `i=2`, `a[2]` gây `IndexError`. Không in `done`. Dòng traceback không được đưa vào bảng stdout do `print` tạo.

### Bài 19. Slicing tạo list mới

**Đề:**

~~~python
a = [10, 20, 30]
b = a[:2]
b[0] = 99
print(a, b)
~~~

**Lời giải:** `b` là list ngoài mới chứa hai số nguyên; gán `b[0]` không sửa `a[0]`. In:

~~~text
[10, 20, 30] [99, 20]
~~~

### Bài 20. Dictionary và số phần tử

**Đề:**

~~~python
d = {"a": 1, "b": 2}
d["a"] = 4
d["c"] = 5
print(len(d), d["a"] + d["c"])
~~~

**Lời giải:** Cập nhật khóa `a` không tạo khóa mới; thêm `c` làm dict có 3 khóa. Tổng `4+5=9`. In:

~~~text
3 9
~~~

### Bài 21. Generator trì hoãn

**Đề:**

~~~python
def make(x):
    print("eval", x)
    return x + 1

g = (make(x) for x in [1, 2])
print("ready")
print(next(g))
~~~

**Lời giải:** Tạo `g` không gọi `make`; `next(g)` mới gọi `make(1)`. In:

~~~text
ready
eval 1
2
~~~

Không có `eval 2` vì phần tử thứ hai chưa được yêu cầu.

### Bài 22. Hai vòng lặp tam giác

**Đề:**

~~~python
count = 0
for i in range(5):
    for j in range(i):
        count += 1
print(count)
~~~

**Lời giải:** Số lượt vòng trong theo `i` từ 0 đến 4 là 0,1,2,3,4. Tổng:

\[
0+1+2+3+4=10.
\]

In:

~~~text
10
~~~

Với `n` tổng quát, số lượt là `n(n-1)/2` nên thời gian tăng theo `Θ(n^2)` nếu mỗi lượt xử lý O(1).

### Bài 23. Mutable default

**Đề:**

~~~python
def store(x, history=[]):
    history.append(x)
    return len(history)

print(store("A"))
print(store("B"))
~~~

**Lời giải:** Hai lần gọi bỏ qua `history` chia sẻ một list mặc định. Độ dài lần lượt 1 và 2:

~~~text
1
2
~~~

### Bài 24. Truthiness của chuỗi

**Đề:**

~~~python
flag = "False"
if flag:
    print("enabled")
else:
    print("disabled")
~~~

**Lời giải:** Chuỗi `"False"` **không rỗng**, nên truthy. In:

~~~text
enabled
~~~

Nếu muốn diễn giải chuỗi từ cấu hình thành Boolean, cần quy tắc parse riêng.

### Bài 25. Input chưa xác định

**Đề:**

~~~python
n = int(input())
print(n * 2)
~~~

Có thể dự đoán đúng một dòng đầu ra cụ thể không?

**Lời giải:** **Không**, vì thiếu nội dung đầu vào. Nếu người dùng nhập `"3"`, chương trình in `6`; nếu nhập `"10"` thì in `20`; nếu nhập `"abc"` thì ném `ValueError` và không có dòng số từ `print` cuối.

### Bài 26. Trạng thái hệ thống và tên biến

**Đề:**

~~~python
record = {"completed": 0}

def mark_done(x):
    x["completed"] += 1
    return x["completed"] > 0

status = mark_done(record)
print(status, record["completed"])
~~~

**Lời giải:** Tham số `x` cùng trỏ tới dict của `record`. Cập nhật trường từ 0 thành 1; phép so sánh `1>0` là True. In:

~~~text
True 1
~~~

Nhưng ví dụ chỉ thay đổi dictionary trong bộ nhớ; chưa có thao tác ghi cơ sở dữ liệu.

## 28. Checklist 15 điểm trước khi nộp đáp án dự đoán

1. **Ngôn ngữ và phiên bản** đã rõ chưa?
2. **Đầu vào và trạng thái ban đầu** có đầy đủ không?
3. **Đang hỏi stdout, return, trạng thái cuối hay lỗi**?
4. Các lệnh `def` đã được phân biệt với **lời gọi hàm** chưa?
5. **Kiểu của từng toán hạng** quan trọng đã được xác định chưa?
6. **Thứ tự ưu tiên và short-circuit** có được xét đúng không?
7. Vế phải của phép gán đã được đọc từ **trạng thái trước** chưa?
8. Với `if/elif/else`, có chỉ thực hiện nhánh hợp lệ không?
9. Với vòng lặp, đã ghi đúng dãy `range` và **điều kiện dừng** chưa?
10. Với `break`/`continue`, có bỏ đúng những lệnh phía sau không?
11. Với hàm/đệ quy, đã theo dõi **frame, return và pha quay lại** chưa?
12. Với list/dict, đã xét **alias, mutation, shallow copy** chưa?
13. Với lỗi runtime, đã dừng đúng điểm và ghi **đầu ra trước lỗi** chưa?
14. Với set/random/DB/mạng/đồng thời, có tránh **bịa kết quả duy nhất** không?
15. Sau khi suy luận, đã **kiểm tra lại bằng bảng, bất biến hoặc ví dụ nhỏ** chưa?

## 29. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa trong bài |
| --- | --- |
| **Execution trace** | Chuỗi các bước hoặc trạng thái quan sát được khi mô phỏng thực thi |
| **Trace table** | Bảng ghi biến, điều kiện, thao tác và đầu ra theo từng bước |
| **Program counter** | Vị trí điều khiển/lệnh kế tiếp trong mô hình thực thi |
| **State** | Thông tin cần thiết để mô tả trạng thái chương trình theo mô hình |
| **Expression** | Cú pháp được đánh giá để cho kết quả và có thể có tác dụng phụ |
| **Assignment** | Phép cập nhật liên kết tên hoặc vùng lưu trữ |
| **Return value** | Giá trị trả về từ lời gọi hàm |
| **stdout** | Luồng đầu ra tiêu chuẩn, nơi `print` thường ghi |
| **stderr** | Luồng lỗi tiêu chuẩn, nơi traceback thường được ghi |
| **Control flow** | Thứ tự/đường đi các lệnh thực sự được thực thi |
| **Short-circuit** | Bỏ đánh giá toán hạng không cần thiết theo quy tắc logic |
| **Scope** | Phạm vi tra cứu/liên kết của một tên |
| **Call frame** | Ngữ cảnh thực thi của một lời gọi hàm |
| **Recursion** | Hàm gọi lại chính nó, trực tiếp hoặc gián tiếp |
| **Aliasing** | Nhiều tên/đường dẫn cùng trỏ một đối tượng/vùng lưu trữ |
| **Mutation** | Sửa nội dung một đối tượng/trạng thái có thể thay đổi |
| **Rebinding** | Liên kết lại tên với giá trị/đối tượng khác |
| **Shallow copy** | Sao chép cấu trúc ngoài, thường chia sẻ đối tượng con |
| **Invariant** | Mệnh đề được giữ đúng tại những điểm xác định trong thuật toán |
| **Exception** | Sự kiện làm chuyển luồng thực thi sang xử lý lỗi hoặc kết thúc bất thường |
| **Determinism** | Với trạng thái/đầu vào cố định theo mô hình, kết quả được quy định duy nhất |
| **Undefined behavior** | Ngôn ngữ không bảo đảm hành vi cho trường hợp vi phạm quy tắc cụ thể |
| **Test oracle** | Tiêu chuẩn/kết quả mong đợi để đánh giá một ca kiểm thử |

## 30. Tổng kết: mô phỏng chính xác trước khi dùng máy

**Đọc mã và lần vết thực hiện** là khả năng đặt mình vào vị trí bộ thông dịch/trình thực thi để trả lời: *dòng nào chạy tiếp, giá trị nào được đọc, tên hay đối tượng nào thay đổi, và điều gì được quan sát tại thời điểm đó?*

Ba thói quen nền tảng:

- **Theo dõi thời gian:** vế phải được tính từ trạng thái hiện tại; dòng in đã xảy ra không tự thay đổi khi biến về sau nhận giá trị mới.
- **Theo dõi cấu trúc:** luồng điều khiển có nhánh, vòng lặp, frame hàm, đệ quy, ngoại lệ; đối tượng có thể được chia sẻ qua nhiều tên.
- **Theo dõi phạm vi kết luận:** một kết quả chỉ xác định khi ngôn ngữ, đầu vào, môi trường và ràng buộc cần thiết đã rõ. Lần vết một ca không tự chứng minh độ đúng cho mọi ca.

Từ những đoạn chương trình ngắn, người học xây được phương pháp chung để hiểu **thuật toán, cấu trúc dữ liệu, bất biến, chi phí thực thi và tác dụng phụ trong các hệ thống thực tế**. Thay vì chạy code rồi đoán lý do, hãy **dự đoán có căn cứ bằng bảng trạng thái**, kiểm tra từng chuyển trạng thái và chỉ sau đó dùng test/debugger để xác nhận hoặc sửa lại mô hình hiểu biết của mình.

