# Nghiệm truy hồi Fibonacci và khác biệt giữa giá trị trả về với số lời gọi

Dãy Fibonacci là một ví dụ điển hình để thấy hai đại lượng rất khác nhau có thể cùng xuất hiện trong một thuật toán đệ quy: **giá trị mà hàm trả về** và **số lần hàm được gọi**. Cả hai đều có thể được mô tả bằng truy hồi, nhưng chúng không phải cùng một đại lượng và không thể dùng nghiệm của truy hồi này thay cho nghiệm của truy hồi kia.

Với quy ước \(F_0=0\), \(F_1=1\), dãy Fibonacci được xác định bởi:

\[
F_n=F_{n-1}+F_{n-2}\qquad(n\geq2)
\]

Hàm đệ quy trực tiếp tính \(F_n\) thường gọi lại chính nó ở hai chỉ số \(n-1\) và \(n-2\). Vì vậy, truy hồi mô tả giá trị trả về có dạng giống truy hồi của số lời gọi, nhưng truy hồi số lời gọi còn phải cộng thêm một đơn vị cho lần gọi hiện tại. Sự khác biệt nhỏ trong công thức dẫn đến ý nghĩa và kết quả khác nhau.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, hệ thức truy hồi, vòng lặp, xác suất và các mô hình chi phí. Bài học này thuộc chương **Giải truy hồi** và tập trung vào nghiệm Fibonacci, số lời gọi của đệ quy ngây thơ, số phép cộng, độ dài biểu diễn kết quả và sự khác nhau giữa các thuật toán cùng tính một giá trị.

Sau bài học, bạn có thể:

- Viết và giải truy hồi xác định giá trị Fibonacci.
- Dùng phương trình đặc trưng để tìm công thức đóng của \(F_n\).
- Lập truy hồi riêng cho số lần gọi hàm và số phép cộng trong đệ quy ngây thơ.
- Giải thích vì sao giá trị trả về, số lời gọi và số phép toán là những đại lượng khác nhau.
- Chứng minh số lời gọi của đệ quy ngây thơ tăng theo hàm mũ.
- Phân tích độ sâu ngăn xếp và phân biệt nó với tổng số lời gọi.
- So sánh đệ quy ngây thơ, đệ quy có ghi nhớ và thuật toán lặp.
- Phân biệt mô hình chi phí đơn vị với chi phí theo số bit của số nguyên lớn.

## 1. Dãy Fibonacci và truy hồi xác định giá trị

Dãy Fibonacci bắt đầu như sau:

\[
0,\ 1,\ 1,\ 2,\ 3,\ 5,\ 8,\ 13,\ 21,\ 34,\ldots
\]

Hai giá trị đầu tiên là điều kiện cơ sở:

\[
F_0=0,\qquad F_1=1
\]

Từ chỉ số 2 trở đi, mỗi giá trị bằng tổng hai giá trị liền trước:

\[
F_n=F_{n-1}+F_{n-2}
\]

Ví dụ:

\[
\begin{aligned}
F_2&=F_1+F_0=1\\
F_3&=F_2+F_1=2\\
F_4&=F_3+F_2=3\\
F_5&=F_4+F_3=5\\
F_6&=F_5+F_4=8
\end{aligned}
\]

Ở đây, \(F_n\) là **giá trị toán học cần tính**. Truy hồi trên không nói trực tiếp rằng thuật toán phải gọi hàm bao nhiêu lần, thực hiện bao nhiêu phép cộng hay dùng bao nhiêu bộ nhớ.

### 1.1. Cài đặt đệ quy trực tiếp

Một cách viết trực tiếp từ định nghĩa là:

    function fib(n):
        if n <= 1:
            return n
        return fib(n - 1) + fib(n - 2)

Với đầu vào không âm, hàm trả về đúng \(F_n\). Hai nhánh đệ quy tính hai số hạng đứng trước, rồi cộng kết quả.

Ví dụ, lời gọi fib(5) trả về:

\[
fib(5)=fib(4)+fib(3)=3+2=5
\]

Giá trị trả về là 5. Nhưng để có kết quả đó, hàm đã gọi chính nó nhiều lần. Số lời gọi không phải 5 và cũng không bằng giá trị trả về.

### 1.2. Một đại lượng có thể có nhiều truy hồi

Khi phân tích hàm fib, ta có thể đặt các ký hiệu khác nhau:

- \(F_n\): giá trị Fibonacci được trả về.
- \(C(n)\): tổng số lần hàm fib được gọi, kể cả lời gọi hiện tại và các lời gọi cơ sở.
- \(A(n)\): số phép cộng được thực hiện trong toàn bộ cây lời gọi.
- \(D(n)\): độ sâu lời gọi lớn nhất.
- \(T(n)\): thời gian chạy theo một mô hình chi phí cụ thể.

Mỗi đại lượng cần được định nghĩa trước khi lập truy hồi. Nếu dùng cùng ký hiệu T cho tất cả, ta dễ nhầm giá trị kết quả với chi phí tính ra kết quả.

## 2. Giải truy hồi Fibonacci bằng phương trình đặc trưng

Ta cần tìm công thức đóng cho:

\[
F_0=0,\qquad F_1=1,\qquad
F_n=F_{n-1}+F_{n-2}
\]

Đây là truy hồi tuyến tính thuần nhất bậc hai với hệ số hằng. Ta thử nghiệm dạng:

\[
F_n=r^n
\]

Thay vào truy hồi:

\[
r^n=r^{n-1}+r^{n-2}
\]

Với \(r\neq0\), chia hai vế cho \(r^{n-2}\):

\[
r^2-r-1=0
\]

Đây là **phương trình đặc trưng**.

### 2.1. Tìm hai nghiệm

Giải phương trình bậc hai:

\[
r=\frac{1\pm\sqrt5}{2}
\]

Đặt:

\[
\varphi=\frac{1+\sqrt5}{2}
\]

và:

\[
\psi=\frac{1-\sqrt5}{2}
\]

Ta có:

\[
\varphi\approx1.618,\qquad
\psi\approx-0.618
\]

Hai nghiệm phân biệt nên nghiệm tổng quát có dạng:

\[
F_n=\alpha\varphi^n+\beta\psi^n
\]

Trong đó \(\alpha,\beta\) được xác định bằng điều kiện cơ sở.

### 2.2. Dùng điều kiện cơ sở

Với \(n=0\):

\[
F_0=\alpha+\beta=0
\]

Do đó:

\[
\beta=-\alpha
\]

Với \(n=1\):

\[
F_1=\alpha\varphi+\beta\psi=1
\]

Thay \(\beta=-\alpha\):

\[
\alpha(\varphi-\psi)=1
\]

Mà:

\[
\varphi-\psi=\sqrt5
\]

nên:

\[
\alpha=\frac1{\sqrt5},\qquad
\beta=-\frac1{\sqrt5}
\]

Ta thu được công thức Binet:

\[
\boxed{
F_n=\frac{\varphi^n-\psi^n}{\sqrt5}
}
\]

Công thức này cho giá trị Fibonacci trực tiếp theo n, không cần tính lần lượt mọi số hạng trước đó.

### 2.3. Tốc độ tăng của giá trị Fibonacci

Ta có:

\[
|\psi|<1<\varphi
\]

Khi n tăng, \(\psi^n\) tiến về 0, còn \(\varphi^n\) tăng theo hàm mũ. Vì vậy:

\[
F_n\sim\frac{\varphi^n}{\sqrt5}
\]

và:

\[
\boxed{F_n=\Theta(\varphi^n)}
\]

Ký hiệu \(\sim\) ở đây có nghĩa tỉ số hai vế tiến đến 1 khi n tiến ra vô hạn. Kết luận \(\Theta(\varphi^n)\) nói rằng giá trị số Fibonacci tăng theo hàm mũ với cơ số \(\varphi\).

Đây là kết luận về **độ lớn của giá trị trả về**, chưa phải kết luận về thời gian chạy của một chương trình cụ thể.

## 3. Độ dài biểu diễn của giá trị Fibonacci

Giá trị \(F_n\) tăng theo hàm mũ, nhưng số bit cần để biểu diễn nó chỉ tăng tuyến tính theo n.

Số bit của một số nguyên dương x là:

\[
L(x)=\lfloor\log_2x\rfloor+1
\]

Vì \(F_n=\Theta(\varphi^n)\), với n đủ lớn:

\[
\begin{aligned}
L(F_n)
&=\log_2 F_n+O(1)\\
&=n\log_2\varphi+O(1)\\
&=\Theta(n)
\end{aligned}
\]

Như vậy:

- Giá trị số \(F_n\) có độ lớn \(\Theta(\varphi^n)\).
- Độ dài biểu diễn nhị phân của \(F_n\) là \(\Theta(n)\) bit.

Hai phát biểu không mâu thuẫn. Số lượng bit tăng tuyến tính có thể biểu diễn một giá trị tăng theo hàm mũ.

### 3.1. Ví dụ nhỏ

| n | \(F_n\) | Số bit nhị phân |
|---:|---:|---:|
| 0 | 0 | 1 theo cách biểu diễn số 0 |
| 1 | 1 | 1 |
| 2 | 1 | 1 |
| 3 | 2 | 2 |
| 4 | 3 | 2 |
| 5 | 5 | 3 |
| 6 | 8 | 4 |
| 7 | 13 | 4 |
| 8 | 21 | 5 |
| 9 | 34 | 6 |

Bảng cho thấy giá trị tăng nhanh hơn độ dài biểu diễn. Khi n lớn, số bit cần thiết tỉ lệ với n.

### 3.2. Hệ quả đối với phân tích thuật toán

Nếu mô hình xem mỗi số nguyên là một đơn vị có thể lưu và cộng trong thời gian hằng số, ta có thể đếm số phép cộng như các thao tác đơn vị.

Trong mô hình bit, một số nguyên có \(\Theta(n)\) bit không thể được xem là một đối tượng có kích thước cố định. Phép cộng hai số nguyên lớn thường tốn thời gian tuyến tính theo số bit của chúng. Vì vậy, cần phân biệt:

- Số phép cộng số học.
- Chi phí bit của các phép cộng.
- Số bit của kết quả.
- Bộ nhớ dùng để lưu các số trung gian.

