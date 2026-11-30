# Ngăn xếp lời gọi, khung hàm và dữ liệu cục bộ

Khi chương trình đang thực hiện hàm A, hàm A gọi B và B lại gọi C, hệ thống phải nhớ **lời gọi nào đang chạy**, **nơi nào cần tiếp tục sau khi C trả kết quả**, cũng như các tham số và biến cục bộ của từng lần gọi. Chỉ một định nghĩa hàm được viết trong mã nguồn vẫn có thể có nhiều **lần kích hoạt** khác nhau, nhất là trong đệ quy.

**Ngăn xếp lời gọi (call stack)** là mô hình giúp hiểu việc quản lý các lần gọi đang hoạt động. Mỗi lần gọi có một **khung hàm (stack frame/activation record)** chứa hoặc đại diện thông tin cần thiết để thực thi và quay lại. Với lời gọi đồng bộ thông thường, các khung vào và ra theo quy tắc **vào sau, ra trước (LIFO)**.

Cần phân biệt **mô hình khái niệm** với **bố trí bộ nhớ thực tế**. Trong ngôn ngữ biên dịch như C, một phần dữ liệu cục bộ và thông tin gọi có thể được đặt trên ngăn xếp máy, nhưng trình biên dịch có thể tối ưu chúng vào thanh ghi hoặc vùng khác. Trong Python, tên cục bộ thường gắn với **tham chiếu tới đối tượng** do runtime quản lý; không thể kết luận mọi đối tượng cục bộ đều nằm trên native stack.

Bài thuộc chương **Chương trình và bộ nhớ** của **COMPUTER_SCIENCE_FUNDAMENTALS**, kết nối tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp với việc chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và những bài toán thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích lý do cần ngăn xếp lời gọi và quy tắc **LIFO**.
2. Phân biệt **định nghĩa hàm** và **một lần gọi/kích hoạt hàm**.
3. Mô tả thành phần khái niệm của **khung hàm**, gồm tham số, trạng thái cục bộ và vị trí tiếp tục.
4. Vẽ được call stack ở một thời điểm cụ thể và truy vết kết quả khi hàm trả về.
5. Phân biệt **phạm vi tên (scope)** với **thời gian sống của đối tượng (lifetime)**.
6. Hiểu cách truyền tham số trong Python, sự khác biệt giữa **gán lại tên** và **thay đổi đối tượng mutable**.
7. Phân biệt call stack, **heap bộ nhớ động** và **stack tường minh** do lập trình viên tạo.
8. Phân tích **độ sâu đệ quy**, số lời gọi và bộ nhớ khung hàm.
9. Giải thích **stack unwinding** khi ngoại lệ truyền qua nhiều lời gọi.
10. Hiểu tác động của **closure, generator, async/await và thread** tới ngữ cảnh thực thi.
11. Dùng traceback và kiểm thử để xác định dữ liệu sai xuất hiện ở bước nào.
12. Chọn đệ quy, vòng lặp hoặc stack tường minh phù hợp với giới hạn tài nguyên.

## 2. Tại sao chương trình phải nhớ nơi quay về?

Xét chương trình:

~~~python
def square(x):
    return x * x

def add_then_square(a, b):
    total = a + b
    return square(total)

def main():
    result = add_then_square(2, 3)
    print(result)

if __name__ == "__main__":
    main()
~~~

Kết quả:

~~~text
25
~~~

Luồng thực hiện:

~~~mermaid
flowchart TD
    A["main()"] --> B["add_then_square(2, 3)"]
    B --> C["square(5)"]
    C --> D["Trả 25 cho add_then_square"]
    D --> E["Trả 25 cho main"]
    E --> F["print(25)"]
~~~

Trong khi **square(5)** chạy, **add_then_square** đang chờ nó trả kết quả; **main** lại đang chờ **add_then_square**. Muốn tiếp tục đúng, runtime phải giữ trạng thái của hai lời gọi chưa hoàn tất.

### 2.1. Định nghĩa hàm khác với lần gọi

**square** là định nghĩa của một hàm. **square(5)** là một lần kích hoạt cụ thể.

Nếu gọi **square(2)** rồi **square(3)**, đó là hai lần kích hoạt khác nhau. Khi đệ quy, cùng định nghĩa **factorial** có thể có nhiều lần kích hoạt đang chờ nhau, với tham số n khác nhau.

## 3. Call stack và nguyên tắc LIFO

**Stack** là một cấu trúc dữ liệu có thao tác:

- **Push:** đưa phần tử lên đỉnh.
- **Pop:** lấy phần tử đỉnh ra.
- **Peek/top:** xem phần tử đỉnh mà không loại.

**Call stack** áp dụng cách tổ chức tương tự cho **ngữ cảnh của những lời gọi đang hoạt động**.

~~~text
           ĐỈNH CALL STACK (mô hình logic)
        +----------------------------+
        | square(x = 5)              |
        +----------------------------+
        | add_then_square(a=2,b=3)   |
        | total = 5                  |
        +----------------------------+
        | main(): chờ kết quả        |
        +----------------------------+
           ĐÁY PHẦN MINH HỌA
~~~

Khi gọi **square**, một khung mới được đưa lên. Khi **square** trả kết quả, ngữ cảnh của nó được kết thúc và lời gọi **add_then_square** tiếp tục. Sau đó lời gọi này trả về **main**.

Hình minh họa không tuyên bố stack trong bộ nhớ tiến trình luôn có **đỉnh ở địa chỉ cao hơn**; cách hiển thị chỉ giúp nhận diện thứ tự hoạt động.

## 4. Khung hàm (activation record) gồm những gì?

Một khung hàm là trạng thái gắn với **một lần thực thi**. Thành phần khái niệm có thể bao gồm:

| Thành phần | Chức năng |
| --- | --- |
| **Tham số** | Các đối số của lần gọi hiện tại |
| **Tên/giá trị cục bộ** | Dữ liệu cần thiết trong phạm vi hàm |
| **Vị trí tiếp tục** | Nơi điều khiển quay lại sau khi lời gọi hoàn tất |
| **Thông tin caller** | Phục hồi ngữ cảnh gọi trước đó |
| **Giá trị trung gian** | Dữ liệu phục vụ biểu thức và câu lệnh |
| **Trạng thái runtime** | Thông tin ngoại lệ, máy ảo, gỡ lỗi hoặc tối ưu |

Không phải mọi thành phần đều nằm ở một khối nhớ liền nhau. **Calling convention (ABI)** có thể truyền đối số và kết quả qua thanh ghi; trình biên dịch có thể bỏ một số biến hoặc giữ chúng trong thanh ghi.

### 4.1. Một định nghĩa, nhiều khung

~~~python
def greeting(name):
    message = "Xin chao " + name
    return message

a = greeting("Lan")
b = greeting("Minh")
~~~

Hai lời gọi có các giá trị tham số và biến cục bộ riêng. Không có quy tắc cho rằng **message** của lần gọi đầu tự động trở thành biến của lần gọi sau.

## 5. Truy vết ngăn xếp theo từng thời điểm

Với chương trình ở Mục 2:

