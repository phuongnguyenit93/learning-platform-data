# Số lời gọi đệ quy khác với số khung ngăn xếp cùng tồn tại

Khi phân tích một thuật toán đệ quy, ta thường đếm số lần hàm được gọi. Con số này cho biết tổng lượng công việc do các lần gọi tạo ra, nhưng không trực tiếp cho biết thuật toán cần bao nhiêu bộ nhớ ngăn xếp. Bộ nhớ ngăn xếp phụ thuộc vào số lời gọi đang hoạt động cùng một thời điểm: lời gọi cha vẫn phải giữ khung của nó trong khi chờ lời gọi con hoàn tất. Vì vậy, một thuật toán có thể tạo ra rất nhiều lời gọi trong toàn bộ quá trình nhưng chỉ giữ một số ít khung trên ngăn xếp tại một thời điểm.

Bài học này thuộc chương **Không gian và cấp phát** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module học cách phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Việc đánh giá còn kết hợp cận dưới, độ khó, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Bài học tập trung phân biệt tổng số lần gọi đệ quy với số khung ngăn xếp đồng thời, từ đó phân tích đúng bộ nhớ ngăn xếp và tránh nhầm lẫn giữa công việc tích lũy với bộ nhớ cực đại đang được sử dụng.

## 1. Hai đại lượng cần phân biệt

Xét một hàm đệ quy chạy trên đầu vào kích thước \(n\). Ta cần theo dõi ít nhất hai đại lượng:

- **Tổng số lời gọi** \(C(n)\): số lần một lời gọi hàm được bắt đầu trong toàn bộ quá trình thực thi, thường tính cả lời gọi ban đầu và các lời gọi cơ sở.
- **Số khung ngăn xếp cực đại** \(D(n)\): số khung của các lời gọi đang hoạt động đồng thời tại thời điểm ngăn xếp sâu nhất.

Một lời gọi được xem là đang hoạt động từ khi bắt đầu thực thi hàm cho đến khi hàm trả về. Khi một hàm gọi hàm con, khung của hàm cha vẫn tồn tại vì nó cần tiếp tục công việc sau khi hàm con trả về. Do đó, nhiều khung có thể cùng tồn tại trên một đường đi đệ quy.

Nếu mỗi khung ngăn xếp chiếm một lượng bộ nhớ \(\Theta(1)\), bộ nhớ ngăn xếp cực đại là:

\[
S_{\mathrm{stack}}(n)=\Theta(D(n)).
\]

Nếu kích thước khung thứ \(i\) trên đường gọi hiện tại là \(s_i\), cần tính tổng kích thước các khung đang hoạt động:

\[
S_{\mathrm{stack}}(n)
=\max_{\text{thời điểm }t}
\sum_{\text{khung đang hoạt động tại }t}s_i.
\]

Vì vậy, độ sâu ngăn xếp và dung lượng ngăn xếp có cùng lớp tăng trưởng khi mỗi khung có kích thước hằng số. Nếu khung chứa mảng cục bộ hoặc vùng dữ liệu có kích thước phụ thuộc đầu vào, phải tính phần đó riêng.

### 1.1. Một ví dụ trực quan

Giả sử hàm A gọi B, B gọi C, rồi C trả về. Trong lúc C đang chạy, cả ba lời gọi đều còn hoạt động:

~~~text
A()
  B()
    C()
~~~

Tại thời điểm sâu nhất, ngăn xếp chứa các khung của A, B và C. Sau khi C trả về, khung C được gỡ bỏ; sau đó B có thể tiếp tục và trả về, rồi A mới kết thúc.

Một hàm có thể được gọi nhiều lần ở những thời điểm khác nhau. Các lời gọi đã trả về không còn chiếm khung ngăn xếp, dù chúng vẫn được tính vào tổng số lời gọi \(C(n)\).

### 1.2. Lời gọi cơ sở cũng là lời gọi

Khi đếm \(C(n)\), cần nêu rõ có tính các lần gọi đi đến điều kiện cơ sở hay không. Quy ước thông dụng là tính mọi lần hàm được vào, bao gồm lời gọi ban đầu và lời gọi cơ sở. Nếu bỏ các lời gọi cơ sở, tổng có thể thay đổi một lượng hoặc một hệ số; cần giữ một quy ước nhất quán khi lập truy hồi.

## 2. Cây đệ quy cho biết tổng số lời gọi và độ sâu

Một cách biểu diễn thuật toán đệ quy là cây lời gọi:

- Mỗi nút là một lần gọi hàm.
- Các nút con là những lời gọi được tạo ra trực tiếp bởi nút cha.
- Gốc là lời gọi ban đầu.
- Đường từ gốc đến một lá biểu diễn một chuỗi lời gọi lồng nhau.

Hai đặc trưng khác nhau của cây là:

1. **Số nút:** tổng số lần gọi trong toàn bộ quá trình.
2. **Chiều cao:** số nút lớn nhất trên một đường từ gốc đến lá, theo quy ước đếm nút hoặc cạnh đã chọn.

