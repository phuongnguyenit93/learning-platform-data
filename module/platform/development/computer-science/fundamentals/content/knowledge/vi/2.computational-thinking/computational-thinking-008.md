# Tư duy đệ quy: bài toán con, trường hợp cơ sở và tiến triển

**Đệ quy (recursion)** là cách giải một bài toán bằng cách diễn đạt lời giải của nó thông qua lời giải cho một hoặc nhiều **bài toán con cùng dạng**, nhỏ hơn hoặc đơn giản hơn bài toán ban đầu. Đệ quy xuất hiện trong phép tính toán học, thuật toán chia để trị, duyệt cây, phân tích cú pháp, xử lý cấu trúc lồng nhau và nhiều công việc của hệ thống phần mềm.

Điểm quan trọng nhất của tư duy đệ quy không phải là “một hàm gọi lại chính nó”. Một lời giải đệ quy có ý nghĩa cần trả lời được ba câu hỏi:

1. **Bài toán con là gì?** Ta đã chuyển bài toán thành phiên bản nào dễ giải hơn?
2. **Trường hợp cơ sở ở đâu?** Khi nào ta biết đáp án trực tiếp mà không gọi tiếp?
3. **Tiến triển được bảo đảm ra sao?** Vì sao sau hữu hạn bước ta chắc chắn chạm trường hợp cơ sở?

Ba câu hỏi này là nền móng để viết chương trình đệ quy **đúng, dừng và có chi phí kiểm soát được**. Chúng kết nối tư duy tính toán với logic, chứng minh toán học, cấu trúc dữ liệu, bộ nhớ của chương trình và các bài toán thực tế.

## 1. Nhìn ra cấu trúc tự tương tự của bài toán

Hãy tưởng tượng cần tính tổng các điểm của một danh sách `[4, 7, 2]`. Ta có thể làm lần lượt từ trái sang phải, nhưng cũng có thể nghĩ:

> Tổng của cả danh sách bằng phần tử đầu tiên cộng với tổng của **phần còn lại**.

Với danh sách `[4, 7, 2]`:

~~~text
tổng([4, 7, 2])
    = 4 + tổng([7, 2])
    = 4 + 7 + tổng([2])
    = 4 + 7 + 2 + tổng([])
    = 4 + 7 + 2 + 0
    = 13
~~~

Tư duy ở đây gồm hai phần độc lập:

- Nếu **còn phần tử**, tách phần tử đầu và giao lại phần nhỏ hơn cho cùng một phương pháp.
- Nếu **không còn phần tử**, kết quả bằng 0; đây là trường hợp không cần gọi tiếp.

Viết dưới dạng công thức, với `S(i)` là tổng từ vị trí `i` đến cuối danh sách `a` dài `n`:

\[
S(i)=
\begin{cases}
0, & i=n,\\
a_i+S(i+1), & 0\le i<n.
\end{cases}
\]

Điều kiện `i=n` là **trường hợp cơ sở**. Biểu thức `S(i+1)` là **bài toán con**. Việc `i` tăng một đơn vị mỗi lần khiến số phần tử chưa xử lý `n-i` giảm, tạo ra **tiến triển**.

### 1.1. Đệ quy khác với lặp ở cách tổ chức suy nghĩ

Một vòng lặp thường mô tả “tiếp tục cập nhật trạng thái cho đến khi hoàn tất”. Đệ quy thường mô tả “để giải trường hợp lớn, hãy giải trường hợp nhỏ hơn cùng cấu trúc rồi kết hợp kết quả”.

Hai cách này có thể thực hiện cùng một phép tính:

~~~python
def sum_iterative(values):
    total = 0
    for value in values:
        total += value
    return total


def sum_recursive(values):
    def sum_from(i):
        if i == len(values):            # Trường hợp cơ sở
            return 0
        return values[i] + sum_from(i + 1)  # Bài toán con nhỏ hơn

    return sum_from(0)


assert sum_iterative([4, 7, 2]) == 13
assert sum_recursive([4, 7, 2]) == 13
assert sum_recursive([]) == 0
~~~

Ở ví dụ này, dùng **chỉ số** thay vì tạo bản sao của phần đuôi danh sách trong mỗi lời gọi, tránh phát sinh chi phí sao chép không cần thiết. Cả hai hàm có thời gian `O(n)` với `n` phần tử, nhưng bản đệ quy sử dụng thêm `O(n)` bộ nhớ ngăn xếp lời gọi, trong khi bản lặp chỉ cần `O(1)` bộ nhớ phụ cho việc tính tổng. Phân tích này xem phép cộng một phần tử là thao tác có chi phí hằng số.

Đệ quy hữu ích khi cấu trúc của dữ liệu hoặc cách chia bài toán phù hợp tự nhiên với cách “giải phần nhỏ rồi ghép lại”; không phải bài toán nào dùng đệ quy cũng tốt hơn dùng vòng lặp.

## 2. Ba thành phần bắt buộc của một lời giải đệ quy

Một mẫu khái quát:

~~~text
solve(problem):
    nếu problem thuộc một trường hợp cơ sở:
        trả lời trực tiếp

    tạo một hoặc nhiều subproblem nhỏ hơn
    giải từng subproblem bằng solve(subproblem)
    kết hợp kết quả và trả về
~~~

### 2.1. Bài toán con: giữ nguyên bản chất, giảm quy mô

