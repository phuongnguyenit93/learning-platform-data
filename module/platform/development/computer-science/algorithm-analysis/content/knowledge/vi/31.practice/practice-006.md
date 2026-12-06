# Tính thời gian cùng bộ nhớ cho thuật toán đệ quy

Phân tích một thuật toán đệ quy cần trả lời đồng thời hai câu hỏi: thuật toán thực hiện bao nhiêu công việc và tại một thời điểm nó phải giữ bao nhiêu dữ liệu còn sống trong bộ nhớ. Hai đại lượng này có liên quan nhưng không thể suy ra trực tiếp từ nhau.

Thời gian thường được mô hình hóa bằng hệ thức truy hồi cộng chi phí của các lời gọi con. Bộ nhớ cần được tách thành ít nhất ba phần: bộ nhớ ngăn xếp cho các lời gọi đang hoạt động, bộ nhớ heap được cấp phát và còn được giữ, và tổng lượng bộ nhớ đã cấp phát trong suốt quá trình chạy. Tổng lượng cấp phát có thể rất lớn dù bộ nhớ đỉnh nhỏ; ngược lại, một thuật toán có ít phép tính vẫn có thể giữ nhiều mảng trung gian cùng lúc.

Ví dụ, Fibonacci đệ quy ngây thơ có số lời gọi tăng theo hàm mũ, nhưng độ sâu ngăn xếp chỉ tăng tuyến tính theo \(n\). Merge Sort có thời gian \(\Theta(n\log n)\), độ sâu ngăn xếp \(\Theta(\log n)\), đồng thời cần bộ nhớ phụ phụ thuộc vào cách cài đặt vùng đệm và quản lý kết quả của các lời gọi con. Vì vậy, chỉ ghi “đệ quy sâu \(O(\log n)\)” chưa đủ để kết luận tổng bộ nhớ là \(O(\log n)\).

Bài học này xây dựng một phương pháp phân tích song song thời gian và bộ nhớ: xác định cây lời gọi, lập truy hồi thời gian, tìm đường đi sâu nhất để tính stack depth, theo dõi dữ liệu còn sống để tính peak memory, phân biệt cấp phát tích lũy với bộ nhớ đỉnh, rồi kiểm tra ảnh hưởng của memoization, chia để trị, tail recursion và đệ quy song song. Các ví dụ và bài tập cho thấy cách ghi rõ giả định về thứ tự thực thi, kích thước frame, cấp phát heap và việc tái sử dụng bộ nhớ.

Bài học thuộc chương **Thực hành tổng hợp** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Khi phân tích đệ quy, cần kết hợp số lời gọi, chi phí mỗi lời gọi, độ sâu ngăn xếp, dữ liệu còn sống và cách đo thực tế. Không có ghi chú bổ sung cho bài học này.

## 1. Phân biệt các đại lượng cần phân tích

Khi một hàm gọi chính nó, mỗi lời gọi có một trạng thái riêng: tham số, biến cục bộ, địa chỉ quay về và dữ liệu quản lý thực thi. Các trạng thái này thường được lưu trong call stack hoặc một cấu trúc tương đương do runtime quản lý.

Bên cạnh đó, hàm có thể cấp phát mảng, node, đối tượng hoặc buffer trên heap. Một số dữ liệu được giải phóng ngay khi lời gọi kết thúc; một số được trả về cho lời gọi cha và tiếp tục tồn tại.

| Đại lượng | Ý nghĩa | Câu hỏi |
|---|---|---|
| Thời gian \(T(n)\) | Tổng công việc thực hiện | Có bao nhiêu phép toán/lời gọi? |
| Work \(W(n)\) | Tổng công việc của mọi nhánh | Tổng số nút trong cây lời gọi là bao nhiêu? |
| Độ sâu \(D(n)\) | Số lời gọi đồng thời trên đường sâu nhất | Stack có thể sâu đến đâu? |
| Stack memory | Bộ nhớ của các frame đang hoạt động | Có bao nhiêu frame cùng tồn tại? |
| Heap live memory | Dữ liệu heap còn được tham chiếu tại một thời điểm | Có bao nhiêu dữ liệu cùng còn sống? |
| Peak memory \(P(n)\) | Bộ nhớ đồng thời lớn nhất trong lúc chạy | Đỉnh sử dụng bộ nhớ là bao nhiêu? |
| Cumulative allocation \(A(n)\) | Tổng byte đã cấp phát qua toàn bộ lần chạy | Allocator đã cấp bao nhiêu byte? |

### 1.1. Tổng work không phải độ sâu

Một cây đệ quy có thể có rất nhiều nút nhưng chỉ có một đường đi dài vừa phải.

Ví dụ Fibonacci ngây thơ gọi hai nhánh ở hầu hết các mức. Số lời gọi tăng theo hàm mũ, nhưng tại một thời điểm chỉ một nhánh được thực thi nếu chương trình chạy tuần tự. Các nhánh còn lại chờ lời gọi hiện tại kết thúc.

Vì vậy:

- Tổng work đếm tất cả các lời gọi.
- Độ sâu đếm số lời gọi đồng thời trên một đường đi.
- Stack memory thường tỷ lệ với độ sâu nếu kích thước frame bị chặn.
- Peak heap memory phụ thuộc các đối tượng nào cùng còn sống.

### 1.2. Tổng cấp phát không phải peak memory

Giả sử mỗi lời gọi tạo một buffer 1 KB rồi giải phóng trước khi quay về. Một triệu lời gọi có thể tạo tổng cộng khoảng 1 GB allocation, nhưng nếu mỗi buffer không chồng lấn về thời gian sống thì peak heap có thể gần 1 KB cộng overhead.

Ngược lại, nếu mỗi lời gọi cha giữ buffer trong khi gọi con, nhiều buffer có thể cùng còn sống. Khi đó peak memory có thể tăng theo độ sâu hoặc theo tổng kích thước các nhánh đang hoạt động.

### 1.3. Phạm vi bộ nhớ

Khi báo cáo, hãy nêu rõ đang tính:

- Chỉ stack của thuật toán.
- Stack cộng heap phụ do thuật toán tạo.
- Toàn bộ tiến trình, bao gồm runtime và thư viện.
- Bộ nhớ vật lý resident (RSS).
- Bộ nhớ đỉnh của toàn hệ thống hoặc của từng worker.

Các phạm vi này không thể thay thế lẫn nhau.

## 2. Mô hình cây lời gọi

Cây lời gọi (recursion tree) biểu diễn mỗi lần gọi hàm thành một nút. Cạnh từ nút cha tới nút con biểu diễn một lời gọi đệ quy được thực hiện bởi cha.

~~~text
             F(n)
           /      \
       F(n-1)    F(n-2)
       /   \        |
   ...     ...     ...
~~~

Mỗi nút có thể mang theo kích thước bài toán, chi phí ngoài lời gọi con, số byte frame, các đối tượng được cấp phát, thời điểm bắt đầu/kết thúc và thứ tự thực thi các lời gọi con.