| Thời điểm | Khung đang hoạt động (đáy → đỉnh) | Điều đang xảy ra |
| --- | --- | --- |
| T1 | main | Chuẩn bị gọi add_then_square |
| T2 | main → add_then_square | a=2, b=3, total=5 |
| T3 | main → add_then_square → square | x=5; square tính 25 |
| T4 | main → add_then_square | square vừa trả 25 |
| T5 | main | add_then_square vừa trả 25 |
| T6 | Không còn các khung trên | main đã hoàn tất |

### 5.1. Từng giá trị đi qua đâu?

- **a, b và total** thuộc lần gọi add_then_square.
- **x** thuộc lần gọi square.
- Sau khi square trả 25, kết quả được chuyển cho biểu thức **return square(total)**.
- Sau khi add_then_square trả 25, tên **result** trong main được gắn với kết quả.
- **main** sau đó gọi print.

Điều người học cần quan sát là **một lời gọi tạm dừng không mất các tên cục bộ cần thiết khi lời gọi con chạy**.

## 6. Return và vị trí tiếp tục thực thi

~~~python
def multiply(a, b):
    return a * b

def calculate():
    x = 10
    y = multiply(x, 3)
    z = y + 4
    return z

print(calculate())  # 34
~~~

Khi multiply đang chạy, calculate phải **chờ kết quả** trước khi biết y bằng bao nhiêu. Sau khi multiply trả 30, calculate tiếp tục tại phép gán y, rồi tính z=34.

### 6.1. Hai ý nghĩa của return

Một câu lệnh **return** thông thường:

1. Cung cấp giá trị cho biểu thức gọi hàm.
2. Kết thúc lần gọi hiện tại, chuyển điều khiển về nơi gọi.

Nếu không có return tường minh, một hàm Python trả **None**:

~~~python
def display_total(total):
    print(total)

result = display_total(42)
print(result)  # None
~~~

**print** tạo tác dụng phụ ghi đầu ra, không thay thế **return**.

### 6.2. Vị trí lưu giá trị trả về là chi tiết triển khai

Với mã máy, kết quả có thể truyền qua thanh ghi hoặc vùng nhớ cụ thể theo ABI. Hình minh họa “giá trị đi từ khung con lên khung cha” là **mô hình logic**, không phải mô tả vị trí vật lý của từng byte.

## 7. Scope: dữ liệu cục bộ được nhìn thấy ở đâu?

~~~python
def calculate_total(scores):
    total = 0
    for score in scores:
        total += score
    return total

print(calculate_total([10, 20]))  # 30

# print(total)  # NameError ở phạm vi ngoài hàm.
~~~

**total** là tên cục bộ trong calculate_total. Ở ngoài hàm, tên đó không tự có nghĩa.

### 7.1. Scope và lifetime khác nhau

- **Scope (phạm vi):** vùng mã nguồn trong đó một tên có thể được phân giải theo quy tắc của ngôn ngữ.
- **Lifetime (thời gian tồn tại):** thời gian một đối tượng, giá trị hoặc ngữ cảnh thực thi còn sống trong runtime.

Một tên có phạm vi cục bộ vẫn có thể **trỏ đến đối tượng sống sau khi hàm đã kết thúc**.

### 7.2. Mỗi lần gọi có các binding riêng

~~~python
def add_one(value):
    result = value + 1
    return result

first = add_one(5)
second = add_one(10)
~~~

Hai lần gọi tạo hai kết quả 6 và 11. Một lần gọi không dùng chung tên cục bộ **result** với lần kia theo nghĩa cùng một binding của lần kích hoạt.

## 8. Tham số và dữ liệu của một lần gọi

~~~python
def is_passing(score, threshold):
    return score >= threshold

a = is_passing(80, 70)
b = is_passing(60, 70)
~~~

Hai lần gọi có bộ tham số riêng. Lựa chọn ngưỡng được truyền rõ ràng; không cần đọc một biến toàn cục có thể thay đổi bất ngờ.

### 8.1. Các ngôn ngữ truyền tham số khác nhau

- **C:** tham số thông thường được truyền theo giá trị; một **con trỏ** cũng là một giá trị được truyền, từ đó có thể truy cập đối tượng qua con trỏ.
- **Python:** tên tham số được gắn với **đối tượng nhận được từ nơi gọi**, thường gọi là *call by sharing*.
- Một số ngôn ngữ hỗ trợ tham số theo tham chiếu hoặc đầu ra với ngữ nghĩa khác.

Vì thế, câu “hàm luôn sao chép toàn bộ dữ liệu đầu vào” là không chính xác.

### 8.2. Đơn vị và bất biến dữ liệu

Một hàm nhận **timeout_seconds** không nên được truyền giá trị mili giây mà không chuyển đổi. Dù đều là số, ý nghĩa nghiệp vụ khác nhau. Hợp đồng hàm cần nêu **kiểu, đơn vị, miền giá trị và tác dụng phụ**.

## 9. Python: gán lại tên và thay đổi đối tượng mutable

### 9.1. Gán lại tham số

~~~python
def increase(value):
    value = value + 1
    return value

number = 10
new_number = increase(number)

print(number)       # 10
print(new_number)   # 11
~~~

Việc gán lại tên **value** trong hàm không gán lại tên **number** của nơi gọi.

### 9.2. Sửa đối tượng dùng chung

~~~python
def append_score(scores):
    scores.append(90)

original_scores = [70, 80]
append_score(original_scores)

print(original_scores)  # [70, 80, 90]
~~~

Tham số **scores** và tên **original_scores** cùng tham chiếu một đối tượng list. **append** sửa list nên kết quả được quan sát ở cả hai nơi.

### 9.3. Sơ đồ tham chiếu

~~~mermaid
flowchart LR
    Caller["original_scores (caller)"] --> L["List [70, 80]"]
    Callee["scores (callee)"] --> L
~~~

Sơ đồ cho thấy **hai tên khác nhau, một đối tượng**. Khi list được thay đổi, không có yêu cầu phải gán lại tên ở caller.

### 9.4. Copy để tránh thay đổi ngoài ý muốn

~~~python
def with_new_score(scores, score):
    copied = scores.copy()
    copied.append(score)
    return copied

a = [70, 80]
b = with_new_score(a, 90)

print(a)  # [70, 80]
print(b)  # [70, 80, 90]
~~~

Bản sao dùng **O(n)** thời gian và bộ nhớ cho n phần tử. **list.copy** là sao chép nông: các đối tượng lồng bên trong vẫn có thể được chia sẻ.

## 10. Tên cục bộ biến mất nhưng đối tượng có thể còn sống

~~~python
def build_scores():
    scores = [75, 80, 90]
    return scores

saved_scores = build_scores()
print(saved_scores)  # [75, 80, 90]
~~~

Sau khi build_scores trả về, ngữ cảnh gọi ấy không còn hoạt động. Nhưng list có một tham chiếu ở **saved_scores**, nên vẫn có thể sử dụng.

**Không được suy ra rằng mọi dữ liệu được tạo trong hàm đều bị hủy khi khung hàm kết thúc.**

### 10.1. Alias

~~~python
first = {"score": 80}
second = first
second["score"] = 95

print(first["score"])  # 95
~~~