Bài toán con phải thuộc **cùng loại** với bài toán gốc để có thể áp dụng lại quy tắc giải. Ví dụ:

| Bài toán gốc | Bài toán con hợp lệ | Cách kết hợp |
| --- | --- | --- |
| Tính tổng `n` phần tử | Tính tổng `n-1` phần tử còn lại | Cộng phần tử đầu tiên. |
| Tính `n!` với `n>0` | Tính `(n-1)!` | Nhân kết quả với `n`. |
| Tìm phần tử trong dãy đã sắp xếp | Tìm trong một nửa dãy còn có khả năng chứa đáp án | Giữ nguyên kết quả vị trí tìm được. |
| Đếm nút của cây | Đếm nút trong mỗi cây con | Cộng các kết quả và cộng 1 cho nút hiện tại. |
| Giải mê cung có nhánh | Giải từ từng trạng thái tiếp theo hợp lệ | Chọn một nhánh dẫn tới đích hoặc tổng hợp các nhánh. |

Việc “nhỏ hơn” không nhất thiết là giảm một số nguyên. Nó có thể là giảm chiều dài dãy, độ cao cây, số đỉnh chưa xét, phạm vi khoảng hoặc một độ đo được định nghĩa rõ ràng.

Nếu bài toán con chỉ có tên khác nhưng không giảm độ khó hoặc kích thước phù hợp, việc gọi lại rất dễ trở thành vòng gọi vô hạn.

### 2.2. Trường hợp cơ sở: lời giải có sẵn

Trường hợp cơ sở là điểm dừng mà tại đó kết quả xác định được **không cần thêm lời gọi đệ quy**. Ví dụ:

- Danh sách rỗng có tổng bằng 0.
- `0!=1`.
- Một nút lá của cây có thể được đếm trực tiếp.
- Đoạn tìm kiếm có độ dài 0 không chứa phần tử nào.

Một bài toán có thể có **nhiều trường hợp cơ sở**, chẳng hạn dãy Fibonacci định nghĩa `F(0)=0`, `F(1)=1`. Trường hợp cơ sở không nhất thiết là giá trị 0; nó phụ thuộc đặc tả của bài toán.

Cần xác định cả **miền đầu vào hợp lệ**. Ví dụ, hàm tính giai thừa theo công thức `n!=n(n-1)!` với cơ sở `0!=1` được định nghĩa ở đây cho số nguyên `n\ge 0`. Nếu đầu vào là `-2` mà hàm chỉ kiểm tra `n==0`, mỗi lời gọi tiếp tục giảm `n` và sẽ không bao giờ đạt 0.

~~~python
def factorial(n):
    if not isinstance(n, int) or isinstance(n, bool) or n < 0:
        raise ValueError("n phải là số nguyên không âm")
    if n == 0:
        return 1
    return n * factorial(n - 1)


assert factorial(0) == 1
assert factorial(4) == 24
~~~

Kiểm tra đầu vào là một phần của **hợp đồng hàm**: hàm nhận những gì và cam kết trả gì. Đoạn triển khai phù hợp cho `n` nhỏ; với `n` lớn, cần cân nhắc giới hạn độ sâu lời gọi của Python.

### 2.3. Tiến triển: phải có đường đến điểm dừng

Điều kiện dừng tự nó **không bảo đảm** thuật toán kết thúc. Xét lỗi:

~~~python
def broken_countdown(n):
    if n == 0:
        return "xong"
    return broken_countdown(n + 1)  # Sai: đi xa khỏi cơ sở nếu n > 0
~~~

Hàm có trường hợp cơ sở nhưng với `n=3` lại tạo `4,5,6,\ldots`. Cách đúng, nếu miền đầu vào là số nguyên không âm, là gọi `countdown(n - 1)`.

Để suy luận chặt chẽ, ta thường chọn một **độ đo tiến triển** (*variant* hoặc *ranking function*) `\mu(x)` với hai tính chất:

1. `\mu(x)` nhận giá trị trong một tập có thứ tự không cho phép giảm mãi, ví dụ các số nguyên không âm.
2. Mỗi lời gọi đệ quy hợp lệ đều làm `\mu` **giảm nghiêm ngặt**.

Với tổng danh sách ở trên, đặt `\mu(i)=n-i`. Khi `i<n`, lời gọi từ `i` sang `i+1` làm `\mu` giảm từ `n-i` xuống `n-i-1`. Do `\mu` không thể giảm vô hạn trong tập số nguyên không âm, quá trình cuối cùng đến `i=n`.

Đối với đệ quy cây, có thể lấy độ đo là **số nút của cây con**, giả sử cây hữu hạn và không có chu trình: mỗi cây con trực tiếp đều có ít nút hơn cây chứa nó.

Lưu ý: với nhiều nhánh đệ quy, từng nhánh phải có tiến triển phù hợp. Việc **một** nhánh giảm không cứu được nhánh khác tiếp tục gọi mãi.

## 3. Một lời gọi đệ quy chạy như thế nào trên máy?

Máy tính thực thi từng lời gọi hàm nhờ **ngăn xếp lời gọi** (*call stack*). Mỗi lời gọi đang hoạt động lưu những thông tin cần thiết để tiếp tục: tham số, biến cục bộ, vị trí cần quay về và các dữ liệu quản lý khác tùy ngôn ngữ/runtime.

Với `sum_recursive([4,7,2])`, diễn biến có thể hình dung:

~~~text
Giai đoạn đi xuống: gọi cho bài toán con