Phần sau sẽ dùng cả hai mô hình để so sánh các cách tính Fibonacci.

## 4. Truy hồi của số lần gọi trong đệ quy ngây thơ

Xét lại hàm:

    function fib(n):
        if n <= 1:
            return n
        return fib(n - 1) + fib(n - 2)

Đặt \(C(n)\) là tổng số lần hàm fib được gọi khi thực hiện một lời gọi fib(n). Ta tính cả lời gọi đầu tiên và các lời gọi ở trường hợp cơ sở.

### 4.1. Điều kiện cơ sở của số lời gọi

Nếu n bằng 0 hoặc 1, hàm chỉ được gọi một lần rồi trả về:

\[
C(0)=1,\qquad C(1)=1
\]

Với \(n\geq2\), một lời gọi fib(n):

1. Tự tạo ra một lần gọi hiện tại.
2. Gọi fib(n-1).
3. Gọi fib(n-2).

Vì vậy:

\[
\boxed{
C(n)=1+C(n-1)+C(n-2)
}
\]

Số 1 đứng riêng là lần gọi fib(n) hiện tại. Hai hạng còn lại đếm toàn bộ lời gọi trong hai cây con.

Đây là truy hồi của **số lần gọi hàm**, không phải truy hồi xác định giá trị Fibonacci.

### 4.2. Giải truy hồi số lời gọi

Ta có:

\[
C(n)=C(n-1)+C(n-2)+1
\]

Đặt:

\[
G(n)=C(n)+1
\]

Khi đó:

\[
\begin{aligned}
G(n)
&=C(n)+1\\
&=C(n-1)+C(n-2)+2\\
&=(C(n-1)+1)+(C(n-2)+1)\\
&=G(n-1)+G(n-2)
\end{aligned}
\]

Điều kiện cơ sở:

\[
G(0)=2,\qquad G(1)=2
\]

Dãy G có cùng truy hồi Fibonacci, nhưng giá trị ban đầu bằng 2. Do đó:

\[
G(n)=2F_{n+1}
\]

Suy ra:

\[
\boxed{
C(n)=2F_{n+1}-1
}
\]

Đây là công thức chính xác cho số lần gọi trong cách cài đặt trên.

### 4.3. Bậc tiệm cận của số lời gọi

Từ công thức Binet:

\[
F_{n+1}=\Theta(\varphi^n)
\]

nên:

\[
C(n)=2F_{n+1}-1=\Theta(\varphi^n)
\]

Vì mỗi lần gọi có một lượng công việc điều khiển hằng số trong mô hình chi phí đơn vị, thời gian của đệ quy ngây thơ là:

\[
\boxed{
T_{\text{naive}}(n)=\Theta(\varphi^n)
}
\]

Số lời gọi tăng theo hàm mũ. Đây là nguyên nhân chính khiến cách cài đặt trực tiếp trở nên rất chậm khi n lớn.

## 5. Truy hồi của số phép cộng

Số lời gọi và số phép cộng cũng là hai đại lượng khác nhau.

Đặt \(A(n)\) là số phép cộng được thực hiện trong toàn bộ quá trình tính fib(n).

- Với n = 0 hoặc n = 1, không có phép cộng nào.
- Với n ≥ 2, lời gọi hiện tại thực hiện đúng một phép cộng sau khi hai lời gọi con trả về.

Do đó:

\[
A(0)=0,\qquad A(1)=0
\]

và:

\[
\boxed{
A(n)=A(n-1)+A(n-2)+1
}
\]

Truy hồi này giống truy hồi của C(n), nhưng điều kiện cơ sở khác.

Đặt \(H(n)=A(n)+1\). Ta có:

\[
H(n)=H(n-1)+H(n-2)
\]

với:

\[
H(0)=1,\qquad H(1)=1
\]

Do đó:

\[
H(n)=F_{n+1}
\]

và:

\[
\boxed{
A(n)=F_{n+1}-1
}
\]

Vì thế:

\[
A(n)=\Theta(\varphi^n)
\]

Mối quan hệ giữa số lời gọi và số phép cộng là:

\[
\boxed{C(n)=2A(n)+1}
\]

Điều này cũng có thể giải thích bằng cây lời gọi: mỗi nút không phải trường hợp cơ sở có đúng hai nút con. Trong một cây nhị phân đầy đủ, nếu có I nút trong thì tổng số nút là \(2I+1\). Ở đây I chính là số phép cộng.

## 6. Ví dụ: giá trị trả về không phải số lời gọi

Xét fib(5).

Giá trị trả về:

\[
F_5=5
\]

Số phép cộng:

\[
A(5)=F_6-1=8-1=7
\]

Số lời gọi:

\[
C(5)=2F_6-1=16-1=15
\]

Ba con số đều đúng nhưng đo các đại lượng khác nhau:

| Đại lượng | Giá trị khi n = 5 | Ý nghĩa |
|---|---:|---|
| \(F_5\) | 5 | Giá trị Fibonacci trả về |
| \(A(5)\) | 7 | Số phép cộng trong cây lời gọi |
| \(C(5)\) | 15 | Tổng số lần hàm được gọi |

Có thể liệt kê các giá trị theo n:

