# Cận đồng đều khi nhiều tham số cùng thay đổi

*Chương: Ký hiệu tiệm cận*

Khi phân tích thuật toán, ta thường viết thời gian chạy là \(T(n)\) và bỏ qua các hệ số hằng số trong ký pháp tiệm cận. Cách viết này thuận tiện khi kích thước đầu vào được mô tả bằng một tham số. Nhưng nhiều bài toán phụ thuộc đồng thời vào nhiều đại lượng: \(n\) phần tử và \(m\) truy vấn, \(V\) đỉnh và \(E\) cạnh, văn bản dài \(n\) và mẫu dài \(m\), hoặc dữ liệu chính có kích thước \(n\) cùng một tham số phụ \(k\).

Trong trường hợp đó, phát biểu “\(T(n,m)=O(n)\) khi giữ \(m\) cố định” khác với phát biểu “\(T(n,m)=O(n)\) với một hằng số chung cho mọi \(m\) được phép”. Sự khác biệt nằm ở hằng số ẩn và ngưỡng bắt đầu áp dụng cận có được phụ thuộc vào tham số còn lại hay không. Nếu tham số đó cũng có thể tăng theo đầu vào, việc để nó ẩn trong ký pháp \(O\) có thể dẫn đến kết luận sai.

Bài học này thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Hiểu cận đồng đều giúp phát biểu giới hạn chi phí có hiệu lực trên toàn bộ miền đầu vào, kể cả khi nhiều tham số cùng thay đổi.

## 1. Vì sao phải quan tâm đến tính đồng đều?

Ký pháp tiệm cận che đi các hệ số không phụ thuộc kích thước đang xét. Nếu chỉ có một tham số \(n\), phát biểu:

\[
T(n)=O(f(n))
\]

nghĩa là tồn tại các hằng số \(C>0\) và \(n_0\) sao cho:

\[
T(n)\le C f(n)\qquad\text{với mọi }n\ge n_0.
\]

Khi có thêm tham số \(m\), cần hỏi: \(C\) và \(n_0\) có được phép phụ thuộc vào \(m\) không?

- Nếu \(m\) được cố định trước khi \(n\) tăng, ta có thể cho phép hằng số và ngưỡng phụ thuộc vào giá trị cố định đó.
- Nếu \(m\) là một phần của đầu vào và có thể tăng cùng \(n\), cận cần có hằng số chung không phụ thuộc \(m\) trên miền đang xét.
- Nếu đặc tả ràng buộc \(m\) theo \(n\), chẳng hạn \(1\le m\le n\), cận đồng đều phải đúng với mọi \(m\) trong miền ràng buộc đó.

Tính đồng đều quan trọng vì phân tích thuật toán thường phải bảo đảm chi phí cho mọi đầu vào hợp lệ có kích thước đã cho. Một cận chỉ đúng khi tham số phụ được giữ cố định có thể không mô tả được trường hợp tham số ấy tăng.

## 2. Cận điểm một tham số và cận đồng đều

Xét một hàm chi phí \(T(n,m)\), trong đó \(n\) là kích thước chính và \(m\) là tham số bổ sung.

### 2.1. Cận điểm theo từng m cố định

Ta nói \(T(n,m)=O(f(n))\) theo từng \(m\) cố định nếu:

\[
\forall m\ \exists C_m>0,\ n_m\
\forall n\ge n_m:\quad
T(n,m)\le C_m f(n).
\]

Thứ tự lượng từ rất quan trọng: trước hết chọn \(m\), sau đó mới chọn hằng số \(C_m\) và ngưỡng \(n_m\). Cả hai có thể phụ thuộc vào \(m\).

### 2.2. Cận đồng đều theo m

Ta nói \(T(n,m)=O(f(n))\) **đồng đều theo \(m\)** trên miền tham số \(D\) nếu tồn tại một cặp hằng số \(C>0,n_0\) sao cho:

\[
\exists C>0,\ n_0\
\forall n\ge n_0,\ \forall m\in D_n:\quad
T(n,m)\le C f(n).
\]