Cả hai tên cùng tham chiếu dictionary; thay đổi qua **second** cũng xuất hiện khi đọc qua **first**.

### 10.2. Thu gom bộ nhớ

Trong môi trường có garbage collection, một đối tượng có thể tồn tại khi còn tham chiếu hữu hiệu giữ nó sống. CPython còn sử dụng **reference counting** và cơ chế thu gom chu trình.

Không nên dựa vào thời điểm hủy đối tượng chính xác của một runtime Python như một hợp đồng nghiệp vụ, nhất là đối với file, socket hoặc kết nối dữ liệu.

## 11. Call stack, memory heap và stack dữ liệu khác nhau

Ba thuật ngữ dễ bị nhầm:

1. **Call stack:** ngữ cảnh lời gọi đang hoạt động.
2. **Memory heap:** vùng/cơ chế cấp phát bộ nhớ động cho đối tượng.
3. **Stack data structure:** cấu trúc LIFO do người lập trình tạo, ví dụ list dùng append/pop.

Ngoài ra, **heap data structure** cho priority queue là một cấu trúc khác, không phải memory heap.

### 11.1. Mô hình bộ nhớ tiến trình

~~~text
+------------------------------------------+
| Mã chương trình và dữ liệu runtime       |
+------------------------------------------+
| Dữ liệu/đối tượng cấp phát động           |
+------------------------------------------+
| Vùng ánh xạ, thư viện, tài nguyên khác    |
+------------------------------------------+
| Stack thực thi của một luồng              |
+------------------------------------------+
~~~

Hình trên **không phải sơ đồ địa chỉ cố định** của mọi tiến trình. Thực tế có thể có nhiều stack, nhiều vùng cấp phát động, vùng ánh xạ và cách sắp xếp tùy hệ điều hành.

### 11.2. Bảng phân biệt

| Tiêu chí | Ngữ cảnh call stack | Memory heap |
| --- | --- | --- |
| Mục đích | Giữ trạng thái lời gọi và nơi tiếp tục | Quản lý dữ liệu cấp phát có vòng đời linh hoạt |
| Vòng đời khái niệm | Gắn với thời gian thực thi lời gọi | Theo tham chiếu, ownership hoặc quản lý bộ nhớ |
| Cơ chế kết thúc | Hoàn tất, return hoặc unwind | GC/free/allocator và các quy tắc runtime |
| Ví dụ | factorial(n=3) đang chờ factorial(2) | List trả ra cho caller và tiếp tục được dùng |

### 11.3. Không đồng nhất local với native stack

Trong C, biến tự động có thể được lưu trên stack nhưng cũng có thể nằm ở thanh ghi hoặc được tối ưu. Trong Python, các binding cục bộ thường tham chiếu tới đối tượng được runtime cấp phát và quản lý. Cần phân biệt **phạm vi logic** với **vị trí vật lý**.

## 12. Biến local, thanh ghi và tối ưu trình biên dịch

Các công cụ biên dịch có thể thay đổi cách mã thực thi mà vẫn giữ hành vi được ngôn ngữ quy định:

- Một biến cục bộ có thể được giữ trong **thanh ghi**.
- Một biến tạm có thể không cần vùng nhớ riêng.
- Một lời gọi nhỏ có thể được **inline** trong một số trường hợp.
- Giá trị trả về có thể được truyền qua thanh ghi hoặc cơ chế khác.
- Debugger có thể thấy một số biến đã bị tối ưu không còn tồn tại như một ô nhớ riêng.

Vì vậy, **khung hàm trong bài học là mô hình để suy luận**, không phải một bản đặc tả rằng mọi runtime luôn tạo khung vật lý giống nhau cho từng lời gọi ở mức mã nguồn.

## 13. Shadowing: cùng tên, khác binding

~~~python
threshold = 70

def local_threshold():
    threshold = 80
    return threshold

print(local_threshold())  # 80
print(threshold)          # 70
~~~

Tên **threshold** cục bộ che tên ở cấp mô-đun. Hai binding là khác nhau.

### 13.1. Global

~~~python
total = 0

def add_to_global(value):
    global total
    total += value

add_to_global(5)
print(total)  # 5
~~~

**global** làm thao tác gán lại tác động tới binding cấp mô-đun. Điều này tạo phụ thuộc vào trạng thái của các lần gọi trước.

### 13.2. Cách làm tường minh hơn

~~~python
def add_to_total(current_total, value):
    return current_total + value

total_a = add_to_total(0, 5)
total_b = add_to_total(0, 10)
~~~

Không phải mọi biến global đều xấu: hằng số hoặc thành phần chia sẻ có vòng đời và đồng bộ phù hợp vẫn có thể hợp lý. Rủi ro thường đến từ **trạng thái mutable bị thay đổi ngầm**.

## 14. Closure: một hàm giữ dữ liệu sau khi hàm bao ngoài kết thúc

~~~python
def make_multiplier(factor):
    def multiply(value):
        return factor * value
    return multiply

double = make_multiplier(2)
triple = make_multiplier(3)

print(double(5))  # 10
print(triple(5))  # 15
~~~

Khi **make_multiplier(2)** trả về, khung gọi ấy không còn hoạt động. Tuy nhiên hàm **multiply** được trả ra vẫn có thể truy cập binding **factor=2** trong môi trường từ vựng của nó. Đây là **closure**.

Closure không đòi runtime giữ nguyên toàn bộ khung cũ trên native call stack. Dữ liệu cần thiết có thể được quản lý theo cơ chế riêng.

### 14.1. nonlocal

~~~python
def make_counter():
    count = 0

    def next_value():
        nonlocal count
        count += 1
        return count

    return next_value

counter_a = make_counter()
counter_b = make_counter()

print(counter_a())  # 1
print(counter_a())  # 2
print(counter_b())  # 1
~~~

Hai lần gọi make_counter có hai trạng thái count độc lập. Tên cục bộ theo phạm vi bao ngoài vẫn có thể tồn tại qua **binding được closure giữ lại**.

## 15. Đệ quy tạo nhiều khung cho cùng một hàm

~~~python
def factorial(n):
    if type(n) is not int or n < 0:
        raise ValueError("n phai la so nguyen khong am")
    if n <= 1:
        return 1
    return n * factorial(n - 1)

print(factorial(4))  # 24
~~~

Chuỗi gọi:

~~~text
factorial(4)
  cần 4 * factorial(3)
    cần 3 * factorial(2)
      cần 2 * factorial(1)
        factorial(1) -> 1
      factorial(2) -> 2
    factorial(3) -> 6
  factorial(4) -> 24
~~~

### 15.1. Hình dạng stack tại mức sâu nhất

~~~text
             ĐỈNH
        +----------------+
        | factorial(1)   |
        +----------------+
        | factorial(2)   |
        | chờ n=1        |
        +----------------+
        | factorial(3)   |
        | chờ n=2        |
        +----------------+
        | factorial(4)   |
        | chờ n=3        |
        +----------------+
             ĐÁY
~~~

Dù cùng định nghĩa **factorial**, các tham số n khác nhau thuộc từng lần gọi.

### 15.2. Điều kiện đúng của đệ quy

