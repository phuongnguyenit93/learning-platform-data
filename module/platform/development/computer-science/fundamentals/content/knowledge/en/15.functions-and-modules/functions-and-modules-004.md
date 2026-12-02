# Truyền giá trị, truyền tham chiếu và chia sẻ đối tượng

Khi gọi một hàm, chương trình cần quyết định **tham số của hàm liên hệ thế nào với dữ liệu ở nơi gọi**. Một người mới học có thể thấy hai đoạn mã đều “truyền danh sách vào hàm”, nhưng một đoạn làm thay đổi danh sách bên ngoài, đoạn kia thì không:

~~~python
def add_item(items):
    items.append("mới")

def replace_items(items):
    items = ["mới"]

a = ["cũ"]
add_item(a)
print(a)                 # ['cũ', 'mới']

replace_items(a)
print(a)                 # ['cũ', 'mới'] — không bị thay bằng ['mới']
~~~

Để hiểu kết quả, cần phân biệt **giá trị được truyền**, **biến/địa chỉ mà người gọi sở hữu**, **đối tượng trong bộ nhớ**, **tham chiếu tới đối tượng**, và hai hành động khác nhau là **thay đổi đối tượng** (*mutation*) với **gán lại biến** (*rebinding*). Trong các ngôn ngữ khác nhau, thuật ngữ “truyền giá trị”, “truyền tham chiếu”, “con trỏ” và “chia sẻ đối tượng” có định nghĩa cụ thể; không thể lấy một cách giải thích duy nhất áp dụng máy móc cho mọi ngôn ngữ.

Bài học **“Truyền giá trị, truyền tham chiếu và chia sẻ đối tượng”** thuộc chương **Hàm và mô-đun** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Nội dung nối tư duy tính toán, biểu diễn dữ liệu, logic và độ đúng chương trình với thiết kế API, cấu trúc dữ liệu, bộ nhớ, hiệu năng và các tình huống trong hệ điều hành, mạng, cơ sở dữ liệu.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **đối số** (*argument*) tại nơi gọi với **tham số** (*parameter*) trong hàm.
2. Giải thích **truyền theo giá trị** (*pass-by-value*), **truyền theo tham chiếu** (*pass-by-reference*) và **truyền theo chia sẻ đối tượng** (*call-by-sharing/pass-by-object-sharing*) theo ngữ nghĩa cụ thể.
3. Phân biệt **gán lại tham số** với **thay đổi nội dung đối tượng mà tham số trỏ tới**.
4. Vẽ sơ đồ hai biến cùng tham chiếu một đối tượng; theo dõi danh tính, alias và sự thay đổi.
5. Dự đoán kết quả mã Python, JavaScript, Java và C/C++ khi hàm nhận scalar, container hoặc tham chiếu/con trỏ.
6. Hiểu tại sao **mutable** và **immutable** không đồng nghĩa với “tham trị” và “tham chiếu”.
7. Viết hợp đồng hàm nêu rõ có được **sửa đối số**, **giữ tham chiếu**, **trả bản sao** hay **có tác dụng phụ** không.
8. Nhận ra rủi ro từ sao chép nông, sao chép sâu, đối số mặc định mutable, aliasing và thay đổi đồng thời.
9. Phân tích chi phí truyền dữ liệu, tạo bản sao, giữ tham chiếu và tuần tự hóa khi đi qua mạng.
10. Thiết kế và kiểm thử các hàm, mô-đun ít gây bất ngờ, dễ bảo trì và đúng với đặc tả.

## 2. Đối số, tham số, biến và đối tượng là gì?

Xét lời gọi:

~~~python
def calculate_total(price, quantity):
    return price * quantity

unit_price = 120_000
amount = 3
result = calculate_total(unit_price, amount)
~~~

- `price` và `quantity` là **tham số hình thức** trong định nghĩa hàm.
- `unit_price` và `amount` là những biểu thức đối số được đánh giá tại lời gọi.
- Kết quả của việc đánh giá đối số được ràng buộc với tham số theo **ngữ nghĩa gọi hàm của ngôn ngữ**.
- `result` là một biến ở phạm vi người gọi được gán giá trị trả về.

Với Python, biến là **tên được ràng buộc tới đối tượng**; không nên hình dung mọi biến đều là một “hộp chứa trực tiếp các bit của giá trị” theo cùng cách. Với C, một biến đối tượng thường chỉ một vùng lưu trữ kiểu cụ thể. Với C++ tham chiếu, một tên tham chiếu còn có quy tắc ràng buộc đặc biệt. Những mô hình này có điểm chung ở cấp tư duy, nhưng không có cùng ngữ nghĩa bộ nhớ.

### 2.1. Ba câu hỏi khi gọi hàm

Khi đọc mã, hãy hỏi riêng:

1. **Giá trị nào được chuyển qua ranh giới lời gọi?** Một số nguyên, một bản sao cấu trúc, một con trỏ, một tham chiếu đến đối tượng, hay một cơ chế khác?
2. **Tham số của hàm có thể đổi ràng buộc của biến người gọi không?** Ví dụ gán `parameter = ...` có làm `caller_variable` trỏ sang đối tượng khác không?
3. **Hàm có thể sửa cùng đối tượng mà người gọi đang dùng không?** Ví dụ `parameter.append(...)` hoặc `parameter.field = ...` có quan sát được bên ngoài không?

Các câu trả lời này không luôn giống nhau. Một hàm có thể **không thể gán lại biến người gọi** nhưng vẫn **sửa một đối tượng mà cả hai bên tham chiếu**.

### 2.2. Biểu đồ ràng buộc tên và đối tượng

Trước lời gọi `add_item(a)`:

~~~text
Phạm vi người gọi:
  a ─────────────┐
                 v
          LIST #1 ["cũ"]
~~~

Trong lúc chạy hàm:

~~~text
Phạm vi người gọi:    Phạm vi hàm:
  a ─────────────┐      items ──────┐
                 v                   │
          LIST #1 ["cũ"] <───────────┘
~~~

Hai tên cùng tham chiếu tới **LIST #1**. Khi gọi `items.append("mới")`, đối tượng LIST #1 được thay đổi; cả `a` và `items` quan sát cùng dữ liệu đã thay đổi.

Nếu trong hàm dùng `items = ["mới"]`:

~~~text
Phạm vi người gọi:              Phạm vi hàm:
  a ──> LIST #1 ["cũ","mới"]       items ──> LIST #2 ["mới"]
~~~

Chỉ ràng buộc của tên `items` trong hàm đổi sang LIST #2. Tên `a` của người gọi **không bị gán lại**. Đó là điểm cốt lõi để hiểu cơ chế gọi hàm của Python.

## 3. Truyền theo giá trị (*pass-by-value*)

Trong ngữ nghĩa truyền theo giá trị, kết quả của biểu thức đối số được **dùng để khởi tạo một tham số riêng** ở phía hàm. Thay đổi biến tham số (một lvalue cục bộ) không tự thay đổi biến của người gọi.

### 3.1. Số nguyên trong C: bản sao giá trị

~~~c
#include <stdio.h>

void increment(int number) {
    number = number + 1;
}

int main(void) {
    int n = 10;
    increment(n);
    printf("%d\n", n); // 10
    return 0;
}
~~~

`n` được đánh giá thành một giá trị nguyên rồi truyền vào tham số `number`. Bên trong hàm, `number` là tham số riêng. Gán `number = number + 1` **không đổi** `n`.

Có thể hình dung:

~~~text
Người gọi:   n      = 10
                    |
                    | sao chép giá trị
                    v
Hàm:         number = 10 -> 11

Trả về:      n vẫn = 10
~~~

Lập luận này đúng theo ngữ nghĩa của tham số `int` trong C. Trình biên dịch có thể truyền giá trị qua thanh ghi hoặc ngăn xếp theo quy ước gọi hàm; **vị trí vật lý không định nghĩa cơ chế ngôn ngữ**.

### 3.2. Truyền giá trị có thể là sao chép một cấu trúc

Trong C, một `struct` được truyền như tham số không phải con trỏ sẽ có **giá trị cấu trúc được sao chép** theo ngữ nghĩa ngôn ngữ:

~~~c
#include <stdio.h>

typedef struct {
    int x;
    int y;
} Point;

void move_copy(Point p) {
    p.x += 100;
}

int main(void) {
    Point original = {2, 5};
    move_copy(original);
    printf("%d\n", original.x); // 2
    return 0;
}
~~~

Ở ví dụ, bản sao của hai trường nằm trong tham số `p`; thay đổi `p.x` không đổi `original.x`.

**Cẩn thận với thành phần là con trỏ:** nếu một cấu trúc chứa con trỏ, sao chép cấu trúc sẽ sao chép **giá trị con trỏ**, không tự sao chép đối tượng mà con trỏ chỉ tới. Khi ấy hàm vẫn có thể sửa dữ liệu dùng chung thông qua con trỏ được sao chép.

### 3.3. Tham trị không nhất thiết sao chép toàn bộ dữ liệu được trỏ tới

Đây là bẫy quan trọng khi diễn giải câu “ngôn ngữ X truyền tham trị”. Nếu giá trị của biến là **một con trỏ hoặc một tham chiếu đến đối tượng**, việc sao chép giá trị đó cho tham số chỉ sao chép **đầu mối truy cập**, không phải toàn bộ đồ thị đối tượng phía sau.

Trong C, con trỏ là một giá trị. Trong Java, giá trị biến kiểu tham chiếu là một **tham chiếu đối tượng** và được truyền theo giá trị. Trong JavaScript, các đối tượng được truy cập qua giá trị tham chiếu; tham số được khởi tạo bằng giá trị đối số. Trong Python, ràng buộc tham số với đối tượng còn được mô tả thuận tiện là **chia sẻ đối tượng**. Tên gọi khác nhau nhưng cách dự đoán gán lại và mutation có những điểm gần nhau.

## 4. Truyền theo tham chiếu (*pass-by-reference*) đúng nghĩa

Với truyền tham chiếu theo một mô hình ngôn ngữ có tham số **tham chiếu tới biến/lvalue** của người gọi, việc gán thông qua tham số có thể thay đổi đối tượng hoặc biến đích được tham chiếu, thay vì chỉ đổi một bản sao giá trị cục bộ.