| n | \(F_n\) | \(A(n)\) | \(C(n)\) |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 1 |
| 1 | 1 | 0 | 1 |
| 2 | 1 | 1 | 3 |
| 3 | 2 | 2 | 5 |
| 4 | 3 | 4 | 9 |
| 5 | 5 | 7 | 15 |
| 6 | 8 | 12 | 25 |
| 7 | 13 | 20 | 41 |

Bảng giúp phát hiện một lỗi suy luận phổ biến: không thể lấy giá trị \(F_n\) làm số phép toán hoặc số lời gọi. Cần lập truy hồi riêng cho từng đại lượng.

### 6.1. Vì sao hai đại lượng lại có cùng bậc?

Ta có:

\[
F_n=\Theta(\varphi^n)
\]

và:

\[
C(n)=2F_{n+1}-1=\Theta(\varphi^n)
\]

Cả giá trị Fibonacci lẫn số lời gọi đều có cùng bậc tăng trưởng theo hàm mũ với cơ số \(\varphi\). Nhưng điều đó không có nghĩa chúng bằng nhau.

Một đại lượng đo kết quả số học; đại lượng còn lại đo quy mô cây thực thi. Chúng cùng bậc vì sau phép đổi biến \(G(n)=C(n)+1\), truy hồi của G có cùng phương trình đặc trưng Fibonacci, không phải vì giá trị trả về đếm số lời gọi.

## 7. Cây lời gọi của Fibonacci

Cây lời gọi thể hiện trực quan việc các bài toán con bị tính lặp lại.

Ví dụ, fib(5) tạo cấu trúc:

    fib(5)
    ├── fib(4)
    │   ├── fib(3)
    │   │   ├── fib(2)
    │   │   │   ├── fib(1)
    │   │   │   └── fib(0)
    │   │   └── fib(1)
    │   └── fib(2)
    │       ├── fib(1)
    │       └── fib(0)
    └── fib(3)
        ├── fib(2)
        │   ├── fib(1)
        │   └── fib(0)
        └── fib(1)

Một số trạng thái như fib(3), fib(2), fib(1) xuất hiện nhiều lần. Các lời gọi có cùng tham số nhưng vẫn tính lại cùng một giá trị.

Cây có 15 nút lời gọi và 7 nút nội bộ thực hiện phép cộng. Các lá là những lời gọi fib(0) hoặc fib(1).

### 7.1. Tổng số nút và số nút nội bộ

Mỗi nút nội bộ có hai con. Nếu I là số nút nội bộ và L là số lá, thì:

\[
L=I+1
\]

Tổng số nút:

\[
N=I+L=2I+1
\]

Trong cây Fibonacci ngây thơ:

\[
I=A(n),\qquad N=C(n)
\]

nên:

\[
C(n)=2A(n)+1
\]

Cách đếm bằng cấu trúc cây độc lập với cách giải truy hồi và cho một kiểm tra chéo hữu ích.

### 7.2. Số trạng thái khác nhau nhỏ hơn số lời gọi

Trong fib(n), các giá trị chỉ số được yêu cầu là:

\[
0,1,2,\ldots,n
\]

Có nhiều nhất \(n+1\) trạng thái khác nhau. Tuy nhiên, cây đệ quy ngây thơ có \(\Theta(\varphi^n)\) lần gọi.

Nguyên nhân là nhiều nút trong cây cùng yêu cầu một trạng thái. Số trạng thái khác nhau là tuyến tính, còn số lần tính lặp lại là hàm mũ.

Đây chính là cơ hội để dùng ghi nhớ kết quả (*memoization*) hoặc lập bảng từ dưới lên (*dynamic programming*).

## 8. Độ sâu ngăn xếp không bằng tổng số lời gọi

Một cây lời gọi có thể có rất nhiều nút nhưng không phải tất cả các nút đều nằm trên ngăn xếp cùng lúc.

Với fib(n), nhánh đầu tiên tiếp tục gọi:

\[
fib(n)\to fib(n-1)\to fib(n-2)\to\cdots
\]

cho đến trường hợp cơ sở. Vì vậy, độ sâu lời gọi lớn nhất là:

\[
D(n)=\Theta(n)
\]

Tại một thời điểm, ngăn xếp chỉ giữ một đường đi đang hoạt động cùng các khung chờ xử lý. Sau khi lời gọi con hoàn tất, khung của nó được tháo ra rồi chương trình mới tiếp tục nhánh còn lại.

Do đó:

- Tổng số lời gọi: \(\Theta(\varphi^n)\).
- Độ sâu ngăn xếp cực đại: \(\Theta(n)\).
- Bộ nhớ ngăn xếp trong mô hình mỗi khung có kích thước hằng số: \(\Theta(n)\).

Không được kết luận bộ nhớ ngăn xếp là hàm mũ chỉ vì tổng số lời gọi là hàm mũ. Tổng số nút của cây và chiều cao của cây là hai đại lượng khác nhau.

## 9. Fibonacci có ghi nhớ kết quả

Ta có thể lưu kết quả đã tính để mỗi trạng thái chỉ cần được mở rộng một lần. Giả sử memo có các vị trí từ 0 đến n và ban đầu chưa có giá trị nào được lưu.

    function fib_memo(n, memo):
        if memo[n] is known:
            return memo[n]
        if n <= 1:
            memo[n] = n
            return n
        memo[n] = fib_memo(n - 1, memo)
                 + fib_memo(n - 2, memo)
        return memo[n]

