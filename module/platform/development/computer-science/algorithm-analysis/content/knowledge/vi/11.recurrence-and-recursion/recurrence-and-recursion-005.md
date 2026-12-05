# Một nhánh đệ quy khác với nhiều nhánh cùng được thực hiện

Một hàm đệ quy có thể gọi lại chính nó đúng một lần trong mỗi lần thực thi, hoặc tạo ra nhiều lời gọi đệ quy con. Sự khác nhau này làm thay đổi cấu trúc cây lời gọi và thường làm thay đổi tổng số công việc. Tuy nhiên, số nhánh được tạo ra không tự động cho biết số khung ngăn xếp cùng tồn tại, vì các lời gọi con có thể được xử lý tuần tự hoặc song song. Muốn phân tích đúng, cần tách ba câu hỏi: mỗi lời gọi tạo ra bao nhiêu lời gọi con, tổng cộng có bao nhiêu lời gọi, và tại một thời điểm có bao nhiêu lời gọi đang hoạt động.

Bài học này thuộc chương **Đệ quy và truy hồi** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module học cách phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Việc đánh giá còn kết hợp cận dưới, độ khó bài toán, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Bài học tập trung so sánh đệ quy một nhánh với đệ quy nhiều nhánh, cách lập truy hồi cho từng trường hợp và tác động của cách thực thi đến thời gian cũng như bộ nhớ.

## 1. Một lời gọi đệ quy và nhiều lời gọi đệ quy

Một hàm đệ quy giải bài toán bằng cách gọi lại chính nó trên một hoặc nhiều bài toán nhỏ hơn.

- **Đệ quy một nhánh:** mỗi lần gọi không phải cơ sở tạo ra đúng một lời gọi đệ quy tiếp theo.
- **Đệ quy nhiều nhánh:** mỗi lần gọi có thể tạo ra từ hai lời gọi đệ quy con trở lên.

Ví dụ một nhánh:

~~~text
count_down(n):
    if n == 0:
        return
    count_down(n - 1)
~~~

Mỗi lời gọi chỉ tạo một lời gọi con. Các lời gọi tạo thành một chuỗi:

~~~text
count_down(4)
  count_down(3)
    count_down(2)
      count_down(1)
        count_down(0)
~~~

Ví dụ nhiều nhánh:

~~~text
fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)
~~~

Mỗi lời gọi không phải cơ sở tạo hai lời gọi con. Cấu trúc lời gọi phân nhánh:

~~~text
fib(4)
  fib(3)
    fib(2)
      fib(1)
      fib(0)
    fib(1)
  fib(2)
    fib(1)
    fib(0)
~~~

Đệ quy một nhánh tạo một đường gọi duy nhất. Đệ quy nhiều nhánh tạo một cây có thể có nhiều đường đi. Số lời gọi trong toàn bộ cây thường là yếu tố quyết định tổng công việc, còn đường sâu nhất thường là yếu tố quyết định độ sâu ngăn xếp trong cách thực thi tuần tự.

## 2. Cây lời gọi và hệ số phân nhánh

Ta biểu diễn quá trình đệ quy bằng cây lời gọi:

- Gốc là lời gọi ban đầu.
- Mỗi nút biểu diễn một lần gọi hàm.
- Các nút con của một nút là những lời gọi được tạo trực tiếp bởi lần gọi đó.
- Lá là các lời gọi không tạo thêm lời gọi đệ quy, thường là trường hợp cơ sở.

Số lời gọi con mà một nút tạo ra được gọi là **hệ số phân nhánh** tại nút đó. Nếu mọi lời gọi không phải cơ sở tạo đúng \(b\) lời gọi con, ta có cây \(b\)-nhánh đều. Trong thuật toán thực tế, số lời gọi con có thể thay đổi theo kích thước hoặc dữ liệu.

### 2.1. Một nhánh: cây suy biến thành đường

Nếu mỗi nút có tối đa một con, cây lời gọi chỉ là một đường. Nếu độ sâu có \(d\) cạnh, số nút trên đường là \(d+1\). Khi mỗi lời gọi giảm kích thước một lượng cố định, chẳng hạn \(n\to n-1\), cả tổng số lời gọi và độ sâu đều có thể là \(\Theta(n)\).