C++ cung cấp ví dụ rõ với **tham số tham chiếu**:

~~~cpp
#include <iostream>

void increment(int& number) {
    number += 1;
}

int main() {
    int n = 10;
    increment(n);
    std::cout << n << '\n'; // 11
}
~~~

Ở đây, `int& number` là một tham chiếu C++ được ràng buộc tới `n`. Phép cập nhật `number += 1` tác động tới chính đối tượng nguyên mà `n` chỉ định.

### 4.1. Sơ đồ tham chiếu

~~~text
Người gọi:   n = 10
                 ^
                 |
Hàm:       int& number
                 |
            number += 1

Sau hàm:     n = 11
~~~

Trong C++, **tham số bằng tham chiếu** có ngữ nghĩa khác tham số bằng giá trị. Tuy nhiên không phải mọi sử dụng dấu `&` trong mã C/C++ đều là cùng cơ chế: `&n` trong biểu thức C tạo **địa chỉ của n**, còn `int& number` trong C++ khai báo kiểu **tham chiếu**.

### 4.2. Truyền tham chiếu chỉ-đọc và khả năng tối ưu

Trong C++, `const T&` thường dùng để cho hàm **đọc một đối tượng T** mà không tạo bản sao đối tượng T chỉ vì truyền tham số:

~~~cpp
#include <string>

std::size_t name_length(const std::string& name) {
    return name.size();
}
~~~

Theo kiểu tham số, hàm không được sửa đối tượng thông qua `name`. Nhưng `const` ở đây **không tự biến một đối tượng do nơi khác sở hữu thành bất biến toàn cục**: còn phải xét các alias khác, thời gian sống và khả năng có đồng thời. Ngoài ra chi phí truyền hay tối ưu thực tế phụ thuộc trình biên dịch và kiểu đối tượng; với giá trị nhỏ như `int`, truyền theo giá trị thường rất đơn giản và hiệu quả.

### 4.3. Phân biệt tham chiếu và con trỏ trong C/C++

Một hàm C nhận con trỏ:

~~~c
#include <stdio.h>

void increment_by_pointer(int *number) {
    if (number != NULL) {
        *number += 1;
    }
}

int main(void) {
    int n = 10;
    increment_by_pointer(&n);
    printf("%d\n", n); // 11
    return 0;
}
~~~

C vẫn **truyền theo giá trị**: nó sao chép **giá trị con trỏ** vào tham số `number`. Hàm dùng `*number` để truy cập và sửa đối tượng gốc. Cách này có tác dụng giống “sửa qua tham chiếu” đối với người gọi, nhưng về ngữ nghĩa tham số C thì **không biến C thành ngôn ngữ truyền tham chiếu**.

Phân biệt này đặc biệt quan trọng khi đọc chữ ký hàm API hoặc phân tích việc một hàm có thể thay đổi cái gì.

## 5. Chia sẻ đối tượng (*call-by-sharing*) trong Python

Python thường được giải thích theo **pass-by-object-reference**, **call-by-sharing**, hoặc **pass-by-assignment**. Cách diễn đạt chính xác ở cấp người học là:

> Khi gọi một hàm, mỗi tham số trở thành tên cục bộ được **ràng buộc tới đối tượng** là kết quả đánh giá đối số. Gán lại tên tham số không gán lại tên của người gọi; nhưng nếu đối tượng có thể thay đổi, các alias có thể cùng quan sát mutation.

### 5.1. Gán lại tham số: không đổi tên người gọi

~~~python
def rebind_number(number: int) -> None:
    number = number + 10
    print("Trong hàm:", number)

x = 5
rebind_number(x)       # Trong hàm: 15
print("Ngoài hàm:", x) # Ngoài hàm: 5
~~~

Đối tượng nguyên 5 không bị “đổi thành 15”; biểu thức `number + 10` tạo một giá trị nguyên mới, và tên `number` được **gán lại**. Tên `x` vẫn ràng buộc với giá trị nguyên 5.

### 5.2. Mutation: thay đổi đối tượng đang chia sẻ

~~~python
def append_tag(tags: list[str]) -> None:
    tags.append("new")

labels = ["hot"]
append_tag(labels)
print(labels)  # ['hot', 'new']
~~~

`append` sửa đối tượng list. Người gọi và hàm cùng có tham chiếu tới list ấy, nên sau lời gọi người gọi thấy phần tử mới.

**Đây không phải bằng chứng Python có thể gán lại trực tiếp biến của người gọi bằng cách `tags = other_list`.** Để kiểm tra khác biệt, xem ví dụ tiếp theo.

### 5.3. Cùng kiểu tham số list, nhưng gán lại không sửa list gốc

~~~python
def replace_local(items: list[str]) -> None:
    items = ["fresh"]
    items.append("added")

values = ["old"]
replace_local(values)

print(values)  # ['old']
~~~

Trong hàm, tên `items` được gán lại sang list mới trước khi thực hiện `append`. Mutation tác động tới **list mới**, không phải list cũ của người gọi.

### 5.4. Gán theo lát cắt: sửa nội dung list gốc

Nếu muốn thay thế **nội dung list hiện có**:

~~~python
def replace_contents(items: list[str]) -> None:
    items[:] = ["fresh", "added"]

values = ["old"]
alias = values

replace_contents(values)

print(values)           # ['fresh', 'added']
print(alias)            # ['fresh', 'added']
print(alias is values)  # True
~~~

`items[:] = ...` là một phép **gán vào lát cắt của list**, làm thay đổi đối tượng list hiện có. Vì `alias` cũng trỏ tới chính list đó, nó thấy nội dung mới. Ngược lại `items = [...]` chỉ gán lại một tên cục bộ.

### 5.5. Quy tắc đọc mã quan trọng

Trong Python, cần xác định **đích của phép gán**:

| Câu lệnh trong hàm | Bản chất | Có thể thay đổi dữ liệu người gọi đang quan sát? |
|---|---|---|
| `x = other` | Gán lại tên cục bộ | Không, chỉ do gán lại tên |
| `x += 1` với `int` | Tạo giá trị nguyên mới rồi gán tên | Không đổi biến người gọi |
| `items.append(v)` | Mutation list | Có, nếu cùng list được chia sẻ |
| `items[0] = v` | Mutation list | Có, nếu cùng list |
| `items[:] = new_items` | Mutation list bằng slice assignment | Có, nếu cùng list |
| `items = list(items)` | Tạo list mới và gán lại tên | Không đổi list cũ qua riêng phép gán |
| `record["status"] = v` | Mutation dictionary | Có, nếu dictionary chia sẻ |
| `record = {"status": v}` | Gán lại tên | Không đổi dictionary trước đó |

**Lưu ý:** Không thể kết luận mọi biểu thức `+=` đều chỉ gán lại hay đều mutate: hành vi **augmented assignment** còn phụ thuộc loại đối tượng và phương thức in-place của nó. Với list, `items += [...]` thường sửa list tại chỗ; với tuple, phép nối tạo tuple mới.

## 6. Mutable và immutable: khả năng sửa đối tượng không phải cách truyền tham số

**Mutable** nghĩa là đối tượng cho phép thay đổi trạng thái/nội dung qua một số thao tác. **Immutable** nghĩa là giá trị của đối tượng không bị thay đổi sau khi tạo theo giao diện và ngữ nghĩa của kiểu.

Trong Python, các ví dụ thường gặp:

| Kiểu | Thông thường mutable? | Thao tác điển hình |
|---|---|---|
| `int`, `float`, `bool` | Không | Phép số học tạo giá trị mới |
| `str`, `bytes` | Không | Nối chuỗi tạo chuỗi/bytes mới |
| `tuple` | Không thay đổi cấu trúc tuple | Có thể chứa đối tượng con mutable |
| `list` | Có | `append`, `extend`, gán phần tử |
| `dict` | Có | Thêm, xóa, cập nhật cặp khóa–giá trị |
| `set` | Có | `add`, `remove` |
| `frozenset` | Không | Các phép tạo tập khác trả giá trị mới |

**Đừng suy:** “Python truyền tham trị khi dùng `int` nhưng truyền tham chiếu khi dùng `list`.” Cơ chế ràng buộc tham số của Python là **nhất quán** giữa các kiểu. Khác biệt quan sát được thường xuất phát từ tính mutable của đối tượng và thao tác đang thực hiện.

### 6.1. Cùng toán tử `+=` nhưng kết quả khác

~~~python
def update_number(number: int) -> None:
    number += 1

def update_list(items: list[int]) -> None:
    items += [3]

n = 5
a = [1, 2]

update_number(n)
update_list(a)

print(n)  # 5
print(a)  # [1, 2, 3]
~~~

Ở kiểu nguyên, `number += 1` tạo/nhận giá trị nguyên mới rồi gán lại tham số. Ở list, `items += [3]` dùng hành vi nối tại chỗ của list, nên list được chia sẻ được mở rộng.

Một so sánh khác:

~~~python
def update_tuple(values: tuple[int, ...]) -> None:
    values += (3,)

t = (1, 2)
update_tuple(t)
print(t)  # (1, 2)
~~~

Tuple không cho thay đổi vị trí/độ dài; phép `+=` tạo tuple mới để gán lại tên cục bộ.

**Cách đọc đúng:** hỏi phương thức/toán tử đó tạo đối tượng mới hay thay đổi đối tượng hiện có, rồi hỏi đối tượng nào được chia sẻ.

### 6.2. Tuple không đồng nghĩa bất biến sâu

~~~python
def change_inner(values: tuple[list[int], str]) -> None:
    values[0].append(99)

data = ([1], "tag")
change_inner(data)
print(data)  # ([1, 99], 'tag')
~~~

Bản thân tuple không được thay đổi để trỏ sang list khác tại vị trí 0, nhưng list mà nó chứa vẫn mutable. Vì vậy một đối tượng có thể **bất biến ở vỏ ngoài** nhưng còn **trạng thái con** bị chia sẻ và thay đổi.

### 6.3. Tính mutable là thuộc tính thiết kế API

Giả sử có hàm chuẩn hóa tên:

~~~python
def normalize_name(name: str) -> str:
    return name.strip().casefold()

raw = "  Lan  "
normalized = normalize_name(raw)

print(raw)         # "  Lan  "
print(normalized)  # "lan"
~~~