Khi một trạng thái đã có trong memo, hàm trả kết quả đã lưu mà không mở rộng tiếp cây đệ quy từ trạng thái đó.

### 9.1. Số trạng thái được tính

Với \(n\geq2\), các trạng thái cần tính là:

\[
F_0,F_1,\ldots,F_n
\]

Có \(n+1\) trạng thái. Mỗi trạng thái không phải cơ sở chỉ cần thực hiện một phép cộng để tạo kết quả.

Vì vậy, số phép cộng là:

\[
A_{\text{memo}}(n)=n-1\qquad(n\geq2)
\]

Số trạng thái và số phép toán số học đều có bậc tuyến tính:

\[
T_{\text{memo}}(n)=\Theta(n)
\]

trong mô hình chi phí đơn vị cho phép cộng.

### 9.2. Số lần vào hàm khi có cache

Nếu tính cả những lần gọi vào hàm để kiểm tra cache, một cài đặt top-down chuẩn vẫn có thể có nhiều lần vào hàm hơn số trạng thái khác nhau.

Với \(n\geq1\), mỗi trạng thái không phải cơ sở từ 2 đến n được mở rộng một lần và tạo hai lời gọi con. Có \(n-1\) trạng thái như vậy. Tính cả lời gọi gốc, tổng số lần vào hàm là:

\[
1+2(n-1)=2n-1
\]

Một số lời gọi trong số đó gặp cache hit và trả về ngay. Vì vậy, tổng số lần vào hàm vẫn là \(O(n)\), trong khi số trạng thái phân biệt được tính và lưu chỉ là \(n+1\) khi \(n\geq2\).

Chi tiết chính xác có thể thay đổi theo cách xử lý cache và trường hợp cơ sở, nhưng điểm quan trọng không đổi: ghi nhớ loại bỏ việc mở rộng lặp lại cùng một trạng thái, đưa số công việc từ hàm mũ về tuyến tính trong mô hình phép toán đơn vị.

### 9.3. Bộ nhớ của memoization

Bảng memo lưu các giá trị từ \(F_0\) đến \(F_n\), nên có \(O(n)\) mục.

Đệ quy top-down vẫn có thể đi sâu đến n, vì nhánh fib(n-1) được xử lý trước. Do đó:

- Bộ nhớ bảng: \(O(n)\) mục.
- Độ sâu ngăn xếp: \(O(n)\) khung.
- Tổng số phép cộng: \(O(n)\) trong mô hình chi phí đơn vị.

Nếu xét số bit của số nguyên lớn, bộ nhớ bảng cần được phân tích riêng ở phần mô hình bit.

## 10. Fibonacci bằng thuật toán lặp

Ta cũng có thể tính Fibonacci từ dưới lên bằng cách giữ hai giá trị liên tiếp:

    function fib_iterative(n):
        if n <= 1:
            return n
        a = 0
        b = 1
        for i = 2 to n:
            next = a + b
            a = b
            b = next
        return b

Ở mỗi vòng lặp, bất biến là:

\[
a=F_{i-2},\qquad b=F_{i-1}
\]

Ngay sau khi tính:

\[
next=a+b=F_{i-2}+F_{i-1}=F_i
\]

rồi cập nhật a và b cho lượt tiếp theo.

### 10.1. Số phép cộng và thời gian

Vòng lặp chạy từ 2 đến n, nên thực hiện đúng \(n-1\) phép cộng khi \(n\geq2\).

Do đó:

\[
A_{\text{iter}}(n)=n-1
\]

và trong mô hình phép cộng có chi phí hằng số:

\[
T_{\text{iter}}(n)=\Theta(n)
\]

### 10.2. Bộ nhớ phụ

Thuật toán chỉ giữ một số cố định các biến số học: a, b và next. Trong mô hình số nguyên có kích thước cố định, đây là \(O(1)\) ô nhớ phụ.

Nếu số nguyên có độ chính xác tùy ý, các giá trị a và b ở cuối quá trình có \(\Theta(n)\) bit. Vì vậy, bộ nhớ cho hai giá trị này là \(O(n)\) bit, dù số lượng biến số học vẫn là hằng số.

Đây là một ví dụ cho thấy cần nêu rõ đơn vị bộ nhớ: số ô nhớ hay số bit.

## 11. So sánh ba cách tính Fibonacci

| Thuật toán | Số phép cộng theo mô hình đơn vị | Thời gian theo mô hình đơn vị | Bộ nhớ điều khiển/phụ |
|---|---:|---:|---:|
| Đệ quy ngây thơ | \(F_{n+1}-1\) | \(\Theta(\varphi^n)\) | Ngăn xếp \(\Theta(n)\) |
| Đệ quy có memoization | \(n-1\) phép cộng mới | \(\Theta(n)\) | Bảng \(O(n)\), ngăn xếp \(O(n)\) |
| Lặp từ dưới lên | \(n-1\) | \(\Theta(n)\) | \(O(1)\) số nguyên/ô nhớ |