Ở đây \(D_n\) là tập các giá trị \(m\) được phép ứng với kích thước \(n\). Cả \(C\) lẫn \(n_0\) phải độc lập với \(m\). Đây là điểm phân biệt cốt lõi: cận phải đúng đồng thời cho tất cả tham số phụ hợp lệ.

Nếu miền tham số không phụ thuộc \(n\), có thể viết đơn giản \(m\in D\). Nếu miền là \(1\le m\le n\), ta viết rõ điều kiện đó để tránh nhầm với trường hợp \(m\) bị cố định.

### 2.3. So sánh thứ tự lượng từ

| Loại phát biểu | Thứ tự lượng từ | Hằng số và ngưỡng |
|---|---|---|
| Cận điểm theo từng \(m\) | \(\forall m\ \exists C_m,n_m\ \forall n\ge n_m\) | Có thể phụ thuộc \(m\) |
| Cận đồng đều theo \(m\) | \(\exists C,n_0\ \forall n\ge n_0,\forall m\in D_n\) | Không phụ thuộc \(m\) |

Cận đồng đều mạnh hơn cận điểm trên cùng miền tham số: nếu một cận đúng đồng đều thì nó đúng cho từng \(m\) cố định. Chiều ngược lại không nhất thiết đúng.

## 3. Ví dụ: T(n,m)=nm

Xét:

\[
T(n,m)=nm,\qquad n\ge1,\ m\ge1.
\]

Nếu giữ \(m\) cố định, ta có:

\[
T(n,m)=m n=O(n).
\]

Trong phát biểu này, hằng số ẩn là \(C_m=m\). Với \(m=3\), có thể chọn \(C_3=3\); với \(m=1000\), có thể chọn \(C_{1000}=1000\).

Nhưng nếu \(m\) được phép tăng cùng \(n\), không tồn tại một hằng số \(C\) chung sao cho \(nm\le Cn\) với mọi \(m\). Chia hai vế cho \(n>0\), điều kiện đó đòi hỏi \(m\le C\), trái với việc \(m\) không bị chặn.

Trên miền \(1\le m\le n\), chọn \(m=n\) cho:

\[
T(n,n)=n^2.
\]

Vì vậy không có cận \(O(n)\) đồng đều trên miền này. Cận đúng và đồng đều là:

\[
T(n,m)=O(nm).
\]

Nếu muốn chỉ dùng \(n\) làm tham số chính trên miền \(m\le n\), cận xấu nhất là:

\[
\max_{1\le m\le n}T(n,m)=n^2,
\]

nên \(T(n,m)=O(n^2)\) đồng đều theo \(m\le n\).

Ví dụ này cho thấy một biểu thức có thể là \(O(n)\) khi \(m\) cố định nhưng là \(O(n^2)\) trong trường hợp xấu nhất khi \(m\le n\).

## 4. Cả hằng số và ngưỡng đều phải độc lập

Khi nói một cận là đồng đều, không chỉ hằng số \(C\) mà cả ngưỡng \(n_0\) cũng phải được chọn độc lập với tham số phụ.

Xét:

\[
T(n,m)=n+m,\qquad n,m\ge1.
\]

Với mỗi \(m\) cố định, khi \(n\ge m\):

\[
n+m\le 2n.
\]

Do đó \(T(n,m)=O(n)\) theo từng \(m\) cố định; ta có thể dùng hằng số \(C=2\), nhưng ngưỡng \(n_m=m\) phụ thuộc \(m\).

Trên miền tất cả \(m\ge1\), không có ngưỡng \(n_0\) chung để bảo đảm \(n+m\le2n\) với mọi \(m\), vì với bất kỳ \(n\) nào cũng có thể chọn \(m>n\). Vì thế cận \(O(n)\) không đồng đều trên miền này.

Nếu đặc tả giới hạn \(m\le n\), thì:

\[
n+m\le2n
\]

đúng cho mọi \(n\ge1\) và mọi \(m\) hợp lệ. Khi ấy \(O(n)\) là cận đồng đều.

Khi kiểm tra một phát biểu tiệm cận, hãy xác định cả hai điều kiện: hằng số ẩn có chung không và ngưỡng bắt đầu áp dụng có chung không.