Số nút thường liên quan đến tổng công việc. Chiều cao thường liên quan đến số khung ngăn xếp đồng thời khi các lời gọi con được thực hiện tuần tự theo kiểu đệ quy thông thường.

Ví dụ, một cây có nhiều nhánh có thể có rất nhiều nút nhưng chiều cao nhỏ. Khi chương trình xử lý từng nhánh con lần lượt, nó hoàn tất một nhánh rồi mới xử lý nhánh kế tiếp; các khung của nhánh đã trả về được giải phóng trước khi nhánh kế tiếp đi sâu.

## 3. Ví dụ 1: đệ quy tuyến tính

Xét hàm tính giai thừa:

~~~text
factorial(n):
    if n <= 1:
        return 1
    return n * factorial(n - 1)
~~~

Với \(n\geq1\), chuỗi lời gọi là:

~~~text
factorial(n)
  factorial(n - 1)
    factorial(n - 2)
      ...
        factorial(1)
~~~

Hàm được gọi với các đối số \(n,n-1,\ldots,1\). Theo quy ước tính cả lời gọi ban đầu và lời gọi cơ sở:

\[
C(n)=n.
\]

Trong khi lời gọi sâu nhất factorial(1) đang chạy, tất cả lời gọi trước đó vẫn đang chờ kết quả. Số khung đồng thời cực đại cũng là:

\[
D(n)=n.
\]

Nếu mỗi khung có kích thước hằng số:

\[
S_{\mathrm{stack}}(n)=\Theta(n).
\]

Ở ví dụ này, tổng số lời gọi và số khung cực đại có cùng bậc tăng trưởng. Điều đó không đúng với mọi thuật toán đệ quy; đây chỉ là trường hợp mỗi lời gọi tạo đúng một lời gọi con sâu hơn.

## 4. Ví dụ 2: đệ quy nhị phân nhưng gọi con tuần tự

Xét hàm đệ quy chia bài toán thành hai nửa:

~~~text
solve(n):
    if n <= 1:
        return
    solve(floor(n / 2))
    solve(ceil(n / 2))
    combine()
~~~

Giả sử hai lời gọi con được thực hiện tuần tự: lời gọi thứ nhất phải trả về trước khi lời gọi thứ hai bắt đầu.

### 4.1. Tổng số lời gọi

Mỗi lời gọi không phải cơ sở tạo ra hai lời gọi con. Nếu kích thước chia đôi cân bằng và \(n\) là lũy thừa của 2, cây lời gọi có khoảng \(n\) lá, mỗi lá tương ứng một bài toán kích thước 1. Cây nhị phân đầy đủ có \(n\) lá có:

\[
2n-1
\]

nút. Vì vậy:

\[
C(n)=\Theta(n).
\]

### 4.2. Số khung cùng tồn tại

Trong lúc lời gọi con thứ nhất đi sâu, khung của lời gọi cha vẫn còn. Tuy nhiên, sau khi nhánh thứ nhất trả về, các khung thuộc nhánh đó được gỡ bỏ trước khi nhánh thứ hai bắt đầu.

Đường đi sâu nhất giảm kích thước theo hệ số 2:

\[
n,\frac n2,\frac n4,\ldots,1.
\]

Số mức là \(\Theta(\log n)\), nên:

\[
D(n)=\Theta(\log n).
\]

Với mỗi khung kích thước hằng số, bộ nhớ ngăn xếp là:

\[
S_{\mathrm{stack}}(n)=\Theta(\log n).
\]

Như vậy thuật toán có \(\Theta(n)\) lời gọi trong toàn bộ quá trình, nhưng chỉ cần \(\Theta(\log n)\) khung ngăn xếp cùng tồn tại tại thời điểm sâu nhất. Đây là ví dụ điển hình cho sự khác nhau giữa tổng số lời gọi và bộ nhớ ngăn xếp cực đại.

### 4.3. Vì sao hai nhánh không cùng nằm trên ngăn xếp?

Trong mô hình gọi hàm tuần tự, một lời gọi cha có thể gọi con thứ nhất, chờ nó trả về, rồi gọi con thứ hai. Tại thời điểm xử lý con thứ hai, khung của con thứ nhất đã được gỡ bỏ. Cây có hai con ở mỗi nút không đồng nghĩa cả hai khung con đều tồn tại đồng thời.

Nếu chương trình tạo hai tác vụ song song và giữ cả hai hoạt động cùng lúc, phân tích đồng thời sẽ khác. Phải biết mô hình thực thi trước khi suy ra bộ nhớ cực đại.

## 5. Ví dụ 3: Fibonacci đệ quy ngây thơ

Xét cách cài đặt trực tiếp:

~~~text
fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)
~~~

Mỗi lời gọi không phải cơ sở tạo hai lời gọi con. Nhiều lời gọi tính lại cùng một giá trị, nên cây lời gọi có số nút tăng theo hàm mũ.

