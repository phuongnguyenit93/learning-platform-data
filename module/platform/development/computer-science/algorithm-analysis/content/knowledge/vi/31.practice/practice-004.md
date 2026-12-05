# Lập truy hồi từ mã thay vì đoán theo tên thuật toán

Muốn phân tích một chương trình đệ quy, ta phải đọc cách chương trình thực sự gọi lại chính nó. Tên thuật toán như tìm kiếm nhị phân, chia để trị hay duyệt cây chỉ gợi ý cấu trúc; chúng không tự quyết định truy hồi. Một hàm có tên “binarySearch” vẫn có thể gọi hai nhánh do lỗi cài đặt. Một hàm có tên “sort” có thể gọi một nhánh, nhiều nhánh, hoặc lặp qua nhiều phần tử trước mỗi lời gọi.

Truy hồi phải được suy ra từ mã nguồn bằng cách xác định kích thước đầu vào, điều kiện dừng, số lời gọi con, kích thước từng lời gọi và lượng công việc tại lời gọi hiện tại. Sau đó mới giải truy hồi để tìm tốc độ tăng trưởng. Bài học này trình bày một quy trình có thể áp dụng cho mã giả, mã thực tế và các biến thể đệ quy không cân bằng.

## 1. Truy hồi mô tả điều gì?

Truy hồi thời gian biểu diễn tổng chi phí của một lời gọi theo chi phí của các lời gọi nhỏ hơn. Với kích thước đầu vào \(n\), một dạng thường gặp là:

\[
T(n)=\sum_{i=1}^{k}T(n_i)+g(n),
\]

trong đó:

- \(T(n)\) là thời gian của lời gọi hiện tại.
- \(k\) là số lời gọi đệ quy được thực hiện.
- \(n_i\) là kích thước đầu vào của lời gọi con thứ \(i\).
- \(g(n)\) là tổng công việc tại lời gọi hiện tại, không tính thời gian bên trong các lời gọi con.

Nếu có \(a\) lời gọi con cùng kích thước \(n/b\), ta có dạng chia đều quen thuộc:

\[
T(n)=aT(n/b)+g(n).
\]

Không phải chương trình nào cũng có dạng này. Một chương trình có thể gọi \(T(n/3)\) và \(T(2n/3)\), gọi đệ quy trên \(n-1\), hoặc gọi lại cùng một trạng thái nhiều lần.

Truy hồi không phải là tên khác của độ phức tạp. Nó là phương trình mô tả cách chi phí ở kích thước hiện tại phụ thuộc vào các chi phí nhỏ hơn. Ta cần lập đúng phương trình trước khi dùng cây đệ quy, phép thế, định lý Master hoặc công cụ khác.

## 2. Quy trình đọc mã và lập truy hồi

Với mỗi hàm đệ quy, hãy thực hiện theo thứ tự sau:

1. **Chọn tham số kích thước.** Xác định đại lượng \(n\) đo kích thước đầu vào của lời gọi: số phần tử, độ dài chuỗi, số đỉnh, số bit hoặc một đại lượng phù hợp khác.
2. **Tìm điều kiện dừng.** Ghi rõ khi nào hàm không gọi đệ quy nữa và chi phí của trường hợp cơ sở.
3. **Đếm số lời gọi con được thực hiện.** Đọc tất cả nhánh và vòng lặp chứa lời gọi đệ quy; phân biệt lời gọi luôn chạy với lời gọi chỉ chạy trong một điều kiện.
4. **Tính kích thước từng lời gọi con.** Dựa vào đối số thực tế được truyền vào, không dựa vào tên hàm hoặc bình luận.
5. **Đếm công việc ngoài lời gọi con.** Phân tích vòng lặp, phép chia dữ liệu, so sánh, sao chép, cấp phát và kết hợp kết quả.
6. **Viết truy hồi.** Cộng chi phí tại nút hiện tại với chi phí của các lời gọi con được thực thi.
7. **Chọn loại phân tích.** Xác định đang cần worst-case, best-case, average-case hay kỳ vọng theo ngẫu nhiên.
8. **Kiểm tra mô hình.** Đối chiếu truy hồi với một vài kích thước nhỏ, sau đó mới giải phương trình.

Một bảng ghi chép giúp tránh bỏ sót:

| Câu hỏi | Điều cần ghi |
|---|---|
| Tham số kích thước | \(n\) đo đại lượng nào? |
| Trường hợp cơ sở | Điều kiện dừng và chi phí |
| Số lời gọi | Bao nhiêu lời gọi thực sự chạy? |
| Kích thước con | \(n_1,n_2,\ldots,n_k\) |
| Công việc tại nút | \(g(n)\) |
| Loại phân tích | Worst, best, average hay expected |
| Kết quả | Truy hồi và nghiệm tiệm cận |

## 3. Chọn đúng tham số kích thước

Đây là bước đầu tiên và thường bị xem nhẹ. Một hàm có thể nhận nhiều đối số, nhưng không phải đối số nào cũng đại diện cho kích thước bài toán.

### 3.1. Mảng

Với đoạn mảng từ chỉ số \(l\) đến \(r\), kích thước thường là:

