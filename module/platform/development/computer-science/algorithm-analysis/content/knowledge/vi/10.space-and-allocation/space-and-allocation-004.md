# Ngăn xếp lời gọi và độ sâu đệ quy cực đại

Khi một hàm gọi chính nó, mỗi lời gọi chưa hoàn tất phải giữ lại thông tin để chương trình có thể tiếp tục sau khi lời gọi con trả về. Thông tin đó thường được lưu trong **ngăn xếp lời gọi** (call stack). Vì vậy, một thuật toán đệ quy có thể dùng bộ nhớ phụ ngay cả khi mỗi lời gọi chỉ thực hiện vài phép toán.

Đại lượng quan trọng để phân tích bộ nhớ ngăn xếp là **độ sâu đệ quy cực đại**: số lời gọi đang hoạt động đồng thời lớn nhất trong một lần chạy. Đại lượng này khác với tổng số lời gọi mà thuật toán tạo ra. Một thuật toán có thể gọi hàm hàng triệu lần theo thứ tự tuần tự nhưng chỉ giữ một số nhỏ lời gọi trên ngăn xếp tại cùng một thời điểm; ngược lại, một chuỗi lời gọi lồng nhau dài có thể làm ngăn xếp tăng tuyến tính.

Bài học thuộc môn **Computer Science Algorithm Analysis**, tập trung phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán theo quy mô đầu vào. Ta sẽ tìm hiểu cách hoạt động của call stack, cách tính độ sâu từ quan hệ đệ quy, phân biệt độ sâu với số nút trong cây đệ quy, và áp dụng vào tìm kiếm nhị phân, merge sort, Fibonacci, quicksort và DFS.

Sau bài học, bạn có thể:

- Giải thích thông tin được lưu trong một khung ngăn xếp của lời gọi hàm.
- Xác định độ sâu đệ quy cực đại từ đường đi lồng nhau dài nhất.
- Thiết lập và giải quan hệ truy hồi cho độ sâu đệ quy.
- Phân biệt số lời gọi, độ sâu đệ quy và tổng bộ nhớ phụ.
- Phân tích bộ nhớ ngăn xếp của thuật toán đệ quy trên dữ liệu có cấu trúc khác nhau.
- Nhận biết ảnh hưởng của tối ưu hóa lời gọi đuôi, bản sao tham số và biến cục bộ kích thước lớn.
- Đánh giá nguy cơ tràn ngăn xếp và lựa chọn cách triển khai phù hợp.

## 1. Ngăn xếp lời gọi lưu thông tin gì?

Khi chương trình gọi một hàm, hệ thống thực thi cần nhớ nơi quay lại sau khi hàm kết thúc và trạng thái riêng của lần gọi đó. Thông tin thường được tổ chức thành một **khung ngăn xếp** (stack frame hoặc activation record).

Một khung có thể chứa:

- Địa chỉ lệnh cần tiếp tục sau khi hàm trả về.
- Tham số và biến cục bộ của lần gọi.
- Một số thanh ghi hoặc trạng thái cần khôi phục.
- Thông tin quản lý ngoại lệ, đối tượng cục bộ hoặc dữ liệu tạm tùy môi trường thực thi.

Cấu trúc cụ thể phụ thuộc ngôn ngữ, trình biên dịch, kiến trúc và quy ước gọi hàm. Trong mô hình phân tích thuật toán, ta thường xem mỗi lời gọi có một khung với kích thước cố định nếu số lượng và kích thước dữ liệu cục bộ không phụ thuộc đầu vào.

### Ví dụ: lời gọi lồng nhau

~~~text
function A():
    B()

function B():
    C()

function C():
    return

A()
~~~

Khi A gọi B, khung của A vẫn phải tồn tại để A có thể tiếp tục sau khi B trả về. Khi B gọi C, cả A và B vẫn đang hoạt động. Tại thời điểm C đang chạy, ngăn xếp có ba khung:

~~~text
Top
+------------------+
| Khung của C      |
+------------------+
| Khung của B      |
+------------------+
| Khung của A      |
+------------------+
Bottom
~~~

Khi C trả về, khung C được loại bỏ; sau đó B tiếp tục. Khi B trả về, khung B được loại bỏ; cuối cùng A tiếp tục và kết thúc.

Trong một chương trình đệ quy, cùng một hàm có thể xuất hiện nhiều lần trên ngăn xếp, nhưng mỗi khung thuộc một lần gọi riêng và có trạng thái riêng.

## 2. Độ sâu đệ quy cực đại là gì?

