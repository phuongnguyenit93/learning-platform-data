# Cận đồng đều khi nhiều tham số cùng thay đổi

Trong nhiều bài toán, kích thước đầu vào được mô tả bằng nhiều tham số. Một thuật toán xử lý ma trận phụ thuộc vào số hàng và số cột; thuật toán trên đồ thị phụ thuộc vào số đỉnh và số cạnh; thuật toán xử lý văn bản có thể phụ thuộc vào số chuỗi và tổng độ dài chuỗi. Khi các tham số cùng thay đổi, chỉ viết \(O(n)\) hoặc \(O(n^2)\) có thể che mất một phần quan trọng của chi phí.

Ký hiệu tiệm cận nhiều biến cho phép biểu diễn chi phí theo từng tham số. Tuy nhiên, cần chú ý đến tính **đồng đều** của cận: hằng số ẩn trong ký hiệu phải dùng được cho mọi giá trị tham số thuộc miền đang xét, thay vì thay đổi tùy ý theo một tham số khác.

Bài học trình bày cách định nghĩa \(O\), \(\Omega\), \(\Theta\) cho hàm nhiều biến; xác định miền và chế độ tăng trưởng; phân biệt cận đồng đều với cận khi cố định một tham số; và áp dụng qua các ví dụ thuật toán.

## 1. Vì sao cần nhiều tham số?

Một tham số duy nhất phù hợp khi kích thước đầu vào được mô tả đầy đủ bằng một đại lượng. Nhưng nhiều cấu trúc dữ liệu có ít nhất hai chiều độc lập.

| Bài toán hoặc cấu trúc | Các tham số | Chi phí điển hình |
|---|---|---|
| Duyệt ma trận | \(r,c\) | \(\Theta(rc)\) |
| Duyệt đồ thị bằng danh sách kề | \(V,E\) | \(\Theta(V+E)\) |
| So sánh hai chuỗi | \(L_1,L_2\) | \(O(\min(L_1,L_2)+1)\) |
| Xử lý \(n\) khóa chuỗi | \(n,L_{\text{total}}\) | Phụ thuộc số khóa và tổng độ dài |
| Nhân ma trận \(r\times s\) với \(s\times c\) | \(r,s,c\) | \(\Theta(rsc)\) theo phép nhân vô hướng cơ bản |
| Xử lý dữ liệu nén | \(m,n\) | Có thể phụ thuộc kích thước mã hóa và kích thước sau giải nén |

Ví dụ, một ma trận \(r\times c\) có thể rất cao và hẹp, hoặc thấp và rộng. Nếu chỉ gọi kích thước là \(n\), ta phải nói rõ \(n\) đại diện cho số phần tử \(rc\), số hàng, số cột hay một giả định về quan hệ giữa chúng.

Giữ riêng các tham số giúp:

- Diễn tả chính xác chi phí theo từng chiều dữ liệu.
- So sánh các đầu vào có cùng số phần tử nhưng hình dạng khác nhau.
- Nêu rõ giả định như \(c\leq r\) hoặc \(r=\Theta(c)\).
- Tránh đưa ra cận chỉ đúng khi một tham số được giữ cố định.

## 2. Hàm chi phí nhiều biến và miền tham số

Thay vì viết \(T(n)\), ta có thể viết:

\[
T(n,m),\quad T(V,E),\quad T(r,s,c)
\]

để thể hiện chi phí phụ thuộc vào nhiều tham số.

Một hàm nhiều biến luôn được xét trên một **miền tham số**. Chẳng hạn:

- \(n,m\geq1\), nếu hai kích thước có thể thay đổi độc lập.
- \(1\leq m\leq n\), nếu \(m\) luôn không lớn hơn \(n\).
- \(E\leq V(V-1)/2\), nếu xét đồ thị vô hướng đơn.
- \(r,s,c\geq1\), nếu ba kích thước ma trận có thể thay đổi độc lập.