sum_from(0)  cần: 4 + sum_from(1)
  sum_from(1)  cần: 7 + sum_from(2)
    sum_from(2)  cần: 2 + sum_from(3)
      sum_from(3)  trả 0       <- cơ sở

Giai đoạn quay lên: kết hợp kết quả

    sum_from(2) trả 2 + 0  = 2
  sum_from(1)   trả 7 + 2  = 9
sum_from(0)     trả 4 + 9  = 13
~~~

Một cách khác để đọc sơ đồ là: lời gọi ngoài **tạm dừng** tại biểu thức cần kết quả từ lời gọi trong, sau đó tiếp tục khi lời gọi trong trả về. Ngăn xếp hoạt động theo nguyên tắc **vào sau, ra trước** (*LIFO*).

Với ba phần tử, đường đi có bốn lời gọi, gồm lời gọi cơ sở. Nói chung, nếu độ sâu lời gọi lớn nhất tỉ lệ với `n`, lượng bộ nhớ cho các khung lời gọi thường là `O(n)`. Chi phí mỗi khung phụ thuộc runtime và cách triển khai thực tế.

### 3.1. Vì sao có lỗi vượt ngưỡng đệ quy?

Không có ngăn xếp vô hạn. Đệ quy quá sâu có thể dẫn đến lỗi như `RecursionError` trong Python, hoặc hết vùng ngăn xếp trong những môi trường khác. Độ sâu được phép còn phụ thuộc giới hạn runtime, kích thước khung lời gọi và môi trường thực thi; không nên giả định một con số phổ quát.

Trong Python thông dụng, không nên dựa vào việc runtime tự tối ưu **đệ quy đuôi** (*tail recursion*) để loại bỏ khung lời gọi. Khi xử lý chuỗi tuyến tính rất dài, vòng lặp thường an toàn hơn; khi cần duyệt cây hoặc đồ thị rất sâu, có thể dùng **ngăn xếp tường minh** trên heap thay cho ngăn xếp lời gọi.

### 3.2. Ngăn xếp và thứ tự kết hợp

Nếu mỗi lời gọi cần làm việc **sau khi** lời gọi con trả về, ta có thao tác trong giai đoạn quay lên:

~~~python
def print_forward(values, i=0):
    if i == len(values):
        return
    print(values[i])                 # Trước lời gọi con
    print_forward(values, i + 1)


def print_backward(values, i=0):
    if i == len(values):
        return
    print_backward(values, i + 1)
    print(values[i])                 # Sau lời gọi con
~~~

Với `[1,2,3]`, hàm đầu in `1,2,3` và hàm sau in `3,2,1`. Vị trí thao tác so với lời gọi đệ quy quyết định thứ tự xử lý, đặc biệt quan trọng khi duyệt cây và sinh kết quả theo thứ tự.

## 4. Dùng logic và chứng minh để tin vào lời giải

Kiểm thử vài ví dụ giúp phát hiện lỗi; chứng minh giúp giải thích vì sao thuật toán đúng cho **mọi đầu vào thỏa tiền điều kiện**.

Xét hàm `sum_from(i)` trên danh sách cố định dài `n`, với tiền điều kiện `0\le i\le n`. Hậu điều kiện mong muốn là:

\[
\operatorname{sum\_from}(i)=\sum_{k=i}^{n-1} a_k.
\]

Ta có thể chứng minh bằng **quy nạp theo số phần tử còn lại** `r=n-i`:

**Cơ sở:** Với `r=0`, ta có `i=n`. Hàm trả 0, đúng bằng tổng của dãy rỗng.

**Bước quy nạp:** Giả sử hàm trả đúng tổng cho mọi đuôi danh sách có ít hơn `r` phần tử. Khi còn `r>0` phần tử, hàm trả `a_i+\operatorname{sum\_from}(i+1)`. Đuôi từ `i+1` còn `r-1` phần tử, nên theo giả thiết quy nạp, lời gọi con trả đúng tổng phần đuôi. Cộng `a_i` ta được tổng cần tìm.

**Tính dừng:** `r` giảm một sau mỗi lời gọi, không âm và cuối cùng bằng 0.

Kết quả: với tiền điều kiện đã nêu, thuật toán kết thúc và trả đúng tổng.

Cách chứng minh này chỉ hợp lệ nếu danh sách không bị thay đổi ngoài ý muốn khi hàm đang chạy. Nếu một luồng khác đồng thời sửa danh sách, tiền đề “danh sách cố định” có thể không còn đúng. Đây là nơi tính đúng của thuật toán gặp các vấn đề đồng thời trong hệ thống máy tính.

### 4.1. Phân biệt ba câu hỏi kiểm chứng

| Câu hỏi | Điều cần chứng minh hoặc kiểm tra |
| --- | --- |
| **Cơ sở có đúng?** | Những trường hợp đơn giản nhất được trả lời trực tiếp và chính xác. |
| **Bước quy nạp có đúng?** | Giả sử lời gọi con đúng, cách kết hợp có tạo đáp án đúng cho bài toán hiện tại không? |
| **Có dừng?** | Mọi nhánh thực thi có tiến về một trường hợp cơ sở trong số bước hữu hạn không? |

Một chương trình có thể **đúng nếu kết thúc** nhưng thực tế không kết thúc. Vì vậy, chứng minh cách kết hợp kết quả và chứng minh tiến triển là hai nhiệm vụ khác nhau.

