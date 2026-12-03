# Một nhánh đệ quy khác với nhiều nhánh cùng được thực hiện

Một hàm đệ quy có thể gọi lại chính nó một lần hoặc nhiều lần trong mỗi lần thực thi. Sự khác biệt này tạo ra cấu trúc cây lời gọi và ảnh hưởng trực tiếp đến số lượng công việc mà thuật toán thực hiện.

Với **đệ quy một nhánh**, mỗi lời gọi chỉ phát sinh tối đa một lời gọi đệ quy tiếp theo. Các lời gọi thường tạo thành một chuỗi. Với **đệ quy nhiều nhánh**, một lời gọi có thể phát sinh hai hoặc nhiều lời gọi con, tạo thành cây có nhiều nhánh. Cây có thể có rất nhiều nút dù độ sâu của nó không lớn.

Cần lưu ý rằng nhiều nhánh đệ quy không nhất thiết được chạy đồng thời. Trong cách thực thi tuần tự thông thường, một lời gọi con hoàn tất rồi chương trình mới tiếp tục lời gọi con kế tiếp. Muốn chạy các nhánh song song, thuật toán và môi trường thực thi phải chủ động hỗ trợ thực thi đồng thời.

Bài học này phân tích cách nhận diện cấu trúc nhánh, lập hệ thức truy hồi, đếm tổng số lời gọi và đánh giá thời gian, bộ nhớ. Các ví dụ gắn với mục tiêu của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS: dùng mô hình toán học để giải thích cách chi phí thay đổi theo kích thước đầu vào.

## 1. Nhận diện một nhánh và nhiều nhánh

Một lời gọi đệ quy là một lần thực thi hàm mà trong đó hàm gọi lại chính nó trên một bài toán nhỏ hơn hoặc một trạng thái tiến gần đến điều kiện kết thúc.

**Đệ quy một nhánh** phát sinh tối đa một lời gọi đệ quy từ mỗi lời gọi hiện tại. Ví dụ, hàm tính giai thừa có thể gọi chính nó đúng một lần với đối số giảm đi 1.

**Đệ quy nhiều nhánh** phát sinh từ hai lời gọi đệ quy trở lên trong một lời gọi hiện tại. Ví dụ, Fibonacci dạng trực tiếp gọi hàm với cả đối số \(n-1\) và \(n-2\).

Có thể mô tả cấu trúc bằng số lời gọi con:

~~~text
Một nhánh:                  Hai nhánh:

        A                         A
        |                       /   \
        B                      B     C
        |                     / \   / \
        C                    ...   ...
        |
        D
~~~

Số nhánh cho biết một lời gọi phát sinh bao nhiêu lời gọi con. Nó chưa cho biết tổng thời gian chạy. Chi phí còn phụ thuộc vào kích thước từng bài toán con, công việc tại mỗi lời gọi, các bài toán con có trùng lặp hay không và cách các nhánh được thực thi.

## 2. Mô hình hệ thức truy hồi cho cấu trúc lời gọi

Gọi \(T(n)\) là thời gian chạy của thuật toán trên đầu vào kích thước \(n\). Nếu một lời gọi thực hiện công việc cục bộ \(g(n)\) rồi phát sinh \(k\) lời gọi con có kích thước \(n_1,n_2,\ldots,n_k\), ta có mô hình tổng quát:

\[
T(n)=g(n)+\sum_{i=1}^{k}T(n_i).
\]

Các trường hợp cơ sở có kích thước đủ nhỏ thường cần thời gian hằng số:

\[
T(n)=\Theta(1)\quad\text{khi }n\le n_0.
\]

Với một nhánh, mô hình thường có dạng:

\[
T(n)=T(n_1)+g(n).
\]

Với hai nhánh:

\[
T(n)=T(n_1)+T(n_2)+g(n).
\]

Nếu có \(b\) nhánh con cùng kích thước gần \(n/b\), một dạng thường gặp trong chia để trị là:

\[
T(n)=bT(n/b)+g(n).
\]

Các công thức này cho thấy cần đếm cả công việc ở lời gọi hiện tại và công việc của tất cả lời gọi con. Chỉ nhìn số lượng nhánh mà bỏ qua \(g(n)\) hoặc kích thước \(n_i\) sẽ dẫn đến kết luận thiếu chính xác.