Vì `str` immutable, hàm trả chuỗi mới. Người gọi được quyết định có gán lại biến `raw = normalize_name(raw)` hay giữ cả hai giá trị.

Ngược lại, với list:

~~~python
def remove_empty_in_place(values: list[str]) -> None:
    values[:] = [value for value in values if value.strip()]

tags = ["A", "", "B"]
remove_empty_in_place(tags)
print(tags)  # ['A', 'B']
~~~

Ở đây hậu điều kiện được định nghĩa rõ là **thay đổi đối tượng list nhận vào**. Tên `_in_place` và chú thích kiểu giúp người dùng dự đoán, nhưng hợp đồng và kiểm thử mới là cơ sở xác nhận.

## 7. Aliasing: nhiều đường dẫn tới cùng một đối tượng

**Aliasing** xảy ra khi có nhiều biến, trường hoặc phần tử cấu trúc dữ liệu tham chiếu tới cùng một đối tượng. Đây không chỉ là chuyện hàm nhận tham số: hai thuộc tính trong cùng một record cũng có thể chia sẻ đối tượng.

### 7.1. Phân biệt alias với hai bản sao cùng nội dung

~~~python
a = [1, 2]
b = a
c = list(a)

print(a == b)  # True: nội dung bằng nhau
print(a is b)  # True: cùng đối tượng

print(a == c)  # True: nội dung bằng nhau
print(a is c)  # False: hai list khác đối tượng

a.append(3)
print(b)       # [1, 2, 3]
print(c)       # [1, 2]
~~~

- `==` thường kiểm tra **bằng nhau về giá trị** theo định nghĩa của kiểu.
- `is` kiểm tra **đồng nhất danh tính** trong Python.
- Cùng giá trị không có nghĩa cùng đối tượng.
- Cùng đối tượng có thể được quan sát qua nhiều tên.

**Đừng dùng `is` để thay `==`** khi mục tiêu là so sánh giá trị thông thường. Với các số nguyên hoặc chuỗi, runtime có thể tối ưu chia sẻ một số đối tượng; không nên dựa vào tối ưu ấy làm quy tắc nghiệp vụ.

### 7.2. Sao chép nông (*shallow copy*) và dữ liệu lồng nhau

~~~python
order = {
    "items": [{"sku": "P01", "quantity": 1}],
    "status": "draft",
}

copy_1 = order.copy()
copy_1["status"] = "checked"
copy_1["items"][0]["quantity"] = 9

print(order["status"])               # draft
print(order["items"][0]["quantity"]) # 9
~~~

`dict.copy()` tạo một dictionary bên ngoài mới. Các giá trị con (như list `items`) vẫn là những tham chiếu tới cùng đối tượng con. Sửa `status` trên bản sao không đổi trường bên ngoài của bản gốc, nhưng sửa dictionary trong list lồng nhau có thể ảnh hưởng cả hai.

Sơ đồ:

~~~text
order  ──> DICT #1 ──"items"──┐
                              |
                              v
                          LIST #1 ──> ITEM #1
                              ^
                              |
copy_1 ──> DICT #2 ─"items"───┘
~~~

### 7.3. Sao chép sâu (*deep copy*) và giới hạn

~~~python
from copy import deepcopy

original = {"items": [{"quantity": 1}]}
copied = deepcopy(original)

copied["items"][0]["quantity"] = 5

print(original["items"][0]["quantity"])  # 1
print(copied["items"][0]["quantity"])    # 5
~~~

Với cấu trúc đơn giản gồm dictionary và list, `deepcopy` tạo lại các thành phần con đủ để hai nhánh không còn chia sẻ dictionary dòng hàng. Tuy nhiên đây **không** phải lời bảo đảm “mọi đối tượng đều có thể sao chép an toàn”: đối tượng chứa tệp, khóa đồng bộ, socket, kết nối cơ sở dữ liệu hoặc tài nguyên hệ điều hành có thể cần quy tắc riêng.

Sao chép sâu có thể tốn thời gian/bộ nhớ tỷ lệ với lượng cấu trúc phải duyệt và sao chép; không được coi như phép toán \(O(1)\) chỉ vì có một lời gọi hàm.

### 7.4. Alias có thể tồn tại qua việc trả về

~~~python
def get_items(order: dict) -> list:
    return order["items"]

order = {"items": ["P01"]}
received = get_items(order)
received.append("P02")

print(order["items"])  # ['P01', 'P02']
~~~

Hàm không trực tiếp gọi `append` nhưng **trả một tham chiếu tới list nội bộ**. Người gọi có thể sửa trạng thái của `order` thông qua danh sách nhận được. Nếu API không muốn cho phép điều này, có thể trả bản sao:

~~~python
def get_items_snapshot(order: dict) -> list:
    return list(order["items"])
~~~

Đây chỉ là **bản sao nông**. Nếu từng item là dictionary mutable, người gọi vẫn có thể sửa item con được chia sẻ. Một API cần quyết định mức độ độc lập thật sự của dữ liệu trả về.

## 8. Tham số mặc định mutable: chia sẻ ngoài ý muốn giữa nhiều lời gọi

Một lỗi Python điển hình:

~~~python
def collect(item, result=[]):
    result.append(item)
    return result

print(collect("A"))  # ['A']
print(collect("B"))  # ['A', 'B'] — có thể gây bất ngờ
~~~

Biểu thức mặc định `[]` được đánh giá khi hàm được **định nghĩa**, và đối tượng list mặc định ấy được tái sử dụng cho các lần gọi **không truyền đối số `result`**. Đây không phải mỗi lần gọi tạo list rỗng mới.

### 8.1. Cách sửa thông dụng

~~~python
def collect(item, result=None):
    if result is None:
        result = []
    result.append(item)
    return result

print(collect("A"))  # ['A']
print(collect("B"))  # ['B']
~~~

Mỗi lời gọi không đưa `result` sẽ tạo một list mới. Tuy nhiên, khi người gọi **có truyền một list**, hàm vẫn sửa list đó theo hợp đồng:

~~~python
shared = []
collect("X", shared)
print(shared)  # ['X']
~~~

Nếu yêu cầu là **không bao giờ sửa list của người gọi**, cần tạo bản sao dù đối số được truyền:

~~~python
def collected_copy(item, values=None):
    result = [] if values is None else list(values)
    result.append(item)
    return result
~~~

Hai API khác nhau ở tác dụng phụ; không có một cách nào mặc nhiên “đúng” cho mọi bài toán. Quan trọng là **chọn và công bố hợp đồng**.

### 8.2. Dataclass và default factory

Với một record có trường mutable, Python `dataclasses` thường dùng `default_factory`:

~~~python
from dataclasses import dataclass, field

@dataclass
class Basket:
    items: list[str] = field(default_factory=list)

x = Basket()
y = Basket()
x.items.append("P01")

print(x.items)  # ['P01']
print(y.items)  # []
~~~

Factory tạo list mới cho mỗi instance. Điều đó không ngăn một người gọi sau này cố ý gán hai instance cùng một list; aliasing vẫn cần được quản lý theo hợp đồng.

## 9. Thay đổi giá trị của người gọi: lựa chọn trả về hay mutation

Một số bài toán yêu cầu hàm **biến đổi giá trị**; một số bài toán yêu cầu **sửa trạng thái hiện có**. Chọn cách nào ảnh hưởng tính dễ hiểu và khả năng kiểm chứng.

### 9.1. Trả một giá trị mới

~~~python
def add_tax(price_vnd: int, tax_percent: int) -> int:
    if price_vnd < 0 or not 0 <= tax_percent <= 100:
        raise ValueError("Giá trị đầu vào không hợp lệ")
    return price_vnd + price_vnd * tax_percent // 100

price = 100_000
with_tax = add_tax(price, 10)

print(price)      # 100000
print(with_tax)   # 110000
~~~

Hàm trả giá trị mới, không sửa bản ghi hay biến `price`. Mô hình này thường dễ kiểm thử, phù hợp xử lý dữ liệu bất biến và giảm tác dụng phụ.

### 9.2. Trả nhiều kết quả bằng tuple hoặc record

Trong Python:

~~~python
def divide_with_remainder(a: int, b: int) -> tuple[int, int]:
    if b == 0:
        raise ZeroDivisionError("b phải khác 0")
    return divmod(a, b)

quotient, remainder = divide_with_remainder(17, 5)
print(quotient, remainder)  # 3 2
~~~

Không cần truyền “hai biến đầu ra” để hàm sửa trực tiếp các biến người gọi. Giá trị trả có thể là tuple, `NamedTuple`, dataclass hoặc dictionary tùy yêu cầu đặt tên và mở rộng API.

### 9.3. Mutation chủ đích khi xử lý lượng dữ liệu lớn

Nếu có một list chứa hàng triệu phần tử, một hàm sửa tại chỗ có thể tránh tạo một bản sao lớn:

~~~python
def clamp_in_place(values: list[int], low: int, high: int) -> None:
    if low > high:
        raise ValueError("low không được lớn hơn high")

    for i, value in enumerate(values):
        values[i] = min(high, max(low, value))
~~~

Hàm này làm thay đổi đối tượng list và mọi alias của list ấy có thể quan sát kết quả. **Hợp đồng phải nói rõ mutation**, thay vì làm người dùng tưởng hàm trả giá trị mới.

Nếu muốn hàm thuần biến đổi và trả list mới:

~~~python
def clamped_copy(values: list[int], low: int, high: int) -> list[int]:
    if low > high:
        raise ValueError("low không được lớn hơn high")

    return [min(high, max(low, value)) for value in values]
~~~

Trong mô hình truy cập/phép toán số nguyên máy chi phí hằng số, cả hai đều thực hiện \(\Theta(n)\) công việc trên \(n\) phần tử. Nhưng bản trả list mới cần \(O(n)\) không gian cho list kết quả, còn bản sửa tại chỗ dùng \(O(1)\) bộ nhớ phụ ngoài đầu vào theo cách triển khai đơn giản.

**Đánh đổi:** phiên bản sửa tại chỗ tiết kiệm bản sao nhưng tạo tác dụng phụ và rủi ro aliasing; phiên bản trả mới dễ suy luận hơn nhưng có chi phí cấp phát.

## 10. Phạm vi tên, biến toàn cục, closure và nonlocal

