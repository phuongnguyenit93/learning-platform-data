# Ngăn xếp lời gọi và mối liên hệ với đệ quy

## 1. Một lời gọi hàm phải ghi nhớ những gì?

Hãy hình dung chương trình tính tổng số nút của một cây thư mục. Khi đang xử lý thư mục A, nó phải mở thư mục con B; bên trong B lại cần xử lý C. Chương trình cần nhớ rằng sau khi hoàn thành C, nó phải quay về B, rồi tiếp tục những việc còn lại ở A. **Ngăn xếp lời gọi (call stack)** là mô hình cho cơ chế ghi nhớ và quay lại đó.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây dựng nền tảng qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**; học bất biến, thao tác và độ phức tạp thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp. Ở chương **Ngăn xếp**, bài này giải thích mối liên hệ giữa **stack LIFO** và **đệ quy (recursion)**, từ đó giúp phân tích và hiện thực thuật toán trên cây, đồ thị và những bài toán phân rã thành bài toán con.

**Mục tiêu học tập:**

1. Phân biệt stack như một **kiểu dữ liệu trừu tượng (ADT)** với call stack do môi trường thực thi quản lý.
2. Mô tả **stack frame**, thứ tự gọi–trả về, điểm tiếp tục thực thi và các biến cục bộ.
3. Theo dõi đúng thứ tự **push/pop** khi chạy hàm đệ quy.
4. Viết điều kiện dừng, bước tiến tới điều kiện dừng và lập luận tính đúng đắn.
5. Phân tích riêng **thời gian**, **độ sâu lời gọi** và **bộ nhớ phụ**.
6. Hiểu lỗi vượt độ sâu lời gọi, đệ quy đuôi và cách chuyển sang stack tường minh.
7. Vận dụng vào DFS, duyệt cây và quay lui có phục hồi trạng thái.

## 2. Stack LIFO và call stack: giống nhau ở đâu?

Một **stack** tuân theo nguyên tắc **Last In, First Out (LIFO)**: phần tử được đưa vào sau cùng sẽ được lấy ra trước tiên.

| Thao tác stack ADT | Ý nghĩa | Chi phí phổ biến với cài đặt phù hợp |
| --- | --- | --- |
| **push(x)** | Đưa x lên đỉnh | O(1) với linked list, O(1) khấu hao với mảng động |
| **pop()** | Lấy và loại phần tử đỉnh | O(1) thường gặp |
| **peek()/top()** | Xem phần tử đỉnh, không loại | O(1) |
| **is_empty()** | Kiểm tra rỗng | O(1) |

**Call stack** có đặc tính LIFO tương tự, nhưng các phần tử được quản lý là **khung lời gọi hàm** chứ không phải giá trị do ứng dụng tùy ý push:

- Khi hàm **được gọi**, một trạng thái lời gọi mới được tạo và đặt lên trên trạng thái đang chờ.
- Khi hàm **kết thúc**, trạng thái lời gọi đó được thu hồi theo thứ tự ngược.
- Điều khiển trở lại vị trí đã gọi hàm, trong khung lời gọi nằm ngay dưới.

~~~text
Tại thời điểm gọi A -> B -> C:

      +--------------------+
Đỉnh  | Frame của C       |  <-- đang chạy
      +--------------------+
      | Frame của B       |  <-- tạm chờ C
      +--------------------+
      | Frame của A       |  <-- tạm chờ B
      +--------------------+
Đáy   | Frame gọi A       |  <-- ví dụ chương trình chính
      +--------------------+

C trả về -> frame C rời stack -> B chạy tiếp
B trả về -> frame B rời stack -> A chạy tiếp
~~~

**Điểm cần phân biệt:** Stack ADT là một giao diện cấu trúc dữ liệu mà bạn có thể cài bằng **mảng động** hoặc **danh sách liên kết**. Call stack là cơ chế ngữ nghĩa thực thi lời gọi; việc một runtime cài đặt các frame vật lý như thế nào là chi tiết của ngôn ngữ và máy ảo. Hãy dùng mô hình ngăn xếp để suy luận, không mặc định mọi biến cục bộ đều nằm nguyên vẹn trong một vùng RAM gọi là stack.

### 2.1. Vì sao LIFO là quy tắc phù hợp?

Giả sử A gọi B và B gọi C. Khi C chưa xong, B chưa thể hoàn tất phần công việc cần kết quả từ C; khi B chưa xong, A cũng chưa thể tiếp tục qua chỗ cần kết quả từ B. Vì vậy **C phải hoàn thành trước B, B phải hoàn thành trước A**. Đó là trình tự LIFO.

Quy tắc này không riêng đệ quy: một chuỗi hàm **không đệ quy** như main → parse → read_token cũng dùng call stack. Đệ quy chỉ là trường hợp một hàm gọi lại **chính nó** (trực tiếp) hoặc trở lại chính nó qua một chuỗi hàm khác (gián tiếp).

## 3. Một stack frame chứa gì?

Mỗi lần gọi một hàm cần một **ngữ cảnh thực thi riêng**. Mô hình khái niệm của một frame thường gồm:

| Thành phần | Vai trò |
| --- | --- |
| **Tham số / đối số** | Dữ liệu đầu vào của lần gọi cụ thể |
| **Biến cục bộ và giá trị tạm** | Trạng thái tính toán mà lần gọi cần giữ |
| **Địa chỉ/điểm tiếp tục (return address)** | Nơi chương trình tiếp tục khi hàm con kết thúc |
| **Trạng thái điều khiển** | Bước đang chạy, trạng thái lưu cần thiết của môi trường thực thi |
| **Thông tin liên kết frame** | Giúp trở lại ngữ cảnh lời gọi trước, tùy cách cài đặt |

Ví dụ hàm **outer** có biến cục bộ x, gọi **inner** có biến cục bộ y:

~~~python
def inner(value):
    y = value * 2
    return y + 1

def outer(number):
    x = number + 3
    result = inner(x)
    return result * 10

assert outer(2) == 110
~~~

Khi **inner(5)** đang chạy, trạng thái của **outer(2)** vẫn phải được ghi nhớ: **x = 5** và điểm cần tiếp tục là phép nhân kết quả trả về với 10. Biến y của inner là trạng thái riêng của inner, không phải biến x của outer.

### 3.1. Mỗi lần gọi đệ quy có các biến cục bộ riêng

Với một hàm gọi lại chính nó, **mã hàm giống nhau**, nhưng mỗi lời gọi có **tham số, biến cục bộ và vị trí thực thi riêng**. Vì vậy, thay đổi một biến cục bộ trong frame sâu hơn không có nghĩa tự động thay đổi biến cục bộ cùng tên trong frame phía trên.

Tuy nhiên, nếu các frame cùng nắm tham chiếu đến **một đối tượng có thể thay đổi** bên ngoài, chúng vẫn có thể cùng sửa đối tượng ấy. “Biến cục bộ riêng” không đồng nghĩa “mọi dữ liệu mà biến tham chiếu tới đều được sao chép”.

### 3.2. Call stack khác heap

