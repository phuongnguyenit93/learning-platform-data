# Kiểu hàm, giá trị hàm và đóng gói môi trường bằng closure

## 1. Hàm không chỉ là một khối lệnh có tên

Xét chương trình Python:

~~~python
def square(x: int) -> int:
    return x * x

f = square

print(square(4))  # 16
print(f(4))       # 16
~~~

Ở đây, `square` không chỉ là “tên của một đoạn code”. Sau khi `def` được thực thi, tên `square` được liên kết với **một đối tượng hàm**. Lệnh `f = square` gán một tên khác cho cùng đối tượng hàm; nó **không gọi hàm**. Chỉ khi xuất hiện `f(4)` hoặc `square(4)`, hàm mới được gọi với đối số 4.

Quan sát tưởng chừng đơn giản này dẫn tới ba khái niệm quan trọng trong lý thuyết ngôn ngữ lập trình:

1. **Kiểu hàm (function type):** mô tả hàm nhận những loại đối số nào và trả kết quả thuộc loại nào; trong những hệ kiểu phong phú, còn có thể diễn đạt tác dụng phụ và ràng buộc khác.
2. **Giá trị hàm (function value):** hàm được sử dụng như dữ liệu, có thể được gán cho tên, truyền làm đối số, lưu trong cấu trúc dữ liệu hoặc trả về từ một hàm khác.
3. **Closure (bao đóng):** một giá trị hàm có thể mang theo **môi trường từ vựng** chứa những liên kết cần thiết để thân hàm tiếp tục hoạt động ngay cả khi phạm vi tạo ra nó đã kết thúc.

Chủ đề này nằm trong chương **Ngôn ngữ lập trình** của module **COMPUTER_SCIENCE_FUNDAMENTALS**. Nó kết nối kiểu dữ liệu, logic, biểu diễn thông tin, phạm vi tên, trạng thái chương trình, độ phức tạp, thiết kế API và những vấn đề thực tế như callback trong giao diện, xử lý sự kiện, middleware, giao dịch và lập trình bất đồng bộ.

### 1.1. Phân biệt bốn thao tác dễ nhầm

~~~python
def twice(x):
    return 2 * x

name = twice          # 1. Gán một giá trị hàm
result = twice(3)     # 2. Gọi hàm, nhận số 6
functions = [twice]   # 3. Lưu giá trị hàm vào list
other = functions[0]  # 4. Lấy giá trị hàm rồi gán cho tên khác

print(other(5))       # 10
print(result)         # 6
~~~

| Biểu thức | Đang nói tới | Kết quả quan sát |
| --- | --- | --- |
| `twice` | Giá trị hàm | Có thể gán/truyền mà chưa thực thi thân hàm |
| `twice(3)` | Lời gọi hàm | Tính và trả số 6 |
| `[twice]` | List chứa hàm | Không tự gọi `twice` |
| `functions[0](5)` | Lấy một hàm từ list rồi gọi | Trả số 10 |

Dấu ngoặc tròn trong lời gọi là một chi tiết **ngữ nghĩa thiết yếu**. Đem `callback()` truyền cho API trong khi API cần **một callback để gọi sau** có thể khiến hàm chạy quá sớm.

### 1.2. Kết quả học tập

Sau bài này, người học có thể:

- Đọc và viết kiểu hàm ở dạng `A → B` hoặc `(A,B) → C` và đối chiếu với chữ ký code.
- Nhận ra một giá trị hàm là dữ liệu có thể truyền/nhận, không đồng nhất với kết quả gọi hàm.
- Giải thích **hàm bậc cao** và các ví dụ `map`, `filter`, `sorted(key=...)`, callback và dependency injection.
- Xác định **biến tự do, biến cục bộ, môi trường từ vựng** và quá trình tạo closure.
- Lần vết closure đọc và cập nhật trạng thái qua nhiều lần gọi; phân biệt `nonlocal`, mutation và rebinding.
- Hiểu **capture**, **late binding**, thời gian sống đối tượng và các khác biệt Python/JavaScript/C.
- Lựa chọn cách thiết kế closure để kiểm thử được, tránh trạng thái chia sẻ ngoài ý muốn, hiểu giới hạn về hiệu năng và đồng thời.

## 2. Kiểu hàm: mô tả hợp đồng đầu vào–đầu ra

Trong toán học, một hàm `f` ánh xạ giá trị từ tập `A` sang tập `B`:

\[
f:A\rightarrow B.
\]

Trong ngôn ngữ lập trình, cách ký hiệu tương tự được dùng cho **kiểu hàm**:

\[
A\rightarrow B.
\]

Nó thường được đọc là “một hàm nhận đầu vào thuộc kiểu `A` và tạo kết quả thuộc kiểu `B`”.

Ví dụ, hàm tăng một số nguyên:

~~~python
def increment(x: int) -> int:
    return x + 1
~~~

Được hình dung bằng kiểu:

\[
Int\rightarrow Int.
\]

Nếu hàm nhận hai đối số `int` và trả một `bool`:

~~~python
def is_greater(a: int, b: int) -> bool:
    return a > b
~~~

Có thể mô tả dạng:

\[
(Int,Int)\rightarrow Bool.
\]

**Chú ý:** ký hiệu kiểu hàm là mô hình học thuật. Chữ ký chính xác của ngôn ngữ còn phụ thuộc quy tắc tham số có tên, tham số mặc định, số đối số biến thiên, kiểu generic, phương thức và cơ chế xử lý ngoại lệ.

### 2.1. Domain, codomain và giá trị trả về

Có ba khái niệm liên quan:

- **Miền đầu vào (domain):** tập giá trị được phép đưa vào.
- **Miền đích (codomain):** tập giá trị được quy định cho đầu ra.
- **Tập giá trị thực sự đạt được (image/range):** tập những kết quả mà hàm thật sự trả ra khi chạy với các đầu vào hợp lệ.

Ví dụ `absolute(x)=|x|` có miền đầu vào là các số nguyên và kết quả thuộc số nguyên, nhưng giá trị thực sự trả về không âm. Một chữ ký `Int → Int` **không nói hết** tính chất “kết quả luôn không âm”; cần **đặc tả hoặc hệ kiểu phong phú hơn** để biểu diễn ràng buộc ấy.

### 2.2. Kiểu không tự chứng minh hàm có đúng nghiệp vụ

Hai hàm sau có cùng chữ ký Python:

~~~python
def area_a(width: int, height: int) -> int:
    return width * height

def area_b(width: int, height: int) -> int:
    return width + height
~~~

Cả hai phù hợp với mô tả hình thức `(Int,Int) → Int` trong mô hình đơn giản. Nhưng chỉ `area_a` tính diện tích hình chữ nhật theo công thức mong muốn.

**Kiểu** giúp hạn chế những tổ hợp thao tác không hợp lệ; **đặc tả và kiểm thử/chứng minh** mới giúp xác nhận công thức nghiệp vụ.

### 2.3. Hàm không trả kết quả và hàm có tác dụng phụ

Một hàm có thể in ra màn hình, ghi tệp hoặc cập nhật một đối tượng thay vì trả dữ liệu đáng quan tâm:

~~~python
def show_message(message: str) -> None:
    print(message)
~~~

Chữ ký:

~~~text
(str) -> None
~~~

nói hàm nhận một chuỗi và trả `None` trong Python. Nhưng chỉ nhìn `str → None` chưa biết hàm **in lên stdout**. Một số ngôn ngữ và hệ kiểu dùng **effect system** để ghi nhận hoặc giới hạn những tác dụng phụ như I/O, cập nhật trạng thái, ngoại lệ.

Không được kết luận “hàm không có tác dụng phụ” chỉ vì nó trả `None`, hoặc “hàm thuần” chỉ vì chữ ký là `Int → Int`.

### 2.4. Hàm toàn phần, hàm có điều kiện và ngoại lệ

Hàm toán học toàn phần trên `A` cho kết quả thuộc `B` với **mọi** phần tử `A`. Một hàm lập trình có thể:

- Không dừng với một số đầu vào.
- Ném ngoại lệ.
- Phụ thuộc trạng thái bên ngoài.
- Không được định nghĩa đối với một số miền giá trị.

~~~python
def reciprocal(x: float) -> float:
    return 1.0 / x
~~~

Chữ ký gợi `Float → Float` nhưng với `x=0.0`, phép chia Python thường ném `ZeroDivisionError`. Nếu muốn hợp đồng chặt, cần thêm tiền điều kiện `x≠0` hoặc kiểu kết quả thể hiện khả năng lỗi, chẳng hạn `Result[Float, Error]` trong một ngôn ngữ/thư viện thích hợp.

Đây là khác biệt giữa **kiểu chữ ký** và **đặc tả đầy đủ của hành vi**.

## 3. Viết kiểu hàm trong Python, TypeScript và C

### 3.1. Python: Callable

Python hỗ trợ kiểu hàm qua `typing.Callable`:

~~~python
from collections.abc import Callable

UnaryIntFunction = Callable[[int], int]

def apply_twice(f: UnaryIntFunction, value: int) -> int:
    return f(f(value))

def add_one(x: int) -> int:
    return x + 1

print(apply_twice(add_one, 3))  # 5
~~~

`Callable[[int], int]` diễn tả một đối tượng gọi được bằng **một đối số int** và trả `int` trong hệ chú thích kiểu. Bản thân annotation **không bắt Python runtime tự động kiểm tra mọi lời gọi**; công cụ phân tích kiểu như mypy, pyright hoặc bộ kiểm tra runtime riêng mới thực thi phạm vi kiểm tra của chúng.

Một hàm cũng có thể nhận nhiều đối số:

~~~python
BinaryIntOp = Callable[[int, int], int]

def calculate(a: int, b: int, op: BinaryIntOp) -> int:
    return op(a, b)

print(calculate(7, 3, lambda x, y: x - y))  # 4
~~~

### 3.2. Kiểu có thể gọi là rộng hơn một hàm thông thường

Trong Python, **đối tượng callable** có thể là một hàm, phương thức, lớp có thể khởi tạo hoặc một thể hiện có phương thức `__call__`:

~~~python
class Multiplier:
    def __init__(self, factor: int):
        self.factor = factor

    def __call__(self, x: int) -> int:
        return self.factor * x

triple = Multiplier(3)
print(triple(5))  # 15
print(callable(triple))  # True
~~~

Vì vậy “giá trị có thể gọi” (`callable`) rộng hơn “đối tượng được tạo bằng `def`”. Đôi khi một đối tượng có `__call__` là cách thay thế closure khi cần trình bày trạng thái và giao diện rõ ràng.

### 3.3. TypeScript: kiểu hàm dùng mũi tên

~~~typescript
type IntTransformer = (x: number) => number;

function twice(f: IntTransformer, x: number): number {
  return f(f(x));
}

const plusOne: IntTransformer = (x) => x + 1;
console.log(twice(plusOne, 3)); // 5
~~~

Cú pháp `(x: number) => number` mô tả kiểu hàm nhận một đối số `number` và trả `number`. Khác với Python, TypeScript thường kiểm tra kiểu trước khi phát hành JavaScript; **kiểu TypeScript không tồn tại như một hệ kiểm tra đầu vào tự động lúc runtime**.

### 3.4. C: con trỏ hàm không tự mang môi trường từ vựng

~~~c
#include <stdio.h>

int square(int x) {
    return x * x;
}

int apply(int (*fn)(int), int value) {
    return fn(value);
}

int main(void) {
    printf("%d\n", apply(square, 5)); /* 25 */
    return 0;
}
~~~

`int (*fn)(int)` là khai báo **con trỏ tới hàm** nhận một `int` và trả `int`. Nó cho phép truyền một hàm như đối số, nhưng **con trỏ hàm C thuần không đóng gói tự động một môi trường với biến được bắt giữ** như một closure lexical của Python hoặc JavaScript.