Miền này là một phần của phát biểu độ phức tạp. Một cận đúng trên toàn bộ miền \(n,m\geq1\) có thể không còn chặt khi áp dụng cho một miền con; ngược lại, một cận chỉ đúng dưới giả định \(m\leq n\) không được tự động dùng cho mọi cặp \(n,m\).

### 2.1. Các tham số cùng lớn

Một cách hiểu phổ biến của giới hạn nhiều biến là các tham số cùng tiến tới vô hạn. Ta cần xác định miền mà mọi tham số được xem là đủ lớn.

Cho \(f,g:D\to\mathbb{R}_{\geq0}\), với \(D\subseteq\mathbb{N}^d\). Ta nói:

\[
f(\mathbf{x})=O(g(\mathbf{x}))
\]

đồng đều trên miền \(D\), nếu tồn tại hằng số \(C>0\) và các ngưỡng \(N_1,\ldots,N_d\) sao cho:

\[
f(\mathbf{x})\leq Cg(\mathbf{x})
\]

với mọi \(\mathbf{x}=(x_1,\ldots,x_d)\in D\) thỏa \(x_j\geq N_j\) cho mọi \(j\).

Điểm quan trọng là \(C\) và các ngưỡng được chọn một lần cho cả miền đuôi đang xét. Chúng không được phụ thuộc vào giá trị cụ thể của các tham số sau khi đã vượt ngưỡng.

Tương tự, \(f(\mathbf{x})=\Omega(g(\mathbf{x}))\) đồng đều nếu tồn tại \(c>0\) và các ngưỡng sao cho:

\[
f(\mathbf{x})\geq cg(\mathbf{x})
\]

trên miền đuôi đó.

Ta có:

\[
f(\mathbf{x})=\Theta(g(\mathbf{x}))
\]

khi tồn tại hai hằng số dương \(c,C\) và các ngưỡng thích hợp sao cho:

\[
cg(\mathbf{x})\leq f(\mathbf{x})\leq Cg(\mathbf{x})
\]

với mọi điểm thuộc miền đuôi đang xét.

Đây là cách phát biểu theo miền đuôi tọa độ. Nếu bài toán chỉ quan tâm đến một chế độ tăng trưởng khác, chẳng hạn \(m\leq n\) hoặc \(m/n\) nằm trong một khoảng cố định, cần nêu miền đó rõ ràng và đặt các lượng từ trên chính miền ấy.

### 2.2. Khi một số tham số không cần tiến tới vô hạn

Trong phân tích thuật toán, đôi khi ta muốn một cận theo \(n\) đúng với mọi \(m\) trong một tập cho trước, kể cả khi \(m\) nhỏ. Khi đó, cách phát biểu thích hợp là:

\[
\exists C,n_0\quad
\forall n\geq n_0,\ \forall m\in M:
\quad f(n,m)\leq Cg(n,m).
\]

Đây cũng là một yêu cầu đồng đều: cùng một hằng số \(C\) phải dùng được cho mọi \(m\in M\).

Có thể dùng các dạng lượng từ khác nhau tùy bài toán. Điều cần tránh là nói “đồng đều” nhưng lại cho phép hằng số ẩn thay đổi theo tham số mà ta đang muốn kiểm soát.

## 3. Cận đồng đều và cận khi cố định tham số

Đây là khác biệt dễ gây nhầm lẫn nhất trong phân tích nhiều biến.

Xét:

\[
T(n,m)=mn.
\]

Nếu cố định \(m\), ta có thể viết:

\[
T(n,m)=O(n),
\]

vì với giá trị \(m\) đã cố định, \(m\) là một hằng số nhân.

Nhưng cận này **không đồng đều theo \(m\)** khi \(m\) cũng có thể tăng. Để chứng minh \(mn=O(n)\) đồng đều trên mọi \(m\geq1\), phải có một hằng số \(C\) sao cho \(mn\leq Cn\), tức \(m\leq C\) cho mọi \(m\). Điều này không đúng nếu \(m\) không bị chặn.

Cận phù hợp khi cả hai tham số thay đổi là:

\[
T(n,m)=\Theta(nm).
\]