**Call stack** mô tả ngữ cảnh lời gọi đang hoạt động; **heap** thường chỉ khu vực cấp phát các đối tượng sống theo cơ chế riêng. Trong nhiều ngôn ngữ, frame có thể lưu **tham chiếu** đến đối tượng nằm ở heap. Python tạo các đối tượng như list và dict theo cơ chế quản lý đối tượng của runtime; không nên khẳng định một list lớn là “nằm trên call stack” chỉ vì nó được tạo trong một hàm đệ quy.

Điều quan trọng cho phân tích bộ nhớ là: **các frame còn hoạt động có thể giữ những đối tượng còn sống**, nên tổng bộ nhớ chương trình giữ lại có thể tăng theo độ sâu đệ quy, bất kể vùng lưu vật lý.

## 4. Đệ quy là gì và vì sao dùng call stack?

Một hàm là **đệ quy trực tiếp** khi nó gọi lại chính nó với một bài toán nhỏ hơn. Dạng thường gặp:

1. **Điều kiện dừng (base case):** bài toán đủ đơn giản để trả kết quả ngay.
2. **Bước đệ quy (recursive case):** giải bài toán hiện tại thông qua lời gọi với đầu vào tiến gần điều kiện dừng.
3. **Ghép kết quả:** khi lời gọi con trả về, khung cha tiếp tục xử lý.

Sơ đồ điều khiển:

~~~mermaid
flowchart TD
    A["Gọi f(x)"] --> B{"Đã đạt điều kiện dừng?"}
    B -->|Có| C["Trả kết quả cơ sở"]
    B -->|Không| D["Chuẩn bị bài toán con nhỏ hơn"]
    D --> E["Gọi f(x') - tạo frame mới"]
    E --> F["Nhận kết quả sau khi frame con trả về"]
    F --> G["Kết hợp và trả kết quả"]
~~~

**Không phải mọi thuật toán đệ quy đều chỉ gọi một lần.** Duyệt cây nhị phân có thể gọi hai lần (nhánh trái rồi nhánh phải), quay lui có thể duyệt nhiều lựa chọn. Nhưng tại **một thời điểm**, call stack chỉ giữ các lời gọi đang nằm trên **một đường thực thi hiện hành**.

## 5. Theo dõi từng frame với giai thừa

Giai thừa của n nguyên không âm:

\[
0! = 1,\qquad 1! = 1,\qquad n! = n\cdot(n-1)!\quad(n\ge 2).
\]