## 5. Miền tham số quyết định cận nào đúng

Một hàm \(T(n,m)\) không có một cận đồng đều duy nhất nếu chưa xác định miền các cặp \((n,m)\) hợp lệ. Cùng một biểu thức có thể có cận khác nhau trên các miền khác nhau.

Xét lại \(T(n,m)=nm\):

| Miền tham số | Cận theo n đồng đều |
|---|---|
| \(m=1\) | \(\Theta(n)\) |
| \(1\le m\le 10\), với 10 là hằng số | \(\Theta(n)\) |
| \(1\le m\le n^{1/2}\) | \(O(n^{3/2})\) |
| \(1\le m\le n\) | \(\Theta(n^2)\) cho cận xấu nhất |
| \(1\le m\le n^2\) | \(O(n^3)\) cho cận xấu nhất |
| \(m\) không bị chặn độc lập với n | Không có cận chỉ theo n trên toàn miền |

Mỗi dòng đang xét một tập đầu vào khác nhau. Không được dùng cận của miền hẹp rồi áp dụng cho miền rộng hơn.

### 5.1. Miền có quan hệ đa thức

Nếu \(m\le n^\alpha\) với \(\alpha\ge0\), thì:

\[
nm\le n^{1+\alpha}.
\]

Vì vậy \(T(n,m)=nm\) có cận \(O(n^{1+\alpha})\) đồng đều trên miền đó. Hằng số trong cận không phụ thuộc \(m\).

### 5.2. Miền có quan hệ logarit

Nếu \(m\le\log n\), thì:

\[
nm\le n\log n.
\]

Do đó \(nm=O(n\log n)\) đồng đều trên miền này. Nếu chỉ biết \(m\) “thường nhỏ” nhưng không có ràng buộc trong đặc tả, không thể sử dụng cận này như một bảo đảm.

## 6. Cận đồng đều với nhiều tham số phụ

Giả sử thuật toán phụ thuộc vào \(n\) và một vector tham số:

\[
\boldsymbol{\theta}=(m,k,r).
\]

Ta có thể mô tả miền tham số hợp lệ theo kích thước chính:

\[
D_n=\{(m,k,r):\text{các điều kiện của bài toán được thỏa}\}.
\]

Cận \(T(n,\boldsymbol{\theta})=O(f(n))\) đồng đều trên họ miền \(D_n\) nếu tồn tại \(C>0,n_0\) sao cho:

\[
\forall n\ge n_0,\ \forall\boldsymbol{\theta}\in D_n:
\quad T(n,\boldsymbol{\theta})\le C f(n).
\]

Hằng số và ngưỡng không được phụ thuộc bất kỳ thành phần nào của vector tham số. Nếu có nhiều tham số chính cùng tăng độc lập, có thể giữ tất cả trong hàm, chẳng hạn \(T(n,m,k)=O(f(n,m,k))\), và yêu cầu hằng số chung trên miền các bộ ba hợp lệ.

### 6.1. Ví dụ với hai kích thước đầu vào

Một thuật toán nhận hai mảng độ dài \(n\) và \(m\), quét cả hai đúng một lần. Nếu mỗi lần xử lý một phần tử có chi phí hằng số, thời gian:

\[
T(n,m)=c_0+c_1n+c_2m.
\]

Ta có:

\[
T(n,m)=O(n+m)
\]

đồng đều trên mọi \(n,m\ge1\), vì có thể chọn một hằng số đủ lớn không phụ thuộc vào \(n,m\).

Nếu đặc tả cho biết \(m\le n\), ta tiếp tục có \(T(n,m)=O(n)\) đồng đều. Nếu không có quan hệ giữa hai độ dài, phải giữ \(n+m\) để mô tả tổng kích thước.

### 6.2. Ví dụ với ba vòng lặp

~~~python
def xu_ly(A, B, C):
    for a in A:
        for b in B:
            for c in C:
                thao_tac_hang_so(a, b, c)
~~~

