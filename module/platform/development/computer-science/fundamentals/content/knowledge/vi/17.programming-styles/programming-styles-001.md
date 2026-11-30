# Lập trình mệnh lệnh và mô tả các bước thay đổi trạng thái

Giả sử một nền tảng học tập đang ghi nhận số bài học đã hoàn thành của một người dùng. Ban đầu người học đã hoàn thành 3 bài. Khi họ đánh dấu một bài mới là hoàn tất, hệ thống phải kiểm tra bài đó có thuộc khóa học, chưa được ghi nhận trước đây, sau đó cập nhật tập bài đã hoàn thành và tính lại tiến độ. **Trạng thái trước khác trạng thái sau**, và thứ tự thực hiện các bước ảnh hưởng đến kết quả.

Đây là cách nhìn đặc trưng của **lập trình mệnh lệnh (imperative programming)**: mô tả chương trình bằng những **lệnh cần thực hiện** để chuyển hệ thống từ trạng thái này sang trạng thái khác. Thay vì chỉ phát biểu “kết quả cần có”, mã còn chỉ ra **đọc dữ liệu nào, gán biến gì, rẽ nhánh ra sao, lặp bao nhiêu lần và khi nào thực hiện tác dụng phụ**.

Trong chương **Phong cách lập trình** của mô-đun **COMPUTER_SCIENCE_FUNDAMENTALS**, bài học xây dựng nền tảng từ tư duy thuật toán, logic, cách biểu diễn dữ liệu đến thực thi trên hệ điều hành, mạng và cơ sở dữ liệu. Ta dùng Python 3 cho ví dụ, nhưng những nguyên tắc cốt lõi cũng xuất hiện ở C, Java, JavaScript, Go và nhiều ngôn ngữ khác.

Sau bài học, bạn có thể:

- Giải thích thế nào là **trạng thái chương trình**, **lệnh** và **chuyển trạng thái**.
- Đọc và viết mã mệnh lệnh với phép gán, trình tự, điều kiện, vòng lặp và lời gọi hàm.
- Lập **vết thực thi**, phát biểu **bất biến vòng lặp**, lý giải tính dừng và tính đúng.
- Phân biệt **thay đổi biến**, **thay đổi đối tượng**, **tác dụng phụ I/O** và **thay đổi dữ liệu bền vững**.
- Nhận diện rủi ro khi các bước thay đổi trạng thái có ngoại lệ, thực thi đồng thời hoặc đi qua mạng.
- So sánh lối viết mệnh lệnh với **lối viết khai báo** mà không nhầm phong cách mã với công nghệ lưu trữ hoặc kiến trúc triển khai.

## 1. Lập trình mệnh lệnh trả lời câu hỏi nào?

Xét yêu cầu: “Tính tổng số phút đã học trong một danh sách phiên học”. Một cách giải theo phong cách mệnh lệnh:

~~~python
durations = [20, 35, 15]
total = 0

for minutes in durations:
    total = total + minutes

assert total == 70
~~~

Chương trình không chỉ nói kết quả bằng 70. Nó đưa ra một **quy trình**:

1. Tạo biến `total` với giá trị 0.
2. Lấy lần lượt từng thời lượng.
3. Cập nhật `total` bằng giá trị cũ cộng thời lượng hiện tại.
4. Khi duyệt hết danh sách, sử dụng `total` làm kết quả.

Ở từng bước, ta có thể hỏi **trước lệnh này biến có giá trị gì, sau lệnh có giá trị gì?**

### 1.1. Điều cốt lõi không phải cú pháp `for`

Một chương trình mệnh lệnh có thể dùng `for`, `while`, lệnh gán, hàm và đối tượng. Tuy nhiên, điều phân biệt là **cách mô tả phép tính như một chuỗi hành động tác động lên trạng thái**. Các hàm gọi nhau, đối tượng giữ dữ liệu mutable và thao tác tệp đều có thể là phần của phong cách này.

**Không phải chương trình có câu lệnh `if` thì tự động “thuần mệnh lệnh”, và không phải chương trình dùng `map` thì tự động “thuần hàm”.** Một ngôn ngữ có thể hỗ trợ nhiều phong cách; nhiều ứng dụng cố ý kết hợp chúng.

### 1.2. Tại sao vẫn dùng rộng rãi?

Lập trình mệnh lệnh thuận tiện khi cần:

- Điều khiển **thứ tự thao tác** theo một quy trình.
- Cập nhật trạng thái có chủ sở hữu rõ ràng.
- Tương tác với tài nguyên và thiết bị: tệp, bộ nhớ, socket, cơ sở dữ liệu.
- Cài đặt thuật toán có vòng lặp, cấu trúc dữ liệu mutable hoặc thao tác cập nhật tại chỗ.
- Mô tả các **bước kiểm tra–thực thi–xử lý lỗi** ở tầng ứng dụng.

Nó cũng có rủi ro: khi trạng thái được sửa ở quá nhiều nơi, người đọc khó biết một biến có thể đổi khi nào. Vì vậy điều cần học không chỉ là **viết lệnh**, mà là **kiểm soát quá trình thay đổi trạng thái**.

## 2. Mô hình trừu tượng: trạng thái, lệnh và phép chuyển

Ở mức đơn giản, **trạng thái** \(S\) là tập những thông tin đủ để xác định hành vi bước kế tiếp của chương trình. Một lệnh \(c\) biến trạng thái ban đầu thành trạng thái mới:

\[
\langle c,S\rangle\longrightarrow S'.
\]

Trong ngữ cảnh có nhiều bước, có thể dùng:

\[
S_0\xrightarrow{c_1}S_1
\xrightarrow{c_2}S_2
\xrightarrow{c_3}\cdots\xrightarrow{c_n}S_n.
\]

Đây là **mô hình để suy luận**, không phải khẳng định mọi ngôn ngữ được triển khai bằng đúng một bảng trạng thái đơn giản. Hệ điều hành và runtime có thể có heap, ngăn xếp lời gọi, thanh ghi, luồng, tệp và nhiều trạng thái khác.

### 2.1. Trạng thái gồm những gì?

Tùy bài toán, \(S\) có thể chứa:

| Phần của trạng thái | Ví dụ | Có thể thay đổi bằng |
| --- | --- | --- |
| Giá trị các biến cục bộ | `count = 3`, `index = 5` | Phép gán |
| Đối tượng trong bộ nhớ | Danh sách bài học, từ điển hồ sơ | `append`, cập nhật phần tử |
| Vị trí thực thi | Lệnh tiếp theo trong vòng lặp | Rẽ nhánh, lời gọi, `return` |
| Ngăn xếp lời gọi | Hàm nào đang chờ lời gọi con | Gọi hàm, trả về |
| Trạng thái tệp | Nội dung, vị trí đọc/ghi | Lời gọi I/O |
| Trạng thái CSDL | Các bản ghi và phiên bản đã commit | Giao dịch |
| Trạng thái mạng | Kết nối, yêu cầu đã gửi, phản hồi | Socket, giao thức |

Đối với một chương trình rất nhỏ, ta có thể chỉ xét **biến cục bộ**. Nhưng với chương trình thực tế, nói “không sửa biến nào” chưa đủ để kết luận “không thay đổi trạng thái”: một hàm vẫn có thể gửi HTTP request hoặc ghi tệp.

### 2.2. Trạng thái cục bộ và trạng thái bên ngoài

~~~python
def calculate_next_count(current: int) -> int:
    return current + 1


def append_line(path: str, line: str) -> None:
    with open(path, "a", encoding="utf-8") as file:
        file.write(line + "\n")
~~~

`calculate_next_count` nhận giá trị rồi tính giá trị mới mà không có tác dụng phụ quan sát được trong hợp đồng. `append_line` thay đổi **nội dung một tệp** ngoài phạm vi biến cục bộ. Cả hai đều có thể được gọi từ chương trình mệnh lệnh; ta cần phân biệt **kết quả tính toán** với **hiệu ứng khi thực thi**.

### 2.3. Trạng thái không nhất thiết là một đối tượng mutable duy nhất

Một biến Python có thể được gán lại để tham chiếu một đối tượng mới mà không sửa đối tượng cũ. Ngược lại, hai biến có thể cùng tham chiếu một danh sách và quan sát được thay đổi do biến kia gây ra.

Vì vậy, khi mô hình hóa \(S\), cần phân biệt:

- **Ánh xạ tên biến đến đối tượng**.
- **Nội dung của các đối tượng**.
- **Tài nguyên/tác dụng phụ bên ngoài**.

Điều này đặc biệt quan trọng với Python, JavaScript và Java vì chương trình thường làm việc qua **tham chiếu đến đối tượng**.

## 3. Ba cấu trúc điều khiển cơ bản

Phần lớn thuật toán mệnh lệnh dùng ba cách kết hợp lệnh cơ bản:

1. **Tuần tự (sequence):** thực hiện bước A rồi bước B.
2. **Lựa chọn (selection):** chọn một nhánh dựa vào điều kiện.
3. **Lặp (iteration):** thực hiện lại một khối lệnh theo điều kiện hoặc số lần.

### 3.1. Tuần tự

~~~python
subtotal = 100
discount = 20
final_price = subtotal - discount

assert final_price == 80
~~~

Lệnh sau có thể đọc giá trị do lệnh trước tạo ra. **Đổi thứ tự** không luôn giữ nguyên kết quả.

~~~python
balance = 100
balance = balance - 30
balance = balance * 2

assert balance == 140
~~~

Nếu nhân 2 trước rồi trừ 30, kết quả là 170. Đây là ví dụ **thứ tự lệnh là một phần ngữ nghĩa**.

### 3.2. Lựa chọn

~~~python
score = 78

if score >= 80:
    grade = "Giỏi"
elif score >= 50:
    grade = "Đạt"
else:
    grade = "Chưa đạt"

assert grade == "Đạt"
~~~

Với chuỗi `if/elif/else`, chương trình kiểm tra các điều kiện theo thứ tự và chọn **nhánh đầu tiên phù hợp**. Điều kiện chồng lấn khiến thứ tự quan trọng: nếu kiểm tra `score >= 50` trước `score >= 80`, nhánh “Giỏi” có thể không bao giờ chạy.