~~~python
def factorial(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")
    if n <= 1:
        return 1                 # Điều kiện dừng
    return n * factorial(n - 1)  # Bước đệ quy

assert factorial(4) == 24
~~~

### 5.1. Pha đi xuống: push các frame

Khi gọi factorial(4):

~~~text
factorial(4) cần 4 * factorial(3)  -> chờ
factorial(3) cần 3 * factorial(2)  -> chờ
factorial(2) cần 2 * factorial(1)  -> chờ
factorial(1) trả về 1              -> base case
~~~

Tại điểm sâu nhất (chưa tính frame của trình gọi), stack có **4 frame factorial**, mỗi frame mang n khác nhau: 4, 3, 2, 1. Các phép nhân ở các frame 4, 3, 2 **chưa hoàn tất** vì còn chờ kết quả của frame con.

### 5.2. Pha đi lên: pop các frame

~~~text
factorial(1) = 1           -> pop frame n=1
factorial(2) = 2 * 1  = 2  -> pop frame n=2
factorial(3) = 3 * 2  = 6  -> pop frame n=3
factorial(4) = 4 * 6 = 24  -> pop frame n=4
~~~

| Thời điểm | Đỉnh call stack | Việc đang chờ ở frame bên dưới |
| --- | --- | --- |
| Sau khi gọi n = 4 | n = 4 | Trình gọi chờ kết quả |
| Sau khi gọi n = 3 | n = 3 | n = 4 chờ nhân với 4 |
| Sau khi gọi n = 2 | n = 2 | n = 3 chờ nhân với 3 |
| Sau khi gọi n = 1 | n = 1 | n = 2 chờ nhân với 2 |
| n = 1 trả về | n = 2 | Hoàn tất 2 × 1 |
| n = 2 trả về | n = 3 | Hoàn tất 3 × 2 |
| n = 3 trả về | n = 4 | Hoàn tất 4 × 6 |
| n = 4 trả về | Trình gọi | Nhận 24 |

**Bất biến quan trọng:** Mỗi frame đang chờ biết chính xác **đầu vào của nó** và **cách dùng kết quả con**. Khi frame ở đỉnh kết thúc, chương trình có đủ thông tin để quay về đúng frame cha. Đây chính là công việc call stack thực hiện.

### 5.3. Phân tích thời gian và bộ nhớ

Nếu giả định mỗi phép nhân số nguyên có chi phí O(1) trên mô hình số có độ dài cố định và n đủ nhỏ để không tràn số, factorial có:

\[
T(n)=T(n-1)+O(1)=O(n),
\]

\[
D(n)=D(n-1)+1=O(n),
\]

trong đó **D(n)** là số frame đang hoạt động ở độ sâu lớn nhất. Vì mỗi frame cần O(1) trạng thái trong mô hình này, **bộ nhớ phụ do đệ quy là O(n)**.

Trong Python, kết quả giai thừa là số nguyên độ chính xác tùy ý, lớn dần theo n. Nếu tính cả chi phí phép nhân các số nguyên rất dài, tổng thời gian/bộ nhớ để tính và lưu kết quả có thể vượt mô hình O(n) với phép nhân hằng số. Đây là ví dụ cho việc **nêu rõ giả định** khi báo cáo Big-O.

## 6. Đệ quy gián tiếp và độ sâu lời gọi

Đệ quy không nhất thiết gọi lại cùng hàm trong một dòng. Ví dụ kiểm tra tính chẵn/lẻ theo cách minh họa:

~~~python
def is_even(n):
    if n == 0:
        return True
    return is_odd(n - 1)

def is_odd(n):
    if n == 0:
        return False
    return is_even(n - 1)

assert is_even(4)
assert is_odd(5)
~~~

**Tiền điều kiện:** Ví dụ chỉ dành cho **n nguyên không âm**. Nếu truyền n âm, hai hàm sẽ giảm mãi và không gặp n = 0; nếu truyền kiểu không đúng cũng có thể sai. Khi có **đệ quy gián tiếp**, việc xem từng hàm riêng lẻ chưa đủ để đánh giá khả năng dừng; cần phân tích toàn bộ **chu trình lời gọi**.

Một đường gọi có thể là:

~~~text
is_even(4)
  -> is_odd(3)
      -> is_even(2)
          -> is_odd(1)
              -> is_even(0)
                  -> True
~~~

Tại điểm sâu nhất có 5 frame thuộc hai hàm khác nhau. Chúng vẫn được đẩy vào và lấy ra theo LIFO, không có “stack riêng” cho từng tên hàm trong mô hình này.

## 7. Ba điều kiện để đệ quy đúng và dừng

Một chương trình đệ quy cần trả lời:

1. **Đúng ở cơ sở?** Mọi đầu vào tới điều kiện dừng được xử lý đúng?
2. **Tiến triển?** Mỗi lời gọi thực sự đưa bài toán tới gần điều kiện dừng, theo một thước đo không âm giảm nghiêm ngặt?
3. **Kết hợp đúng?** Nếu lời gọi con trả lời đúng bài toán nhỏ hơn, cách ghép kết quả có tạo lời giải đúng cho bài toán hiện tại?

Với factorial, một **thước đo tiến triển** là n:

- **Cơ sở:** n = 0 hoặc 1, trả 1.
- **Tiến triển:** nếu n > 1 thì gọi với n − 1, nhỏ hơn n nhưng vẫn không âm.
- **Kết hợp:** theo định nghĩa, n! = n × (n − 1)!.

Đó cũng là cấu trúc cơ bản của một chứng minh **quy nạp**. Giả sử lời gọi factorial(n−1) trả đúng; khi nhân với n ta được factorial(n) đúng. Điều kiện dừng giúp chuỗi quy nạp có điểm khởi đầu.

### 7.1. Hai lỗi đệ quy điển hình

~~~python
# Lỗi 1: không có điều kiện dừng.
def bad_one(n):
    return bad_one(n + 1)

# Lỗi 2: có điều kiện dừng nhưng không tiến gần tới nó.
def bad_two(n):
    if n == 0:
        return 0
    return bad_two(n)  # Đầu vào không đổi.
~~~

**Không chạy trực tiếp hai hàm lỗi** trên dữ liệu bình thường: chúng tạo chuỗi lời gọi không dừng cho tới khi môi trường thực thi báo lỗi hoặc cạn tài nguyên. Đối với dữ liệu cấu trúc có **chu trình** (đồ thị, liên kết ngược), điều kiện dừng theo độ lớn chưa chắc đủ; có thể cần **tập visited** để ngăn thăm lại.

### 7.2. Đệ quy có thể đúng về toán học nhưng không chạy được

Một hàm đệ quy có điều kiện dừng đúng vẫn có thể bị giới hạn bởi **độ sâu lời gọi** của runtime hoặc bộ nhớ của hệ thống. Ví dụ factorial(n) với n đủ lớn có độ sâu n, dù mọi lời gọi đều giảm n. Vì thế, chứng minh kết thúc về mặt toán học và bảo đảm chạy trong giới hạn tài nguyên là **hai vấn đề khác nhau**.

## 8. Đếm lời gọi khác với đếm frame đồng thời

Không được dùng số **lời gọi đã xảy ra** để suy thẳng ra số **frame cùng tồn tại**. Với một hàm phân nhánh thành hai lời gọi con, tổng lời gọi có thể tăng rất nhanh nhưng tại một thời điểm ngăn xếp chỉ giữ **một đường đệ quy**.

### 8.1. Fibonacci ngây thơ: nhiều lời gọi, độ sâu nhỏ hơn

~~~python
def fibonacci(n):
    if n < 0:
        raise ValueError("n phải không âm")
    if n <= 1:
        return n
    return fibonacci(n - 1) + fibonacci(n - 2)

assert fibonacci(6) == 8
~~~

Hàm trên tính lại cùng bài toán con nhiều lần:

~~~text
fib(5)
├── fib(4)
│   ├── fib(3)
│   └── fib(2)
└── fib(3)
    ├── fib(2)
    └── fib(1)

fib(3) và fib(2) xuất hiện lặp lại.
~~~

Với mô hình cộng số có chi phí hằng số, số lời gọi của Fibonacci ngây thơ tăng theo hàm mũ (một chặn trên dễ dùng là **O(2^n)**; chặt hơn là \(\Theta(\varphi^n)\) với \(\varphi\) là tỷ lệ vàng). Nhưng độ sâu tối đa chỉ **O(n)** vì mỗi đường gọi giảm n ít nhất một đơn vị trước khi dừng.

**Kết luận quan trọng:** Fibonacci ngây thơ có **thời gian hàm mũ** và **bộ nhớ stack tuyến tính**. Hai con số mô tả hai khía cạnh khác nhau.

### 8.2. Giảm lời gọi lặp bằng memoization

~~~python
from functools import lru_cache

@lru_cache(maxsize=None)
def fib_memo(n):
    if n < 0:
        raise ValueError("n phải không âm")
    if n <= 1:
        return n
    return fib_memo(n - 1) + fib_memo(n - 2)

assert fib_memo(30) == 832040
~~~

Memoization lưu kết quả của từng n để không tính lại. Trong mô hình phép cộng O(1), có **O(n)** trạng thái khác nhau; tổng thời gian O(n), **bộ nhớ cache O(n)** và **bộ nhớ stack O(n)** theo đường đệ quy dài nhất. Chi phí thực tế của số nguyên lớn và giới hạn recursion vẫn cần xét riêng. **Cache giúp giảm số lần tính, không tự xóa độ sâu chuỗi đệ quy lần đầu**.

## 9. Đệ quy trên cây: mỗi đường đi là một chuỗi frame

Cấu trúc **cây** vốn có định nghĩa tự nhiên: mỗi cây con cũng là một cây. Ta có thể giải bài toán trên một nút bằng cách giải cùng bài toán trên các nút con.

Ví dụ tính **chiều cao cây nhị phân**, quy ước cây rỗng cao 0 và nút lá cao 1:

\[
H(null)=0,\qquad
H(x)=1+\max(H(x.left),H(x.right)).
\]

~~~python
from dataclasses import dataclass

@dataclass
class TreeNode:
    value: int
    left: "TreeNode | None" = None
    right: "TreeNode | None" = None

def tree_height(node):
    if node is None:
        return 0
    return 1 + max(tree_height(node.left),
                   tree_height(node.right))

root = TreeNode(10,
                TreeNode(5, TreeNode(3), None),
                TreeNode(20))
assert tree_height(root) == 3
~~~

### 9.1. Call stack phản ánh cấu trúc cây như thế nào?

Khi đang xử lý một nút, lời gọi của nút cha **chờ** kết quả hai cây con. Với biểu thức ở trên, Python sẽ tính chiều cao cây con trái rồi cây con phải (theo thứ tự đánh giá đối số). Hai nhánh **không nhất thiết cùng nằm trên stack** tại một thời điểm. Độ sâu lớn nhất của call stack tương ứng với **đường đi dài nhất từ gốc xuống một nút rỗng**.

Ví dụ:

~~~text
        10
       /  \
      5    20
     /
    3

Chuỗi frame sâu nhất:
height(10) -> height(5) -> height(3) -> height(None)
~~~

Nếu cây có n nút và chiều cao h (đếm theo số nút trên đường sâu nhất), thuật toán thăm mỗi nút một lần nên **thời gian O(n)**. Nếu mỗi frame chỉ giữ O(1) trạng thái, **bộ nhớ phụ của lời gọi O(h)**, với một mức frame hằng số thêm ở trường hợp cây con rỗng.

- **Cây cân bằng:** h thường O(log n), nên bộ nhớ stack O(log n).
- **Cây lệch thành một chuỗi:** h = O(n), nên bộ nhớ stack O(n).
- **Tổng thời gian vẫn O(n)** với cả hai dạng, bởi mọi nút được xử lý đúng một lần.

### 9.2. Một chú ý về giá trị cục bộ lớn

O(h) chỉ đúng khi mỗi frame giữ **O(1) bộ nhớ phụ**. Nếu tại một lời gọi trên đường sâu k, chương trình tạo và **giữ lại** một mảng có độ dài tỷ lệ với k trong khi gọi con, tổng vùng nhớ còn sống có thể lớn hơn O(h), thậm chí O(h²) trong một ví dụ thích hợp. Các vùng nhớ đó có thể được cấp trên heap, nhưng vẫn bị **giữ sống bởi những frame đang hoạt động**.

Vì thế, phân tích bộ nhớ cần tính **số frame tối đa nhân lượng trạng thái sống trong từng frame**, và tính riêng bộ nhớ dữ liệu đầu vào/đầu ra.

## 10. Đệ quy DFS trên đồ thị: phải ngăn chu trình

**Depth-First Search (DFS)** đi sâu dọc một nhánh trước khi quay lui, phù hợp tự nhiên với call stack. Nhưng **đồ thị** khác cây ở chỗ một đỉnh có thể có nhiều đường dẫn tới nó, thậm chí có chu trình.

Nếu chỉ gọi đệ quy cho mọi láng giềng mà không đánh dấu, một đồ thị A → B → A sẽ tạo chuỗi lời gọi không dừng. Cần **visited** để ghi nhớ đỉnh đã được khám phá.

~~~python
def dfs_recursive(graph, start):
    visited = set()
    order = []

    def visit(u):
        visited.add(u)            # Đánh dấu trước khi gọi con
        order.append(u)
        for v in graph.get(u, []):
            if v not in visited:
                visit(v)

    visit(start)
    return order

graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D"],
    "D": ["A"],       # Chu trình D -> A
}