Khi cần callback mang trạng thái trong C, API thường truyền **con trỏ hàm kèm một con trỏ ngữ cảnh**; chi tiết này sẽ được phân tích ở phần sau.

## 4. Giá trị hàm và tính chất first-class

Một ngôn ngữ hỗ trợ **first-class functions** khi hàm có thể được sử dụng như những giá trị thường gặp khác ở những vị trí quan trọng: được gán, truyền cho hàm, trả về và lưu trong cấu trúc dữ liệu.

### 4.1. Gán hàm cho tên khác

~~~python
def greet(name: str) -> str:
    return f"Xin chào, {name}"

say_hello = greet
print(say_hello("Lan"))  # Xin chào, Lan
~~~

`say_hello = greet` tạo **một liên kết tên**, không tạo một bản sao code hay không gian trạng thái độc lập. Một hàm có thể có nhiều tên cùng trỏ tới đối tượng hàm ấy.

### 4.2. Hàm nằm trong cấu trúc dữ liệu

~~~python
def add(x: int, y: int) -> int:
    return x + y

def multiply(x: int, y: int) -> int:
    return x * y

operations = {
    "add": add,
    "multiply": multiply,
}

print(operations["add"](4, 5))       # 9
print(operations["multiply"](4, 5))  # 20
~~~

Đây là một **bảng ánh xạ thao tác**. Nó tách bước chọn hành vi theo tên khỏi bước thực thi hành vi. Trong một ứng dụng có nhiều phép xử lý, cách này có thể giảm các chuỗi `if/elif` dài.

Tuy nhiên, khi tên thao tác đến từ dữ liệu không tin cậy, cần chỉ cho phép những khóa có trong danh sách hợp lệ và kiểm tra quyền/ngữ cảnh; không dùng `eval` với chuỗi từ người dùng để biến chuỗi bất kỳ thành code.

### 4.3. Truyền giá trị hàm khác truyền kết quả gọi hàm

~~~python
def on_complete():
    print("Đã hoàn thành")

def register(callback):
    print("Đăng ký")
    callback()

register(on_complete)
~~~

Kết quả:

~~~text
Đăng ký
Đã hoàn thành
~~~

Nếu viết `register(on_complete())`, thì:

1. Python gọi ngay `on_complete()` và in `Đã hoàn thành`.
2. Vì `on_complete` không `return` tường minh, kết quả lời gọi là `None`.
3. `register` nhận `callback=None`, in `Đăng ký` rồi cố gọi `None()`, dẫn tới `TypeError`.

Sự khác biệt giữa **`on_complete`** và **`on_complete()`** là kiến thức thiết yếu khi thiết kế callback, sự kiện hoặc API bất đồng bộ.

## 5. Hàm bậc cao: hàm nhận hàm hoặc trả hàm

**Hàm bậc cao (higher-order function)** là hàm có ít nhất một trong hai đặc tính:

1. Nhận một hàm làm đối số.
2. Trả về một hàm làm kết quả.

Ví dụ:

~~~python
from collections.abc import Callable

def transform(values: list[int], f: Callable[[int], int]) -> list[int]:
    return [f(x) for x in values]

def double(x: int) -> int:
    return x * 2

print(transform([1, 2, 3], double))  # [2, 4, 6]
~~~

`transform` không cần biết chính xác người dùng muốn nhân đôi, bình phương hay chuyển đổi cách khác. Nó chỉ cần **hợp đồng rằng `f` nhận `int` và trả `int`**.

### 5.1. map: biến đổi từng phần tử

~~~python
nums = [1, 2, 3]
result = list(map(lambda x: x * x, nums))
print(result)  # [1, 4, 9]
~~~

`lambda x: x*x` là một **biểu thức tạo hàm**. `map` nhận hàm và dãy, còn `list(...)` yêu cầu tiêu thụ các phần tử từ iterator của `map`. Trong Python 3, `map` tạo iterator **lười**; gọi `map` không nhất thiết tính hết mọi kết quả ngay.

### 5.2. filter: chọn phần tử thỏa vị từ

~~~python
nums = [1, 2, 3, 4, 5]
evens = list(filter(lambda x: x % 2 == 0, nums))
print(evens)  # [2, 4]
~~~

Hàm được truyền vào `filter` đóng vai trò **vị từ**: cho biết giữ phần tử nào. Việc kiểm tra từng phần tử có chi phí tùy hàm, nên tổng chi phí không thể suy ra chỉ từ tên `filter` nếu callback tốn kém.

### 5.3. sorted(key=...): cung cấp hành vi thay vì viết lại thuật toán

~~~python
students = [
    {"name": "Mai", "score": 7},
    {"name": "An", "score": 9},
    {"name": "Binh", "score": 8},
]

ordered = sorted(students, key=lambda row: row["score"], reverse=True)
print([row["name"] for row in ordered])  # ['An', 'Binh', 'Mai']
~~~

`sorted` thực hiện việc sắp xếp. Hàm `key` cho biết lấy khóa nào từ mỗi bản ghi. Chúng ta **tùy biến một chi tiết hành vi** mà không phải tự viết lại thuật toán sắp xếp.

Trong ví dụ này, kết quả `ordered` là list ngoài mới nhưng các dictionary phần tử vẫn được **chia sẻ tham chiếu** với danh sách `students`. Nếu sau đó sửa một dictionary, cả hai cách nhìn có thể quan sát sửa đổi.

### 5.4. Chi phí của hàm bậc cao

Một lần gọi hàm bên trong mỗi lượt lặp có thể phát sinh chi phí dispatch/call. Nếu duyệt `n` phần tử và `f` có chi phí `T_f(n)` tùy kích thước mỗi phần tử:

\[
T_{\text{transform}}=O\bigl(n\cdot (1+T_f)\bigr)
\]

theo mô hình mỗi lần áp dụng `f` có cận `T_f` đồng nhất.

Nếu `f` là thao tác hằng số, tổng là O(n); nếu mỗi lần `f` lại quét một danh sách có `n` phần tử, tổng có thể là O(n²). **Hàm là giá trị** không làm biến mất công việc của thân hàm.

## 6. Lambda và def: hai cách tạo hàm trong Python

~~~python
def add_three(x):
    return x + 3

add_three_lambda = lambda x: x + 3

print(add_three(7))         # 10
print(add_three_lambda(7))  # 10
~~~

Cả `def` và `lambda` tạo giá trị hàm. Nhưng chúng khác nhau về cú pháp và khả năng diễn đạt:

- `def` định nghĩa một thân hàm chứa nhiều câu lệnh.
- `lambda` trong Python chỉ chứa **một biểu thức**, không chứa chuỗi câu lệnh `return`, `for` hay `try` thông thường.
- `lambda` không tự đồng nghĩa “hàm không có tên” theo ý nghĩa không thể liên kết với tên: ví dụ trên gán đối tượng hàm do `lambda` tạo cho `add_three_lambda`.
- Hàm tạo từ `def` cũng có thể được dùng như giá trị, truyền hoặc trả về.

**Nên chọn theo độ rõ ràng:** nếu một biểu thức ngắn làm tăng khả năng đọc, `lambda` phù hợp; nếu logic dài, có kiểm tra đầu vào hoặc cần tài liệu/test riêng, `def` thường dễ bảo trì hơn.

## 7. Phạm vi từ vựng: tên được tìm từ nơi định nghĩa hàm

**Lexical scope (phạm vi từ vựng, phạm vi tĩnh)** là nguyên tắc liên kết tên dựa vào **vị trí hàm được viết/định nghĩa trong cấu trúc mã**, không phụ thuộc đơn thuần vào nơi hàm được gọi.

Xét:

~~~python
rate = 2

def make_price():
    rate = 5

    def calculate(x):
        return x * rate

    return calculate

pricing = make_price()
print(pricing(10))  # 50
~~~

`calculate` đọc `rate` ở **phạm vi hàm bao quanh `make_price`**, nơi nó được định nghĩa. Sau khi `make_price` trả về, `pricing` vẫn hoạt động và trả 50.

Nếu ta thay tên `rate` cấp module bằng giá trị khác, điều đó không thay đổi liên kết `rate` trong closure đã tạo.

### 7.1. Lexical scope đối chiếu với dynamic scope

Một ngôn ngữ có **dynamic scope** có thể tra cứu tên theo chuỗi lời gọi thực tế. Python dùng lexical scope đối với các biến thông thường; không được suy rằng một hàm tự động đọc biến cùng tên từ **hàm đang gọi nó**.

~~~python
x = 10

def show():
    return x

def caller():
    x = 99
    return show()

print(caller())  # 10
~~~

Vì `show` được định nghĩa ở cấp module, `x` trong `show` được tìm ở namespace cấp module, **không** tìm thấy `x=99` cục bộ của `caller`. Đây là minh họa rõ ràng của lexical scope.

### 7.2. LEGB trong Python

Một cách nhớ quy tắc tra cứu tên trong tình huống phổ biến của Python:

1. **L – Local:** phạm vi hàm hiện tại.
2. **E – Enclosing:** các phạm vi hàm bao quanh về từ vựng.
3. **G – Global:** namespace của module.
4. **B – Builtins:** những tên được cung cấp sẵn như `len`, `range`.

~~~python
label = "module"

def outer():
    label = "outer"

    def inner():
        label = "inner"
        return label

    return inner()

print(outer())  # inner
print(label)    # module
~~~

Tên ở phạm vi trong **che khuất** tên cùng chữ ở phạm vi ngoài. Điều này khác với việc sửa trực tiếp đối tượng mà tên ngoài đang trỏ tới.

## 8. Biến tự do và biến bị ràng buộc (free/bound variables)

Để giải thích closure chính xác hơn, cần phân biệt tên nào được khai báo trong thân hàm và tên nào đến từ môi trường ngoài.

~~~python
def make_adder(offset):
    def add(x):
        return x + offset
    return add
~~~

Trong thân `add`:

- `x` là **tham số**, được ràng buộc trong lời gọi `add`.
- `offset` không được định nghĩa trong chính thân `add`, mà được lấy từ phạm vi `make_adder` bao quanh. Nó là một **biến tự do** của `add` theo góc nhìn thân hàm.
- Tên toàn cục hoặc builtin cũng có thể được sử dụng trong hàm, nhưng **cách xử lý môi trường và việc lưu các liên kết** tùy ngôn ngữ/runtime.

Về mặt khái niệm, **closure** là cặp:

\[
\text{Closure}=(\text{code},\ \text{environment}),
\]

trong đó `code` là thân hàm cùng thông tin thực thi và `environment` cung cấp những liên kết từ môi trường từ vựng mà hàm cần khi chạy.

Khi gọi `make_adder(5)`, ta tạo một giá trị hàm `add` có thể sử dụng `offset=5` dù lời gọi bên ngoài đã kết thúc.

~~~python
plus_five = make_adder(5)
plus_ten = make_adder(10)

print(plus_five(3))  # 8
print(plus_ten(3))   # 13
~~~

Mỗi lần gọi `make_adder` tạo **một môi trường ràng buộc riêng** cho `offset`.

### 8.1. Vì sao phải mang môi trường theo hàm?

Nếu chỉ trả về **mã nguồn của `add`** mà không biết `offset` ở đâu, biểu thức `x + offset` sẽ không thể đánh giá chính xác. Closure giữ đủ ngữ cảnh từ vựng để lời gọi tiếp theo có thể tìm được `offset`.

Ví dụ dùng sơ đồ:

~~~text
make_adder(5)
    |
    | tạo add(x): return x + offset
    v
closure C1 -----------------------------+
  code: add(x)                          |
  env:  offset -----> 5                 |
                                       |
plus_five ------------------------------+

make_adder(10)
    |
    v
closure C2
  code: add(x)
  env:  offset -----> 10

plus_ten ----------> C2
~~~