Gọi độ dài ba danh sách lần lượt là \(n,m,k\). Nếu **thao_tac_hang_so** có chi phí bị chặn bởi một hằng số độc lập với các phần tử và kích thước danh sách, số lần gọi là \(nmk\). Vì thế:

\[
T(n,m,k)=\Theta(nmk)
\]

đồng đều trên mọi bộ kích thước dương. Nếu thân trong so sánh chuỗi có độ dài tối đa \(L\), giả thiết chi phí hằng số không còn đúng; cận phải bổ sung \(L\), ví dụ \(O(nmkL)\) trong trường hợp xấu nhất.

## 7. Cận đồng đều cho O, Ω và Θ

Tính đồng đều áp dụng cho cả ba ký pháp tiệm cận.

### 7.1. O đồng đều

\[
T(n,m)=O(f(n,m))
\]

đồng đều trên miền \(D\) nếu tồn tại \(C,n_0\) chung sao cho:

\[
T(n,m)\le C f(n,m)
\]

với mọi cặp hợp lệ trong miền và mọi kích thước đủ lớn theo quy ước đã chọn.

### 7.2. Ω đồng đều

\[
T(n,m)=\Omega(g(n,m))
\]

đồng đều nếu tồn tại \(c>0,n_0\) chung sao cho:

\[
T(n,m)\ge c g(n,m)
\]

trên toàn bộ miền tham số được xét. Cận dưới đồng đều khẳng định mọi lựa chọn tham số hợp lệ đều cần ít nhất lượng công việc tương ứng.

### 7.3. Θ đồng đều

\[
T(n,m)=\Theta(f(n,m))
\]

đồng đều nếu có hai hằng số \(c_1,c_2>0\) và một ngưỡng chung \(n_0\) sao cho:

\[
c_1 f(n,m)\le T(n,m)\le c_2 f(n,m)
\]

với mọi bộ tham số hợp lệ đủ lớn trong miền đã nêu.

Không đủ để chứng minh cận trên đồng đều và cận dưới chỉ đúng khi một tham số được chọn đặc biệt. Hai phía của cận \(\Theta\) đều phải đúng trên miền mà phát biểu hướng tới.

## 8. Cận đồng đều và trường hợp xấu nhất theo tham số phụ

Một cách xây dựng cận đồng đều là lấy trường hợp xấu nhất theo tham số phụ.

Giả sử \(D_n\) là tập hữu hạn các giá trị tham số phụ hợp lệ. Đặt:

\[
T_{\max}(n)=\max_{\boldsymbol{\theta}\in D_n}
T(n,\boldsymbol{\theta}).
\]

Nếu chứng minh:

\[
T_{\max}(n)\le C f(n)
\]

với mọi \(n\ge n_0\), ta có cận \(O(f(n))\) đồng đều theo toàn bộ tham số phụ trong \(D_n\).

Ngược lại, nếu muốn chứng minh không có cận đồng đều \(O(f(n))\), có thể tìm một dãy đầu vào hợp lệ \((n_t,\boldsymbol{\theta}_t)\) mà tỷ số:

\[
\frac{T(n_t,\boldsymbol{\theta}_t)}{f(n_t)}
\]

không bị chặn khi \(t\) tăng. Khi đó không tồn tại một hằng số chung \(C\) cho mọi đầu vào.

### 8.1. Ví dụ

Với \(T(n,m)=nm\) và \(1\le m\le n\):

\[
T_{\max}(n)=\max_{1\le m\le n}nm=n^2.
\]

Do đó cận xấu nhất theo \(m\) là \(\Theta(n^2)\). Nếu thuật toán có thêm điều kiện khiến trường hợp \(m=n\) không thể xảy ra, miền \(D_n\) phải phản ánh điều kiện đó; không được lấy cực đại trên một miền rộng hơn đặc tả.

### 8.2. Khi miền tham số là vô hạn

Nếu \(D_n\) vô hạn, có thể dùng supremum thay cho maximum:

\[
T_{\mathrm{sup}}(n)=
\sup_{\boldsymbol{\theta}\in D_n}T(n,\boldsymbol{\theta}).
\]