assert dfs_recursive(graph, "A") == ["A", "B", "D", "C"]
~~~

### 10.1. Vì sao phải đánh dấu trước lời gọi sâu hơn?

Khi vào visit(u), ngay lập tức đưa u vào visited, **trước khi** xét láng giềng. Nếu một nhánh quay ngược trở lại u, điều kiện **v not in visited** sẽ thất bại; u không được gọi lại.

**Bất biến:** Mọi đỉnh đã bắt đầu xử lý đều thuộc visited; mỗi đỉnh được đi vào thân visit nhiều nhất một lần. Với tập visited có tra cứu O(1) kỳ vọng, duyệt phần đồ thị tới được có:

\[
T=O(V_r+E_r),
\]

trong đó \(V_r\) và \(E_r\) là số đỉnh/cạnh thực sự được thăm từ điểm bắt đầu. Khi duyệt **toàn đồ thị**, lặp qua mọi đỉnh để bắt đầu DFS ở thành phần chưa thăm sẽ cho O(V + E) với danh sách kề.

**Bộ nhớ phụ:** visited có thể O(V), danh sách order O(V), và call stack O(h), với h là độ dài đường DFS sâu nhất, **h ≤ V** khi không gọi lại đỉnh đã thăm. Tính cả visited/order, tổng bộ nhớ phụ O(V). Dùng call stack không làm mất nhu cầu lưu visited trong đồ thị có chu trình.

### 10.2. DFS không phải BFS

**DFS** đi sâu trước, dùng call stack hoặc stack tường minh. **BFS** thăm theo lớp khoảng cách và dùng **queue FIFO**. Cả hai có thể tốn O(V + E) trên danh sách kề, nhưng thứ tự duyệt và các thuộc tính thuật toán khác nhau. Chỉ đổi từ stack sang queue không phải thay đổi vô hại nếu bài toán cần đường đi ngắn nhất theo số cạnh trong đồ thị không trọng số.

## 11. Chuyển đệ quy sang stack tường minh

Đệ quy dùng **call stack ẩn** do runtime quản lý. Ta cũng có thể tự tạo **stack ADT** để lưu trạng thái cần thiết cho việc tiếp tục thuật toán. Cách này thường giúp kiểm soát bộ nhớ và tránh giới hạn độ sâu đệ quy của ngôn ngữ, nhưng **không tự giảm số công việc thuật toán**.

### 11.1. Giai thừa: lưu các phép nhân đang chờ

~~~python
def factorial_explicit_stack(n):
    if n < 0:
        raise ValueError("n phải không âm")

    pending_multipliers = []
    while n > 1:
        pending_multipliers.append(n)  # Đẩy việc còn chờ
        n -= 1

    answer = 1                       # Trường hợp cơ sở
    while pending_multipliers:
        answer *= pending_multipliers.pop()
    return answer

assert factorial_explicit_stack(4) == 24
~~~

Stack tường minh trên chứa các **phép nhân cần hoàn thành** theo thứ tự ngược. Nó mô phỏng công việc khung cha phải nhớ sau khi lời gọi con kết thúc, nhưng **không tự động biến thuật toán thành O(1) bộ nhớ**: pending_multipliers có thể chứa O(n) phần tử.

Nếu bài toán chỉ cần kết quả giai thừa, một vòng lặp đơn giản không cần lưu các phép nhân chờ:

~~~python
def factorial_loop(n):
    if n < 0:
        raise ValueError("n phải không âm")
    answer = 1
    for value in range(2, n + 1):
        answer *= value
    return answer

assert factorial_loop(4) == 24
~~~

Trong mô hình phép nhân hằng số, vòng lặp có thời gian O(n), **bộ nhớ phụ O(1)** nếu không tính bộ nhớ của số kết quả lớn. Đây mới là ví dụ **đổi cách giải** giúp giảm nhu cầu lưu trạng thái đang chờ, không chỉ thay một stack ẩn bằng stack do ta quản lý.

### 11.2. Một phiên bản DFS tường minh mô phỏng đúng frame

Để giữ **thứ tự DFS giống phiên bản đệ quy** khi thứ tự láng giềng không đổi, mỗi frame tường minh cần lưu **đỉnh đang xử lý** và **bộ duyệt các láng giềng chưa xét**. Nếu chỉ push mọi láng giềng cùng lúc, thứ tự có thể khác, đặc biệt khi đồ thị có cạnh chéo.

~~~python
def dfs_explicit_frames(graph, start):
    visited = {start}
    order = [start]

    # Mỗi frame: (đỉnh, iterator của các láng giềng)
    frames = [(start, iter(graph.get(start, [])))]

    while frames:
        u, neighbors = frames[-1]     # Peek, chưa pop
        try:
            v = next(neighbors)       # Tiếp tục đúng chỗ tạm dừng
        except StopIteration:
            frames.pop()             # Đã duyệt hết con của u
            continue

        if v not in visited:
            visited.add(v)
            order.append(v)
            frames.append((v, iter(graph.get(v, []))))

    return order

assert dfs_explicit_frames(graph, "A") == dfs_recursive(graph, "A")
~~~

**Liên hệ trực tiếp với stack frame của hàm:** Bộ iterator đóng vai trò **điểm tiếp tục thực thi**. Khi một đỉnh con hoàn thành, thuật toán pop frame con rồi tiếp tục iterator của frame cha. Đây chính là cơ chế mà phiên bản đệ quy đã giao cho call stack.

### 11.3. Chi phí của DFS tường minh

Phiên bản dùng danh sách kề, iterator và visited nói trên có **O(V + E)** thời gian để duyệt toàn đồ thị, dưới giả định thao tác set có O(1) kỳ vọng. Độ sâu của frames là **O(h)** với h là độ dài đường DFS hiện hành, tối đa O(V). Visited và order có thể dùng O(V) bộ nhớ.