### 2.1. Đếm nút để phân tích thời gian

Nếu mỗi nút có chi phí \(\Theta(1)\), tổng thời gian có thể cùng bậc với số nút của cây. Nếu nút kích thước \(m\) tốn \(g(m)\), cần cộng chi phí ở tất cả nút:

\[
T(n)=\sum_{v\in\text{call tree}}g(size(v)).
\]

Đây là mô tả tổng quát; hệ thức truy hồi thường giúp tính tổng hiệu quả hơn.

### 2.2. Tìm đường đi sâu nhất để phân tích stack

Độ sâu là số nút tối đa trên một đường từ gốc tới lá:

\[
D(n)=\max_{\text{root-to-leaf path}}\text{number of frames on path}.
\]

Nếu mỗi frame chiếm tối đa \(c_f\) byte và runtime dùng stack tuyến tính theo các frame đang hoạt động, ta có xấp xỉ:

\[
S_{\mathrm{stack}}(n)=\Theta(c_fD(n)).
\]

Nếu \(c_f\) là hằng số, stack memory là \(\Theta(D(n))\). Nếu frame chứa vùng cục bộ kích thước phụ thuộc \(n\), phải cộng kích thước thực tế của từng frame trên đường đi.

### 2.3. Cây không cân bằng

Nếu một lời gọi sinh ra các bài toán con kích thước khác nhau \(n_1,\ldots,n_k\), độ sâu không phải tổng độ sâu các nhánh. Với thực thi tuần tự:

\[
D(n)=1+\max_iD(n_i).
\]

Dấu max xuất hiện vì các nhánh được chạy lần lượt; tại một thời điểm, chỉ nhánh hiện tại nằm sâu dưới frame cha.

### 2.4. Số nhánh và số lời gọi đồng thời

Số nhánh cho biết work. Số nhánh được chạy đồng thời mới ảnh hưởng số frame và dữ liệu sống cùng lúc.

Với đệ quy song song, nhiều nhánh có thể hoạt động cùng lúc. Khi đó stack, heap và tổng số worker có thể lớn hơn đáng kể so với phiên bản tuần tự.

## 3. Lập truy hồi thời gian

Với mỗi hàm đệ quy, hãy xác định chi phí ngoài lời gọi con, số lời gọi con, kích thước từng bài toán con, điều kiện dừng và chi phí xử lý kết quả sau khi lời gọi con hoàn tất.

Một truy hồi tổng quát có dạng:

\[
T(n)=g(n)+\sum_{i=1}^{k}T(n_i),
\]

với \(g(n)\) là chi phí tại lời gọi hiện tại và \(n_i\) là kích thước bài toán con.

### 3.1. Một lời gọi con

Ví dụ tìm kiếm nhị phân:

\[
T(n)=T(n/2)+\Theta(1).
\]

Số mức giảm kích thước từ \(n\) xuống 1 là \(\Theta(\log n)\), do đó:

\[
T(n)=\Theta(\log n).
\]

### 3.2. Hai lời gọi con bằng nhau

Ví dụ Merge Sort:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Mỗi mức có tổng công việc \(\Theta(n)\), có \(\Theta(\log n)\) mức:

\[
T(n)=\Theta(n\log n).
\]

### 3.3. Hai lời gọi con có kích thước giảm một đơn vị

Fibonacci ngây thơ:

\[
T(n)=T(n-1)+T(n-2)+\Theta(1).
\]

Số lời gọi tăng theo hàm mũ, với nghiệm có bậc \(\Theta(\varphi^n)\), trong đó \(\varphi=(1+\sqrt5)/2\). Một cận đơn giản thường dùng là \(O(2^n)\).

### 3.4. Không quên chi phí ngoài lời gọi

Một hàm có thể gọi đệ quy một lần nhưng vẫn mất nhiều thời gian trong mỗi frame.

~~~text
PROCESS(A, n):
    if n <= 1:
        return

    scan all n elements of A
    PROCESS(A, n / 2)
~~~

Truy hồi:

\[
T(n)=T(n/2)+\Theta(n)=\Theta(n).
\]

Nếu chỉ đếm độ sâu \(\Theta(\log n)\), ta sẽ đánh giá thiếu thời gian.

## 4. Truy hồi độ sâu ngăn xếp

Độ sâu được tính bằng số lời gọi đang hoạt động, không phải tổng số lời gọi.

Với một nhánh con duy nhất có kích thước \(n/b\):

\[
D(n)=D(n/b)+1,\qquad D(1)=1.
\]

Suy ra:

\[
D(n)=\Theta(\log_b n).
\]

Với hai nhánh được thực thi tuần tự:

~~~text
F(n):
    if n <= 1:
        return

    F(n / 2)
    F(n / 2)
~~~

Ta có:

\[
D(n)=1+D(n/2)=\Theta(\log n),
\]

không phải \(2D(n/2)\). Sau khi nhánh thứ nhất kết thúc, frame của nhánh đó được tháo khỏi stack trước khi nhánh thứ hai bắt đầu.

### 4.1. Một nhánh tuyến tính

~~~text
COUNTDOWN(n):
    if n == 0:
        return

    COUNTDOWN(n - 1)
~~~

\[
D(n)=D(n-1)+1=\Theta(n).
\]

Nếu mỗi frame có kích thước hằng số, stack memory là \(\Theta(n)\).

### 4.2. Đệ quy đuôi

~~~text
COUNTDOWN(n):
    if n == 0:
        return

    COUNTDOWN(n - 1)
~~~

Lời gọi đệ quy là thao tác cuối cùng của hàm, nên về mặt cấu trúc đây là tail recursion. Một số compiler/runtime có thể biến nó thành vòng lặp và giữ stack \(O(1)\), nhưng tối ưu tail-call không được bảo đảm trong mọi ngôn ngữ hoặc cấu hình.

Nếu không có tail-call optimization, độ sâu vẫn là \(\Theta(n)\). Phân tích phải dựa trên môi trường thực thi được xác định, không tự giả định runtime sẽ tối ưu.

### 4.3. Nhiều nhánh tuần tự

Với:

~~~text
TREE(n):
    if n <= 1:
        return

    TREE(n / 2)
    TREE(n / 3)
~~~

Độ sâu:

\[
D(n)=1+\max(D(n/2),D(n/3)).
\]

Nhánh \(n/2\) tạo đường sâu nhất, nên \(D(n)=\Theta(\log n)\).

## 5. Stack memory và kích thước frame

Một frame có thể chứa tham số, biến cục bộ, con trỏ hoặc reference, địa chỉ quay về, thanh ghi được lưu, thông tin runtime, padding và dữ liệu phục vụ debug hoặc exception.

Gọi \(F(n)\) là kích thước frame của lời gọi xử lý bài toán kích thước \(n\). Bộ nhớ stack trên một đường gọi sâu nhất xấp xỉ:

\[
S_{\mathrm{stack}}(n)
=
\max_{\text{path}}
\sum_{v\in\text{path}}F(size(v)).
\]

Nếu mọi frame có kích thước \(\Theta(1)\), công thức rút gọn thành:

\[
S_{\mathrm{stack}}(n)=\Theta(D(n)).
\]

### 5.1. Frame chứa mảng cục bộ

~~~text
RECURSIVE_COPY(A, n):
    local B[n]

    if n <= 1:
        return

    RECURSIVE_COPY(A, n / 2)
~~~

Nếu mỗi frame giữ mảng \(B[n]\) trong suốt lời gọi con, tổng stack/local storage trên đường đi là:

\[
n+\frac n2+\frac n4+\cdots=\Theta(n).
\]

Mặc dù độ sâu chỉ \(\Theta(\log n)\), bộ nhớ frame không phải \(O(\log n)\).

### 5.2. Frame chứa con trỏ tới heap

Một frame chứa con trỏ 8 byte không có nghĩa toàn bộ dữ liệu được trỏ tới chỉ tốn 8 byte. Cần tính vùng heap riêng và xác định vùng đó có còn sống trong lúc lời gọi con chạy hay không.

### 5.3. Đệ quy và nguy cơ stack overflow

Nếu độ sâu tăng tuyến tính theo \(n\), stack có thể chạm giới hạn runtime trước khi thuật toán hoàn tất. Ngưỡng thực tế phụ thuộc kích thước frame, stack limit, runtime và hệ điều hành.

Phân tích tiệm cận chỉ cho biết xu hướng. Muốn dự đoán ngưỡng cụ thể, cần đo hoặc tính kích thước frame trong môi trường mục tiêu.

## 6. Heap memory, dữ liệu còn sống và peak memory

Heap chứa các vùng cấp phát động. Một vùng được cấp phát có thể được giải phóng trước khi lời gọi kết thúc, được giữ bởi frame hiện tại, được trả về cho lời gọi cha, được chia sẻ giữa nhiều lời gọi hoặc được lưu trong cache/bảng memoization.

Peak memory là lượng bộ nhớ đồng thời được giữ lớn nhất tại một thời điểm. Để tính nó, cần mô hình thời điểm cấp phát và giải phóng.

### 6.1. Quy tắc thời gian sống

Một đối tượng được cấp phát ở lời gọi cha và còn được tham chiếu khi cha gọi con sẽ cùng tồn tại với dữ liệu của nhánh con.

Một đối tượng chỉ được tạo sau khi lời gọi con hoàn tất không chồng lấn thời gian sống với các đối tượng tạm của nhánh đó nếu chúng đã được giải phóng.

### 6.2. Peak heap của các nhánh tuần tự

Nếu một hàm xử lý hai nhánh tuần tự và mỗi nhánh dùng bộ nhớ phụ tối đa \(H(n/2)\), phần heap phụ của hai nhánh không nhất thiết cộng lại. Nếu nhánh thứ nhất được giải phóng hoàn toàn trước nhánh thứ hai, peak có thể gần:

\[
H(n)=H(n/2)+O(1)
\]

cộng với các đối tượng cha còn giữ.

Nếu kết quả nhánh thứ nhất phải được giữ trong lúc chạy nhánh thứ hai, cần cộng bộ nhớ của kết quả còn sống với peak của nhánh thứ hai.

### 6.3. Cấp phát trước khi gọi con

~~~text
SOLVE(n):
    if n <= 1:
        return

    temp = allocate(n)

    SOLVE(n / 2)
    SOLVE(n / 2)

    free(temp)
~~~

Các buffer của frame cha còn sống trong cả hai lời gọi con. Trên đường sâu nhất, kích thước các buffer có thể là:

\[
n+\frac n2+\frac n4+\cdots=\Theta(n).
\]

Nếu các cấp phát không được giữ mà giải phóng trước lời gọi con, peak có thể thấp hơn. Vị trí cấp phát và giải phóng vì vậy rất quan trọng.

### 6.4. Cấp phát sau lời gọi con

~~~text
SOLVE(n):
    if n <= 1:
        return

    SOLVE(n / 2)
    SOLVE(n / 2)

    temp = allocate(n)
    combine(temp)
    free(temp)
~~~

Buffer \(n\) chỉ xuất hiện sau khi hai nhánh đã hoàn tất. Nếu các buffer bên trong nhánh được giải phóng khi nhánh kết thúc, chúng không nhất thiết chồng lấn với buffer của cha.

## 7. Tổng allocation và peak memory qua ví dụ

Xét thuật toán tạo một buffer kích thước \(n\) ở mỗi nút của cây nhị phân cân bằng, rồi giải phóng buffer trước khi trả về. Giả sử mọi nút ở cùng mức có kích thước bài toán \(n/2^i\).

Tổng số byte được cấp phát:

\[
A(n)
=
\sum_{i=0}^{\log n}
2^i\cdot\Theta(n/2^i)
=
\Theta(n\log n).
\]

Tuy nhiên, nếu các lời gọi con chạy tuần tự và buffer của mỗi nút cha được giữ trong suốt lời gọi con, peak trên một đường sâu nhất là:

\[
P(n)
=
\Theta\left(
n+\frac n2+\frac n4+\cdots
\right)
=
\Theta(n).
\]

Do đó:

- Cumulative allocation: \(\Theta(n\log n)\).
- Peak live buffer memory: \(\Theta(n)\).
- Độ sâu stack: \(\Theta(\log n)\), nếu frame hằng số.

Ba kết quả khác nhau mô tả ba khía cạnh khác nhau.

### 7.1. Khi kết quả con được giữ lại

Nếu mỗi nút giữ kết quả của cả hai nhánh để kết hợp, tổng dữ liệu kết quả còn sống có thể phụ thuộc cách biểu diễn và quyền sở hữu bộ nhớ.

Ví dụ, nếu mỗi nhánh trả một mảng kích thước tỷ lệ với kích thước bài toán và cha giữ cả hai mảng cho đến khi tạo kết quả mới, peak có thể vẫn là \(\Theta(n)\) ở một mức nhưng hằng số và tổng số allocation tăng.

Nếu các kết quả trung gian được sao chép và giữ qua nhiều mức, peak có thể cao hơn. Phải vẽ lifetime của từng buffer để kết luận.

## 8. Ví dụ 1: tính giai thừa đệ quy

~~~text
FACTORIAL(n):
    if n <= 1:
        return 1

    return n * FACTORIAL(n - 1)
~~~

### 8.1. Thời gian

Mỗi lời gọi thực hiện một phép nhân và một lời gọi con:

\[
T(n)=T(n-1)+\Theta(1).
\]

Suy ra:

\[
T(n)=\Theta(n).
\]

### 8.2. Độ sâu stack

Mỗi lời gọi tạo thêm một frame cho đến khi \(n=1\):

\[
D(n)=D(n-1)+1=\Theta(n).
\]

### 8.3. Bộ nhớ