Nếu supremum vô hạn, không thể có cận hữu hạn chỉ theo \(n\) trên toàn miền đó. Nếu supremum hữu hạn và được chặn bởi \(C f(n)\), ta có cận đồng đều.

## 9. Cận đồng đều không đồng nghĩa với cận trung bình

Cận đồng đều yêu cầu bất đẳng thức đúng cho mọi giá trị tham số phụ trong miền. Cận trung bình hoặc kỳ vọng chỉ mô tả chi phí sau khi đã xác định một phân phối.

Giả sử \(M\) là tham số ngẫu nhiên và thời gian là \(T(n,M)\). Chi phí kỳ vọng:

\[
\mathbb{E}[T(n,M)]
=\sum_m \Pr(M=m)\,T(n,m).
\]

Một kỳ vọng nhỏ không bảo đảm mọi giá trị \(m\) đều có chi phí nhỏ. Có thể tồn tại một số giá trị hiếm khiến thời gian rất lớn, nhưng đóng góp vào kỳ vọng không đáng kể nếu xác suất đủ thấp.

Phân biệt:

- **Cận đồng đều:** đúng với mọi tham số phụ hợp lệ.
- **Cận xấu nhất:** lấy giá trị lớn nhất trên miền đầu vào hoặc tham số.
- **Cận trung bình/kỳ vọng:** phụ thuộc phân phối đầu vào hoặc lựa chọn ngẫu nhiên.
- **Cận với xác suất cao:** đúng với xác suất ít nhất một mức được nêu rõ.

Không nên dùng một kết quả kỳ vọng để thay cho bảo đảm đồng đều nếu ứng dụng cần giới hạn cho mọi đầu vào.

## 10. Liên hệ với thuật toán ngẫu nhiên

Với thuật toán ngẫu nhiên, thời gian có thể phụ thuộc cả đầu vào \(x\) lẫn các lựa chọn ngẫu nhiên \(R\):

\[
T(x,R).
\]

Ta có thể nghiên cứu nhiều loại bảo đảm:

1. Cận xấu nhất trên cả đầu vào và lựa chọn ngẫu nhiên.
2. Cận kỳ vọng theo \(R\), với từng đầu vào cố định.
3. Cận kỳ vọng đồng đều theo đầu vào, tức tồn tại một hằng số chung cho mọi đầu vào kích thước \(n\).
4. Cận xác suất cao đồng đều, trong đó xác suất thất bại bị chặn cho mọi đầu vào hợp lệ.

Ví dụ, một thuật toán băm ngẫu nhiên có thể có số lần va chạm kỳ vọng \(O(1)\) cho từng khóa dưới giả thiết hàm băm phù hợp. Nếu muốn bảo đảm tổng chi phí \(O(n)\) kỳ vọng cho mọi tập gồm \(n\) khóa, cần chứng minh cận kỳ vọng có hằng số chung trên mọi tập khóa được phép, theo mô hình chọn hàm băm.

Nếu hằng số phụ thuộc vào tập khóa hoặc phân phối đầu vào, kết quả có thể chỉ là cận điểm. Phát biểu rõ lượng từ giúp tránh nhầm lẫn giữa kỳ vọng cho một đầu vào cụ thể và bảo đảm cho toàn bộ lớp đầu vào.

## 11. Liên hệ với phân tích tham số hóa

Trong phân tích tham số hóa, một bài toán có kích thước tổng \(n\) và tham số đặc biệt \(k\). Một thuật toán là fixed-parameter tractable (FPT) nếu thời gian có dạng:

\[
T(n,k)=f(k)n^c,
\]

trong đó \(c\) là hằng số độc lập với \(k\), còn \(f(k)\) chỉ phụ thuộc \(k\).

Với mỗi \(k\) cố định, biểu thức này là đa thức theo \(n\). Nhưng hằng số hiệu dụng \(f(k)\) có thể tăng rất nhanh khi \(k\) tăng. Do đó:

- Cận đa thức theo \(n\) với \(k\) cố định không tự động là cận đa thức đồng đều theo cả \(n,k\).
- FPT cho phép một hệ số phụ thuộc \(k\), nhưng số mũ của \(n\) phải độc lập \(k\).
- Nếu \(k\) cũng tăng theo \(n\), cần thay quan hệ đó vào \(f(k)n^c\) để đánh giá thời gian thực tế.

### Ví dụ: T(n,k)=2^k n^2

Với \(k\) cố định, thời gian là \(O(n^2)\) theo \(n\), nhưng hằng số ẩn có chứa \(2^k\).

Nếu miền tham số giới hạn \(k\le\log_2 n\), thì:

\[
2^k n^2\le n\cdot n^2=n^3.
\]

Trên miền đó, ta có cận \(O(n^3)\) đồng đều. Nhưng nếu \(k\) không bị chặn theo \(n\), không thể bỏ \(2^k\) và khẳng định \(O(n^2)\) đồng đều.

Đây là lý do phải phân biệt “đa thức khi tham số được cố định” với “một cận đồng đều trên mọi giá trị của tham số”.

## 12. Hằng số ẩn trong các thuật toán thực tế

Hằng số trong ký pháp tiệm cận có thể phụ thuộc vào các yếu tố được cố định bởi mô hình, chẳng hạn:

- Kiểu dữ liệu có kích thước cố định.
- Phần cứng hoặc mô hình máy đã chọn.
- Một tham số cấu hình được cố định trong bài toán.
- Một giới hạn độ dài được đặc tả là hằng số độc lập với kích thước đầu vào.

Nhưng nếu yếu tố đó được phép tăng cùng đầu vào, không nên âm thầm đưa nó vào hằng số.

Ví dụ, so sánh hai chuỗi dài tối đa \(L\) có cận \(O(L)\). Nếu \(L\) là hằng số cố định, có thể xem phép so sánh là \(O(1)\) theo số chuỗi \(n\). Nếu \(L\) thay đổi theo dữ liệu, thời gian sắp xếp \(n\) chuỗi bằng thuật toán so sánh cần giữ chi phí độ dài, với cận đơn giản \(O(nL\log n)\).

Một cận đồng đều phải nói rõ liệu \(L\) nằm trong miền biến thiên hay bị chặn bởi một hằng số cố định.

## 13. Cận đồng đều cho bộ nhớ

Tính đồng đều không chỉ áp dụng cho thời gian. Giả sử thuật toán có bộ nhớ phụ trợ:

\[
S(n,m)=n+m.
\]

Trên miền \(m\le n\), ta có:

\[
S(n,m)\le2n,
\]

nên \(S(n,m)=O(n)\) đồng đều theo \(m\le n\). Trên miền \(m\) không bị chặn, không có cận \(O(n)\) đồng đều chỉ theo \(n\).

Nếu thuật toán dùng một bảng kích thước \(k\) và một hàng đợi kích thước tối đa \(n\), bộ nhớ phụ trợ là \(O(n+k)\). Chỉ khi đặc tả bảo đảm \(k=O(n)\) mới rút gọn thành \(O(n)\) đồng đều.

Với thuật toán song song, số worker \(p\) cũng có thể là tham số. Nếu mỗi worker dùng \(O(n)\) bộ nhớ riêng, tổng bộ nhớ có thể là \(O(pn)\). Chỉ khi \(p\) bị chặn bởi một hằng số hoặc có quan hệ cụ thể với \(n\), ta mới rút gọn theo \(n\).

## 14. Cận đồng đều trong mô hình I/O và song song

Khi nhiều tham số cùng thay đổi, chi phí I/O và giao tiếp cũng cần được phát biểu đồng đều.

### 14.1. Mô hình I/O

Giả sử dữ liệu có \(N\) phần tử, bộ nhớ trong chứa được \(M\) phần tử và mỗi khối truyền có \(B\) phần tử. Một lần quét tuần tự cần:

\[
\Theta(N/B)
\]

lần truyền khối, với giả thiết dữ liệu được lưu liên tục, các khối được đọc tuần tự và bộ nhớ trong chứa được ít nhất một khối.