Không phải mọi thay đổi quan sát được sau lời gọi đều do tham số. Một hàm có thể truy cập **biến ngoài phạm vi cục bộ** theo quy tắc của ngôn ngữ.

### 10.1. Gán vào tên cục bộ và `global`

~~~python
count = 0

def increment_global() -> None:
    global count
    count += 1

increment_global()
print(count)  # 1
~~~

Trong ví dụ này, `global count` cho phép thao tác gán sử dụng tên `count` ở phạm vi module. Sự thay đổi biến module không xảy ra vì “truyền tham chiếu” mà vì hàm truy cập **trạng thái chung ngoài tham số**.

Một hàm sửa đối tượng global mutable có thể không cần gán lại tên:

~~~python
events: list[str] = []

def record_event(name: str) -> None:
    events.append(name)

record_event("started")
print(events)  # ['started']
~~~

`events.append` sửa list được tham chiếu từ tên module, chứ không gán lại tên `events`. Điều này là tác dụng phụ dù hàm chỉ nhận một đối số chuỗi.

### 10.2. Closure và `nonlocal`

~~~python
def make_counter():
    count = 0

    def next_value():
        nonlocal count
        count += 1
        return count

    return next_value

counter = make_counter()

print(counter())  # 1
print(counter())  # 2
~~~

`next_value` giữ liên hệ với biến `count` trong phạm vi bao ngoài của `make_counter`. Từ khóa `nonlocal` làm rõ rằng phép gán ở hàm lồng trong cần đổi **ràng buộc ngoài cục bộ**, không tạo một tên cục bộ mới. Đây là quy tắc **phạm vi biến và closure**, không phải một kiểu truyền đối số theo tham chiếu.

### 10.3. Tác dụng phụ làm phụ thuộc giữa các lời gọi

Nếu một hàm dùng biến toàn cục hoặc closure mutable, hai lần gọi có cùng đối số có thể cho kết quả khác nhau do **trạng thái tích lũy**. Khi cần suy luận độ đúng, phải đưa trạng thái đó vào đặc tả:

\[
(state_{\text{before}},input)
\longrightarrow
(state_{\text{after}},output).
\]

Việc hàm nhận tham số theo cơ chế nào chỉ là **một phần** của phân tích tác dụng phụ; trạng thái có thể được chia sẻ qua biến module, đối tượng singleton, cache, tệp, cơ sở dữ liệu hoặc kết nối mạng.

## 11. So sánh cơ chế tham số giữa các ngôn ngữ

Cụm từ “truyền tham chiếu” thường bị sử dụng mơ hồ trong cộng đồng lập trình. Cách hiểu chính xác đòi hỏi phân biệt **giá trị mà biến chứa**, **kiểu tham số** và **tác dụng của thao tác trong hàm**.

| Ngôn ngữ/cơ chế | Điều được truyền ở cấp ngữ nghĩa | Gán lại tham số ảnh hưởng biến người gọi? | Có thể sửa đối tượng chia sẻ? |
|---|---|---|---|
| C — tham số `int` | Giá trị nguyên được sao chép | Không | Không qua riêng tham số nguyên |
| C — tham số `T*` | Giá trị con trỏ được sao chép | Không đổi biến con trỏ người gọi | Có, qua dereference nếu hợp lệ |
| C++ — tham số `T` | Giá trị T được khởi tạo riêng (sao chép/chuyển) | Không | Có thể với trường tham chiếu/con trỏ bên trong T |
| C++ — tham số `T&` | Tham chiếu tới đối tượng/lvalue được ràng buộc | Có thể sửa đối tượng đích qua tham chiếu | Có nếu cho phép |
| Java — kiểu nguyên thủy | Giá trị primitive được sao chép | Không | Không qua riêng primitive |
| Java — kiểu tham chiếu đối tượng | Giá trị tham chiếu được sao chép | Không đổi biến tham chiếu người gọi | Có nếu đối tượng và API cho phép |
| JavaScript — primitive | Giá trị primitive truyền vào tham số | Không | Không sửa primitive bất biến |
| JavaScript — object | Giá trị tham chiếu đến object truyền vào | Không đổi biến người gọi | Có nếu object mutable |
| Python | Tham số được ràng buộc tới cùng đối tượng sau khi đánh giá đối số | Không qua phép gán tên tham số | Có nếu đối tượng mutable |

Bảng mô tả các trường hợp thông dụng. Các ngôn ngữ còn có những chi tiết khác như **move semantics**, **copy-on-write**, **ownership/borrowing**, **in/out parameters** hoặc **value types với cấu trúc nội bộ**, phải xem theo hợp đồng ngôn ngữ cụ thể.

### 11.1. Java: đối tượng có thể thay đổi, biến người gọi không thể bị gán lại qua tham số

~~~java
import java.util.ArrayList;
import java.util.List;

public class Example {
    static void addItem(List<String> items) {
        items.add("new");
    }

    static void replaceList(List<String> items) {
        items = new ArrayList<>();
        items.add("replacement");
    }

    public static void main(String[] args) {
        List<String> names = new ArrayList<>();
        names.add("old");

        addItem(names);
        System.out.println(names); // [old, new]

        replaceList(names);
        System.out.println(names); // [old, new]
    }
}
~~~

Java **truyền theo giá trị**, kể cả khi giá trị là một tham chiếu tới đối tượng. `items.add` sửa list chia sẻ; `items = new ArrayList<>()` chỉ thay giá trị tham chiếu trong biến tham số cục bộ.

Một câu nói phổ biến “Java truyền object bằng tham chiếu” có thể hữu ích như mô tả rằng **không sao chép toàn bộ đối tượng**, nhưng **không** phải là *pass-by-reference* theo nghĩa hàm có thể gán lại biến tham chiếu của người gọi.

### 11.2. Java: mảng cũng chịu quy tắc tương tự

~~~java
static void modify(int[] values) {
    values[0] = 99;         // Sửa mảng gốc.
    values = new int[]{5};  // Chỉ gán lại biến tham số.
}

int[] data = {1, 2};
modify(data);
// data vẫn tham chiếu mảng cũ, có nội dung {99, 2}.
~~~

Mảng là đối tượng trong Java. Tham số `values` nhận bản sao giá trị tham chiếu tới mảng; phép gán phần tử tác động lên mảng chung, phép gán `values = ...` không thay biến `data`.

### 11.3. JavaScript: primitive và object

~~~javascript
function changeNumber(n) {
  n = n + 10;
}

function changeObject(profile) {
  profile.name = "New";
}

function replaceObject(profile) {
  profile = { name: "Replacement" };
}

let score = 5;
const user = { name: "Old" };

changeNumber(score);
changeObject(user);
replaceObject(user);

console.log(score);      // 5
console.log(user.name);  // "New"
~~~

JavaScript khởi tạo tham số với **giá trị của biểu thức đối số**. Với primitive như number, phép gán lại tham số không đổi biến người gọi. Với object, giá trị tham chiếu cho phép hàm sửa object đó. Gán tham số sang object mới không gán lại biến phía người gọi.

Dùng `const user = {...}` chỉ cấm **gán lại biến `user`**, không làm object bất biến. Câu lệnh `user.name = "New"` vẫn hợp lệ trừ khi có cơ chế khác hạn chế mutation (ví dụ freeze phù hợp với phạm vi được quy định).

### 11.4. C: con trỏ có thể sửa đối tượng nhưng không tự gán lại con trỏ người gọi

~~~c
#include <stdio.h>

void reset_pointer_locally(int *p) {
    p = NULL;  // Chỉ sửa bản sao con trỏ p trong hàm.
}

void set_value(int *p) {
    if (p != NULL) {
        *p = 42;  // Sửa đối tượng nguyên mà p trỏ tới.
    }
}

int main(void) {
    int x = 5;
    int *ptr = &x;

    reset_pointer_locally(ptr);
    printf("%d\n", ptr != NULL); // 1

    set_value(ptr);
    printf("%d\n", x); // 42
    return 0;
}
~~~

Nếu muốn một hàm C sửa **chính biến con trỏ của người gọi**, một cơ chế thường dùng là **con trỏ tới con trỏ**:

~~~c
void reset_pointer(int **p) {
    if (p != NULL) {
        *p = NULL;
    }
}

int *ptr = NULL;
// Sau khi ptr có thể trỏ vào một đối tượng hợp lệ:
// reset_pointer(&ptr);  // Gán lại biến ptr qua địa chỉ của ptr.
~~~

Đây vẫn là **truyền giá trị con trỏ** `&ptr` cho tham số `p`. Nhưng vì `p` chỉ tới **biến con trỏ `ptr`**, phép gán `*p = NULL` tác động tới chính biến của người gọi.

**Vấn đề sở hữu tài nguyên:** đặt một con trỏ thành `NULL` không tự giải phóng vùng nhớ động mà nó đang trỏ tới. Nếu con trỏ là đầu mối sở hữu duy nhất, thao tác như vậy có thể gây rò rỉ bộ nhớ; ví dụ chỉ minh họa ngữ nghĩa ràng buộc, không phải hướng dẫn quản lý cấp phát.

### 11.5. C++: truyền bằng giá trị, tham chiếu và con trỏ

~~~cpp
#include <iostream>

void by_value(int x) { x = 9; }
void by_reference(int& x) { x = 9; }
void by_pointer(int* x) {
    if (x) { *x = 9; }
}

int main() {
    int n = 1;

    by_value(n);
    std::cout << n << '\n';  // 1

    by_reference(n);
    std::cout << n << '\n';  // 9

    n = 1;
    by_pointer(&n);
    std::cout << n << '\n';  // 9
}
~~~

- `by_value` sửa bản sao giá trị.
- `by_reference` dùng tham chiếu C++ tới đối tượng gốc.
- `by_pointer` nhận bản sao con trỏ nhưng thay đổi đối tượng thông qua dereference.

C++ còn hỗ trợ **move semantics** và tham chiếu rvalue `T&&`, có thể chuyển giao tài nguyên trong những kiểu phù hợp. Không nên đồng nhất “move” với “sao chép toàn bộ dữ liệu”, “không có chi phí” hoặc “biến nguồn luôn rỗng”: trạng thái sau move phụ thuộc quy tắc của kiểu và phải được đọc theo hợp đồng.

### 11.6. Vì sao cần tránh bảng khẩu quyết “ngôn ngữ X luôn…”