**Ưu điểm:** Không cần một lời gọi hàm Python mới cho mỗi đỉnh, giảm nguy cơ chạm giới hạn recursion khi đồ thị rất sâu. **Giới hạn:** Vẫn có thể hết bộ nhớ nếu đồ thị/stack quá lớn; thuật toán có thể không phù hợp với luồng dữ liệu đang bị sửa trong khi iterator duyệt. Do đó, stack tường minh là một cách **quản lý tài nguyên chủ động**, không phải giải pháp vô hạn cho mọi kích thước đầu vào.

### 11.4. Vì sao một cách viết stack khác cho thứ tự khác?

Một triển khai DFS thường gặp là push các láng giềng lên stack rồi pop để xử lý. Cách này cũng có thể đúng về **tập đỉnh đến được**, nhưng:

- Stack lấy phần tử **cuối được push trước**, nên thứ tự có thể ngược với thứ tự danh sách kề.
- Nếu nhiều cạnh dẫn tới cùng đỉnh mà chưa đánh dấu đúng thời điểm, một đỉnh có thể được push nhiều lần.
- Ngay cả khi push theo thứ tự ngược để ưu tiên láng giềng bên trái, việc đánh dấu **toàn bộ hàng xóm ngay khi push** có thể làm thứ tự DFS khác đệ quy khi có cạnh chéo.

Vì thế phải phân biệt **đúng tập đỉnh tới được**, **đúng thứ tự DFS mong muốn** và **đúng giới hạn bộ nhớ**. Cách dùng frame có iterator ở mục 11.2 giúp mô phỏng chặt chẽ hành vi đệ quy.

## 12. Quay lui (backtracking): stack giữ cả việc cần hoàn tác

Trong **quay lui**, một hàm thường:

1. Chọn một phương án.
2. Ghi thay đổi vào **trạng thái hiện hành**.
3. Gọi đệ quy để khám phá tiếp.
4. **Hoàn tác** thay đổi sau khi lời gọi con trả về.

Call stack giúp nhớ đang ở **lựa chọn nào**, nhưng **không tự động hoàn tác các đối tượng dùng chung**. Phần khôi phục trạng thái phải được viết rõ.

### 12.1. Ví dụ liệt kê các tập con

~~~python
def subsets(numbers):
    result = []
    chosen = []

    def explore(index):
        if index == len(numbers):
            result.append(chosen.copy())
            return

        # Nhánh 1: không chọn numbers[index].
        explore(index + 1)

        # Nhánh 2: chọn phần tử, khám phá, rồi hoàn tác.
        chosen.append(numbers[index])
        explore(index + 1)
        chosen.pop()

    explore(0)
    return result

assert subsets([1, 2]) == [[], [2], [1], [1, 2]]
~~~

**Bất biến:** Trước và sau khi explore(index) hoàn tất, danh sách **chosen** ở frame gọi nó phải trở lại trạng thái cũ. Câu lệnh **chosen.pop()** ở cuối nhánh chọn là một phần thiết yếu của thuật toán, không phải tối ưu hiệu năng.

Với n phần tử, có **2^n tập con**. Khi sao chép trạng thái chosen vào kết quả ở mỗi lá, tổng thời gian và bộ nhớ lưu đầu ra có thể là **O(n·2^n)**. Độ sâu call stack và độ dài chosen lớn nhất là **O(n)**; không nên cộng bộ nhớ đầu ra vào “bộ nhớ stack”. Nếu chỉ phát từng tập con cho người gọi mà không giữ tất cả, chi phí lưu kết quả có thể khác.

### 12.2. Quay lui gặp ngoại lệ

Trong mã có thể phát sinh ngoại lệ, trạng thái dùng chung cần được phục hồi theo hợp đồng. Một mẫu an toàn hơn cho nhánh chọn là:

~~~python
chosen.append(value)
try:
    explore_next()
finally:
    chosen.pop()   # Khôi phục kể cả khi lời gọi con báo lỗi
~~~

Đây là mẫu minh họa, **value** và **explore_next** là các thành phần cần được định nghĩa trong thuật toán thực tế. Khôi phục ở finally giúp duy trì bất biến khi có exception trong luồng Python thông thường; nó không phải bảo đảm chống lỗi tiến trình hoặc bị chấm dứt cưỡng bức.

## 13. Đệ quy đuôi và tối ưu hóa lời gọi đuôi

Một lời gọi là **tail call** khi kết quả của hàm con được trả trực tiếp và frame cha không còn việc phải thực hiện **sau** khi lời gọi đó trả về.

So sánh:

~~~python
def factorial_regular(n):
    if n <= 1:
        return 1
    return n * factorial_regular(n - 1)
    # Sau khi hàm con trả về vẫn phải nhân với n.

def factorial_tail(n, acc=1):
    if n <= 1:
        return acc
    return factorial_tail(n - 1, acc * n)
    # Không còn phép nhân chờ sau khi lời gọi con trả về.
~~~

Đoạn mã minh họa giả định **n nguyên không âm** như công thức giai thừa. Hàm factorial_tail đẩy kết quả tích lũy vào tham số **acc**, do đó lời gọi đệ quy nằm ở vị trí đuôi.

**Tail-call optimization (TCO)** là khả năng của một số ngôn ngữ/runtime **tái sử dụng frame hiện tại** khi điều kiện tối ưu phù hợp, thay vì tạo thêm frame. Tuy nhiên:

- **Đệ quy đuôi không mặc nhiên có O(1) bộ nhớ stack** nếu runtime không bảo đảm TCO.
- **Python thông dụng không thực hiện tối ưu tail recursion** theo cách bảo đảm loại bỏ các frame lời gọi; viết factorial_tail không giúp tránh giới hạn recursion của Python.
- Các ngôn ngữ/runtime khác nhau có quy tắc riêng và có thể bị ảnh hưởng bởi chế độ debug, xử lý ngoại lệ hoặc đặc tính của lời gọi.

Vì vậy, với đường đệ quy có thể rất sâu, hãy dựa trên **bảo đảm của môi trường thực thi thực tế**, hoặc cân nhắc vòng lặp/stack tường minh.

## 14. Khi độ sâu lời gọi vượt giới hạn

Mỗi frame đang hoạt động tiêu thụ tài nguyên. Call stack có thể bị giới hạn bởi runtime, cấu hình hệ điều hành, bộ nhớ sẵn có hoặc các cơ chế bảo vệ riêng. Nếu độ sâu tăng quá lớn, chương trình có thể báo lỗi, ném ngoại lệ hoặc bị dừng theo cách phụ thuộc môi trường.

### 14.1. Python và RecursionError

Trong Python, nếu vượt giới hạn độ sâu lời gọi được interpreter quản lý, thường gặp **RecursionError**. Có thể xem giới hạn cấu hình bằng:

~~~python
import sys

print("Giới hạn đệ quy hiện tại:", sys.getrecursionlimit())
~~~

Giá trị được in **không phải một số cố định trên mọi hệ thống**, cũng không phải lời hứa rằng mọi lời gọi đều có thể đạt đúng mức ấy; các frame nội bộ và trạng thái hiện tại có thể ảnh hưởng. Không nên dùng việc **tăng tùy tiện giới hạn recursion** làm giải pháp đầu tiên. Đặt giới hạn quá cao có thể làm tiến trình cạn tài nguyên hoặc gặp giới hạn ngăn xếp ở cấp thấp.