| Cách xét | Kết luận | Điều kiện |
|---|---|---|
| Giữ \(m\) cố định, cho \(n\) tăng | \(T(n,m)=O(n)\) | Hằng số có thể phụ thuộc vào giá trị \(m\) đã cố định |
| Cho \(n,m\) cùng thay đổi | \(T(n,m)=\Theta(nm)\) | Hằng số không phụ thuộc vào \(n,m\) |
| Giả sử \(m\leq M\) với \(M\) cố định | \(T(n,m)=O(n)\) đồng đều theo \(m\) | Có giới hạn chung \(M\) |

Câu “\(m\) là hằng số” chỉ hợp lệ nếu bài toán thật sự giữ \(m\) cố định hoặc có một giới hạn độc lập với \(n\). Nếu \(m\) tăng theo \(n\), phải giữ quan hệ đó trong mô hình.

### 3.1. Ví dụ với số mũ phụ thuộc tham số

Xét:

\[
f(n,m)=n^m.
\]

Với mỗi \(m\) cố định, đây là một đa thức theo \(n\), có bậc \(m\). Nhưng nếu \(m\) cũng tăng, không có một bậc đa thức cố định nào mô tả được toàn bộ họ hàm này trên miền không giới hạn.

Vì vậy, phát biểu “\(n^m\) là thời gian đa thức” chỉ đúng khi \(m\) được xem là hằng số. Nếu \(m\) là một phần của đầu vào, cần phân tích nó như một tham số biến.

## 4. Các ví dụ về cận nhiều biến

### 4.1. Duyệt ma trận chữ nhật

Cho ma trận có \(r\) hàng và \(c\) cột. Thuật toán duyệt mọi ô:

~~~text
for i = 1 to r:
    for j = 1 to c:
        process(A[i][j])
~~~

Mỗi ô được xử lý một số lần hằng số. Tổng số ô là \(rc\), do đó:

\[
T(r,c)=\Theta(rc).
\]

Nếu \(r=c=n\), ta có \(\Theta(n^2)\). Nếu ma trận có \(r=n\), \(c=1\), thời gian chỉ là \(\Theta(n)\). Kết luận \(\Theta(n^2)\) chỉ phù hợp với trường hợp hai chiều cùng tỷ lệ với \(n\).

### 4.2. Duyệt đồ thị

Với biểu diễn danh sách kề, một thuật toán duyệt đồ thị có thể thăm mỗi đỉnh và xét mỗi cạnh một số lần hằng số. Do đó:

\[
T(V,E)=\Theta(V+E)
\]

cho một lượt duyệt đầy đủ trong mô hình chuẩn.

Đối với đồ thị thưa, \(E=O(V)\), nên cận rút gọn là \(O(V)\). Đối với đồ thị dày, \(E=\Theta(V^2)\), nên thời gian là \(\Theta(V^2)\).

Không thể thay \(V+E\) bằng \(V\) nếu chưa nêu giả định đồ thị thưa. Hai đồ thị có cùng số đỉnh nhưng số cạnh khác nhau có thể đòi hỏi lượng công việc rất khác nhau.

### 4.3. Một tổng có hai chế độ tăng trưởng

Xét tổng:

\[
T(n,m)=\sum_{i=1}^{n}\min(i,m),
\qquad n,m\geq1.
\]

Ta chia thành hai trường hợp.

**Trường hợp \(n\leq m\):**

Với mọi \(i\leq n\), ta có \(\min(i,m)=i\). Vì vậy:

\[
T(n,m)=\sum_{i=1}^{n}i
=\frac{n(n+1)}{2}
=\Theta(n^2).
\]

**Trường hợp \(n\geq m\):**

Các số hạng đầu tăng từ 1 đến \(m\), sau đó mỗi số hạng bằng \(m\):

\[
\begin{aligned}
T(n,m)
&=\sum_{i=1}^{m}i+\sum_{i=m+1}^{n}m\\
&=\frac{m(m+1)}{2}+m(n-m)\\
&=mn-\frac{m(m-1)}{2}\\
&=\Theta(nm).
\end{aligned}
\]