## 5. Đệ quy chia để trị: không phải lúc nào cũng giảm một đơn vị

Một ví dụ tiêu biểu là **tìm kiếm nhị phân** trên danh sách đã sắp xếp theo thứ tự không giảm. Thay vì bỏ đi một phần tử mỗi lần, ta bỏ khoảng một nửa không gian tìm kiếm.

Yêu cầu: tìm chỉ số đầu tiên mà giá trị **lớn hơn hoặc bằng** `target`; nếu mọi phần tử nhỏ hơn mục tiêu thì trả về độ dài danh sách. Kết quả này còn gọi là *lower bound*.

~~~python
def lower_bound(sorted_values, target):
    def search(lo, hi):  # Xét khoảng nửa mở [lo, hi)
        if lo == hi:     # Khoảng rỗng: trường hợp cơ sở
            return lo

        mid = lo + (hi - lo) // 2
        if sorted_values[mid] < target:
            return search(mid + 1, hi)
        return search(lo, mid)

    return search(0, len(sorted_values))


data = [4, 7, 7, 12, 19]
assert lower_bound(data, 7) == 1
assert lower_bound(data, 8) == 3
assert lower_bound(data, 25) == 5
assert lower_bound([], 7) == 0
~~~

Trong ví dụ:

- **Bài toán con** là tìm vị trí trong khoảng chỉ số còn có thể chứa lời giải.
- **Cơ sở** là `lo=hi`, khi khoảng còn lại rỗng và ranh giới đã được xác định.
- **Tiến triển** là độ rộng `hi-lo` giảm nghiêm ngặt trong cả hai nhánh khi `lo<hi`.
- **Tiền điều kiện** là dữ liệu đã sắp xếp không giảm và truy cập phần tử theo chỉ số có hiệu quả.

Mỗi bước chỉ giữ một nhánh, kích thước giảm khoảng một nửa. Số lời gọi là `O(\log n)` với `n>0`; ở danh sách rỗng chỉ có lời gọi cơ sở. Ngoài thao tác so sánh và lấy chỉ số, thời gian chạy là `O(\log n)`, và ngăn xếp lời gọi cũng là `O(\log n)`.

Nếu dữ liệu chưa sắp xếp, khả năng loại bỏ một nửa khoảng không còn được bảo đảm: thuật toán có thể trả vị trí sai. Như vậy, chọn bài toán con đúng phụ thuộc **cấu trúc dữ liệu và tiền điều kiện**.

### 5.1. So sánh hai dạng đệ quy

| Đặc điểm | Tổng danh sách | Tìm kiếm nhị phân |
| --- | --- | --- |
| Quy mô sau mỗi lần gọi | Giảm 1 phần tử | Giảm khoảng một nửa |
| Số lời gọi con của một lời gọi | 1 | 1 |
| Công việc ngoài lời gọi con | Hằng số | Hằng số |
| Thời gian | `O(n)` | `O(\log n)` |
| Độ sâu ngăn xếp | `O(n)` | `O(\log n)` |
| Điều kiện quan trọng | Danh sách hữu hạn, không đổi trong lúc tính | Danh sách đã sắp xếp |

Ký hiệu `O(\cdot)` nói về tốc độ **tăng trưởng theo kích thước dữ liệu**; nó không cho biết trực tiếp thời gian mili-giây. Một lời gọi qua mạng, một truy vấn cơ sở dữ liệu hoặc một thao tác sao chép lớn có thể làm chi phí thực tế khác xa một phép cộng đơn giản.

## 6. Đệ quy trên cây: khi dữ liệu vốn đã lồng nhau

Một nền tảng học tập có thể tổ chức nội dung thành **chương → nhóm bài → bài học**. Cấu trúc này gần với một **cây**: mỗi nút có thể có các nút con, và mỗi nhánh lại là một cây nhỏ.

Giả sử một nút biểu diễn bằng từ điển có `title` và danh sách `children`. Muốn đếm **toàn bộ nút** gồm cả chương, nhóm và bài học:

~~~python
catalog = {
    "title": "Khoa học máy tính",
    "children": [
        {"title": "Logic", "children": []},
        {
            "title": "Thuật toán",
            "children": [
                {"title": "Đệ quy", "children": []},
                {"title": "Tìm kiếm", "children": []},
            ],
        },
    ],
}


def count_nodes(node):
    children = node["children"]
    if not children:              # Nút lá
        return 1
    return 1 + sum(count_nodes(child) for child in children)


assert count_nodes(catalog) == 5
~~~

Ta đọc lời giải như sau:

> Số nút của một cây bằng 1 nút gốc cộng tổng số nút của các cây con.

Trường hợp cơ sở là **nút lá**, có 0 nút con, nên kết quả bằng 1. Một cây hữu hạn, không có chu trình, cho phép mỗi lời gọi đi xuống một cây con thực sự nhỏ hơn; cuối cùng sẽ chạm lá.

### 6.1. Tính đúng bằng quy nạp cấu trúc

Với nút lá, thuật toán trả đúng 1. Giả sử thuật toán đếm đúng từng cây con trực tiếp. Mỗi nút của cây ban đầu nằm trong **đúng một** trong các nhóm: nút gốc hoặc một trong các cây con. Do đó, cộng 1 với tổng các kết quả con sẽ đếm mỗi nút đúng một lần. Lập luận này dựa vào đặc tính cây: các cây con không chia sẻ nút.