### 2.2. Nhiều nhánh: số nút có thể tăng nhanh

Nếu mỗi nút có \(b\) con và cây đầy đủ có \(d\) mức cạnh, số nút là:

\[
1+b+b^2+\cdots+b^d
=\frac{b^{d+1}-1}{b-1}\quad(b>1).
\]

Số nút có thể tăng theo hàm mũ theo \(d\), trong khi chiều cao chỉ là \(d+1\) mức. Với \(b=2\), cây có thể có \(\Theta(2^d)\) nút nhưng chỉ có \(\Theta(d)\) nút trên một đường từ gốc đến lá.

Đây là lý do một thuật toán có thể thực hiện rất nhiều lời gọi trong toàn bộ quá trình nhưng không nhất thiết cần từng ấy khung ngăn xếp đồng thời.

## 3. Đệ quy một nhánh: lập truy hồi

Giả sử một lời gọi kích thước \(n\):

1. Thực hiện \(f(n)\) đơn vị công việc ngoài lời gọi đệ quy.
2. Tạo đúng một lời gọi con có kích thước \(g(n)\).

Thời gian chạy thỏa:

\[
T(n)=T(g(n))+f(n),
\]

với điều kiện cơ sở được xác định riêng.

Vì chỉ có một lời gọi con, truy hồi thời gian đi theo một chuỗi. Số lời gọi thường bằng số mức của chuỗi cộng lời gọi cơ sở.

### 3.1. Giảm kích thước một đơn vị

Xét:

~~~text
sum_to(n):
    if n == 0:
        return 0
    return n + sum_to(n - 1)
~~~

Mỗi lời gọi làm một lượng công việc hằng số rồi gọi bài toán kích thước \(n-1\):

\[
T(n)=T(n-1)+\Theta(1),\qquad T(0)=\Theta(1).
\]

Khai triển:

\[
T(n)=T(0)+\Theta(1)+\cdots+\Theta(1)
=\Theta(n).
\]

Có \(\Theta(n)\) lời gọi và độ sâu ngăn xếp \(\Theta(n)\), nếu mỗi lời gọi dùng một khung có kích thước hằng số và không có tối ưu lời gọi đuôi.

### 3.2. Giảm kích thước theo tỉ lệ

Xét tìm kiếm nhị phân theo cách đệ quy:

~~~text
binary_search(A, left, right, x):
    if left > right:
        return NOT_FOUND
    mid = floor((left + right) / 2)
    if A[mid] == x:
        return mid
    if x < A[mid]:
        return binary_search(A, left, mid - 1, x)
    return binary_search(A, mid + 1, right, x)
~~~

Mỗi lần gọi chỉ tiếp tục trên một nửa mảng. Truy hồi thời gian xấu nhất:

\[
T(n)=T(n/2)+\Theta(1).
\]

Sau \(k\) lần gọi, kích thước còn khoảng \(n/2^k\). Dừng khi kích thước không vượt quá 1:

\[
\frac{n}{2^k}\leq1
\quad\Longrightarrow\quad
k\geq\log_2n.
\]

Vì vậy:

\[
T(n)=\Theta(\log n).
\]

Số lời gọi và độ sâu ngăn xếp cũng là \(\Theta(\log n)\) trong trường hợp xấu nhất. Dù thuật toán tìm kiếm trong một mảng có nhiều phần tử, mỗi lần chỉ đi theo một nhánh.

### 3.3. Một nhánh không đồng nghĩa luôn tuyến tính

Số nhánh cho biết cấu trúc phân nhánh, không tự quyết định tốc độ tăng trưởng. Một nhánh giảm \(n\) xuống \(n-1\) tạo \(\Theta(n)\) mức; một nhánh giảm \(n\) xuống \(n/2\) tạo \(\Theta(\log n)\) mức. Cần phân tích mức giảm kích thước và công việc ở mỗi mức.

## 4. Đệ quy nhiều nhánh: truy hồi tổng công việc

Giả sử một lời gọi kích thước \(n\) tạo \(k\) lời gọi con có kích thước \(n_1,\ldots,n_k\), đồng thời thực hiện \(f(n)\) công việc cục bộ. Nếu mọi lời gọi con đều được thực hiện, tổng thời gian tuần tự thỏa:

\[
T(n)=f(n)+\sum_{i=1}^{k}T(n_i).
\]

Số hạng \(f(n)\) mô tả công việc của lời gọi hiện tại. Tổng các \(T(n_i)\) mô tả toàn bộ công việc của tất cả lời gọi con.

Nếu có hai lời gọi con cùng kích thước \(n/2\):

\[
T(n)=2T(n/2)+f(n).
\]

Nếu hai lời gọi con có kích thước khác nhau, phải giữ riêng:

\[
T(n)=T(n_1)+T(n_2)+f(n).
\]

Không được tự thay bằng \(2T(n/2)\) nếu kích thước hai bài toán con không bằng nhau hoặc không cùng bậc theo giả định đang xét.

## 5. Ví dụ: Fibonacci đệ quy ngây thơ

Xét:

~~~text
fib(n):
    if n <= 1:
        return n
    a = fib(n - 1)
    b = fib(n - 2)
    return a + b
~~~

Với \(n>1\), mỗi lời gọi tạo hai lời gọi con. Truy hồi thời gian:

\[
T(n)=T(n-1)+T(n-2)+\Theta(1),
\]

với \(T(0)=T(1)=\Theta(1)\).

Truy hồi này có nghiệm tăng theo hàm mũ:

\[
T(n)=\Theta(\varphi^n),
\qquad
\varphi=\frac{1+\sqrt5}{2}.
\]

Nguyên nhân là nhiều lời gọi giải lại cùng bài toán con. Chẳng hạn, cả fib(4) và fib(3) đều có thể dẫn đến một lời gọi fib(2) ở những nhánh khác nhau. Các kết quả trùng lặp không được lưu lại nên cùng một giá trị được tính nhiều lần.

### 5.1. Tổng số lời gọi

Gọi \(C(n)\) là tổng số lần vào hàm, tính cả lời gọi cơ sở:

\[
C(0)=C(1)=1,
\]

\[
C(n)=C(n-1)+C(n-2)+1.
\]

Đây là truy hồi có tốc độ tăng hàm mũ, cùng bậc với dãy Fibonacci.

### 5.2. Độ sâu ngăn xếp

Trong mã giả trên, fib(n - 1) được gọi và phải trả về trước khi fib(n - 2) bắt đầu. Đường sâu nhất có dạng:

\[
fib(n)\to fib(n-1)\to fib(n-2)\to\cdots\to fib(1).
\]

Độ sâu là \(\Theta(n)\), nên stack có \(\Theta(n)\) khung nếu mỗi khung có kích thước hằng số. Do đó, tổng số lời gọi là hàm mũ nhưng số khung đồng thời chỉ tuyến tính.

## 6. Ví dụ: chia để trị với hai nhánh cân bằng

Merge sort chia mảng thành hai nửa, sắp xếp mỗi nửa rồi trộn hai kết quả:

~~~text
merge_sort(A):
    if length(A) <= 1:
        return A
    L = merge_sort(left_half(A))
    R = merge_sort(right_half(A))
    return merge(L, R)
~~~

Mỗi lời gọi không phải cơ sở tạo hai lời gọi con kích thước gần \(n/2\). Công việc trộn là \(\Theta(n)\), nên:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Ở mỗi mức của cây đệ quy, tổng kích thước các mảng được trộn là \(\Theta(n)\). Số mức là \(\Theta(\log n)\). Do đó:

\[
T(n)=\Theta(n\log n).
\]

Tổng số lời gọi là \(\Theta(n)\) nếu tính cả các lời gọi cơ sở của cây chia đến kích thước 1. Tuy nhiên, hai lời gọi con trong mã thông thường được thực hiện tuần tự. Khi nhánh trái hoàn tất, các khung của nhánh trái được gỡ bỏ trước khi nhánh phải đi sâu. Độ sâu ngăn xếp là:

\[
S_{\mathrm{stack}}(n)=\Theta(\log n).
\]

Ví dụ này cho thấy nhiều nhánh không đồng nghĩa mọi nhánh cùng chiếm stack tại một thời điểm. Tổng công việc cộng chi phí của cả hai nhánh; stack tuần tự phụ thuộc đường gọi sâu nhất.