Trong các ví dụ thời gian dưới đây, phép toán số học trên một số nguyên được xem là thao tác đơn vị theo mô hình RAM. Nếu cần phân tích độ phức tạp bit cho số nguyên lớn, phải tính thêm chi phí theo độ dài biểu diễn của các toán hạng. Số lời gọi và cấu trúc cây lời gọi vẫn được đếm theo cùng cách.

## 3. Đệ quy một nhánh: ví dụ tính giai thừa

Giai thừa của số nguyên không âm được định nghĩa:

\[
n!=
\begin{cases}
1,&n=0,\\
n\cdot(n-1)!,&n>0.
\end{cases}
\]

Một cách cài đặt đệ quy:

~~~python
def factorial(n):
    if n == 0:
        return 1
    return n * factorial(n - 1)
~~~

Mỗi lời gọi với \(n>0\) chỉ phát sinh một lời gọi con với kích thước \(n-1\). Cây lời gọi là một đường thẳng:

~~~text
factorial(4)
     |
factorial(3)
     |
factorial(2)
     |
factorial(1)
     |
factorial(0)
~~~

### Số lời gọi và thời gian

Nếu tính cả lời gọi cơ sở **factorial(0)**, tổng số lời gọi là:

\[
C(n)=C(n-1)+1,\qquad C(0)=1.
\]

Giải ra:

\[
C(n)=n+1=\Theta(n).
\]

Mỗi lời gọi thực hiện một số phép toán hằng số ngoài lời gọi con, nên:

\[
T(n)=T(n-1)+\Theta(1)=\Theta(n).
\]

### Độ sâu và bộ nhớ ngăn xếp

Các lời gọi phải chờ lời gọi con trả về trước khi thực hiện phép nhân. Vì vậy, tại thời điểm đi sâu nhất có \(n+1\) khung lời gọi đang hoạt động nếu tính cả trường hợp cơ sở:

\[
D(n)=n+1=\Theta(n).
\]

Nếu mỗi khung có kích thước hằng số, bộ nhớ ngăn xếp là \(\Theta(n)\). Như vậy, với ví dụ một nhánh này, tổng số lời gọi, thời gian và stack space đều có bậc tuyến tính, nhưng đây không phải quy luật cho mọi thuật toán đệ quy.

## 4. Đệ quy nhiều nhánh: ví dụ Fibonacci trực tiếp

Dãy Fibonacci được xác định bởi:

\[
F(0)=0,\qquad F(1)=1,
\]

và:

\[
F(n)=F(n-1)+F(n-2),\qquad n\ge2.
\]

Cài đặt trực tiếp:

~~~python
def fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)
~~~

Mỗi lời gọi không thuộc trường hợp cơ sở phát sinh hai lời gọi con. Cây lời gọi với **fib(4)** có dạng:

~~~text
                         fib(4)
                       /        \
                  fib(3)        fib(2)
                 /     \        /    \
             fib(2)  fib(1)  fib(1) fib(0)
             /   \
         fib(1) fib(0)
~~~

Một số bài toán con xuất hiện lặp lại. Chẳng hạn, **fib(2)** được tính lại ở nhiều nhánh. Đây là nguyên nhân khiến cách cài đặt trực tiếp thực hiện nhiều công việc dư thừa.

### Hệ thức truy hồi của thời gian

Mỗi lời gọi ngoài trường hợp cơ sở làm công việc hằng số và gọi hai bài toán con:

\[
T(n)=T(n-1)+T(n-2)+\Theta(1).
\]

Nghiệm tăng theo hàm mũ. Đặt:

\[
\varphi=\frac{1+\sqrt5}{2}.
\]

Ta có:

\[
T(n)=\Theta(\varphi^n).
\]

Nếu đếm tổng số lần gọi \(C(n)\), kể cả lời gọi hiện tại, ta có:

\[
C(n)=1+C(n-1)+C(n-2),
\]

với \(C(0)=C(1)=1\). Công thức này cho:

\[
C(n)=2F(n+1)-1=\Theta(\varphi^n).
\]

Vì vậy, đệ quy hai nhánh không chỉ tạo ra đường đi sâu hơn mà còn có thể làm số nút của cây lời gọi tăng rất nhanh.