Nếu mỗi frame có kích thước hằng số và không có heap allocation:

\[
S_{\mathrm{stack}}(n)=\Theta(n),
\qquad
H(n)=O(1).
\]

Peak memory phụ của thuật toán là \(\Theta(n)\) do stack.

### 8.4. So với vòng lặp

~~~text
FACTORIAL_ITERATIVE(n):
    result = 1

    for i from 2 to n:
        result = result * i

    return result
~~~

Thời gian vẫn là \(\Theta(n)\), nhưng bộ nhớ phụ là \(\Theta(1)\) với số học có kích thước từ cố định. Nếu kết quả là số nguyên lớn, phải tính thêm số byte của số nguyên tăng theo \(n\).

Bài học: cùng bậc thời gian không có nghĩa cùng bậc bộ nhớ.

## 9. Ví dụ 2: Fibonacci đệ quy ngây thơ

~~~text
FIB(n):
    if n <= 1:
        return n

    return FIB(n - 1) + FIB(n - 2)
~~~

### 9.1. Thời gian

Truy hồi số lời gọi:

\[
T(n)=T(n-1)+T(n-2)+\Theta(1).
\]

Nghiệm tăng theo hàm mũ:

\[
T(n)=\Theta(\varphi^n),
\qquad
\varphi=\frac{1+\sqrt5}{2}.
\]

Một cận đơn giản là \(O(2^n)\).

### 9.2. Độ sâu stack

Nhánh dài nhất là chuỗi gọi \(FIB(n-1),FIB(n-2),\ldots\). Do đó:

\[
D(n)=D(n-1)+1=\Theta(n).
\]

### 9.3. Bộ nhớ

Nếu mỗi frame có kích thước hằng số:

\[
S_{\mathrm{stack}}(n)=\Theta(n).
\]

Nếu không tạo các đối tượng heap lớn, peak memory phụ là \(\Theta(n)\), mặc dù thời gian là hàm mũ.

### 9.4. Vì sao không phải stack hàm mũ?

Hai lời gọi con được thực thi tuần tự. Nhánh \(FIB(n-1)\) kết thúc trước khi \(FIB(n-2)\) của cùng frame cha được gọi. Cây có số nút hàm mũ, nhưng không có tất cả các frame của cây cùng nằm trên stack.

## 10. Ví dụ 3: Fibonacci có memoization

~~~text
FIB_MEMO(n, memo):
    if n <= 1:
        return n

    if memo[n] is known:
        return memo[n]

    memo[n] = FIB_MEMO(n - 1, memo)
             + FIB_MEMO(n - 2, memo)

    return memo[n]
~~~

### 10.1. Thời gian

Mỗi trạng thái \(0,\ldots,n\) được tính tối đa một lần. Sau khi đã có kết quả, các lần gọi lại chỉ tra bảng.

\[
T(n)=\Theta(n).
\]

### 10.2. Bộ nhớ memo

Bảng lưu \(n+1\) giá trị:

\[
M_{\mathrm{memo}}(n)=\Theta(n).
\]

### 10.3. Stack

Lần đầu tiên tính các trạng thái vẫn đi theo nhánh sâu tới \(n=0\):

\[
D(n)=\Theta(n).
\]

Do đó tổng bộ nhớ phụ gồm memo và stack:

\[
P(n)=\Theta(n)+\Theta(n)=\Theta(n).
\]

Memoization giảm thời gian từ hàm mũ xuống tuyến tính nhưng sử dụng thêm bộ nhớ tuyến tính.

### 10.4. Bottom-up

~~~text
FIB_BOTTOM_UP(n):
    if n <= 1:
        return n

    prev2 = 0
    prev1 = 1

    for i from 2 to n:
        current = prev1 + prev2
        prev2 = prev1
        prev1 = current

    return prev1
~~~

Với số học từ cố định:

\[
T(n)=\Theta(n),\qquad M(n)=\Theta(1).
\]

Nếu tính kích thước bit của số Fibonacci, mỗi phép cộng không còn là \(O(1)\). Số bit của \(F_n\) là \(\Theta(n)\), nên chi phí số học lớn cần được mô hình riêng.

## 11. Ví dụ 4: tìm kiếm nhị phân đệ quy

~~~text
BINARY_SEARCH(A, left, right, key):
    if left > right:
        return NOT_FOUND

    mid = left + (right - left) / 2

    if A[mid] == key:
        return mid

    if key < A[mid]:
        return BINARY_SEARCH(A, left, mid - 1, key)

    return BINARY_SEARCH(A, mid + 1, right, key)
~~~

### 11.1. Thời gian

Mỗi lời gọi chỉ tiếp tục một nửa:

\[
T(n)=T(n/2)+\Theta(1)=\Theta(\log n).
\]

### 11.2. Stack

Độ sâu:

\[
D(n)=D(n/2)+1=\Theta(\log n).
\]

Mỗi frame chứa một số biến và chỉ số có kích thước hằng số:

\[
S_{\mathrm{stack}}(n)=\Theta(\log n).
\]

### 11.3. Heap

Nếu mảng \(A\) được truyền bằng tham chiếu và không sao chép, thuật toán không cần heap phụ đáng kể:

\[
H(n)=O(1).
\]

Nếu mỗi lời gọi tạo bản sao của nửa mảng, thời gian và bộ nhớ sẽ khác. Cần đọc đúng semantics của phép cắt mảng trong ngôn ngữ được dùng.

## 12. Ví dụ 5: Merge Sort

~~~text
MERGE_SORT(A):
    n = length(A)

    if n <= 1:
        return A

    mid = n / 2
    left = MERGE_SORT(copy(A[0..mid)))
    right = MERGE_SORT(copy(A[mid..n)))

    return MERGE(left, right)
~~~

### 12.1. Thời gian

Hai nhánh có kích thước khoảng \(n/2\), bước merge tốn \(\Theta(n)\):

\[
T(n)=2T(n/2)+\Theta(n)=\Theta(n\log n).
\]

### 12.2. Stack depth

Hai nhánh được gọi tuần tự. Độ sâu là:

\[
D(n)=1+D(n/2)=\Theta(\log n).
\]

Với frame hằng số:

\[
S_{\mathrm{stack}}(n)=\Theta(\log n).
\]

### 12.3. Bộ nhớ mảng phụ

Merge cần vùng chứa kết quả. Trong cài đặt phổ biến, bộ nhớ phụ đồng thời là \(\Theta(n)\) nếu dùng một buffer tái sử dụng.

Nếu mỗi lời gọi tạo bản sao mảng con, các bản sao có thể tồn tại đồng thời dọc theo đường đệ quy. Tổng kích thước bản sao trên một đường sâu nhất có dạng:

\[
n+\frac n2+\frac n4+\cdots=\Theta(n).
\]

Nếu triển khai giữ các mảng kết quả của cả hai nhánh trước khi merge, cần cộng kích thước các kết quả còn sống; ở mỗi mức tổng kích thước các mảng con vẫn tỷ lệ với \(n\).