## 7. Ví dụ: duyệt cây có hai nhánh con

Xét duyệt cây nhị phân:

~~~text
visit(node):
    if node == null:
        return
    process(node)
    visit(node.left)
    visit(node.right)
~~~

Mỗi nút thật được xử lý một lần và mỗi lời gọi có tối đa hai lời gọi con. Nếu có \(N\) nút thật, tổng số lời gọi là \(\Theta(N)\), kể cả các lời gọi đến nút rỗng.

Độ sâu ngăn xếp phụ thuộc chiều cao cây \(h\):

\[
S_{\mathrm{stack}}(N)=\Theta(h)
\]

nếu mỗi khung có kích thước hằng số.

- Với cây cân bằng, \(h=\Theta(\log N)\), nên stack là \(\Theta(\log N)\).
- Với cây lệch, \(h=\Theta(N)\), nên stack là \(\Theta(N)\).

Tổng số nút được xử lý vẫn là \(\Theta(N)\) ở cả hai hình dạng cây. Sự cân bằng ảnh hưởng độ sâu, không làm thay đổi việc mỗi nút được thăm một lần.

## 8. Nhiều lời gọi con không nhất thiết chạy đồng thời

Trong một hàm thông thường:

~~~text
result1 = solve(left)
result2 = solve(right)
return combine(result1, result2)
~~~

Lời gọi solve(left) hoàn tất trước khi chương trình bắt đầu solve(right). Đây là thực thi tuần tự. Cây lời gọi có hai nhánh, nhưng tại một thời điểm chỉ có một nhánh con đang được mở rộng; khung cha vẫn nằm trên stack.

Nếu viết chương trình tạo tác vụ:

~~~text
task1 = spawn solve(left)
task2 = spawn solve(right)
wait(task1)
wait(task2)
return combine(task1.result, task2.result)
~~~

hai nhánh có thể cùng hoạt động. Khi đó, số trạng thái hoặc khung của tác vụ còn sống có thể lớn hơn độ sâu của một đường gọi. Bộ nhớ phụ thuộc số tác vụ đồng thời, bộ lập lịch và cách dữ liệu được chia sẻ.

Vì vậy, cần phân biệt:

- **Nhiều nhánh logic:** một lời gọi tạo nhiều lời gọi con trong cây đệ quy.
- **Nhiều nhánh thực thi đồng thời:** các lời gọi con được chạy song song và có thời gian sống chồng lấp.

Một thuật toán có thể nhiều nhánh logic nhưng vẫn tuần tự. Không được suy ra mức song song chỉ từ số lời gọi con trong mã nguồn.

## 9. Hai truy hồi khác nhau: tổng công việc và độ sâu

Đối với một lời gọi kích thước \(n\) tạo các lời gọi con có kích thước \(n_1,\ldots,n_k\), ta thường cần hai truy hồi.

### 9.1. Truy hồi cho tổng công việc

Nếu lời gọi hiện tại tốn \(f(n)\) và tất cả lời gọi con đều được thực hiện:

\[
T(n)=f(n)+\sum_{i=1}^{k}T(n_i).
\]

Phép cộng xuất hiện vì thời gian của mọi lời gọi con đều được tính vào tổng thời gian thực thi tuần tự.

### 9.2. Truy hồi cho độ sâu đệ quy tuần tự

Nếu các lời gọi con được xử lý lần lượt, số khung tối đa trên một đường đi thỏa:

\[
D(n)=1+\max_{1\leq i\leq k}D(n_i),
\]

trong đó số 1 là khung của lời gọi hiện tại. Nếu lời gọi là cơ sở, \(D(n)=1\) theo quy ước tính khung của chính nó.

Phép cực đại được dùng vì sau khi một lời gọi con trả về, lời gọi con tiếp theo mới bắt đầu. Đỉnh stack đi theo nhánh sâu nhất, không cộng độ sâu của mọi nhánh tuần tự.

### 9.3. Ví dụ chia đôi

Với chia đều thành hai bài toán con:

\[
T(n)=2T(n/2)+\Theta(n),
\]

nhưng:

\[
D(n)=1+D(n/2).
\]