\[
n=r-l+1.
\]

Nếu hàm gọi đệ quy trên đoạn \([l,m]\), kích thước con là \(m-l+1\). Nếu gọi trên \([m+1,r]\), kích thước con là \(r-m\).

Không được mặc định hai đoạn có đúng \(n/2\) phần tử. Cần xét công thức chọn \(m\), cách làm tròn và đoạn rỗng có được gọi hay không.

### 3.2. Chuỗi

Với chuỗi con từ \(l\) đến \(r\), kích thước thường là độ dài \(r-l+1\). Nếu mỗi lời gọi bỏ đi một ký tự ở đầu, kích thước giảm một. Nếu cắt đôi chuỗi, kích thước xấp xỉ \(n/2\).

### 3.3. Số nguyên

Với thuật toán trên số nguyên, kích thước phù hợp thường là số bit:

\[
n=\lfloor\log_2 x\rfloor+1.
\]

Ví dụ, phép chia đôi giá trị \(x\) không đồng nghĩa với giảm một đơn vị kích thước bit trong mọi trường hợp; cần chuyển về tham số bit để mô tả đúng số bước.

### 3.4. Đồ thị và cấu trúc dữ liệu

Với đồ thị, có thể cần hai tham số \(V\) và \(E\), lần lượt là số đỉnh và số cạnh. Chỉ dùng một tham số \(n\) có thể làm mất thông tin nếu chi phí phụ thuộc mạnh vào số cạnh.

Với cây, kích thước có thể là số nút của cây con hoặc chiều cao cây. Hai tham số này không thể thay thế nhau trong mọi cấu trúc. Cây có cùng chiều cao có thể có số nút rất khác nhau.

## 4. Xác định điều kiện dừng từ mã

Điều kiện dừng là nhánh trả kết quả mà không tiếp tục gọi đệ quy. Ví dụ:

~~~text
SUM(A, n):
    if n == 0:
        return 0
    return A[n - 1] + SUM(A, n - 1)
~~~

Khi \(n=0\), hàm trả về hằng số. Vì vậy:

\[
T(0)=\Theta(1).
\]

Nếu trường hợp cơ sở xử lý tối đa \(c\) phần tử, với \(c\) là hằng số, chi phí cơ sở vẫn là \(\Theta(1)\) trong mô hình phép toán cơ bản.

Một số chương trình có nhiều điều kiện dừng:

~~~text
PROCESS(n):
    if n <= 1:
        return
    if n <= 32:
        DIRECT_METHOD(n)
        return
    ...
~~~

Ở đây, phần \(n\le32\) dùng thuật toán trực tiếp. Vì 32 là hằng số, chi phí của nhánh này có thể xem là hằng số theo \(n\), nếu mỗi thao tác trên phần tử có chi phí hằng số.

Nếu ngưỡng thay đổi theo \(n\), theo bộ nhớ hoặc theo một tham số khác, không được tự động coi nó là hằng số.

## 5. Đếm lời gọi đệ quy được thực thi

Đếm số câu lệnh gọi trong mã chưa đủ. Phải xác định mỗi câu lệnh có chạy trong mọi lần gọi hay không.

### 5.1. Một lời gọi vô điều kiện

~~~text
F(n):
    if n <= 1:
        return
    F(n - 1)
~~~

Mỗi lời gọi không phải cơ sở tạo đúng một lời gọi con. Truy hồi có dạng:

\[
T(n)=T(n-1)+\Theta(1).
\]

### 5.2. Hai lời gọi tuần tự

~~~text
G(n):
    if n <= 1:
        return
    G(n - 1)
    G(n - 1)
~~~

Cả hai lời gọi đều được thực hiện. Vì thế:

\[
T(n)=2T(n-1)+\Theta(1).
\]

Hai lời gọi tuần tự vẫn cộng thời gian của cả hai. “Tuần tự” không có nghĩa là chỉ tính lời gọi thứ nhất.

### 5.3. Hai nhánh loại trừ nhau

~~~text
H(n, x):
    if n <= 1:
        return
    if x:
        H(n - 1, x)
    else:
        H(n - 2, x)
~~~

Mỗi lần chỉ một nhánh được chạy. Không được viết \(2T(n-1)\). Truy hồi phụ thuộc vào nhánh được chọn:

\[
T(n)=
\begin{cases}
T(n-1)+\Theta(1),&\text{nếu }x\text{ đúng},\\
T(n-2)+\Theta(1),&\text{nếu }x\text{ sai}.
\end{cases}
\]

Nếu \(x\) phụ thuộc dữ liệu, worst-case và best-case có thể khác nhau.

### 5.4. Lời gọi nằm trong vòng lặp

~~~text
J(n):
    if n <= 1:
        return
    for i = 1 to n:
        J(n - 1)
~~~

Vòng lặp thực hiện \(n\) lời gọi, mỗi lời gọi có kích thước \(n-1\):

\[
T(n)=nT(n-1)+\Theta(n).
\]

Đây không phải \(T(n-1)+\Theta(n)\). Mỗi lần lặp đều kích hoạt một cây đệ quy mới.