Gộp hai trường hợp, ta có một biểu thức đồng đều trên toàn miền \(n,m\geq1\):

\[
\boxed{T(n,m)=\Theta\bigl(n\min(n,m)\bigr)}.
\]

Thật vậy, nếu \(n\leq m\), tổng bằng \(n(n+1)/2\), nằm giữa \(n^2/2\) và \(n^2\). Nếu \(n\geq m\), tổng bằng \(mn-m(m-1)/2\), nằm giữa \(nm/2\) và \(nm\). Có thể chọn cùng các hằng số cho cả hai miền.

Ví dụ này cho thấy một công thức nhiều biến có thể có những chế độ tăng trưởng khác nhau. Viết từng trường hợp rồi tìm một biểu thức gộp giúp có cận rõ ràng trên toàn miền.

### 4.4. Tổng hai kích thước

Xét:

\[
f(n,m)=n+m.
\]

Với mọi \(n,m\geq0\):

\[
\max(n,m)\leq n+m\leq2\max(n,m).
\]

Vì vậy:

\[
n+m=\Theta(\max(n,m))
\]

đồng đều trên miền đang xét.

Cũng có thể dùng \(n+m\) làm biểu thức đại diện cho chính tổng. Nhưng không thể kết luận \(\Theta(n)\) trên miền không giới hạn cả \(n\) lẫn \(m\), vì \(m\) có thể lớn hơn \(n\) tùy ý.

### 4.5. Nhân ma trận chữ nhật

Nhân ma trận \(A\) kích thước \(r\times s\) với ma trận \(B\) kích thước \(s\times c\) bằng thuật toán ba vòng lặp cơ bản:

~~~text
for i = 1 to r:
    for j = 1 to c:
        C[i][j] = 0
        for k = 1 to s:
            C[i][j] += A[i][k] * B[k][j]
~~~

Có \(r c\) ô kết quả và mỗi ô cần \(s\) phép nhân cộng. Do đó:

\[
T(r,s,c)=\Theta(rsc)
\]

trong mô hình phép toán số học có chi phí hằng số.

Nếu ba chiều bằng nhau \(r=s=c=n\), ta thu được \(\Theta(n^3)\). Với ma trận chữ nhật, không nên thay cả ba tham số bằng một \(n\) nếu chưa có giả định về tỷ lệ giữa các chiều.

## 5. Cách chứng minh cận đồng đều

Để chứng minh một cận nhiều biến, ta vẫn dùng bất đẳng thức như trong trường hợp một biến. Khác biệt là mọi hằng số phải độc lập với tất cả tham số biến trên miền đã nêu.

### 5.1. Chặn trên

Muốn chứng minh:

\[
T(n,m)=O(g(n,m)),
\]

hãy tìm \(C>0\) sao cho:

\[
T(n,m)\leq Cg(n,m)
\]

với mọi cặp \((n,m)\) đủ lớn trong miền \(D\).

Ví dụ, với \(n,m\geq1\):

\[
n+m\leq2\max(n,m).
\]

Hằng số 2 không phụ thuộc vào \(n\) hoặc \(m\), nên đây là cận đồng đều.

### 5.2. Chặn dưới

Muốn chứng minh:

\[
T(n,m)=\Omega(g(n,m)),
\]

hãy tìm \(c>0\) sao cho:

\[
T(n,m)\geq cg(n,m)
\]

trên toàn bộ miền đuôi.

Với thuật toán duyệt mọi ô của ma trận, mỗi ô cần được xử lý, nên có ít nhất \(rc\) lần xử lý. Nếu mỗi lần có chi phí hằng số dương, ta có cận dưới \(\Omega(rc)\).

### 5.3. Chặn chặt

Muốn chứng minh \(\Theta(g(n,m))\), cần ghép hai bất đẳng thức:

\[
cg(n,m)\leq T(n,m)\leq Cg(n,m).
\]