Với thuật toán phải xử lý một danh sách liên kết dài hàng triệu nút, một cây lệch sâu hoặc chuỗi phụ thuộc rất dài, vòng lặp hoặc **stack tường minh** thường có khả năng kiểm soát tài nguyên tốt hơn.

### 14.2. Ba nguyên nhân cần phân biệt

| Hiện tượng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Gọi mãi không dừng | Thiếu base case hoặc đầu vào không tiến gần điều kiện dừng | Sửa logic, chứng minh thước đo tiến triển |
| Lặp do dữ liệu có chu trình | Đi lại cùng đỉnh/đối tượng khi duyệt | Thêm visited hoặc trạng thái đang xử lý |
| Logic đúng nhưng đường gọi quá sâu | Đầu vào có độ sâu hợp lệ lớn hơn khả năng runtime | Đổi sang vòng lặp/stack tường minh, thay thuật toán hoặc giới hạn dữ liệu |

**Không nên xử lý bằng cách bắt RecursionError rồi giả vờ trả kết quả thành công.** Khi lỗi xuất hiện, phần lớn công việc có thể đang dở; trả một giá trị thiếu mà không báo lỗi có nguy cơ tạo kết quả sai.

### 14.3. Exception cũng làm tháo dỡ các frame

Khi một lời gọi con ném ngoại lệ không được xử lý tại đó, runtime tìm nơi xử lý thích hợp ở những ngữ cảnh gọi phía trên. Các frame liên quan được **unwind** theo thứ tự phù hợp với ngữ nghĩa ngoại lệ, tương tự pha trả về nhưng **không hoàn thành tất cả phép tính đang chờ**.

Trong Python, **finally** có thể chạy khi rời một frame vì **return** hoặc do ngoại lệ truyền ra:

~~~python
def show_unwind(n):
    print("vào", n)
    try:
        if n == 0:
            return
        show_unwind(n - 1)
    finally:
        print("ra", n)

show_unwind(2)
~~~

Thứ tự in là:

~~~text
vào 2
vào 1
vào 0
ra 0
ra 1
ra 2
~~~

Ví dụ này phù hợp với cơ chế thu hồi tài nguyên và phục hồi trạng thái trong **backtracking**. Tuy vậy, không phải mọi trường hợp chấm dứt tiến trình đều chạy finally; ngữ nghĩa ngoại lệ phải được hiểu theo môi trường cụ thể.

## 15. Phân tích độ phức tạp có hệ thống

Khi đánh giá thuật toán đệ quy, đặt riêng ba câu hỏi:

1. **Thời gian:** Có bao nhiêu lời gọi/bước xử lý tổng cộng? Mỗi lời gọi làm việc gì ngoài gọi con?
2. **Độ sâu:** Tại thời điểm sâu nhất, có bao nhiêu frame cùng hoạt động?
3. **Bộ nhớ:** Mỗi frame giữ bao nhiêu trạng thái? Ngoài frame còn có visited, memo, đầu vào, kết quả hay đối tượng tạm nào?

| Thuật toán | Thời gian (mô hình thao tác đơn giản) | Độ sâu cực đại | Bộ nhớ phụ chính |
| --- | --- | --- | --- |
| Giai thừa đệ quy | O(n) | O(n) | O(n) stack |
| Giai thừa dùng vòng lặp | O(n) | O(1) | O(1) ngoài giá trị kết quả |
| Tìm nhị phân đệ quy trên mảng đã sắp xếp | O(log n) | O(log n) | O(log n) stack |
| Chiều cao cây nhị phân n nút | O(n) | O(h) | O(h) stack |
| DFS cây n nút | O(n) | O(h) | O(h) stack nếu không lưu danh sách kết quả |
| DFS đồ thị bằng danh sách kề | O(V + E) | O(V) xấu nhất | O(V) visited và stack, chưa tính đồ thị đầu vào |
| Fibonacci ngây thơ | O(2^n) chặn trên | O(n) | O(n) stack |
| Fibonacci có memo | O(n) | O(n) | O(n) cache và stack |
| Sinh mọi tập con và lưu kết quả | O(n·2^n) | O(n) | O(n) stack/path; O(n·2^n) đầu ra |

**Giả định bảng:** Các phép toán số, tra cứu set và xử lý một phần tử có chi phí hằng số; các số nguyên rất lớn hoặc khóa dài có thể làm chi phí thực tế khác. Với cây, h là chiều cao; với đồ thị, V và E là số đỉnh và cạnh của phần được xử lý hoặc toàn đồ thị như đã nêu.

### 15.1. Ví dụ tìm nhị phân đệ quy

~~~python
def binary_search_recursive(values, target, lo=0, hi=None):
    if hi is None:
        hi = len(values)

    if lo >= hi:
        return -1

    mid = lo + (hi - lo) // 2
    if values[mid] == target:
        return mid
    if values[mid] < target:
        return binary_search_recursive(values, target, mid + 1, hi)
    return binary_search_recursive(values, target, lo, mid)

data = [1, 4, 7, 9, 15, 21]
assert binary_search_recursive(data, 9) == 3
assert binary_search_recursive(data, 6) == -1
~~~

**Tiền điều kiện:** values đã được sắp xếp tăng dần bằng cùng quy tắc so sánh đang dùng để tìm. Mỗi lời gọi chỉ xét **một nửa** vùng còn lại:

\[
T(n)=T(\lfloor n/2\rfloor)+O(1)=O(\log n).
\]

Call stack sâu O(log n), và mỗi frame giữ O(1) biến cục bộ. Một phiên bản **vòng lặp** có thể đạt cùng thời gian O(log n) nhưng chỉ cần O(1) bộ nhớ phụ, vì không phải lưu các frame chờ.

### 15.2. Lỗi phân tích thường gặp

**Lỗi A — Cho rằng hai nhánh đệ quy có hai stack độc lập.** Với chương trình thực thi tuần tự, lời gọi nhánh trái có thể hoàn tất trước khi nhánh phải bắt đầu; độ sâu phụ thuộc **đường gọi sâu nhất**, không phải tổng số nút của cây lời gọi.

**Lỗi B — Cho rằng gọi hai lần luôn là O(2^n).** Nếu mỗi lời gọi giảm n theo quy tắc khác nhau, quan hệ truy hồi mới quyết định thời gian; ví dụ duyệt hai cây con rời nhau của một cây n nút vẫn chỉ O(n).

**Lỗi C — Cho rằng O(1) công việc trong mỗi frame nên tổng bộ nhớ O(1).** Nếu cùng lúc có h frame, bộ nhớ là O(h) trong mô hình mỗi frame O(1).

**Lỗi D — Bỏ qua kết quả được lưu.** Sinh 2^n tập con rồi giữ tất cả trong bộ nhớ cần rất nhiều không gian, dù call stack chỉ sâu O(n).

**Lỗi E — Quên dữ liệu lớn được frame giữ tham chiếu.** Một frame có thể giữ sống mảng tạm lớn trong khi gọi con; phần này cần tính vào bộ nhớ thực tế.

## 16. Cách quan sát call stack khi học và gỡ lỗi