Sơ đồ mô tả **ngữ nghĩa**, không khẳng định một runtime nhất định luôn lưu closure dưới đúng hai trường vật lý. Trình biên dịch có thể tối ưu bằng cách lưu cell, copy dữ liệu, hoặc chọn layout khác mà vẫn giữ hành vi quan sát được.

### 8.2. Không phải biến cục bộ nào cũng cần xuất hiện trong môi trường được giữ

~~~python
def factory(scale):
    scratch = [1, 2, 3]

    def multiply(x):
        return x * scale

    return multiply
~~~

`multiply` cần `scale` nhưng không dùng `scratch`. Một cài đặt có thể không giữ `scratch` chỉ vì nó từng là biến cục bộ của `factory`. Cần phân biệt **toàn bộ frame khi đang gọi** và **những liên kết thật sự cần được closure giữ lại**.

### 8.3. Hàm bên trong không được trả về vẫn có thể dùng closure

~~~python
def outer(value):
    def inner():
        return value * 2
    return inner()  # gọi ngay, không trả chính hàm inner

print(outer(4))  # 8
~~~

`inner` vẫn đọc biến từ môi trường ngoài. Điểm khác là hàm được gọi trước khi `outer` kết thúc, nên không cần xem xét việc **thoát khỏi phạm vi tạo ra nó** ở ví dụ này.

## 9. Closure sống lâu hơn lời gọi tạo ra nó

Một đặc điểm nổi bật của closure là **thời gian sống của liên kết được bắt giữ** có thể dài hơn thời gian thực thi của hàm bao quanh.

~~~python
def make_greeting(prefix: str):
    message_count = 0

    def greet(name: str) -> str:
        return f"{prefix}, {name}!"

    return greet

hello = make_greeting("Xin chào")
good_morning = make_greeting("Chào buổi sáng")

print(hello("An"))         # Xin chào, An!
print(good_morning("Mai")) # Chào buổi sáng, Mai!
~~~

Khi `make_greeting("Xin chào")` trả về, biến cục bộ `prefix` không còn nằm trong một lời gọi `make_greeting` đang hoạt động bình thường. Tuy nhiên, closure `hello` vẫn **giữ khả năng tra cứu liên kết `prefix`** của lần gọi đó.

Trong ví dụ, `message_count` không được dùng bởi `greet`, nên không cần thiết phải giữ nó trong môi trường của closure. Các runtime có thể tối ưu hóa khác nhau.

### 9.1. Scope không phải lifetime

- **Scope:** đoạn mã mà một tên có thể được tham chiếu theo quy tắc lexical.
- **Lifetime:** khoảng thời gian một thực thể lưu trữ/đối tượng còn tồn tại.
- **Reachability:** có đường tham chiếu từ những điểm gốc của runtime đến đối tượng đó hay không.

`prefix` là biến trong scope từ vựng của `make_greeting` nhưng closure được trả ra vẫn sử dụng được giá trị/liên kết này. Vì vậy không đúng khi nói “hàm ngoài kết thúc thì mọi dữ liệu cục bộ chắc chắn bị xóa”.

### 9.2. Các closure tạo từ nhiều lần gọi có môi trường riêng

~~~python
def factory(value: int):
    def read():
        return value
    return read

a = factory(5)
b = factory(8)

print(a())  # 5
print(b())  # 8
~~~

Hai lần gọi `factory` tạo **hai môi trường liên kết `value` riêng**. `a` không tự thay `value` của `b`. Điểm khác này sẽ quan trọng khi closure đóng gói **trạng thái có thể thay đổi**.

## 10. Closure có trạng thái: nonlocal và phép cập nhật liên kết

Closure không bắt buộc thuần hay bất biến. Nó có thể **đọc và cập nhật** một liên kết trong môi trường từ vựng.

~~~python
def make_counter(start: int = 0):
    count = start

    def next_value() -> int:
        nonlocal count
        count += 1
        return count

    return next_value


counter_a = make_counter()
counter_b = make_counter(10)

print(counter_a())  # 1
print(counter_a())  # 2
print(counter_b())  # 11
print(counter_a())  # 3
~~~

**Lần vết trạng thái:**

| Sự kiện | `count` của A | `count` của B | Trả về |
| --- | ---: | ---: | ---: |
| Tạo `counter_a` | 0 | Chưa có | Hàm A |
| Tạo `counter_b` | 0 | 10 | Hàm B |
| `counter_a()` | 1 | 10 | 1 |
| `counter_a()` | 2 | 10 | 2 |
| `counter_b()` | 2 | 11 | 11 |
| `counter_a()` | 3 | 11 | 3 |

Mỗi lời gọi `make_counter` tạo một môi trường riêng. Mỗi lần gọi `next_value` dùng lại **môi trường đã gắn với closure tương ứng**.

### 10.1. Vì sao cần nonlocal trong Python?

Nếu viết:

~~~python
def broken_counter():
    count = 0

    def next_value():
        count += 1  # UnboundLocalError
        return count

    return next_value
~~~

Vì thân `next_value` có phép gán vào `count`, Python xem `count` là một tên cục bộ trong `next_value` nếu không có `nonlocal` hoặc `global`. Phép `+=` cần đọc giá trị trước khi gán, nhưng tên cục bộ chưa có giá trị, nên `UnboundLocalError`.

`nonlocal count` thông báo rằng lệnh gán cần dùng **liên kết từ phạm vi hàm bao quanh**, thay vì tạo tên cục bộ mới.

### 10.2. nonlocal khác global

~~~python
level = 100

def outer():
    level = 5

    def inner():
        nonlocal level
        level += 1
        return level

    return inner

f = outer()
print(f())    # 6
print(level)  # 100
~~~

`nonlocal` trỏ tới liên kết `level` ở phạm vi hàm bao quanh, **không** phải tên cấp module. Dùng `global` trong tình huống này sẽ thay phạm vi đích và thay đổi hành vi.

### 10.3. Một closure có thể cung cấp nhiều thao tác trên cùng trạng thái

~~~python
def make_balance(initial: int = 0):
    if initial < 0:
        raise ValueError("Số dư phải không âm")

    balance = initial

    def read() -> int:
        return balance

    def deposit(amount: int) -> int:
        nonlocal balance
        if amount <= 0:
            raise ValueError("Số nạp phải dương")
        balance += amount
        return balance

    return read, deposit


read_balance, deposit = make_balance(100)
print(read_balance())  # 100
print(deposit(25))     # 125
print(read_balance())  # 125
~~~

Hai closure `read` và `deposit` được tạo trong **cùng một lần gọi** `make_balance`, nên cùng truy cập liên kết `balance` của lần gọi đó.

Ví dụ này chỉ mô tả trạng thái trong bộ nhớ của một chương trình tuần tự. Nó **không** phải triển khai ví điện tử đầy đủ: thiếu rút tiền, đồng thời, lưu DB, xử lý retry, giao dịch và kiểm soát quyền truy cập.

### 10.4. Kiểu hàm không cho biết trạng thái ẩn

Về hình thức, `read` có thể được ghi như:

\[
()\rightarrow Int,
\]

nhưng kết quả phụ thuộc vào **trạng thái được giữ trong closure**, không chỉ đối số (không có) của lời gọi. Vì vậy một chữ ký `() → Int` chưa đủ để biết hàm có thuần hay không.

## 11. Rebinding khác mutation: closure giữ liên kết hay đối tượng?

Quan sát hai trường hợp.

**Trường hợp 1 — gán lại tên ở phạm vi ngoài bằng nonlocal:**

~~~python
def make_holder():
    item = [1]

    def read():
        return item

    def replace():
        nonlocal item
        item = [9]  # gán lại tên item trong môi trường bao quanh

    return read, replace


read, replace = make_holder()
old_list = read()
replace()
print(old_list)  # [1]
print(read())    # [9]
~~~

Sau `replace()`, `item` trỏ tới list mới `[9]`. Tên `old_list` vẫn trỏ tới list cũ `[1]`.

**Trường hợp 2 — sửa đối tượng đã được chia sẻ:**

~~~python
def make_holder():
    item = [1]

    def read():
        return item

    def update():
        item.append(9)  # không gán lại tên item

    return read, update


read, update = make_holder()
old_list = read()
update()
print(old_list)  # [1, 9]
print(read())    # [1, 9]
~~~

Ở đây `update` sửa **chính list cũ**; cả `old_list` và closure `read` cùng quan sát nội dung mới.

### 11.1. Không cần nonlocal để sửa đối tượng

~~~python
def make_bucket():
    values = []

    def add(x):
        values.append(x)  # mutation đối tượng; không rebinding tên values

    def get():
        return values

    return add, get


add, get = make_bucket()
add(3)
add(5)
print(get())  # [3, 5]
~~~

Không có phép `values = ...` trong các hàm con, nên **không cần `nonlocal values`** chỉ để gọi `values.append(...)`.

### 11.2. Trả trực tiếp đối tượng nội bộ làm lộ khả năng sửa trạng thái

~~~python
add, get = make_bucket()
external = get()
external.append(99)
print(get())  # [99]
~~~

Hàm `get` trả về **chính list bên trong**, nên phía gọi có thể bỏ qua `add` mà sửa trạng thái. Nếu cần hợp đồng chỉ đọc, hãy cân nhắc trả **bản sao**, dạng bất biến hoặc một giao diện không cho mutation ngoài ý muốn:

~~~python
def make_safe_bucket():
    values = []

    def add(x):
        values.append(x)

    def snapshot():
        return tuple(values)  # tạo snapshot nông, ngoài không append được

    return add, snapshot
~~~

`tuple(values)` tạo một tuple mới chứa các tham chiếu tới phần tử, nên nếu phần tử là đối tượng mutable thì nội dung sâu vẫn có thể chia sẻ. Bảo vệ trạng thái cần xét cả **cấu trúc lồng nhau**.

## 12. Bẫy late binding trong vòng lặp

Trong Python, closure thường tra cứu **liên kết biến ở thời điểm gọi**, không chụp một bản sao của giá trị biến ở thời điểm tạo closure theo cách người mới dễ tưởng.

~~~python
functions = []

for i in range(3):
    functions.append(lambda: i)

print([f() for f in functions])  # [2, 2, 2]
~~~

### 12.1. Lần vết chính xác

| Bước | `i` trong phạm vi chứa vòng lặp | Việc thực hiện |
| --- | ---: | --- |
| Lặp 1 | 0 | Tạo hàm thứ nhất đọc tên `i` |
| Lặp 2 | 1 | Tạo hàm thứ hai cũng đọc tên `i` |
| Lặp 3 | 2 | Tạo hàm thứ ba cũng đọc tên `i` |
| Kết thúc vòng | 2 | Không gán lại `i` nữa |
| Gọi cả ba hàm | 2 | Mỗi hàm đọc `i` hiện có, đều trả 2 |

Ở cấp module, `i` là tên module được các hàm đọc khi gọi; trong một hàm bao quanh, `i` thường là **biến tự do trong cùng một ô môi trường** được các lambda tạo trong vòng lặp dùng chung. Hai tình huống đều có kết quả cuối như nhau trong ví dụ này.

### 12.2. Cách 1: dùng tham số mặc định để gắn giá trị hiện tại

~~~python
functions = []

for i in range(3):
    functions.append(lambda i=i: i)

print([f() for f in functions])  # [0, 1, 2]
~~~

Biểu thức mặc định `i=i` được đánh giá **khi mỗi lambda được tạo**. Vì vậy mỗi hàm có một giá trị tham số mặc định riêng, thay vì lúc gọi đọc tên `i` đang đổi.

Cần hiểu đúng: kỹ thuật này dùng **giá trị mặc định**, không có nghĩa “mọi closure trong Python mặc định đều capture by value”.

### 12.3. Cách 2: tạo môi trường mới qua một hàm factory

~~~python
def make_reader(value: int):
    return lambda: value

functions = [make_reader(i) for i in range(3)]
print([f() for f in functions])  # [0, 1, 2]
~~~