Không đủ nếu chỉ chứng minh được chặn trên hoặc chỉ chứng minh được chặn dưới. Các hằng số \(c,C\) phải áp dụng đồng thời cho mọi cặp tham số trong miền đã chọn.

### 5.4. Chia miền thành các trường hợp

Nếu biểu thức chứa hàm min, max, điều kiện hoặc các ngưỡng phụ thuộc tham số, hãy chia miền theo quan hệ giữa các tham số.

Ví dụ:

\[
\min(n,m)=
\begin{cases}
n, & n\leq m,\\
m, & n>m.
\end{cases}
\]

Ta chứng minh cận trong từng trường hợp. Nếu muốn một kết luận trên toàn miền, cần chọn các hằng số chung hoặc tìm một biểu thức gộp sao cho các bất đẳng thức đúng ở tất cả trường hợp.

Không nên chọn một hằng số khác nhau tùy ý cho mỗi cặp \((n,m)\), vì như vậy không tạo ra cận đồng đều.

## 6. Quan hệ giữa các tham số và chế độ tăng trưởng

Một số bài toán có ràng buộc giữa các tham số. Ràng buộc này có thể giúp rút gọn công thức, nhưng phải được ghi rõ.

### 6.1. Tham số độc lập

Nếu \(n,m\) có thể tăng độc lập, ta giữ cả hai trong biểu thức. Ví dụ:

\[
T(n,m)=\Theta(nm).
\]

Không có cơ sở để thay \(m\) bằng \(n\) hoặc một hằng số.

### 6.2. Tham số có quan hệ thứ tự

Nếu miền đầu vào bảo đảm \(m\leq n\), ta có:

\[
n+m=\Theta(n).
\]

Cận này đồng đều trên miền \(1\leq m\leq n\), vì \(n\leq n+m\leq2n\).

Nếu bảo đảm \(m\geq n\), thì:

\[
n+m=\Theta(m).
\]

### 6.3. Tham số cùng bậc

Nếu \(m=\Theta(n)\), thì:

\[
nm=\Theta(n^2)
\]

và:

\[
n+m=\Theta(n).
\]

Đây là trường hợp có thể quy nhiều tham số về một tham số đại diện, vì quan hệ cùng bậc đã được nêu và chứng minh.

### 6.4. Tham số tăng theo một hàm

Nếu \(m=\Theta(\log n)\), thì:

\[
nm=\Theta(n\log n).
\]

Nếu \(m=\Theta(n^\alpha)\) với \(\alpha\geq0\) cố định, thì:

\[
nm=\Theta(n^{1+\alpha}).
\]

Khi một tham số là hàm của tham số khác, hãy thay thế sau khi ghi rõ quan hệ đó. Kết quả rút gọn chỉ áp dụng cho chế độ tăng trưởng đã giả định.

## 7. Hằng số ẩn và tính đồng đều trong phân tích thuật toán

Ký hiệu tiệm cận bỏ qua hệ số hằng số, nhưng điều đó không có nghĩa hằng số được phép tăng theo kích thước đầu vào.

Xét phát biểu:

\[
T(n,m)\leq C(m)n.
\]

Nếu \(C(m)\) phụ thuộc vào \(m\), đây có thể là một cận \(O(n)\) khi cố định \(m\). Nhưng nó không chứng minh \(O(n)\) đồng đều theo \(m\).

Một phát biểu đồng đều cần:

\[
T(n,m)\leq Cn
\]

với cùng một \(C\) cho mọi \(m\) thuộc miền được xét.

### 7.1. Hằng số có thể phụ thuộc vào điều gì?

Trong một bài toán nhiều tham số, hằng số ẩn có thể phụ thuộc vào:

- Mô hình máy hoặc cách định nghĩa chi phí đã cố định.
- Các hằng số cố định trong thuật toán.
- Một giới hạn cố định được nêu rõ trong đặc tả.

Hằng số không được phụ thuộc vào những tham số mà phát biểu đang cho phép tăng không giới hạn.

Nếu một tham số được cố định trước khi xét giới hạn, ta có thể cho phép hằng số phụ thuộc vào nó. Khi đó, phải nói rõ đây là phân tích theo một tham số, với các tham số còn lại được giữ cố định.