Một số cách thực hành hữu ích:

- **Vẽ bảng frame:** ghi tên hàm, đối số, việc còn chờ, giá trị trả về. Chỉ cần ví dụ nhỏ như n = 3 hoặc cây 4 nút.
- **In theo độ sâu:** thêm khoảng trắng theo cấp gọi để thấy khi đi xuống và khi quay lên.
- **Đặt breakpoint:** dùng debugger xem các frame hiện hành, giá trị tham số và vị trí gọi hàm.
- **Đọc traceback:** khi có exception, traceback cho thấy chuỗi lời gọi liên quan, giúp phân biệt lỗi đầu vào, base case và chu trình.
- **Thử dữ liệu đối nghịch:** danh sách rỗng, một phần tử, cây lệch, đồ thị có chu trình, khóa lặp, đường phụ thuộc sâu.

Ví dụ in vết có thụt lề:

~~~python
def trace_factorial(n, depth=0):
    if n < 0:
        raise ValueError("n phải không âm")
    print("  " * depth + f"vào factorial({n})")

    if n <= 1:
        result = 1
    else:
        child = trace_factorial(n - 1, depth + 1)
        result = n * child

    print("  " * depth + f"ra factorial({n}) = {result}")
    return result

assert trace_factorial(3) == 6
~~~

Kết quả in dự kiến:

~~~text
vào factorial(3)
  vào factorial(2)
    vào factorial(1)
    ra factorial(1) = 1
  ra factorial(2) = 2
ra factorial(3) = 6
~~~

Đoạn in vết phục vụ **quan sát quá trình**, không phải thành phần bắt buộc của thuật toán. Khi đo hiệu năng, nên tắt in ra màn hình vì I/O có thể chi phối thời gian thực thi và che khuất chi phí thuật toán.

## 17. Mini project: sắp thứ tự công việc theo phụ thuộc

**Bối cảnh:** Một hệ thống triển khai có các công việc và quan hệ phụ thuộc. Ví dụ, ứng dụng **app** chỉ chạy sau **auth** và **db**, còn **auth** cũng cần **db**. Ta muốn xuất một thứ tự mà mọi công việc xuất hiện **sau** những công việc nó phụ thuộc.

Đây là một bài toán trên **đồ thị có hướng**. Hãy biểu diễn cạnh từ **công việc tới điều kiện tiên quyết**; với cách biểu diễn này, một công việc được đưa vào kết quả **sau khi** DFS xử lý xong mọi điều kiện tiên quyết. Đồ thị không được có chu trình phụ thuộc.

### 17.1. Ba trạng thái đỉnh khi DFS

| Trạng thái | Ý nghĩa |
| --- | --- |
| **0 — Chưa thăm** | Chưa bắt đầu xử lý công việc |
| **1 — Đang xử lý** | Công việc nằm trên đường gọi DFS hiện tại |
| **2 — Hoàn tất** | Toàn bộ điều kiện tiên quyết đã xử lý xong |

Nếu khi duyệt gặp lại một đỉnh ở trạng thái **1**, nghĩa là vừa gặp **cạnh quay về đường đệ quy hiện hành** và tồn tại chu trình. Call stack lúc này chứa một đường giúp giải thích chu trình đó. Nếu gặp trạng thái **2**, ta không cần xử lý lại.

### 17.2. Cài đặt minh họa

~~~python
def order_by_dependencies(dependencies):
    # Map: công việc -> danh sách những việc phải hoàn tất trước nó.
    state = {}  # 0: chưa thăm; 1: đang xử lý; 2: hoàn tất
    result = []

    def visit(job):
        current = state.get(job, 0)
        if current == 1:
            raise ValueError(f"chu trình phụ thuộc tại {job}")
        if current == 2:
            return

        state[job] = 1
        for prerequisite in dependencies.get(job, []):
            visit(prerequisite)

        state[job] = 2
        result.append(job)

    for job in dependencies:
        visit(job)
    return result

tasks = {
    "app": ["auth", "db"],
    "auth": ["db"],
    "db": [],
}

order = order_by_dependencies(tasks)
assert order.index("db") < order.index("auth") < order.index("app")

cyclic = {
    "A": ["B"],
    "B": ["A"],
}
try:
    order_by_dependencies(cyclic)
except ValueError:
    pass   # Chu trình được phát hiện.
else:
    raise AssertionError("phải phát hiện chu trình")
~~~

**Bất biến:** Đỉnh trạng thái 1 nằm trên đường DFS đang xử lý; đỉnh trạng thái 2 đã được đưa vào kết quả và các prerequisite của nó đã được đưa vào trước. Vì vậy, khi thêm job vào result, toàn bộ điều kiện tiên quyết đến được của nó đã xuất hiện.

Nếu V là số công việc khác nhau (kể cả công việc chỉ xuất hiện ở danh sách phụ thuộc) và E là số quan hệ, thuật toán có thời gian **O(V + E)** với map tra cứu kỳ vọng O(1). Bộ nhớ **O(V)** cho state/result và **O(h)** call stack, trong đó h có thể tới V. Với chuỗi phụ thuộc rất sâu, cần cân nhắc **DFS dùng stack tường minh** hoặc thuật toán topo dùng bậc vào và queue (như Kahn) để tránh phụ thuộc giới hạn recursion.

**Lưu ý thực tế:** Thứ tự topo có thể **không duy nhất** khi nhiều công việc độc lập. Nếu hệ thống yêu cầu thứ tự xác định, cần quy định thứ tự chọn công việc/phụ thuộc, không chỉ phụ thuộc vào thứ tự tình cờ của cấu trúc lưu trữ.

### 17.3. Mở rộng bài tập

1. Yêu cầu thuật toán trả thêm danh sách **đường đi tạo chu trình** bằng cách theo dõi các đỉnh đang ở trong stack.
2. Viết bản dùng **stack tường minh** lưu đỉnh cùng iterator điều kiện tiên quyết.
3. Cho phép **đầu vào rất sâu**, đo độ sâu lớn nhất và so sánh với phiên bản đệ quy.
4. Thêm điều kiện công việc ưu tiên cao hơn, nhưng không được vi phạm quan hệ phụ thuộc; hãy lý giải khi nào cần thêm **heap** hoặc hàng đợi ưu tiên.

## 18. Bài tập và gợi ý đáp án

### Bài 1 — Vẽ thứ tự stack frame

Với lời gọi **factorial(3)**, hãy vẽ các frame tại thời điểm sâu nhất, ghi tham số n và phép nhân mà frame cha đang chờ. Khi lời gọi kết thúc, thứ tự pop là gì?

*Gợi ý:* Các frame factorial(3), factorial(2), factorial(1) cùng hoạt động; pop theo 1, 2, 3. Kết quả lần lượt 1, 2, 6.

### Bài 2 — Có hai lời gọi thì bộ nhớ bao nhiêu?

Hàm duyệt cây nhị phân đệ quy gọi lần lượt vào nhánh trái và nhánh phải. Cây có n nút và chiều cao h. Hãy phân tích thời gian và bộ nhớ stack nếu mỗi frame dùng O(1) biến cục bộ.

