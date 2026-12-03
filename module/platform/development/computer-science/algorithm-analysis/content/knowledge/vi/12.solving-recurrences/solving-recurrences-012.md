# Nghiệm truy hồi Fibonacci và khác biệt giữa giá trị trả về với số lời gọi

Dãy Fibonacci là ví dụ quen thuộc để học cách giải hệ thức truy hồi. Nhưng khi phân tích chương trình tính Fibonacci bằng đệ quy, có hai đại lượng rất dễ bị nhầm lẫn: **giá trị mà hàm trả về** và **số lần hàm được gọi để tính giá trị đó**.

Giá trị Fibonacci tuân theo một truy hồi cộng hai số hạng trước. Số lời gọi của chương trình đệ quy ngây thơ cũng tuân theo một truy hồi liên quan, nhưng có thêm một đơn vị cho chính lời gọi hiện tại. Hai đại lượng có quan hệ toán học chặt chẽ, song chúng không phải là một.

Bài học giải truy hồi Fibonacci bằng phương trình đặc trưng, lập và giải truy hồi đếm lời gọi, phân tích cây đệ quy, rồi so sánh các cách cài đặt ngây thơ, có ghi nhớ, lặp và fast doubling. Qua đó, ta thấy cùng một kết quả đầu ra có thể được tính với lượng công việc rất khác nhau.

## 1. Định nghĩa dãy Fibonacci

Dãy Fibonacci được định nghĩa bởi:

\[
F(0)=0,\qquad F(1)=1,
\]

và với \(n\geq2\):

\[
\boxed{F(n)=F(n-1)+F(n-2)}.
\]

Một vài giá trị đầu tiên:

| \(n\) | \(F(n)\) |
|---:|---:|
| 0 | 0 |
| 1 | 1 |
| 2 | 1 |
| 3 | 2 |
| 4 | 3 |
| 5 | 5 |
| 6 | 8 |
| 7 | 13 |
| 8 | 21 |
| 9 | 34 |
| 10 | 55 |

Truy hồi nói rằng giá trị ở vị trí \(n\) bằng tổng hai giá trị liền trước. Đây là quy tắc xác định **kết quả toán học**. Nó chưa cho biết chương trình cần bao nhiêu lời gọi hàm, phép cộng hoặc bao nhiêu bộ nhớ để tính kết quả.

### 1.1. Cài đặt đệ quy trực tiếp

Một cách cài đặt sát với định nghĩa là:

~~~python
def fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)
~~~

Với \(n\geq2\), mỗi lời gọi không phải trường hợp cơ sở sẽ gọi tiếp hai hàm:

- fib(n - 1)
- fib(n - 2)

Hai nhánh này có thể tính lại cùng một giá trị nhiều lần. Chẳng hạn, để tính fib(5), nhánh fib(4) cần fib(3) và nhánh fib(3) còn lại cũng tính fib(3) lần nữa.

Đó là nguồn gốc của số lượng lời gọi tăng theo cấp số mũ.

## 2. Giải truy hồi xác định giá trị Fibonacci

Trước tiên, ta giải truy hồi của giá trị trả về:

\[
F(n)=F(n-1)+F(n-2).
\]

Đây là truy hồi tuyến tính thuần nhất với hệ số hằng. Ta thử nghiệm dạng nghiệm:

\[
F(n)=r^n.
\]

Thay vào truy hồi:

\[
r^n=r^{n-1}+r^{n-2}.
\]

Chia hai vế cho \(r^{n-2}\), với \(r\neq0\):

\[
r^2-r-1=0.
\]

Đây là **phương trình đặc trưng**.

### 2.1. Tìm hai nghiệm đặc trưng

Giải phương trình bậc hai:

\[
r^2-r-1=0,
\]

ta được:

\[
r_1=\frac{1+\sqrt5}{2}=\varphi,
\qquad
r_2=\frac{1-\sqrt5}{2}=\psi.
\]

Trong đó \(\varphi\) là tỷ lệ vàng, có giá trị xấp xỉ \(1.618\), còn \(\psi\) xấp xỉ \(-0.618\).

Vì hai nghiệm phân biệt, nghiệm tổng quát của truy hồi là:

\[
F(n)=A\varphi^n+B\psi^n.
\]

Dùng điều kiện đầu:

\[
F(0)=0\Rightarrow A+B=0,
\]