Nếu có `V` nút và mỗi nút được thăm đúng một lần, tổng thời gian là `O(V)` (giả sử truy cập và cộng đếm có chi phí hằng số). Độ sâu lời gọi bằng độ cao `h` của cây tính theo số nút trên đường dài nhất, nên bộ nhớ ngăn xếp là `O(h)`: cây cân đối có thể nông, cây lệch có thể sâu tới `O(V)`.

### 6.2. Khi không còn là cây

Đồ thị phụ thuộc bài học không nhất thiết là cây. Hai bài khác nhau có thể cùng yêu cầu một bài nền tảng; ngoài ra, cấu hình sai có thể tạo chu trình:

~~~text
Bài A yêu cầu B
Bài B yêu cầu C
Bài C yêu cầu A   <- chu trình
~~~

Nếu duyệt bằng đệ quy ngây thơ, thuật toán có thể thăm đi thăm lại một nút. Ở đây, “đi xuống một cạnh” **không tự động tạo tiến triển** vì ta có thể quay về trạng thái đã gặp.

Cách xử lý phổ biến là lưu **trạng thái duyệt**:

- **Chưa thăm:** chưa xử lý nút.
- **Đang thăm:** nút thuộc đường đệ quy hiện tại.
- **Đã xong:** nút và các phụ thuộc của nó đã được xử lý.

Ví dụ sau tạo thứ tự học sao cho bài tiên quyết xuất hiện trước bài phụ thuộc, đồng thời phát hiện chu trình:

~~~python
def learning_order(prerequisites):
    # prerequisites[course] = danh sách bài phải học trước course
    state = {}          # 1: đang thăm; 2: đã xong
    order = []

    def visit(course):
        status = state.get(course, 0)
        if status == 1:
            raise ValueError("Phát hiện chu trình tiên quyết")
        if status == 2:
            return

        state[course] = 1
        for required in prerequisites.get(course, []):
            visit(required)
        state[course] = 2
        order.append(course)

    for course in prerequisites:
        visit(course)

    return order


deps = {
    "Đệ quy": ["Hàm", "Logic"],
    "Hàm": ["Biến"],
    "Logic": [],
    "Biến": [],
}

order = learning_order(deps)
assert order.index("Biến") < order.index("Hàm") < order.index("Đệ quy")
assert order.index("Logic") < order.index("Đệ quy")
~~~

Mỗi đỉnh được mở rộng tối đa một lần và mỗi cạnh phụ thuộc được xem xét tối đa một lần, nên với `V` đỉnh và `E` cạnh, thời gian là `O(V+E)` (giả sử tra cứu từ điển có chi phí trung bình hằng số). Trạng thái, kết quả và ngăn xếp cần `O(V)` bộ nhớ. Nếu đồ thị có chu trình, ngoại lệ cho biết không tồn tại một thứ tự tuyến tính đáp ứng tất cả quan hệ “phải học trước”.

Trong tình huống này, **tiến triển** được đảm bảo nhờ tập trạng thái hữu hạn: nút chuyển từ chưa thăm sang đang thăm rồi đã xong; mọi lần gặp lại nút đang thăm bị phát hiện là chu trình, còn nút đã xong không bị duyệt lại. Đây là mở rộng của tư duy đệ quy từ cây sang đồ thị.

## 7. Nhiều bài toán con: từ đệ quy đơn tới chia để trị và ghi nhớ

Một lời gọi đệ quy có thể tạo **nhiều** bài toán con. Vấn đề quan trọng là các bài toán con có **trùng lặp** hay không.

### 7.1. Fibonacci: lời giải ngắn nhưng công việc lặp nhiều

Với `F(0)=0`, `F(1)=1` và `F(n)=F(n-1)+F(n-2)` khi `n\ge 2`, mã đệ quy trực tiếp gần như chép nguyên công thức:

~~~python
def fib_slow(n):
    if n < 0:
        raise ValueError("n phải không âm")
    if n < 2:
        return n
    return fib_slow(n - 1) + fib_slow(n - 2)
~~~

Nhưng để tính `F(5)`, hàm sẽ tính `F(3)` trong cả nhánh `F(4)` lẫn nhánh `F(3)` trực tiếp. Khi `n` tăng, nhiều kết quả được tính lại:

~~~text
F(5)
├── F(4)
│   ├── F(3)
│   │   ├── F(2)
│   │   └── F(1)
│   └── F(2)
└── F(3)        <- F(3) được giải lại
    ├── F(2)
    └── F(1)
~~~

Số lời gọi tăng theo cấp số mũ, có thể chặn trên bằng `O(2^n)`; với mô hình chi phí số học hằng số, tốc độ tăng chính xác hơn liên quan đến `\varphi^n`, trong đó `\varphi=(1+\sqrt5)/2`. Độ sâu lời gọi lớn nhất vẫn chỉ `O(n)`. Vì vậy, **độ sâu ngăn xếp** và **tổng số lời gọi** là hai đại lượng khác nhau.

### 7.2. Ghi nhớ kết quả bài toán con (memoization)

Nếu nhiều lời gọi có cùng tham số, ta có thể tính một lần rồi lưu để dùng lại:

~~~python
from functools import lru_cache


@lru_cache(maxsize=None)
def fib_memo(n):
    if n < 0:
        raise ValueError("n phải không âm")
    if n < 2:
        return n
    return fib_memo(n - 1) + fib_memo(n - 2)


assert fib_memo(10) == 55
~~~