Ta nhận được \(T(n)=\Theta(n\log n)\) và \(D(n)=\Theta(\log n)\). Hai kết quả đo hai khía cạnh khác nhau của cùng thuật toán.

## 10. Đệ quy nhiều nhánh và số lời gọi trùng lặp

Nhiều nhánh có thể tạo ra các bài toán con giống nhau. Fibonacci ngây thơ là ví dụ rõ ràng: fib(n - 1) và fib(n - 2) có thể cùng dẫn đến fib(n - 3), fib(n - 4) và nhiều giá trị khác.

Nếu các bài toán con trùng lặp được tính lại, tổng số lời gọi có thể tăng rất nhanh. Có hai cách phổ biến để tránh việc này:

- **Memoization:** lưu kết quả của bài toán con theo khóa hoặc tham số; khi gặp lại, trả về kết quả đã lưu.
- **Lập bảng từ dưới lên:** tính mỗi trạng thái một lần theo thứ tự phụ thuộc, rồi dùng lại kết quả.

Với Fibonacci, memoization làm số trạng thái cần tính mới giảm xuống \(O(n)\). Tuy nhiên, nếu cài đặt vẫn gọi đệ quy theo chuỗi \(n,n-1,\ldots,1\), độ sâu ngăn xếp có thể vẫn là \(\Theta(n)\). Giảm số lời gọi trùng lặp không tự động giảm độ sâu.

## 11. Cận thời gian theo số nhánh và kích thước bài toán con

Số lời gọi con là một yếu tố, nhưng kích thước của mỗi bài toán con và công việc tại nút hiện tại cũng quan trọng.

Ví dụ:

| Truy hồi | Cách hiểu | Bậc thời gian |
|---|---|---|
| \(T(n)=T(n-1)+\Theta(1)\) | Một nhánh, giảm 1 | \(\Theta(n)\) |
| \(T(n)=T(n/2)+\Theta(1)\) | Một nhánh, chia đôi | \(\Theta(\log n)\) |
| \(T(n)=2T(n/2)+\Theta(1)\) | Hai nhánh, công việc cục bộ hằng số | \(\Theta(n)\) |
| \(T(n)=2T(n/2)+\Theta(n)\) | Hai nhánh, trộn tuyến tính | \(\Theta(n\log n)\) |
| \(T(n)=2T(n-1)+\Theta(1)\) | Hai nhánh gần như không giảm đáng kể | \(\Theta(2^n)\) |

Bảng giả sử điều kiện cơ sở và kích thước đầu vào phù hợp. Nó cho thấy không thể kết luận độ phức tạp chỉ bằng cách đếm số lời gọi con. Một nhánh chia đôi có thể nhanh hơn hai nhánh giảm một đơn vị rất nhiều; hai nhánh chia đôi với công việc cục bộ tuyến tính có thể tạo \(n\log n\).

## 12. Trường hợp các lời gọi con không bằng nhau

Một thuật toán có thể chia bài toán thành các phần không bằng nhau:

~~~text
solve(n):
    if n <= 1:
        return
    solve(floor(n / 3))
    solve(ceil(2 * n / 3))
    combine()
~~~

Truy hồi thời gian có dạng:

\[
T(n)=T(n/3)+T(2n/3)+f(n).
\]

Không được thay bằng \(2T(n/2)+f(n)\) nếu không chứng minh được hai kích thước con tương đương với \(n/2\) theo giả định cần dùng.

Độ sâu ngăn xếp tuần tự phụ thuộc nhánh sâu hơn. Nếu mỗi lần đi theo nhánh lớn nhất có kích thước khoảng \(2n/3\), số mức đến kích thước 1 là \(\Theta(\log n)\), vì sau \(k\) mức kích thước xấp xỉ \(n(2/3)^k\).

Tổng công việc phải phân tích bằng tổng của cả hai nhánh; độ sâu chỉ theo đường sâu nhất. Đây vẫn là hai bài toán phân tích riêng.

## 13. Trường hợp chỉ thực hiện một trong nhiều nhánh

Không phải hàm có nhiều câu lệnh gọi đệ quy thì mọi lời gọi đều được chạy trong mọi lần thực thi. Ví dụ:

~~~text
search(node, target):
    if node == null:
        return NOT_FOUND
    if target == node.key:
        return node
    if target < node.key:
        return search(node.left, target)
    return search(node.right, target)