\[
F(1)=1\Rightarrow A\varphi+B\psi=1.
\]

Từ \(B=-A\), ta có:

\[
A(\varphi-\psi)=1.
\]

Mà \(\varphi-\psi=\sqrt5\), nên:

\[
A=\frac1{\sqrt5},\qquad B=-\frac1{\sqrt5}.
\]

Do đó:

\[
\boxed{
F(n)=\frac{\varphi^n-\psi^n}{\sqrt5}
}
\]

Đây là công thức Binet của dãy Fibonacci.

### 2.2. Suy ra tốc độ tăng trưởng của giá trị

Ta có \(|\psi|<1\), nên \(\psi^n\) tiến về 0 khi \(n\) tăng. Thành phần chi phối là \(\varphi^n\):

\[
F(n)\sim\frac{\varphi^n}{\sqrt5}.
\]

Vì vậy:

\[
\boxed{F(n)=\Theta(\varphi^n)}.
\]

Đây là tốc độ tăng của **giá trị số Fibonacci**. Nó chưa phải là lập luận đầy đủ về số lời gọi của một chương trình cụ thể. Muốn đếm lời gọi, ta phải lập một hàm chi phí riêng.

## 3. Lập truy hồi đếm số lời gọi

Xét đúng phiên bản đệ quy trực tiếp ở mục 1.1. Ta định nghĩa:

\[
C(n)=\text{số lần hàm fib được gọi khi tính fib(n)}.
\]

Quy ước quan trọng: \(C(n)\) **đếm cả lời gọi đầu tiên** do chương trình bên ngoài thực hiện.

### 3.1. Điều kiện cơ sở

Khi \(n=0\) hoặc \(n=1\), hàm được gọi một lần rồi trả về ngay. Vì vậy:

\[
C(0)=1,\qquad C(1)=1.
\]

### 3.2. Công thức truy hồi

Với \(n\geq2\), một lời gọi fib(n):

1. Tính chính lời gọi hiện tại: 1 lần.
2. Gọi fib(n-1): \(C(n-1)\) lần tính cả cây con.
3. Gọi fib(n-2): \(C(n-2)\) lần tính cả cây con.

Do đó:

\[
\boxed{
C(n)=1+C(n-1)+C(n-2)
}
\]

Đây là truy hồi đếm lời gọi. Số hạng 1 xuất hiện vì ta tính cả lời gọi hiện tại.

So sánh hai truy hồi:

| Đại lượng | Truy hồi | Ý nghĩa |
|---|---|---|
| Giá trị Fibonacci | \(F(n)=F(n-1)+F(n-2)\) | Giá trị số được trả về |
| Số lời gọi | \(C(n)=1+C(n-1)+C(n-2)\) | Tổng số lần vào hàm, gồm cả lời gọi hiện tại |

Hai truy hồi có cùng hai nhánh con, nhưng truy hồi đếm lời gọi có thêm chi phí của nút hiện tại.

## 4. Giải truy hồi số lời gọi bằng cách biến đổi

Ta có:

\[
C(n)=1+C(n-1)+C(n-2).
\]

Số hạng cộng thêm 1 khiến truy hồi không thuần nhất. Ta có thể loại bỏ số hạng này bằng một phép đổi biến đơn giản.

Đặt:

\[
D(n)=C(n)+1.
\]

Khi đó:

\[
\begin{aligned}
D(n)
&=C(n)+1\\
&=1+C(n-1)+C(n-2)+1\\
&=(C(n-1)+1)+(C(n-2)+1)\\
&=D(n-1)+D(n-2).
\end{aligned}
\]

Như vậy \(D(n)\) thỏa đúng truy hồi Fibonacci:

\[
D(n)=D(n-1)+D(n-2).
\]

Điều kiện đầu:

\[
D(0)=C(0)+1=2,
\qquad
D(1)=C(1)+1=2.
\]

Vì \(F(1)=F(2)=1\), ta nhận thấy:

\[
D(n)=2F(n+1).
\]

Suy ra:

\[
\boxed{C(n)=2F(n+1)-1}.
\]

Đây là công thức chính xác cho tổng số lần gọi hàm của phiên bản đệ quy trực tiếp, theo quy ước đếm cả lời gọi ban đầu.

### 4.1. Suy ra độ phức tạp thời gian