Một lời gọi hàm được gọi là **đang hoạt động** nếu nó đã bắt đầu nhưng chưa trả về. Độ sâu tại một thời điểm là số khung lời gọi đang hoạt động trên đường gọi hiện tại, tính cả lời gọi ban đầu.

Độ sâu đệ quy cực đại là giá trị lớn nhất của độ sâu trong suốt một lần chạy:

\[
D(x)=\max_{\text{thời điểm }t}
\{\text{số lời gọi đang hoạt động tại }t\}.
\]

Nếu xét mọi đầu vào hợp lệ có kích thước \(n\), độ sâu trường hợp xấu nhất là:

\[
D_{\mathrm{worst}}(n)
=
\max_{|x|=n}D(x).
\]

Nếu đầu vào được lấy theo một phân phối hoặc thuật toán có lựa chọn ngẫu nhiên, ta cũng có thể phân tích độ sâu trung bình hoặc độ sâu kỳ vọng. Phải nêu rõ nguồn xác suất và loại bảo đảm đang xét.

### Độ sâu không phải tổng số lời gọi

Xét hàm đệ quy tuyến tính:

~~~text
function countdown(n):
    if n == 0:
        return
    countdown(n - 1)
~~~

Với đầu vào \(n\), hàm tạo các lời gọi:

\[
countdown(n), countdown(n-1),\ldots,countdown(0).
\]

Có \(n+1\) lời gọi tổng cộng. Tại thời điểm lời gọi cơ sở đang chạy, cả \(n+1\) lời gọi vẫn chưa trả về. Vì vậy:

\[
D(n)=n+1=\Theta(n).
\]

Bây giờ xét một vòng lặp gọi hàm con nhiều lần theo thứ tự:

~~~text
function repeat(n):
    for i = 1 to n:
        helper()
~~~

Nếu helper không gọi đệ quy và trả về trước lần gọi tiếp theo, tổng số lời gọi helper là \(n\), nhưng độ sâu ngăn xếp không tăng theo \(n\). Chỉ có repeat và một lời gọi helper hoạt động đồng thời. Độ sâu là \(\Theta(1)\).

Sự khác biệt này rất quan trọng: **tổng số lời gọi đo lượng công việc; độ sâu cực đại đo số khung phải giữ đồng thời**.

## 3. Quan hệ truy hồi cho độ sâu đệ quy

Ta có thể thiết lập một quan hệ truy hồi riêng cho độ sâu. Gọi \(D(n)\) là độ sâu cực đại của thuật toán trên đầu vào kích thước \(n\).

- Nếu \(n\) thuộc trường hợp cơ sở, một lời gọi đang hoạt động, nên \(D(n)=1\) theo quy ước tính cả khung hiện tại.
- Nếu lời gọi hiện tại gọi đệ quy các bài toán con theo cách tuần tự, độ sâu cực đại là một cộng với độ sâu lớn nhất trong các lời gọi con:

\[
\boxed{
D(n)=1+\max_i D(n_i)
}
\]

trong đó \(n_i\) là kích thước các bài toán con có thể được gọi.

Công thức này mô tả lời gọi lồng nhau sâu nhất. Nó không cộng độ sâu của các lời gọi con chạy lần lượt, vì một lời gọi con đã trả về trước khi lời gọi kế tiếp bắt đầu.

### Ví dụ 1: Giảm kích thước đi một

Nếu mỗi lời gọi xử lý bài toán kích thước \(n-1\):

\[
D(n)=1+D(n-1),
\qquad D(0)=1.
\]

Khai triển:

\[
D(n)=n+1.
\]

Do đó:

\[
D(n)=\Theta(n).
\]

### Ví dụ 2: Chia kích thước cho hai

Nếu mỗi lời gọi chỉ đi sâu vào một bài toán con có kích thước xấp xỉ \(n/2\):

\[
D(n)=1+D(\lceil n/2\rceil),
\qquad D(1)=1.
\]

Sau \(k\) mức, kích thước không vượt quá khoảng \(n/2^k\). Để đạt trường hợp cơ sở, cần:

\[
\frac{n}{2^k}\leq 1
\quad\Longrightarrow\quad
k\geq\log_2 n.
\]

Vì vậy:

\[
D(n)=\Theta(\log n).
\]

### Ví dụ 3: Chia cho một hằng số lớn hơn một

Nếu mỗi lời gọi giảm kích thước theo:

\[
n_{k+1}\leq \frac{n_k}{b}
\]

với \(b>1\) cố định, độ sâu vẫn là:

\[
D(n)=\Theta(\log_b n)=\Theta(\log n).
\]

Cơ số logarit cố định chỉ ảnh hưởng hệ số, không ảnh hưởng bậc tiệm cận.