Với `n` không âm, chỉ có `n+1` bài toán con khác nhau từ `F(0)` đến `F(n)`. Nếu mỗi phép cộng và thao tác cache được xem là chi phí hằng số, thời gian là `O(n)`; bộ nhớ là `O(n)` cho cache và `O(n)` độ sâu lời gọi. Với `n` rất lớn, số nguyên Fibonacci có nhiều chữ số nên chi phí phép cộng cũng tăng, cần phân tích chi phí bit nếu muốn chính xác hơn.

Memoization **không chữa được** đệ quy thiếu trường hợp cơ sở, thiếu tiến triển hoặc có chu trình phụ thuộc chưa xử lý. Cache chỉ giúp tránh **giải lại các bài toán con đã hoàn tất**.

### 7.3. Khi các bài toán con độc lập

Thuật toán **sắp xếp trộn (merge sort)** chia dãy thành hai nửa, sắp xếp đệ quy từng nửa rồi trộn hai nửa đã sắp xếp. Với cách triển khai thông thường:

\[
T(n)=2T(n/2)+\Theta(n),\qquad T(1)=\Theta(1),
\]

nên `T(n)=\Theta(n\log n)`. Khác với Fibonacci ngây thơ, hai nửa dữ liệu không bị giải lặp theo cùng trạng thái; công việc đáng kể nằm ở bước **trộn**. Bộ nhớ phụ thường là `O(n)` cho dữ liệu trộn, còn ngăn xếp lời gọi là `O(\log n)` với cách chia cân đối.

Từ đây hình thành sự phân biệt:

- **Chia để trị:** tách bài toán thành các phần nhỏ, giải rồi ghép; các phần thường độc lập hoặc ít trùng lặp.
- **Quy hoạch động:** khi những bài toán con **trùng lặp** và có cấu trúc kết hợp thích hợp, lưu kết quả để không giải lại. Memoization là cách tiếp cận từ trên xuống; điền bảng từ dưới lên là cách tiếp cận khác.

Đệ quy là **phương pháp mô tả và tổ chức lời giải**; chia để trị và quy hoạch động là các chiến lược thiết kế thuật toán có thể dùng đệ quy hoặc triển khai bằng lặp.

## 8. Phân tích chi phí của thuật toán đệ quy

Muốn đánh giá một lời giải đệ quy, đừng chỉ nhìn số dòng mã. Hãy xác định:

1. **Bao nhiêu lời gọi con** được tạo ở mỗi bước?
2. **Quy mô từng bài toán con** so với bài toán hiện tại?
3. **Công việc ngoài lời gọi con** tốn bao nhiêu?
4. **Độ sâu đường gọi lớn nhất** là bao nhiêu và có tạo cấu trúc dữ liệu phụ không?

Những câu hỏi đó dẫn đến một **hệ thức truy hồi chi phí** (recurrence), khác với công thức truy hồi tính giá trị của hàm. Ví dụ, `S(n)=n+S(n-1)` mô tả giá trị của phép tính tổng `1+\dots+n`, còn `T(n)=T(n-1)+\Theta(1)` mô tả số bước tính theo quy mô đầu vào.

| Thuật toán | Truy hồi thời gian điển hình | Thời gian | Bộ nhớ ngăn xếp |
| --- | --- | --- | --- |
| Tính tổng `n` phần tử bằng đệ quy | `T(n)=T(n-1)+\Theta(1)` | `\Theta(n)` | `O(n)` |
| Tìm nhị phân | `T(n)=T(\lfloor n/2\rfloor)+\Theta(1)` | `\Theta(\log n)` | `O(\log n)` |
| Sắp xếp trộn | `T(n)=2T(n/2)+\Theta(n)` | `\Theta(n\log n)` | `O(\log n)` |
| Fibonacci trực tiếp | `T(n)=T(n-1)+T(n-2)+\Theta(1)` | Tăng theo cấp số mũ | `O(n)` |
| Fibonacci có memoization | Mỗi trạng thái được giải một lần | `O(n)` trong mô hình phép toán hằng số | `O(n)`, cộng thêm cache `O(n)` |
| Duyệt cây hữu hạn | Mỗi nút duyệt một lần | `O(V)` | `O(h)` |
| Duyệt đồ thị có trạng thái | Mỗi đỉnh/cạnh xét một lần | `O(V+E)` | `O(V)` |

Các công thức giả định thao tác cơ bản có chi phí hằng số và điều kiện dữ liệu tương ứng được thỏa mãn. Chẳng hạn, nếu mỗi lời gọi `solve(values[1:])` lại **sao chép** một lát cắt danh sách Python, bài toán tính tổng dễ phát sinh chi phí `\Theta(n^2)` thay vì `\Theta(n)`. Nếu một lời gọi đệ quy truy cập dữ liệu từ đĩa hoặc qua mạng, phải tính thêm các chi phí I/O và độ trễ.

### 8.1. Đệ quy, bộ nhớ và hệ thống

Mỗi khung lời gọi tiêu tốn tài nguyên của runtime, vốn chạy trên CPU và bộ nhớ thật do hệ điều hành quản lý. Với các hệ thống có dữ liệu sâu như cây thư mục lớn, tài liệu JSON lồng nhau hoặc chuỗi phụ thuộc dài, có thể cần giới hạn độ sâu, kiểm tra chu trình và chuyển sang duyệt lặp bằng stack tường minh.