### 12.4. Tổng allocation

Nếu mỗi nút cấp phát mảng mới tỷ lệ với kích thước nút, tổng allocation qua toàn cây có thể là:

\[
\Theta(n\log n).
\]

Một buffer dùng lại có thể giảm allocation và áp lực allocator, dù peak bộ nhớ phụ vẫn là \(\Theta(n)\).

### 12.5. Kết luận cho Merge Sort

Với một triển khai chuẩn:

- Thời gian: \(\Theta(n\log n)\).
- Stack: \(\Theta(\log n)\).
- Bộ nhớ phụ đỉnh: \(\Theta(n)\).
- Tổng allocation: phụ thuộc chiến lược buffer; có thể \(\Theta(n\log n)\) nếu cấp phát ở nhiều nút.

Không nên báo bộ nhớ là \(O(\log n)\) chỉ vì cây đệ quy có độ sâu logarit.

## 13. Ví dụ 6: duyệt cây nhị phân

~~~text
TREE_SUM(node):
    if node == null:
        return 0

    left_sum = TREE_SUM(node.left)
    right_sum = TREE_SUM(node.right)

    return node.value + left_sum + right_sum
~~~

Gọi \(N\) là số node và \(h\) là chiều cao cây.

### 13.1. Thời gian

Mỗi node được thăm một lần:

\[
T(N)=\Theta(N).
\]

### 13.2. Stack

Mỗi đường từ gốc đến lá có một lời gọi cho mỗi node trên đường đó:

\[
S_{\mathrm{stack}}=\Theta(h).
\]

- Cây cân bằng: \(h=\Theta(\log N)\).
- Cây lệch thành danh sách: \(h=\Theta(N)\).

### 13.3. Bộ nhớ tổng

Nếu cây đầu vào đã tồn tại và chỉ được tham chiếu, thuật toán không cần sao chép node. Bộ nhớ phụ chính là stack \(\Theta(h)\), ngoài một số biến cục bộ.

Nếu thuật toán tạo danh sách các node hoặc lưu kết quả trung gian cho toàn bộ cây, cần cộng phần heap đó.

### 13.4. Tại sao phải nêu hình dạng cây?

Hai cây có cùng \(N\) node có thể có chiều cao khác nhau nhiều. Thời gian vẫn \(\Theta(N)\) vì mỗi node được thăm một lần, nhưng stack có thể từ \(\Theta(\log N)\) tới \(\Theta(N)\).

## 14. Ví dụ 7: DFS trên đồ thị

~~~text
DFS(v):
    visited[v] = true

    for each u in adjacency[v]:
        if not visited[u]:
            DFS(u)
~~~

Với danh sách kề, mỗi đỉnh và mỗi cạnh được duyệt số lần hằng số:

\[
T(V,E)=\Theta(V+E).
\]

### 14.1. Stack đệ quy

Trong đồ thị có đường đi sâu qua \(V\) đỉnh:

\[
D(V)=O(V).
\]

Vì vậy stack đệ quy worst-case là:

\[
S_{\mathrm{stack}}(V)=O(V)
\]

nếu mỗi frame có kích thước hằng số.

### 14.2. Bộ nhớ visited

Mảng hoặc tập visited cần:

\[
M_{\mathrm{visited}}=\Theta(V).
\]

Danh sách kề của đồ thị cần \(\Theta(V+E)\), nhưng nếu đó là input đã có sẵn thì phải phân biệt bộ nhớ đầu vào với bộ nhớ phụ của DFS.

### 14.3. Tổng bộ nhớ phụ

Không tính đồ thị đầu vào:

\[
M_{\mathrm{aux}}(V,E)=\Theta(V)
\]

cho visited cộng stack trong trường hợp xấu nhất.

### 14.4. DFS lặp

Có thể thay đệ quy bằng stack tường minh. Điều này không tự làm giảm bậc bộ nhớ, nhưng giúp kiểm soát cấu trúc stack và tránh giới hạn call stack của runtime.

## 15. Phân tích đồng thời bằng bộ phương trình

Đối với một hàm đệ quy, nên viết nhiều phương trình thay vì ép thời gian và bộ nhớ vào một truy hồi duy nhất.

Một mô hình thực hành:

\[
\begin{aligned}
T(n)&=\text{tổng chi phí của mọi lời gọi},\\
D(n)&=\text{độ sâu lớn nhất của stack},\\
S(n)&=\text{tổng frame trên đường sâu nhất},\\
H(n)&=\text{peak heap còn sống},\\
A(n)&=\text{tổng byte đã cấp phát}.
\end{aligned}
\]

Ví dụ, với truy hồi chia đôi tuần tự và mỗi nút cấp phát buffer kích thước \(n\) trước khi gọi con:

\[
\begin{aligned}
T(n)&=2T(n/2)+\Theta(n),\\
D(n)&=D(n/2)+1,\\
S(n)&=S(n/2)+\Theta(1),\\
H(n)&=H(n/2)+\Theta(n),\\
A(n)&=2A(n/2)+\Theta(n).
\end{aligned}
\]

Suy ra:

\[
T(n)=\Theta(n\log n),\quad
D(n)=\Theta(\log n),\quad
S(n)=\Theta(\log n),
\]

\[
H(n)=\Theta(n),\qquad
A(n)=\Theta(n\log n).
\]

Các phương trình \(H,A\) ở đây giả định buffer của cha được giữ trong lúc gọi con, mỗi nút tạo một buffer riêng kích thước \(\Theta(n)\), và buffer được giải phóng khi lời gọi kết thúc. Nếu lifetime khác, phải thay truy hồi bộ nhớ tương ứng.

### 15.1. Vì sao \(H(n)\) dùng một nhánh?

Với hai nhánh chạy tuần tự, peak của nhánh thứ hai được xét sau khi nhánh thứ nhất đã kết thúc. Nếu kết quả nhánh thứ nhất không còn được giữ, peak không phải tổng peak của cả hai nhánh.

### 15.2. Vì sao \(A(n)\) cộng hai nhánh?

Tổng allocation tích lũy đếm mọi cấp phát trong cả hai nhánh, bất kể chúng có chồng lấn thời gian sống hay không. Vì vậy nó cộng work allocation của cả hai nhánh.

### 15.3. Khi phải giữ kết quả nhánh thứ nhất

Nếu nhánh thứ nhất trả một cấu trúc kích thước \(R(n/2)\) và cha giữ cấu trúc đó trong lúc chạy nhánh thứ hai, peak phải cộng phần kết quả đang sống với peak của nhánh thứ hai và frame cha. Một dạng mô tả là:

\[
H(n)=R(n/2)+H(n/2)+O(1),
\]

sau đó còn phải xem chi phí tạo kết quả cuối cùng và thời điểm giải phóng hai kết quả con.

## 16. Đệ quy song song và bộ nhớ