Ta đã biết:

\[
F(n)=\Theta(\varphi^n).
\]

Do:

\[
C(n)=2F(n+1)-1,
\]

nên:

\[
C(n)=\Theta(\varphi^{n+1})
=\boxed{\Theta(\varphi^n)}.
\]

Với mô hình mỗi lời gọi và mỗi phép cộng có chi phí hằng số, thời gian của đệ quy ngây thơ là:

\[
\boxed{T(n)=\Theta(\varphi^n)}.
\]

Vì \(\varphi<2\), cận \(O(2^n)\) cũng đúng, nhưng \(\Theta(\varphi^n)\) mô tả sát tốc độ tăng hơn.

## 5. Cây đệ quy giải thích số lời gọi

Có thể hình dung mỗi lời gọi fib(n) là một nút:

- Nếu \(n\leq1\), nút là lá và không sinh lời gọi con.
- Nếu \(n\geq2\), nút có đúng hai con tương ứng với fib(n-1) và fib(n-2).

Ví dụ với fib(4):

~~~text
fib(4)
├── fib(3)
│   ├── fib(2)
│   │   ├── fib(1)
│   │   └── fib(0)
│   └── fib(1)
└── fib(2)
    ├── fib(1)
    └── fib(0)
~~~

Mỗi nút trong cây tương ứng với một lần gọi hàm. Vì vậy, đếm số nút chính là đếm số lời gọi.

### 5.1. Số lá và số nút trong

Gọi:

- \(L(n)\): số lời gọi cơ sở, tức số lá.
- \(I(n)\): số lời gọi không phải cơ sở, tức số nút trong.

Với cây đệ quy Fibonacci, ta có:

\[
L(n)=F(n+1),
\]

và:

\[
I(n)=F(n+1)-1.
\]

Có thể thấy quan hệ này từ tính chất của cây nhị phân đầy đủ: nếu mỗi nút trong có đúng hai con thì số lá bằng số nút trong cộng 1.

Tổng số nút:

\[
\begin{aligned}
C(n)
&=L(n)+I(n)\\
&=F(n+1)+(F(n+1)-1)\\
&=\boxed{2F(n+1)-1}.
\end{aligned}
\]

Kết quả trùng với lời giải bằng phép đổi biến ở mục 4.

### 5.2. Số phép cộng khác số lời gọi

Mỗi nút trong thực hiện đúng một phép cộng:

~~~text
fib(n - 1) + fib(n - 2)
~~~

Nút lá chỉ trả về 0 hoặc 1 và không thực hiện phép cộng hai kết quả đệ quy.

Vì vậy, số phép cộng là:

\[
A(n)=I(n)=\boxed{F(n+1)-1}.
\]

Còn số lời gọi là:

\[
C(n)=2F(n+1)-1.
\]

Ta thấy số lời gọi gồm cả nút trong lẫn lá, trong khi số phép cộng chỉ đếm nút trong. Hai đại lượng cùng có bậc \(\Theta(\varphi^n)\), nhưng công thức chính xác khác nhau.

## 6. Ví dụ đếm cụ thể với n = 5

Ta có:

\[
F(5)=5,\qquad F(6)=8.
\]

Số lời gọi của phiên bản đệ quy trực tiếp:

\[
C(5)=2F(6)-1=2\cdot8-1=15.
\]

Số phép cộng:

\[
A(5)=F(6)-1=8-1=7.
\]

Số lời gọi cơ sở:

\[
L(5)=F(6)=8.
\]

Có thể kiểm tra:

\[
15=7+8.
\]

| Loại công việc khi tính fib(5) | Số lượng |
|---|---:|
| Tổng số lời gọi hàm | 15 |
| Lời gọi không phải cơ sở | 7 |
| Lời gọi cơ sở | 8 |
| Phép cộng hai kết quả | 7 |

Giá trị trả về là 5, nhưng chương trình đã vào hàm 15 lần và thực hiện 7 phép cộng. Con số 5 không phải là số lời gọi hoặc số phép toán.

## 7. Vì sao giá trị trả về và số lời gọi có cùng bậc nhưng khác nhau?

Trong ví dụ Fibonacci ngây thơ:

\[
F(n)=\Theta(\varphi^n)
\]

và:

\[
C(n)=\Theta(\varphi^n).
\]