Nếu \(M\) hoặc \(B\) cũng thay đổi theo hệ thống, không được tự ý coi chúng là hằng số. Một cận đồng đều phải xác định miền các bộ \((N,M,B)\), ví dụ \(1\le B\le M\le N\), và chứng minh hằng số không phụ thuộc vào các giá trị hợp lệ đó.

### 14.2. Thuật toán song song

Thời gian chạy song song thường phụ thuộc vào:

- \(W\): tổng lượng công việc.
- \(D\): độ sâu hoặc đường găng.
- \(P\): số bộ xử lý.

Một cận lý tưởng thường được viết theo \(W/P+D\), nhưng bảo đảm thực tế còn phụ thuộc chi phí lập lịch, đồng bộ và giao tiếp. Nếu \(P\) được phép tăng, không thể giấu các chi phí liên quan đến \(P\) vào hằng số. Cần nêu rõ miền \(P\) và mô hình thực thi khi phát biểu cận.

## 15. Cách kiểm tra một cận có đồng đều hay không

Khi nhận một phát biểu như \(T(n,m)=O(f(n))\), hãy thực hiện các bước sau:

1. **Xác định tham số nào đang biến thiên.** Phân biệt tham số chính, tham số phụ được giữ cố định và tham số phụ có thể tăng.
2. **Viết miền hợp lệ.** Ví dụ \(1\le m\le n\), \(m\le\log n\), hoặc \(m\) độc lập với \(n\).
3. **Viết rõ lượng từ.** Cận điểm có dạng \(\forall m\,\exists C_m,n_m\); cận đồng đều có dạng \(\exists C,n_0\,\forall m\).
4. **Kiểm tra hằng số ẩn.** Tìm xem phép chứng minh có dùng một hệ số phụ thuộc tham số đang biến thiên không.
5. **Kiểm tra ngưỡng.** Một điều kiện kiểu \(n\ge m\) có thể khiến ngưỡng bắt đầu phụ thuộc \(m\).
6. **Tìm trường hợp biên của miền.** Chọn tham số phụ lớn nhất hoặc tăng nhanh nhất theo \(n\) để thử cận.
7. **Lấy cực đại nếu cần.** Xét \(T_{\max}(n)=\max_{\theta\in D_n}T(n,\theta)\) rồi phân tích hàm một biến này.
8. **Phân biệt bảo đảm với trung bình.** Nếu cận dựa trên phân phối, hãy ghi rõ kỳ vọng hoặc xác suất thay vì gọi là đồng đều.

Nếu không thể tìm một hằng số và ngưỡng chung, hãy giữ các tham số trong biểu thức hoặc thay bằng cận xấu nhất trên miền tham số.

## 16. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Giữ \(m\) cố định rồi kết luận cận đúng cho mọi \(m\) | Hằng số hoặc ngưỡng có thể phụ thuộc \(m\) | Nêu rõ cận là điểm hay đồng đều |
| Bỏ tham số phụ vào hằng số dù nó tăng theo đầu vào | Hằng số không còn độc lập với kích thước | Giữ tham số trong hàm chi phí hoặc dùng cận miền |
| Chỉ kiểm tra hằng số, bỏ qua ngưỡng | Ngưỡng \(n_0\) có thể phụ thuộc tham số phụ | Kiểm tra cả \(C\) và \(n_0\) |
| Không nêu miền tham số | Không biết cận cần đúng cho những đầu vào nào | Định nghĩa \(D_n\) hoặc quan hệ giữa các tham số |
| Dùng cận kỳ vọng như cận cho mọi đầu vào | Kỳ vọng không giới hạn mọi trường hợp riêng lẻ | Phân biệt kỳ vọng, trường hợp xấu nhất và cận xác suất cao |
| Chứng minh cận trên đồng đều nhưng cận dưới chỉ cho một trường hợp | Chưa đủ để kết luận \(\Theta\) đồng đều | Chứng minh cả hai phía trên cùng miền |
| Gọi một tham số “nhỏ” mà không có giới hạn | Tính nhỏ không được bảo đảm khi đầu vào thay đổi | Nêu quan hệ như \(m\le\log n\) hoặc \(m\le n^\alpha\) |
| Gộp tham số rồi quên điều kiện gộp | Cận mới có thể chỉ đúng trên miền hẹp | Ghi rõ quan hệ và kiểm tra lại miền |