### 5.1. Tổng số lời gọi

Gọi \(C(n)\) là tổng số lần gọi, tính cả các lời gọi cơ sở. Ta có:

\[
C(0)=C(1)=1,
\]

\[
C(n)=C(n-1)+C(n-2)+1.
\]

Truy hồi này cho:

\[
C(n)=\Theta(\varphi^n),
\]

trong đó:

\[
\varphi=\frac{1+\sqrt5}{2}
\]

là tỉ số vàng. Do đó, tổng số lời gọi tăng theo hàm mũ.

### 5.2. Số khung cùng tồn tại

Khi thực hiện fib(n - 1), lời gọi fib(n) vẫn đang chờ. Đường sâu nhất tiếp tục đi qua các lời gọi giảm đối số từng đơn vị:

\[
fib(n)\to fib(n-1)\to fib(n-2)\to\cdots\to fib(1).
\]

Độ sâu cực đại là \(\Theta(n)\). Vì mỗi khung có kích thước hằng số:

\[
S_{\mathrm{stack}}(n)=\Theta(n).
\]

Vì vậy:

| Đại lượng | Tốc độ tăng trưởng |
|---|---:|
| Tổng số lời gọi | \(\Theta(\varphi^n)\) |
| Khung ngăn xếp cực đại | \(\Theta(n)\) |
| Bộ nhớ ngăn xếp | \(\Theta(n)\) |

Thuật toán thực hiện số lời gọi theo hàm mũ nhưng không giữ tất cả các khung đó cùng lúc. Các nhánh được tính tuần tự; sau khi một lời gọi con trả về, khung của nó được giải phóng rồi nhánh còn lại mới tiếp tục.

## 6. Ví dụ 4: duyệt cây nhị phân

Xét phép duyệt cây theo thứ tự trước:

~~~text
preorder(node):
    if node == null:
        return
    visit(node)
    preorder(node.left)
    preorder(node.right)
~~~

Giả sử mỗi nút được thăm đúng một lần và mỗi con trỏ con, kể cả giá trị null, có thể tạo một lời gọi hàm.

Gọi \(N\) là số nút thật của cây. Tổng số lời gọi có thể là \(\Theta(N)\), vì mỗi nút thật được gọi một lần và số lời gọi đến con rỗng cũng không vượt quá bậc tuyến tính theo \(N\).

Gọi \(h\) là chiều cao cây theo số nút trên đường dài nhất từ gốc đến lá. Khi thuật toán đi sâu xuống một nhánh, các lời gọi tổ tiên vẫn đang hoạt động. Vì thế số khung cực đại là:

\[
D(N)=\Theta(h)
\]

theo quy ước tính cả lời gọi tại nút gốc và lá.

Với cây cân bằng:

\[
h=\Theta(\log N),
\]

nên ngăn xếp đệ quy là \(\Theta(\log N)\).

Với cây lệch thành một danh sách liên kết:

\[
h=\Theta(N),
\]

nên ngăn xếp đệ quy là \(\Theta(N)\).

Tổng số nút được thăm vẫn là \(\Theta(N)\) trong cả hai trường hợp. Hình dạng cây làm thay đổi độ sâu và bộ nhớ ngăn xếp, dù số lần thăm nút có cùng bậc.

## 7. Ví dụ 5: Merge sort

Merge sort chia mảng thành hai nửa, sắp xếp từng nửa rồi trộn kết quả:

~~~text
merge_sort(A):
    if length(A) <= 1:
        return A
    chia A thành L và R
    L_sorted = merge_sort(L)
    R_sorted = merge_sort(R)
    return merge(L_sorted, R_sorted)
~~~

Với cách chia gần cân bằng:

- Cây đệ quy có \(\Theta(n)\) nút nếu tính cả các lời gọi cơ sở.
- Đường đi từ gốc đến lá có \(\Theta(\log n)\) mức.
- Hai lời gọi con được thực hiện tuần tự trong cách cài đặt thông thường.

Vì vậy, tổng số lời gọi là:

\[
C(n)=\Theta(n),
\]

còn số khung ngăn xếp cực đại là:

\[
D(n)=\Theta(\log n).
\]

Nếu mỗi khung giữ một số biến và tham chiếu có kích thước hằng số, bộ nhớ ngăn xếp là \(\Theta(\log n)\).

Merge sort còn cần bộ nhớ phụ để trộn mảng, thường là \(\Theta(n)\). Phần bộ nhớ này không phải số khung ngăn xếp. Khi báo cáo bộ nhớ, cần tách:

- Bộ nhớ ngăn xếp: \(\Theta(\log n)\).
- Bộ nhớ phụ cho dữ liệu trộn: thường là \(\Theta(n)\).
- Tổng bộ nhớ phụ: \(\Theta(n)\), vì \(n\) chi phối \(\log n\).