Mỗi lần gọi `make_reader` tạo một **liên kết `value` riêng**, nên các closure có kết quả độc lập.

Cách factory thể hiện rõ hơn ý nghĩa capture và dùng tốt khi cần nhiều trạng thái/ràng buộc.

### 12.4. Khi biến được cập nhật sau lúc tạo closure

~~~python
def outer():
    value = 10

    def read():
        return value

    value = 20
    return read

f = outer()
print(f())  # 20
~~~

`read` dùng liên kết `value` của phạm vi bao quanh và đọc giá trị **sau khi nó đã được gán lại**. Nếu mục tiêu là “chụp lại 10”, cần thiết kế khác, ví dụ truyền vào một factory tạo môi trường riêng hoặc dùng giá trị mặc định trong phạm vi thích hợp.

## 13. So sánh closure trong JavaScript: var và let

JavaScript cũng có lexical scope và closure, nhưng quy tắc tạo binding trong vòng lặp có một điểm rất đáng chú ý.

### 13.1. var dùng một binding trong ví dụ vòng for phổ biến

~~~javascript
const functions = [];

for (var i = 0; i < 3; i++) {
  functions.push(() => i);
}

console.log(functions.map((f) => f())); // [3, 3, 3]
~~~

Với `var` trong trường hợp này, các hàm đọc cùng liên kết `i`; sau vòng lặp, `i=3` (khác ví dụ Python có `i=2` do cách cập nhật phần tử vòng `for`). Các hàm được gọi **sau khi vòng đã kết thúc**, nên đều trả 3.

### 13.2. let tạo binding theo từng lượt trong vòng for

~~~javascript
const functions = [];

for (let i = 0; i < 3; i++) {
  functions.push(() => i);
}

console.log(functions.map((f) => f())); // [0, 1, 2]
~~~

Với `let` trong cấu trúc `for` này, JavaScript tạo những **binding theo từng lượt lặp** theo ngữ nghĩa của nó, nên các closure giữ giá trị tương ứng 0, 1, 2.

### 13.3. Capture không chỉ là cú pháp

Không nên kết luận “closure luôn bắt giá trị tại thời điểm định nghĩa” hoặc “closure luôn bắt tham chiếu” cho mọi ngôn ngữ. Các ngôn ngữ có quy tắc khác nhau:

- Python dùng lexical binding của tên, với `nonlocal` cho phép cập nhật liên kết ngoài.
- JavaScript có `var`, `let`, `const` với quy tắc scope/binding khác nhau.
- C++ hỗ trợ lambda với cú pháp bắt biến theo **giá trị** hoặc theo **tham chiếu**.
- Rust phân biệt các hành vi closure tùy cách sử dụng và quyền sở hữu dữ liệu.

Hãy đọc **hợp đồng capture** của ngôn ngữ và kiểu dữ liệu, thay vì suy trực tiếp từ một ví dụ Python.

## 14. Partial application: cố định một phần đối số

**Áp dụng một phần (partial application)** là tạo một hàm mới bằng cách **cố định một số đối số** của một hàm có nhiều đối số.

~~~python
def calculate_price(base: int, tax_rate: float) -> float:
    return base * (1 + tax_rate)

from functools import partial

price_with_vat = partial(calculate_price, tax_rate=0.1)

print(price_with_vat(100))  # 110.00000000000001 hoặc biểu diễn float phù hợp
~~~

Phép tính toán học là 110, nhưng **định dạng biểu diễn float có thể chịu ảnh hưởng làm tròn nhị phân**; nếu cần tiền tệ chính xác theo đơn vị thập phân, nên dùng loại số/đơn vị biểu diễn phù hợp như số nguyên đơn vị nhỏ nhất hoặc `Decimal` với chính sách làm tròn rõ ràng.

Mục tiêu ở đây là **loại bỏ việc phải lặp lại tham số `tax_rate`** trong những lời gọi tiếp theo.

Một ví dụ tránh số thực:

~~~python
from functools import partial

def linear(a: int, b: int, x: int) -> int:
    return a * x + b

double_plus_one = partial(linear, 2, 1)
print(double_plus_one(5))  # 11
~~~

`partial(linear,2,1)` trả về **một đối tượng callable**, có thể được gọi với đối số còn thiếu `x`.

### 14.1. Partial application bằng closure

~~~python
def make_linear(a: int, b: int):
    def transform(x: int) -> int:
        return a * x + b
    return transform

f = make_linear(2, 1)
print(f(5))  # 11
~~~

Hàm `transform` bắt các liên kết `a` và `b` từ phạm vi bao quanh, nên có thể dùng trực tiếp như một phép biến đổi một đối số.

### 14.2. Partial application không hoàn toàn đồng nghĩa currying

**Currying** chuyển một hàm nhiều đối số thành chuỗi những hàm một đối số:

\[
(A,B)\rightarrow C
\]

được chuyển thành hình thức:

\[
A\rightarrow(B\rightarrow C).
\]

Ví dụ:

~~~python
def curried_add(a: int):
    def add_b(b: int):
        return a + b
    return add_b

print(curried_add(2)(3))  # 5
~~~

- `curried_add(2)` tạo hàm nhận `b`.
- `curried_add(2)(3)` gọi hàm đó với `b=3`.

**Partial application** cố định một phần đối số; **currying** biến đổi cấu trúc gọi sang các hàm một đối số liên tiếp. Chúng liên hệ chặt nhưng không phải một thuật ngữ đồng nghĩa cho mọi tình huống.

## 15. Hợp thành hàm: xây hành vi từ những thành phần nhỏ

Trong toán học, hợp thành `g∘f` nghĩa là trước hết dùng `f`, rồi truyền kết quả cho `g`:

\[
(g\circ f)(x)=g(f(x)).
\]

Ta có thể mô tả điều này bằng hàm bậc cao:

~~~python
from collections.abc import Callable
from typing import TypeVar

A = TypeVar("A")
B = TypeVar("B")
C = TypeVar("C")

def compose(
    g: Callable[[B], C],
    f: Callable[[A], B],
) -> Callable[[A], C]:
    def combined(x: A) -> C:
        return g(f(x))
    return combined


def add_one(x: int) -> int:
    return x + 1

def double(x: int) -> int:
    return x * 2

first_add_then_double = compose(double, add_one)
first_double_then_add = compose(add_one, double)

print(first_add_then_double(3))  # 8
print(first_double_then_add(3))  # 7
~~~

### 15.1. Kiểu của phép hợp thành

Nếu:

\[
f:A\rightarrow B,\qquad g:B\rightarrow C,
\]

thì:

\[
g\circ f:A\rightarrow C.
\]

Kiểu đầu ra của `f` phải phù hợp với kiểu đầu vào của `g`. Không thể hợp thành tùy ý một hàm trả đối tượng tệp với một hàm chỉ nhận số nguyên nếu không có phép chuyển đổi thích hợp.

### 15.2. Thứ tự rất quan trọng

Trong ví dụ:

- `double(add_one(3))=double(4)=8`.
- `add_one(double(3))=add_one(6)=7`.

Vì vậy `g∘f` nói “f trước, g sau”. Đây là điều dễ sai khi nhìn cú pháp gọi các hàm lồng nhau.

### 15.3. Khi có tác dụng phụ hoặc ngoại lệ

Nếu `f` in log, sửa biến toàn cục hoặc ném ngoại lệ, phép hợp thành vẫn là cách tổ chức lời gọi nhưng **không còn có thể suy luận mọi luật đại số thuần một cách vô điều kiện**. Ví dụ đổi thứ tự hai hàm có tác dụng phụ có thể thay đổi log hoặc trạng thái.

Muốn áp dụng phép biến đổi tương đương trong compiler/refactor, phải xét **hành vi quan sát được**, không chỉ kiểu đầu ra.

## 16. Decorator: hàm trả hàm để bao bọc hành vi

Python hỗ trợ **decorator**, thường là một hàm nhận hàm khác rồi trả về một đối tượng callable thay thế hoặc bao bọc nó.

~~~python
from functools import wraps