### Vì sao stack space không nhất thiết là hàm mũ?

Trong cài đặt Python trên, hai lời gọi con được đánh giá tuần tự: **fib(n - 1)** hoàn tất trước, sau đó mới tính **fib(n - 2)**. Các khung của nhánh đầu tiên được giải phóng trước khi nhánh thứ hai đi sâu.

Đường đi sâu nhất giảm đối số từng đơn vị cho đến 0 hoặc 1, nên độ sâu là \(\Theta(n)\). Nếu mỗi khung chiếm \(O(1)\) bộ nhớ, stack space là \(\Theta(n)\), dù tổng số lời gọi là \(\Theta(\varphi^n)\).

Điểm cần phân biệt:

- Tổng số lời gọi phản ánh lượng công việc đã thực hiện trên toàn bộ cây.
- Độ sâu lớn nhất phản ánh số lời gọi có thể cùng tồn tại trong thực thi đệ quy tuần tự.
- Bộ nhớ ngăn xếp còn phụ thuộc dung lượng mỗi khung.

## 5. Nhiều nhánh không luôn dẫn đến thời gian hàm mũ

Số nhánh không tự quyết định độ phức tạp. Kích thước bài toán con và cách các bài toán con bao phủ dữ liệu mới là yếu tố quan trọng.

Xét thuật toán duyệt cây nhị phân:

~~~python
def preorder(node):
    if node is None:
        return

    visit(node)
    preorder(node.left)
    preorder(node.right)
~~~

Mỗi nút thực có thể phát sinh hai lời gọi con. Tuy nhiên, mỗi nút thực của cây chỉ được thăm một lần. Nếu **visit** có chi phí hằng số, thời gian duyệt toàn bộ cây là:

\[
T(n)=T(n_L)+T(n_R)+\Theta(1),
\]

trong đó \(n_L\) và \(n_R\) là số nút trong cây con trái và phải, và:

\[
n_L+n_R=n-1.
\]

Cộng công việc tại tất cả nút cho ta:

\[
T(n)=\Theta(n).
\]

Cây có \(n\) nút thực và mỗi nút được xử lý một lần; vì thế dù một lời gọi có thể phát sinh hai nhánh, tổng công việc vẫn tuyến tính.

Độ sâu ngăn xếp phụ thuộc chiều cao \(h\) của cây:

- Cây cân bằng: \(h=\Theta(\log n)\), stack space \(O(\log n)\).
- Cây lệch: \(h=\Theta(n)\), stack space \(O(n)\).

Ví dụ này cho thấy đệ quy nhiều nhánh có thể có thời gian tuyến tính, và bộ nhớ còn phụ thuộc hình dạng cây.

## 6. Chia để trị: nhiều nhánh với kích thước giảm có quy luật

Merge Sort là ví dụ tiêu biểu của đệ quy nhiều nhánh trong phân tích thuật toán. Thuật toán chia dãy thành hai nửa, sắp xếp mỗi nửa rồi trộn hai kết quả.

~~~text
merge_sort(A)
      |
   chia đôi
    /   \
 sort(L) sort(R)
    \   /
     merge
~~~

Với \(n\) là lũy thừa của 2, mỗi lời gọi phát sinh hai lời gọi trên các bài toán kích thước \(n/2\), rồi thực hiện thao tác trộn tuyến tính:

\[
T(n)=2T(n/2)+\Theta(n),
\qquad T(1)=\Theta(1).
\]

Ở mỗi mức của cây đệ quy, tổng kích thước các đoạn cần trộn là \(n\), nên tổng công việc của một mức là \(\Theta(n)\). Số mức là \(\Theta(\log n)\). Vì vậy:

\[
T(n)=\Theta(n\log n).
\]

Cây lời gọi có \(n\) lá và \(n-1\) nút trong nếu \(n\) là lũy thừa của 2. Tổng số lời gọi là \(2n-1=\Theta(n)\), trong khi độ sâu là \(\Theta(\log n)\).

Trong thực thi tuần tự theo chiều sâu, stack space là \(O(\log n)\), nếu mỗi khung giữ lượng thông tin hằng số. Tuy nhiên, Merge Sort thông dụng còn dùng bộ đệm trộn \(O(n)\), nên tổng không gian phụ là \(O(n)\).