## 6. Tách chi phí tại nút khỏi chi phí đệ quy

Khi đã xác định các lời gọi con, ta đếm phần việc còn lại tại lời gọi hiện tại. Gọi phần việc này là \(g(n)\).

Ví dụ:

~~~text
COUNT(A, n):
    if n <= 1:
        return 1
    total = 0
    for i = 0 to n - 1:
        total = total + A[i]
    return total + COUNT(A, n / 2)
~~~

Hàm có một lời gọi con kích thước xấp xỉ \(n/2\). Vòng lặp đọc \(n\) phần tử và thực hiện công việc \(\Theta(n)\). Do đó:

\[
T(n)=T(\lfloor n/2\rfloor)+\Theta(n).
\]

Không cộng thời gian bên trong lời gọi con vào \(g(n)\), vì nó đã được biểu diễn bằng \(T(n/2)\).

### 6.1. Các thao tác có chi phí khác nhau

Trong mô hình RAM đơn giản, phép gán, cộng, so sánh và truy cập một ô mảng thường được xem là \(\Theta(1)\). Tuy nhiên:

- Sao chép một mảng \(n\) phần tử tốn \(\Theta(n)\).
- Sắp xếp một đoạn không phải thao tác hằng số.
- Nối hai chuỗi có thể tốn thời gian tỷ lệ với tổng độ dài nếu phải cấp phát và sao chép.
- Số học trên số nguyên rất lớn có chi phí phụ thuộc số bit.
- Đọc dữ liệu từ đĩa có chi phí I/O khác truy cập bộ nhớ.

Nếu mô hình chi phí không phải RAM đơn giản, hãy ghi rõ chi phí thao tác được dùng khi lập \(g(n)\).

## 7. Ví dụ 1: đệ quy tuyến tính

~~~text
SUM(A, n):
    if n == 0:
        return 0
    return A[n - 1] + SUM(A, n - 1)
~~~

Đọc mã:

- Kích thước: số phần tử \(n\).
- Cơ sở: \(n=0\), chi phí \(\Theta(1)\).
- Số lời gọi con: một.
- Kích thước con: \(n-1\).
- Công việc ngoài lời gọi: một lần truy cập và một phép cộng, \(\Theta(1)\).

Truy hồi:

\[
T(n)=T(n-1)+\Theta(1),\qquad T(0)=\Theta(1).
\]

Khai triển:

\[
T(n)=T(0)+\Theta(1)+\cdots+\Theta(1)
=\Theta(n).
\]

Tên hàm là SUM không phải lý do để kết luận tuyến tính. Kết luận đến từ việc có đúng một lời gọi với kích thước giảm một và công việc hằng số tại mỗi mức.

## 8. Ví dụ 2: tìm kiếm nhị phân

~~~text
BINARY-SEARCH(A, left, right, key):
    if left > right:
        return NOT_FOUND

    mid = floor((left + right) / 2)

    if A[mid] == key:
        return mid
    if key < A[mid]:
        return BINARY-SEARCH(A, left, mid - 1, key)
    return BINARY-SEARCH(A, mid + 1, right, key)
~~~

Đặt \(n=right-left+1\). Mỗi lần:

- Có tối đa một lời gọi đệ quy được thực hiện.
- Đoạn tìm kiếm mới có kích thước không quá \(\lceil n/2\rceil\), vì phép chia chỉ số và việc bỏ phần tử giữa có thể làm hai phía lệch nhau một phần tử.
- Tính mid và so sánh tốn \(\Theta(1)\).

Worst-case:

\[
T(n)=T(\lceil n/2\rceil)+\Theta(1),
\qquad T(0)=\Theta(1).
\]

Mỗi mức giảm kích thước một nửa, nên có \(\Theta(\log n)\) mức:

\[
T(n)=\Theta(\log n).
\]

Trong best-case, khóa nằm ngay tại mid đầu tiên, nên thời gian là \(\Theta(1)\). Vì vậy cần phân biệt truy hồi worst-case với đường chạy best-case.

Điểm cần chú ý: mã có hai câu lệnh return đệ quy, nhưng chúng nằm ở hai nhánh loại trừ nhau. Một lần gọi không thực hiện cả hai lời gọi con.

## 9. Ví dụ 3: mergesort

~~~text
MERGE-SORT(A, left, right):
    if left >= right:
        return

    mid = floor((left + right) / 2)
    MERGE-SORT(A, left, mid)
    MERGE-SORT(A, mid + 1, right)
    MERGE(A, left, mid, right)
~~~

Đặt \(n=right-left+1\). Mã tạo hai lời gọi:

- Đoạn trái có kích thước \(\lceil n/2\rceil\).
- Đoạn phải có kích thước \(\lfloor n/2\rfloor\).
- Sau hai lời gọi, MERGE xử lý tổng cộng \(n\) phần tử trong \(\Theta(n)\) thời gian.

Truy hồi:

\[
T(n)=T(\lceil n/2\rceil)
+T(\lfloor n/2\rfloor)+\Theta(n).
\]

Trong mô hình đơn giản hóa với \(n\) là lũy thừa của 2:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Có \(\Theta(\log n)\) mức, mỗi mức có tổng công việc \(\Theta(n)\), nên:

\[
T(n)=\Theta(n\log n).
\]

Điều quan trọng là ta suy ra hai lời gọi từ hai dòng mã và chi phí merge từ vòng lặp trong MERGE. Nếu một biến thể chỉ trộn một phần dữ liệu hoặc bỏ qua nhánh rỗng, phải lập lại mô hình theo đúng mã đó.

## 10. Ví dụ 4: quicksort và kích thước con không cố định

~~~text
QUICK-SORT(A, low, high):
    if low >= high:
        return

    p = PARTITION(A, low, high)
    QUICK-SORT(A, low, p - 1)
    QUICK-SORT(A, p + 1, high)
~~~

Đặt \(n=high-low+1\). PARTITION thường tốn \(\Theta(n)\). Hai lời gọi có kích thước:

\[
n_1=p-low,\qquad n_2=high-p,
\]

và:

\[
n_1+n_2=n-1.
\]

Truy hồi theo kích thước thực tế:

\[
T(n)=T(n_1)+T(n_2)+\Theta(n).
\]

Không thể kết luận hai nhánh đều có kích thước \(n/2\) nếu mã không bảo đảm pivot chia đôi.

Trong trường hợp cân bằng:

\[
T(n)=2T(n/2)+\Theta(n)
=\Theta(n\log n).
\]

Trong trường hợp lệch cực đại:

\[
T(n)=T(n-1)+T(0)+\Theta(n)
=\Theta(n^2).
\]

Đây là lý do quicksort có worst-case bậc hai dù thường có hiệu năng kỳ vọng \(O(n\log n)\) với cơ chế chọn pivot thích hợp và giả định phân phối phù hợp.

## 11. Ví dụ 5: Fibonacci đệ quy ngây thơ

~~~text
FIB(n):
    if n <= 1:
        return n
    return FIB(n - 1) + FIB(n - 2)
~~~

Mỗi lời gọi không phải cơ sở tạo hai lời gọi con với kích thước \(n-1\) và \(n-2\). Phần việc ngoài lời gọi là hằng số:

\[
T(n)=T(n-1)+T(n-2)+\Theta(1).
\]

Đây là truy hồi khác với:

\[
2T(n/2)+\Theta(1).
\]

Không thể áp dụng định lý Master cơ bản cho truy hồi Fibonacci này. Nghiệm tăng theo hàm mũ:

\[
T(n)=\Theta(\varphi^n),
\qquad
\varphi=\frac{1+\sqrt5}{2}.
\]

Nếu thêm memoization, mỗi trạng thái \(FIB(k)\) chỉ được tính một lần. Khi đó số trạng thái là \(n+1\), mỗi trạng thái có công việc hằng số ngoài các lần tra cứu:

\[
T(n)=\Theta(n).
\]

Chỉ thay đổi cách lưu kết quả đã làm thay đổi cấu trúc cây lời gọi và truy hồi.

## 12. Lời gọi trong vòng lặp

Vòng lặp bao quanh lời gọi đệ quy làm số cây con tăng lên.

### 12.1. Gọi một lần ở mỗi vòng lặp

~~~text
REPEAT-RECURSIVE(n):
    if n <= 1:
        return
    for i = 1 to 3:
        REPEAT-RECURSIVE(n / 2)
~~~

Vòng lặp chạy đúng ba lần. Mỗi lần gọi một bài toán kích thước \(n/2\):

\[
T(n)=3T(n/2)+\Theta(1).
\]

Ba lời gọi là hệ số 3, không phải chi phí \(\Theta(n)\).

### 12.2. Số lời gọi phụ thuộc n

~~~text
REPEAT-N(n):
    if n <= 1:
        return
    for i = 1 to n:
        REPEAT-N(n / 2)
~~~

Mỗi nút tạo \(n\) lời gọi con, mỗi lời gọi có kích thước \(n/2\):

\[
T(n)=nT(n/2)+\Theta(n).
\]

Hệ số trước \(T(n/2)\) phụ thuộc \(n\). Không được coi đây là truy hồi Master với hằng số \(a\).

### 12.3. Vòng lặp chỉ chạy sau đệ quy

~~~text
AFTER-RECURSION(n):
    if n <= 1:
        return
    AFTER-RECURSION(n / 2)
    for i = 1 to n:
        work()
~~~

Có một lời gọi con kích thước \(n/2\) và một vòng lặp tuyến tính:

\[
T(n)=T(n/2)+\Theta(n)=\Theta(n).
\]

Vị trí vòng lặp trước hay sau lời gọi không đổi tổng thời gian trong mô hình tuần tự, nhưng phải đếm nó đúng một lần tại mỗi nút.

## 13. Lời gọi đệ quy trên các kích thước không bằng nhau

Một hàm có thể chia bài toán theo tỷ lệ khác nhau:

~~~text
SPLIT(n):
    if n <= 2:
        return
    SPLIT(floor(n / 3))
    SPLIT(n - floor(n / 3))
    work_linear(n)
~~~

Kích thước hai con xấp xỉ \(n/3\) và \(2n/3\), nên:

\[
T(n)=T(n/3)+T(2n/3)+\Theta(n).
\]

Đây là cây đệ quy không cân bằng. Không được thay bằng \(2T(n/2)+\Theta(n)\) chỉ vì có hai lời gọi. Số nhánh bằng nhau không đồng nghĩa kích thước nhánh bằng nhau.

Khi các nhánh không đều, có thể dùng cây đệ quy với kích thước từng nhánh, phép thế, hoặc một định lý tổng quát hơn như Akra–Bazzi nếu các giả định của định lý được thỏa mãn.

## 14. Truy hồi worst-case, best-case và average-case

Một câu lệnh điều kiện có thể tạo các đường chạy khác nhau. Hãy lập truy hồi tương ứng với câu hỏi cần trả lời.

### 14.1. Worst-case

Với quicksort, pivot có thể chia thành các phần rất không đều. Worst-case chọn kích thước nhánh làm tổng công việc lớn nhất:

\[
T_{\mathrm{worst}}(n)
=\max_{0\le k<n}
\left(
T_{\mathrm{worst}}(k)
+T_{\mathrm{worst}}(n-1-k)
+\Theta(n)
\right).
\]

### 14.2. Best-case

Best-case chọn đường phân hoạch cân bằng nhất có thể:

\[
T_{\mathrm{best}}(n)
=\min_{0\le k<n}
\left(
T_{\mathrm{best}}(k)
+T_{\mathrm{best}}(n-1-k)
+\Theta(n)
\right).
\]

### 14.3. Expected time

Nếu pivot được chọn ngẫu nhiên, chi phí là biến ngẫu nhiên. Ta lấy kỳ vọng trên lựa chọn pivot:

\[
\mathbb E[T(n)]
=\mathbb E[T(K)]
+\mathbb E[T(n-1-K)]
+\Theta(n),
\]

trong đó \(K\) là số phần tử rơi vào một phía của pivot. Nếu pivot có thứ hạng đều từ 0 đến \(n-1\), có thể viết:

\[
\mathbb E[T(n)]
=\frac1n\sum_{k=0}^{n-1}
\left(
\mathbb E[T(k)]
+\mathbb E[T(n-1-k)]
\right)+\Theta(n).
\]

Không được thay expected recurrence bằng worst-case recurrence hoặc ngược lại. Cần nêu rõ xác suất được lấy trên dữ liệu, lựa chọn ngẫu nhiên của thuật toán hay cả hai.

## 15. Phân biệt thời gian và bộ nhớ

Một hàm đệ quy có thể có truy hồi thời gian và truy hồi bộ nhớ khác nhau.

### 15.1. Tổng thời gian của các lời gọi tuần tự

~~~text
TWO-CALLS(n):
    if n <= 1:
        return
    TWO-CALLS(n / 2)
    TWO-CALLS(n / 2)
~~~

Hai lời gọi chạy tuần tự, nên tổng thời gian cộng lại:

\[
T(n)=2T(n/2)+\Theta(1).
\]

### 15.2. Độ sâu ngăn xếp

Trong cùng ví dụ, lời gọi thứ hai chỉ bắt đầu sau khi lời gọi thứ nhất kết thúc. Ngăn xếp lời gọi của nhánh thứ nhất được giải phóng trước khi nhánh thứ hai hoàn tất. Độ sâu ngăn xếp là:

\[
S(n)=S(n/2)+\Theta(1)=\Theta(\log n).
\]

Vì vậy, tổng thời gian là \(\Theta(n)\), nhưng ngăn xếp phụ chỉ là \(\Theta(\log n)\), không phải \(\Theta(n)\).

### 15.3. Hai nhánh chạy song song

Nếu hai lời gọi chạy đồng thời trên hai bộ xử lý, cần phân biệt:

- **Work:** tổng số công việc của cả hai nhánh.
- **Span:** độ dài đường phụ thuộc dài nhất trong mô hình song song.
- **Space:** bộ nhớ cực đại mà các nhánh đồng thời giữ.

Không thể lấy truy hồi tuần tự rồi gọi nó là thời gian song song. Mô hình thực thi phải được xác định trước.

## 16. Đệ quy đuôi và cách triển khai

Đệ quy đuôi là trường hợp lời gọi đệ quy là thao tác cuối cùng của hàm:

~~~text
SUM-TAIL(A, i, n, acc):
    if i == n:
        return acc
    return SUM-TAIL(A, i + 1, n, acc + A[i])
~~~

Truy hồi thời gian vẫn là:

\[
T(n)=T(n-1)+\Theta(1)=\Theta(n).
\]

Nếu ngôn ngữ hoặc trình biên dịch tối ưu hóa đệ quy đuôi thành vòng lặp, bộ nhớ ngăn xếp có thể giảm từ \(\Theta(n)\) xuống \(\Theta(1)\). Nếu không có tối ưu hóa đó, độ sâu lời gọi vẫn là \(\Theta(n)\).

Tối ưu hóa đệ quy đuôi thay đổi chi phí bộ nhớ và cách triển khai, nhưng không tự làm giảm số bước tính toán tuyến tính.

## 17. Đệ quy có xử lý trước hoặc sau dữ liệu