## 4. Lời gọi đệ quy tuần tự và cây đệ quy nhiều nhánh

Một hàm có thể gọi nhiều lời gọi con. Tuy nhiên, số nhánh của cây đệ quy không trực tiếp bằng số khung đồng thời.

### Ví dụ: Fibonacci đệ quy ngây thơ

~~~text
function fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)
~~~

Cây lời gọi có hai nhánh tại mỗi nút không phải trường hợp cơ sở. Tổng số lời gọi tăng theo hàm mũ, có cận \(\Theta(\varphi^n)\) cho một cách đếm chuẩn, với \(\varphi=(1+\sqrt5)/2\).

Nhưng hai lời gọi con trong biểu thức cộng được thực hiện tuần tự trong mô hình thực thi thông thường:

1. Chương trình gọi fib(n - 1).
2. Lời gọi này hoàn tất và trả kết quả.
3. Sau đó chương trình mới gọi fib(n - 2).
4. Hai kết quả được cộng lại.

Khi fib(n - 1) đang chạy, lời gọi fib(n) vẫn nằm trên ngăn xếp. Nhánh fib(n - 2) chưa bắt đầu. Độ sâu cực đại thỏa:

\[
D(n)=1+\max(D(n-1),D(n-2)).
\]

Với \(D(0)=D(1)=1\), ta có:

\[
D(n)=\Theta(n).
\]

Như vậy, Fibonacci đệ quy ngây thơ có số lời gọi tăng theo hàm mũ nhưng bộ nhớ ngăn xếp chỉ tăng tuyến tính.

### Sơ đồ một phần cây lời gọi

~~~text
                 fib(n)
                /      \
          fib(n-1)     fib(n-2)
           /    \
      fib(n-2) fib(n-3)
         ...
~~~

Các nhánh biểu diễn tổng số lời gọi cần thực hiện. Trong thực thi tuần tự, tại một thời điểm chỉ có một đường đi từ gốc đến một nút đang chạy; các lời gọi ở nhánh chưa được xử lý chưa chiếm khung ngăn xếp.

### Khi nào các nhánh có thể cùng chiếm bộ nhớ?

Nếu thuật toán chạy các lời gọi con đồng thời bằng luồng, tác vụ song song hoặc coroutine chưa hoàn tất, nhiều nhánh có thể cùng tồn tại. Khi đó, bộ nhớ của các tác vụ có thể phụ thuộc vào số nhánh đang hoạt động và cách runtime lưu trạng thái. Phân tích call stack tuần tự không đủ để mô tả toàn bộ bộ nhớ của mô hình song song.

## 5. Bộ nhớ ngăn xếp từ độ sâu và kích thước khung

Gọi \(s_k\) là kích thước khung của lời gọi ở mức \(k\) trên đường gọi sâu nhất. Bộ nhớ ngăn xếp tại thời điểm cực đại xấp xỉ:

\[
S_{\mathrm{stack}}
=
\sum_{k=0}^{D(n)-1}s_k.
\]

Nếu mỗi khung có kích thước \(\Theta(1)\), ta được:

\[
\boxed{
S_{\mathrm{stack}}(n)=\Theta(D(n)).
}
\]

Đây là giả thiết phổ biến trong phân tích thuật toán đệ quy: mỗi lời gọi giữ số lượng hằng số các biến kích thước cố định và truyền tham chiếu đến dữ liệu đầu vào.

Nếu khung có kích thước phụ thuộc kích thước bài toán con, phải tính tổng theo từng mức. Không thể chỉ nhân độ sâu với một hằng số.

### Ví dụ: khung chứa một mảng cục bộ

Giả sử lời gọi ở kích thước \(n\) cấp phát một mảng cục bộ có \(n\) phần tử, rồi gọi đệ quy với kích thước \(n-1\):

~~~text
function solve(n):
    if n == 0:
        return
    local = array_of_size(n)
    solve(n - 1)
~~~

Nếu mảng cục bộ được giữ sống cho đến khi lời gọi con trả về, các mảng của nhiều khung cùng tồn tại. Tổng bộ nhớ là:

\[
S(n)=n+(n-1)+\cdots+1.
\]

Do đó:

\[
S(n)=\Theta(n^2).
\]

Trong khi đó, nếu mỗi khung chỉ giữ một số biến vô hướng cố định, cùng độ sâu \(n\) chỉ cần \(\Theta(n)\) bộ nhớ ngăn xếp.

### Truyền bản sao hay truyền tham chiếu

Nếu tham số là một mảng lớn:

- Truyền tham chiếu thường chỉ lưu một địa chỉ hoặc tham chiếu trong khung.
- Sao chép toàn bộ mảng ở mỗi lời gọi có thể làm kích thước khung hoặc bộ nhớ tạm tăng theo kích thước mảng.
- Một số ngôn ngữ có ngữ nghĩa truyền giá trị nhưng trình biên dịch có thể tối ưu bản sao; cần dựa vào mô hình ngôn ngữ và cách cài đặt khi phân tích chi tiết.

Vì vậy, khi báo cáo bộ nhớ đệ quy, hãy nói rõ đang giả định dữ liệu được truyền bằng tham chiếu hay được sao chép.

## 6. Phân tích độ sâu của các thuật toán quen thuộc

### 6.1. Tìm kiếm nhị phân đệ quy

~~~text
function binary_search(A, left, right, target):
    if left > right:
        return NOT_FOUND

    mid = floor((left + right) / 2)

    if A[mid] == target:
        return mid
    if target < A[mid]:
        return binary_search(A, left, mid - 1, target)
    return binary_search(A, mid + 1, right, target)
~~~

Mỗi lời gọi giảm khoảng tìm kiếm còn nhiều nhất một nửa. Độ sâu thỏa:

\[
D(n)=1+D(\lceil n/2\rceil)
\]

cho đến khi khoảng rỗng hoặc còn một phần tử. Vì vậy:

\[
D(n)=\Theta(\log n).
\]

Nếu mỗi khung có kích thước hằng số, bộ nhớ ngăn xếp là \(\Theta(\log n)\). Nếu cài đặt bằng vòng lặp, có thể chỉ cần \(\Theta(1)\) bộ nhớ phụ cho các chỉ số.

### 6.2. Merge sort

~~~text
function merge_sort(A):
    if size(A) <= 1:
        return A

    split A into left and right
    sorted_left = merge_sort(left)
    sorted_right = merge_sort(right)
    return merge(sorted_left, sorted_right)
~~~

Mỗi lời gọi chia bài toán thành hai nửa và gọi đệ quy tuần tự: lời gọi bên trái trả về trước khi lời gọi bên phải bắt đầu. Độ sâu là:

\[
D(n)=1+D(\lceil n/2\rceil)=\Theta(\log n).
\]

Bộ nhớ ngăn xếp là \(\Theta(\log n)\) nếu mỗi khung có kích thước hằng số. Tuy nhiên, merge sort thường cần thêm mảng tạm để trộn, có thể chiếm \(\Theta(n)\) bộ nhớ. Vì vậy, tổng bộ nhớ phụ thường bị chi phối bởi mảng tạm:

\[
S_{\mathrm{aux}}(n)=\Theta(n),
\]

trong khi riêng call stack là \(\Theta(\log n)\).

Không được báo bộ nhớ merge sort chỉ là \(\Theta(\log n)\) nếu bỏ qua mảng tạm.

### 6.3. Quicksort

Quicksort phân hoạch mảng quanh chốt rồi gọi đệ quy trên các phần nhỏ hơn. Độ sâu phụ thuộc độ cân bằng của phân hoạch.

- Nếu phân hoạch cân bằng, độ sâu là \(\Theta(\log n)\).
- Nếu mỗi lần một phía chỉ có \(n-1\) phần tử và phía còn lại rỗng, độ sâu là \(\Theta(n)\).
- Với chốt ngẫu nhiên, độ sâu kỳ vọng thường là \(O(\log n)\), nhưng độ sâu trường hợp xấu nhất vẫn là \(O(n)\).

Vì thế, bộ nhớ ngăn xếp của quicksort phụ thuộc cách chọn chốt và cấu trúc đầu vào. Một cách triển khai có thể luôn đệ quy vào phân đoạn nhỏ hơn và xử lý phân đoạn lớn hơn bằng vòng lặp để giới hạn độ sâu ngăn xếp ở \(O(\log n)\), trong khi vẫn phải phân tích thời gian riêng.

### 6.4. DFS đệ quy trên đồ thị

~~~text
function DFS(u):
    mark u as visited
    for each neighbor v of u:
        if v is not visited:
            DFS(v)
~~~

Nếu đánh dấu đỉnh trước khi gọi đệ quy, một đỉnh không được gọi lại trên cùng quá trình duyệt. Đường đi đệ quy không thể chứa quá \(V\) đỉnh, với \(V\) là số đỉnh của đồ thị.

Do đó, độ sâu cực đại là:

\[
D(V)=O(V).
\]

Cận này có thể đạt được trên một đồ thị là đường đi dài \(V\), nên trường hợp xấu nhất là:

\[
D(V)=\Theta(V).
\]