## 7. So sánh ba cấu trúc đệ quy

| Thuật toán | Số lời gọi con mỗi lời gọi | Hệ thức thời gian | Thời gian | Stack space tuần tự |
|---|---:|---|---|---|
| Giai thừa | 1 | \(T(n)=T(n-1)+\Theta(1)\) | \(\Theta(n)\) | \(\Theta(n)\) |
| Fibonacci trực tiếp | 2 | \(T(n)=T(n-1)+T(n-2)+\Theta(1)\) | \(\Theta(\varphi^n)\) | \(\Theta(n)\) |
| Duyệt cây nhị phân | Tối đa 2 | \(T(n)=T(n_L)+T(n_R)+\Theta(1)\) | \(\Theta(n)\) | \(O(h)\) |
| Merge Sort | 2 | \(T(n)=2T(n/2)+\Theta(n)\) | \(\Theta(n\log n)\) | \(O(\log n)\) |

Bảng này dùng stack space cho cách thực thi tuần tự và giả định mỗi khung có kích thước hằng số. Với các thuật toán dùng thêm mảng hoặc cấu trúc dữ liệu phụ, cần cộng phần bộ nhớ đó khi tính auxiliary space.

## 8. Bài toán con trùng lặp và cách giảm công việc

Đệ quy nhiều nhánh có thể tạo ra nhiều lời gọi giải cùng một bài toán con. Fibonacci trực tiếp là ví dụ: **fib(2)** và nhiều giá trị khác bị tính lại.

Một cách khắc phục là **ghi nhớ kết quả (memoization)**. Mỗi giá trị chỉ được tính một lần, sau đó kết quả được lấy từ bảng lưu trữ:

~~~python
def fib_memo(n, memo=None):
    if memo is None:
        memo = {}

    if n <= 1:
        return n
    if n in memo:
        return memo[n]

    memo[n] = fib_memo(n - 1, memo) + fib_memo(n - 2, memo)
    return memo[n]
~~~

Với \(n\) là đối số không âm, có \(n+1\) trạng thái khác nhau từ 0 đến \(n\). Mỗi trạng thái được tính một lần và mỗi trạng thái không cơ sở cần số phép toán hằng số ngoài hai lần tra cứu/gọi con. Với giả định tra cứu bảng băm có thời gian kỳ vọng \(O(1)\), thời gian là \(O(n)\). Bảng ghi nhớ dùng \(O(n)\) bộ nhớ và độ sâu đệ quy vẫn \(O(n)\).

Một cách khác là lập trình động từ dưới lên:

~~~python
def fib_iterative(n):
    if n <= 1:
        return n

    prev, curr = 0, 1
    for _ in range(2, n + 1):
        prev, curr = curr, prev + curr

    return curr
~~~

Cách lặp này dùng \(O(n)\) thời gian và \(O(1)\) bộ nhớ phụ. Nó loại bỏ cây lời gọi đệ quy và không cần stack space tăng theo \(n\).

Memoization và lập trình động không làm thay đổi định nghĩa bài toán Fibonacci; chúng thay đổi cách các trạng thái con được tính và lưu lại để tránh giải lặp.

## 9. Nhiều nhánh đệ quy có chạy đồng thời không?

Một hàm có hai câu lệnh gọi đệ quy không có nghĩa hai lời gọi tự động chạy song song. Trong đoạn mã:

~~~python
left_result = solve(left)
right_result = solve(right)
return combine(left_result, right_result)
~~~

lời gọi **solve(left)** hoàn tất trước khi **solve(right)** bắt đầu. Đây là đệ quy nhiều nhánh nhưng thực thi tuần tự.

Muốn chạy hai nhánh đồng thời, chương trình phải dùng cơ chế song song hoặc bất đồng bộ phù hợp với môi trường, ví dụ tác vụ, thread, process hoặc primitive spawn/sync. Khi đó, ngoài tổng công việc, cần xét độ sâu phụ thuộc và chi phí giao tiếp, đồng bộ, lập lịch.

Trong mô hình song song, hai đại lượng thường dùng là:

- **Work \(W(n)\):** tổng số thao tác của tất cả nhánh.
- **Span \(S(n)\):** số bước trên đường phụ thuộc dài nhất nếu các thao tác độc lập được chạy đồng thời tối đa.

Với \(P\) bộ xử lý, thời gian không thể nhỏ hơn:

\[
T_P(n)\ge
\max\left(\frac{W(n)}{P},S(n)\right).
\]

Vì vậy, cây có nhiều nhánh tạo cơ hội song song hóa, nhưng không bảo đảm tăng tốc tuyến tính. Cần xét kích thước các nhánh, phần công việc tuần tự và chi phí điều phối.

## 10. Quy trình phân tích thuật toán một nhánh và nhiều nhánh

Khi gặp một thuật toán đệ quy, hãy làm theo trình tự:

1. **Xác định trường hợp cơ sở.** Điều kiện nào làm lời gọi dừng và chi phí ở đó là bao nhiêu?
2. **Đếm lời gọi con.** Mỗi lời gọi phát sinh một nhánh hay nhiều nhánh? Có nhánh nào chỉ xuất hiện khi điều kiện đúng?
3. **Xác định kích thước bài toán con.** Ghi rõ từng lời gọi nhận đầu vào kích thước bao nhiêu.
4. **Đếm công việc cục bộ.** Xác định \(g(n)\), tức các phép toán thực hiện ngoài lời gọi đệ quy.
5. **Lập hệ thức truy hồi.** Cộng chi phí của tất cả bài toán con và công việc tại lời gọi hiện tại.
6. **Xét bài toán con trùng lặp.** Nếu nhiều nhánh giải cùng một trạng thái, xem xét memoization hoặc lập trình động.
7. **Phân tích độ sâu và bộ nhớ.** Tìm đường đi sâu nhất, dung lượng mỗi khung và các vùng nhớ phụ.
8. **Kiểm tra cách thực thi.** Các nhánh được gọi tuần tự hay chạy song song? Môi trường có tối ưu hóa lời gọi đuôi không?
9. **Công bố rõ mô hình.** Tách thời gian, tổng số lời gọi, stack space, auxiliary space và nếu có thì work/span.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Một lời gọi có hai nhánh thì thời gian luôn là \(O(2^n)\). | Còn phụ thuộc kích thước bài toán con, số trạng thái khác nhau và công việc cục bộ. Duyệt cây có hai nhánh vẫn có thể là \(\Theta(n)\). |
| Nhiều lời gọi đệ quy đồng nghĩa chạy song song. | Các lời gọi thường được thực hiện tuần tự trừ khi có cơ chế thực thi đồng thời. |
| Tổng số lời gọi bằng số khung ngăn xếp cùng tồn tại. | Tổng lời gọi đếm toàn bộ cây; stack peak phụ thuộc đường đi sâu nhất và kích thước khung. |
| Fibonacci có số lời gọi hàm mũ nên stack space cũng hàm mũ. | Với thực thi tuần tự, độ sâu chỉ \(\Theta(n)\), nên stack space là \(\Theta(n)\) nếu mỗi khung \(O(1)\). |
| Có nhiều nhánh thì các bài toán con luôn độc lập và không trùng lặp. | Các nhánh có thể cùng giải một trạng thái, như Fibonacci trực tiếp; ghi nhớ kết quả giúp tránh tính lại. |
| Hệ thức truy hồi chỉ cần ghi số nhánh. | Phải ghi kích thước từng bài toán con và công việc tại lời gọi hiện tại. |
| Stack space là toàn bộ auxiliary space. | Auxiliary space còn gồm bộ đệm, bảng ghi nhớ, mảng phụ và các cấu trúc dữ liệu khác. |

Khi phân tích đệ quy, hãy nhìn vào cấu trúc lời gọi thay vì chỉ đếm số câu lệnh tự gọi. Một nhánh thường tạo chuỗi lời gọi; nhiều nhánh tạo cây lời gọi và tổng công việc có thể tăng nhanh, tuyến tính hoặc theo một bậc khác tùy cách phân rã. Hệ thức truy hồi mô tả tổng chi phí, còn đường đi sâu nhất và kích thước khung giúp xác định bộ nhớ. Cuối cùng, chỉ kết luận các nhánh chạy song song khi chương trình thực sự dùng cơ chế thực thi song song.