Nếu một cài đặt cấp phát mảng tạm riêng ở nhiều mức đệ quy và giữ chúng cùng lúc, phải phân tích thời gian tồn tại và kích thước của từng vùng cấp phát. Không thể chỉ nhìn độ sâu ngăn xếp để kết luận toàn bộ bộ nhớ phụ.

## 8. Quan hệ giữa cây lời gọi, tổng công việc và độ sâu

Với đệ quy tuần tự, cây lời gọi cung cấp hai phép đo cơ bản:

\[
C(n)=\text{số nút của cây lời gọi},
\]

\[
D(n)=\text{độ sâu cực đại của cây lời gọi}.
\]

Tổng số lời gọi thường giúp xây dựng truy hồi cho thời gian. Độ sâu cực đại thường giúp xây dựng truy hồi cho bộ nhớ ngăn xếp.

Ví dụ, nếu mỗi lời gọi tạo \(b\) lời gọi con và quá trình dừng sau \(d\) mức, một cây đầy đủ có thể có số nút:

\[
1+b+b^2+\cdots+b^d
=\Theta(b^d)\quad(b>1),
\]

trong khi chiều cao chỉ là:

\[
\Theta(d).
\]

Với thực thi tuần tự, tổng số nút có thể tăng theo hàm mũ theo \(d\), còn số khung đồng thời chỉ tăng tuyến tính theo \(d\).

Không phải mọi cây lời gọi đều đầy đủ hoặc cân bằng. Có lời gọi chỉ tạo một con, có nhánh dừng sớm, hoặc số con phụ thuộc dữ liệu. Khi đó phải tính số nút và chiều cao từ cấu trúc thực tế hoặc từ các truy hồi riêng.

## 9. Truy hồi cho số lời gọi và truy hồi cho độ sâu

Một lỗi thường gặp là dùng cùng một truy hồi cho thời gian và bộ nhớ ngăn xếp. Hai đại lượng thường cần hai quan hệ khác nhau.

### 9.1. Truy hồi cho tổng số lời gọi

Nếu một lời gọi kích thước \(n\) tạo ra \(k\) lời gọi con có kích thước \(n_1,\ldots,n_k\), tổng số lời gọi có dạng:

\[
C(n)=1+\sum_{i=1}^{k}C(n_i),
\]

trong đó số 1 tính lời gọi hiện tại. Điều kiện cơ sở có \(C(n)=1\) nếu lời gọi đó không tạo lời gọi con.

Đây là truy hồi theo số nút của cây lời gọi. Nếu mỗi lời gọi còn làm công việc ngoài đệ quy, thời gian tổng cần cộng chi phí cục bộ:

\[
T(n)=c(n)+\sum_{i=1}^{k}T(n_i).
\]

### 9.2. Truy hồi cho độ sâu ngăn xếp

Trong thực thi tuần tự, các lời gọi con được xử lý từng lời gọi một. Độ sâu cực đại theo một lời gọi con sâu nhất có dạng:

\[
D(n)=1+\max_{1\leq i\leq k}D(n_i),
\]

với \(D(n)=1\) ở lời gọi cơ sở nếu tính khung của chính lời gọi đó.

Phép cộng dùng cho tổng số nút; phép cực đại dùng cho đường sâu nhất. Đây là khác biệt cốt lõi giữa truy hồi thời gian và truy hồi độ sâu ngăn xếp.

### 9.3. Ví dụ chia đôi hai nhánh

Với:

\[
C(n)=1+2C(n/2),
\]

ta có \(C(n)=\Theta(n)\) trong trường hợp chia đến kích thước 1.

Trong khi đó:

\[
D(n)=1+D(n/2),
\]

nên \(D(n)=\Theta(\log n)\).

Hai truy hồi khác nhau vì tổng công việc cộng cả hai cây con, còn độ sâu chỉ đi theo một cây con sâu nhất tại một thời điểm khi xử lý tuần tự.

## 10. Kích thước khung và bộ nhớ ngăn xếp

Không phải mọi khung ngăn xếp đều có cùng kích thước. Một khung có thể chứa:

- Địa chỉ hoặc thông tin để tiếp tục sau khi lời gọi con trả về.
- Tham số và biến cục bộ.
- Giá trị tạm, thanh ghi được lưu hoặc thông tin quản lý ngoại lệ.
- Vùng dữ liệu cục bộ có kích thước phụ thuộc đầu vào, nếu ngôn ngữ và cách cài đặt hỗ trợ.

Trong mô hình phân tích cơ bản, ta thường giả sử mỗi khung có kích thước hằng số \(s\). Khi độ sâu cực đại là \(D(n)\):

\[
S_{\mathrm{stack}}(n)=\Theta(sD(n))=\Theta(D(n)).
\]

Nếu kích thước khung ở mức \(i\) là \(s_i(n)\), cần cộng trên đường gọi đang hoạt động:

\[
S_{\mathrm{stack}}(n)
=\max_{\text{đường gọi đang hoạt động}}
\sum_i s_i(n).
\]