*Gợi ý:* Mỗi nút được xử lý một lần: O(n) thời gian. Call stack chỉ chứa một đường gọi tại một thời điểm: O(h) bộ nhớ, không phải O(n) chỉ vì có hai lời gọi.

### Bài 3 — Chứng minh tiến triển

Hàm f(n) gọi f(n−2) khi n > 0 nhưng chỉ có base case n = 0. Với n lẻ dương có chuyện gì xảy ra? Hãy sửa điều kiện dừng hoặc thước đo để thuật toán an toàn.

*Gợi ý:* Chuỗi n = 3 → 1 → −1 → −3 không bao giờ tới 0. Cần thiết kế base case cho các trạng thái có thể đạt hoặc kiểm tra miền đầu vào.

### Bài 4 — Phân biệt thời gian và độ sâu Fibonacci

Vì sao Fibonacci đệ quy ngây thơ tốn thời gian hàm mũ nhưng chỉ cần O(n) frame cùng lúc? Memoization thay đổi đại lượng nào?

*Gợi ý:* Tổng số nhánh lớn nhưng tại một thời điểm chỉ chạy một đường sâu; cache tránh tính lại trạng thái nhưng không loại bỏ đường gọi sâu n đầu tiên.

### Bài 5 — DFS có chu trình

Với đồ thị A → B → C → A và cạnh A → D, hãy mô tả chuyện xảy ra nếu không có visited. Sau khi thêm visited, mỗi đỉnh có thể được gọi visit mấy lần?

*Gợi ý:* Không có visited, chu trình gây gọi lặp. Đánh dấu ngay khi bắt đầu visit làm mỗi đỉnh được đi vào thân hàm tối đa một lần.

### Bài 6 — So sánh đệ quy và stack tường minh

Viết hai phiên bản DFS cho cùng danh sách kề: một dùng hàm gọi đệ quy, một lưu **(đỉnh, iterator)** trên stack. Hãy so sánh tập đỉnh, thứ tự đi qua, độ phức tạp và giới hạn độ sâu.

*Gợi ý:* Với quy tắc xử lý láng giềng giống nhau, cách lưu iterator có thể khôi phục chính xác điểm tiếp tục của mỗi frame; thời gian O(V + E), bộ nhớ O(V) kể cả visited.

### Bài 7 — Backtracking và hoàn tác

Trong thuật toán sinh tập con, bỏ dòng **chosen.pop()** sau lời gọi nhánh chọn. Hãy chạy tay với danh sách [1, 2] và chỉ ra vì sao kết quả sau đó sai.

*Gợi ý:* chosen vẫn giữ phần tử của nhánh trước khi quay về cấp cha; trạng thái được “thừa kế” không đúng sang nhánh khác. Phải khôi phục chosen về giá trị trước khi chọn.

### Bài 8 — Tail recursion

Hãy biến tính giai thừa từ kiểu **n × factorial(n−1)** thành kiểu sử dụng **accumulator**. Vì sao phiên bản đó vẫn có thể gặp RecursionError trong Python? Viết lại bằng vòng lặp.

*Gợi ý:* Tail call chỉ giúp giảm frame nếu runtime hỗ trợ TCO tương ứng; Python thông dụng không bảo đảm. Vòng lặp giữ cùng công thức tích lũy nhưng không phải gọi n lần.

### Bài 9 — Bảng chi phí

Ba thuật toán có số lời gọi lần lượt là O(n), O(n log n) và O(2^n). Có thể kết luận bộ nhớ stack của chúng theo ba số đó không? Muốn phân tích cần thông tin gì?

*Gợi ý:* Không. Cần hình dạng cây lời gọi, độ sâu đường dài nhất, kích thước frame và dữ liệu tạm mà frame giữ sống.

### Bài 10 — Phát hiện chu trình phụ thuộc

Cho A phụ thuộc B, B phụ thuộc C, C phụ thuộc A. Trong thuật toán ở mục 17, tại sao gặp trạng thái 1 chứng minh có chu trình? Gặp trạng thái 2 có làm phát sinh chu trình mới không?

*Gợi ý:* Trạng thái 1 tương ứng một đỉnh trên đường đang xử lý; quay lại đỉnh ấy tạo đường khép kín. Trạng thái 2 đã hoàn tất nên có thể bỏ qua mà không cần duyệt lại.

## 19. Checklist trước khi chọn đệ quy

1. **Bài toán có cấu trúc tự lặp?** Cây, chia để trị, DFS hoặc quay lui thường phù hợp.
2. **Điều kiện dừng đầy đủ?** Dữ liệu rỗng, một phần tử, đầu vào không hợp lệ và chu trình được xử lý?
3. **Thước đo tiến triển?** Mỗi lời gọi có làm bài toán nhỏ đi theo một tiêu chí rõ ràng?
4. **Bất biến của frame?** Frame cha phải giữ trạng thái nào và làm gì sau khi frame con trả về?
5. **Có dữ liệu dùng chung cần phục hồi?** Backtracking phải hoàn tác các thay đổi.
6. **Đã tính tổng lời gọi và độ sâu riêng?** Đừng nhầm thời gian với bộ nhớ stack.
7. **Frame có giữ dữ liệu lớn?** Hãy tính cả đối tượng tạm và đầu ra, không chỉ số lượng frame.
8. **Độ sâu cực đại có kiểm soát được?** Nếu có thể quá sâu, cân nhắc vòng lặp hoặc stack tường minh.
9. **Runtime có bảo đảm TCO không?** Đừng mặc định tail recursion tiết kiệm stack.
10. **Có cần visited/memo?** Đồ thị có chu trình cần visited; bài toán con trùng nhau có thể hưởng lợi từ memo.
11. **Thứ tự duyệt có quan trọng không?** Chuyển sang stack tường minh phải bảo toàn điểm tiếp tục và thứ tự con khi cần.
12. **Có kiểm thử ca biên và dữ liệu lớn?** Chạy tay bài toán nhỏ, đo độ sâu, kiểm kết quả, cân nhắc giới hạn tài nguyên.

## 20. Tổng kết

**Ngăn xếp lời gọi** giải thích cách chương trình nhớ ngữ cảnh khi các hàm gọi lồng nhau: **lời gọi sau cùng kết thúc trước tiên (LIFO)**. Đệ quy tận dụng cơ chế đó để giữ trạng thái của từng bài toán con và tiếp tục tính toán khi kết quả được trả về. Mỗi lần gọi tạo một ngữ cảnh riêng; độ sâu lớn nhất quyết định số frame cùng tồn tại, trong khi tổng số lời gọi và công việc quyết định thời gian.

Để dùng đệ quy đúng và hiệu quả, cần **base case, thước đo tiến triển, bất biến và chính sách lưu trạng thái**. Trên cây và đồ thị, call stack biểu diễn đường đi DFS hiện tại; trong quay lui, chương trình còn phải hoàn tác các thay đổi dùng chung. Khi độ sâu lớn hoặc muốn quản lý tài nguyên chủ động, có thể chuyển sang **stack tường minh**, đôi khi thay bằng vòng lặp ít bộ nhớ hơn. Chọn cách nào phải dựa trên **độ sâu, độ phức tạp thời gian–bộ nhớ, giới hạn runtime và tính rõ ràng của thuật toán**, không chỉ dựa trên việc mã đệ quy ngắn hơn.