Mỗi ngôn ngữ có khái niệm khác nhau về **lvalue**, **reference value**, **reference parameter**, **object identity** và **assignment**. Với Swift, Rust, Go, Kotlin, C#, v.v., các quy tắc về value/reference type, copy-on-write, con trỏ, ownership hoặc tham số `ref/out/in` cũng không nên suy trực tiếp từ Python.

Khi đổi ngôn ngữ, hãy đọc **chữ ký hàm và ngữ nghĩa thực tế** của ngôn ngữ đó, rồi kiểm tra một thao tác cụ thể có thể thay đổi cái gì. Tên gọi là công cụ giao tiếp; ngữ nghĩa mới là cơ sở dự đoán chương trình.

## 12. Hợp đồng hàm và mô-đun: tránh tác dụng phụ không được công bố

Một hợp đồng hàm hữu ích gồm:

- **Đầu vào/tiền điều kiện:** loại dữ liệu, miền hợp lệ, điều kiện không rỗng, tính bất biến cần thiết.
- **Đầu ra/hậu điều kiện:** giá trị trả, trường hợp không tìm thấy, ngoại lệ hoặc lỗi.
- **Tác dụng phụ:** có được sửa đối tượng đầu vào, trạng thái module, tệp, mạng hay DB không?
- **Sở hữu và chia sẻ:** hàm có lưu giữ tham chiếu tới đối tượng đầu vào sau khi trả về không?
- **Tính thay đổi:** hàm trả tham chiếu nội bộ, bản sao nông, bản sao sâu hay giá trị bất biến?
- **Đồng thời và thời gian sống:** người gọi có thể sửa object trong lúc hàm xử lý không? Có giữ tài nguyên sau khi kết thúc không?
- **Chi phí:** sao chép dữ liệu hay sửa tại chỗ, tính bằng số phần tử, byte, I/O hoặc độ trễ?

### 12.1. Tách hai API: trả mới và sửa tại chỗ

~~~python
def sorted_copy(numbers: list[int]) -> list[int]:
    """Trả danh sách mới được sắp xếp; không sửa list đầu vào."""
    return sorted(numbers)


def sort_in_place(numbers: list[int]) -> None:
    """Sắp xếp chính list đầu vào và không trả list mới."""
    numbers.sort()


values = [3, 1, 2]

new_values = sorted_copy(values)
print(values)      # [3, 1, 2]
print(new_values)  # [1, 2, 3]

sort_in_place(values)
print(values)      # [1, 2, 3]
~~~

Đây là hai hợp đồng hợp lệ nhưng **không thể hoán đổi** nếu người gọi cần giữ bản gốc. Tên API nên gợi ý hành vi; kiểm thử cần xác nhận không có mutation ngoài dự kiến.

### 12.2. Bất biến về trạng thái đầu vào

Nếu hợp đồng là “hàm không sửa danh sách”, một kiểm thử đơn giản:

~~~python
before = [3, 1, 2]
original_contents = before.copy()
original_id = id(before)

result = sorted_copy(before)

assert before == original_contents
assert id(before) == original_id
assert result == [1, 2, 3]
assert result is not before
~~~

Kiểm thử này phù hợp với danh sách số nguyên một cấp. Với cấu trúc lồng nhau, so sánh nội dung và kiểm tra danh tính có thể cần thêm kiểm thử cho **các nhánh con**; bản sao nông không chứng minh toàn bộ dữ liệu độc lập.

### 12.3. Module có thể che giấu trạng thái dùng chung

Giả sử hai mô-đun cùng import một singleton cache:

~~~python
# Ý tưởng ở mức mô tả:
shared_cache = {}

def read(key):
    return shared_cache.get(key)

def write(key, value):
    shared_cache[key] = value
~~~

Một hàm đọc không nhận tham số cache vẫn phụ thuộc trạng thái toàn cục. Trong kiểm thử, thứ tự chạy có thể ảnh hưởng kết quả do dữ liệu cache của ca trước còn tồn tại. Để giảm sự phụ thuộc ẩn, có thể **truyền rõ dependency**:

~~~python
def read_from(cache: dict, key):
    return cache.get(key)
~~~

Cơ chế truyền tham số Python không đổi, nhưng **đường đi của trạng thái chia sẻ** trở nên rõ và dễ kiểm thử hơn. Việc dùng dependency injection, giá trị bất biến hoặc dựng lại fixture riêng cho mỗi ca kiểm thử thường giúp kiểm soát tác dụng phụ.

## 13. Chi phí và bộ nhớ: truyền tham chiếu có thật sự rẻ hơn?

Tham số chứa một tham chiếu/con trỏ thường có kích thước cố định theo mô hình từ máy, còn sao chép một cấu trúc gồm \(n\) phần tử có thể cần \(\Theta(n)\) công việc. Tuy nhiên cần phân biệt **chi phí ranh giới lời gọi** với **chi phí hàm thực hiện phía sau**.

### 13.1. Bản sao list và list dùng chung

~~~python
def count_positive(values: list[int]) -> int:
    return sum(1 for x in values if x > 0)


def count_positive_after_copy(values: list[int]) -> int:
    copied = list(values)
    return sum(1 for x in copied if x > 0)
~~~

Với \(n\) số nguyên máy:

- Bản đầu duyệt \(n\) phần tử: \(\Theta(n)\) công việc, không cần list bản sao.
- Bản thứ hai sao chép \(n\) tham chiếu rồi duyệt \(n\) phần tử: vẫn \(\Theta(n)\) thời gian tổng, nhưng thêm \(\Theta(n)\) bộ nhớ phụ cho list.
- Việc ràng buộc tham số `values` khi gọi hai hàm **không tự tạo bản sao list đầu vào**.

Nếu từng phần tử là đối tượng phức tạp, `list(values)` chỉ tạo **bản sao nông**: không clone toàn bộ đối tượng con.

### 13.2. Truyền một đối tượng lớn qua tham chiếu không bảo đảm thao tác là \(O(1)\)

~~~python
def count_rows(table: list[dict]) -> int:
    return len(table)

def sum_amounts(table: list[dict]) -> int:
    return sum(row["amount"] for row in table)
~~~

Theo mô hình list Python:

- Lấy `len(table)` có chi phí \(O(1)\).
- Tính tổng qua mọi hàng thường \(\Theta(n)\) phép đọc/cộng cho \(n\) hàng (với chi phí từng phép bị chặn).

Cả hai nhận **tham chiếu tới cùng đối tượng list** theo cơ chế ràng buộc Python. Tốc độ khác nhau do **công việc bên trong hàm**, không phải do cách truyền.

### 13.3. Tham trị với struct lớn và tối ưu hóa

Trong C/C++, truyền một cấu trúc lớn bằng giá trị có ngữ nghĩa tạo đối tượng tham số riêng. Điều này **có thể** liên quan đến sao chép dữ liệu đáng kể, nhưng trình biên dịch có thể áp dụng tối ưu, chuyển động dữ liệu hoặc tối ưu bỏ bản sao khi luật ngôn ngữ cho phép.

Ngược lại, truyền bằng tham chiếu có thể tránh sao chép nhưng mang rủi ro aliasing, lifetime và truy cập bộ nhớ gián tiếp. Không nên tuyên bố “truyền tham chiếu luôn nhanh hơn” khi chưa xét kích thước kiểu, khả năng tối ưu và cách sử dụng.

### 13.4. Hiệu năng và ownership là hai câu hỏi khác nhau

Một tham chiếu rẻ để truyền nhưng **không nhất thiết an toàn để giữ** sau lời gọi. Với C/C++, tham chiếu/con trỏ có thể trỏ tới đối tượng đã hết thời gian sống nếu code quản lý sai. Với Python/Java, runtime thường giữ đối tượng sống khi còn tham chiếu mạnh, nhưng việc giữ lại cấu trúc lớn trong cache/closure có thể tăng tiêu thụ bộ nhớ và gây rò rỉ logic (không giải phóng khi không còn cần).

API nên xác định **ai sở hữu**, **ai có quyền sửa**, **đến bao giờ dữ liệu còn hợp lệ**, và **ai chịu trách nhiệm giải phóng tài nguyên** nếu ngôn ngữ yêu cầu.

## 14. Chia sẻ đối tượng trong hệ thống: đa luồng, tiến trình, mạng và cơ sở dữ liệu

Ý tưởng “có nhiều đường dẫn tới cùng trạng thái” còn xuất hiện ở hệ điều hành và hệ phân tán. Nhưng không phải mọi tình huống cùng thấy dữ liệu thay đổi đều là **tham chiếu đối tượng trong cùng không gian nhớ**.

### 14.1. Nhiều luồng và dữ liệu mutable

Hai luồng trong cùng một tiến trình thường có thể truy cập những đối tượng hoặc vùng nhớ được chia sẻ. Nếu cả hai cùng sửa trạng thái không có phối hợp, kết quả có thể phụ thuộc thứ tự xen kẽ của thao tác.

Một phép cập nhật dạng:

~~~text
current = counter
counter = current + 1
~~~

về mặt thuật toán gồm đọc, tính và ghi. Nếu hai luồng cùng đọc giá trị cũ 0 rồi cả hai ghi 1, kết quả có thể là 1 thay vì 2. Đây là **lost update** trong mô hình không đồng bộ phù hợp.

Trong Python, không nên dựa vào giả định “có GIL nên mọi cập nhật cấu trúc dữ liệu đều an toàn theo nghiệp vụ”. Cơ chế thực thi và bản Python có thể khác, một phép tính cấp ứng dụng có thể gồm nhiều bước, và sự bảo đảm cần dựa vào hợp đồng đồng bộ rõ ràng. Có thể dùng `threading.Lock` trong trường hợp cần bảo vệ bất biến:

~~~python
from threading import Lock

class Counter:
    def __init__(self):
        self.value = 0
        self._lock = Lock()

    def increment(self) -> None:
        with self._lock:
            self.value += 1


counter = Counter()
counter.increment()
print(counter.value)  # 1
~~~

Khóa giúp các lời gọi dùng **cùng khóa** bảo vệ phần cập nhật theo hợp đồng. Nếu nơi khác vẫn sửa `counter.value` mà không tuân thủ cùng quy tắc, bất biến có thể bị phá.