Ví dụ, nếu mỗi lời gọi ở mức \(i\) tạo một mảng cục bộ \(i\) phần tử và giữ mảng đó cho đến khi lời gọi trả về, bộ nhớ ngăn xếp có thể là tổng kích thước của các mảng trên đường gọi, không chỉ là số mức.

## 11. Phân biệt ngăn xếp với vùng nhớ được cấp phát

Một hàm đệ quy có thể tạo đối tượng hoặc mảng trên heap. Dữ liệu heap có thời gian tồn tại theo quy tắc quản lý bộ nhớ, không nhất thiết trùng với thời gian tồn tại của khung ngăn xếp.

Ví dụ:

~~~text
recursive(n):
    if n == 0:
        return
    buffer = allocate_array(n)
    recursive(n - 1)
    use(buffer)
    free(buffer)
~~~

Trong ví dụ này, lời gọi cha giữ buffer trong khi lời gọi con chạy. Vì thế các vùng mảng của nhiều mức có thể cùng tồn tại. Nếu mỗi mảng có kích thước tỉ lệ với đối số hiện tại, tổng heap đang sống trên đường đệ quy có thể là:

\[
n+(n-1)+\cdots+1=\Theta(n^2).
\]

Độ sâu ngăn xếp chỉ là \(\Theta(n)\) với khung hằng số, nhưng tổng bộ nhớ phụ có thể là \(\Theta(n^2)\) do các mảng heap còn sống. Nếu vùng nhớ được giải phóng trước khi gọi đệ quy, hoặc dữ liệu được tái sử dụng, kết quả có thể khác.

Do đó, khi phân tích bộ nhớ một thuật toán đệ quy, hãy phân biệt:

1. Bộ nhớ cho các khung gọi đang hoạt động.
2. Dữ liệu cục bộ được lưu trong các khung.
3. Đối tượng và mảng được cấp phát trên heap.
4. Bộ nhớ đầu vào và đầu ra.
5. Bộ nhớ dùng chung hoặc vùng đệm được tái sử dụng.

Tổng bộ nhớ phụ là cực đại theo thời gian của tổng các vùng còn sống, chứ không phải tổng số byte đã từng được cấp phát trong suốt quá trình chạy.

## 12. Lời gọi tuần tự và lời gọi song song

Các kết luận về độ sâu cây lời gọi ở trên giả định lời gọi con được thực hiện tuần tự theo ngữ nghĩa hàm thông thường.

Nếu chương trình tạo các tác vụ đệ quy song song, nhiều nhánh con có thể cùng hoạt động. Khi đó:

- Tổng số lời gọi vẫn là số nút của cây công việc.
- Độ sâu phụ thuộc đường đi dài nhất.
- Số tác vụ hoặc khung đồng thời còn phụ thuộc lịch thực thi, số bộ xử lý, hàng đợi công việc và cơ chế tạo tác vụ.

Ví dụ, một thuật toán chia đôi tạo hai tác vụ con cùng lúc. Nếu hệ thống giữ cả hai tác vụ chưa hoàn tất, số khung hoặc trạng thái tác vụ đang sống có thể lớn hơn độ sâu một đường gọi tuần tự. Một bộ lập lịch có thể giới hạn số tác vụ hoạt động bằng cách dùng hàng đợi hoặc thực hiện một nhánh tuần tự, nhưng cần mô hình cụ thể để chứng minh.

Trong phân tích song song, thường tách:

- **Work \(W(n)\):** tổng công việc của tất cả tác vụ.
- **Span \(D(n)\):** độ dài đường phụ thuộc dài nhất.
- **Space:** bộ nhớ cực đại cần cho các tác vụ và dữ liệu đang sống theo lịch thực thi.

Span có thể giống độ sâu cây đệ quy về bậc tăng trưởng trong một số thuật toán, nhưng không tự động bằng số khung ngăn xếp thực tế.

## 13. Tối ưu hóa lời gọi đuôi

Một lời gọi đệ quy là lời gọi đuôi khi hàm không còn công việc nào phải thực hiện sau khi lời gọi đó trả về. Ví dụ:

~~~text
sum_to(n, acc):
    if n == 0:
        return acc
    return sum_to(n - 1, acc + n)
~~~

Lời gọi sum_to(n - 1, ...) là thao tác cuối cùng của nhánh thực thi. Một số ngôn ngữ hoặc trình biên dịch có thể tối ưu lời gọi đuôi bằng cách tái sử dụng khung hiện tại thay vì tạo khung mới.

Nếu tối ưu này được áp dụng, một đệ quy đuôi có thể dùng \(O(1)\) bộ nhớ ngăn xếp dù số lần gọi theo mô hình logic là \(\Theta(n)\). Nếu không có tối ưu lời gọi đuôi, số khung cùng tồn tại có thể là \(\Theta(n)\).