Không phải mọi công việc tại nút đều là vòng lặp đơn giản. Có thể có cấp phát, sao chép hoặc kết hợp kết quả.

~~~text
COPY-THEN-RECURSE(A, n):
    if n <= 1:
        return
    B = copy_first_half(A)
    C = copy_second_half(A)
    COPY-THEN-RECURSE(B, length(B))
    COPY-THEN-RECURSE(C, length(C))
    combine(B, C)
~~~

Nếu tổng chi phí sao chép và kết hợp là \(\Theta(n)\), truy hồi thời gian là:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Nhưng bộ nhớ phụ cần xét riêng. Nếu B và C cùng tồn tại cho đến khi hai lời gọi hoàn tất, dữ liệu tạm có thể chiếm \(\Theta(n)\) ở một mức. Nếu các vùng nhớ được tái sử dụng, mức sử dụng cực đại có thể khác.

Khi lập truy hồi bộ nhớ, phải đọc thời điểm cấp phát và giải phóng, không chỉ đếm số câu lệnh cấp phát.

## 18. Các lỗi thường gặp khi suy ra truy hồi

- **Đoán từ tên thuật toán.** Hãy đọc đối số của từng lời gọi và nhánh thực tế.
- **Đếm số câu lệnh thay cho số lời gọi được thực thi.** Hai nhánh loại trừ nhau chỉ chạy một nhánh.
- **Bỏ qua lời gọi trong vòng lặp.** Một lời gọi đặt trong vòng lặp có thể được thực hiện nhiều lần.
- **Coi mọi nhánh là bằng nhau.** Kích thước con phải được suy ra từ chỉ số hoặc đối số.
- **Bỏ sót công việc ngoài lời gọi.** Phân hoạch, sao chép, merge và vòng lặp đều đóng góp vào \(g(n)\).
- **Tính công việc của lời gọi con hai lần.** Đã có \(T(n_i)\) thì không đưa lại chi phí bên trong nó vào \(g(n)\).
- **Dùng một tham số kích thước không đủ.** Đồ thị có thể cần cả \(V\) và \(E\); thuật toán số học có thể cần số bit.
- **Nhầm thời gian với ngăn xếp.** Tổng số lời gọi không bằng độ sâu đệ quy.
- **Nhầm tuần tự với song song.** Hai lời gọi tuần tự cộng work; thực thi song song cần mô hình span.
- **Không nêu loại phân tích.** Worst-case, best-case và expected có thể có truy hồi khác nhau.
- **Áp dụng Master máy móc.** Master cơ bản cần số nhánh và kích thước con phù hợp dạng chuẩn.
- **Bỏ qua trường hợp cơ sở.** Điều kiện dừng quyết định độ cao cây và chi phí ở lá.

## 19. Bài thực hành có hướng dẫn: đọc một hàm đệ quy lạ

Xét mã:

~~~text
MYSTERY(A, l, r):
    n = r - l + 1
    if n <= 2:
        return DIRECT(A, l, r)

    for i = l to r:
        inspect(A[i])

    m = l + floor(n / 3)
    MYSTERY(A, l, m)
    MYSTERY(A, m + 1, r)
~~~

Không dùng tên MYSTERY để đoán thuật toán. Hãy đọc từng thành phần:

1. Kích thước \(n=r-l+1\).
2. Cơ sở \(n\le2\), chi phí hằng số nếu DIRECT xử lý tối đa hai phần tử.
3. Vòng lặp kiểm tra \(n\) phần tử, chi phí \(\Theta(n)\).
4. Lời gọi trái có kích thước \(\lfloor n/3\rfloor+1\), tùy cách chia chỉ số.
5. Lời gọi phải có kích thước xấp xỉ \(2n/3\).
6. Cả hai lời gọi đều chạy.

Truy hồi tiệm cận:

\[
T(n)=T(n/3)+T(2n/3)+\Theta(n),
\]

với sai khác làm tròn không ảnh hưởng bậc tăng trưởng trong mô hình chuẩn.

Đây là bài toán chia không đều. Ta không thay nó bằng \(2T(n/2)+\Theta(n)\) chỉ vì có hai lời gọi. Với hai tỷ lệ con \(1/3\) và \(2/3\), tổng kích thước con vẫn là \(n\), và tổng công việc ở mỗi mức có bậc \(\Theta(n)\). Cây có chiều cao \(\Theta(\log n)\), nên tổng thời gian là:

\[
T(n)=\Theta(n\log n).
\]

Ví dụ này cho thấy chỉ cần đọc kỹ đối số gọi đệ quy là đã có thể tránh được một truy hồi sai.

## 20. Bài thực hành: lập bảng trước khi viết phương trình

Xét:

~~~text
PROCESS(A, n):
    if n <= 1:
        return
    // Giả sử scan đọc và xử lý n phần tử.
    scan(A, n)
    if condition(A):
        PROCESS(A, floor(n / 2))
    else:
        PROCESS(A, n - 1)
        PROCESS(A, n - 1)
~~~

Bảng phân tích:

| Thành phần | Nhánh condition đúng | Nhánh condition sai |
|---|---|---|
| Điều kiện dừng | \(n\le1\) | \(n\le1\) |
| Số lời gọi con | 1 | 2 |
| Kích thước con | \(\lfloor n/2\rfloor\) | \(n-1,n-1\) |
| Công việc scan | \(\Theta(n)\) | \(\Theta(n)\) |
| Truy hồi | \(T(n/2)+\Theta(n)\) | \(2T(n-1)+\Theta(n)\) |

Nếu điều kiện phụ thuộc dữ liệu, hai nhánh có thể dẫn đến chi phí rất khác nhau. Worst-case phải xét nhánh có tổng chi phí lớn nhất có thể xảy ra; average-case cần mô hình xác suất của condition và dữ liệu.

Không được cộng hai nhánh thành \(T(n/2)+2T(n-1)\), vì chúng loại trừ nhau.

## 21. Từ truy hồi đến nghiệm: chọn công cụ phù hợp

Sau khi lập truy hồi, hãy nhìn vào cấu trúc của nó:

| Dạng truy hồi | Công cụ thường phù hợp |
|---|---|
| \(T(n)=T(n-1)+g(n)\) | Khai triển tổng |
| \(T(n)=aT(n/b)+g(n)\) | Cây đệ quy hoặc định lý Master |
| \(T(n)=T(n/3)+T(2n/3)+g(n)\) | Cây đệ quy hoặc Akra–Bazzi |
| \(T(n)=T(n-1)+T(n-2)+O(1)\) | Phương trình đặc trưng hoặc cây đệ quy |
| \(T(n)=nT(n/2)+g(n)\) | Khai triển hoặc phân tích theo mức, không dùng Master hằng số nhánh |
| \(T(n)=T(n/2)+T(n/4)+g(n)\) | Cây đệ quy hoặc công cụ cho nhánh không đều |

Không cần giải truy hồi ngay khi nhìn thấy nó. Trước hết kiểm tra xem truy hồi có đúng với mã và đúng loại phân tích không.

## 22. Kiểm chứng truy hồi bằng kích thước nhỏ

Một cách phát hiện lỗi là mô phỏng cấu trúc lời gọi với vài kích thước nhỏ:

- \(n=0\) hoặc \(n=1\): hàm có dừng không?
- \(n=2\): có bao nhiêu lời gọi con?
- \(n=3\) hoặc \(n=4\): các kích thước con có đúng như phương trình?
- \(n\) không chia hết cho \(b\): làm tròn có tạo nhánh rỗng hoặc nhánh lệch không?

Ví dụ, nếu mã gọi hai đoạn \([l,m]\) và \([m+1,r]\), hãy thử \(n=5\). Kích thước hai đoạn có thể là 2 và 3, không phải chính xác 2.5. Kết luận tiệm cận có thể vẫn giữ, nhưng truy hồi chính xác cần phản ánh phép làm tròn.

Một bảng nhỏ không thay thế chứng minh, nhưng rất hữu ích để phát hiện việc đếm nhầm nhánh hoặc bỏ sót trường hợp cơ sở.

## 23. Phân tích chi phí khi kích thước không giảm đều

Một lời gọi con không nhất thiết nhỏ hơn lời gọi cha theo cùng một tỷ lệ. Ví dụ:

~~~text
REDUCE(n):
    if n <= 1:
        return
    REDUCE(n - floor(sqrt(n)))
~~~

Truy hồi là:

\[
T(n)=T(n-\lfloor\sqrt n\rfloor)+\Theta(1).
\]

Không thể coi chiều sâu là \(\Theta(\log n)\), vì mỗi bước chỉ giảm khoảng \(\sqrt n\), không giảm theo tỷ lệ cố định. Cần phân tích số bước cho đến khi chạm điều kiện dừng.

Một cách ước lượng là so sánh quá trình với phương trình vi phân:

\[
\frac{dn}{dk}\approx-\sqrt n.
\]

Tích phân cho:

\[
2\sqrt n\approx-k+C,
\]

nên số bước có bậc \(\Theta(\sqrt n)\). Với công việc hằng số mỗi bước:

\[
T(n)=\Theta(\sqrt n).
\]

Đây là ví dụ cho thấy kích thước giảm không đều đòi hỏi phân tích riêng.

## 24. Đọc mã đệ quy có memoization

Memoization lưu kết quả của trạng thái đã tính để tránh giải lại cùng một bài toán con.

~~~text
FIB-MEMO(n, memo):
    if n <= 1:
        return n
    if memo[n] is known:
        return memo[n]
    memo[n] = FIB-MEMO(n - 1, memo)
             + FIB-MEMO(n - 2, memo)
    return memo[n]
~~~

Nếu mỗi trạng thái \(0,1,\ldots,n\) chỉ được tính một lần, có \(n+1\) trạng thái. Mỗi trạng thái thực hiện số phép toán hằng số và tối đa hai lần tra cứu trạng thái con:

\[
T(n)=\Theta(n).
\]

Độ sâu ngăn xếp vẫn là \(\Theta(n)\) trong cách cài đặt đệ quy này, vì nhánh \(n-1\) tạo một chuỗi lời gọi dài. Mảng memo cần \(\Theta(n)\) ô.