### 3.3. Lặp

~~~python
remaining = 3

while remaining > 0:
    remaining = remaining - 1

assert remaining == 0
~~~

Lệnh trong vòng lặp lặp lại với **trạng thái đã được thay đổi ở lần trước**. Nếu quên giảm `remaining`, điều kiện `remaining > 0` có thể vẫn đúng mãi, dẫn đến vòng lặp không kết thúc.

### 3.4. Hàm giúp đóng gói các bước

~~~python
def completion_percentage(completed: int, total: int) -> float:
    if total <= 0:
        raise ValueError("total phải dương")
    if not 0 <= completed <= total:
        raise ValueError("completed ngoài miền")

    ratio = completed / total
    percentage = ratio * 100
    return percentage


assert completion_percentage(3, 4) == 75.0
~~~

Hàm trên vẫn mô tả **trình tự tính toán**, nhưng tạo một **ranh giới hợp đồng**: đầu vào hợp lệ, các bước nội bộ và kết quả cuối. Việc dùng hàm không làm mất tính mệnh lệnh; nó giúp **giới hạn phạm vi trạng thái và trách nhiệm**.

## 4. Phép gán: đọc giá trị cũ và thiết lập giá trị mới

Trong thuật toán:

~~~python
count = count + 1
~~~

dấu `=` là **phép gán**, không phải khẳng định toán học \(count=count+1\), vốn vô lý với số thông thường. Ý nghĩa là:

1. Đọc giá trị hiện tại của `count`.
2. Tính giá trị ấy cộng 1.
3. Gán kết quả trở lại tên `count`.

Nếu ban đầu `count = 4`, sau lệnh ta có `count = 5`.

### 4.1. Đặt tên giá trị trước và sau để tránh nhầm

Khi chứng minh, có thể ký hiệu:

\[
count_{\mathrm{after}}=count_{\mathrm{before}}+1.
\]

Trong mã, `count += 1` thường tương đương **về mục đích tăng giá trị số** với `count = count + 1`. Nhưng với các kiểu có thể thay đổi hoặc quá tải toán tử, `+=` có thể **sửa đối tượng tại chỗ**, còn `x = x + y` có thể tạo đối tượng mới; phải hiểu ngữ nghĩa kiểu dữ liệu.

### 4.2. Ví dụ gán lại và sửa tại chỗ

~~~python
a = [1, 2]
b = a

a = a + [3]       # Tạo list mới rồi gán a sang đó

assert a == [1, 2, 3]
assert b == [1, 2]
assert a is not b
~~~

Với kiểu `list`:

~~~python
a = [1, 2]
b = a

a += [3]          # Mở rộng list hiện tại

assert a == [1, 2, 3]
assert b == [1, 2, 3]
assert a is b
~~~

Hai đoạn cùng làm biến `a` có giá trị danh sách `[1, 2, 3]`, nhưng **hiệu ứng đối với `b` khác nhau**. Khi đọc chương trình mệnh lệnh, cần hỏi không chỉ “giá trị mới là gì?” mà còn “**đối tượng nào bị sửa?**”.

### 4.3. Thứ tự đánh giá biểu thức

Trong Python, biểu thức bên phải của phép gán thông thường được đánh giá trước khi kết quả được gán vào mục tiêu bên trái. Vì vậy:

~~~python
x = 10
x = x * 2
assert x == 20
~~~

Lệnh thứ hai tính bằng giá trị `x=10` trước đó. Với phép gán có nhiều mục tiêu, thuộc tính, chỉ số hoặc toán tử tùy biến, phải xét thêm quy tắc đánh giá của **ngôn ngữ cụ thể**. Không nên suy luận về C, Java hoặc JavaScript chỉ từ hành vi Python.

## 5. Lập vết thực thi để nhìn thấy trạng thái chuyển đổi

**Execution trace** hay **vết thực thi** ghi lại các trạng thái quan trọng sau từng bước. Đây là phương pháp cơ bản để hiểu, kiểm thử và tìm lỗi thuật toán.

Xét mã:

~~~python
numbers = [4, -2, 7, 0]
positive_sum = 0
positive_count = 0

for value in numbers:
    if value > 0:
        positive_sum += value
        positive_count += 1
~~~

Ta lập bảng:

| Bước | `value` vừa đọc | `value > 0` | `positive_sum` sau bước | `positive_count` sau bước |
| ---: | ---: | --- | ---: | ---: |
| 0 | Chưa đọc | — | 0 | 0 |
| 1 | 4 | Đúng | 4 | 1 |
| 2 | -2 | Sai | 4 | 1 |
| 3 | 7 | Đúng | 11 | 2 |
| 4 | 0 | Sai | 11 | 2 |

Kết thúc: tổng các số dương bằng 11, có 2 số dương.

### 5.1. Trạng thái cần theo dõi phụ thuộc bài toán

Nếu chỉ cần tính tổng, `positive_count` không cần có trong thuật toán. Nếu cần số lượng, nó là phần trạng thái cần thiết. Nếu đầu vào rất dài, có thể không cần giữ **toàn bộ lịch sử các trạng thái** trong bộ nhớ; chỉ cần giữ **trạng thái hiện tại** và ghi trace có chọn lọc khi gỡ lỗi.

### 5.2. Một lỗi trace có thể phát hiện

~~~python
numbers = [4, -2, 7, 0]
positive_sum = 0

for value in numbers:
    positive_sum += value       # Sai nếu chỉ muốn cộng số dương
~~~

Lập vết thực thi sẽ cho thấy `-2` được cộng ngay cả khi yêu cầu chỉ tính số dương. Bảng trạng thái giúp đối chiếu **hành vi thực thi** với **bất biến mong muốn**, thay vì chỉ nhìn kết quả của một lần thử.

### 5.3. Trace và debugger

Một debugger thường cho phép:

- Dừng tại một dòng (*breakpoint*).
- Xem biến cục bộ và ngăn xếp lời gọi.
- Thực hiện từng bước (*step*).
- Xem một cấu trúc dữ liệu thay đổi trước/sau lệnh.

Trace bằng tay phù hợp với ví dụ nhỏ và chứng minh; debugger và logging phù hợp hơn với chương trình lớn. Cả hai đều dựa trên cùng ý tưởng: **trạng thái nào tồn tại tại thời điểm nào?**

## 6. Vòng lặp và bất biến: mô tả điều luôn đúng

Một vòng lặp mệnh lệnh biến trạng thái nhiều lần. Muốn chứng minh kết quả cuối, chỉ kiểm tra vài lần chạy chưa đủ. Ta cần một **bất biến vòng lặp (loop invariant)** — mệnh đề đúng:

1. Trước lần lặp đầu tiên.
2. Sau mỗi lần lặp, nếu nó đúng trước lần ấy.
3. Kết hợp với điều kiện kết thúc để suy ra hậu điều kiện.

### 6.1. Ví dụ tính tổng một dãy

~~~python
def total_of(values: list[int]) -> int:
    total = 0
    index = 0

    while index < len(values):
        total = total + values[index]
        index = index + 1

    return total


assert total_of([]) == 0
assert total_of([2, 3, 5]) == 10
assert total_of([-2, 7]) == 5
~~~

Đặt \(n=\operatorname{len}(values)\). Bất biến tại đầu mỗi lần kiểm tra điều kiện:

\[
0\le index\le n,
\qquad
total=\sum_{j=0}^{index-1}values[j].
\]

Tổng của đoạn rỗng khi `index=0` được định nghĩa bằng 0.

### 6.2. Khởi tạo

Ngay trước vòng lặp, `index = 0` và `total = 0`. Chưa có phần tử nào được xử lý nên bất biến đúng.

### 6.3. Duy trì

Giả sử bất biến đúng ở đầu vòng lặp và `index < n`. Lệnh:

~~~python
total = total + values[index]
index = index + 1
~~~

thêm đúng phần tử tiếp theo vào tổng, rồi tăng chỉ số. Vì vậy, sau bước này, `total` là tổng các phần tử từ vị trí 0 đến `index-1` theo **chỉ số mới**; bất biến vẫn đúng.

### 6.4. Kết thúc

Vòng lặp dừng khi `index >= n`. Kết hợp với bất biến `index <= n`, suy ra `index = n` và:

\[
total=\sum_{j=0}^{n-1}values[j].
\]

Vậy hàm trả đúng tổng các phần tử đầu vào.

### 6.5. Tính dừng

Ta dùng **hàm biến thiên (variant)**:

\[
V=n-index.
\]

Mỗi lần lặp `index` tăng 1 nên \(V\) giảm 1; khi còn lặp, \(V>0\). Vì \(V\) là số nguyên không âm, không thể giảm mãi. Do đó vòng lặp dừng với một danh sách hữu hạn không bị thay đổi kích thước trong khi lặp.

**Lưu ý giả thiết:** nếu một luồng khác sửa danh sách trong lúc chạy hoặc mã trong vòng lặp tự thêm phần tử, cần xem lại chứng minh. Một bất biến chỉ đúng **trong mô hình và các tiền điều kiện đã nêu**.

## 7. Tiền điều kiện, hậu điều kiện và Hoare logic

**Hoare triple** mô tả quan hệ giữa điều kiện trước, đoạn mã và điều kiện sau:

\[
\{P\}\ C\ \{Q\}.
\]

Ý nghĩa **tính đúng bộ phận (partial correctness)**: nếu \(P\) đúng và đoạn mã \(C\) **kết thúc bình thường**, thì \(Q\) đúng. Để chứng minh **tính đúng toàn phần (total correctness)**, phải chứng minh thêm **tính dừng**.

### 7.1. Một phép gán đơn giản

~~~python
x = 8
x = x + 2
~~~

Ta có thể phát biểu:

\[
\{x=8\}\quad x:=x+2\quad\{x=10\}.
\]

Ký hiệu `:=` thường được dùng trong giả mã để **tránh nhầm phép gán với đẳng thức toán học**.

### 7.2. Quy tắc gán nhìn ngược từ hậu điều kiện