def trace_call(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        print("start", fn.__name__)
        result = fn(*args, **kwargs)
        print("end", fn.__name__)
        return result
    return wrapper


@trace_call
def multiply(a, b):
    return a * b

print(multiply(3, 4))
~~~

Đầu ra:

~~~text
start multiply
end multiply
12
~~~

### 16.1. @decorator tương đương việc thay giá trị hàm

Về mặt ý tưởng:

~~~python
@trace_call
def multiply(a, b):
    return a * b
~~~

tương đương với việc tạo hàm rồi thực hiện:

~~~python
def multiply(a, b):
    return a * b

multiply = trace_call(multiply)
~~~

`trace_call` trả closure `wrapper`, và `wrapper` giữ liên kết `fn` tới hàm gốc. Khi gọi `multiply(3,4)` sau khi trang trí, tên `multiply` trỏ tới **wrapper** chứ không trực tiếp tới hàm gốc.

### 16.2. Tại sao dùng wraps?

`functools.wraps` giúp sao chép một số metadata như `__name__` và `__doc__`, đặt `__wrapped__` để công cụ introspection có thể lần tới hàm gốc. Nó **không tự bảo đảm** wrapper duy trì chính xác tất cả ràng buộc kiểu, chữ ký runtime hoặc tính thuần của hàm gốc.

### 16.3. Một decorator đơn giản có thể làm thay đổi hành vi lỗi

Nếu `fn(*args,**kwargs)` ném ngoại lệ, dòng `print("end",...)` trong ví dụ **không chạy**, vì luồng điều khiển rời wrapper trước khi tới dòng ấy.

Nếu yêu cầu luôn ghi log kết thúc, có thể dùng:

~~~python
def trace_call(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        print("start", fn.__name__)
        try:
            return fn(*args, **kwargs)
        finally:
            print("end", fn.__name__)
    return wrapper
~~~

Khi có ngoại lệ, `finally` thường vẫn được thực hiện theo ngữ nghĩa Python, nhưng không có nghĩa chương trình tiếp tục bình thường; ngoại lệ được truyền ra nếu không được xử lý.

## 17. Callback: tách thời điểm cung cấp hành vi khỏi thời điểm gọi

**Callback** là hàm/đối tượng callable được cung cấp cho một thành phần khác để thành phần đó gọi lại vào thời điểm thích hợp.

Một ví dụ đồng bộ:

~~~python
def process_score(score: int, on_result):
    accepted = score >= 7
    on_result(accepted)

def show_result(accepted: bool):
    print("Đạt" if accepted else "Chưa đạt")

process_score(8, show_result)  # Đạt
~~~

`process_score` quyết định **khi nào** callback được gọi, còn `show_result` quyết định **làm gì khi được gọi**.

### 17.1. Callback không mặc nhiên bất đồng bộ

Một callback có thể được gọi:

- **Ngay trong** lời gọi hiện tại (đồng bộ).
- **Sau khi** một sự kiện xảy ra (event-driven).
- Trong **một lượt event loop** khác.
- Trên **luồng hoặc tiến trình** khác nếu API có hợp đồng như vậy.

Không được chỉ nhìn từ `callback` rồi suy ra có thread hay Promise. Điều này phụ thuộc API và mô hình thực thi.

### 17.2. Closure giữ ngữ cảnh cho callback

~~~python
def make_score_handler(student_id: str):
    def on_result(accepted: bool):
        status = "PASS" if accepted else "RETRY"
        print(student_id, status)
    return on_result

handler_a = make_score_handler("S-101")
handler_b = make_score_handler("S-205")

handler_a(True)   # S-101 PASS
handler_b(False)  # S-205 RETRY
~~~

`handler_a` và `handler_b` có cùng logic xử lý, nhưng mang các liên kết `student_id` khác nhau. Thành phần gọi callback không cần truyền lại `student_id` ở mỗi lần, vì closure đã có môi trường tương ứng.

### 17.3. Vòng đời callback và tài nguyên được giữ

Nếu một bộ quản lý sự kiện giữ tham chiếu tới callback trong thời gian dài, callback có thể tiếp tục giữ các đối tượng được nó capture. Đó là hành vi mong muốn nếu callback cần trạng thái; nhưng cũng có thể làm những đối tượng lớn **không được giải phóng** cho đến khi callback bị hủy đăng ký hoặc không còn được tham chiếu.

Trong ứng dụng GUI, dịch vụ lâu dài hoặc event system, cần có phương án **unregister/cleanup**. Không nên giữ một closure bắt nguyên một đối tượng ứng dụng lớn chỉ để dùng một số ID nhỏ.

## 18. Dependency injection: truyền hành vi vào một thành phần

Trong thiết kế phần mềm, **dependency injection** là cung cấp cho một thành phần những phụ thuộc nó cần từ bên ngoài, thay vì để thành phần tự quyết định tất cả cách lấy dữ liệu hoặc thực hiện I/O.

Một cách đơn giản là truyền **giá trị hàm**.

~~~python
from collections.abc import Callable

def make_eligibility_checker(
    get_scores: Callable[[str], list[int]],
    passing_score: int,
) -> Callable[[str], bool]:
    def is_eligible(student_id: str) -> bool:
        scores = get_scores(student_id)
        return bool(scores) and max(scores) >= passing_score

    return is_eligible


data = {
    "S-001": [5, 8],
    "S-002": [2, 4],
}

def fetch_scores(student_id: str) -> list[int]:
    return data.get(student_id, [])

eligible = make_eligibility_checker(fetch_scores, passing_score=7)

print(eligible("S-001"))  # True
print(eligible("S-002"))  # False
print(eligible("S-XXX"))  # False
~~~

Ở đây:

- `make_eligibility_checker` nhận **hành vi lấy dữ liệu** qua `get_scores`.
- Closure `is_eligible` bắt `get_scores` và `passing_score`.
- Các lần gọi `is_eligible(student_id)` lấy dữ liệu tại **thời điểm gọi**, rồi áp dụng ngưỡng được cố định lúc tạo closure.
- Hàm `is_eligible` không cần biết dữ liệu đến từ dictionary, tệp, API hay cơ sở dữ liệu.

**Lưu ý nghiệp vụ:** đây là **quy tắc minh họa** “điểm cao nhất ≥ ngưỡng”. Một hệ thống cấp chứng chỉ thật có thể yêu cầu đúng kỳ thi cuối, hoàn thành bài bắt buộc, giới hạn số lần làm và nhiều quy tắc khác; không được tự coi hàm này là đầy đủ.

### 18.1. Đổi phụ thuộc mà không sửa thuật toán

Có thể thay `fetch_scores` bằng một hàm khác:

~~~python
def mock_scores(student_id: str) -> list[int]:
    return [9] if student_id == "TEST" else []

test_checker = make_eligibility_checker(mock_scores, 7)

assert test_checker("TEST") is True
assert test_checker("OTHER") is False
~~~

Đây là lợi ích của **hàm như giá trị**: logic chính không cần phụ thuộc cơ sở dữ liệu thật trong unit test. Việc cung cấp một dependency giả có hành vi kiểm soát được giúp test **nhanh, tái lập và độc lập**.

### 18.2. Closure giữ phiên bản nào của cấu hình?

~~~python
passing_score = 7
checker = make_eligibility_checker(fetch_scores, passing_score)
passing_score = 10
~~~

Tham số `passing_score` trong lời gọi `make_eligibility_checker` được liên kết với **đối tượng số nguyên 7**, độc lập với việc tên `passing_score` bên ngoài sau đó được gán lại 10. `checker` tiếp tục sử dụng ngưỡng 7 theo ví dụ này.

Nhưng `get_scores` là một hàm đọc dictionary `data` ở thời điểm gọi. Nếu `data` bị sửa, dữ liệu mà checker nhìn thấy có thể thay đổi. Như vậy closure có thể đồng thời giữ **một ngưỡng ổn định** và **một phụ thuộc đọc trạng thái động**.

### 18.3. Truyền hàm không tự tạo ranh giới bảo mật

`get_scores` được truyền vào có thể truy cập dữ liệu nhạy cảm nếu nó được viết như vậy. Một closure không tự kiểm soát người dùng nào được gọi, không tự xác thực đối tượng của `student_id` và không thay thế tầng phân quyền.

Nếu đang làm API, phải kiểm tra **quyền truy cập và ràng buộc dữ liệu** tại những điểm tin cậy, không dùng việc “ẩn một hàm trong closure” làm bảo đảm an ninh.

## 19. Hàm thuần và closure có tác dụng phụ

Trong lập trình hàm, một **hàm thuần (pure function)** thường được hiểu là:

1. Với cùng đầu vào trong một mô hình xác định, luôn trả cùng kết quả.
2. Không có tác dụng phụ có thể quan sát được ngoài kết quả trả về.

Ví dụ:

~~~python
def square(x: int) -> int:
    return x * x
~~~

Tuy nhiên, **không phải mọi closure đều thuần**.

### 19.1. Closure thuần theo tham số và trạng thái bất biến đã giữ

~~~python
def make_multiplier(factor: int):
    def multiply(x: int) -> int:
        return factor * x
    return multiply

triple = make_multiplier(3)
print(triple(4))  # 12
print(triple(4))  # 12
~~~

Trong phạm vi số nguyên và không có cập nhật `factor` sau lúc tạo, `triple` hành xử như một hàm thuần từ `int` tới `int`: cùng đối số cho cùng kết quả, không sửa trạng thái.

### 19.2. Closure có trạng thái thay đổi được

~~~python
def make_counter():
    count = 0

    def next_count():
        nonlocal count
        count += 1
        return count

    return next_count

f = make_counter()

print(f())  # 1
print(f())  # 2
~~~

`f()` có **cùng danh sách đối số rỗng** nhưng trả các kết quả khác nhau do trạng thái trong môi trường thay đổi. Kiểu `() → int` không thể hiện sự phụ thuộc này.

### 19.3. Ảnh hưởng tới kiểm thử

Một test closure stateful phải quyết định:

- Tạo closure **mới** cho mỗi test để cô lập trạng thái?
- Hay cần kiểm tra **chuỗi sự kiện** trên cùng một closure?
- Có kiểm tra trường hợp reset, lỗi, retry hoặc dữ liệu không hợp lệ?
- Có trạng thái ngoài (global, DB, clock, random) làm test không tái lập?

~~~python
def test_counter_isolation():
    a = make_counter()
    b = make_counter()

    assert a() == 1
    assert a() == 2
    assert b() == 1
~~~

Test này xác nhận một số trường hợp cụ thể, không tự chứng minh mọi tính chất của triển khai nếu code hoặc điều kiện đầu vào phức tạp hơn.

### 19.4. Memoization: closure dùng trạng thái để tối ưu

**Memoization** lưu kết quả đã tính để tránh tính lại cho cùng đầu vào:

~~~python
def memoize(fn):
    cache = {}

    def wrapped(x):
        if x not in cache:
            cache[x] = fn(x)
        return cache[x]

    return wrapped


calls = {"count": 0}

def expensive(x: int) -> int:
    calls["count"] += 1
    return x * x

cached_square = memoize(expensive)

print(cached_square(5))  # 25
print(cached_square(5))  # 25
print(calls["count"])   # 1
~~~

`wrapped` là closure giữ **`fn` và dictionary `cache`**. Cùng `x=5`, chỉ lần gọi đầu phải chạy `expensive`. Nhưng ví dụ có điều kiện ngầm quan trọng:

- Đầu vào phải **hashable** để làm khóa dictionary.
- `fn` nên có kết quả phù hợp để **tái sử dụng** cho cùng `x`; nếu phụ thuộc clock hoặc dữ liệu DB mới nhất, cache có thể trả kết quả cũ.
- Cache có thể tăng theo số khóa khác nhau và chiếm bộ nhớ dài hạn.
- Có vấn đề đồng thời nếu nhiều luồng cùng gọi hàm và cùng sửa cache mà không đồng bộ.

Vì vậy memoization là một ứng dụng mạnh của **đóng gói trạng thái**, nhưng không tự biến mọi hàm thành hàm thuần hoặc mọi cache thành an toàn.

## 20. Kiểu hàm nâng cao: generic và tính tương thích

Một lời gọi hàm được coi là phù hợp khi kiểu giá trị đối số, kiểu kết quả và những điều kiện khác của hệ kiểu đều tương thích với chữ ký được yêu cầu.

### 20.1. Generic: một hợp đồng áp dụng cho nhiều loại

~~~python
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")
U = TypeVar("U")

def map_one(value: T, transform: Callable[[T], U]) -> U:
    return transform(value)

print(map_one(4, lambda x: x * 2))  # 8
print(map_one("ab", lambda s: s.upper()))  # AB
~~~

`T` và `U` là **biến kiểu**, không phải giá trị runtime. Hợp đồng mô tả: đầu vào có kiểu `T`, callback nhận `T` và trả `U`, toàn hàm trả `U`.

Trong Python, thông tin `TypeVar` và `Callable` được dùng chủ yếu bởi những công cụ/đặc tả kiểu; nó không làm runtime tự từ chối mọi đối số sai kiểu.

### 20.2. Kiểu hàm có thể chứa hàm ở đầu vào hoặc đầu ra

Một hàm nhận hàm:

\[
(A\rightarrow B)\rightarrow C.
\]

Một hàm trả hàm:

\[
A\rightarrow(B\rightarrow C).
\]

Một hàm vừa nhận hàm vừa trả hàm có thể mang dạng:

\[
(A\rightarrow B)\rightarrow(A\rightarrow C)
\]

trong một tình huống thích hợp. Khi đọc các kiểu này, **dấu ngoặc là quan trọng**: `(A→B)→C` không có cùng ý nghĩa với `A→(B→C)`.

### 20.3. Tính biến thiên của tham số và kết quả trong hệ kiểu có subtyping

Giả sử `Dog` là một kiểu con của `Animal`. Một quy tắc tổng quát cho kiểu hàm trong nhiều hệ thống subtyping an toàn là:

- Kiểu **đối số** có quan hệ *contravariant*.
- Kiểu **kết quả** có quan hệ *covariant*.

Ví dụ một hàm có thể xử lý **mọi Animal** phù hợp với nơi chỉ định truyền **Dog**, còn một hàm chắc chắn trả **Dog** phù hợp nơi chỉ cần **Animal**:

~~~text
Hàm nhận Animal có thể dùng nơi yêu cầu callback nhận Dog
  (vì mọi Dog cũng là Animal).

Hàm trả Dog có thể dùng nơi yêu cầu trả Animal
  (vì Dog là Animal).
~~~

Đây là trực giác về quy tắc kiểu hàm, **không phải khẳng định mọi ngôn ngữ hoặc mọi cách khai báo phương thức tự động dùng cùng kiểm tra biến thiên**. Những hệ thống kiểu thực có quy tắc riêng cho method, generic, optional parameters và overloads.

### 20.4. Kiểu không tự biểu diễn tác dụng phụ, độ phức tạp hay quyền truy cập

Hai hàm cùng kiểu `(str) → bool` có thể rất khác:

- Một hàm kiểm tra tiền tố của chuỗi trong bộ nhớ.
- Một hàm gọi API và chờ mạng.
- Một hàm sửa DB và trả trạng thái.
- Một hàm đọc một closure có trạng thái biến đổi.

**Hợp đồng API tốt** cần mô tả tác dụng phụ, ngoại lệ, thời gian và quyền truy cập liên quan, không chỉ ghi mỗi chữ ký kiểu.

## 21. Closure bất đồng bộ: thời điểm gọi và trạng thái đã thay đổi

Trong ứng dụng web hoặc dịch vụ có event loop, callback thường được tạo ở một thời điểm và gọi ở một thời điểm khác.

Xét JavaScript:

~~~javascript
let currentCourse = "CS-101";

const showCurrent = () => {
  console.log(currentCourse);
};

currentCourse = "CS-202";
showCurrent(); // CS-202
~~~

`showCurrent` đọc binding `currentCourse` khi được gọi, sau khi binding đã được gán lại. Chữ “capture” ở đây không có nghĩa snapshot giá trị `"CS-101"`.

### 21.1. Snapshot một giá trị bất biến trước khi tạo callback

~~~javascript
let currentCourse = "CS-101";
const fixedCourse = currentCourse;

const showFixed = () => {
  console.log(fixedCourse);
};

currentCourse = "CS-202";
showFixed(); // CS-101
~~~

Ở đây `fixedCourse` được liên kết với chuỗi nguyên thủy `"CS-101"` và không được gán lại, nên callback in giá trị đó.

**Nhưng với đối tượng mutable**, chỉ lưu một biến `const` trỏ tới đối tượng không có nghĩa đã chụp snapshot sâu:

~~~javascript
const state = { course: "CS-101" };
const show = () => console.log(state.course);

state.course = "CS-202";
show(); // CS-202
~~~

`const` ngăn gán lại binding `state`, không ngăn sửa thuộc tính `course` của đối tượng.

### 21.2. Stale closure và kết quả cũ

Một callback có thể giữ một **giá trị từ lần tạo trước** trong khi dữ liệu nghiệp vụ đã thay đổi. Ví dụ, nếu factory tạo callback với `passingScore=7`, sau này hệ thống đổi ngưỡng thành 8, closure cũ vẫn có thể dùng 7. Điều này có thể:

- **Đúng**, nếu yêu cầu “giữ quy tắc của phiên bản đã cấp”.
- **Sai**, nếu yêu cầu “luôn dùng quy tắc mới nhất”.

Không có đáp án chung. Cần xác định **hợp đồng về snapshot hay dữ liệu động**.

### 21.3. Vấn đề cleanup và hủy đăng ký

Nếu một callback bất đồng bộ vẫn còn được hàng đợi/event listener giữ, closure của nó có thể tiếp tục tồn tại ngay cả khi màn hình hoặc đối tượng nghiệp vụ ban đầu đã không còn được dùng.

Trong thiết kế thật, cần có cách **hủy đăng ký**, hủy tác vụ hoặc làm rõ quyền sở hữu vòng đời callback. Không phải cứ một biến cục bộ ra khỏi scope thì callback liên quan được thu gom ngay.

## 22. Closure và đồng thời: trạng thái kín không đồng nghĩa an toàn

Một closure có thể che trạng thái khỏi tên biến ngoài trực tiếp, nhưng **không tự làm các cập nhật thành nguyên tử**.

~~~python
def make_counter():
    count = 0

    def next_value():
        nonlocal count
        count += 1
        return count

    return next_value
~~~

Nếu nhiều luồng cùng gọi `next_value`, phép `count += 1` về mặt logic là **đọc–tính–ghi**. Không được mặc định toàn bộ là thao tác nguyên tử trong mọi bản Python/runtime hoặc trên mọi nền tảng.

### 22.1. Dùng khóa bảo vệ trạng thái chung

~~~python
from threading import Lock

def make_locked_counter():
    count = 0
    lock = Lock()

    def next_value() -> int:
        nonlocal count
        with lock:
            count += 1
            return count

    return next_value


f = make_locked_counter()
print(f())  # 1
print(f())  # 2
~~~

Closure này giữ **`count` và đối tượng `lock`**. Trong cùng một tiến trình, các lời gọi vào đường cập nhật có `with lock` được đồng bộ bởi khóa đó theo ngữ nghĩa `threading.Lock`.

**Giới hạn:** khóa này không tự đồng bộ trạng thái giữa **nhiều tiến trình hoặc nhiều máy**. Nếu số đếm được lưu trong DB hay dùng bởi nhiều instance, cần cơ chế giao dịch/atomic update ở tầng lưu trữ.

### 22.2. Phân biệt thread safety và reentrancy

- **Thread safety:** hành vi đúng khi nhiều luồng truy cập theo mô hình đã nêu.
- **Reentrancy:** một phép xử lý có thể được gọi lồng nhau hoặc tái nhập trong khi lời gọi trước chưa hoàn tất mà không gây lỗi.

Một closure giữ state mutable có thể gặp vấn đề ở một hoặc cả hai mặt. Chọn đúng khóa, kiến trúc bất biến hoặc tách mỗi request một môi trường độc lập tùy yêu cầu.

### 22.3. Race condition không bị phát hiện bởi kiểu hàm đơn giản

Kiểu `() → int` không cho biết callback có thể được gọi đồng thời, có dùng khóa, hay có cập nhật trạng thái chung. Những thuộc tính ấy cần được nêu trong hợp đồng hoặc thể hiện qua kiểu/effect/concurrency model của ngôn ngữ có hỗ trợ.

## 23. Cách C biểu diễn callback và ngữ cảnh tường minh

C hỗ trợ **con trỏ hàm**, nhưng không tự tạo lexical closure mang môi trường như Python. Một API C phổ biến nhận **hàm callback + con trỏ context**.

~~~c
#include <stdio.h>

typedef void (*Callback)(void *context, int value);

void apply(Callback cb, void *context, int value) {
    cb(context, value);
}

struct Offset {
    int amount;
};

void print_with_offset(void *context, int value) {
    struct Offset *offset = (struct Offset *)context;
    printf("%d\n", value + offset->amount);
}

int main(void) {
    struct Offset offset = {5};
    apply(print_with_offset, &offset, 10); /* in 15 */
    return 0;
}
~~~

Ở đây:

- `print_with_offset` là hàm bình thường có địa chỉ có thể dùng làm callback.
- `&offset` là con trỏ tới **dữ liệu ngữ cảnh**.
- `apply` truyền ngữ cảnh đó lại khi gọi callback.
- Callback dùng ngữ cảnh để đọc `amount=5`.

Về ý tưởng, cặp:

~~~text
(function pointer, context pointer)
~~~

đóng vai trò tương tự `(code, environment)`, nhưng **do người lập trình tự xây và quản lý**.

### 23.1. Vòng đời context là trách nhiệm cốt lõi

Trong ví dụ, `apply` gọi callback **đồng bộ trước khi `main` kết thúc**, nên `&offset` vẫn trỏ tới đối tượng hợp lệ.

Nếu API lưu `&offset` để gọi **sau khi đối tượng `offset` hết thời gian sống**, con trỏ sẽ không còn hợp lệ, gây nguy cơ truy cập bộ nhớ sai. Lúc đó cần một chiến lược quản lý sở hữu và vòng đời context phù hợp, không thể chỉ sao chép `&offset` vào một hàng đợi.

Đây là lý do closure trong ngôn ngữ quản lý bộ nhớ có thể tiện hơn, nhưng **không xóa bỏ mọi vấn đề vòng đời tài nguyên bên ngoài**.

## 24. Closure hay class/đối tượng có thể gọi?

Closure không phải cách duy nhất để đóng gói trạng thái và hành vi.

**Dạng closure:**

~~~python
def make_multiplier(factor: int):
    def multiply(x: int) -> int:
        return factor * x
    return multiply

double = make_multiplier(2)
print(double(5))  # 10
~~~

**Dạng đối tượng có `__call__`:**

~~~python
class Multiplier:
    def __init__(self, factor: int):
        self.factor = factor

    def __call__(self, x: int) -> int:
        return self.factor * x

double = Multiplier(2)
print(double(5))  # 10
~~~

Cả hai cung cấp một **đối tượng gọi được**. Cách lựa chọn phụ thuộc mục tiêu:

| Tiêu chí | Closure | Đối tượng/class có `__call__` |
| --- | --- | --- |
| Số lượng trạng thái ít, hành vi ngắn | Thường súc tích | Có thể nhiều cú pháp hơn |
| Trạng thái cần nhiều phương thức | Có thể trả nhiều closure | Class thường biểu đạt rõ hơn |
| Cần introspection và serialization có quy tắc | Tùy runtime, có thể khó | Class với dữ liệu rõ ràng thường thuận tiện hơn, nhưng không tự bảo đảm serialize được |
| Cần thay cấu hình công khai | Có thể tạo closure mới hoặc API setter | Có thể cung cấp thuộc tính/phương thức rõ |
| Cần che trạng thái khỏi caller | Biến trong scope bao quanh khó truy cập bằng tên thường | Thuộc tính/private theo quy tắc ngôn ngữ |
| Nhiều biến thể hành vi | Factory tạo nhiều closure | Nhiều class hoặc cấu hình |
| Test những chuyển trạng thái | Có thể test qua API closure | Có thể test qua method và trạng thái công khai phù hợp |

### 24.1. Closure không phải cơ chế bảo mật

Biến trong môi trường closure không tự động là bí mật được mã hóa hoặc ngăn mọi introspection. Một số runtime cho phép kiểm tra cấu trúc closure, debug hoặc truy cập metadata. Nếu đang giữ API token, mật khẩu hay dữ liệu nhạy cảm, cần quy tắc an toàn lưu trữ/quyền truy cập **ngoài việc đặt trong closure**.

### 24.2. Không biến mọi hành vi thành class

Ngược lại, nếu chỉ cần “tạo một hàm cộng thêm k” thì closure nhỏ thường rõ ràng hơn việc định nghĩa cả một class. Chọn công cụ dựa trên **hợp đồng, vòng đời và khả năng hiểu mã**, không phải một quy tắc tuyệt đối “functional tốt hơn OOP” hay ngược lại.

## 25. Ca thực tế: tạo bộ xử lý kết quả học tập bằng closure

Một nền tảng học tập có thể cần nhiều **bộ xử lý điểm** tùy chương trình đào tạo:

- Chương trình A đạt khi điểm `≥7`.
- Chương trình B đạt khi điểm `≥8`.
- Mỗi bộ xử lý đếm số lượt đánh giá đã thực hiện.
- Khi đánh giá, hệ thống ghi một sự kiện qua callback do bên ngoài cung cấp.

Thay vì lưu ngưỡng và bộ đếm vào biến toàn cục rồi viết nhiều bản sao của cùng một hàm, ta có thể dùng **một factory tạo closure độc lập**.

### 25.1. Đặc tả và kiểu hàm

Đầu vào của factory:

- `min_score`: một số nguyên ngưỡng.
- `emit`: một callback nhận mã học viên và Boolean đạt/chưa đạt.

Đầu ra của factory:

- Một hàm nhận `student_id` và `score`.
- Hàm trả về một tuple: (`passed`, `sequence`).
- `sequence` là **số lượt xử lý của chính closure đó**.
- Nếu `score` ngoài miền 0..10, ném ngoại lệ và **không tăng bộ đếm**.

Một cách mô tả kiểu là:

\[
emit:(String,Bool)\rightarrow Unit,
\]

\[
make\_grader:(Int,\ emit)\rightarrow((String,Int)\rightarrow(Bool,Int)).
\]

`Unit` ở đây biểu thị “không có dữ liệu trả về đáng quan tâm”, tương ứng ví dụ callback Python trả `None`.

### 25.2. Cài đặt minh họa

~~~python
from collections.abc import Callable

EventSink = Callable[[str, bool], None]
Grader = Callable[[str, int], tuple[bool, int]]


def make_grader(min_score: int, emit: EventSink) -> Grader:
    if not (0 <= min_score <= 10):
        raise ValueError("Ngưỡng phải thuộc 0..10")

    processed = 0

    def grade(student_id: str, score: int) -> tuple[bool, int]:
        nonlocal processed
        if not (0 <= score <= 10):
            raise ValueError("Điểm phải thuộc 0..10")

        passed = score >= min_score
        emit(student_id, passed)
        processed += 1
        return passed, processed

    return grade


events: list[tuple[str, bool]] = []

def append_event(student_id: str, passed: bool) -> None:
    events.append((student_id, passed))


grade_a = make_grader(7, append_event)
grade_b = make_grader(8, append_event)

print(grade_a("S-01", 7))  # (True, 1)
print(grade_a("S-02", 6))  # (False, 2)
print(grade_b("S-03", 7))  # (False, 1)
print(events)
~~~

Dòng cuối:

~~~text
[('S-01', True), ('S-02', False), ('S-03', False)]
~~~

### 25.3. Bảng lần vết môi trường

| Sự kiện | `processed` của A | `processed` của B | Kết quả | Sự kiện mới |
| --- | ---: | ---: | --- | --- |
| Tạo `grade_a` | 0 | Chưa có | Closure A | — |
| Tạo `grade_b` | 0 | 0 | Closure B | — |
| `grade_a("S-01",7)` | 1 | 0 | `(True,1)` | `("S-01",True)` |
| `grade_a("S-02",6)` | 2 | 0 | `(False,2)` | `("S-02",False)` |
| `grade_b("S-03",7)` | 2 | 1 | `(False,1)` | `("S-03",False)` |

Có **hai closure và hai bộ đếm riêng**, nhưng cả hai dùng chung **một callback `append_event`**. Callback đó lại sửa **một list `events` chung**. Vì vậy trạng thái “cục bộ” của từng grader không có nghĩa **mọi tác dụng phụ của cả chương trình độc lập nhau**.

### 25.4. Phân tích trạng thái trong lỗi và tác dụng phụ

Nếu `grade_a("S-04", 11)` được gọi, kiểm tra điểm xảy ra **trước** callback và trước lệnh `processed += 1`, nên theo hợp đồng:

- Hàm ném `ValueError`.
- Không thêm sự kiện nào.
- Bộ đếm A không tăng.

Nhưng nếu chính callback `emit` gây lỗi **sau khi đã thực hiện một phần tác dụng phụ**, `grade` chưa chạy lệnh tăng bộ đếm, trong khi trạng thái bên ngoài có thể đã thay đổi. Một ứng dụng sản xuất phải quyết định **ngữ nghĩa giao dịch và retry** nếu cần tính nhất quán giữa bộ đếm và kho lưu sự kiện.

### 25.5. Vì sao thiết kế này dễ kiểm thử?

Có thể cung cấp một callback giả thu thập sự kiện vào list chỉ dùng trong test:

~~~python
def test_grader():
    seen = []

    def fake_sink(student_id: str, passed: bool) -> None:
        seen.append((student_id, passed))

    grade = make_grader(7, fake_sink)

    assert grade("S-01", 7) == (True, 1)
    assert grade("S-02", 5) == (False, 2)
    assert seen == [("S-01", True), ("S-02", False)]
~~~

Test **không cần gửi dữ liệu tới DB/mạng**, vì hàm `emit` được truyền từ ngoài. Đây là sự kết hợp của **function value**, **higher-order function**, **closure** và **dependency injection**.

### 25.6. Những phần không được suy ra từ demo

Đoạn code minh họa chưa bảo đảm:

- Hai luồng gọi `grade_a` đồng thời không xảy ra tranh chấp bộ đếm.
- Callback ghi DB hoàn tất hoặc giao dịch có tính nguyên tử.
- Chỉ người có quyền mới gọi grader cho một học viên.
- Yêu cầu gửi lại không tạo sự kiện trùng.
- Dữ liệu từ API luôn có đúng kiểu `int`; annotation không thay validation ở ranh giới tin cậy.
- Hàm thích hợp để cấp chứng chỉ hoặc tính điểm thực tế khi chưa có đặc tả nghiệp vụ tương ứng.

Closure **giúp tổ chức trạng thái và hành vi**, không tự cung cấp những bảo đảm về bảo mật, dữ liệu bền vững hoặc đồng thời.

## 26. Các ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “`f = g` gọi hàm g.” | Lệnh đó gán một giá trị hàm; `g()` mới là lời gọi không đối số. |
| “Hàm không thể nằm trong list/dict.” | Trong ngôn ngữ có first-class functions, giá trị hàm có thể được lưu/truyền như dữ liệu. |
| “Mọi callable đều là hàm khai báo bằng def.” | Đối tượng có `__call__` và một số loại thực thể khác cũng có thể callable. |
| “Kiểu `Int → Int` bảo đảm tính đúng nghiệp vụ.” | Kiểu chỉ mô tả một phần hợp đồng; cùng kiểu có thể tính khác nhau. |
| “Kiểu hàm nói rõ mọi tác dụng phụ.” | Chữ ký đơn giản thường không biểu diễn I/O, trạng thái, ngoại lệ hoặc race condition. |
| “Closure là một hàm không tên.” | Hàm có tên cũng có thể là closure; ý nghĩa nằm ở môi trường được giữ. |
| “Closure chỉ là một hàm lồng nhau.” | Một hàm lồng nhau dùng liên kết từ scope bên ngoài; closure là giá trị hàm cùng môi trường cần thiết. |
| “Closure luôn chụp giá trị tại lúc tạo.” | Quy tắc capture phụ thuộc ngôn ngữ; Python thường đọc binding khi gọi. |
| “Mọi closure tạo trong vòng lặp Python đều giữ i riêng.” | Vòng lặp `for` thường dùng lại binding, nên dễ gặp late binding. |
| “Python cần nonlocal để sửa list ngoài.” | `nonlocal` cần khi gán lại liên kết ở enclosing scope, không cần chỉ để `list.append`. |
| “Hai closure tạo ở hai lần gọi factory có chung mọi biến.” | Mỗi lời gọi factory thường tạo môi trường của riêng nó. |
| “Hai closure từ cùng lần gọi factory không chia sẻ state.” | Chúng có thể chia sẻ đúng liên kết của cùng môi trường. |
| “Một closure thuần vì chỉ có đầu vào và return.” | Nếu đọc state mutable hoặc gây I/O, có thể không thuần. |
| “Memoization luôn đúng và không tốn RAM.” | Cache cần hợp đồng về giá trị ổn định, giới hạn bộ nhớ, khóa hợp lệ và đồng thời. |
| “Callback chắc chắn chạy bất đồng bộ.” | Callback có thể chạy ngay hoặc sau, tùy API. |
| “`@decorator` chỉ đổi tên hiển thị của hàm.” | Decorator có thể thay giá trị hàm bằng wrapper và đổi hành vi thực thi. |
| “Partial application và currying là cùng một định nghĩa.” | Partial cố định đối số, currying chuyển cấu trúc kiểu gọi. |
| “Closure là vùng bảo mật không thể xem/đụng tới.” | Không phải ranh giới bảo mật; runtime/debugger có thể có introspection. |
| “Một closure có biến kín tự an toàn đa luồng.” | Cần xem atomicity, synchronization và các phụ thuộc ngoài. |
| “Con trỏ hàm trong C tự bắt mọi biến địa phương.” | C thường cần truyền context tường minh, phải quản lý lifetime. |
| “Class luôn tốt hơn closure hoặc ngược lại.” | Cần chọn theo số lượng trạng thái, hợp đồng, vòng đời và khả năng bảo trì. |

## 27. Bài tập có đáp án và giải thích

### Bài 1. Hàm hay kết quả hàm?

**Đề:**

~~~python
def add_one(x):
    return x + 1

f = add_one
print(f(4))
~~~

**Đáp án:** In `5`. Lệnh `f=add_one` gán một giá trị hàm; `f(4)` mới gọi hàm.

### Bài 2. Truyền callback đúng cách

**Đề:**

~~~python
def say():
    print("hello")

def call_later(fn):
    fn()

call_later(say)
~~~

**Đáp án:** In `hello` một lần. Nếu thay đối số bằng `say()`, `say` chạy trước, trả `None`; `call_later` sau đó cố gọi `None` và ném `TypeError`.

### Bài 3. Kiểu hàm

**Đề:** Hàm `is_even(x: int) -> bool` có kiểu sơ lược nào? Hàm `combine(a: str,b: str)->str` thì sao?

**Đáp án:** Lần lượt `Int → Bool` và `(String,String) → String`. Các kiểu này chưa nói hết tác dụng phụ hay điều kiện trước/sau.

### Bài 4. Hàm bậc cao

**Đề:**

~~~python
def apply(f, x):
    return f(x)

print(apply(lambda n: n * 3, 4))
~~~

**Đáp án:** In `12`. `apply` là hàm bậc cao vì nhận một hàm làm đối số; lambda tạo hàm nhân ba.

### Bài 5. Closure giữ liên kết

**Đề:**

~~~python
def outer():
    x = 5
    def inner():
        return x + 1
    return inner

f = outer()
print(f())
~~~

**Đáp án:** In `6`. `inner` là closure đọc `x` ở môi trường của lời gọi `outer` đã tạo ra nó.

### Bài 6. Hai môi trường độc lập

**Đề:**

~~~python
def factory(k):
    return lambda x: x + k

a = factory(2)
b = factory(5)
print(a(3), b(3))
~~~

**Đáp án:** In `5 8`. Hai lời gọi `factory` tạo các liên kết `k` riêng.

### Bài 7. nonlocal

**Đề:**

~~~python
def make_counter():
    n = 0
    def next_value():
        nonlocal n
        n += 1
        return n
    return next_value

a = make_counter()
print(a(), a(), a())
~~~

**Đáp án:** In `1 2 3`. Cả ba lần gọi dùng cùng liên kết `n` trong một closure, được cập nhật sau mỗi lần.

### Bài 8. Bỏ nonlocal

**Đề:** Nếu xóa `nonlocal n` khỏi hàm `next_value` của bài 7, điều gì xảy ra?

**Đáp án:** Khi gọi `next_value`, Python xem `n` là tên cục bộ vì có phép gán `n+=1`. Vế phải cố đọc trước khi biến cục bộ được khởi tạo, nên ném `UnboundLocalError`.

### Bài 9. Mutation không cần nonlocal

**Đề:**

~~~python
def make_accumulator():
    values = []
    def add(x):
        values.append(x)
    def read():
        return list(values)
    return add, read

add, read = make_accumulator()
add(2)
add(4)
print(read())
~~~

**Đáp án:** In `[2,4]`. `add` sửa list được `values` trỏ tới, không gán lại tên `values` nên không cần `nonlocal`.

### Bài 10. Late binding

**Đề:**

~~~python
funcs = [lambda: i for i in range(4)]
print([f() for f in funcs])
~~~

**Đáp án:** Trong Python 3, in `[3,3,3,3]`. Các lambda trong cùng comprehension này cùng tham chiếu tới binding `i` của phạm vi comprehension, cuối cùng mang giá trị 3 khi các hàm được gọi.

### Bài 11. Sửa late binding

**Đề:** Thay `lambda: i` ở bài 10 bằng `lambda i=i: i` thì kết quả là gì?

**Đáp án:** In `[0,1,2,3]` vì mỗi giá trị mặc định được đánh giá lúc lambda tương ứng được tạo.

### Bài 12. JavaScript var và let

**Đề:** Hai vòng `for(var i=0;i<3;i++)` và `for(let i=0;i<3;i++)` đều lưu `()=>i` rồi gọi sau khi vòng kết thúc. Kết quả là gì?

**Đáp án:** Với `var` thường là `[3,3,3]`; với `let` theo cấu trúc này là `[0,1,2]`. Quy tắc tạo binding mỗi lượt với `let` là khác biệt chính.

### Bài 13. Gán lại hay sửa đối tượng?

**Đề:**

~~~python
def outer():
    xs = [1]
    def read():
        return xs
    def replace():
        nonlocal xs
        xs = [9]
    return read, replace

read, replace = outer()
old = read()
replace()
print(old, read())
~~~

**Đáp án:** In `[1] [9]`. `replace` gán lại liên kết `xs` với list mới; `old` vẫn giữ list cũ.

### Bài 14. Hai closure chia sẻ môi trường

**Đề:**

~~~python
def make_pair():
    n = 0
    def inc():
        nonlocal n
        n += 1
    def read():
        return n
    return inc, read

inc, read = make_pair()
inc()
inc()
print(read())
~~~

**Đáp án:** In `2`. Cả hai hàm dùng cùng liên kết `n` trong môi trường tạo ra chúng.

### Bài 15. Currying

**Đề:**

~~~python
def add(a):
    return lambda b: a + b

print(add(4)(7))
~~~

**Đáp án:** In `11`. `add(4)` trả một hàm dùng `a=4`; gọi hàm đó với 7 cho 11.

### Bài 16. Composition có thứ tự

**Đề:**

~~~python
def compose(g, f):
    return lambda x: g(f(x))

double = lambda x: x * 2
plus_one = lambda x: x + 1

print(compose(double, plus_one)(3))
print(compose(plus_one, double)(3))
~~~

**Đáp án:** In `8` rồi `7`. Thứ tự `g(f(x))` rất quan trọng.

### Bài 17. Callback tạo sự kiện

**Đề:**

~~~python
events = []

def make_callback(tag):
    def cb(value):
        events.append((tag, value))
    return cb

a = make_callback("A")
b = make_callback("B")
a(1)
b(2)
print(events)
~~~

**Đáp án:** In `[('A',1),('B',2)]` theo biểu diễn list/tuple Python có khoảng trắng thích hợp là `[('A', 1), ('B', 2)]`. Hai closure giữ tag khác nhau nhưng cùng sửa `events` chung.

### Bài 18. Bộ nhớ của cache

**Đề:** Một closure memoization dùng dictionary để lưu một kết quả cho mỗi đầu vào phân biệt. Nếu đã gọi với `m` khóa khác nhau, bộ nhớ cache tăng theo bậc nào, giả sử mỗi khóa và giá trị có kích thước cố định?

**Đáp án:** Bộ nhớ cần thiết thường là **O(m)** cho `m` mục, ngoài overhead của dictionary. Việc dùng closure không làm bộ nhớ cache tự biến mất khi hàm còn được giữ và dùng tiếp.

### Bài 19. Callback lỗi

**Đề:** Một hàm wrapper gọi `callback()` rồi in `"done"`. Nếu callback ném ngoại lệ không được xử lý, `"done"` có chắc được in không?

**Đáp án:** Không. Luồng thực thi rời hàm trước khi chạy lệnh in tiếp theo, trừ khi có xử lý ngoại lệ hoặc `finally` phù hợp. Kết quả phụ thuộc cấu trúc kiểm soát lỗi.

### Bài 20. Closure và tiền xử lý

**Đề:** Một hàm factory xây bảng tra cứu `O(n)` rồi trả closure truy vấn `O(1)`. Nếu có `q` truy vấn, tổng chi phí tính toán trong mô hình này là bao nhiêu?

**Đáp án:** `O(n+q)`, giả sử mỗi lần truy vấn `O(1)` và không tính thêm chi phí I/O. Nếu `q` lớn, đóng gói bảng đã tính trong closure giúp tránh xây lại `O(n)` ở mỗi lần gọi.

### Bài 21. C callback và lifetime

**Đề:** Một API C đăng ký callback với con trỏ ngữ cảnh trỏ tới biến cục bộ của một hàm đã trả về. Về sau API gọi callback. Điều gì có thể sai?

**Đáp án:** Đối tượng cục bộ có thể đã hết thời gian sống; dereference con trỏ ngữ cảnh khi không còn hợp lệ có thể gây **undefined behavior**. Phải bảo đảm vòng đời dữ liệu context bao phủ mọi lần callback có thể xảy ra hoặc dùng chiến lược sở hữu phù hợp.

### Bài 22. Kiểu hàm và side effect

**Đề:** Hai callback đều có kiểu `(str) → bool`. Một callback đọc dữ liệu RAM, callback khác gọi mạng. Chữ ký giống nhau có đủ để kết luận chi phí và tác dụng phụ giống nhau không?

**Đáp án:** Không. Kiểu hàm đơn giản không tự mô tả độ trễ, I/O, ngoại lệ, trạng thái bên ngoài hoặc quyền truy cập. Cần hợp đồng bổ sung.

## 28. Checklist thiết kế hàm, closure và callback

Trước khi dùng một hàm như giá trị hoặc thiết kế factory trả closure, hãy hỏi:

1. **Hàm được truyền hay đã được gọi?** `f` và `f()` có được phân biệt?
2. **Kiểu hàm là gì?** Số lượng, loại đối số, kiểu kết quả, khả năng ném lỗi?
3. **Hợp đồng nghiệp vụ có gì ngoài kiểu?** Tiền điều kiện, hậu điều kiện, tính thuần, độ trễ?
4. **Biến tự do nào được dùng?** Chúng đến từ lexical scope nào?
5. **Môi trường được tạo lúc nào?** Mỗi lần gọi factory hay nhiều closure chung một lần gọi?
6. **Liên kết có thể bị gán lại không?** Có cần `nonlocal`?
7. **Đối tượng bị bắt giữ có thể sửa không?** Có alias bên ngoài?
8. **Capture là snapshot hay liên kết động?** Quy tắc theo ngôn ngữ nào?
9. **Có bẫy vòng lặp/late binding không?** Python `lambda i=i` hoặc factory có phù hợp?
10. **Closure có trạng thái ẩn không?** Việc kiểm thử có cần tạo closure mới mỗi ca?
11. **Callback được gọi khi nào?** Đồng bộ, event loop, thread hay tiến trình khác?
12. **Hàm có thể ném ngoại lệ không?** Wrapper có cần `try/finally`?
13. **Tài nguyên nào được giữ lâu?** Có kế hoạch hủy đăng ký callback hoặc giải phóng context không?
14. **Closure được gọi đồng thời không?** Cần khóa hoặc thiết kế bất biến?
15. **Có cache không?** Chính sách hết hạn, giới hạn bộ nhớ và nguồn dữ liệu động ra sao?
16. **Cách giao tiếp với DB/network có an toàn không?** Cần xác thực, phân quyền, transaction, retry?
17. **Có thể test bằng fake callback/repository không?** Kết quả có tái lập được?
18. **Nên dùng closure hay class?** Đâu là giao diện đơn giản nhất vẫn rõ vòng đời và trạng thái?
19. **Có đo chi phí tổng không?** Hàm được gọi bao nhiêu lần, thân hàm có phức tạp thế nào?
20. **Kết luận có đúng phạm vi không?** Đừng biến ví dụ tuần tự thành bảo đảm đồng thời hoặc bảo mật.

## 29. Bảng thuật ngữ

| Thuật ngữ | Cách hiểu ngắn gọn |
| --- | --- |
| **Function type** | Kiểu mô tả cách hàm nhận đối số và trả kết quả |
| **Signature** | Thông tin khai báo giao diện gọi hàm, có thể gồm tên/kiểu/tham số mặc định |
| **Function value** | Một giá trị biểu diễn hàm có thể được truyền, lưu hoặc gọi |
| **First-class function** | Khả năng dùng hàm như một giá trị ở các vị trí chính trong ngôn ngữ |
| **Higher-order function** | Hàm nhận hàm làm đối số hoặc trả hàm làm kết quả |
| **Callable** | Đối tượng có thể được gọi theo quy tắc của ngôn ngữ |
| **Lambda** | Biểu thức tạo giá trị hàm ở một số ngôn ngữ |
| **Lexical scope** | Phạm vi tên dựa trên cấu trúc từ vựng nơi hàm được định nghĩa |
| **Dynamic scope** | Phạm vi tên dựa trên đường gọi runtime trong những ngôn ngữ hỗ trợ |
| **Free variable** | Tên được tham chiếu trong thân hàm nhưng không được ràng buộc ngay tại thân đó |
| **Binding** | Liên kết một tên với giá trị, vị trí hoặc đối tượng theo mô hình |
| **Closure** | Giá trị hàm kèm môi trường từ vựng cần thiết để thực thi |
| **Capture** | Cách một hàm giữ hoặc truy cập các liên kết/dữ liệu từ môi trường ngoài |
| **Nonlocal** | Cú pháp Python để gán vào liên kết ở phạm vi hàm bao quanh |
| **Rebinding** | Đổi liên kết tên sang đối tượng/giá trị khác |
| **Mutation** | Sửa nội dung một đối tượng hoặc vùng trạng thái có thể thay đổi |
| **Aliasing** | Nhiều đường tham chiếu cùng trỏ một đối tượng |
| **Late binding** | Đọc liên kết tại thời điểm sử dụng, dễ tạo bẫy closure trong vòng lặp |
| **Partial application** | Cố định một số đối số để tạo hàm với ít đối số còn lại |
| **Currying** | Chuyển một hàm nhiều đối số thành chuỗi hàm một đối số |
| **Composition** | Kết hợp hàm theo quan hệ `g(f(x))` |
| **Decorator** | Cơ chế nhận hàm/đối tượng rồi trả một đối tượng dùng thay để thay đổi hành vi/metadata |
| **Callback** | Hàm được chuyển cho thành phần khác để gọi vào thời điểm thích hợp |
| **Dependency injection** | Cung cấp phụ thuộc từ bên ngoài thay vì tự cố định cách lấy phụ thuộc |
| **Pure function** | Hàm không có tác dụng phụ quan sát được và có kết quả chỉ do đầu vào quyết định trong mô hình |
| **Memoization** | Lưu kết quả đã tính để tái sử dụng cho đầu vào tương ứng |
| **Lifetime** | Khoảng thời gian đối tượng/tài nguyên còn tồn tại hợp lệ |
| **Environment** | Các liên kết cần thiết để tra cứu biến khi hàm thực thi |
| **Thread safety** | Khả năng hành xử đúng khi có truy cập đồng thời theo mô hình đã nêu |
| **Effect system** | Hệ kiểu/cơ chế mô tả hoặc kiểm soát tác dụng phụ của phép tính |

## 30. Tổng kết: hàm là dữ liệu, closure là dữ liệu kèm ngữ cảnh

**Kiểu hàm** trả lời câu hỏi một giá trị có thể được **gọi như thế nào**. Nó mô tả đối số và kiểu kết quả, nhưng không tự cho biết hàm có đúng nghiệp vụ, chạy nhanh, thuần, có an toàn đồng thời hoặc bảo mật hay không.

**Giá trị hàm** cho phép truyền hành vi như dữ liệu: dùng `map` và `filter`, chọn thao tác qua dictionary, truyền callback, hợp thành hành vi, tạo decorator hoặc hoán đổi các phụ thuộc trong kiểm thử. Đây là nền tảng của **hàm bậc cao** và nhiều API hiện đại.

**Closure** mang thêm một điều thiết yếu: **môi trường từ vựng để thân hàm có thể đọc và, trong điều kiện ngôn ngữ cho phép, cập nhật những liên kết bên ngoài thân hàm**. Nhờ closure, một factory có thể tạo các bộ đếm độc lập, callback ghi nhớ ID học viên, bộ giải với cấu hình riêng hoặc hàm đã cố định một phần tham số.

Nhưng closure không mặc nhiên chụp một bản sao bất biến, không phải cơ chế giữ bí mật tuyệt đối và không tự bảo đảm an toàn đồng thời. Hiểu **binding, mutation, aliasing, lifetime, lỗi và tác dụng phụ** mới giúp dùng nó đúng.

Từ nền tảng này, người học có thể nối **kiểu dữ liệu, logic hàm, cấu trúc dữ liệu, tính đúng chương trình, chi phí thuật toán và kiến trúc ứng dụng** thành một mô hình chung: *một hàm là một giá trị có giao diện gọi; một closure là một giá trị hàm giữ đúng ngữ cảnh cần thiết để lời gọi có ý nghĩa ở thời điểm khác và vị trí khác trong chương trình*.