Đệ quy cần:

1. **Base case** có kết quả trực tiếp.
2. **Bước đệ quy** giảm bài toán.
3. Một lập luận rằng dữ liệu đầu vào hợp lệ sẽ **tiến tới base case**.

Nếu thiếu base case hoặc tiến triển sai, lời gọi có thể tiếp tục cho tới khi vượt giới hạn tài nguyên.

## 16. Đệ quy gián tiếp

~~~python
def is_even(n):
    if n == 0:
        return True
    return is_odd(n - 1)

def is_odd(n):
    if n == 0:
        return False
    return is_even(n - 1)

print(is_even(4))  # True
print(is_odd(5))   # True
~~~

Ví dụ giả định n nguyên không âm. Với n âm, việc liên tục trừ 1 không tiến tới 0.

Các lời gọi có thể đi theo chuỗi:

~~~text
is_even(4)
  -> is_odd(3)
    -> is_even(2)
      -> is_odd(1)
        -> is_even(0)
~~~

**Đệ quy gián tiếp** là khi các hàm gọi qua lại tạo đường gọi quay về hàm ban đầu. Nó vẫn tạo nhiều khung có tham số riêng.

Trong thực tế, kiểm tra chẵn lẻ của số nguyên thường chỉ cần **n % 2 == 0** mà không cần đệ quy theo n.

## 17. Tổng số lời gọi không bằng độ sâu stack

Để đánh giá bộ nhớ, cần phân biệt:

- **Tổng số lần gọi hàm:** ảnh hưởng chi phí thời gian.
- **Số khung hoạt động cùng lúc:** liên quan **độ sâu stack**.
- **Dữ liệu được giữ bởi các khung:** có thể làm tăng bộ nhớ thực tế.

### 17.1. Giai thừa

factorial(n) có O(n) lần gọi và độ sâu O(n) trong mô hình đơn giản.

### 17.2. Chia đôi