Hai đại lượng cùng có bậc tăng trưởng vì truy hồi đếm lời gọi có cùng phương trình đặc trưng với truy hồi Fibonacci sau khi loại bỏ số hạng hằng.

Nhưng không được suy ra rằng giá trị trả về luôn bằng số lời gọi, hoặc giá trị trả về luôn dự đoán được thời gian chạy.

Có ba lý do:

1. Giá trị trả về mô tả kết quả toán học; số lời gọi mô tả cách cài đặt đã thực hiện công việc.
2. Một thuật toán khác có thể trả về cùng \(F(n)\) nhưng sử dụng số lời gọi ít hơn rất nhiều.
3. Với bài toán khác, giá trị kết quả có thể nhỏ, bằng 0 hoặc không liên quan đến số bước tính toán.

Trong Fibonacci, mối liên hệ giữa \(F(n)\) và \(C(n)\) là kết quả của cấu trúc cây đệ quy cụ thể, không phải quy luật chung cho mọi hàm đệ quy.

## 8. Cùng kết quả, cách cài đặt khác nhau

Giá trị Fibonacci không phụ thuộc vào cách cài đặt. Nhưng số lần gọi, thời gian và bộ nhớ phụ thuộc rất nhiều vào thuật toán.

### 8.1. Đệ quy ngây thơ

~~~python
def fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)
~~~

Mỗi lời gọi không phải cơ sở tạo hai lời gọi con, và nhiều giá trị bị tính lại.

| Tài nguyên | Độ phức tạp |
|---|---:|
| Số lời gọi | \(\Theta(\varphi^n)\) |
| Phép cộng | \(\Theta(\varphi^n)\) |
| Độ sâu ngăn xếp | \(\Theta(n)\) |
| Bộ nhớ ngăn xếp | \(\Theta(n)\) |

Độ sâu chỉ là tuyến tính vì nhánh dài nhất giảm \(n\) xuống 1 từng đơn vị. Tổng số nút của cả cây lại tăng theo cấp số mũ. Không được nhầm độ sâu đệ quy với tổng số lời gọi.

### 8.2. Đệ quy có ghi nhớ (memoization)

Ta lưu kết quả đã tính để mỗi giá trị chỉ cần được tính mới một lần:

~~~python
def fib_memo(n, memo=None):
    if memo is None:
        memo = {0: 0, 1: 1}

    if n in memo:
        return memo[n]

    memo[n] = fib_memo(n - 1, memo) + fib_memo(n - 2, memo)
    return memo[n]
~~~

Các trạng thái khác nhau chỉ là \(0,1,\ldots,n\). Mỗi trạng thái chưa có trong bảng được tính một lần; những lần gọi lại chỉ tra cứu kết quả đã lưu.

Do đó:

- Có \(O(n)\) trạng thái được tính.
- Có \(O(n)\) lời gọi và lượt tra cứu cache trong mô hình đếm thao tác.
- Có \(O(n)\) mục lưu trong bảng nhớ.
- Độ sâu ngăn xếp vẫn là \(O(n)\) với cách triển khai đệ quy này.

Thời gian theo mô hình số học đơn vị là \(O(n)\), giảm mạnh so với \(\Theta(\varphi^n)\).

### 8.3. Cách lặp dùng hai biến

Ta có thể tính lần lượt từ giá trị nhỏ đến lớn:

~~~python
def fib_iterative(n):
    if n <= 1:
        return n

    a, b = 0, 1
    for i in range(2, n + 1):
        a, b = b, a + b

    return b
~~~

Ở mỗi vòng, hai biến giữ hai số Fibonacci liên tiếp. Sau khi tính số tiếp theo, ta dịch cặp giá trị sang vị trí mới.

Thuật toán thực hiện \(n-1\) phép cộng với \(n\geq2\), nên:

\[
T(n)=\Theta(n)
\]

theo mô hình mỗi phép toán số học có chi phí hằng số. Nó chỉ giữ một số cố định các biến số nguyên:

\[
S(n)=O(1)
\]

nếu đo số lượng biến hoặc số đối tượng số nguyên.

### 8.4. Fast doubling

Công thức nhân đôi cho phép tính cặp \((F(n),F(n+1))\) từ cặp \((F(k),F(k+1))\), với \(k=\lfloor n/2\rfloor\):