~~~

Mã nguồn có hai biểu thức gọi đệ quy, nhưng mỗi lần thực thi chỉ chọn một nhánh. Đây là đệ quy một nhánh trên mỗi đường chạy, không phải hai lời gọi con cùng được thực hiện.

Trong cây tìm kiếm nhị phân, thời gian tìm kiếm phụ thuộc chiều cao \(h\):

\[
T(n)=O(h).
\]

Nếu cây cân bằng, \(h=O(\log n)\); nếu cây lệch, \(h=O(n)\). Đếm số câu lệnh gọi trong mã nguồn mà không xét điều kiện rẽ nhánh sẽ dẫn đến kết luận sai.

## 14. Đệ quy ngẫu nhiên và số nhánh kỳ vọng

Trong một số thuật toán, số lời gọi con hoặc kích thước bài toán con phụ thuộc kết quả ngẫu nhiên. Khi đó cần phân biệt:

- Cận xấu nhất: nhánh hoặc phân hoạch gây nhiều công việc nhất trong các trường hợp có thể xảy ra.
- Kỳ vọng: trung bình có trọng số theo xác suất của các kết quả ngẫu nhiên.

Ví dụ, Quicksort chọn pivot ngẫu nhiên. Mỗi lần phân hoạch tạo hai bài toán con, nhưng kích thước của chúng phụ thuộc vị trí pivot. Truy hồi kỳ vọng có dạng:

\[
\mathbb{E}[T(n)]
=\frac{1}{n}\sum_{k=0}^{n-1}
\left(\mathbb{E}[T(k)]+\mathbb{E}[T(n-1-k)]\right)
+\Theta(n),
\]

với mô hình pivot chọn đều và chi phí phân hoạch tuyến tính. Kỳ vọng là \(\Theta(n\log n)\), trong khi trường hợp xấu nhất có thể là \(\Theta(n^2)\).

Không được thay tổng kỳ vọng bằng một số nhánh cố định nếu kích thước con là ngẫu nhiên. Cần lấy trung bình trên các phân hoạch theo xác suất.

## 15. Đệ quy nhiều nhánh trong thuật toán song song

Nếu các lời gọi con có thể chạy đồng thời, thời gian lý tưởng không còn là tổng thời gian của mọi nhánh. Gọi \(W(n)\) là tổng công việc và \(S(n)\) là span, tức độ dài đường phụ thuộc dài nhất. Với hai nhánh độc lập được chạy song song, ta thường có dạng:

\[
W(n)=W(n_1)+W(n_2)+f(n),
\]

\[
S(n)=\max(S(n_1),S(n_2))+s(n),
\]

trong đó \(f(n)\) là công việc cục bộ còn \(s(n)\) là phần phụ thuộc tuần tự trên đường găng.

Với \(p\) bộ xử lý, thời gian chạy không thể nhỏ hơn:

\[
T_p(n)\geq\max\left(\frac{W(n)}{p},S(n)\right).
\]

Trong thực tế còn có chi phí tạo tác vụ, lập lịch, đồng bộ và giao tiếp. Vì vậy, hai lời gọi con trong mã nguồn không tự động đem lại tốc độ gấp đôi; chúng phải độc lập đủ để chạy song song và chi phí điều phối phải được tính.

## 16. Ảnh hưởng đến bộ nhớ

Trong đệ quy tuần tự, bộ nhớ ngăn xếp chủ yếu phụ thuộc độ sâu cực đại:

\[
S_{\mathrm{stack}}(n)=\Theta(D(n))
\]

nếu mỗi khung có kích thước hằng số.

- Một nhánh giảm 1: độ sâu thường là \(\Theta(n)\).
- Một nhánh chia đôi: độ sâu thường là \(\Theta(\log n)\).
- Hai nhánh chia đôi tuần tự: tổng số lời gọi có thể là \(\Theta(n)\), nhưng stack vẫn \(\Theta(\log n)\).
- Fibonacci ngây thơ: tổng số lời gọi hàm mũ, nhưng stack tuần tự \(\Theta(n)\).