Nếu mỗi khung DFS có kích thước hằng số, call stack là \(\Theta(V)\) trong trường hợp xấu nhất. Với đồ thị rất lớn, DFS đệ quy có thể gây tràn ngăn xếp dù tổng thời gian duyệt vẫn là \(O(V+E)\).

## 7. Độ sâu của đệ quy tuyến tính, chia để trị và nhiều nhánh

Có thể phân loại độ sâu theo mức giảm kích thước của bài toán con sâu nhất.

| Kích thước bài toán con sâu nhất | Quan hệ độ sâu điển hình | Độ sâu |
|---|---|---|
| \(n-1\) | \(D(n)=1+D(n-1)\) | \(\Theta(n)\) |
| \(n-c\), \(c>0\) cố định | Mỗi lượt giảm một lượng cố định | \(\Theta(n)\) |
| \(n/b\), \(b>1\) cố định | \(D(n)=1+D(n/b)\) | \(\Theta(\log n)\) |
| \(\sqrt n\) | \(D(n)=1+D(\sqrt n)\) | \(\Theta(\log\log n)\) |
| Kích thước giảm theo tháp lũy thừa | Lặp logarit nhiều lần | Có thể là \(\Theta(\log^* n)\) |

Bảng mô tả đường gọi sâu nhất. Với thuật toán có nhiều bài toán con, số lời gọi tổng cộng có thể lớn hơn rất nhiều so với độ sâu.

### Ví dụ: đệ quy hai nhánh với cùng kích thước giảm một nửa

Xét:

\[
T(n)=2T(n/2)+\Theta(1).
\]

Nếu hai lời gọi con được thực hiện tuần tự, độ sâu là:

\[
D(n)=1+D(n/2)=\Theta(\log n),
\]

không phải \(\Theta(n)\) và cũng không phải số nút của cây đệ quy.

Nếu hai lời gọi được chạy đồng thời, cần mô hình hóa số tác vụ hoạt động và bộ nhớ của runtime. Khi đó, bộ nhớ có thể khác trường hợp tuần tự.

## 8. Tối ưu hóa lời gọi đuôi

Một lời gọi đệ quy là **lời gọi đuôi** (tail call) nếu nó là thao tác cuối cùng của hàm: sau khi lời gọi con trả về, hàm hiện tại không còn công việc nào cần thực hiện ngoài việc trả kết quả đó.

Ví dụ:

~~~text
function sum_tail(n, acc):
    if n == 0:
        return acc
    return sum_tail(n - 1, acc + n)
~~~

Lời gọi đệ quy là thao tác cuối cùng. Một số trình biên dịch hoặc runtime có thể thực hiện **tail-call optimization** (TCO), tái sử dụng khung hiện tại thay vì tạo khung mới. Nếu tối ưu hóa được áp dụng, bộ nhớ ngăn xếp có thể là \(\Theta(1)\) dù số lần gọi logic là \(\Theta(n)\).

Ngược lại:

~~~text
function sum_non_tail(n):
    if n == 0:
        return 0
    return n + sum_non_tail(n - 1)
~~~

Sau khi lời gọi con trả về, hàm hiện tại còn phải cộng \(n\). Đây không phải lời gọi đuôi theo cấu trúc trên, nên mỗi lời gọi thường phải giữ khung để chờ kết quả.

### Không mặc định runtime có TCO

TCO phụ thuộc ngôn ngữ, trình biên dịch, chế độ biên dịch và dạng lời gọi. Một số ngôn ngữ bảo đảm tối ưu lời gọi đuôi trong những điều kiện nhất định; một số môi trường không bảo đảm hoặc chỉ tối ưu một số trường hợp.

Khi phân tích theo mã nguồn, hãy nêu rõ giả thiết:

- Nếu không giả định TCO, đếm các khung lời gọi lồng nhau.
- Nếu môi trường bảo đảm TCO và lời gọi thỏa điều kiện, có thể tính bộ nhớ ngăn xếp theo mô hình đã tối ưu.
- Nếu cần bảo đảm bộ nhớ ổn định giữa các môi trường, có thể chuyển đệ quy đuôi thành vòng lặp tường minh.

## 9. Đệ quy và bộ nhớ phụ tổng thể

Bộ nhớ của một thuật toán thường gồm nhiều phần:

\[
S_{\mathrm{total}}
=
S_{\mathrm{input}}
+
S_{\mathrm{output}}
+
S_{\mathrm{stack}}
+
S_{\mathrm{aux}}.
\]

Tùy quy ước, phân tích “bộ nhớ phụ” có thể không tính đầu vào hoặc đầu ra. Cần nêu rõ cách tính.

Ví dụ:

| Thuật toán | Độ sâu đệ quy | Bộ nhớ ngăn xếp | Bộ nhớ phụ khác |
|---|---:|---:|---:|
| Tìm kiếm nhị phân đệ quy | \(\Theta(\log n)\) | \(\Theta(\log n)\) | \(\Theta(1)\) nếu không sao chép mảng |
| Merge sort | \(\Theta(\log n)\) | \(\Theta(\log n)\) | Thường \(\Theta(n)\) cho mảng trộn |
| Fibonacci đệ quy ngây thơ | \(\Theta(n)\) | \(\Theta(n)\) | \(\Theta(1)\) ngoài ngăn xếp nếu chỉ giữ vài biến |
| DFS đệ quy | Tối đa \(\Theta(V)\) | Tối đa \(\Theta(V)\) | Mảng visited \(\Theta(V)\), danh sách kề tùy cách tính |
| Đếm lùi đệ quy | \(\Theta(n)\) | \(\Theta(n)\) nếu không TCO | \(\Theta(1)\) ngoài ngăn xếp |

Bảng giả định mỗi khung có kích thước hằng số và dữ liệu lớn được truyền tham chiếu. Nếu mỗi lời gọi tạo bản sao dữ liệu hoặc mảng cục bộ, bộ nhớ có thể tăng thêm.

### Bộ nhớ ngăn xếp và bộ nhớ heap

Ngăn xếp lời gọi thường được quản lý tự động theo vòng đời hàm. Bộ nhớ heap thường được dùng cho đối tượng hoặc vùng dữ liệu có vòng đời không gắn trực tiếp với một lời gọi hàm.

Một thuật toán đệ quy có thể dùng:

- Ngăn xếp cho trạng thái lời gọi đang hoạt động.
- Heap cho các mảng, nút cây hoặc đối tượng được cấp phát động.
- Bộ nhớ tĩnh hoặc toàn cục cho dữ liệu dùng chung.

Không nên đồng nhất “đệ quy dùng stack” với “toàn bộ bộ nhớ của thuật toán nằm trên stack”.

## 10. Ngăn xếp đệ quy có thể tràn như thế nào?

Mỗi môi trường chạy có giới hạn bộ nhớ ngăn xếp. Nếu số khung lồng nhau vượt giới hạn, chương trình có thể gặp lỗi stack overflow hoặc lỗi tương đương.

Nguy cơ tăng khi:

- Độ sâu đệ quy lớn, chẳng hạn \(\Theta(n)\) với \(n\) rất lớn.
- Mỗi khung chứa nhiều biến cục bộ hoặc dữ liệu kích thước lớn.
- Hàm gọi đệ quy mà không có điều kiện cơ sở đúng.
- Dữ liệu có cấu trúc lệch, làm đường gọi sâu hơn dự kiến.
- Đệ quy được lồng trong nhiều lớp hàm khác.

Ví dụ, DFS đệ quy trên một đồ thị dạng đường đi có thể tạo chuỗi gọi sâu gần \(V\). Với đồ thị có hàng triệu đỉnh, cách triển khai đệ quy có thể vượt giới hạn stack của môi trường dù thuật toán có độ phức tạp thời gian tuyến tính theo kích thước đồ thị.

### Chuyển đệ quy thành ngăn xếp tường minh

Có thể dùng cấu trúc stack do chương trình quản lý:

~~~text
stack = [start]
while stack is not empty:
    u = stack.pop()
    if not visited[u]:
        visited[u] = true
        for each unvisited neighbor v of u:
            stack.push(v)
~~~

Cách này biến lời gọi ngầm của runtime thành cấu trúc dữ liệu tường minh. Nó không tự động giảm bộ nhớ tiệm cận: nếu thuật toán cần lưu \(O(V)\) đỉnh, stack tường minh vẫn có thể chiếm \(O(V)\). Tuy nhiên, bộ nhớ thường được cấp phát trên heap và có thể được quản lý hoặc giới hạn linh hoạt hơn.

## 11. Quy trình phân tích độ sâu và bộ nhớ đệ quy

Khi phân tích một hàm đệ quy, hãy thực hiện theo thứ tự:

1. **Xác định trường hợp cơ sở:** điều kiện nào ngăn lời gọi tiếp tục?
2. **Xác định các lời gọi con:** lời gọi con có kích thước nào và được thực hiện tuần tự hay đồng thời?
3. **Theo dõi đường gọi sâu nhất:** tìm chuỗi lời gọi lồng nhau dài nhất có thể xảy ra.
4. **Lập truy hồi độ sâu:** thường có dạng \(D(n)=1+\max_iD(n_i)\).
5. **Giải truy hồi:** xác định số mức cho đến trường hợp cơ sở.
6. **Ước lượng kích thước mỗi khung:** tham số, biến cục bộ, bản sao dữ liệu và trạng thái cần giữ.
7. **Cộng bộ nhớ trên đường gọi:** tính tổng kích thước các khung đồng thời.
8. **Cộng bộ nhớ phụ khác:** mảng tạm, bảng băm, visited, heap hoặc cấu trúc dữ liệu khác.
9. **Kiểm tra tối ưu hóa:** TCO, inline, giới hạn stack và hành vi của runtime.
10. **Báo cáo trường hợp:** tốt nhất, xấu nhất, trung bình hoặc kỳ vọng nếu độ sâu phụ thuộc đầu vào hay lựa chọn ngẫu nhiên.

### Mẫu báo cáo

“Với đầu vào kích thước \(n\), mỗi lời gọi tạo tối đa một lời gọi con có kích thước \(n/2\), và mỗi khung giữ lượng dữ liệu hằng số. Độ sâu cực đại thỏa \(D(n)=1+D(\lceil n/2\rceil)=\Theta(\log n)\). Vì vậy, bộ nhớ ngăn xếp là \(\Theta(\log n)\). Kết luận giả định lời gọi không được chạy song song và không có tối ưu hóa làm thay đổi cách sử dụng stack.”

Nếu mỗi khung có kích thước \(s(n_k)\), hãy báo cáo:

\[
S_{\mathrm{stack}}(n)
=
\sum_{k=0}^{D(n)-1}s(n_k)
\]

thay vì mặc định bằng \(D(n)\).

## 12. Những lỗi thường gặp

**Đồng nhất số lời gọi với độ sâu.** Fibonacci đệ quy có số lời gọi tăng theo hàm mũ nhưng độ sâu tuần tự chỉ tuyến tính. Hãy xét đường gọi lồng nhau sâu nhất.

**Cộng độ sâu của các lời gọi con tuần tự.** Khi lời gọi con thứ nhất đã trả về, khung của nó được giải phóng trước khi lời gọi con thứ hai bắt đầu. Độ sâu lấy giá trị lớn nhất của các nhánh, không cộng tất cả nhánh.

**Cho rằng mỗi lời gọi luôn tốn đúng một lượng bộ nhớ cố định.** Khung có thể chứa mảng cục bộ, bản sao tham số hoặc đối tượng tạm. Cần tính kích thước từng khung.

**Bỏ qua bộ nhớ ngoài stack.** Merge sort có stack đệ quy \(O(\log n)\) nhưng thường có mảng phụ \(O(n)\). Tổng bộ nhớ không chỉ là stack.

**Giả định mọi lời gọi đuôi đều được tối ưu.** TCO không được mọi ngôn ngữ hoặc runtime bảo đảm. Hãy nêu rõ giả thiết hoặc dùng vòng lặp nếu cần kiểm soát bộ nhớ.

**Bỏ qua hình dạng dữ liệu.** Quicksort và DFS có thể có độ sâu khác nhau đáng kể tùy phân hoạch hoặc cấu trúc đồ thị. Cần xét trường hợp xấu nhất.

**Nhầm cây đệ quy với ngăn xếp thực thi.** Cây biểu diễn mọi lời gọi sẽ được thực hiện; ngăn xếp tuần tự chỉ giữ đường đi đang hoạt động tại một thời điểm.

**Không kiểm tra điều kiện cơ sở.** Nếu bài toán con không tiến gần trường hợp cơ sở hoặc có thể lặp trạng thái, độ sâu có thể không hữu hạn.

## 13. Bài tập tự kiểm tra

### Bài 1 — Đếm lùi

~~~text
function f(n):
    if n == 0:
        return
    f(n - 1)
~~~

Với \(n\geq0\), hãy xác định tổng số lời gọi và độ sâu cực đại.

**Đáp án:** Có \(n+1\) lời gọi tính cả lời gọi cơ sở; độ sâu cực đại là \(n+1=\Theta(n)\).

### Bài 2 — Chia đôi

~~~text
function g(n):
    if n <= 1:
        return
    g(floor(n / 2))
~~~

Lập truy hồi độ sâu và suy ra bộ nhớ stack nếu mỗi khung có kích thước hằng số.

**Đáp án:** \(D(n)=1+D(\lfloor n/2\rfloor)\), nên \(D(n)=\Theta(\log n)\) và stack là \(\Theta(\log n)\).

### Bài 3 — Fibonacci

Vì sao Fibonacci đệ quy ngây thơ có số lời gọi tăng theo hàm mũ nhưng độ sâu ngăn xếp chỉ là \(\Theta(n)\)?