~~~python
def count_halvings(n):
    if type(n) is not int or n < 1:
        raise ValueError("Can so nguyen duong")
    if n == 1:
        return 0
    return 1 + count_halvings(n // 2)
~~~

Mỗi bước n giảm khoảng một nửa: **O(log n)** số lời gọi, **O(log n)** độ sâu.

### 17.3. Fibonacci đệ quy ngây thơ

~~~python
def fibonacci_naive(n):
    if n <= 1:
        return n
    return fibonacci_naive(n - 1) + fibonacci_naive(n - 2)
~~~

Tổng công việc tăng theo **hàm mũ** vì nhiều trạng thái bị tính lại; nhưng một nhánh sâu nhất chỉ có O(n) khung hoạt động cùng lúc.

### 17.4. Bảng ghi nhớ

| Mẫu | Thời gian điển hình | Độ sâu stack |
| --- | --- | --- |
| Giảm n đi 1, một lời gọi con | O(n) | O(n) |
| Giảm n còn một nửa, một lời gọi con | O(log n) | O(log n) |
| Chia thành hai nửa, tổng xử lý tuyến tính mỗi mức | O(n log n) | O(log n) |
| Fibonacci đệ quy ngây thơ | Hàm mũ | O(n) |

Các ước lượng giả định phép toán cơ bản trên số vừa kích thước máy có chi phí hằng và không tính riêng các bản sao dữ liệu lớn trong mỗi frame.

## 18. Giới hạn đệ quy và stack overflow

~~~python
def countdown(n):
    if n == 0:
        return
    countdown(n - 1)

# countdown(100000) có thể vượt giới hạn đệ quy.
~~~

Trong CPython, lời gọi đệ quy Python thường bị giới hạn và có thể phát sinh **RecursionError** khi quá sâu. Một chương trình có mã native hoặc runtime khác có thể gặp rủi ro **tràn stack** hay kết thúc không mong muốn; đừng xem RecursionError là cơ chế tự động làm thuật toán đệ quy đúng.

### 18.1. Không tăng giới hạn một cách tùy tiện

Việc tăng giới hạn đệ quy có thể tăng mức sử dụng tài nguyên và không sửa được vòng lặp đệ quy vô hạn. Cách xử lý đúng có thể là:

- Xác minh base case.
- Dùng vòng lặp.
- Dùng stack tường minh.
- Giới hạn độ sâu dữ liệu.
- Dùng visited khi duyệt cấu trúc có thể có chu trình.

### 18.2. Hết stack khác hết heap

Một thuật toán có thể:

- Dùng quá nhiều **khung gọi**, dẫn đến lỗi liên quan stack/độ sâu.
- Giữ quá nhiều **đối tượng**, dẫn đến thiếu bộ nhớ cấp phát động.
- Bị cả hai nếu vừa gọi sâu vừa tạo dữ liệu lớn ở mỗi mức.

Phải xác định tài nguyên nào tăng trước khi chọn giải pháp.

## 19. Chuyển giai thừa sang vòng lặp

~~~python
def factorial_iterative(n):
    if type(n) is not int or n < 0:
        raise ValueError("Can so nguyen khong am")

    result = 1
    for value in range(2, n + 1):
        result *= value

    return result

print(factorial_iterative(4))  # 24
~~~

So sánh:

| Tiêu chí | Đệ quy | Vòng lặp |
| --- | --- | --- |
| Số phép nhân theo n trong mô hình đơn giản | Θ(n) | Θ(n) |
| Số khung hoạt động cùng lúc | Θ(n) | O(1) |
| Bộ nhớ cho trạng thái điều khiển | O(n) | O(1) |
| Rủi ro giới hạn đệ quy | Có khi n lớn | Không theo số lượt vòng lặp |

Với số nguyên tùy ý, n! có độ dài bit tăng theo n; không nên suy ra tổng chi phí bit-level chỉ là O(n) vì mỗi phép nhân không còn miễn phí.

## 20. Dùng stack tường minh để duyệt cây

Một số thuật toán đệ quy có thể dùng **cấu trúc dữ liệu stack** thay thế:

~~~python
def preorder(tree, root):
    stack = [root]
    result = []

    while stack:
        node = stack.pop()
        result.append(node)

        for child in reversed(tree.get(node, [])):
            stack.append(child)

    return result


tree = {
    "A": ["B", "C"],
    "B": ["D", "E"],
    "C": [],
    "D": [],
    "E": [],
}
print(preorder(tree, "A"))
# ['A', 'B', 'D', 'E', 'C']
~~~

Stack của thuật toán ở đây chứa **nút cây**, không phải khung gọi hàm. Để duyệt **trái trước**, ta đẩy con **phải trước**, vì stack là LIFO.

Ví dụ giả định dữ liệu là **cây không có chu trình**. Nếu áp dụng trên đồ thị tổng quát, cần cơ chế **visited** để tránh xử lý lặp vô hạn.

### 20.1. Đổi sang stack tường minh không làm mất chi phí bộ nhớ

Một cây rộng hoặc thuật toán có nhiều phần việc đang chờ vẫn có thể cần O(V) bộ nhớ cho stack hoặc visited. Lợi ích chủ yếu là **không dùng n mức đệ quy của ngôn ngữ cho dữ liệu sâu**, không phải phép biến dữ liệu lớn thành O(1) RAM.

## 21. Ngoại lệ và stack unwinding

~~~python
def parse_score(text):
    return int(text)

def load_score(row):
    return parse_score(row["score"])

def main():
    try:
        score = load_score({"score": "invalid"})
        print(score)
    except ValueError:
        print("Diem khong hop le")

main()
~~~

Lệnh int("invalid") phát sinh **ValueError**. Hàm parse_score không trả kết quả bình thường; ngoại lệ đi qua load_score đến **except ValueError** ở main.

~~~text
main
  -> load_score
    -> parse_score
       ValueError
    <- unwind
  <- unwind
main bắt lỗi và tiếp tục theo nhánh except
~~~

### 21.1. Tháo stack là gì?

Khi một ngoại lệ không được xử lý ngay, runtime rời các ngữ cảnh gọi theo cơ chế ngoại lệ cho tới khi gặp nơi xử lý phù hợp hoặc kết thúc lời gọi cấp cao.

Những hàm trên đường đi **không bắt buộc thực hiện return thông thường**. Thông tin traceback có thể ghi lại chuỗi lời gọi gây lỗi.

### 21.2. finally

~~~python
def example():
    try:
        return "ok"
    finally:
        print("cleanup")

print(example())
# cleanup
# ok
~~~

Khối finally được thực thi khi rời try theo các đường điều khiển thông thường, kể cả return và ngoại lệ. Tuy nhiên, không có bảo đảm nó chạy nếu tiến trình bị kết thúc cưỡng bức ở cấp hệ điều hành.

Tránh đặt **return** trong finally chỉ để dọn dẹp, vì nó có thể che ngoại lệ hoặc giá trị trả về đang chờ.

## 22. Dọn tài nguyên khác với pop frame

Một hàm có thể mở:

- File.
- Socket mạng.
- Kết nối database.
- Transaction.
- Lock đồng bộ.

Một khung lời gọi kết thúc **không tự bảo đảm** mọi tài nguyên ngoài bộ nhớ được đóng hoặc rollback đúng chính sách.

### 22.1. Context manager

~~~python
def read_first_line(path):
    with open(path, "r", encoding="utf-8") as stream:
        line = stream.readline()
        return line.rstrip("\n")
~~~

**with** dùng cơ chế context manager để thực hiện bước đóng tài nguyên khi rời khối theo cách thông thường, kể cả với return hoặc ngoại lệ.

### 22.2. Transaction

~~~python
def update_score(repository, student_id, score):
    with repository.transaction():
        repository.update_score(student_id, score)
~~~

Đây là **mã minh họa giao diện repository**. Cần xác định context manager sẽ **commit khi thành công, rollback khi lỗi** hay xử lý theo chính sách khác. Bảo vệ tính nhất quán database là trách nhiệm của thiết kế giao dịch, không phải tính chất tự động của call stack.

## 23. Closure và traceback có thể giữ tham chiếu

Một lời gọi kết thúc không đồng nghĩa tất cả đối tượng nó từng dùng được giải phóng ngay:

- **Closure** có thể giữ binding ở phạm vi ngoài.
- **Generator/coroutine** có thể giữ trạng thái đang tạm dừng.
- **Traceback/frame object** có thể giữ thông tin và tham chiếu phục vụ truy vết.
- Một **giá trị trả về** có thể được caller giữ trong thời gian dài.

Nếu một chương trình giữ rất nhiều traceback hoặc callback với payload lớn, bộ nhớ có thể tăng không phải vì **call stack đang sâu**, mà vì **đối tượng vẫn có tham chiếu giữ chúng sống**.

Không nên giả định chi tiết bố trí frame của CPython giống nhau qua mọi phiên bản.

## 24. Mỗi thread có ngăn xếp thực thi riêng

Trong mô hình luồng phổ biến, mỗi **thread** có stack thực thi riêng để quản lý chuỗi gọi của nó, nhưng các thread có thể **chia sẻ đối tượng và tài nguyên của tiến trình**.

~~~text
Tiến trình
├── Thread A
│   └── stack: handle_request -> validate
├── Thread B
│   └── stack: worker -> process_task
└── Vùng dữ liệu dùng chung theo mô hình runtime
    ├── Cache
    ├── Các đối tượng mutable
    └── Kết nối và tài nguyên
~~~

### 24.1. Local riêng không bảo đảm thread-safe

~~~python
def add_result(results, value):
    results.append(value)
~~~

Hai thread có thể gọi hàm với cùng một **results**. Tên tham số thuộc từng lần gọi, nhưng đối tượng list được chia sẻ. Vì vậy phải xem xét **mức đồng bộ và hợp đồng an toàn luồng**.

### 24.2. Race condition

~~~text
Thread A đọc counter=5
Thread B đọc counter=5
Thread A tính và ghi 6
Thread B tính và ghi 6
Kết quả: 6 thay vì 7
~~~

Đây là một tình huống đọc–sửa–ghi không nguyên tử trong mô hình chia sẻ trạng thái. Cách giải quyết có thể là lock, atomic operation, message passing hoặc transaction, tùy môi trường.

Không thể suy ra “dùng local” đồng nghĩa “không có race” khi local tham chiếu tới một object dùng chung.

## 25. Generator và async: trạng thái có thể tạm dừng

### 25.1. Generator

~~~python
def numbers():
    current = 1
    yield current
    current += 1
    yield current

generator = numbers()
print(next(generator))  # 1
print(next(generator))  # 2
~~~

**yield** tạm dừng generator và giữ trạng thái cần thiết để lần sau tiếp tục. Nó không giống **return kết thúc vĩnh viễn** lần thực thi.

### 25.2. Coroutine bất đồng bộ

~~~python
async def fetch_then_process(client):
    response = await client.fetch()
    return response["value"] * 2
~~~

Đây là ví dụ về giao diện bất đồng bộ minh họa. Khi gặp **await**, coroutine có thể nhường điều khiển và được tiếp tục sau khi kết quả sẵn sàng. Trạng thái cần thiết được lưu theo cơ chế của runtime.

### 25.3. Stack logic và native stack

Một coroutine đang tạm dừng không nhất thiết giữ nguyên một chuỗi frame trên native stack đang chạy. Máy ảo có thể biểu diễn trạng thái tiếp tục bằng các đối tượng hoặc cấu trúc riêng.

Vì vậy **mô hình call stack đồng bộ** vẫn hữu ích nhưng không mô tả trọn vẹn vòng đời của mọi coroutine và generator.

## 26. Các ngôn ngữ và runtime triển khai khác nhau

| Môi trường | Mô hình cốt lõi | Điều cần tránh suy diễn |
| --- | --- | --- |
| **C/C++** | Automatic storage duration, ABI, native stack, con trỏ | Không khẳng định mọi local có ô stack cố định |
| **JVM/Java** | Mỗi thread có JVM stack và frame theo mô hình máy ảo | Không đồng nhất object với các slot frame |
| **Python/CPython** | Frame/binding và đối tượng được runtime quản lý | Không đồng nhất local với vùng native stack |
| **JavaScript** | Execution context, closure, event loop | Không giả định async giữ một chuỗi gọi vật lý |
| **Go** | Goroutine và stack được runtime quản lý | Không coi một goroutine là một OS thread cố định |

### 26.1. Tail-call optimization

Một lời gọi ở vị trí cuối cùng của hàm có thể được tối ưu để giảm tăng trưởng khung trong một số ngôn ngữ/runtime. Nhưng **không phải môi trường nào cũng bảo đảm tối ưu đệ quy đuôi**.

Không nên trông cậy vào việc CPython tự động chuyển mọi đệ quy đuôi thành vòng lặp để tránh RecursionError.

## 27. Vòng đời và ownership: ví dụ C so với Python

Trong C:

~~~c
int* invalid_pointer(void) {
    int local = 42;
    return &local;  /* Không hợp lệ: local hết thời gian sống sau khi trả. */
}
~~~

Đối tượng **local** có thời gian sống tự động kết thúc khi rời hàm. Sử dụng địa chỉ đó để truy cập giá trị sau khi hàm trả về là hành vi không hợp lệ theo quy tắc ngôn ngữ.

Cách an toàn cho ví dụ này:

~~~c
int valid_value(void) {
    int local = 42;
    return local;
}
~~~

Trong Python:

~~~python
def make_list():
    result = [1, 2, 3]
    return result
~~~

List có thể tiếp tục sống sau khi hàm trả vì đối tượng được runtime quản lý và caller giữ tham chiếu tới nó.

**Hai ngôn ngữ có quy tắc lifetime khác nhau**; không nên áp đặt mô hình vùng nhớ của C lên mọi đối tượng Python.

## 28. Đọc stack trace để gỡ lỗi

~~~python
def parse_percentage(text):
    return int(text)

def validate_record(row):
    return parse_percentage(row["percentage"])

def import_records(rows):
    for row in rows:
        validate_record(row)

import_records([{"percentage": "not-a-number"}])
~~~

Khi ValueError xảy ra, traceback có thể cho thấy đường gọi:

~~~text
import_records
  -> validate_record
    -> parse_percentage
       ValueError
~~~

### 28.1. Cách điều tra

1. Xác định **loại ngoại lệ** và nguyên nhân gần nhất.
2. Xem **khung/điểm gọi** nơi lỗi phát sinh.
3. Lần ngược qua các tham số tại từng bước.
4. Đối chiếu với **hợp đồng dữ liệu** của hàm.
5. Tạo kiểm thử tái hiện và sửa ở ranh giới thích hợp.

### 28.2. Không nuốt lỗi

Việc bắt mọi **Exception** rồi trả None có thể khiến caller không phân biệt **dữ liệu không tồn tại**, **dữ liệu sai** và **lỗi hạ tầng**.

### 28.3. Cẩn thận thông tin nhạy cảm

Log và traceback có thể chứa đường dẫn, tham số hoặc đối tượng nhạy cảm; cần kiểm soát thông tin được ghi. Không in token, mật khẩu, khóa bí mật hoặc dữ liệu cá nhân nhạy cảm chỉ để tiện debug.

## 29. Bộ nhớ, độ sâu và an toàn đầu vào

Với dữ liệu bên ngoài như cây JSON rất sâu, tài liệu lồng nhiều mức hoặc đồ thị có chu trình, một chương trình đệ quy thiếu giới hạn có thể tiêu tốn nhiều tài nguyên.

Nên xác định:

- **Giới hạn độ sâu** phù hợp với bài toán.
- **Giới hạn số phần tử/cạnh** được xử lý.
- Cơ chế **visited** nếu cấu trúc có thể có chu trình.
- **Timeout và giới hạn bộ nhớ** cho những tác vụ lớn.
- Cách trả lỗi rõ khi yêu cầu vượt giới hạn.

Trong ngôn ngữ quản lý bộ nhớ thủ công, việc ghi vượt giới hạn bộ đệm cũng có thể gây lỗi bộ nhớ, kể cả làm hỏng thông tin điều khiển. Các cơ chế bảo vệ hệ thống không thay thế kiểm tra giới hạn và thiết kế an toàn.

## 30. Ví dụ xuyên suốt: chuỗi gọi khi tổng hợp điểm

Một dịch vụ muốn tính tỷ lệ học viên đạt ngưỡng:

~~~python
def validate_score(score):
    if type(score) is not int or not 0 <= score <= 100:
        raise ValueError("Diem phai la int trong [0, 100]")
    return score


def passing_count(scores, threshold):
    count = 0
    for score in scores:
        checked = validate_score(score)
        if checked >= threshold:
            count += 1
    return count


def passing_ratio(scores, threshold=70):
    if not scores:
        return None
    count = passing_count(scores, threshold)
    return count / len(scores)


def main():
    scores = [65, 80, 90]
    ratio = passing_ratio(scores, threshold=70)
    print(ratio)


if __name__ == "__main__":
    main()
~~~

Kết quả:

~~~text
0.6666666666666666
~~~

### 30.1. Chuỗi khung

~~~mermaid
flowchart TD
    A["main"] --> B["passing_ratio"]
    B --> C["passing_count"]
    C --> D["validate_score"]
    D --> E["Trả score về passing_count"]
    E --> F["Trả count=2 về passing_ratio"]
    F --> G["Trả ratio=2/3 về main"]
    G --> H["print"]
~~~

Mỗi lần **validate_score** được gọi cho 65, 80, 90 rồi hoàn tất trước lần tiếp theo. Vì vậy có **ba lần gọi tổng cộng** nhưng không có ba khung validate_score cùng tồn tại tại một thời điểm trong vòng lặp này.

### 30.2. Dữ liệu cục bộ của từng bước

- **scores** trong main và trong các hàm con là những tên khác nhau có thể tham chiếu cùng một list.
- **count** thuộc một lần gọi passing_count.
- **checked** được gán lại qua các lượt của **cùng một lần gọi**.
- **ratio** trong main chỉ được gán sau khi passing_ratio hoàn tất.

Trong Python, vòng **for** không tự tạo phạm vi hàm mới; biến tên **checked** thuộc phạm vi passing_count.

### 30.3. Đường dữ liệu rỗng

Nếu scores=[], passing_ratio trả **None** và không gọi passing_count. Call stack của lần xử lý này **nông hơn** đường xử lý danh sách có phần tử.

### 30.4. Trường hợp dữ liệu sai

Nếu một điểm là 120, validate_score phát sinh **ValueError** và ngoại lệ truyền qua passing_count và passing_ratio trừ khi được xử lý ở một khung phù hợp.

### 30.5. Độ phức tạp

Với n điểm và giả định so sánh số máy O(1):

- **passing_count**: O(n) thời gian.
- **passing_ratio**: O(n) thời gian khi n>0.
- **Độ sâu lời gọi**: O(1) theo n.
- **Bộ nhớ khung đang hoạt động**: O(1) theo n trong mô hình này, không tính list đầu vào.

Điều này minh họa rõ **n lần gọi hàm** không đồng nghĩa **n khung đang hoạt động đồng thời**.

## 31. Kiểm thử logic và điều kiện biên

~~~python
def test_passing_ratio():
    assert passing_ratio([65, 80, 90], 70) == 2 / 3
    assert passing_ratio([70], 70) == 1.0
    assert passing_ratio([69], 70) == 0.0
    assert passing_ratio([], 70) is None


def test_invalid_score():
    try:
        passing_ratio([65, 120, 90], 70)
    except ValueError:
        pass
    else:
        raise AssertionError("Phai tu choi diem sai")
~~~

### 31.1. Hạn chế hợp đồng của ví dụ

Hàm minh họa **chưa kiểm tra threshold** nằm trong [0,100]. Nếu nhận threshold từ API hoặc dữ liệu không tin cậy, cần bổ sung validation ở ranh giới thích hợp.

Đây là vấn đề **hợp đồng dữ liệu**, không phải call stack; nêu rõ giới hạn giúp không nhầm đoạn mã giảng dạy với triển khai sản xuất hoàn chỉnh.

### 31.2. Đối chiếu không sửa đầu vào

~~~python
scores = [65, 80, 90]
before = scores.copy()

ratio = passing_ratio(scores)

assert scores == before
assert ratio == 2 / 3
~~~

Các hàm trên không chủ động sửa list; tuy nhiên không có gì ngăn một phần khác của chương trình sửa object dùng chung nếu không có hợp đồng hoặc đồng bộ phù hợp.

## 32. Các hiểu nhầm cần tránh

| Hiểu nhầm | Vì sao sai? | Cách hiểu đúng |
| --- | --- | --- |
| Một hàm chỉ có một khung | Đệ quy có nhiều lần gọi cùng định nghĩa | Khung gắn với **lần gọi** |
| Call stack lưu mọi object | Object có thể sống độc lập với khung | Phân biệt khung và bộ nhớ động |
| Mọi local nằm vật lý trên native stack | Runtime/compiler có nhiều cách triển khai | Local là khái niệm scope/binding |
| Hàm trả về thì mọi dữ liệu mất ngay | Đối tượng có thể được trả ra hoặc giữ bởi closure | Lifetime phụ thuộc tham chiếu/ownership |
| Gán lại tham số Python làm biến caller đổi | Rebinding khác mutation | Xem đối tượng dùng chung hay không |
| Trả list tức trả bản sao | Thường là cùng đối tượng được tham chiếu | Copy khi hợp đồng cần |
| Call stack giống list stack do mình tạo | Một cái quản lý lời gọi, một cái lưu dữ liệu thuật toán | Cùng LIFO nhưng vai trò khác |
| Tổng n lời gọi đồng nghĩa độ sâu n | Lời gọi nối tiếp hoàn tất từng khung | Đếm đường sâu nhất |
| Đệ quy luôn dùng O(n) stack | Có thể O(log n) hoặc mức khác | Phân tích tốc độ thu nhỏ đầu vào |
| Bắt Exception tự giải phóng mọi tài nguyên | Cần cơ chế close/rollback | Dùng with/finally/transaction |
| Thread có local riêng nên thread-safe | Cùng object mutable có thể bị chia sẻ | Xét race và đồng bộ |
| await luôn giữ nguyên native stack | Coroutine có thể lưu trạng thái riêng | Phân biệt continuation và stack vật lý |
| Traceback an toàn để in mọi dữ liệu | Có thể lộ thông tin và giữ tham chiếu | Log có kiểm soát |

## 33. Bài tập vận dụng

### Bài 1 — Truy vết call stack

~~~python
def double(x):
    return x * 2

def add_three(x):
    return double(x + 3)

def run():
    return add_three(4)
~~~

Tính run() và viết call stack logic tại thời điểm double đang chạy.

### Bài 2 — Khung cục bộ riêng

Hàm f(x) tạo **total=x+1**, rồi trả total. Nếu gọi f(1) và f(10) lần lượt, total ở hai lần có phải cùng một binding không?

### Bài 3 — Print và return

~~~python
def show_total(a, b):
    print(a + b)

result = show_total(2, 3)
~~~

Giá trị result là gì? Vì sao màn hình hiển thị 5 nhưng result không bằng 5?

### Bài 4 — Shadowing

~~~python
value = 10

def get_value():
    value = 20
    return value

print(get_value())
print(value)
~~~

Dự đoán hai kết quả.

### Bài 5 — Aliasing

~~~python
def append_score(scores):
    scores.append(100)

data = [70]
append_score(data)
print(data)
~~~

Dự đoán kết quả và viết cách trả list mới mà không sửa data.

### Bài 6 — Thời gian sống của object

~~~python
def make_list():
    values = [1, 2, 3]
    return values

answer = make_list()
~~~

Vì sao answer vẫn dùng được sau khi make_list kết thúc?

### Bài 7 — Closure

~~~python
def make_counter():
    count = 0
    def next_value():
        nonlocal count
        count += 1
        return count
    return next_value

a = make_counter()
b = make_counter()
print(a(), a(), b())
~~~

Dự đoán kết quả và giải thích scope/lifetime.

### Bài 8 — Đệ quy giai thừa

Với factorial(4), liệt kê tham số n của các khung ở điểm sâu nhất và thứ tự giá trị trả về.

### Bài 9 — Số lời gọi khác độ sâu

Vì sao Fibonacci đệ quy ngây thơ có tổng số lời gọi tăng theo hàm mũ nhưng độ sâu đồng thời chỉ O(n)?

### Bài 10 — Đệ quy chia đôi

Viết phiên bản vòng lặp tính số lần chia đôi một số nguyên dương cho tới 1, rồi so sánh bộ nhớ phụ với phiên bản đệ quy.

### Bài 11 — Duyệt cây

Cây A có con B và C; B có con D và E. Nếu dùng stack LIFO để preorder và muốn trái trước, phải đẩy hai con theo thứ tự nào?

### Bài 12 — Ngoại lệ

~~~python
def parse(x):
    return int(x)

def load():
    return parse("not-number")

def main():
    try:
        return load()
    except ValueError:
        return "invalid"
~~~

main() trả gì và các khung nào được unwind?

### Bài 13 — Dọn tài nguyên

Vì sao mở file bằng **with** an toàn hơn khi hàm có nhiều return/ngoại lệ so với open rồi chỉ close ở dòng cuối?

### Bài 14 — Thread và local

Hai thread cùng gọi update(shared_dict). Tham số data trong mỗi lần gọi là biến local nhưng tham chiếu cùng shared_dict. Có thể kết luận không có race condition không?

### Bài 15 — Generator

Một generator yield một giá trị rồi sử dụng lại biến local trong lần next tiếp theo. Vì sao mô hình “hàm trả thì mất toàn bộ local” không diễn tả đầy đủ hành vi này?

### Bài 16 — Giới hạn tài nguyên

Một API duyệt đệ quy cây JSON sâu hàng trăm nghìn tầng. Hãy nêu ít nhất ba rủi ro hoặc biện pháp bảo vệ.

### Bài 17 — Python và C

Vì sao trả địa chỉ biến local tự động trong C là nguy hiểm nhưng trả list từ hàm Python có thể hợp lệ?

### Bài 18 — Độ phức tạp

Một vòng lặp gọi validate_record 1.000.000 lần **tuần tự**. Có đồng thời 1.000.000 khung validate_record không? Phân biệt tổng lời gọi và độ sâu.

## 34. Gợi ý lời giải

**Bài 1.** add_three(4) gọi double(7), kết quả **14**. Stack logic: **run → add_three → double**.

**Bài 2.** Không. Hai lần gọi tạo hai ngữ cảnh, trả lần lượt **2** và **11**.

**Bài 3.** result là **None** vì hàm chỉ print. In ra màn hình không làm hàm trả về 5.

**Bài 4.** In **20** rồi **10**. Tên local trong get_value che tên cấp mô-đun, không gán lại biến ngoài.

**Bài 5.** In **[70,100]**. Cách trả bản mới:

~~~python
def with_appended_score(scores):
    copied = scores.copy()
    copied.append(100)
    return copied
~~~

**Bài 6.** Caller nhận tham chiếu đến list, nên đối tượng vẫn sống khi **answer** giữ nó; scope của tên local values đã kết thúc.

**Bài 7.** In **1 2 1**. Hai lần make_counter tạo các binding count độc lập; closure giữ môi trường cần thiết cho next_value.

**Bài 8.** Ở điểm sâu nhất có **n=4,3,2,1**. Kết quả trả ngược: **1 → 2 → 6 → 24**.

**Bài 9.** Lời gọi phân nhánh tạo rất nhiều công việc ở các nhánh được xử lý lần lượt. Nhưng trên một đường gọi sâu nhất, số khung đang chờ theo n chỉ O(n).

**Bài 10.** Ví dụ:

~~~python
def count_halvings_iterative(n):
    if type(n) is not int or n < 1:
        raise ValueError("Can so nguyen duong")
    steps = 0
    while n > 1:
        n //= 2
        steps += 1
    return steps
~~~

Thời gian O(log n), bộ nhớ điều khiển O(1) trong mô hình đơn giản. Đệ quy có O(log n) khung.

**Bài 11.** Đẩy **con phải trước**, rồi **con trái**. Preorder: **A, B, D, E, C**.

**Bài 12.** main trả **"invalid"**. ValueError phát sinh ở parse, truyền lên load rồi được main bắt; parse và load không hoàn tất bằng return bình thường.

**Bài 13.** Context manager thực hiện xử lý thoát khối kể cả return hoặc ngoại lệ theo cơ chế thông thường; close ở cuối có thể bị bỏ qua.

**Bài 14.** Không. Các tên local riêng nhưng có thể cùng tham chiếu tới shared_dict và sửa cùng một đối tượng; cần xét đồng bộ.

**Bài 15.** Yield tạm dừng và giữ trạng thái cần thiết; lần next sau tiếp tục từ điểm dừng, không bắt đầu lại như lần gọi mới bình thường.

**Bài 16.** Rủi ro: giới hạn đệ quy/stack, CPU và bộ nhớ lớn, dữ liệu có vòng tham chiếu nếu mô hình cho phép, từ chối dịch vụ. Có thể dùng stack tường minh, giới hạn độ sâu/kích thước, visited khi cần, timeout và báo lỗi có kiểm soát.

**Bài 17.** Trong C, local có thời gian sống tự động kết thúc sau khi hàm trả; địa chỉ của nó không còn hợp lệ để truy cập. Trong Python, list là đối tượng do runtime quản lý, vẫn sống khi được caller giữ tham chiếu.

**Bài 18.** Không. Có **1.000.000 lần gọi tổng cộng**, nhưng mỗi lần hoàn tất trước lần tiếp theo. Độ sâu của nhánh process_records → validate_record là hằng số theo số bản ghi; số lần gọi không bằng số khung đồng thời.

## 35. Checklist tự kiểm tra

### Luồng điều khiển

- [ ] Đã phân biệt định nghĩa hàm với **một lần gọi**?
- [ ] Có thể vẽ các khung đang hoạt động ở một thời điểm?
- [ ] Có biết nơi lời gọi cha cần tiếp tục sau khi hàm con trả?
- [ ] Đã phân biệt return, print và raise?
- [ ] Có hiểu thứ tự LIFO trong chuỗi gọi đồng bộ?

### Dữ liệu và bộ nhớ

- [ ] Đã phân biệt **scope, binding và lifetime**?
- [ ] Đã phân biệt **rebind tham số** và **mutate object**?
- [ ] Có object nào sống sau khi hàm trả?
- [ ] Có closure, traceback hoặc generator giữ dữ liệu không?
- [ ] Có tránh câu “mọi local luôn nằm trên native stack”?
- [ ] Có phân biệt call stack, memory heap và stack tường minh?

### Tài nguyên

- [ ] Đã tính tổng số lời gọi khác với **độ sâu lớn nhất**?
- [ ] Đệ quy có base case và bảo đảm tiến triển?
- [ ] Có tính dữ liệu lớn được giữ lại bởi các khung?
- [ ] Có giới hạn độ sâu cho đầu vào không tin cậy?
- [ ] Có dùng with/finally/transaction phù hợp cho tài nguyên?
- [ ] Có xem xét race khi nhiều lời gọi cùng truy cập object mutable?

### Thực tế

- [ ] Có nhận ra giới hạn đệ quy của runtime?
- [ ] Có thể chuyển sang stack tường minh khi cần?
- [ ] Có hiểu async/generator không giống return kết thúc?
- [ ] Có biết đọc stack trace mà không lộ dữ liệu nhạy cảm?
- [ ] Đã kiểm thử dữ liệu rỗng, sai kiểu, độ sâu lớn và ngoại lệ?

## 36. Tổng kết

**Ngăn xếp lời gọi** giúp chương trình ghi nhớ những lời gọi đang hoạt động: khung mới được kích hoạt, khung cũ chờ, và khi lời gọi con kết thúc thì ngữ cảnh cha tiếp tục. **Khung hàm** gắn với **một lần kích hoạt cụ thể**, không chỉ với định nghĩa hàm trong mã nguồn.

**Phạm vi của biến cục bộ** khác với **thời gian sống của đối tượng**. Một tên local có thể hết hiệu lực khi hàm trả nhưng đối tượng được trả ra, closure giữ hoặc generator tạm dừng vẫn còn. Vị trí vật lý của dữ liệu phụ thuộc trình biên dịch, máy ảo, hệ điều hành và runtime, nên phải phân biệt mô hình stack logic với việc bố trí byte thực.

Đệ quy làm rõ nhiều khung cùng chờ nhưng cũng gây nguy cơ vượt giới hạn stack; vòng lặp và stack tường minh là những lựa chọn phù hợp trong các bài toán có độ sâu lớn. Ngoại lệ, tài nguyên I/O, thread và async bổ sung những yêu cầu về dọn dẹp, đồng bộ và theo dõi vòng đời dữ liệu.

Khi gặp một chương trình khó hiểu, hãy hỏi: **“Hiện có những lời gọi nào đang hoạt động, mỗi lời gọi giữ trạng thái gì, lời gọi nào sẽ nhận kết quả tiếp theo, và dữ liệu nào vẫn còn sau khi một khung kết thúc?”** Trả lời được những câu hỏi đó là nền tảng để suy luận chính xác về chương trình và bộ nhớ.