Không phải ngôn ngữ nào cũng bảo đảm tối ưu lời gọi đuôi, và không phải lời gọi đệ quy nào cũng là lời gọi đuôi. Chẳng hạn:

~~~text
factorial(n):
    if n <= 1:
        return 1
    return n * factorial(n - 1)
~~~

Sau khi lời gọi con trả về, hàm cha còn phải nhân với \(n\). Vì vậy lời gọi đệ quy không ở vị trí đuôi theo cách viết này; các khung cha cần giữ trạng thái để tiếp tục.

Khi phân tích thuật toán độc lập với trình biên dịch, nên nêu rõ giả định về tối ưu lời gọi đuôi. Không tự động giảm bộ nhớ ngăn xếp chỉ vì mã nguồn có cú pháp return trước lời gọi.

## 14. Đệ quy có nhớ kết quả và ảnh hưởng đến số lời gọi

Memoization lưu kết quả đã tính để tránh giải lại cùng một bài toán con. Với Fibonacci:

~~~text
fib(n):
    if n <= 1:
        return n
    if memo[n] exists:
        return memo[n]
    memo[n] = fib(n - 1) + fib(n - 2)
    return memo[n]
~~~

Nếu mỗi giá trị \(0,1,\ldots,n\) chỉ được tính mới một lần, tổng số lời gọi thực hiện công việc mới giảm từ cấp số mũ xuống \(O(n)\), cộng các lần tra cứu cache cũng được kiểm soát theo số cạnh trong đồ thị phụ thuộc.

Độ sâu đệ quy vẫn có thể là \(\Theta(n)\), vì đường gọi đầu tiên có thể đi từ fib(n) xuống fib(n-1), rồi tiếp tục giảm từng đơn vị trước khi các kết quả được lưu đầy đủ.

Vì vậy memoization có thể làm giảm mạnh tổng số lời gọi cần tính lại mà không nhất thiết làm giảm độ sâu ngăn xếp. Nếu muốn giảm cả độ sâu, có thể chuyển sang cách tính lặp từ dưới lên:

~~~text
fib_iterative(n):
    if n <= 1:
        return n
    a = 0
    b = 1
    for i = 2 to n:
        c = a + b
        a = b
        b = c
    return b
~~~

Cách lặp này có thời gian \(\Theta(n)\) và dùng \(O(1)\) bộ nhớ phụ nếu chỉ giữ hai giá trị trước đó.

## 15. Tổng số lần cấp phát không phải bộ nhớ cực đại

Một chương trình có thể cấp phát và giải phóng nhiều đối tượng trong suốt quá trình chạy. Tổng số byte đã cấp phát cộng dồn là một đại lượng đo lượng cấp phát tích lũy, không phải dung lượng bộ nhớ cần có cùng lúc.

Ví dụ, một thuật toán tạo một mảng tạm kích thước \(n\), dùng xong rồi giải phóng, sau đó tạo mảng khác kích thước \(n\). Tổng lượng cấp phát trong cả quá trình có thể là \(2n\) phần tử, nhưng hai mảng không nhất thiết cùng tồn tại. Bộ nhớ cực đại có thể chỉ là \(\Theta(n)\), không phải \(\Theta(2n)\) theo nghĩa dung lượng đồng thời — cả hai biểu thức vẫn cùng bậc, nhưng khác ý nghĩa đo lường.

Trong đệ quy, mỗi lời gọi có thể tạo dữ liệu tạm. Cần xác định dữ liệu đó được giải phóng trước hay sau lời gọi con. Nếu cha giữ dữ liệu trong khi con chạy, các vùng nhớ có thể chồng lấp thời gian sống; nếu giải phóng trước khi gọi con, chúng không cộng dồn trên đường sâu.

## 16. Đo lường trong chương trình thực tế

Để kiểm chứng mô hình lý thuyết, có thể đo riêng:

- Tổng số lần hàm được vào.
- Độ sâu đệ quy cực đại.
- Kích thước khung hoặc mức dùng stack nếu công cụ hỗ trợ.
- Số byte heap đang sống và đỉnh heap.
- Tổng lượng cấp phát tích lũy.
- Thời gian thực thi và chi phí của bộ thu gom rác nếu có.

Một bộ đếm lời gọi có thể tăng mỗi khi vào hàm, nhưng không tự cho biết độ sâu. Để đo độ sâu, có thể tăng bộ đếm khi vào hàm và giảm khi thoát:

~~~text
depth = 0
max_depth = 0
calls = 0

recursive_function(x):
    calls = calls + 1
    depth = depth + 1
    max_depth = max(max_depth, depth)
    ...
    depth = depth - 1
~~~

Trong chương trình có nhiều luồng hoặc tác vụ song song, các biến đo đếm cần đồng bộ hoặc được quản lý riêng theo luồng. Một bộ đếm toàn cục không đồng bộ có thể bị tranh chấp dữ liệu hoặc ghi nhận sai độ sâu.