\[
F(2k)=F(k)\bigl(2F(k+1)-F(k)\bigr),
\]

\[
F(2k+1)=F(k)^2+F(k+1)^2.
\]

Mỗi bước giảm chỉ số khoảng một nửa. Vì vậy, thuật toán fast doubling cần \(O(\log n)\) mức đệ quy hoặc bước lặp và \(O(\log n)\) phép toán số học trong mô hình mỗi phép toán có chi phí hằng số.

Khi dùng số nguyên lớn, phép nhân không còn có chi phí hằng số. Phần tiếp theo sẽ phân biệt hai mô hình này.

### 8.5. So sánh các cách cài đặt

| Cách cài đặt | Thời gian theo mô hình số học đơn vị | Bộ nhớ phụ điển hình |
|---|---:|---:|
| Đệ quy ngây thơ | \(\Theta(\varphi^n)\) | \(\Theta(n)\) ngăn xếp |
| Đệ quy có ghi nhớ | \(O(n)\) | \(O(n)\) cache và ngăn xếp |
| Lặp với hai biến | \(\Theta(n)\) | \(O(1)\) biến |
| Fast doubling | \(O(\log n)\) phép toán số học | \(O(\log n)\) ngăn xếp nếu đệ quy; có thể \(O(1)\) phụ nếu viết lặp |

Tất cả đều trả về cùng giá trị \(F(n)\). Số lời gọi và lượng công việc không được quyết định bởi giá trị trả về, mà bởi cấu trúc thuật toán.

## 9. Mô hình số học đơn vị và chi phí số nguyên lớn

Khi nói cách lặp chạy \(\Theta(n)\), ta thường giả định một phép cộng số nguyên có chi phí \(O(1)\). Đây là mô hình số học đơn vị, hữu ích để đếm số phép toán ở mức trừu tượng.

Nhưng giá trị Fibonacci tăng theo hàm mũ. Số bit cần để biểu diễn \(F(n)\) chỉ tăng tuyến tính theo \(n\):

\[
\log_2 F(n)=\Theta(n).
\]

Do đó, \(F(n)\) có \(\Theta(n)\) bit.

### 9.1. Độ lớn số và độ dài biểu diễn

Cần phân biệt:

- **Giá trị số:** \(F(n)\) có độ lớn xấp xỉ \(\varphi^n/\sqrt5\).
- **Độ dài biểu diễn nhị phân:** số bit của \(F(n)\) là \(\Theta(n)\).

Một giá trị số có thể rất lớn nhưng không cần số lượng bit bằng chính giá trị đó. Độ dài biểu diễn phụ thuộc logarit của độ lớn số.

### 9.2. Chi phí của cách lặp với số nguyên lớn

Ở bước tính \(F(k)\), các toán hạng có \(\Theta(k)\) bit khi \(k\) đủ lớn. Cộng hai số nguyên \(k\) bit bằng thuật toán cộng thông thường cần \(O(k)\) thao tác bit.

Tổng chi phí bit của cách lặp có dạng:

\[
\sum_{k=1}^{n}O(k)=O(n^2).
\]

Với phép cộng tuyến tính theo số bit, tổng này là \(\Theta(n^2)\) bit thao tác. Đây là mô hình chi phí chi tiết hơn kết luận \(\Theta(n)\) phép cộng số học đơn vị.

Ngoài ra, chỉ riêng việc ghi kết quả \(F(n)\) đã cần \(\Omega(n)\) bit đầu ra.

### 9.3. Bộ nhớ theo số biến và theo số bit

Cách lặp chỉ giữ một số cố định các số nguyên lớn. Vì thế:

- Số lượng biến số nguyên: \(O(1)\).
- Tổng số bit của các biến đang giữ: \(O(n)\).

Memoization giữ nhiều giá trị \(F(0),F(1),\ldots,F(n)\). Có \(O(n)\) số nguyên, nhưng tổng số bit của chúng là:

\[
\sum_{k=0}^{n}\Theta(k)=\Theta(n^2).
\]

Vì vậy, khi phân tích số nguyên lớn, cần nêu rõ bộ nhớ đang được đo theo số đối tượng, số từ máy hay số bit.

## 10. Cách kiểm tra một lời giải đếm lời gọi

Khi lập truy hồi đếm lời gọi cho một chương trình đệ quy, hãy xác định rõ quy ước trước khi viết công thức.