Ba thuật toán trả về cùng một giá trị \(F_n\), nhưng có số thao tác và cách dùng bộ nhớ rất khác nhau.

### 11.1. Cùng kết quả không có nghĩa cùng chi phí

Một đặc tả chức năng chỉ yêu cầu trả về Fibonacci thứ n. Đặc tả đó không quy định cách tính.

- Đệ quy ngây thơ bám sát định nghĩa toán học nhưng tính lại nhiều trạng thái.
- Memoization giữ cấu trúc đệ quy và lưu kết quả đã tính.
- Thuật toán lặp khai thác trực tiếp quan hệ giữa hai số hạng liên tiếp.

Khi phân tích, cần xác định đúng mã giả đang được xét. Không thể lấy độ phức tạp của thuật toán lặp để gán cho cài đặt đệ quy ngây thơ chỉ vì cả hai đều trả về \(F_n\).

## 12. Mô hình chi phí đơn vị và mô hình bit

Các kết quả \(\Theta(n)\) cho thuật toán lặp và memoization thường dựa trên giả định mỗi phép cộng số nguyên có chi phí hằng số. Đây là mô hình thuận tiện để đếm số phép toán, nhưng số Fibonacci thực tế tăng kích thước theo n.

### 12.1. Chi phí cộng số nguyên lớn

Ở bước tính \(F_i\), các toán hạng có độ dài không quá \(O(i)\) bit. Phép cộng hai số nguyên không âm có tối đa k bit thường cần \(O(k)\) thao tác bit theo thuật toán cộng thông thường.

Vì vậy, tổng chi phí bit của thuật toán lặp có cận:

\[
\sum_{i=2}^{n}O(i)=O(n^2)
\]

Mặt khác, ở một số bước cuối, các số hạng có \(\Theta(n)\) bit và phép cộng cần thời gian tuyến tính theo số bit. Tổng chi phí bit có bậc:

\[
\boxed{T_{\text{iter,bit}}(n)=\Theta(n^2)}
\]

Kết quả này giả định biểu diễn số nguyên nhị phân và phép cộng thông thường tuyến tính theo số bit.

### 12.2. Chi phí bit của memoization

Memoization tính mỗi số hạng một lần. Nhưng nó lưu tất cả các giá trị \(F_0,\ldots,F_n\).

Độ dài bit của \(F_k\) là \(\Theta(k)\) với k đủ lớn. Tổng số bit lưu trong bảng có bậc:

\[
\sum_{k=1}^{n}\Theta(k)=\Theta(n^2)
\]

Chi phí bit của các phép cộng cũng có tổng:

\[
\sum_{k=2}^{n}\Theta(k)=\Theta(n^2)
\]

Vì vậy, trong mô hình bit với phép cộng thông thường:

- Thời gian memoization: \(\Theta(n^2)\) bit operations.
- Bộ nhớ bảng: \(\Theta(n^2)\) bit, chưa kể chi phí cấu trúc bảng và ngăn xếp.

### 12.3. Chi phí bit của đệ quy ngây thơ

Trong mô hình chi phí đơn vị, số lời gọi đã là \(\Theta(\varphi^n)\).

Nếu tính thêm chi phí cộng số nguyên lớn, một lời gọi fib(k) có phép cộng hai giá trị dài \(O(k)\) bit. Có thể mô tả cận trên bằng truy hồi:

\[
B(n)\leq B(n-1)+B(n-2)+O(n)
\]

với chi phí cơ sở bị chặn.

Nghiệm vẫn có bậc hàm mũ:

\[
B(n)=O(\varphi^n)
\]

và số lời gọi cùng chi phí điều khiển đã tạo cận dưới \(\Omega(\varphi^n)\). Do đó, với phép cộng thông thường và chi phí điều khiển mỗi lời gọi, tổng thời gian bit vẫn có bậc:

\[
T_{\text{naive,bit}}(n)=\Theta(\varphi^n)
\]

Chi phí của số nguyên lớn không làm thay đổi kết luận rằng đệ quy ngây thơ có thời gian hàm mũ.

### 12.4. Tóm tắt theo mô hình bit

| Thuật toán | Thời gian phép toán đơn vị | Thời gian bit với phép cộng thông thường | Bộ nhớ dữ liệu chính |
|---|---:|---:|---:|
| Đệ quy ngây thơ | \(\Theta(\varphi^n)\) | \(\Theta(\varphi^n)\) | Ngăn xếp \(O(n)\) khung |
| Memoization | \(\Theta(n)\) | \(\Theta(n^2)\) | Bảng \(\Theta(n^2)\) bit |
| Lặp | \(\Theta(n)\) | \(\Theta(n^2)\) | \(O(n)\) bit cho trạng thái số học |

Bảng này phân biệt số phép toán với chi phí xử lý biểu diễn số nguyên. Khi n đủ lớn, lựa chọn mô hình có ảnh hưởng đáng kể đến cách diễn giải kết quả.

## 13. Cẩn thận khi dùng công thức Binet trong chương trình

Công thức Binet:

\[
F_n=\frac{\varphi^n-\psi^n}{\sqrt5}
\]