Nếu hai nhánh được chạy đồng thời, cả hai có thể giữ stack và heap cùng lúc.

~~~text
PARALLEL_SOLVE(n):
    if n <= 1:
        return

    spawn PARALLEL_SOLVE(n / 2)
    PARALLEL_SOLVE(n / 2)
    sync
~~~

Work có thể tuân theo:

\[
W(n)=2W(n/2)+\Theta(1).
\]

Độ sâu lý tưởng theo đường phụ thuộc là \(\Theta(\log n)\), nhưng số task và bộ nhớ đồng thời phụ thuộc scheduler, grain size và số worker.

### 16.1. Stack của worker

Mỗi worker có stack riêng. Nếu có \(P\) worker, tổng stack có thể phụ thuộc số worker và độ sâu của mỗi worker. Không thể đơn giản nhân mọi trường hợp với \(P\) nếu scheduler tái sử dụng worker hoặc task stack được lưu theo cách khác.

### 16.2. Heap chia sẻ

Các nhánh song song có thể đồng thời giữ buffer. Nếu mỗi nhánh tạo một buffer \(\Theta(n/2)\), hai buffer có thể sống cùng lúc. Với nhiều task, peak heap có thể tăng theo tổng dữ liệu của các task đang chạy.

### 16.3. Task overhead

Mỗi task có metadata, closure, queue entry và trạng thái scheduler. Nếu chia quá nhỏ, tổng overhead và bộ nhớ task có thể lớn hơn công việc hữu ích.

### 16.4. Giới hạn song song

Một chiến lược thực tế thường chỉ spawn task khi kích thước lớn hơn ngưỡng \(g\). Với \(n\le g\), giải tuần tự để hạn chế overhead.

Cần đo riêng work tổng, span, wall time, số task được tạo, số worker hoạt động, peak memory, chi phí giao tiếp và đồng bộ.

## 17. Memoization và đánh đổi thời gian–bộ nhớ

Memoization lưu kết quả các trạng thái đã tính để tránh tính lại.

Nếu có \(N_s\) trạng thái, mỗi trạng thái được tính một lần, và mỗi trạng thái cần \(O(1)\) công việc ngoài các phụ thuộc, thời gian thường là \(O(N_s+E_s)\), trong đó \(E_s\) là số phụ thuộc được duyệt.

Bộ nhớ bảng thường là \(O(N_s)\), cộng stack của đường đệ quy sâu nhất.

### 17.1. Trạng thái không đồng nghĩa đầu vào

Một bài toán kích thước \(n\) có thể có nhiều trạng thái con. Cần xác định số trạng thái thực tế, không mặc định chỉ có \(n\).

Ví dụ quy hoạch động trên hai chỉ số có thể có \(O(nm)\) trạng thái.

### 17.2. Cache chỉ giữ một phần

Nếu memoization dùng cache có giới hạn hoặc eviction, một trạng thái có thể được tính lại. Thời gian có thể tăng, còn bộ nhớ bị giới hạn.

### 17.3. Memoization và stack depth

Memoization giảm số lần tính lại, nhưng không nhất thiết giảm đường đệ quy sâu nhất. Fibonacci memo vẫn có độ sâu \(O(n)\) trong cách gọi từ \(n\) xuống 0.

### 17.4. Bottom-up và tối ưu bộ nhớ

Nếu mỗi trạng thái chỉ phụ thuộc một số ít trạng thái trước, có thể chỉ giữ các hàng hoặc biến cần thiết. Ví dụ DP một chiều có thể giảm bộ nhớ từ \(O(n)\) xuống \(O(1)\) hoặc từ \(O(nm)\) xuống \(O(m)\), tùy phụ thuộc.

## 18. Tail recursion và chuyển sang vòng lặp

Tail recursion xảy ra khi lời gọi đệ quy là thao tác cuối cùng trước khi hàm trả về.

~~~text
SUM_TAIL(n, acc):
    if n == 0:
        return acc

    return SUM_TAIL(n - 1, acc + n)
~~~

Nếu runtime hỗ trợ tối ưu tail-call và áp dụng cho lời gọi này, frame hiện tại có thể được tái sử dụng. Khi đó stack có thể là \(O(1)\).

Nếu không, số frame vẫn là \(\Theta(n)\).

### 18.1. Chuyển thành vòng lặp

~~~text
SUM_ITERATIVE(n):
    acc = 0

    while n > 0:
        acc = acc + n
        n = n - 1

    return acc
~~~

Vòng lặp có:

\[
T(n)=\Theta(n),\qquad S(n)=\Theta(1).
\]

### 18.2. Tail recursion không tự giảm thời gian

Tối ưu tail-call có thể giảm stack nhưng không giảm số bước tính toán. Một thuật toán tail-recursive có thể vẫn tốn \(\Theta(n)\) thời gian.

### 18.3. Khi chuyển đổi cần giữ semantics

Khi thay đệ quy bằng vòng lặp hoặc stack tường minh, phải bảo toàn thứ tự duyệt, thứ tự xử lý kết quả sau lời gọi con, hành vi với lỗi và ngoại lệ, trạng thái cục bộ của mỗi frame, quy tắc dừng và điều kiện biên.

## 19. Đếm bộ nhớ cho các mẫu đệ quy thường gặp

| Mẫu | Thời gian điển hình | Độ sâu stack | Bộ nhớ phụ điển hình |
|---|---:|---:|---:|
| Một nhánh giảm 1 | \(\Theta(n)\) nếu mỗi frame \(O(1)\) | \(\Theta(n)\) | \(\Theta(n)\) stack |
| Một nhánh giảm theo tỷ lệ | \(\Theta(\log n)\) nếu mỗi frame \(O(1)\) | \(\Theta(\log n)\) | \(\Theta(\log n)\) stack |
| Hai nhánh tuần tự chia đôi, work \(O(n)\) mỗi node | \(\Theta(n\log n)\) | \(\Theta(\log n)\) | stack log; heap tùy buffer |
| Fibonacci ngây thơ | \(\Theta(\varphi^n)\) | \(\Theta(n)\) | \(\Theta(n)\) stack |
| Fibonacci memo | \(\Theta(n)\) | \(\Theta(n)\) | \(\Theta(n)\) memo + stack |
| Duyệt cây nhị phân | \(\Theta(N)\) | \(\Theta(h)\) | \(\Theta(h)\) stack |
| DFS đệ quy | \(\Theta(V+E)\) | \(O(V)\) | \(O(V)\) stack + visited |
| Đệ quy song song | phụ thuộc work/span | phụ thuộc scheduler | stack/task/heap đồng thời |

Bảng này giả định frame có kích thước hằng số, trừ khi có ghi chú khác. Bộ nhớ input có sẵn không được tính vào auxiliary space.

## 20. Quy trình phân tích thời gian và bộ nhớ

Dùng quy trình sau cho một hàm đệ quy bất kỳ.