Đừng lập truy hồi bằng cách đếm mọi lần xuất hiện của câu lệnh gọi mà bỏ qua cache. Lời gọi vào một trạng thái đã biết có chi phí tra cứu, không tạo thêm cây tính toán đầy đủ.

## 25. Checklist trước khi chấp nhận một truy hồi

Trước khi giải, hãy tự kiểm tra:

- [ ] Tham số kích thước được định nghĩa rõ.
- [ ] Điều kiện cơ sở khớp với mã.
- [ ] Chi phí trường hợp cơ sở đã được ghi.
- [ ] Đã đếm số lời gọi thực sự được thực hiện.
- [ ] Đã phân biệt các lời gọi cùng được thực thi với các nhánh loại trừ nhau.
- [ ] Đã tính kích thước từng bài toán con từ đối số truyền vào.
- [ ] Đã tính số lần lời gọi nằm trong vòng lặp.
- [ ] Đã đếm công việc ngoài lời gọi con đúng một lần.
- [ ] Đã nêu worst-case, best-case hay expected.
- [ ] Đã tách truy hồi thời gian khỏi truy hồi bộ nhớ.
- [ ] Đã kiểm tra làm tròn, nhánh rỗng và kích thước nhỏ.
- [ ] Công cụ giải được chọn phù hợp với dạng truy hồi.

## 26. Bài tập tự kiểm tra

**Câu 1.** Một hàm gọi đệ quy đúng một lần với kích thước \(n-1\) và làm \(\Theta(1)\) công việc tại mỗi lời gọi. Truy hồi là gì và nghiệm có bậc nào?

**Đáp án:** \(T(n)=T(n-1)+\Theta(1)\), với cơ sở hằng số; nghiệm \(\Theta(n)\).

**Câu 2.** Trong tìm kiếm nhị phân đệ quy, mã có hai câu lệnh gọi ở hai nhánh return. Vì sao hệ số không phải 2?

**Đáp án:** Hai nhánh loại trừ nhau; một lần gọi chỉ thực hiện tối đa một lời gọi con.

**Câu 3.** Một vòng lặp chạy \(n\) lần và mỗi lần gọi hàm trên kích thước \(n/2\). Phần đệ quy của truy hồi là gì?

**Đáp án:** \(nT(n/2)\), vì có \(n\) lời gọi con.

**Câu 4.** Trong mergesort, vì sao có hạng \(\Theta(n)\) ngoài hai lời gọi con?

**Đáp án:** Vì thao tác trộn phải đọc và ghi tổng cộng tỷ lệ với \(n\) phần tử.

**Câu 5.** Quicksort luôn có hai lời gọi con. Vì sao không thể luôn viết \(2T(n/2)\)?

**Đáp án:** Kích thước hai đoạn phụ thuộc vị trí pivot; chúng có thể rất lệch và chỉ có tổng kích thước xấp xỉ \(n-1\).

**Câu 6.** Fibonacci đệ quy ngây thơ và Fibonacci có memoization khác nhau ở điểm nào?

**Đáp án:** Bản ngây thơ tính lặp lại nhiều trạng thái; memoization tính mỗi trạng thái một lần, giảm thời gian từ hàm mũ xuống \(\Theta(n)\).

**Câu 7.** Hai lời gọi đệ quy chạy tuần tự có làm tổng thời gian cộng lại không?

**Đáp án:** Có. Thời gian tổng bằng thời gian của cả hai lời gọi cộng công việc tại nút.

**Câu 8.** Tổng thời gian \(\Theta(n)\) có nghĩa ngăn xếp đệ quy cũng \(\Theta(n)\) không?

**Đáp án:** Không nhất thiết. Ví dụ hai nhánh chia đôi có tổng thời gian \(\Theta(n)\) nhưng độ sâu ngăn xếp tuần tự là \(\Theta(\log n)\).

**Câu 9.** Khi nào cần mô hình expected recurrence?

**Đáp án:** Khi đường chạy hoặc kích thước lời gọi con phụ thuộc vào lựa chọn ngẫu nhiên, chẳng hạn pivot ngẫu nhiên, và câu hỏi cần kỳ vọng theo phân phối đó.

**Câu 10.** Vì sao phải kiểm tra mã với kích thước nhỏ trước khi giải truy hồi?

**Đáp án:** Để phát hiện sai số lời gọi, nhánh không được thực thi, trường hợp cơ sở bị bỏ sót và sai khác do làm tròn.

---

Truy hồi phải xuất phát từ cấu trúc thực thi của mã. Hãy xác định tham số kích thước, điều kiện dừng, số lời gọi thực sự chạy, kích thước của từng bài toán con và công việc tại lời gọi hiện tại. Đặc biệt chú ý lời gọi nằm trong vòng lặp, các nhánh loại trừ nhau, kích thước con không cân bằng, memoization và sự khác biệt giữa thời gian với bộ nhớ ngăn xếp. Khi phương trình đã phản ánh đúng mã và đúng loại phân tích, ta mới chọn công cụ giải thích hợp và diễn giải kết quả theo mô hình đã nêu.