Ví dụ, một dịch vụ duyệt quan hệ tiên quyết từ cơ sở dữ liệu cần tránh tạo một truy vấn SQL cho **mỗi** lời gọi đệ quy nếu điều đó gây hàng loạt lượt đi về mạng. Có thể cân nhắc nạp dữ liệu phù hợp theo lô, dùng truy vấn đệ quy của cơ sở dữ liệu khi được hỗ trợ, hoặc tái cấu trúc giải pháp. Thuật toán đúng trong RAM không tự động trở thành dịch vụ nhanh trên mạng.

## 9. Những lỗi đệ quy thường gặp và cách sửa

| Lỗi | Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- | --- |
| Thiếu trường hợp cơ sở | Hàm gọi tiếp cho đến khi tràn ngăn xếp | Không có điểm dừng trực tiếp | Định nghĩa đầy đủ các trường hợp đơn giản nhất. |
| Có cơ sở nhưng không tiến triển | Gọi mãi với cùng trạng thái hoặc đi xa khỏi cơ sở | Độ đo không giảm | Chọn độ đo giảm nghiêm ngặt và kiểm tra mọi nhánh. |
| Bỏ sót đầu vào biên | Sai với 0, dãy rỗng, một nút | Đặc tả miền đầu vào chưa rõ | Viết tiền/hậu điều kiện, kiểm thử trường hợp nhỏ. |
| Sai ở bước kết hợp | Trường hợp cơ sở đúng nhưng kết quả lớn sai | Ghép kết quả con không đúng | Chứng minh bước quy nạp, trace bằng tay. |
| Lặp lại bài toán con | Chạy rất chậm khi `n` tăng | Cây lời gọi có nhánh trùng | Memoization hoặc quy hoạch động nếu phù hợp. |
| Duyệt đồ thị có chu trình như cây | Vòng gọi lặp lại các nút | Không theo dõi trạng thái duyệt | Dùng trạng thái chưa thăm/đang thăm/đã xong. |
| Vượt giới hạn stack | Lỗi tại dữ liệu rất sâu | Đường gọi dài hơn mức runtime hỗ trợ | Vòng lặp, stack tường minh, giới hạn chiều sâu. |
| Sao chép dữ liệu ở mỗi lời gọi | Tăng thời gian và bộ nhớ ngoài dự đoán | Tạo dãy con mới liên tục | Dùng chỉ số hoặc khoảng nhìn vào dữ liệu gốc. |
| Bỏ qua tác dụng phụ | Thao tác cập nhật/lưu dữ liệu nhiều lần | Nhánh đệ quy chạy lại thao tác có trạng thái | Tách phần tính toán thuần túy, thiết kế thao tác có thể lặp an toàn. |

Không nên sửa lỗi bằng cách chỉ tăng giới hạn độ sâu đệ quy: nếu nguyên nhân là **không tiến triển**, tăng giới hạn chỉ kéo dài thời gian trước khi chương trình thất bại.

### 9.1. Quy trình gỡ lỗi gọn

Với một lời giải khó hiểu, thử đi theo bốn câu hỏi:

**(1) Đầu vào hiện tại là gì?** Ghi rõ trạng thái cần để giải bài toán, ví dụ `(lo,hi)` hay `(node,state)`.

**(2) Lời gọi tiếp theo nhận gì?** So sánh kích thước/độ đo trước và sau.

**(3) Trường hợp cơ sở có thể đạt được không?** Dùng một đầu vào nhỏ nhất để trace.

**(4) Kết quả khi quay lên được ghép thế nào?** Đối chiếu với đặc tả, không chỉ nhìn giá trị trả về của lời gọi cuối.

Ví dụ, nếu hàm tìm nhị phân luôn gọi `search(lo,mid)` mà với `hi-lo=1` vẫn có `mid=lo` và không kiểm tra đúng điều kiện cơ sở, một nhánh có thể lặp lại cùng khoảng. Sử dụng khoảng nửa mở và kiểm tra `lo==hi` như phần 5 giúp bảo đảm mỗi bước thu hẹp thực sự.

## 10. Khi nào nên và không nên chọn đệ quy?

Đệ quy là lựa chọn tự nhiên khi bản thân bài toán mô tả bằng các cấu trúc lồng nhau, ví dụ:

- Duyệt cây thư mục, cây cú pháp, cây giao diện hoặc mục lục phân cấp.
- Chia để trị trong tìm kiếm, sắp xếp và xử lý khoảng.
- Tìm đường, quay lui (*backtracking*) và khám phá không gian trạng thái có giới hạn rõ ràng.
- Tính toán trên quan hệ phụ thuộc, có kiểm soát trạng thái trùng và chu trình.
- Diễn đạt các định nghĩa toán học quy nạp và các bộ xử lý cấu trúc.

Vòng lặp hoặc ngăn xếp tường minh thường đáng cân nhắc hơn khi dữ liệu tạo chuỗi đệ quy rất sâu, mỗi bước chỉ tiến từng đơn vị đơn giản, hoặc môi trường có giới hạn stack nghiêm ngặt. Đối với việc xử lý nhiều dữ liệu ở hệ thống phân tán, cần tính thêm số lượt truy cập cơ sở dữ liệu/mạng, cơ chế timeout, thử lại và trạng thái dùng chung.

Điều quyết định không phải đệ quy có “thanh lịch” hơn hay không; đó là liệu lời giải có **dễ chứng minh đúng, dừng chắc chắn, đủ nhanh và vừa tài nguyên** trong bối cảnh dùng thực tế.