**Bài học:** chia sẻ đối tượng giữa các luồng không chỉ là vấn đề gán lại hay mutation; nó còn là vấn đề **tính nguyên tử, đồng bộ, khả năng quan sát và thời điểm cập nhật**.

### 14.2. Tiến trình khác nhau thường không chia sẻ trực tiếp object Python

Giả sử tiến trình A có list:

~~~python
data = [1, 2, 3]
~~~

Một tiến trình B không thể thông thường lấy biến `data` của A như một tham chiếu Python để gọi `append` trực tiếp lên chính list trong không gian nhớ A. Các tiến trình thường có **không gian địa chỉ tách biệt**; để trao đổi, chúng cần một cơ chế như pipe, queue, socket, shared memory hoặc một dịch vụ trung gian.

Ví dụ khi gửi dữ liệu qua queue dùng cơ chế tuần tự hóa, bên nhận thường tái dựng **giá trị tương ứng** ở không gian của mình. Nếu bên nhận sửa bản sao, list gốc phía gửi không tự đổi. Nếu dùng shared memory hoặc cơ chế proxy tới đối tượng từ xa, lại có ngữ nghĩa riêng cần mô tả cụ thể.

### 14.3. Qua mạng: truyền dữ liệu không đồng nghĩa truyền tham chiếu bộ nhớ

Giả sử API HTTP nhận JSON:

~~~json
{"items": [1, 2, 3]}
~~~

Máy chủ giải mã nội dung thành một object/list trong **không gian nhớ của máy chủ**. Đây không phải chính object list của chương trình khách. Nếu máy chủ làm:

~~~python
request_data["items"].append(4)
~~~

thì không có quy tắc chung nào khiến list gốc đang nằm trong bộ nhớ của trình duyệt tự cập nhật. Chỉ khi server **gửi phản hồi** và client **xử lý phản hồi** theo hợp đồng, client mới cập nhật trạng thái của nó.

Có thể hình dung:

~~~text
Client memory               Network bytes               Server memory
LIST #A [1,2,3]  --serialize-->  "[1,2,3]" --parse--> LIST #B [1,2,3]
     |                                                        |
     |                                                        +-- append(4)
     |                                                            [1,2,3,4]
     v
Vẫn [1,2,3], trừ khi phía client tự xử lý kết quả và thay đổi.
~~~

Dữ liệu gửi qua mạng còn có vấn đề **kiểu dữ liệu, độ chính xác số, mã hóa, phiên bản schema, quyền truy cập và độ trễ**. Khái niệm tham chiếu đối tượng trong cùng một runtime không được áp dụng trực tiếp cho JSON và HTTP.

### 14.4. Cơ sở dữ liệu: khóa định danh, không phải con trỏ bộ nhớ

Trong cơ sở dữ liệu, nhiều dịch vụ có thể cùng truy cập hàng có `customer_id="C05"`. Đó là **định danh logic của bản ghi**, không phải một địa chỉ con trỏ trỏ tới cùng Python dictionary.

Khi ứng dụng A đọc bản ghi vào một dictionary cục bộ:

~~~python
customer = {"id": "C05", "status": "ACTIVE"}
~~~

ứng dụng B sửa hàng nguồn trong cơ sở dữ liệu sẽ không tự biến dictionary `customer` thành dữ liệu mới. Muốn quan sát trạng thái hiện hành, ứng dụng A cần truy vấn lại, nhận sự kiện cập nhật hoặc dùng cơ chế đồng bộ theo thiết kế.

Đặc biệt, quy trình “đọc một bản ghi, sửa bản sao cục bộ, sau đó ghi lại toàn bộ record” có thể gây **mất cập nhật** nếu nhiều yêu cầu hoạt động đồng thời. Cần hợp đồng giao dịch, khóa, kiểm tra phiên bản (*optimistic concurrency control*) hoặc cập nhật có điều kiện khi phù hợp.

### 14.5. Cache tạo thêm một tầng chia sẻ

Một module có thể giữ cache các object mutable và trả thẳng object từ cache:

~~~python
cache: dict[str, dict] = {
    "C05": {"name": "Lan", "tags": ["new"]}
}

def get_profile(customer_id: str) -> dict:
    return cache[customer_id]

profile = get_profile("C05")
profile["tags"].append("vip")

print(cache["C05"]["tags"])  # ['new', 'vip']
~~~

Một người gọi tưởng đang sửa bản copy của hồ sơ, nhưng thực ra đã sửa cấu trúc bên trong cache. Khi cache phục vụ nhiều luồng/yêu cầu, tác dụng phụ này có thể làm dữ liệu “rò” từ yêu cầu này sang yêu cầu khác.

Một giải pháp có thể trả **snapshot** hoặc giá trị bất biến; giải pháp khác là cho phép cập nhật nhưng phải có API `update_profile` kiểm tra và đồng bộ rõ ràng. Thiết kế phụ thuộc kích thước dữ liệu và yêu cầu nhất quán.

## 15. Tư duy theo ownership, lifetime và quyền sửa

Bên cạnh “giá trị hay tham chiếu”, nhiều thiết kế nhấn mạnh **quyền sở hữu** (*ownership*) và **thời gian sống** (*lifetime*).

### 15.1. Ba câu hỏi quan trọng

1. **Ai tạo và chịu trách nhiệm giữ tài nguyên?** Ví dụ bộ nhớ, file descriptor, kết nối, buffer.
2. **Ai được phép sửa trạng thái?** Có nhiều bên cùng sửa hay phải thông qua một điểm kiểm soát?
3. **Tham chiếu còn hợp lệ đến bao giờ?** Đối tượng có thể bị giải phóng, đóng hoặc chuyển quyền sở hữu khi nào?

Với Python, bộ nhớ đối tượng thường được quản lý bởi runtime, nhưng **tài nguyên hệ điều hành** như tệp và socket vẫn có vòng đời cần đóng. Với C/C++, dùng con trỏ/tham chiếu tới đối tượng đã hết thời gian sống có thể dẫn tới hành vi không xác định. Việc “truyền tham chiếu cho nhanh” mà bỏ qua thời gian sống không phải tối ưu an toàn.

### 15.2. Ví dụ tệp: tham chiếu có thể sống lâu hơn tài nguyên

~~~python
def read_first_line(path: str) -> str:
    with open(path, "r", encoding="utf-8") as stream:
        return stream.readline()
~~~

Hàm trả về **chuỗi giá trị** đã đọc. Khối `with` giúp đóng luồng khi thoát phạm vi theo cơ chế context manager của Python. Nếu thay vào đó trả đối tượng `stream` rồi người gọi đọc sau, đối tượng tệp đã đóng nên thao tác đọc có thể báo lỗi.

Đây là vấn đề **hợp đồng thời gian sống của tài nguyên**, không đơn giản là truyền giá trị hay truyền tham chiếu.

### 15.3. Shared ownership và giá trị bất biến

Một cách giảm lỗi aliasing là chia sẻ **đối tượng bất biến**: nhiều nơi đọc cùng một giá trị nhưng không nơi nào sửa tại chỗ. Khi cần cập nhật, tạo giá trị mới và trao đổi nó theo cơ chế kiểm soát.

Thiết kế này có thể thuận tiện cho cache, lập trình hàm, xử lý đồng thời và kiểm thử. Đổi lại, tạo bản mới có thể tốn bộ nhớ/công việc; một số cấu trúc persistent dùng **chia sẻ cấu trúc bất biến** để tránh sao chép toàn bộ.

**Chia sẻ cấu trúc bất biến** khác với chia sẻ đối tượng mutable. Cùng chia sẻ tham chiếu, nhưng nguy cơ một bên đổi trạng thái mà bên khác bất ngờ quan sát khác đi được hạn chế.

### 15.4. Không thể suy quyền sửa từ kiểu container bên ngoài

Một object có thể bị đóng băng ở lớp ngoài nhưng có một trường tham chiếu tới danh sách mutable; một tuple chứa dictionary vẫn cho phép thay đổi dictionary con; một object với getter trả trực tiếp list nội bộ cho phép người gọi sửa qua đường khác.

Để thực sự cung cấp API chỉ đọc, có thể cần một hoặc nhiều cách:

- Không cung cấp đường sửa trực tiếp tới trạng thái nội bộ.
- Trả giá trị/bản sao với hợp đồng phù hợp.
- Dùng kiểu/collection bất biến đủ sâu cho miền dữ liệu.
- Dùng một **view chỉ đọc** được hỗ trợ bởi runtime/thư viện với các điều kiện rõ ràng.
- Kiểm soát toàn bộ các đường cập nhật để bảo toàn bất biến.

View chỉ đọc có thể **phản ánh thay đổi** do chủ sở hữu gốc thực hiện; vì vậy nó không luôn là snapshot bất biến tại một thời điểm. Cần phân biệt **read-only view** và **snapshot copy** trong hợp đồng.

## 16. Quy trình phân tích tác dụng của một lời gọi hàm

Khi gặp đoạn mã khó, áp dụng quy trình sau:

1. **Xác định đối số được đánh giá thành gì**: số, chuỗi, object, con trỏ, tuple, record, đối tượng mutable?
2. **Xác định cơ chế tham số của ngôn ngữ và chữ ký hàm**: giá trị, tham chiếu C++, pointer C, object-sharing Python…
3. **Vẽ trạng thái trước lời gọi**: mỗi biến đang trỏ tới đối tượng nào, có alias không?
4. **Đọc từng lệnh theo đích tác động**:
   - Gán tên cục bộ?
   - Sửa trường/phần tử của object?
   - Gọi phương thức thay đổi tại chỗ?
   - Trả một đối tượng đã có hay tạo bản mới?
5. **Theo dõi quyền sở hữu và bản sao**: copy nông, copy sâu, tạo giá trị mới, move, view?
6. **Xác định tác dụng phụ ngoài tham số**: module state, closure, cache, file, DB, request?
7. **Xét thời gian sống và đồng thời**: alias còn hợp lệ không, có thread/process khác sửa không?
8. **Kiểm tra hậu điều kiện**: người gọi quan sát thay đổi nào sau hàm và điều đó có được đặc tả không?
9. **Đánh giá chi phí**: có sao chép dữ liệu hay tuần tự hóa không, phần xử lý bên trong đắt thế nào?