rất hữu ích trong chứng minh toán học và phân tích tốc độ tăng. Tuy nhiên, tính trực tiếp công thức này bằng số thực dấu phẩy động không phải lúc nào cũng là cách đáng tin cậy để trả về số Fibonacci nguyên chính xác.

Khi n lớn:

- \(\varphi^n\) có độ lớn rất lớn.
- Phép tính dấu phẩy động chỉ giữ một số chữ số có nghĩa hữu hạn.
- Sai số làm tròn có thể khiến kết quả sau khi làm tròn về số nguyên bị lệch.
- Hai lũy thừa và phép trừ có thể làm sai số số học ảnh hưởng đến chữ số cuối.

Do đó, Binet thường được dùng để suy ra bậc tăng trưởng, còn thuật toán nguyên chính xác thường dùng truy hồi nguyên, memoization, lặp hoặc các phương pháp lũy thừa ma trận/fast doubling.

### 13.1. Dùng nghiệm đặc trưng đúng mục đích

Nghiệm đặc trưng giúp ta:

1. Tìm công thức đóng của dãy.
2. So sánh tốc độ tăng với các hàm khác.
3. Suy ra độ dài biểu diễn của kết quả.
4. Tìm nghiệm của truy hồi số lời gọi sau khi biến đổi điều kiện cơ sở.

Nó không tự động cho biết thời gian của mọi chương trình tính dãy. Muốn biết thời gian, vẫn cần mô hình số phép toán và phân tích cách chương trình thực hiện.

## 14. Một cách kiểm tra chéo bằng quy nạp

Công thức số lời gọi:

\[
C(n)=2F_{n+1}-1
\]

có thể được kiểm tra bằng quy nạp.

**Cơ sở:** Với n = 0:

\[
C(0)=1=2F_1-1
\]

Với n = 1:

\[
C(1)=1=2F_2-1
\]

**Bước quy nạp:** Giả sử công thức đúng ở n-1 và n-2. Khi đó:

\[
\begin{aligned}
C(n)
&=1+C(n-1)+C(n-2)\\
&=1+(2F_n-1)+(2F_{n-1}-1)\\
&=2(F_n+F_{n-1})-1\\
&=2F_{n+1}-1
\end{aligned}
\]

Vậy công thức đúng với mọi n không âm.

Tương tự, với số phép cộng:

\[
A(n)=F_{n+1}-1
\]

Cơ sở n=0,1 đúng vì cả hai vế bằng 0. Bước quy nạp:

\[
\begin{aligned}
A(n)
&=1+A(n-1)+A(n-2)\\
&=1+(F_n-1)+(F_{n-1}-1)\\
&=F_{n+1}-1
\end{aligned}
\]

Phép kiểm tra này củng cố rằng công thức nghiệm không chỉ khớp vài giá trị đầu mà còn thỏa truy hồi và điều kiện cơ sở.

## 15. Quy trình phân tích một thuật toán đệ quy tạo ra dãy

Khi một hàm đệ quy vừa tạo ra giá trị toán học vừa gọi lại chính nó, hãy phân tích theo trình tự:

1. **Định nghĩa giá trị trả về.** Viết truy hồi của dãy hoặc bài toán, kèm điều kiện cơ sở.
2. **Xác định cấu trúc lời gọi.** Ghi số lời gọi con và tham số của từng lời gọi.
3. **Định nghĩa số lời gọi.** Tính cả lời gọi hiện tại hay chỉ lời gọi con; nêu rõ quy ước.
4. **Lập truy hồi chi phí.** Cộng chi phí tại nút hiện tại với chi phí của các lời gọi con.
5. **Đếm thao tác cụ thể.** Số phép cộng, so sánh, nhân hoặc truy cập bộ nhớ có thể có truy hồi khác số lời gọi.
6. **Giải từng truy hồi riêng.** Dùng phương trình đặc trưng, thế lặp, cây đệ quy hoặc quy nạp phù hợp.
7. **Tính độ sâu ngăn xếp.** Theo dõi đường gọi dài nhất, không lấy tổng số nút làm độ sâu.
8. **Chọn mô hình số học.** Xác định số nguyên có kích thước cố định hay độ chính xác tùy ý.
9. **Tính kích thước kết quả.** Nếu kết quả tăng theo n bit, đưa chi phí biểu diễn và phép toán vào mô hình bit.
10. **Đối chiếu các cách cài đặt.** Đệ quy ngây thơ, memoization và vòng lặp có thể cùng trả một kết quả nhưng có chi phí khác nhau.

Một lời giải phân tích tốt cần ghi rõ mỗi công thức đang mô tả giá trị, số lời gọi, số phép toán, thời gian hay bộ nhớ.

## 16. Bài tập tự kiểm tra

### Bài 1: Truy hồi giá trị Fibonacci

Cho:

\[
F_0=0,\quad F_1=1,\quad F_n=F_{n-1}+F_{n-2}
\]

Hãy tính \(F_2,F_3,F_4,F_5\).

**Đáp án tham khảo:**

\[
F_2=1,\quad F_3=2,\quad F_4=3,\quad F_5=5
\]

### Bài 2: Phương trình đặc trưng

Hãy lập phương trình đặc trưng cho truy hồi Fibonacci và tìm hai nghiệm.

**Đáp án tham khảo:**