Muốn đảm bảo sau `x := x + 2` có `x >= 10`, điều kiện trước cần:

\[
x+2\ge 10,
\]

tức:

\[
x\ge 8.
\]

Cách thay biểu thức gán vào hậu điều kiện là một ý tưởng quan trọng của **suy luận ngược về điều kiện cần** (*weakest precondition* trong phạm vi giả thiết phù hợp).

### 7.3. Nhánh phải đáp ứng hậu điều kiện ở mọi đường đi

~~~python
def absolute_value(x: int) -> int:
    if x < 0:
        result = -x
    else:
        result = x
    return result
~~~

Muốn chứng minh `result >= 0`:

- Nếu `x < 0`, `-x > 0`.
- Nếu `x >= 0`, `result = x >= 0`.

Hai nhánh bao phủ toàn bộ số nguyên nên hậu điều kiện đúng. Một nhánh thiếu, hoặc một đường đi không gán `result`, sẽ làm chứng minh thất bại.

### 7.4. Giới hạn của lý luận trên số toán học

Trong Python, số nguyên có độ chính xác tùy ý trong phạm vi tài nguyên; với kiểu số nguyên độ rộng cố định ở những ngôn ngữ khác, tràn số có thể thay đổi kết quả. Với số dấu phẩy động, NaN và làm tròn cũng có thể phá các suy luận đại số tưởng như hiển nhiên.

Chứng minh phải gắn với **kiểu số thực tế**, không chỉ ký hiệu toán học.

## 8. Bộ nhớ, tham chiếu và tác dụng phụ của thao tác mutable

Trong ngôn ngữ hỗ trợ đối tượng mutable, hai biến có thể cùng trỏ đến **một đối tượng**. Một lệnh cập nhật đối tượng có thể tác động đến mọi nơi giữ tham chiếu đó.

~~~python
completed = ["L1"]
alias = completed

completed.append("L2")

assert alias == ["L1", "L2"]
assert alias is completed
~~~

`alias` không phải bản sao; nó giữ cùng tham chiếu đến danh sách mà `completed` đang trỏ tới.

### 8.1. Phân biệt cập nhật và sao chép

~~~python
original = ["L1"]
shallow_copy = original.copy()

original.append("L2")

assert original == ["L1", "L2"]
assert shallow_copy == ["L1"]
~~~

Với danh sách các chuỗi trong ví dụ, bản sao ngoài không bị thay đổi khi thêm phần tử vào bản gốc. Nhưng nếu các phần tử là những **đối tượng mutable lồng nhau**, sao chép nông vẫn giữ các tham chiếu bên trong.

~~~python
source = {"lessons": ["L1"]}
copy_outer = source.copy()

source["lessons"].append("L2")

assert copy_outer["lessons"] == ["L1", "L2"]
~~~

### 8.2. Side effect và aliasing liên quan thế nào?

Một hàm:

~~~python
def add_completed(lessons: list[str], lesson_id: str) -> None:
    lessons.append(lesson_id)
~~~

thay đổi đối tượng mà người gọi truyền vào. Người gọi có thể quan sát **tác dụng phụ** này:

~~~python
items = ["L1"]
add_completed(items, "L2")
assert items == ["L1", "L2"]
~~~

Đây có thể là hành vi **có chủ đích**. Nhưng nếu tên và hợp đồng hàm khiến người gọi nghĩ nó chỉ tính toán và không sửa đầu vào, đó là **lỗi thiết kế giao diện**, dù Python không báo lỗi cú pháp.

### 8.3. Chọn mutable hay immutable?

- **Mutable:** phù hợp khi có một nơi chịu trách nhiệm cập nhật trạng thái, cần thao tác hiệu quả hoặc giao diện phản ánh thay đổi tại chỗ.
- **Immutable:** giúp giảm aliasing khó kiểm soát, hỗ trợ so sánh snapshot và dễ suy luận về dữ liệu đầu vào/đầu ra.

Không có lựa chọn tuyệt đối. Tạo bản sao lớn sau mọi cập nhật có thể tốn thời gian và bộ nhớ; sửa cùng một đối tượng từ quá nhiều nơi có thể tạo lỗi khó tìm. **Quyền sở hữu trạng thái và hợp đồng thay đổi** thường quan trọng hơn tên phong cách.

## 9. Biến cục bộ, tham số, phạm vi và trạng thái toàn cục

Độ dễ hiểu của chương trình mệnh lệnh phụ thuộc mạnh vào việc **ai có thể thay đổi trạng thái nào**.

### 9.1. Trạng thái cục bộ dễ theo dõi hơn

~~~python
def count_passing(scores: list[int]) -> int:
    count = 0
    for score in scores:
        if score >= 50:
            count += 1
    return count


assert count_passing([80, 40, 50]) == 2
~~~

`count` chỉ tồn tại trong phạm vi lời gọi. Người đọc có thể xác định mọi chỗ cập nhật nó trong hàm.

### 9.2. Trạng thái toàn cục mutable có thể che phụ thuộc

~~~python
# Ví dụ cần cân nhắc, không phải cách khuyến nghị mặc định.
completed_count = 0


def mark_completed_global():
    global completed_count
    completed_count += 1
~~~

Hàm không nhận tham số và không trả kết quả, nhưng **phụ thuộc vào và thay đổi biến toàn cục**. Nếu nhiều phần của ứng dụng gọi nó, việc dự đoán trạng thái phụ thuộc vào **thứ tự các lời gọi**.

Trong chương trình đa luồng, thao tác `+= 1` cũng không phải cơ chế đồng bộ có bảo đảm nguyên tử chỉ vì nó có một dòng. Muốn đảm bảo tính đúng dưới đồng thời, cần thiết kế khóa, cập nhật nguyên tử hoặc ràng buộc của môi trường.

### 9.3. Chuyển trạng thái qua tham số và kết quả

~~~python
def next_completed_count(current: int) -> int:
    return current + 1


count = 0
count = next_completed_count(count)
assert count == 1
~~~

Người gọi quản lý khi nào gán trạng thái mới, còn hàm chuyển trạng thái chỉ tính **giá trị tiếp theo**. Cách này kết hợp được **luồng điều khiển mệnh lệnh** với **hàm tính toán thuần**.

### 9.4. Trong Python, truyền đối tượng không tự sao chép

Nếu truyền một `list` vào hàm, tham số của hàm tham chiếu đến cùng đối tượng. Hàm có thể sửa tại chỗ bằng `append`. Nhưng việc gán lại tên tham số trong hàm không tự gán lại biến của người gọi.

~~~python
def replace_local(items: list[int]) -> None:
    items = [9, 9]  # Chỉ thay tham chiếu của tên cục bộ


def mutate_shared(items: list[int]) -> None:
    items.append(9)


values = [1]
replace_local(values)
assert values == [1]

mutate_shared(values)
assert values == [1, 9]
~~~

Đây là nguồn nhầm lẫn phổ biến khi suy luận về tác dụng phụ và tính đúng trong Python.

## 10. Ví dụ xuyên suốt: ghi nhận bài học đã hoàn thành

Ta xây dựng một chương trình mệnh lệnh nhỏ có trạng thái rõ ràng. Quy tắc:

1. Mỗi khóa học có một **tập ID bài học hợp lệ**.
2. Người học có một **tập ID đã hoàn thành**.
3. Chỉ được đánh dấu bài học thuộc khóa học.
4. Đánh dấu cùng một bài nhiều lần **không tăng số bài đã hoàn thành**.
5. Tỷ lệ hoàn thành bằng số ID hợp lệ đã hoàn thành chia tổng số ID, nếu tổng dương.

### 10.1. Đặc tả trạng thái

Đặt:

\[
L=\text{tập tất cả bài học hợp lệ},\qquad
C=\text{tập bài đã hoàn thành}.
\]

Bất biến cần giữ:

\[
C\subseteq L.
\]

Sự kiện `complete(x)` có quy tắc chuyển:

\[
C'=
\begin{cases}
C\cup\{x\}, & x\in L,\\
\text{báo lỗi và giữ }C\text{ không đổi}, & x\notin L.
\end{cases}
\]

Khi \(x\in C\), phép hợp với `{x}` vẫn bằng \(C\), nên cập nhật **idempotent ở mức trạng thái tập hợp trong bộ nhớ**.

### 10.2. Cài đặt mệnh lệnh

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

    def completed_count(self) -> int:
        return len(self._completed)

    def completion_rate(self) -> float:
        if not self._all_lessons:
            return 0.0
        return len(self._completed) / len(self._all_lessons)

    def completed_ids(self) -> frozenset[str]:
        return frozenset(self._completed)


progress = CourseProgress({"L1", "L2", "L3"})

assert progress.complete("L1") is True
assert progress.complete("L1") is False
assert progress.complete("L2") is True
assert progress.completed_ids() == frozenset({"L1", "L2"})
assert progress.completed_count() == 2
assert progress.completion_rate() == 2 / 3
~~~

### 10.3. Đọc chương trình thành chuỗi chuyển trạng thái