### 16.1. Truy vết ví dụ tổng hợp

~~~python
def transform(values: list[list[int]]) -> list[list[int]]:
    local = values.copy()
    local[0].append(7)
    local.append([8])
    return local


original = [[1], [2]]
result = transform(original)

print(original)  # [[1, 7], [2]]
print(result)    # [[1, 7], [2], [8]]
print(result is original)       # False
print(result[0] is original[0]) # True
~~~

**Giải thích từng bước:**

1. `values` và `original` cùng trỏ tới list ngoài ban đầu.
2. `values.copy()` tạo list ngoài mới và gán tên `local`, nhưng hai list ngoài cùng trỏ tới những list con `[1]` và `[2]`.
3. `local[0].append(7)` sửa list con thứ nhất, nên `original[0]` cũng thấy số 7.
4. `local.append([8])` thêm một list con mới **chỉ vào list ngoài `local`**, không thêm vào `original`.
5. Hàm trả `local`; do đó `result is original` là `False`, nhưng `result[0] is original[0]` là `True`.

Ví dụ này đặc biệt hữu ích để nhận ra “hàm trả bản sao” **không đồng nghĩa** “hàm không thay đổi dữ liệu của người gọi” khi bản sao chỉ là sao chép nông và còn chia sẻ đối tượng con.

### 16.2. Bảng chẩn đoán nhanh

| Khi thấy lệnh | Hãy hỏi |
|---|---|
| `parameter = new_value` | Ngôn ngữ có cho gán lại biến người gọi qua tham số không? |
| `parameter.field = value` | Đang sửa đối tượng nào, có alias không? |
| `container.append(value)` | Đây có phải cùng container của người gọi? |
| `container = container + [x]` | Phép cộng tạo container mới hay có cơ chế in-place? |
| `container += [x]` | Kiểu có hỗ trợ in-place mutation không? |
| `copy.copy(x)` | Cấu trúc con nào vẫn được chia sẻ? |
| `copy.deepcopy(x)` | Có tài nguyên hoặc đối tượng tùy biến khó sao chép không? |
| `return internal_list` | Người gọi có thể sửa trạng thái nội bộ qua list trả về không? |
| `return tuple(data)` | Đã loại bỏ mutation ở lớp ngoài, nhưng phần tử con có còn mutable không? |
| `cache[key] = object` | Cache đang lưu bản sao hay cùng object được truyền? |
| `send_json(data)` | Có đang tạo byte và tái dựng bản mới ở bên nhận không? |
| `const T&` / `T*` / `T&` | Hợp đồng của ngôn ngữ về quyền sửa, lifetime và aliasing là gì? |

## 17. Một số ngộ nhận phổ biến

| Ngộ nhận | Giải thích đúng |
|---|---|
| “Python truyền tham trị với int, tham chiếu với list” | Python có cùng cơ chế ràng buộc đối tượng cho cả hai; khác biệt đến từ mutation và rebinding |
| “Đổi tên tham số trong hàm sẽ đổi biến người gọi” | Trong Python/Java/JavaScript, gán lại tham số không đổi biến phía người gọi |
| “Java truyền object theo tham chiếu đúng nghĩa” | Java truyền **giá trị tham chiếu** theo giá trị; không gán lại biến người gọi qua tham số |
| “C nhận con trỏ là truyền tham chiếu” | C vẫn truyền **giá trị con trỏ**; dereference cho phép sửa đối tượng được trỏ tới |
| “Mọi C++ reference đều cho phép sửa” | `const T&` giới hạn thao tác sửa qua tham chiếu đó |
| “Truyền tham trị luôn sao chép cả object graph” | Nếu giá trị được truyền là một tham chiếu/con trỏ, đối tượng đích không tự được clone |
| “Tuple luôn bất biến toàn bộ” | Tuple có thể chứa list/dict mutable |
| “Gán `a = b` tạo bản sao” | Với object Python, đó là gán thêm một tên tới đối tượng, không tạo bản sao |
| “Sao chép nông là đủ để tách dữ liệu lồng nhau” | Cấu trúc con có thể vẫn được chia sẻ |
| “`const`/`frozen` biến mọi thứ thành bất biến sâu” | Cần xem các đối tượng con và các alias khác |
| “Trả object từ cache chỉ là đọc” | Người gọi có thể sửa object được cache nếu trả trực tiếp tham chiếu mutable |
| “Dữ liệu gửi qua HTTP là cùng object của client” | Qua serialization/parse thông thường, server có một object khác trong không gian nhớ của nó |
| “Truyền tham chiếu luôn nhanh hơn” | Còn phụ thuộc kiểu dữ liệu, tối ưu hóa, cache, aliasing và công việc bên trong hàm |
| “Tham số mặc định `[]` được tạo mỗi lần gọi” | Trong Python, object mặc định được tạo khi định nghĩa hàm và dùng lại |
| “Một hàm không nhận tham số mutable thì không có tác dụng phụ” | Hàm vẫn có thể sửa global state, closure, file, DB hoặc cache |
| “Hai lần gọi cùng đối số phải luôn cho cùng kết quả” | Chỉ đúng khi đã kiểm soát trạng thái ngoài/ngẫu nhiên và có hợp đồng tương ứng |

## 18. Bài luyện tập có lời giải định hướng

Hãy tự vẽ sơ đồ biến–đối tượng trước khi đọc lời giải. Khi có một dòng mã làm thay đổi dữ liệu, hãy xác định đó là **gán lại tên/biến** hay **mutation của một đối tượng được chia sẻ**.

### Bài 1 — Gán lại tham số số nguyên

~~~python
def increase(n):
    n += 5
    return n

x = 10
y = increase(x)
print(x, y)
~~~

**Yêu cầu:** Đoán kết quả và giải thích sự liên hệ giữa `x` với `n`.

**Hướng giải:** In `10 15`. Ban đầu `x` và `n` được ràng buộc tới đối tượng số nguyên 10; `n += 5` tạo/nhận giá trị 15 rồi gán lại tên `n`. Tên `x` ở người gọi vẫn chỉ giá trị 10; `return` đưa giá trị 15 ra ngoài và gán cho `y`.

### Bài 2 — Một list, hai alias

~~~python
def add(items):
    items.append("B")

a = ["A"]
b = a
add(b)
print(a, b, a is b)
~~~

**Hướng giải:** In `['A','B'] ['A','B'] True` theo cách hiển thị list của Python, vì cả hai tên cùng tham chiếu một list được `append` tại chỗ. Hàm không gán lại tên bên ngoài nào.

### Bài 3 — Gán lại list trong hàm

~~~python
def change(items):
    items = ["X"]
    items.append("Y")

a = ["A"]
change(a)
print(a)
~~~

**Hướng giải:** In `['A']`. `items = ["X"]` tạo một list khác và gán lại tham số cục bộ, sau đó `append` chỉ sửa list mới ấy. List `a` không bị sửa.

### Bài 4 — Slice assignment

~~~python
def change(items):
    items[:] = ["X", "Y"]

a = ["A"]
b = a
change(a)
print(a, b, a is b)
~~~

**Hướng giải:** In nội dung `['X','Y']` cho cả `a` và `b`, và `a is b` là `True`. Slice assignment sửa nội dung list hiện có nên các alias cùng thấy thay đổi.

### Bài 5 — `+=` với list và tuple

~~~python
def f_list(x):
    x += [3]

def f_tuple(x):
    x += (3,)

a = [1, 2]
b = (1, 2)
f_list(a)
f_tuple(b)
print(a, b)
~~~

**Hướng giải:** `a` trở thành `[1,2,3]` vì phép `+=` của list sửa tại chỗ. `b` vẫn `(1,2)` vì phép `+=` trên tuple tạo một tuple mới và gán tên tham số cục bộ. Cả hai dùng cùng cơ chế gọi hàm của Python.

### Bài 6 — Tuple chứa list

~~~python
def mutate(values):
    values[0].append(5)

t = ([1], "ok")
mutate(t)
print(t)
~~~

**Hướng giải:** In `([1, 5], 'ok')`. Tuple không thể bị thay đổi số phần tử hay gán lại vị trí, nhưng list trong vị trí 0 vẫn mutable và được chia sẻ.

### Bài 7 — Sao chép nông

~~~python
def change(data):
    local = data.copy()
    local["items"][0]["qty"] = 9
    local["status"] = "new"
    return local

original = {"items": [{"qty": 1}], "status": "old"}
result = change(original)
print(original)
print(result)
~~~

**Hướng giải:** `original["items"][0]["qty"]` trở thành `9` vì bản sao nông vẫn chia sẻ list và dictionary con. `original["status"]` vẫn là `"old"` vì phép gán `local["status"] = "new"` chỉ sửa dictionary ngoài mới. `result["status"]` là `"new"`. Cần bản sao sâu hoặc tạo lại các thành phần con nếu muốn độc lập thực sự.

### Bài 8 — Hàm trả tham chiếu nội bộ

~~~python
def get_all(state):
    return state["values"]

state = {"values": [1, 2]}
result = get_all(state)
result.append(3)
print(state["values"])
~~~

**Hướng giải:** In `[1,2,3]`. Hàm không trả bản sao, chỉ trả chính list trong `state`. Người gọi có khả năng sửa trạng thái nội bộ qua tham chiếu trả về.

**Câu hỏi mở rộng:** Nếu đổi thành `return list(state["values"])` thì việc `append(3)` của người gọi không sửa list ban đầu; nhưng nếu list chứa record mutable, phần tử con vẫn có thể chia sẻ.

### Bài 9 — Mặc định mutable

~~~python
def remember(x, store=[]):
    store.append(x)
    return store

a = remember(1)
b = remember(2)
print(a, b, a is b)
~~~

**Hướng giải:** Cả `a` và `b` đều là **cùng một list mặc định**, đã chứa `[1,2]` sau lời gọi thứ hai. Do đó hai lần in nội dung đều là `[1,2]`, và `a is b` là `True`. Sửa bằng tham số mặc định `None` rồi tạo list mới khi giá trị là `None`.

### Bài 10 — Hai bản sao của đối tượng gốc

~~~python
a = [1, 2]
b = a
c = a.copy()

b[0] = 8
print(a, b, c)
print(a == c, a is b)
~~~