Thử \(F_n=r^n\), ta được:

\[
r^2-r-1=0
\]

Hai nghiệm là:

\[
\varphi=\frac{1+\sqrt5}{2},\qquad
\psi=\frac{1-\sqrt5}{2}
\]

### Bài 3: Công thức Binet

Dùng điều kiện \(F_0=0,F_1=1\) để xác định hai hằng số trong nghiệm tổng quát.

**Đáp án tham khảo:**

\[
F_n=\alpha\varphi^n+\beta\psi^n
\]

Từ hai điều kiện cơ sở, suy ra \(\alpha=1/\sqrt5\), \(\beta=-1/\sqrt5\). Vì vậy:

\[
F_n=\frac{\varphi^n-\psi^n}{\sqrt5}
\]

### Bài 4: Truy hồi số lời gọi

Với hàm fib đệ quy ngây thơ, hãy lập điều kiện cơ sở và truy hồi của tổng số lần gọi hàm.

**Đáp án tham khảo:**

\[
C(0)=C(1)=1
\]

và:

\[
C(n)=1+C(n-1)+C(n-2)
\]

Số 1 đếm lời gọi hiện tại.

### Bài 5: Nghiệm số lời gọi

Chứng minh:

\[
C(n)=2F_{n+1}-1
\]

**Đáp án tham khảo:** Đặt \(G(n)=C(n)+1\). Khi đó G thỏa truy hồi Fibonacci với \(G(0)=G(1)=2\), nên \(G(n)=2F_{n+1}\). Suy ra công thức cần chứng minh.

### Bài 6: Số phép cộng

Với cùng hàm fib, hãy lập truy hồi của số phép cộng và tính số phép cộng khi n=5.

**Đáp án tham khảo:**

\[
A(0)=A(1)=0,\qquad
A(n)=1+A(n-1)+A(n-2)
\]

Nghiệm là \(A(n)=F_{n+1}-1\). Vì \(F_6=8\), nên \(A(5)=7\).

### Bài 7: Phân biệt ba đại lượng

Khi gọi fib(5), giá trị trả về là 5. Hãy xác định số phép cộng và số lần gọi.

**Đáp án tham khảo:**

\[
A(5)=7,\qquad C(5)=15
\]

Giá trị 5, số phép cộng 7 và số lần gọi 15 là ba đại lượng khác nhau.

### Bài 8: Độ sâu ngăn xếp

Số lời gọi của fib ngây thơ là hàm mũ. Có thể kết luận độ sâu ngăn xếp cũng là hàm mũ không?

**Đáp án tham khảo:** Không. Độ sâu lớn nhất đi theo nhánh fib(n-1), rồi fib(n-2), liên tục giảm một đơn vị cho đến trường hợp cơ sở. Độ sâu là \(\Theta(n)\), dù tổng số nút lời gọi là \(\Theta(\varphi^n)\).

### Bài 9: Ghi nhớ kết quả

Vì sao memoization giảm số phép cộng từ hàm mũ xuống tuyến tính?

**Đáp án tham khảo:** Chỉ có \(n+1\) trạng thái chỉ số từ 0 đến n. Mỗi trạng thái không phải cơ sở chỉ được tính và lưu một lần, nên có \(n-1\) phép cộng mới. Các lần yêu cầu lại trạng thái đã có chỉ thực hiện tra cứu.

### Bài 10: Mô hình bit

Biết độ dài biểu diễn của \(F_n\) là \(\Theta(n)\) bit. Nếu thuật toán lặp thực hiện n phép cộng và phép cộng hai số k bit tốn \(\Theta(k)\) thao tác bit, tổng thời gian bit có bậc nào?

**Đáp án tham khảo:**

\[
\sum_{k=1}^{n}\Theta(k)=\Theta(n^2)
\]

Vì vậy thời gian bit là \(\Theta(n^2)\) với phép cộng nhị phân thông thường.

## 17. Ghi nhớ

Truy hồi Fibonacci mô tả giá trị trả về:

\[
F_0=0,\quad F_1=1,\quad F_n=F_{n-1}+F_{n-2}
\]

Nghiệm đặc trưng cho công thức Binet và cho thấy \(F_n=\Theta(\varphi^n)\), trong khi độ dài biểu diễn nhị phân của kết quả chỉ là \(\Theta(n)\) bit.

Đối với hàm đệ quy ngây thơ, số lời gọi có truy hồi riêng:

\[
C(0)=C(1)=1,\qquad
C(n)=1+C(n-1)+C(n-2)
\]

và nghiệm chính xác là \(C(n)=2F_{n+1}-1=\Theta(\varphi^n)\). Số phép cộng là \(A(n)=F_{n+1}-1\), còn độ sâu ngăn xếp chỉ là \(\Theta(n)\).

Memoization và thuật toán lặp giảm số phép cộng xuống tuyến tính trong mô hình chi phí đơn vị. Khi xét số nguyên lớn, cần tính thêm số bit của các giá trị và chi phí phép cộng. Hãy luôn lập truy hồi riêng cho giá trị, số lời gọi, số phép toán, thời gian và bộ nhớ; cùng một kết quả toán học không đồng nghĩa với cùng một chi phí tính toán.