Đo thực nghiệm có giới hạn: bộ đếm và thao tác ghi log làm tăng chi phí; trình biên dịch có thể inline, loại bỏ lời gọi hoặc tối ưu đệ quy; giới hạn stack thay đổi theo hệ điều hành và runtime. Vì vậy, số đo nên được dùng để kiểm tra giả định và xu hướng, kết hợp với phân tích cấu trúc thuật toán.

## 17. Bảng so sánh các ví dụ

Giả sử các khung có kích thước hằng số và lời gọi con được thực hiện tuần tự:

| Thuật toán | Tổng số lời gọi | Số khung cực đại | Bộ nhớ ngăn xếp |
|---|---:|---:|---:|
| Đệ quy tuyến tính giảm 1 | \(\Theta(n)\) | \(\Theta(n)\) | \(\Theta(n)\) |
| Chia đôi hai nhánh cân bằng | \(\Theta(n)\) | \(\Theta(\log n)\) | \(\Theta(\log n)\) |
| Fibonacci đệ quy ngây thơ | \(\Theta(\varphi^n)\) | \(\Theta(n)\) | \(\Theta(n)\) |
| Duyệt cây có \(N\) nút, chiều cao \(h\) | \(\Theta(N)\) | \(\Theta(h)\) | \(\Theta(h)\) |
| Merge sort | \(\Theta(n)\) | \(\Theta(\log n)\) | \(\Theta(\log n)\) |
| Fibonacci memoization đệ quy | \(O(n)\) lời gọi tính mới và các lần tra cứu | \(\Theta(n)\) trong cách đi sâu giảm 1 | \(\Theta(n)\) |

Bảng chỉ mô tả bộ nhớ ngăn xếp với khung hằng số. Nó không bao gồm mảng phụ, cache memoization, dữ liệu heap, bộ nhớ đầu vào hoặc đầu ra. Các chi tiết này phải được cộng riêng khi phân tích tổng bộ nhớ.

## 18. Quy trình phân tích bộ nhớ cho thuật toán đệ quy

Khi gặp một thuật toán đệ quy, hãy tiến hành theo các bước:

1. **Xác định lời gọi:** ghi rõ lời gọi ban đầu, điều kiện cơ sở và các lời gọi con được tạo ra.
2. **Đếm tổng số lời gọi:** lập truy hồi cộng số lời gọi hiện tại với tổng của các lời gọi con.
3. **Xác định thứ tự thực thi:** các lời gọi con chạy tuần tự hay được tạo thành tác vụ song song?
4. **Tìm đường sâu nhất:** xác định chuỗi lời gọi lồng nhau dài nhất; đây là cơ sở cho số khung đồng thời trong mô hình tuần tự.
5. **Lập truy hồi độ sâu:** dùng \(1+\max\) độ sâu các lời gọi con, không dùng tổng số lời gọi.
6. **Đánh giá kích thước mỗi khung:** xem tham số, biến cục bộ, mảng cục bộ và trạng thái cần giữ sau khi lời gọi con trả về.
7. **Tách heap và stack:** tính riêng các đối tượng được cấp phát, thời gian sống và vùng dữ liệu còn được tham chiếu.
8. **Kiểm tra tối ưu của runtime:** nếu dựa vào tail-call optimization hoặc tối ưu khác, nêu rõ giả định và môi trường.
9. **Báo cáo cả hai đại lượng:** nêu tổng số lời gọi, độ sâu cực đại, bộ nhớ ngăn xếp và các vùng nhớ phụ riêng biệt.
10. **Kiểm tra bằng đo lường khi cần:** đo số lời gọi, độ sâu và đỉnh bộ nhớ trên các đầu vào đại diện, nhưng không thay thế chứng minh tiệm cận.

## 19. Những lỗi thường gặp

- **Đồng nhất tổng số lời gọi với số khung ngăn xếp:** lời gọi đã trả về không còn chiếm khung; chỉ các lời gọi đang hoạt động cùng lúc mới được tính vào đỉnh stack.
- **Dùng số nút của cây làm bộ nhớ stack:** số nút mô tả tổng lời gọi; chiều cao mới mô tả độ sâu của một đường gọi.
- **Cộng số khung của hai nhánh tuần tự:** nhánh thứ nhất đã trả về và được gỡ khỏi stack trước khi nhánh thứ hai đi sâu.
- **Quên khung cha vẫn tồn tại:** khi chờ lời gọi con, lời gọi cha vẫn giữ khung và trạng thái cần tiếp tục.
- **Coi mọi cây nhị phân có độ sâu \(\log n\):** cây lệch có thể có chiều cao \(\Theta(n)\).
- **Coi memoization tự động giảm độ sâu:** lưu kết quả giảm tính toán lặp lại, nhưng đường gọi đầu tiên vẫn có thể sâu tuyến tính.
- **Gộp heap vào stack:** mảng và đối tượng cấp phát động có thời gian sống riêng, phải tính theo vùng nhớ và thời điểm giải phóng.
- **Giả định lời gọi đuôi luôn được tối ưu:** runtime có thể không hỗ trợ hoặc không áp dụng tối ưu đó.
- **Dùng trung bình số lời gọi để suy ra bộ nhớ cực đại:** đỉnh bộ nhớ phụ thuộc thời điểm nhiều khung và vùng dữ liệu cùng tồn tại.
- **Bỏ qua thực thi song song:** các nhánh cùng hoạt động có thể làm tăng số trạng thái đồng thời; cần mô hình lịch thực thi.