**Hướng giải:** `a` và `b` đều là `[8,2]`, còn `c` là `[1,2]`. Do vậy `a == c` là `False` và `a is b` là `True`. Bản sao nông đủ để độc lập ở lớp ngoài khi các phần tử là số nguyên immutable.

### Bài 11 — C truyền theo giá trị

~~~c
void make_zero(int x) {
    x = 0;
}

int n = 5;
make_zero(n);
// n bằng bao nhiêu?
~~~

**Hướng giải:** `n` vẫn bằng 5 vì tham số `x` nhận bản sao giá trị nguyên. Muốn sửa `n` qua hàm C, có thể truyền địa chỉ `&n` cho tham số con trỏ `int*` rồi gán `*p=0`, với điều kiện con trỏ hợp lệ.

### Bài 12 — C++ tham chiếu

~~~cpp
void make_zero(int& x) {
    x = 0;
}

int n = 5;
make_zero(n);
// n bằng bao nhiêu?
~~~

**Hướng giải:** `n` bằng 0 vì tham số `int&` là tham chiếu tới chính đối tượng nguyên của người gọi. Điều này khác C truyền bản sao giá trị `int`.

### Bài 13 — Con trỏ C được truyền theo giá trị

~~~c
void redirect(int *p) {
    p = NULL;
}

void write_value(int *p) {
    if (p != NULL) {
        *p = 7;
    }
}

int n = 5;
int *ptr = &n;

redirect(ptr);
write_value(ptr);
// n bằng bao nhiêu? ptr có còn trỏ tới n?
~~~

**Hướng giải:** `ptr` ở người gọi vẫn trỏ tới `n` vì `redirect` chỉ gán lại bản sao con trỏ trong hàm. Lời gọi `write_value` sửa đối tượng `n` qua dereference, nên `n=7`. C không chuyển thành truyền tham chiếu chỉ vì một hàm nhận `int*`.

### Bài 14 — Java truyền giá trị tham chiếu

~~~java
static void change(int[] arr) {
    arr[0] = 8;
    arr = new int[]{9};
}

int[] data = {1, 2};
change(data);
// data[0] bằng bao nhiêu? data.length bằng bao nhiêu?
~~~

**Hướng giải:** `data[0]` bằng 8 và `data.length` vẫn bằng 2. Phép gán phần tử sửa mảng đang chia sẻ; việc gán lại `arr` sang mảng mới không đổi biến `data` của người gọi.

### Bài 15 — JavaScript và `const`

~~~javascript
function update(profile) {
  profile.status = "ACTIVE";
  profile = { status: "NEW" };
}

const p = { status: "PENDING" };
update(p);
console.log(p.status);
~~~

**Hướng giải:** In `"ACTIVE"`. Dù biến `p` được khai báo `const`, object vẫn mutable; hàm sửa thuộc tính `status` của object cũ rồi gán lại tham số cục bộ sang object mới. Người gọi vẫn trỏ tới object cũ đã sửa.

### Bài 16 — Biến module thay đổi không cần nhận tham số mutable

~~~python
count = 0

def next_number():
    global count
    count += 1
    return count

print(next_number(), next_number())
~~~

**Hướng giải:** In `1 2`. Hàm thao tác với tên toàn cục qua `global`. Hai lời gọi không có đối số nhưng vẫn quan sát trạng thái thay đổi; đây không phải ví dụ cho truyền tham chiếu qua tham số.

### Bài 17 — Đọc từ cache rồi sửa nội dung

~~~python
cache = {"u1": {"roles": ["reader"]}}

def get_user(key):
    return cache[key]

user = get_user("u1")
user["roles"].append("admin")
print(cache["u1"]["roles"])
~~~

**Hướng giải:** In `['reader','admin']`. API trả trực tiếp đối tượng mutable nằm trong cache. Nếu hệ thống không muốn người gọi tự sửa quyền, cần thiết kế lại quyền cập nhật và đường truy cập; một bản sao nông của dictionary ngoài **chưa đủ** vì list `roles` vẫn chia sẻ.

### Bài 18 — Qua mạng có phải cùng tham chiếu?

Máy khách gửi JSON `{"items":[1,2]}` đến máy chủ. Máy chủ giải mã và thêm `3` vào list của nó.

**Yêu cầu:** List trong bộ nhớ máy khách có tự đổi thành `[1,2,3]` không? Tại sao?

**Hướng giải:** Thông thường **không**. JSON được tuần tự hóa thành dữ liệu truyền và giải mã thành đối tượng ở không gian nhớ máy chủ. Muốn phía khách thay đổi, cần phản hồi/sự kiện và logic cập nhật client. Không nhầm “cùng giá trị ban đầu” với “cùng object runtime”.

### Bài 19 — Snapshot hay view?

Một API lấy danh sách giao dịch hiện tại rồi trả cho người gọi. Có hai thiết kế:

1. Trả trực tiếp list trong cache.
2. Trả một bản chụp độc lập của các record tại thời điểm đọc.

**Yêu cầu:** Thiết kế nào giúp người gọi không sửa nội dung cache qua kết quả trả? Chi phí và giới hạn gì cần chú ý?

**Hướng giải:** Trả **snapshot độc lập đủ sâu** giúp tránh mutation ngược qua alias. Nhưng sao chép có chi phí theo kích thước dữ liệu, và cần quy định mức snapshot/đồng bộ khi dữ liệu thay đổi. Nếu chỉ dùng `list(cache_items)` thì list ngoài độc lập nhưng record con vẫn chia sẻ. Một view chỉ đọc có thể vẫn phản ánh cập nhật từ bên giữ quyền sửa, khác một bản chụp tại thời điểm cố định.

### Bài 20 — Thiết kế hợp đồng hàm

Một hàm `apply_discount(order, percent)` được dùng trong mô-đun bán hàng. Nhóm A muốn hàm sửa `order` tại chỗ; nhóm B muốn hàm trả đơn hàng mới.

**Yêu cầu:** Nêu những điểm cần thống nhất để tránh lỗi.

**Hướng giải:** Hợp đồng phải nêu: kiểu và miền của `percent`, trường số tiền nào được cập nhật, có sửa `order` hay không, có sửa record lồng nhau không, có chia sẻ item con không, dữ liệu tiền được làm tròn theo quy tắc nào, xử lý lỗi ra sao và có bảo đảm transaction khi ghi DB không. Có thể tách thành hai API có tên rõ như `discounted_copy(order,p)` và `apply_discount_in_place(order,p)`, kèm kiểm thử rằng bản “copy” không làm thay đổi đầu vào và bản “in_place” giữ đúng bất biến.

## 19. Tổng kết và checklist

Hãy nhớ sáu nguyên tắc:

1. **Truyền giá trị và truyền tham chiếu là ngữ nghĩa của cơ chế gọi hàm**, không chỉ là đặc tính đối tượng có thể sửa hay không.
2. **Trong Python, tham số được ràng buộc tới đối tượng được truyền**: gán lại tên không thay tên người gọi, nhưng mutation trên đối tượng dùng chung có thể quan sát được bên ngoài.
3. **Trong C, tham số luôn nhận giá trị**, kể cả khi đó là giá trị con trỏ; trong C++, tham số `T&` cho phép dùng tham chiếu thật; trong Java, giá trị tham chiếu đối tượng được truyền theo giá trị.
4. **Mutable và immutable khác aliasing**: container ngoài bất biến vẫn có thể chứa dữ liệu con mutable; bản sao nông vẫn có thể chia sẻ cấu trúc con.
5. **Hợp đồng hàm phải công bố tác dụng phụ, quyền sở hữu và phạm vi kết quả trả về**: đây là điều kiện để mô-đun kết hợp an toàn.
6. **Không gian nhớ và ranh giới hệ thống quan trọng**: trong cùng tiến trình có thể chia sẻ object; qua JSON và mạng thông thường là truyền dữ liệu rồi tái dựng, không truyền cùng đối tượng bộ nhớ.

Checklist khi đọc và viết hàm:

- [ ] Đã phân biệt **đối số** và **tham số**?
- [ ] Ngôn ngữ và chữ ký hàm đang dùng cơ chế **pass-by-value, pass-by-reference hay object-sharing** nào?
- [ ] Có biết lệnh nào **gán lại biến**, lệnh nào **thay đổi object**?
- [ ] Đối tượng có **mutable** không? Có phần tử con mutable dù lớp ngoài immutable?
- [ ] Có nhiều **alias** tới cùng object không? Ai giữ quyền sửa?
- [ ] Nếu sao chép dữ liệu, đã xác định rõ **shallow copy**, **deep copy**, view hay snapshot?
- [ ] Tham số mặc định có tạo **đối tượng mutable được dùng lại** ngoài ý muốn không?
- [ ] Hàm có trả **dữ liệu nội bộ** khiến người gọi sửa trạng thái không được phép?
- [ ] Có trạng thái ngoài tham số như **global**, closure, cache, tệp hoặc DB?
- [ ] Các kết quả được truyền qua mạng có bị **serialize/deserialize** thành đối tượng khác không?
- [ ] Khi có **đa luồng**, mutation có cần khóa/giao dịch hoặc bất biến mạnh hơn không?
- [ ] Đã nêu **đầu vào hợp lệ, giá trị trả, lỗi, tác dụng phụ và thời gian sống**?
- [ ] Nếu tránh copy để tối ưu, đã phân tích chi phí, aliasing và tính an toàn của lựa chọn đó?
- [ ] Kiểm thử có so sánh cả **nội dung, danh tính đối tượng và trạng thái sau lời gọi** khi cần?
- [ ] Các mô-đun có thống nhất **ai sở hữu dữ liệu và ai được sửa** trước khi tích hợp?

**Kết luận:** Muốn hiểu một lời gọi hàm, không chỉ hỏi “tham trị hay tham chiếu?” mà còn cần hỏi **giá trị được truyền là gì, tham số được ràng buộc ra sao, đối tượng có mutable không, có bao nhiêu alias và thao tác nào thực sự được thực hiện**. Phân biệt những lớp ngữ nghĩa này giúp thiết kế hàm ít tác dụng phụ ngoài ý muốn, dự đoán kết quả chính xác, kiểm soát bộ nhớ và độ phức tạp, đồng thời xây dựng các mô-đun phối hợp đáng tin cậy trong chương trình và hệ thống thực tế.