**Gợi ý:** Hai lời gọi con được thực hiện tuần tự. Độ sâu tuân theo \(D(n)=1+\max(D(n-1),D(n-2))\).

### Bài 4 — Kích thước khung thay đổi

Một hàm gọi đệ quy với kích thước \(n-1\), và mỗi khung giữ một mảng cục bộ có \(n\) phần tử. Nếu mảng vẫn tồn tại trong khi lời gọi con chạy, hãy xác định tổng bộ nhớ ngăn xếp theo \(n\).

**Đáp án:** Tổng là \(n+(n-1)+\cdots+1=\Theta(n^2)\).

### Bài 5 — Merge sort

Merge sort chia mảng thành hai nửa và gọi đệ quy tuần tự. Hãy phân biệt độ sâu ngăn xếp với bộ nhớ phụ tổng thể.

**Đáp án:** Độ sâu và stack là \(\Theta(\log n)\); mảng trộn thường cần \(\Theta(n)\), nên tổng bộ nhớ phụ là \(\Theta(n)\).

### Bài 6 — DFS trên đồ thị

Một đồ thị có \(V\) đỉnh. Chứng minh độ sâu DFS đệ quy không vượt quá \(V\) nếu đánh dấu một đỉnh trước khi gọi đệ quy đến các hàng xóm chưa thăm. Nêu một cấu trúc đồ thị đạt cận này.

**Đáp án:** Mỗi đỉnh chỉ được đưa vào đường gọi một lần, nên tối đa \(V\) lời gọi cùng hoạt động. Đồ thị dạng đường đi có thể đạt độ sâu \(\Theta(V)\).

### Bài 7 — Lời gọi đuôi

Vì sao hàm tổng đệ quy có tích lũy có thể được tối ưu thành vòng lặp, trong khi biểu thức cộng sau lời gọi đệ quy thường cần giữ khung?

**Gợi ý:** Xác định xem sau khi lời gọi con trả về, hàm hiện tại còn phép toán nào phải thực hiện hay không. TCO phụ thuộc môi trường thực thi.

### Bài 8 — Tổng số lời gọi và stack

~~~text
function repeat(n):
    if n == 0:
        return
    helper()
    helper()
    repeat(n - 1)
~~~

Giả sử helper không đệ quy và trả về trước lần gọi kế tiếp. Hãy xác định số lần gọi helper và độ sâu cực đại của call stack.

**Đáp án:** Có \(2n\) lần gọi helper. Độ sâu cực đại là \(\Theta(n)\) do chuỗi gọi repeat lồng nhau; hai lời gọi helper không cùng tồn tại trên stack.

## 14. Tiêu chí hoàn thành bài học

Bạn đã nắm được cách phân tích ngăn xếp lời gọi và độ sâu đệ quy cực đại khi có thể:

- Giải thích vai trò của stack frame trong một lời gọi hàm.
- Định nghĩa độ sâu là số lời gọi đang hoạt động đồng thời lớn nhất.
- Phân biệt tổng số lời gọi với độ sâu của đường gọi sâu nhất.
- Lập truy hồi \(D(n)=1+\max_iD(n_i)\) cho các lời gọi con tuần tự.
- Tính độ sâu tuyến tính cho đệ quy giảm một và logarit cho đệ quy chia đôi.
- Giải thích vì sao Fibonacci đệ quy có số lời gọi hàm mũ nhưng stack tuyến tính.
- Phân tích stack của tìm kiếm nhị phân, merge sort, quicksort và DFS.
- Tính bộ nhớ khi kích thước khung thay đổi theo mức đệ quy.
- Phân biệt stack với mảng phụ, heap và bộ nhớ đầu vào/đầu ra.
- Nêu đúng điều kiện và giới hạn của tối ưu hóa lời gọi đuôi.
- Nhận diện nguy cơ tràn stack và lựa chọn triển khai lặp hoặc stack tường minh khi cần.

Độ sâu đệ quy cực đại đo lượng trạng thái lời gọi phải được giữ đồng thời. Để tính nó, hãy theo dõi đường gọi lồng nhau sâu nhất và giải truy hồi độ sâu; để tính bộ nhớ ngăn xếp, hãy cộng kích thước các khung trên đường đó. Tổng số lời gọi có thể lớn hơn rất nhiều nhưng không nhất thiết làm stack sâu tương ứng. Phân biệt ba đại lượng — tổng số lời gọi, độ sâu cực đại và kích thước mỗi khung — giúp đánh giá chính xác bộ nhớ của thuật toán đệ quy.