1. Có tính lời gọi đầu tiên do chương trình bên ngoài thực hiện không?
2. Trường hợp cơ sở có được tính là một lời gọi không?
3. Mỗi lời gọi không phải cơ sở sinh bao nhiêu lời gọi con?
4. Mỗi nút có thực hiện thêm phép toán nào ngoài lời gọi con?
5. Có cache hoặc cơ chế tránh tính lại trạng thái không?
6. Cấu trúc đệ quy có phụ thuộc vào dữ liệu đầu vào hay chỉ phụ thuộc vào \(n\)?
7. Đang đếm số lời gọi, số phép toán, độ sâu ngăn xếp hay tổng bộ nhớ?

Với định nghĩa \(C(n)\) ở bài này, ta tính cả lời gọi ban đầu và mọi lời gọi cơ sở. Nếu một tài liệu khác chỉ đếm các lời gọi phát sinh bên trong hàm, kết quả sẽ ít hơn 1. Sai khác hằng số này không đổi bậc tiệm cận, nhưng phải thống nhất khi yêu cầu công thức chính xác.

## 11. Những lỗi thường gặp

- **Đồng nhất \(F(n)\) với số lời gọi.** \(F(n)\) là giá trị trả về; \(C(n)\) là số lần hàm được gọi.
- **Quên tính lời gọi hiện tại.** Nếu đếm cả lời gọi gốc, truy hồi có thêm số hạng 1.
- **Không tính lời gọi cơ sở.** Các nút lá vẫn là những lần hàm được thực thi.
- **Chỉ đếm độ sâu cây.** Độ sâu \(\Theta(n)\) không có nghĩa tổng số nút cũng là \(\Theta(n)\).
- **Cho rằng hai nhánh luôn giải bài toán khác nhau.** Đệ quy ngây thơ tính lặp lại nhiều trạng thái như fib(3), fib(2).
- **Dùng công thức Fibonacci để kết luận mọi chương trình tính Fibonacci đều chạy cấp số mũ.** Memoization, lặp và fast doubling có cấu trúc tính toán khác.
- **Nói \(O(n)\) mà không nêu mô hình số học.** Với số nguyên lớn, phép cộng có chi phí phụ thuộc số bit.
- **Nhầm số lượng biến với lượng bộ nhớ theo bit.** Hai biến có thể chứa hai số nguyên dài \(\Theta(n)\) bit.
- **Không nêu quy ước đếm.** Số lời gọi có thể khác nhau một hằng số tùy có tính lời gọi gốc hay không.

## 12. Câu hỏi tự kiểm tra

1. Truy hồi xác định giá trị Fibonacci là gì và hai điều kiện đầu là gì?
2. Phương trình đặc trưng của truy hồi Fibonacci có hai nghiệm nào?
3. Vì sao \(F(n)=\Theta(\varphi^n)\)?
4. Nếu đếm cả lời gọi ban đầu, vì sao \(C(0)=C(1)=1\)?
5. Vì sao truy hồi số lời gọi có dạng \(C(n)=1+C(n-1)+C(n-2)\)?
6. Đặt \(D(n)=C(n)+1\) giúp biến truy hồi thành dạng nào?
7. Với phiên bản đệ quy ngây thơ, số lời gọi chính xác là bao nhiêu theo \(F(n+1)\)?
8. Khi tính fib(5), giá trị trả về, số lời gọi và số phép cộng lần lượt là bao nhiêu?
9. Vì sao cây đệ quy có độ sâu tuyến tính nhưng tổng số nút tăng theo cấp số mũ?
10. Memoization thay đổi số lần tính mỗi trạng thái như thế nào?
11. Vì sao cách lặp có \(\Theta(n)\) phép cộng số học nhưng có thể cần \(\Theta(n^2)\) thao tác bit?
12. Fast doubling giảm số bước theo \(n\) như thế nào?

Truy hồi Fibonacci cho thấy cần tách riêng kết quả toán học và chi phí của cách tính kết quả đó. Khi định nghĩa rõ đại lượng cần đếm, lập truy hồi phù hợp và chọn đúng mô hình chi phí, ta có thể giải thích vì sao cùng một giá trị Fibonacci lại có thể được tính bằng thuật toán cấp số mũ, tuyến tính hoặc logarit theo số phép toán số học.