Nếu các nhánh được thực hiện song song, nhiều trạng thái có thể cùng tồn tại. Bộ nhớ cực đại khi đó phụ thuộc lịch thực thi, số tác vụ đang hoạt động và dữ liệu được giữ lại. Cần phân biệt stack, heap, vùng kết quả trung gian và bộ nhớ dùng chung.

## 17. Điều kiện đúng đắn và điều kiện dừng

Đệ quy một nhánh hay nhiều nhánh đều cần một lập luận kết thúc:

1. Xác định đại lượng đo tiến triển, chẳng hạn kích thước bài toán hoặc số phần tử chưa xử lý.
2. Chứng minh mỗi lời gọi con nhận bài toán nhỏ hơn theo một thứ tự tốt, hoặc có một cơ chế dừng tương đương.
3. Chứng minh trường hợp cơ sở trả về kết quả đúng.
4. Chứng minh nếu các lời gọi con trả về đúng, lời gọi hiện tại kết hợp kết quả để tạo đáp án đúng.

Với nhiều nhánh, bước quy nạp phải áp dụng cho tất cả lời gọi con cần thiết. Nếu bỏ sót một nhánh, thuật toán có thể thiếu một phần kết quả. Nếu một nhánh không giảm kích thước, quá trình có thể không kết thúc.

Ví dụ, thuật toán duyệt cây cần xử lý cả cây con trái và cây con phải để thăm mọi nút. Ngược lại, tìm kiếm trong cây tìm kiếm nhị phân chỉ cần đi theo một nhánh vì tính chất thứ tự cho phép loại bỏ nhánh còn lại.

## 18. Quy trình phân tích một thuật toán đệ quy

Khi đọc mã đệ quy, hãy tiến hành theo các bước:

1. **Xác định trường hợp cơ sở:** ghi điều kiện dừng và chi phí của nó.
2. **Đếm lời gọi con thực sự được thực hiện:** phân biệt các câu lệnh gọi có điều kiện với các lời gọi luôn chạy.
3. **Xác định số nhánh:** mỗi lần gọi tạo một nhánh, nhiều nhánh, hay chỉ chọn một trong nhiều khả năng?
4. **Ghi kích thước từng bài toán con:** dùng \(n_i\), không giả định các phần bằng nhau khi chưa có căn cứ.
5. **Lập truy hồi thời gian:** cộng công việc cục bộ với tổng chi phí của tất cả lời gọi con được thực hiện.
6. **Lập truy hồi độ sâu:** với thực thi tuần tự, dùng độ sâu của nhánh sâu nhất.
7. **Xác định thứ tự thực thi:** tuần tự, song song hay có lịch thực thi hỗn hợp.
8. **Kiểm tra lời gọi trùng lặp:** xác định các bài toán con có được tính lại hay được lưu kết quả.
9. **Giải truy hồi:** dùng khai triển, cây đệ quy, định lý phù hợp hoặc tổng xác suất.
10. **Báo cáo riêng thời gian và bộ nhớ:** không dùng tổng số lời gọi để thay cho độ sâu stack.

## 19. Những lỗi thường gặp

- **Đếm số câu lệnh gọi thay vì số lời gọi thực sự:** nhiều nhánh trong mã có thể nằm trong các nhánh điều kiện loại trừ nhau.
- **Cho rằng nhiều nhánh luôn chạy đồng thời:** các lời gọi con thường được đánh giá tuần tự trong chương trình thông thường.
- **Dùng tổng cho độ sâu stack:** độ sâu tuần tự đi theo nhánh sâu nhất, không cộng độ sâu mọi nhánh.
- **Dùng cực đại cho tổng thời gian tuần tự:** nếu mọi lời gọi con đều được thực hiện, tổng thời gian phải cộng chi phí của tất cả nhánh.
- **Chỉ đếm số nhánh mà bỏ kích thước bài toán con:** một nhánh giảm một đơn vị khác một nhánh chia đôi.
- **Giả định mọi nhánh có cùng kích thước:** cần giữ kích thước riêng khi phân hoạch không cân bằng.
- **Bỏ qua bài toán con trùng lặp:** đệ quy ngây thơ có thể tính đi tính lại cùng trạng thái và tạo số lời gọi hàm mũ.
- **Nhầm số lời gọi với bộ nhớ:** tổng lời gọi đo công việc tích lũy; stack đo các khung cùng tồn tại.
- **Áp dụng cận kỳ vọng cho trường hợp xấu nhất:** phân tích xác suất và cận xấu nhất là hai phát biểu khác nhau.
- **Quên chứng minh dừng:** mọi nhánh được thực hiện phải tiến đến trường hợp cơ sở.