### 7.2. Phân biệt cận điểm và cận đồng đều

Một cận điểm có thể đúng cho từng giá trị tham số riêng lẻ nhưng không có một hằng số chung. Ví dụ, với mỗi \(m\) cố định, \(mn=O(n)\), nhưng không có hằng số chung cho mọi \(m\geq1\).

Khi đánh giá một kết quả, hãy hỏi:

1. Những tham số nào đang tăng?
2. Những tham số nào được giữ cố định?
3. Hằng số ẩn có phụ thuộc vào tham số nào?
4. Cận có đúng trên toàn miền đầu vào hay chỉ trên một miền con?

Trả lời được bốn câu này sẽ làm rõ ý nghĩa của ký hiệu tiệm cận được sử dụng.

## 8. Chặn đồng đều trong trường hợp tốt nhất, xấu nhất và trung bình

Khi chi phí phụ thuộc cả kích thước lẫn nội dung đầu vào, ta có thể viết:

\[
T_{\text{best}}(n,m),\quad
T_{\text{worst}}(n,m),\quad
T_{\text{avg}}(n,m).
\]

Mỗi hàm mô tả một cách tổng hợp khác nhau:

- Tốt nhất: lấy chi phí nhỏ nhất trong các đầu vào hợp lệ có kích thước \((n,m)\).
- Xấu nhất: lấy chi phí lớn nhất trong các đầu vào hợp lệ có kích thước \((n,m)\).
- Trung bình: lấy kỳ vọng theo một phân phối đầu vào được xác định trên tập dữ liệu có kích thước đó.

Nếu phân phối xác suất thay đổi theo \(n,m\), hàm trung bình cũng phụ thuộc vào lựa chọn phân phối. Khi đưa ra một cận trung bình đồng đều, cần nêu giả định về phân phối và xác định các hằng số có độc lập với các tham số hay không.

Ví dụ, thuật toán tìm kiếm có thể phụ thuộc vào số phần tử \(n\) và độ dài khóa \(L\). Nếu mỗi phép so sánh khóa tốn \(O(L)\) và có tối đa \(O(n)\) phép so sánh, ta có cận xấu nhất:

\[
T_{\text{worst}}(n,L)=O(nL).
\]

Cận này đồng đều nếu mọi khóa có độ dài không vượt quá \(L\) và chi phí so sánh mỗi ký tự bị chặn bởi cùng một hằng số.

## 9. Các phép biến đổi hữu ích

Khi thao tác với hàm nhiều biến, một số quy tắc quen thuộc vẫn đúng nếu các cận thành phần đều đồng đều trên cùng miền.

### 9.1. Tổng

Nếu:

\[
f_1(\mathbf{x})=O(g_1(\mathbf{x})),
\qquad
f_2(\mathbf{x})=O(g_2(\mathbf{x})),
\]

với các hằng số đồng đều, thì:

\[
f_1(\mathbf{x})+f_2(\mathbf{x})
=
O(g_1(\mathbf{x})+g_2(\mathbf{x})).
\]

Đặc biệt, với các hàm không âm:

\[
g_1+g_2=\Theta(\max(g_1,g_2))
\]

vì:

\[
\max(g_1,g_2)\leq g_1+g_2\leq2\max(g_1,g_2).
\]

### 9.2. Tích

Nếu \(f_1=O(g_1)\) và \(f_2=O(g_2)\) đồng đều, thì:

\[
f_1f_2=O(g_1g_2)
\]

đồng đều trên miền mà các hàm không âm và các cận thành phần cùng áp dụng.

### 9.3. Thay thế theo quan hệ tham số

Nếu miền bảo đảm \(m\leq n\), ta có thể thay \(n+m\) bằng \(\Theta(n)\). Nếu miền không có ràng buộc đó, phép thay không còn đúng trên toàn miền.

Mọi phép rút gọn phải dựa trên quan hệ tham số đã được nêu, không dựa vào một hình dung mặc định về dữ liệu.