## 11. Tự luyện tập và kiểm tra tư duy

### Bài tập 1 — Xác định ba thành phần

Xét hàm:

~~~python
def digits(n):
    if n < 10:
        return 1
    return 1 + digits(n // 10)
~~~

Giả sử `n` là số nguyên không âm. Hãy chỉ ra bài toán con, trường hợp cơ sở, độ đo tiến triển và kết quả `digits(7305)`.

**Gợi ý đối chiếu:** bài toán con là đếm chữ số của `n//10`; cơ sở `0\le n<10` trả 1; với `n\ge10`, thương nguyên `n//10` nhỏ hơn `n` và số chữ số còn cần xử lý giảm một. Kết quả `digits(7305)=4`. Với số nguyên âm, tiền điều kiện không thỏa; hàm cần xử lý riêng nếu mở rộng yêu cầu.

### Bài tập 2 — Phát hiện lỗi tiến triển

Xem đoạn mã:

~~~python
def sum_bad(a, i):
    if i == len(a):
        return 0
    return a[i] + sum_bad(a, i)
~~~

**Đáp án đối chiếu:** bài toán con vẫn nhận chỉ số `i` cũ, nên khoảng chưa xử lý không nhỏ đi. Thay lời gọi bằng `sum_bad(a, i + 1)` và giữ tiền điều kiện `0\le i\le len(a)`.

### Bài tập 3 — Đếm lá hay đếm toàn bộ nút?

Với cây ở phần 6, hàm `count_nodes` trả 5. Nếu yêu cầu đổi thành **chỉ đếm bài học nằm tại lá**, cần sửa gì?

**Đáp án đối chiếu:** trả 1 tại lá và, với nút có con, chỉ cộng kết quả các con:

~~~python
def count_leaves(node):
    if not node["children"]:
        return 1
    return sum(count_leaves(child) for child in node["children"])


assert count_leaves(catalog) == 3
~~~

Điểm khác nhau nằm ở **đặc tả** và **bước kết hợp**, không nằm ở hình thức gọi đệ quy.

### Bài tập 4 — Chọn độ đo và phân tích chi phí

Một hàm xử lý khoảng `[lo,hi)` chia thành hai khoảng liên tiếp, xử lý đệ quy **cả hai nửa** và ghép kết quả tốn `\Theta(n)` cho khoảng dài `n`. Giả sử nửa nhỏ nhất có một phần tử.

**Đáp án đối chiếu:** độ đo là `hi-lo`; mỗi nửa nhỏ hơn khoảng gốc khi `n>1`, nên có tiến triển. Nếu chia cân đối, thời gian theo truy hồi `T(n)=2T(n/2)+\Theta(n)` và bằng `\Theta(n\log n)`; độ sâu là `O(\log n)`. Mức bộ nhớ bổ sung ngoài stack còn phụ thuộc cách ghép và cách cấp phát các khoảng.

### Bài tập 5 — Phụ thuộc vòng

Một học phần A yêu cầu B, B yêu cầu C, C yêu cầu A. Nếu chỉ dùng hàm `visit(course)` gọi tiếp mọi bài tiên quyết, điều gì xảy ra? Cần thêm trạng thái nào?

**Đáp án đối chiếu:** có thể lặp `A→B→C→A` vô hạn cho đến khi chạm giới hạn stack. Đánh dấu **đang thăm** để phát hiện cạnh quay vào đường đệ quy hiện tại, **đã xong** để tránh giải lại, và báo lỗi khi gặp nút đang thăm.

## 12. Khung tư duy có thể tái sử dụng

Trước khi viết đệ quy, hãy hoàn thiện bản mô tả ngắn:

~~~text
Đặc tả:
  Đầu vào hợp lệ là gì?
  Đầu ra cần thỏa tính chất nào?

Phân rã:
  Bài toán con giữ lại phần nào của bài toán ban đầu?
  Giải một hay nhiều bài toán con?

Cơ sở:
  Khi nào không cần gọi tiếp?
  Có bao nhiêu trường hợp cơ sở?

Tiến triển:
  Độ đo nào luôn giảm ở mọi nhánh?
  Có thể xảy ra chu trình hoặc lặp trạng thái không?

Kết hợp:
  Làm sao từ đáp án con tạo ra đáp án cha?

Kiểm chứng:
  Cơ sở đúng? Bước quy nạp đúng? Chắc chắn dừng?
  Đã thử dãy rỗng, một phần tử, dữ liệu biên chưa?

Chi phí:
  Tổng số lời gọi? Độ sâu stack?
  Có tính lại cùng trạng thái, sao chép dữ liệu, I/O nhiều lần không?
~~~

Tư duy đệ quy cho thấy mối liên hệ trực tiếp giữa **logic và chứng minh** (tại sao lời giải đúng), **thuật toán và cấu trúc dữ liệu** (cách chia và xử lý bài toán con), **ngôn ngữ lập trình** (hàm, tham số, giá trị trả về), và **hệ thống máy tính** (call stack, tài nguyên bộ nhớ, dữ liệu và mạng). Khi kiểm soát được ba yếu tố **bài toán con, trường hợp cơ sở và tiến triển**, ta có thể chuyển từ việc viết lời gọi đệ quy theo trực giác sang thiết kế thuật toán có lý do rõ ràng và kiểm chứng được.