| Sự kiện | Trạng thái trước \(C\) | Kiểm tra | Trạng thái sau \(C'\) | Kết quả |
| --- | --- | --- | --- | --- |
| `complete("L1")` | `{}` | L1 thuộc L, chưa hoàn thành | `{"L1"}` | `True` |
| `complete("L1")` | `{"L1"}` | L1 đã hoàn thành | `{"L1"}` | `False` |
| `complete("L2")` | `{"L1"}` | L2 thuộc L, chưa hoàn thành | `{"L1","L2"}` | `True` |
| `complete("L9")` | `{"L1","L2"}` | L9 không thuộc L | Không đổi | `ValueError` |

Ngữ nghĩa trả về được quy định:

- `True`: trạng thái thực sự có thêm một ID hoàn thành.
- `False`: bài học hợp lệ nhưng đã hoàn thành từ trước.
- `ValueError`: ID nằm ngoài phạm vi bài học cho phép.

Đây là **ba kết quả khác nhau**. Không nên đổi mọi trường hợp thành `True` chỉ vì chương trình không bị lỗi runtime.

### 10.4. Bảo toàn bất biến

Giả sử ban đầu \(C\subseteq L\). Khi gọi `complete(x)`:

- Nếu \(x\notin L\), hàm từ chối trước khi cập nhật, nên \(C'=C\subseteq L\).
- Nếu \(x\in C\), không sửa, nên bất biến giữ nguyên.
- Nếu \(x\in L\setminus C\), `add(x)` tạo \(C'=C\cup\{x\}\subseteq L\).

Vậy mọi lời gọi hợp lệ giữ được bất biến về tập ID.

### 10.5. Giới hạn của ví dụ

Đối tượng trên là **trạng thái trong RAM của một tiến trình**. Nó chưa giải quyết:

- Xác thực người học nào có quyền đánh dấu.
- Đồng thời giữa nhiều yêu cầu hoặc nhiều tiến trình.
- Ghi tiến độ bền vững vào cơ sở dữ liệu.
- Theo dõi lịch sử và thời điểm hoàn tất.
- Trường hợp danh sách bài học thay đổi sau khi tạo tiến độ.

Không nên suy ra bất biến trong một object Python là đủ để bảo đảm bất biến **toàn hệ thống**. Khi qua ranh giới lưu trữ, cần cơ chế dữ liệu riêng.

## 11. Thủ tục, hàm và lệnh: quản lý tác dụng phụ

Một chương trình mệnh lệnh thường được chia thành các **thủ tục (procedure)** hoặc hàm. Một số hàm chủ yếu **tính giá trị**, số khác chủ yếu **thực hiện hành động**.

### 11.1. Hàm tính toán thuần

~~~python
def completed_percentage(completed: int, total: int) -> float:
    if total <= 0:
        raise ValueError("total phải dương")
    return completed / total * 100
~~~

Với đầu vào hợp lệ, hàm không tự ghi tệp, không thay đổi CSDL và không sửa object của người gọi. Điều này làm nó dễ kiểm thử bằng các cặp đầu vào–đầu ra.

### 11.2. Thủ tục thay đổi trạng thái

~~~python
def append_completion_event(
    events: list[tuple[str, str]],
    learner_id: str,
    lesson_id: str,
) -> None:
    events.append((learner_id, lesson_id))


events = []
append_completion_event(events, "learner-1", "L1")
assert events == [("learner-1", "L1")]
~~~

Thủ tục này có tác dụng phụ trên danh sách nhận vào. Tác dụng phụ **không mặc nhiên xấu**; nó cần được **đặt tên, quy định và giới hạn**.

### 11.3. Command–Query Separation

Một nguyên tắc thiết kế hữu ích là phân biệt:

- **Query:** hỏi trạng thái, không thay đổi nó theo hợp đồng.
- **Command:** yêu cầu thay đổi trạng thái, công bố hiệu ứng.

Ví dụ `completed_count()` là query; `complete(lesson_id)` là command. Trong ứng dụng thực tế, query vẫn có thể phát sinh **hiệu ứng kỹ thuật** như ghi log hoặc cập nhật cache; điều quan trọng là hợp đồng **không làm thay đổi trạng thái nghiệp vụ quan sát được** nếu không có chủ đích.

### 11.4. Một lệnh có thể vừa đổi trạng thái vừa trả thông tin

`list.pop()` vừa loại phần tử vừa trả phần tử đã lấy. Vì vậy “command không bao giờ trả giá trị” là một quy tắc thiết kế tùy chọn, **không phải định nghĩa bắt buộc của lập trình mệnh lệnh**.

Điều quan trọng là tên và tài liệu hàm cho biết rõ **đầu vào, kết quả và hiệu ứng**.

## 12. Trạng thái hữu hạn và các lệnh chuyển trạng thái

Một số đối tượng nghiệp vụ có một **tập trạng thái hữu hạn**. Ví dụ bài học có thể là:

~~~text
DRAFT --publish--> PUBLISHED --archive--> ARCHIVED
~~~

Thay vì dùng ba cờ Boolean `is_draft`, `is_published` và `is_archived`, mô hình có thể dùng **một biến trạng thái**.

### 12.1. Bảng chuyển trạng thái

| Trạng thái hiện tại | Lệnh/sự kiện | Trạng thái tiếp theo | Hợp lệ? |
| --- | --- | --- | --- |
| `DRAFT` | `publish` | `PUBLISHED` | Có |
| `PUBLISHED` | `archive` | `ARCHIVED` | Có |
| `DRAFT` | `archive` | — | Không theo quy tắc ví dụ |
| `ARCHIVED` | `publish` | — | Không theo quy tắc ví dụ |

### 12.2. Cài đặt bằng Enum

~~~python
from enum import Enum


class LessonStatus(Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


def next_status(
    current: LessonStatus,
    action: str,
) -> LessonStatus:
    if current is LessonStatus.DRAFT and action == "publish":
        return LessonStatus.PUBLISHED
    if current is LessonStatus.PUBLISHED and action == "archive":
        return LessonStatus.ARCHIVED
    raise ValueError("Chuyển trạng thái không hợp lệ")


assert next_status(
    LessonStatus.DRAFT, "publish"
) is LessonStatus.PUBLISHED
~~~

`next_status` tính trạng thái kế tiếp **mà không tự ghi dữ liệu**. Người gọi có thể dùng trong chuỗi lệnh mệnh lệnh:

~~~python
status = LessonStatus.DRAFT
status = next_status(status, "publish")
assert status is LessonStatus.PUBLISHED
~~~

Đây là ví dụ kết hợp **mô hình chuyển trạng thái thuần** với **phép gán mệnh lệnh**.

### 12.3. Máy trạng thái hữu hạn không phải mọi trạng thái chương trình

Một trạng thái bài học có ba lựa chọn là hữu hạn. Nhưng chương trình còn giữ ID, thời điểm, số tiến độ, tệp, bộ nhớ và trạng thái các dịch vụ. Mô hình máy trạng thái hữu hạn thường **trừu tượng hóa những chi tiết không liên quan đến quy tắc chuyển**.

Việc trừu tượng hóa giúp chứng minh **không thể chuyển từ ARCHIVED sang DRAFT** theo bảng đã quy định, nhưng chưa tự chứng minh dữ liệu đã được commit xuống CSDL hoặc thông báo đã gửi thành công.

## 13. Đệ quy và vòng lặp: hai cách mô tả tiến trình

Trong chương trình mệnh lệnh, một bài toán có thể dùng **vòng lặp** hoặc **gọi hàm đệ quy**.

### 13.1. Giai thừa bằng vòng lặp

~~~python
def factorial_iterative(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")

    result = 1
    for value in range(2, n + 1):
        result *= value
    return result


assert factorial_iterative(0) == 1
assert factorial_iterative(5) == 120
~~~

Ở mỗi vòng, `result` được cập nhật. Bất biến sau khi xử lý các số từ 2 đến `k` là `result = k!`. Vòng lặp kết thúc sau hữu hạn giá trị trong `range`.

### 13.2. Giai thừa bằng đệ quy

~~~python
def factorial_recursive(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")
    if n <= 1:
        return 1
    return n * factorial_recursive(n - 1)


assert factorial_recursive(5) == 120
~~~

Đệ quy làm việc thông qua **các lời gọi lồng nhau**. Runtime thường dùng ngăn xếp lời gọi để lưu ngữ cảnh cần quay về. Trong Python, độ sâu đệ quy có giới hạn; với \(n\) lớn, phiên bản vòng lặp thường tránh được giới hạn khung lời gọi, dù việc tính \(n!\) vẫn cần số nguyên ngày càng lớn.

### 13.3. Đệ quy không tự động thuộc phong cách nào?

Đệ quy được dùng trong cả chương trình mệnh lệnh và lập trình hàm. Bản thân cú pháp đệ quy **không quyết định phong cách**. Điều cần xét là:

- Hàm có thay đổi trạng thái ngoài hay không?
- Bài toán được mô tả như phép biến đổi giá trị hay chuỗi lệnh?
- Có lời gọi và tác dụng phụ được sắp xếp theo trình tự không?

Mỗi cách có ưu điểm tùy yêu cầu tính đúng, hiệu năng, khả năng đọc và giới hạn runtime.

## 14. Thuật toán cập nhật tại chỗ: ví dụ hoán đổi và sắp xếp

Một đặc trưng thường gặp của lập trình mệnh lệnh là **thay đổi trực tiếp cấu trúc dữ liệu** thay vì luôn tạo kết quả mới.

### 14.1. Hoán đổi hai vị trí

~~~python
values = [7, 3]
values[0], values[1] = values[1], values[0]

assert values == [3, 7]
~~~

Python hỗ trợ gán nhiều mục tiêu nên ta có thể hoán đổi mà không cần biến tạm tường minh. Dưới dạng giả mã khái niệm:

~~~text
temp := values[0]
values[0] := values[1]
values[1] := temp
~~~

Các lệnh thể hiện rõ trạng thái trung gian. Nếu viết:

~~~text
values[0] := values[1]
values[1] := values[0]
~~~

thì giá trị cũ của `values[0]` có thể đã mất khi thực hiện lệnh thứ hai.

### 14.2. Ví dụ insertion sort

~~~python
def insertion_sort_in_place(values: list[int]) -> None:
    for i in range(1, len(values)):
        key = values[i]
        j = i - 1

        while j >= 0 and values[j] > key:
            values[j + 1] = values[j]
            j -= 1

        values[j + 1] = key


data = [5, 2, 4, 1]
insertion_sort_in_place(data)
assert data == [1, 2, 4, 5]
~~~

Thuật toán này sửa **chính danh sách đầu vào**:

1. Phần tiền tố đã xử lý được giữ ở trạng thái sắp tăng dần.
2. Lấy phần tử mới `key`.
3. Dịch các phần tử lớn hơn `key` sang phải.
4. Đặt `key` đúng vị trí.

### 14.3. Bất biến của vòng ngoài

Trước vòng thứ `i`, tiền tố `values[0:i]` đã được sắp tăng dần và chứa đúng các phần tử ban đầu thuộc tiền tố ấy (theo nghĩa đa tập). Vòng trong chèn `values[i]` vào tiền tố mà không làm mất phần tử, nên tiền tố dài `i+1` tiếp tục được sắp. Khi `i = len(values)`, toàn bộ danh sách có thứ tự đúng.

### 14.4. Chi phí và tác dụng phụ

Insertion sort có:

- Thời gian trường hợp xấu nhất \(O(n^2)\) do dịch chuyển phần tử nhiều lần.
- Thời gian trường hợp tốt nhất \(\Theta(n)\) với dãy đã tăng dần.
- Bộ nhớ phụ \(O(1)\) theo mô hình một số biến tạm, **không tính bộ nhớ giữ dữ liệu đầu vào**.

Nếu người gọi khác có tham chiếu đến cùng danh sách, họ sẽ thấy danh sách đã đổi thứ tự. Nếu hợp đồng đòi **không thay đổi đầu vào**, ta phải sao chép trước khi sắp hoặc dùng một hàm tạo kết quả mới.

## 15. Lập trình mệnh lệnh và lập trình khai báo

**Imperative** diễn đạt nhiều chi tiết về **cách thực hiện**, còn **declarative** thường nhấn vào **kết quả hoặc quan hệ mong muốn**, để hệ thống chọn một phần cách thực hiện.

### 15.1. Cùng bài toán, hai cách diễn đạt

Mệnh lệnh:

~~~python
scores = [45, 88, 73, 30]
passed = []

for score in scores:
    if score >= 50:
        passed.append(score)

assert passed == [88, 73]
~~~

Diễn đạt bằng một biểu thức:

~~~python
scores = [45, 88, 73, 30]
passed = [score for score in scores if score >= 50]

assert passed == [88, 73]
~~~

Cả hai chạy trên Python; dạng thứ hai diễn đạt **kết quả mong muốn của phép lọc** cô đọng hơn. Tuy nhiên, list comprehension vẫn có trình tự đánh giá xác định trong Python và có thể gọi các hàm mang tác dụng phụ. Không nên chỉ dựa vào dấu ngoặc hoặc số dòng để gán nhãn “khai báo thuần”.

### 15.2. So sánh với SQL

Mệnh lệnh trên một danh sách:

~~~python
passed_ids = []
for learner in learners:
    if learner["score"] >= 50:
        passed_ids.append(learner["id"])
~~~

Truy vấn SQL:

~~~sql
SELECT learner_id
FROM learner_scores
WHERE score >= 50;
~~~

SQL nêu **điều kiện chọn dữ liệu**. Hệ quản trị có thể chọn cách truy xuất dựa trên chỉ mục, thống kê và kế hoạch thực thi. Mã Python mô tả **vòng lặp cụ thể** trên dữ liệu đã nằm trong bộ nhớ.

SQL không loại bỏ việc thay đổi trạng thái: `INSERT`, `UPDATE`, `DELETE` rõ ràng thay đổi CSDL; điểm khác là **cách chỉ định tập hàng và quan hệ**, còn DBMS chọn nhiều chi tiết thực thi.

### 15.3. Không nhầm phong cách với chất lượng

| Tiêu chí | Viết mệnh lệnh rõ bước | Viết mô tả / biểu thức |
| --- | --- | --- |
| Dễ thấy thứ tự cập nhật | Thường trực tiếp | Có thể ít trực tiếp hơn |
| Diễn đạt bộ lọc và phép biến đổi đơn giản | Có thể nhiều dòng | Thường cô đọng |
| Bảo toàn input bất biến | Phải thiết kế có chủ đích | Thường thuận tiện nếu API trả dữ liệu mới |
| Kiểm soát từng bước I/O | Trực tiếp | Vẫn cần cơ chế thực thi |
| Tối ưu hóa bởi hệ thống | Tùy trình biên dịch/runtime | Một số DSL/SQL có nhiều tự do tối ưu |
| Khả năng đọc | Phụ thuộc cách viết, độ phức tạp | Phụ thuộc mức cô đọng và tính quen thuộc |

Không có kết luận “khai báo luôn tốt hơn” hay “mệnh lệnh luôn nhanh hơn”. Cần so **ngữ nghĩa, dữ liệu, chi phí và yêu cầu bảo trì**.

## 16. Tác dụng phụ và ranh giới với hệ điều hành

Những lệnh mệnh lệnh không chỉ tác động lên biến. Khi chương trình mở tệp hoặc dùng socket, nó tương tác với **tài nguyên do hệ điều hành quản lý**.

### 16.1. Đọc và ghi tệp

~~~python
def save_completion_log(path: str, line: str) -> None:
    with open(path, "a", encoding="utf-8") as file:
        file.write(line + "\n")
~~~

Theo hợp đồng thông thường:

1. Mở tệp ở chế độ thêm nội dung.
2. Ghi một dòng.
3. Đóng tệp qua context manager khi rời khối.

Nhưng lệnh `write` có thể thất bại: không có quyền, đầy đĩa, lỗi thiết bị hoặc tiến trình bị dừng. Đối với dữ liệu quan trọng, còn phải xem **buffering, flush, fsync** và bảo đảm lưu bền vững theo yêu cầu. Việc hàm `write` trả về không tự chứng minh dữ liệu sẽ tồn tại sau mọi loại sự cố nguồn điện hoặc lỗi phần cứng.

### 16.2. Quản lý tài nguyên theo phạm vi

~~~python
def read_notes(path: str) -> str:
    with open(path, encoding="utf-8") as file:
        return file.read()
~~~

`with` giúp quản lý vòng đời tài nguyên mà không phải viết thủ công nhiều nhánh `close()`. Đây là cách kiểm soát **các tác dụng phụ phải hoàn tất khi thoát phạm vi**.

### 16.3. Trạng thái ngoài tiến trình không thể được hiểu bằng biến cục bộ

Một chương trình có thể đặt `sent = True` ngay sau lời gọi gửi thông điệp. Nhưng:

- Hàm gửi có thể chỉ **xếp thông điệp vào buffer cục bộ**.
- Server có thể đã nhận nhưng chưa ghi.
- Phản hồi có thể báo đã nhận nhưng chưa xử lý nghiệp vụ.
- Một timeout có thể xảy ra sau khi server đã thực hiện thao tác.

Vì vậy cần đặc tả chính xác **“đã gửi”, “đã nhận”, “đã commit” và “đã hoàn tất nghiệp vụ”** có nghĩa gì trong từng giao thức.

## 17. Cơ sở dữ liệu: thay đổi trạng thái bền vững theo giao dịch

Trong ứng dụng quản lý khóa học, lệnh:

~~~python
course["remaining_seats"] -= 1
~~~

chỉ cập nhật đối tượng trong **bộ nhớ tiến trình**. Nếu dữ liệu nằm ở CSDL, chương trình còn phải thực hiện một thao tác ghi:

~~~sql
UPDATE courses
SET remaining_seats = remaining_seats - 1
WHERE course_id = :course_id
  AND remaining_seats > 0;
~~~

Điều kiện trong `WHERE` nhằm tránh làm số chỗ còn lại âm khi thao tác cập nhật được CSDL thực hiện với cơ chế đồng thời thích hợp. Ứng dụng phải kiểm tra **số hàng được cập nhật** và xử lý việc tạo bản ghi đăng ký trong **giao dịch** phù hợp.

### 17.1. Một quy trình có thể thất bại giữa chừng

~~~text
1. Kiểm tra điều kiện tiên quyết
2. Giữ một chỗ
3. Tạo bản ghi đăng ký
4. Ghi sự kiện EnrollmentCreated
5. Gửi email
~~~

Nếu bước 3 thất bại sau khi bước 2 đã commit riêng lẻ, hệ thống có thể mất chỗ mà không có đăng ký. Nếu bước 5 thất bại, không nhất thiết nên xóa đăng ký đã thành công.

Thứ tự lệnh **đúng trong mã** không tự tạo ra **tính nguyên tử cho mọi bước**. Cần chọn:

- **Giao dịch CSDL** cho các cập nhật có thể được bao trong cùng một transaction.
- **Transactional outbox** khi cần ghi sự kiện cùng giao dịch rồi phát ra sau.
- **Idempotency/đối soát/bù trừ** cho các thao tác ngoài ranh giới giao dịch.

### 17.2. Kiểm tra trước rồi ghi sau có thể không an toàn

~~~text
Request A đọc seats=1
Request B đọc seats=1
Request A thấy còn chỗ
Request B thấy còn chỗ
Request A đăng ký
Request B đăng ký
~~~

Nếu hai request dựa trên snapshot cũ và cùng ghi thiếu ràng buộc, tổng đăng ký có thể vượt sức chứa. Đây là dạng **TOCTOU (time-of-check to time-of-use)**: điều kiện đúng khi đọc nhưng chưa chắc đúng khi hành động.

Giải pháp liên quan đến **transaction isolation**, cập nhật có điều kiện, ràng buộc duy nhất và khóa phù hợp — không phải chỉ thêm một `if` trong mã Python.

### 17.3. Nhìn SQL như biến đổi trạng thái có hợp đồng

SQL `UPDATE` mô tả **tập hàng cần thay đổi**. CSDL quyết định kế hoạch truy cập và thứ tự thực thi chi tiết theo ngữ nghĩa giao dịch. Điều này kết hợp **phong cách khai báo của câu truy vấn** với **thay đổi trạng thái bền vững**.

Nhận xét quan trọng: **“lập trình khai báo” không đồng nghĩa “không có trạng thái”**.

## 18. Đồng thời: các bước đúng riêng lẻ có thể sai khi xen kẽ

Một chương trình đơn luồng có thể suy luận theo một thứ tự lệnh tuần tự. Nhưng khi có **nhiều luồng/tiến trình**, những bước trên cùng dữ liệu có thể **xen kẽ**.

### 18.1. Lost update

Giả sử `counter = 0`. Hai tác vụ đều muốn tăng 1:

~~~text
Tác vụ A đọc counter=0
Tác vụ B đọc counter=0
Tác vụ A tính 0+1
Tác vụ B tính 0+1
Tác vụ A ghi counter=1
Tác vụ B ghi counter=1
~~~

Kết quả là 1, dù hai thao tác tăng đã được yêu cầu. Đây là **lost update**.

Một biểu thức `counter += 1` không tự đảm bảo cập nhật nguyên tử theo yêu cầu hệ thống. Cần xét ngữ nghĩa runtime, cơ chế đồng bộ, shared memory và ranh giới tiến trình. Không nên dựa vào chi tiết triển khai như GIL của một phiên bản Python để chứng minh an toàn đa luồng tổng quát.

### 18.2. Giữ vùng cập nhật có tính nguyên tử

~~~python
import threading

class SafeCounter:
    def __init__(self):
        self._value = 0
        self._lock = threading.Lock()

    def increment(self) -> None:
        with self._lock:
            self._value += 1

    def get(self) -> int:
        with self._lock:
            return self._value
~~~

Đối với những luồng cùng chia sẻ **một instance `SafeCounter` trong một tiến trình**, khóa bảo vệ vùng đọc–sửa–ghi theo hợp đồng khóa. Nó không đồng bộ dữ liệu giữa **những tiến trình riêng** hoặc những máy khác.

### 18.3. Hệ quả của thay đổi thứ tự

Hai lệnh có thể **giao hoán (commute)** nếu đổi thứ tự không làm thay đổi kết quả quan sát được theo đặc tả.

Ví dụ, cập nhật hai biến độc lập:

~~~python
x = 1
y = 2
x += 1
y += 1
~~~

Khi không có phụ thuộc/tác dụng phụ ẩn, đổi thứ tự hai lệnh tăng có thể giữ kết quả cuối. Nhưng hai lệnh:

~~~python
x = x + 1
y = x * 2
~~~

có quan hệ dữ liệu nên đổi thứ tự có thể làm thay đổi `y`.

Trong hệ thống đồng thời, xác định thao tác **độc lập, có thể giao hoán, hay bắt buộc có thứ tự** là bước quan trọng để lựa chọn khóa, transaction hoặc cơ chế thông điệp.

## 19. Hệ thống phân tán: không có một “trạng thái chung tức thời” đơn giản

Khi một ca sử dụng đi qua **nhiều dịch vụ mạng**, các bước không còn là những lệnh trong một không gian bộ nhớ chung.

~~~text
Enrollment Service
   |
   | tạo đăng ký
   v
Enrollment Database
   |
   | sự kiện EnrollmentCreated
   v
Message Broker
   |
   | chuyển tới consumer
   v
Notification Service
   |
   | gửi thông báo
   v
Email Provider
~~~

Một phần hệ thống có thể đã đổi trạng thái, trong khi phần khác chưa nhận được thông tin.

### 19.1. Mệnh lệnh không đồng nghĩa thực thi toàn cục tức thời

Mã tại một dịch vụ có thể viết:

~~~text
save_enrollment()
publish_event()
~~~

Nhưng sau `save_enrollment`, dịch vụ có thể bị dừng trước `publish_event`. Khi đó dữ liệu đã ghi mà thông điệp chưa phát. Ngược lại, nếu phát sự kiện rồi commit thất bại, consumer có thể xử lý một sự kiện không tương ứng dữ liệu đã lưu.

**Transactional outbox** là một cách đưa việc ghi dữ liệu nghiệp vụ và **ghi ý định phát sự kiện** vào cùng giao dịch, sau đó công bố sự kiện bất đồng bộ.

### 19.2. Thử lại và tính lặp an toàn

Một thông điệp `LessonCompleted(learner-1, L1)` có thể được gửi hoặc nhận nhiều lần. Nếu handler chỉ:

~~~text
completed_count := completed_count + 1
~~~

thì xử lý trùng làm tăng tiến độ sai. Nếu mô hình lưu **tập ID bài hoàn thành** và thao tác thêm bảo đảm **không có bản ghi trùng** theo cặp khóa liên quan, việc xử lý lặp có thể không đổi kết quả nghiệp vụ.

Tuy nhiên, idempotency toàn hệ thống còn phụ thuộc:

- Khóa định danh sự kiện và phạm vi xử lý.
- Ràng buộc duy nhất hoặc ghi nhận đã xử lý.
- Giao dịch giữa lưu trạng thái và ghi dấu đã xử lý.
- Hành vi của những tác dụng phụ ngoài CSDL, như gửi email.

Không nên coi phép `set.add` trong một object RAM là đã bảo đảm xử lý trùng an toàn qua các lần khởi động hoặc nhiều máy.

### 19.3. Trạng thái chưa xác định sau timeout

Nếu client yêu cầu ghi đăng ký và nhận timeout, server **có thể đã commit** nhưng phản hồi bị mất. Do đó “không nhận được kết quả” không suy ra “không thay đổi trạng thái”.

Thiết kế cần cách **tra cứu kết quả**, **idempotency key** hoặc **đối soát**, thay vì thử lại thao tác có tác dụng phụ một cách mù quáng.

## 20. Ngoại lệ, lỗi và tính đúng khi chuyển trạng thái

Một lệnh mệnh lệnh có thể không kết thúc bình thường:

- `IndexError` khi truy cập ngoài danh sách.
- `ValueError` khi đầu vào ngoài miền.
- `OSError` khi ghi tệp thất bại.
- Timeout hoặc lỗi kết nối khi gọi dịch vụ.

Nếu có lỗi sau một số bước đã cập nhật trạng thái, ta phải biết **những thay đổi nào đã xảy ra**.

### 20.1. Thay đổi một phần

~~~python
def update_both_counters(state: dict[str, int]) -> None:
    state["completed"] += 1
    state["certificates"] += 1
~~~

Đoạn trên giả định hai khóa đã tồn tại và có giá trị thích hợp. Nếu khóa `"certificates"` không tồn tại, lệnh thứ hai ném `KeyError` **sau khi `"completed"` đã tăng**. Chương trình có thể nằm ở trạng thái không nhất quán theo bất biến nghiệp vụ.

### 20.2. Kiểm tra trước khi thay đổi, khi có thể

~~~python
def update_both_counters(state: dict[str, int]) -> None:
    if "completed" not in state or "certificates" not in state:
        raise ValueError("Thiếu trường bắt buộc")

    new_completed = state["completed"] + 1
    new_certificates = state["certificates"] + 1

    state["completed"] = new_completed
    state["certificates"] = new_certificates
~~~

Phiên bản này **giảm** khả năng lỗi do thiếu khóa xuất hiện sau bước cập nhật đầu. Nhưng nó **không biến hai phép gán dict thành một giao dịch nguyên tử**, và không bảo vệ trước mọi ngoại lệ, custom object hoặc truy cập đồng thời. Với bất biến quan trọng, phải dùng mô hình trạng thái và cơ chế cập nhật phù hợp.

### 20.3. Dọn dẹp tài nguyên

~~~python
def load_first_line(path: str) -> str:
    with open(path, encoding="utf-8") as file:
        return file.readline()
~~~

Context manager là cách thể hiện **bước dọn dẹp bắt buộc** ngay cả khi đường chạy có ngoại lệ. Với tài nguyên khác có thể dùng `try/finally`. Không nên dùng `finally: return ...` vì có thể làm mất ngoại lệ đang được truyền.

### 20.4. Đường thành công và đường thất bại là hai phần của đặc tả

Đối với thao tác `register()` cần phân biệt:

~~~text
SUCCESS:
  Đăng ký đã commit.

BUSINESS_REJECTED:
  Chưa đủ điều kiện hoặc hết chỗ, không tạo đăng ký.

INFRASTRUCTURE_FAILURE:
  Không thể hoàn tất do hạ tầng, cần xác định tác dụng phụ.

UNKNOWN_AFTER_TIMEOUT:
  Chưa biết thao tác đã commit chưa.
~~~

Nếu hàm trả `True` ngay khi **đã gửi request**, người gọi có thể hiểu sai là **đã đăng ký thành công**. Đặc tả cần nêu chính xác **mốc trạng thái** mà kết quả xác nhận.

## 21. Chi phí tính toán: đếm thao tác thay đổi trạng thái

Trong phân tích thuật toán, một chương trình mệnh lệnh thường được xem như chuỗi các phép đọc, so sánh, gán, cập nhật và thao tác cấu trúc dữ liệu.

### 21.1. Một vòng lặp tuyến tính

~~~python
def count_even(values: list[int]) -> int:
    count = 0
    for value in values:
        if value % 2 == 0:
            count += 1
    return count
~~~

Với \(n\) phần tử và giả thiết phép toán số nguyên trên kích thước từ máy có chi phí \(O(1)\), mỗi phần tử được xử lý một lần:

\[
T(n)=\Theta(n),\qquad S_{\mathrm{aux}}(n)=O(1).
\]

Nếu số nguyên có kích thước bit rất lớn, cần tính thêm chi phí toán học của `%`; kết luận hằng số cho mỗi phần tử chỉ là giả thiết của mô hình chi phí.

### 21.2. Hai vòng lặp lồng nhau

~~~python
def count_equal_pairs(values: list[int]) -> int:
    pairs = 0
    for i in range(len(values)):
        for j in range(i + 1, len(values)):
            if values[i] == values[j]:
                pairs += 1
    return pairs
~~~

Số cặp được xem là:

\[
\sum_{i=0}^{n-1}(n-i-1)
=\frac{n(n-1)}{2}
=\Theta(n^2).
\]

Nếu phép so sánh phần tử có chi phí hằng và truy cập danh sách theo chỉ số là \(O(1)\), thuật toán tốn \(\Theta(n^2)\) thời gian và \(O(1)\) bộ nhớ phụ ngoài dữ liệu đầu vào.

### 21.3. Cập nhật tại chỗ không nhất thiết là \(O(1)\)

| Thao tác Python | Chi phí thường gặp | Ghi chú |
| --- | --- | --- |
| `values[i] = x` | \(O(1)\) | Với chỉ số hợp lệ của list |
| `values.append(x)` | \(O(1)\) khấu hao | Đôi khi phải mở rộng mảng |
| `values.insert(0, x)` | \(O(n)\) | Phải dịch chuyển các tham chiếu |
| `values.pop()` | Thường \(O(1)\) | Lấy phần tử cuối |
| `values.pop(0)` | \(O(n)\) | Dịch chuyển các phần tử còn lại |
| `key in some_set` | Kỳ vọng thường \(O(1)\) | Phụ thuộc hash, kích thước khóa và dữ liệu |
| `list(values)` | \(O(n)\) | Sao chép cấu trúc ngoài, không sao chép sâu |

Một dòng mã có thể đắt: **đếm số dòng không thay thế phân tích số bước và thao tác dữ liệu**.

### 21.4. Bộ nhớ trạng thái và bộ nhớ lịch sử

Một vòng lặp có thể giữ **một trạng thái tích lũy \(O(1)\)** mà không lưu mọi trạng thái cũ. Ngược lại, nếu ghi toàn bộ snapshot sau mỗi bước trên một mảng dài \(n\), bộ nhớ có thể tăng rất nhanh.

Lập vết để gỡ lỗi và lưu lịch sử phục vụ Undo là **yêu cầu khác** so với bộ nhớ cần thiết để tính kết quả cuối.

## 22. Kiểm thử chương trình mệnh lệnh theo chuyển trạng thái

Một bài kiểm thử tốt không chỉ xác nhận **giá trị trả về**, mà còn kiểm tra **trạng thái sau thao tác** và **những trạng thái không được phép xuất hiện**.

### 22.1. Kiểm tra trước/sau của `CourseProgress`

~~~python
progress = CourseProgress({"L1", "L2"})

assert progress.completed_count() == 0
assert progress.complete("L1") is True
assert progress.completed_count() == 1

assert progress.complete("L1") is False
assert progress.completed_count() == 1

try:
    progress.complete("UNKNOWN")
except ValueError:
    pass
else:
    raise AssertionError("Phải từ chối bài học không hợp lệ")

assert progress.completed_ids() == frozenset({"L1"})
~~~

Kiểm thử xác nhận **lệnh thất bại không được làm tăng số bài hoàn thành** theo hợp đồng của lớp minh họa.

### 22.2. Kiểm thử các chuỗi lệnh, không chỉ một lệnh

Nhiều lỗi chỉ xuất hiện sau **một chuỗi** thao tác:

~~~text
complete(L1)
complete(L1)
complete(L2)
complete(UNKNOWN)
query_progress()
~~~

Nếu quy tắc là mỗi bài học chỉ tính một lần và ID không hợp lệ không được thêm vào, kết quả cuối phải giữ \(C=\{L1,L2\}\). Các kiểm thử theo chuỗi trạng thái rất quan trọng đối với **workflow, protocol và cấu trúc dữ liệu mutable**.

### 22.3. Kiểm thử bất biến như thuộc tính

Với mọi chuỗi ID hợp lệ, ta có thể kiểm tra:

\[
C\subseteq L,\qquad
0\le |C|\le |L|.
\]

Nếu \(L\ne\varnothing\):

\[
0\le \operatorname{completion\_rate}\le1.
\]

Đó là **property-based testing** ở mức ý tưởng: sinh nhiều trình tự hành động rồi kiểm tra bất biến sau mỗi bước. Bộ sinh không thay thế chứng minh tổng quát, nhưng giúp tìm những chuỗi trạng thái khó nhìn thấy bằng vài ví dụ tay.

### 22.4. Kiểm thử đồng thời khác kiểm thử đơn luồng

Đoạn `CourseProgress` đúng trên một tiến trình đơn luồng theo các giả thiết của mô hình chưa chứng minh an toàn khi hai request đồng thời:

- Hai tác vụ có thể kiểm tra **chưa tồn tại ID** cùng lúc.
- Các thao tác có thể xen kẽ khi có chia sẻ trạng thái.
- Nhiều tiến trình có thể có **hai bản sao tiến độ RAM khác nhau**.

Muốn khẳng định an toàn hệ thống cần kiểm thử và thiết kế cho **shared memory, giao dịch CSDL hoặc giao thức phân tán thực tế**.

### 22.5. Thử tại những ranh giới dễ sai

Với vòng lặp hoặc phép chuyển trạng thái, nên thử:

- Dữ liệu rỗng, một phần tử, nhiều phần tử.
- Giá trị đúng bằng ngưỡng, ngay dưới và ngay trên ngưỡng.
- Lệnh lặp lại nhiều lần.
- Lệnh không hợp lệ ở trạng thái đầu và trạng thái cuối.
- Ngoại lệ sau một vài bước cập nhật.
- Timeout khi thao tác từ xa có thể đã commit.

Một ca kiểm thử có thể đi qua tất cả nhánh `if` nhưng vẫn bỏ sót **thứ tự các bước cập nhật** hoặc **một đường lỗi sau khi đã sửa dữ liệu**.

## 23. Lỗi tư duy và phản mẫu khi lập trình mệnh lệnh

| Lỗi thường gặp | Ví dụ | Hậu quả | Cách suy nghĩ đúng |
| --- | --- | --- | --- |
| Nhầm phép gán với đẳng thức | `x = x + 1` bị hiểu là phương trình | Khó lập vết trạng thái | Phân biệt giá trị trước và sau |
| Quên cập nhật điều kiện lặp | `while count < 10` mà `count` không đổi | Vòng lặp không dừng | Xác định variant giảm hoặc tiến triển |
| Dùng biến toàn cục mutable khắp nơi | Hàm âm thầm tăng `global_count` | Kết quả phụ thuộc thứ tự gọi | Giới hạn chủ sở hữu trạng thái |
| Nhầm gán tham chiếu với sao chép | `b = a` với list | Sửa `a` làm `b` thay đổi | Phân biệt tên, tham chiếu, đối tượng |
| Sửa đầu vào nhưng hàm không công bố | `sort_in_place(values)` bị gọi như hàm thuần | Tác dụng phụ ngoài mong đợi | Đặt tên và nêu hậu điều kiện |
| Cập nhật nhiều biến mà không bảo toàn bất biến | Tăng count rồi lỗi trước bước ghi event | Trạng thái không nhất quán | Thiết kế transaction hoặc phép chuyển |
| Đổi thứ tự lệnh có phụ thuộc dữ liệu | Ghi `y=x*2` trước khi tăng x | Kết quả sai | Phân tích quan hệ dữ liệu |
| Trộn logic nghiệp vụ với I/O | Hàm tính điểm tự gửi email | Khó kiểm thử, khó khôi phục | Tách tính toán và thực thi tác dụng phụ |
| Chỉ kiểm tra kết quả cuối | Không kiểm tra trạng thái trung gian bất hợp lệ | Bỏ sót lỗi workflow | Dùng bất biến và kiểm thử theo chuỗi |
| Tin rằng `if seats>0` bảo vệ đồng thời | Hai request cùng giữ chỗ cuối | Vượt sức chứa | Cập nhật có điều kiện nguyên tử |
| Tin timeout nghĩa là chưa ghi | Retry tạo hai đăng ký | Trùng tác dụng phụ | Idempotency, đối soát trạng thái |
| Tưởng mã mệnh lệnh là luôn nhanh | Dùng `insert(0)` trong vòng lặp | Độ phức tạp xấu | Phân tích thao tác thực |
| Tưởng mã khai báo không thay đổi trạng thái | `UPDATE` trong SQL | Hiểu sai tác dụng phụ | Phân biệt cách diễn đạt với hiệu ứng |

### 23.1. Cách cải thiện một hàm nhiều trạng thái

Nếu gặp một hàm dài chứa nhiều phép gán và I/O:

1. Liệt kê **những trạng thái nó đọc và có thể sửa**.
2. Viết tiền điều kiện, kết quả và đường thất bại.
3. Tách các phép **tính toán thuần** có thể.
4. Giới hạn cập nhật mutable trong một **phạm vi sở hữu**.
5. Nhóm những bước cần cùng thành công vào một giao dịch hoặc cơ chế bù trừ thích hợp.
6. Đưa nhật ký, email và API ngoài vào ranh giới I/O rõ.
7. Viết test theo cả **chuỗi chuyển trạng thái** và bất biến.
8. Đo hiệu năng sau khi bảo đảm hành vi đúng.

Việc refactor không nên đồng thời tự ý đổi cả **quy tắc nghiệp vụ, thứ tự hiệu ứng và công nghệ lưu trữ** mà thiếu kiểm thử hồi quy. Trong chương trình mệnh lệnh, **thứ tự tác dụng phụ** chính là một phần hành vi có thể quan sát.

## 24. Bài tập thực hành có hướng dẫn giải

### Bài 1 — Lập vết một biến

**Đề:** Từ `x = 4`, thực hiện `x += 3`, `x *= 2`, `x -= 5`. Kết quả?

**Gợi ý giải:** 4 → 7 → 14 → 9. Thứ tự quan trọng: nhân trước cộng sẽ cho kết quả khác.

### Bài 2 — Gán và đẳng thức

**Đề:** Vì sao `count = count + 1` hợp lệ trong Python nhưng không thể xem là một phương trình số học?

**Gợi ý giải:** `=` là **phép gán**. Vế phải đọc giá trị cũ, tính cộng 1 rồi gán giá trị mới cho tên `count`. Ký hiệu toán học nên dùng `count_after = count_before + 1`.

### Bài 3 — Trình tự hai lệnh

**Đề:** Với `x=5, y=0`, hãy so sánh:

~~~python
x += 1
y = x * 2
~~~

và:

~~~python
y = x * 2
x += 1
~~~

**Gợi ý giải:** cách đầu cho `x=6, y=12`; cách sau cho `x=6, y=10`. Kết quả `y` phụ thuộc **thứ tự đọc trạng thái của `x`**.

### Bài 4 — Tính tổng bằng vòng lặp

**Đề:** Viết hàm tính tổng các số chẵn trong danh sách bằng một vòng `for`.

**Gợi ý giải:**

~~~python
def sum_even(values: list[int]) -> int:
    total = 0
    for value in values:
        if value % 2 == 0:
            total += value
    return total

assert sum_even([1, 2, 4, 5]) == 6
~~~

Bất biến: sau khi xử lý một tiền tố, `total` bằng tổng **các số chẵn trong tiền tố đó**.

### Bài 5 — Bất biến tổng tiền tố

**Đề:** Với hàm `total_of` ở phần 6, phát biểu bất biến khi `index=i`.

**Gợi ý giải:** `total` bằng tổng `values[0]` đến `values[i-1]` và \(0\le i\le n\). Khi vòng lặp dừng tại \(i=n\), tổng bao phủ toàn bộ danh sách.

### Bài 6 — Chứng minh tính dừng

**Đề:** Vì sao vòng lặp `while remaining > 0: remaining -= 1` dừng nếu ban đầu `remaining` là số nguyên không âm?

**Gợi ý giải:** chọn variant `remaining`, là số nguyên không âm; mỗi lần lặp nó giảm 1 và không thể giảm vô hạn trong tập số nguyên không âm. Nếu ban đầu bằng 0, vòng lặp không chạy.

### Bài 7 — Aliasing

**Đề:** Sau:

~~~python
a = [1]
b = a
a.append(2)
a = [9]
~~~

Giá trị `a` và `b` là gì?

**Gợi ý giải:** `a == [9]`, `b == [1, 2]`. `append` sửa list mà `b` cùng tham chiếu; phép gán sau chỉ chuyển `a` sang một list mới.

### Bài 8 — Tính idempotent của phép đánh dấu hoàn thành

**Đề:** Trong ví dụ `CourseProgress`, vì sao gọi `complete("L1")` hai lần không làm số bài hoàn thành tăng hai lần?

**Gợi ý giải:** trạng thái là **tập ID**; phép thêm lại ID đã có không làm tập thay đổi. Hàm còn kiểm tra ID đã tồn tại trước khi `add`. Đây là idempotency ở mức object, **chưa đủ** cho nhiều tiến trình/CSDL.

### Bài 9 — Phân biệt thay đổi trạng thái và trả giá trị

**Đề:** Hàm `next_status(current, action)` trả một `LessonStatus` mới nhưng không tự sửa dữ liệu. Nó có thể được dùng trong chương trình mệnh lệnh không?

**Gợi ý giải:** có. Người gọi viết `status = next_status(status, "publish")`; phần tính trạng thái thuần được kết hợp với **phép gán mệnh lệnh** tại nơi sở hữu trạng thái.

### Bài 10 — Trường hợp lỗi giữa hai cập nhật

**Đề:** Một hàm tăng `state["completed"]` rồi mới truy cập `state["certificates"]`. Nếu khóa thứ hai không tồn tại thì sao?

**Gợi ý giải:** có thể ném `KeyError` sau khi trường đầu đã tăng, để lại **thay đổi một phần**. Cần validate dữ liệu và dùng cơ chế cập nhật bảo toàn bất biến; riêng việc validate trước không tạo nguyên tử khi đồng thời.

### Bài 11 — Vòng lặp và độ phức tạp

**Đề:** Hàm đếm mọi cặp bằng nhau với hai vòng lặp theo `i<j` có độ phức tạp nào?

**Gợi ý giải:** số cặp \(n(n-1)/2\), nên thời gian \(\Theta(n^2)\) với phép so bằng nhau \(O(1)\). Bộ nhớ phụ có thể \(O(1)\) nếu chỉ giữ bộ đếm.

### Bài 12 — Chương trình mệnh lệnh hay khai báo?

**Đề:** So sánh vòng `for` lọc điểm lớn hơn 50 và truy vấn `SELECT ... WHERE score > 50`.

**Gợi ý giải:** vòng `for` mô tả cụ thể bước đọc và thêm kết quả; truy vấn SQL mô tả **điều kiện lấy dữ liệu**, để DBMS chọn kế hoạch thực thi. Cả hai có thể cho cùng tập kết quả nếu dữ liệu và ngữ nghĩa được đối chiếu đúng.

### Bài 13 — Đồng thời và tăng bộ đếm

**Đề:** Hai tác vụ cùng đọc `counter=0` rồi cùng ghi `counter=1`. Vì sao kết quả sai nếu cần tăng hai lần?

**Gợi ý giải:** **lost update** do hai phép đọc–sửa–ghi xen kẽ. Cần đồng bộ hoặc phép cập nhật nguyên tử ở nơi lưu trữ có thẩm quyền. Cộng 1 bằng một dòng mã không tự giải quyết vấn đề.

### Bài 14 — Đăng ký khóa học hết chỗ

**Đề:** Vì sao `if seats > 0: seats -= 1` trong hai tiến trình không tự bảo đảm không vượt sức chứa?

**Gợi ý giải:** mỗi tiến trình có thể kiểm tra một snapshot cũ. Cần ràng buộc và cập nhật có điều kiện **tại CSDL**, kiểm tra số hàng cập nhật, đồng thời xử lý tạo đăng ký bằng giao dịch phù hợp.

### Bài 15 — Timeout sau thao tác ghi

**Đề:** Client không nhận phản hồi sau khi gọi API tạo đăng ký. Có thể kết luận đăng ký chưa tồn tại không?

**Gợi ý giải:** không. Server có thể đã commit và mất phản hồi. Cần idempotency key, tra cứu hoặc đối soát theo hợp đồng thay vì thử lại mù quáng.

### Bài 16 — Bảo toàn hợp đồng khi refactor

**Đề:** Một hàm vừa tính điểm vừa gửi email. Sau khi tách, email được gửi **trước khi** kết quả được commit vào CSDL. Có thể phát sinh vấn đề gì?

**Gợi ý giải:** người học có thể nhận email báo hoàn thành dù giao dịch lưu điểm sau đó thất bại. Cần xác định mốc phát thông báo phù hợp và cơ chế đáng tin như transactional outbox nếu cần; tách hàm không tự tạo bảo đảm giao dịch.

### Bài 17 — Chứng minh một chuyển trạng thái

**Đề:** Nếu \(C\subseteq L\), và `complete(x)` chỉ thêm \(x\) khi \(x\in L\), chứng minh trạng thái sau vẫn là tập con của \(L\).

**Gợi ý giải:** nếu \(x\in L\), \(C'=C\cup\{x\}\subseteq L\). Nếu \(x\notin L\), hàm từ chối và \(C'=C\subseteq L\). Vì vậy bất biến được bảo toàn.

### Bài 18 — Phân tích phụ thuộc thứ tự

**Đề:** Khi nào hai lệnh cập nhật hai biến khác nhau có thể đổi thứ tự mà không đổi kết quả?

**Gợi ý giải:** khi không có phụ thuộc đọc–ghi, không có tác dụng phụ chồng lấn hoặc quan sát thứ tự theo đặc tả, và không có ngoại lệ/tương tác đồng thời làm thay đổi kết quả. Cần xét **hành vi quan sát được**, không chỉ việc tên biến khác nhau.

## 25. Checklist tư duy khi viết chương trình mệnh lệnh

~~~text
[ ] Tôi biết những phần nào thuộc trạng thái chương trình.
[ ] Tôi phân biệt tên biến, đối tượng mutable và tài nguyên ngoài.
[ ] Tôi biết mỗi lệnh đọc trạng thái nào và ghi trạng thái nào.
[ ] Tôi đã xác định thứ tự các lệnh có bắt buộc không.
[ ] Tôi không nhầm phép gán với đẳng thức toán học.
[ ] Tôi hiểu khi nào += có thể sửa đối tượng tại chỗ.
[ ] Tôi kiểm soát phạm vi và người sở hữu trạng thái mutable.
[ ] Tôi có tiền điều kiện và hậu điều kiện cho hàm quan trọng.
[ ] Tôi phát biểu được bất biến vòng lặp khi cần chứng minh.
[ ] Tôi có lý do bảo đảm vòng lặp kết thúc.
[ ] Tôi đã xét đầu vào rỗng, trường hợp biên và dữ liệu không hợp lệ.
[ ] Tôi phân biệt query với command và nêu rõ tác dụng phụ.
[ ] Tôi không sửa đầu vào ngoài hợp đồng đã công bố.
[ ] Tôi kiểm tra trạng thái sau cả thành công và thất bại.
[ ] Tôi không giả định nhiều phép gán là một giao dịch nguyên tử.
[ ] Tôi có chính sách đồng thời nếu nhiều luồng cùng sửa dữ liệu.
[ ] Tôi không nhầm trạng thái RAM với dữ liệu đã commit ở CSDL.
[ ] Tôi không coi timeout là bằng chứng chưa có tác dụng phụ.
[ ] Tôi kiểm thử chuỗi lệnh và bất biến, không chỉ giá trị cuối.
[ ] Tôi phân tích độ phức tạp theo thao tác, không theo số dòng.
[ ] Tôi kết hợp phong cách khác khi nó làm đặc tả rõ hơn.
~~~

**Kết luận:** Lập trình mệnh lệnh là cách diễn đạt tính toán bằng **những bước có thứ tự làm trạng thái thay đổi**. Ba công cụ nền tảng là **tuần tự, rẽ nhánh và lặp**; phép gán, hàm, đối tượng mutable và I/O cho phép xây dựng những chương trình thực hiện công việc thực tế. Muốn hiểu một thuật toán, hãy theo dõi **trạng thái trước–sau**, phát biểu **bất biến**, chứng minh **tính dừng** và tính **đúng trên mọi đường đi hợp lệ**.

Khi kết nối với hệ điều hành, mạng và cơ sở dữ liệu, một bước “gán giá trị” trong mã không còn đủ để mô tả mọi hiệu ứng: dữ liệu có thể được chia sẻ, cập nhật đồng thời, ghi một phần hoặc đã commit trước khi nhận timeout. Vì vậy, thiết kế mệnh lệnh đáng tin cần **quyền sở hữu trạng thái rõ ràng, ranh giới tác dụng phụ có hợp đồng, giao dịch hoặc đồng bộ phù hợp và kiểm thử theo chuỗi chuyển trạng thái**. Hiểu sâu những điều đó giúp ta lựa chọn và kết hợp phong cách lập trình theo đúng bài toán — thay vì chỉ chọn một cách viết ngắn dòng hơn.