1. **Xác định kích thước đầu vào.** Nêu rõ \(n\) đại diện cho số phần tử, số node, chiều sâu, số bit hay đại lượng khác. Nếu bài toán có nhiều tham số, giữ chúng riêng.
2. **Xác định các lời gọi con.** Ghi số nhánh và kích thước mỗi nhánh. Nếu nhánh phụ thuộc dữ liệu, phân tích worst-case, best-case hoặc expected-case theo yêu cầu.
3. **Lập truy hồi thời gian.** Cộng chi phí tại frame hiện tại và thời gian của tất cả nhánh: \(T(n)=g(n)+\sum_iT(n_i)\).
4. **Tìm đường gọi sâu nhất.** Với nhánh tuần tự, dùng \(D(n)=1+\max_iD(n_i)\).
5. **Đo kích thước frame.** Xác định biến cục bộ, mảng cục bộ, tham số truyền theo giá trị hoặc tham chiếu và dữ liệu runtime.
6. **Lập danh sách heap allocation.** Với từng vùng cấp phát, ghi kích thước, lời gọi tạo ra nó, thời điểm tạo, ai giữ reference, thời điểm giải phóng và việc chia sẻ giữa các nhánh.
7. **Tính peak live memory.** Xem vùng nào cùng tồn tại tại thời điểm xấu nhất. Với nhánh tuần tự, không cộng peak của hai nhánh nếu chúng không chồng lấn; nhưng phải giữ dữ liệu cha và kết quả con còn sống.
8. **Tính cumulative allocation riêng.** Cộng tất cả byte được cấp phát trong toàn bộ cây. Không dùng kết quả này thay peak memory.
9. **Xét song song và runtime.** Nếu có spawn, thread, task, GC, JIT hoặc tail-call optimization, nêu rõ mô hình thực thi.
10. **Trình bày kết quả theo phạm vi.** Báo time/work, stack, heap peak, tổng auxiliary peak, cumulative allocation và input storage nếu cần.
11. **Kiểm tra bằng đo thực nghiệm.** Dùng profiler hoặc công cụ runtime để kiểm tra xu hướng theo \(n\). Kết quả thực nghiệm xác nhận hành vi implementation cụ thể, không thay thế chứng minh tiệm cận.

## 21. Ví dụ tổng hợp: so sánh ba cách tính tổng

Cần tính:

\[
S(n)=1+2+\cdots+n.
\]

### 21.1. Đệ quy tuyến tính

~~~text
SUM_RECURSIVE(n):
    if n <= 0:
        return 0

    return n + SUM_RECURSIVE(n - 1)
~~~

- Truy hồi thời gian: \(T(n)=T(n-1)+\Theta(1)\).
- Thời gian: \(\Theta(n)\).
- Độ sâu: \(\Theta(n)\).
- Stack: \(\Theta(n)\).
- Heap phụ: \(O(1)\), nếu không cấp phát thêm.

### 21.2. Công thức trực tiếp

~~~text
SUM_FORMULA(n):
    return n * (n + 1) / 2
~~~

Với số học từ cố định, số phép toán là hằng số:

- Thời gian: \(\Theta(1)\).
- Bộ nhớ phụ: \(\Theta(1)\).

Nếu \(n\) có số bit lớn, phép nhân có chi phí phụ thuộc số bit; mô hình word-RAM với từ máy cố định không còn mô tả đầy đủ.

### 21.3. Vòng lặp

~~~text
SUM_LOOP(n):
    total = 0

    for i from 1 to n:
        total = total + i

    return total
~~~

- Thời gian: \(\Theta(n)\).
- Bộ nhớ phụ: \(\Theta(1)\).

### 21.4. So sánh

| Cách | Thời gian | Stack phụ | Heap phụ |
|---|---:|---:|---:|
| Đệ quy tuyến tính | \(\Theta(n)\) | \(\Theta(n)\) | \(O(1)\) |
| Công thức | \(\Theta(1)\) | \(O(1)\) | \(O(1)\) |
| Vòng lặp | \(\Theta(n)\) | \(O(1)\) | \(O(1)\) |

Bảng giả định số học từ cố định. Nếu dùng số nguyên lớn, phải tính chi phí theo độ dài bit.

## 22. Đo thực nghiệm để đối chiếu phân tích

Một phép đo tốt cần xác định rõ đại lượng bộ nhớ.

### 22.1. Các metric hữu ích

- Peak stack hoặc stack limit nếu runtime cung cấp.
- Peak RSS.
- Heap peak.
- Allocation bytes.
- Allocation count.
- GC count và pause.
- Số lời gọi hàm.
- Wall time và CPU time.

### 22.2. Thay đổi kích thước đầu vào

Chạy với nhiều \(n\), ví dụ tăng theo cấp số nhân. Quan sát:

- Thời gian có tăng gần tuyến tính, \(n\log n\) hay hàm mũ?
- Stack peak có tăng theo \(n\) hay \(\log n\)?
- Heap peak có tăng theo kích thước input hay số trạng thái?
- Allocation bytes có tăng nhanh hơn peak memory không?

Không suy ra bậc tiệm cận chỉ từ hai hoặc ba điểm đo. Cần đủ dải kích thước và loại workload.

### 22.3. Kiểm soát điều kiện

- Dùng cùng máy và runtime.
- Ghi compiler flags.
- Warm-up nếu có JIT.
- Chạy nhiều lần.
- Đo cold-start riêng khi cần.
- Không để profiler làm thay đổi một implementation nhiều hơn implementation kia.
- Kiểm tra kết quả trước khi so tốc độ.

### 22.4. Công cụ và giới hạn

Profiler có thể báo allocation bytes nhưng không nhất thiết báo chính xác peak live memory. RSS bao gồm cả runtime, stack, heap, thư viện và page cache theo cách phụ thuộc hệ điều hành. Phải hiểu định nghĩa metric của công cụ trước khi so sánh.

## 23. Những lỗi thường gặp