## 17. Bài tập tự kiểm tra

### Bài 1

Cho \(T(n,m)=nm\). Với mỗi \(m\) cố định, cận theo \(n\) là gì? Cận \(O(n)\) có đồng đều trên miền \(1\le m\le n\) không?

**Đáp án:** Với mỗi \(m\) cố định, \(T(n,m)=O(n)\) với hằng số \(C_m=m\). Cận đó không đồng đều trên \(1\le m\le n\), vì chọn \(m=n\) cho \(T=n^2\). Cận đồng đều có thể viết là \(O(nm)\), hoặc \(O(n^2)\) nếu chỉ dùng \(n\) trên miền này.

### Bài 2

Cho \(T(n,m)=n+m\). Chứng minh cận \(O(n)\) đồng đều khi \(1\le m\le n\).

**Đáp án:** Từ \(m\le n\), suy ra \(n+m\le2n\). Chọn \(C=2\), \(n_0=1\), độc lập với \(m\). Vì vậy cận là đồng đều.

### Bài 3

Cho \(T(n,m)=n+m\), nhưng \(m\) không bị chặn theo \(n\). Vì sao không có cận \(O(n)\) đồng đều?

**Đáp án:** Với mọi \(n\), có thể chọn \(m\) lớn hơn \(Cn\) với bất kỳ hằng số \(C\) nào. Do đó không tồn tại một hằng số chung chặn \(n+m\) bởi \(Cn\) trên toàn miền.

### Bài 4

Cho \(T(n,k)=2^k n^2\). Nếu \(k\le\log_2 n\), hãy tìm một cận chỉ theo \(n\), đồng đều theo \(k\).

**Đáp án:** Vì \(2^k\le n\), ta có \(T(n,k)\le n^3\). Do đó \(O(n^3)\) là cận đồng đều trên miền \(k\le\log_2 n\).

### Bài 5

Một thuật toán dùng \(O(n+k)\) bộ nhớ. Điều kiện nào cho phép kết luận bộ nhớ \(O(n)\) đồng đều?

**Đáp án:** Cần một quan hệ được bảo đảm như \(k=O(n)\), với hằng số trong quan hệ độc lập với đầu vào. Nếu \(k\) có thể tăng nhanh hơn \(n\), phải giữ \(k\) trong cận.

### Bài 6

Một thuật toán ngẫu nhiên có thời gian kỳ vọng \(O(n)\) cho từng đầu vào riêng. Điều đó có tự động bảo đảm một cận kỳ vọng đồng đều cho mọi đầu vào kích thước \(n\) không?

**Đáp án:** Không nhất thiết. Hằng số ẩn có thể phụ thuộc đầu vào. Muốn có bảo đảm đồng đều, cần một hằng số chung cho mọi đầu vào hợp lệ có kích thước \(n\).

## 18. Kết luận

Cận tiệm cận với nhiều tham số chỉ rõ ý nghĩa khi ta xác định tham số nào được giữ cố định, tham số nào được phép thay đổi và miền đầu vào hợp lệ. Một cận theo từng tham số cố định có thể dùng hằng số hoặc ngưỡng phụ thuộc tham số đó. Cận đồng đều đòi hỏi cả hằng số lẫn ngưỡng chung, không phụ thuộc các tham số đang biến thiên.

Để phát biểu cận chính xác, hãy viết rõ miền tham số, giữ các đại lượng độc lập trong hàm chi phí, và chỉ rút gọn khi có quan hệ được đặc tả. Khi cần cận chỉ theo một kích thước chính, có thể lấy trường hợp xấu nhất trên các tham số phụ. Cũng cần phân biệt cận đồng đều với cận kỳ vọng, cận trung bình và cận xác suất cao. Những bước này giúp các kết luận \(O\), \(\Omega\), \(\Theta\) phản ánh đúng mọi đầu vào mà thuật toán được yêu cầu xử lý.