## 10. Quy trình tìm cận đồng đều

Khi phân tích một thuật toán có nhiều tham số, hãy làm theo các bước:

1. Liệt kê tất cả tham số kích thước và giải thích ý nghĩa của từng tham số.
2. Xác định miền hợp lệ và mọi quan hệ ràng buộc giữa các tham số.
3. Viết hàm chi phí theo các tham số trước khi thay thế hoặc gộp chúng.
4. Xác định tham số nào cùng tăng, tham số nào được giữ cố định và tham số nào bị chặn.
5. Chọn hàm \(g\) để làm cận trên hoặc cận dưới.
6. Chứng minh bất đẳng thức với hằng số độc lập với mọi tham số đang biến thiên.
7. Nếu biểu thức chứa hàm min, max hoặc ngưỡng, chia miền thành các trường hợp.
8. Nếu muốn rút gọn về một tham số, chứng minh quan hệ giữa các tham số trước.
9. Kiểm tra cả chặn trên và chặn dưới nếu kết luận \(\Theta\).
10. Ghi rõ cận áp dụng cho trường hợp tốt nhất, xấu nhất hay trung bình.

## 11. Những lỗi thường gặp

- **Coi một tham số là hằng số mà không có giả định.** Cận \(O(n)\) có thể đúng khi cố định \(m\), nhưng không đồng đều khi \(m\) tăng.
- **Không nêu miền tham số.** Công thức có thể đúng khi \(m\leq n\) nhưng sai trên miền độc lập.
- **Dùng một tham số đại diện không phù hợp.** Ma trận chữ nhật không nhất thiết có hai chiều bằng nhau.
- **Để hằng số ẩn phụ thuộc vào tham số đang biến thiên.** Khi đó cận không còn đồng đều.
- **Chỉ xét một đường đi tăng trưởng.** Cận đúng khi \(m=n\) chưa chắc đúng khi \(m\) lớn hơn hoặc nhỏ hơn \(n\) nhiều lần.
- **Gộp các trường hợp mà không kiểm tra hằng số chung.** Chứng minh riêng từng trường hợp cần được kết hợp thành một cận trên toàn miền.
- **Nhầm cận xấu nhất với cận trung bình.** Kỳ vọng phụ thuộc vào phân phối đầu vào, còn trường hợp xấu nhất lấy trên mọi đầu vào hợp lệ.
- **Rút gọn biểu thức quá sớm.** Giữ các tham số riêng giúp phát hiện thành phần chi phí bị chi phối bởi một chiều dữ liệu khác.

## 12. Câu hỏi tự kiểm tra

1. Một cận \(O(n)\) khi cố định \(m\) khác gì với cận \(O(n)\) đồng đều theo \(m\)?
2. Vì sao thuật toán duyệt ma trận \(r\times c\) có thời gian \(\Theta(rc)\)?
3. Trên miền \(1\leq m\leq n\), vì sao \(n+m=\Theta(n)\)?
4. Với \(T(n,m)=\sum_{i=1}^{n}\min(i,m)\), vì sao cần chia trường hợp \(n\leq m\) và \(n\geq m\)?
5. Khi nào có thể thay \(nm\) bằng \(n^2\) trong một cận tiệm cận?
6. Hằng số ẩn trong ký hiệu \(O\) được phép phụ thuộc vào những đại lượng nào?
7. Vì sao một cận trung bình nhiều biến cần nêu phân phối đầu vào?
8. Nếu hai tham số cùng tăng nhưng không có quan hệ tỷ lệ cố định, vì sao không nên tự ý thay một tham số bằng tham số còn lại?

Một cận nhiều biến chỉ có ý nghĩa khi người đọc biết miền đầu vào, chế độ tăng trưởng và phạm vi áp dụng của hằng số ẩn. Khi giữ các tham số riêng, chứng minh cận bằng một hằng số chung và chỉ rút gọn theo những quan hệ đã nêu, ta có thể mô tả chính xác chi phí thuật toán trên nhiều dạng đầu vào.