- **Dùng số lời gọi thay cho độ sâu stack.** Cây có thể có nhiều nút nhưng chỉ một đường sâu vừa phải.
- **Cộng độ sâu của các nhánh tuần tự.** Stack depth dùng nhánh sâu nhất, không cộng mọi nhánh.
- **Đồng nhất stack với toàn bộ bộ nhớ phụ.** Heap allocation có thể lớn hơn stack.
- **Đồng nhất tổng allocation với peak memory.** Tổng allocation đếm cả vùng đã giải phóng.
- **Bỏ qua lifetime của buffer.** Đối tượng cha giữ lại trong khi gọi con làm peak tăng.
- **Giả định mọi frame có kích thước hằng số.** Mảng cục bộ phụ thuộc \(n\) có thể làm stack storage tăng mạnh.
- **Bỏ qua kết quả con còn sống.** Cha có thể giữ một hoặc nhiều kết quả trong lúc xử lý nhánh khác.
- **Cho rằng đệ quy hai nhánh luôn dùng stack gấp đôi.** Nếu chạy tuần tự, độ sâu dùng max; nếu chạy song song, phải tính đồng thời.
- **Cho rằng memoization chỉ giảm thời gian.** Bảng memo cần bộ nhớ.
- **Cho rằng memoization giảm stack depth.** Đường gọi đầu tiên vẫn có thể sâu tuyến tính.
- **Giả định tail-call optimization luôn có.** Phải kiểm tra compiler/runtime.
- **Bỏ qua số học số lớn.** Phép cộng/nhân không còn \(O(1)\) khi số bit tăng.
- **Không tính input storage đúng phạm vi.** Phải nói rõ bộ nhớ đầu vào có được tính hay không.
- **Dùng RSS làm đại diện duy nhất cho heap của thuật toán.** RSS chứa nhiều thành phần khác.
- **Đo một kích thước duy nhất.** Không đủ để xác nhận xu hướng.
- **Đọc số byte cấp phát như số byte đang sống.** Hai metric có ý nghĩa khác nhau.
- **Không tính task overhead của đệ quy song song.** Task metadata và scheduler có thể đáng kể.
- **Không kiểm tra trường hợp cây lệch.** Chiều cao cây có thể tuyến tính dù số node cố định.
- **Không ghi giả định thực thi.** Kết luận phụ thuộc thứ tự gọi, chia sẻ buffer, giải phóng và số worker.

## 24. Bài tập tự kiểm tra

1. Phân biệt tổng work và độ sâu stack của cây lời gọi.
2. Một hàm gọi hai nhánh tuần tự có độ sâu được tính bằng tổng hay max?
3. Viết truy hồi thời gian cho tìm kiếm nhị phân đệ quy.
4. Viết truy hồi độ sâu stack cho tìm kiếm nhị phân.
5. Vì sao Fibonacci ngây thơ có thời gian hàm mũ nhưng stack tuyến tính?
6. Tính thời gian, stack và memo memory của Fibonacci memoization.
7. Merge Sort có thời gian, stack và bộ nhớ phụ đỉnh nào trong cài đặt chuẩn?
8. Vì sao tổng allocation của Merge Sort có thể là \(\Theta(n\log n)\) trong khi peak auxiliary memory là \(\Theta(n)\)?
9. Với duyệt cây có \(N\) node và chiều cao \(h\), thời gian và stack là bao nhiêu?
10. DFS đệ quy trên đồ thị có thể sâu đến mức nào?
11. Nếu mỗi frame giữ một mảng kích thước \(n/2^i\) trên đường sâu, tổng storage có bậc nào?
12. Phân biệt peak live memory và cumulative allocation.
13. Một buffer được cấp phát trước lời gọi con và giải phóng sau khi con kết thúc ảnh hưởng peak thế nào?
14. Một buffer chỉ được cấp phát sau khi hai lời gọi con hoàn tất có lifetime khác ra sao?
15. Vì sao hai nhánh song song có thể làm peak memory tăng?
16. Tail recursion có luôn dùng stack \(O(1)\) không? Vì sao?
17. Vì sao memoization có thể tăng bộ nhớ dù giảm thời gian?
18. Nêu bộ phương trình nên lập khi phân tích đồng thời time, stack, heap và allocation.
19. Nêu ít nhất bốn metric thực nghiệm để kiểm tra phân tích bộ nhớ đệ quy.
20. Phân tích thời gian và bộ nhớ của hàm TREE_SUM trên cây cân bằng và cây lệch.

**Đáp án gợi ý**

1. Work là tổng chi phí mọi nút; stack depth là số frame trên đường root-to-leaf sâu nhất.
2. Max của các nhánh cộng một frame cha, vì nhánh thứ nhất kết thúc trước khi nhánh thứ hai bắt đầu.
3. \(T(n)=T(n/2)+\Theta(1)=\Theta(\log n)\).
4. \(D(n)=D(n/2)+1=\Theta(\log n)\).
5. Số nút cây Fibonacci tăng theo hàm mũ, nhưng mỗi nhánh được chạy tuần tự; đường sâu nhất dài \(\Theta(n)\).
6. Thời gian \(\Theta(n)\), stack \(\Theta(n)\), bảng memo \(\Theta(n)\), tổng phụ \(\Theta(n)\).
7. Thời gian \(\Theta(n\log n)\), stack \(\Theta(\log n)\), buffer phụ đỉnh \(\Theta(n)\) theo triển khai chuẩn.
8. Allocation được cộng trên mọi nút và mọi mức; peak chỉ tính các vùng cùng sống tại một thời điểm.
9. Thời gian \(\Theta(N)\), stack \(\Theta(h)\).
10. Tới \(O(V)\) frame trong đồ thị có đường đi sâu qua \(V\) đỉnh.
11. \(n+n/2+n/4+\cdots=\Theta(n)\).
12. Peak là bộ nhớ đồng thời lớn nhất; cumulative là tổng byte từng được cấp phát qua toàn bộ lần chạy.
13. Buffer cha còn sống trong lời gọi con, nên phải cộng với peak của nhánh sâu.
14. Nó không chồng lấn với thời gian chạy các nhánh nếu dữ liệu của nhánh đã được giải phóng; peak có thể thấp hơn.
15. Nhiều nhánh giữ stack và heap đồng thời thay vì lần lượt.
16. Không; chỉ khi compiler/runtime hỗ trợ và thực sự áp dụng tail-call optimization.
17. Bảng lưu kết quả của các trạng thái cần thêm bộ nhớ.
18. \(T(n)\), \(D(n)\), \(S(n)\), \(H(n)\), \(A(n)\), cùng các giả định lifetime.
19. Peak RSS, heap peak, allocation bytes/count, stack depth, GC pause, wall time, CPU time.
20. Thời gian \(\Theta(N)\) cho cả hai; stack \(\Theta(\log N)\) nếu cân bằng và \(\Theta(N)\) nếu lệch.

## 25. Ghi nhớ

Phân tích thời gian đệ quy bằng cách cộng chi phí của mọi lời gọi; phân tích stack bằng đường gọi sâu nhất; phân tích heap bằng các đối tượng còn sống cùng lúc. Không dùng số nút của cây thay cho độ sâu, và không dùng tổng allocation thay cho peak memory.

Với nhánh chạy tuần tự, độ sâu dùng phép max giữa các nhánh. Với nhánh chạy song song, nhiều stack và buffer có thể cùng tồn tại. Kích thước frame, lifetime của buffer, kết quả con được giữ lại, memoization và tối ưu tail-call đều có thể làm thay đổi bộ nhớ.

Một báo cáo đầy đủ nên ghi riêng \(T(n)\), \(D(n)\), stack memory, peak heap, cumulative allocation và phạm vi input storage. Sau đó đối chiếu bằng profiler trên nhiều kích thước đầu vào. Cách làm này cho biết thuật toán tốn bao nhiêu công việc, giữ bao nhiêu dữ liệu cùng lúc và vì sao hai đại lượng có thể tăng theo các bậc khác nhau.