## 20. Tự kiểm tra

**Câu 1.** Tổng số lời gọi đệ quy và số khung ngăn xếp cực đại khác nhau ở điểm nào?

**Đáp án:** Tổng số lời gọi đếm mọi lần hàm được vào trong toàn bộ quá trình. Số khung cực đại đếm số lời gọi còn hoạt động đồng thời tại thời điểm sâu nhất.

**Câu 2.** Một hàm đệ quy tuyến tính gọi f(n-1) cho đến f(1). Tổng số lời gọi và độ sâu ngăn xếp là bao nhiêu?

**Đáp án:** Cả hai đều là \(\Theta(n)\), nếu tính lời gọi ban đầu và lời gọi cơ sở, vì mỗi lời gọi chờ lời gọi kế tiếp trả về.

**Câu 3.** Một thuật toán chia đôi thành hai bài toán con bằng nhau và xử lý tuần tự. Nếu tổng số lời gọi là \(\Theta(n)\), độ sâu ngăn xếp có thể là bao nhiêu?

**Đáp án:** \(\Theta(\log n)\), vì mỗi mức giảm kích thước bài toán theo hệ số 2 và chỉ một nhánh con nằm trên đường gọi đang hoạt động tại một thời điểm.

**Câu 4.** Vì sao Fibonacci đệ quy ngây thơ có số lời gọi hàm mũ nhưng stack chỉ tuyến tính?

**Đáp án:** Các nhánh được xử lý tuần tự, nên tổng số nút của cây lời gọi tăng theo hàm mũ nhưng đường sâu nhất chỉ có \(\Theta(n)\) mức. Các nhánh đã hoàn tất được gỡ khỏi stack trước khi nhánh tiếp theo được xử lý.

**Câu 5.** Duyệt cây có \(N\) nút và chiều cao \(h\) bằng đệ quy cần bao nhiêu bộ nhớ ngăn xếp?

**Đáp án:** \(\Theta(h)\) nếu mỗi khung có kích thước hằng số. Tổng số lời gọi là \(\Theta(N)\), nhưng stack phụ thuộc chiều cao.

**Câu 6.** Trong merge sort, vì sao bộ nhớ ngăn xếp \(\Theta(\log n)\) nhưng bộ nhớ phụ tổng thể thường là \(\Theta(n)\)?

**Đáp án:** Độ sâu lời gọi là \(\Theta(\log n)\), còn vùng dữ liệu tạm dùng để trộn có thể cần \(\Theta(n)\) phần tử. Hai loại bộ nhớ phải được phân tích riêng.

**Câu 7.** Memoization có luôn làm giảm độ sâu đệ quy không?

**Đáp án:** Không. Nó giảm số lần tính lại các bài toán con, nhưng đường gọi đầu tiên vẫn có thể đi sâu tuyến tính. Muốn tránh stack sâu có thể dùng cách tính lặp từ dưới lên.

**Câu 8.** Khi nào hai nhánh đệ quy có thể cùng làm tăng bộ nhớ trạng thái đồng thời?

**Đáp án:** Khi chương trình tạo hoặc chạy các nhánh song song và giữ nhiều tác vụ chưa hoàn tất cùng lúc. Khi đó phải phân tích lịch thực thi, số tác vụ đồng thời và dữ liệu đang sống, không chỉ chiều cao cây tuần tự.

## Kết luận

Tổng số lời gọi đệ quy đo số lần hàm được thực hiện trong toàn bộ quá trình, còn số khung ngăn xếp cực đại đo số lời gọi đang hoạt động cùng lúc. Với đệ quy tuần tự, tổng lời gọi tương ứng với số nút của cây lời gọi, trong khi độ sâu ngăn xếp tương ứng với đường gốc đến lá sâu nhất. Vì vậy, chia đôi hai nhánh có thể tạo \(\Theta(n)\) lời gọi nhưng chỉ cần \(\Theta(\log n)\) khung; Fibonacci ngây thơ có số lời gọi hàm mũ nhưng stack tuyến tính. Khi tính bộ nhớ, cần cộng kích thước các khung đang sống và tách riêng heap, mảng phụ, đầu vào, đầu ra cũng như tác vụ song song. Phân biệt đúng các đại lượng này giúp đánh giá cả thời gian lẫn bộ nhớ mà không nhầm tổng công việc tích lũy với dung lượng cực đại cần có.