## 20. Tự kiểm tra

**Câu 1.** Đệ quy một nhánh khác đệ quy nhiều nhánh ở điểm nào?

**Đáp án:** Trong mỗi lần gọi, đệ quy một nhánh tạo đúng một lời gọi con; đệ quy nhiều nhánh tạo từ hai lời gọi con trở lên. Điều này làm thay đổi cấu trúc cây lời gọi.

**Câu 2.** Một hàm gọi solve(n/2) đúng một lần và làm công việc hằng số mỗi mức. Thời gian là bao nhiêu?

**Đáp án:** \(\Theta(\log n)\), vì kích thước giảm một nửa sau mỗi lần gọi và có \(\Theta(\log n)\) mức.

**Câu 3.** Vì sao Fibonacci đệ quy ngây thơ có thời gian hàm mũ?

**Đáp án:** Mỗi lời gọi tạo hai lời gọi con, nhiều trạng thái bị tính lại ở các nhánh khác nhau; truy hồi \(T(n)=T(n-1)+T(n-2)+\Theta(1)\) tăng theo hàm mũ.

**Câu 4.** Merge sort có hai lời gọi con tuần tự. Vì sao thời gian là \(\Theta(n\log n)\) nhưng stack là \(\Theta(\log n)\)?

**Đáp án:** Tổng thời gian cộng công việc của cả hai nửa ở mỗi mức; số mức là \(\Theta(\log n)\). Stack tuần tự chỉ giữ đường gọi sâu nhất, không giữ đồng thời toàn bộ hai cây con.

**Câu 5.** Một hàm có hai câu lệnh gọi đệ quy trong hai nhánh if và else, nhưng mỗi lần chỉ chạy một nhánh. Đây có phải hai lời gọi con trong cùng một lần thực thi không?

**Đáp án:** Không. Mỗi lần gọi chỉ thực hiện một trong hai lời gọi, nên trên mỗi đường chạy đây là một nhánh đệ quy.

**Câu 6.** Với lời gọi con tuần tự có kích thước \(n_1,n_2\), truy hồi độ sâu thường dùng phép toán nào?

**Đáp án:** \(D(n)=1+\max(D(n_1),D(n_2))\), vì stack cực đại đi theo nhánh sâu nhất.

**Câu 7.** Memoization có luôn làm giảm độ sâu ngăn xếp không?

**Đáp án:** Không. Memoization giảm việc tính lại trạng thái, nhưng một đường gọi vẫn có thể sâu tuyến tính. Cần xem cấu trúc lời gọi hoặc chuyển sang cách lặp nếu muốn loại bỏ stack sâu.

**Câu 8.** Khi nào nhiều nhánh đệ quy có thể cùng chiếm tài nguyên thực thi?

**Đáp án:** Khi các lời gọi con được tạo thành tác vụ song song hoặc được giữ hoạt động chồng lấp. Khi đó cần phân tích lịch thực thi, số tác vụ đồng thời và dữ liệu đang sống.

## Kết luận

Đệ quy một nhánh tạo một chuỗi lời gọi; đệ quy nhiều nhánh tạo cây lời gọi và có thể làm tổng số công việc tăng nhanh. Với thực thi tuần tự, thời gian cộng chi phí của mọi lời gọi con được thực hiện, còn độ sâu ngăn xếp đi theo nhánh sâu nhất. Vì vậy Fibonacci ngây thơ có số lời gọi hàm mũ nhưng stack tuyến tính, còn Merge sort có tổng thời gian \(n\log n\) và stack logarit. Khi phân tích, phải đếm các lời gọi thực sự được chạy, xác định kích thước từng bài toán con, phân biệt tuần tự với song song và lập riêng truy hồi cho tổng công việc cũng như độ sâu. Cách tách này giúp đánh giá chính xác thời gian, bộ nhớ và điều kiện đúng đắn của thuật toán đệ quy.
