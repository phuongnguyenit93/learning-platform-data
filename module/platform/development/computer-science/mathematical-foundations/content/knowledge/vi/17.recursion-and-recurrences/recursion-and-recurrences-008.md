# Truy hồi tuyến tính không thuần nhất

## 1. Khi mỗi bước có thêm một lượng đóng góp độc lập

Xét một đại lượng tăng theo quy luật:

\[
a_n=2a_{n-1}+3\quad(n\ge1),\qquad a_0=1.
\]

Mỗi bước vừa nhân đôi giá trị trước, vừa cộng thêm \(3\). Dãy bắt đầu là:

\[
1,5,13,29,61,\ldots
\]

Nếu chỉ giải phần \(a_n=2a_{n-1}\), ta sẽ bỏ mất phần đóng góp tích lũy của các số \(3\) được thêm vào qua từng bước. Đó là vấn đề mà truy hồi **không thuần nhất** đặt ra.

Họ truy hồi này xuất hiện trong các mô hình tăng trưởng có nguồn bổ sung, bài toán đếm có các lựa chọn mới ở mỗi bước và phân tích thuật toán có công việc được thực hiện ngoài các lời gọi đệ quy. Phương pháp trung tâm là tách nghiệm thành **nghiệm của phần thuần nhất** và **một nghiệm riêng của toàn bộ quan hệ**.

## 2. Nhận diện dạng không thuần nhất

### 2.1. Dạng tổng quát

Trong bài này, ta tập trung vào truy hồi tuyến tính với hệ số hằng:

\[
\boxed{
a_n=c_1a_{n-1}+\cdots+c_ra_{n-r}+g(n)
\quad(n\ge r),
}
\]

trong đó:

- \(r\ge1\) là số nguyên cố định.
- Các \(c_j\) là hằng số, và \(c_r\ne0\) để truy hồi thực sự có bậc \(r\).
- \(g(n)\) là một hàm đã biết, không phụ thuộc các giá trị chưa biết của dãy.
- Các điều kiện đầu \(a_0,\ldots,a_{r-1}\) được cho.

Nếu \(g(n)\) bằng \(0\) trên toàn miền áp dụng, ta có truy hồi thuần nhất. Nếu không, đây là truy hồi không thuần nhất. Hàm \(g\) thường được gọi là **hạng không thuần nhất** hoặc **hạng bổ sung**.

Khái niệm tuyến tính không thuần nhất còn áp dụng khi các hệ số phụ thuộc \(n\), nhưng phương pháp đa thức đặc trưng và các mẫu nghiệm riêng trong bài được trình bày cho trường hợp hệ số hằng.

### 2.2. Những ví dụ và trường hợp ngoài phạm vi

| Quan hệ | Nhận xét |
|---|---|
| \(a_n=2a_{n-1}+3\) | Tuyến tính không thuần nhất, \(g(n)=3\) |
| \(a_n=a_{n-1}+n\) | Tuyến tính không thuần nhất, \(g(n)=n\) |
| \(a_n=3a_{n-1}-2a_{n-2}+2^n\) | Bậc hai, hạng bổ sung dạng mũ |
| \(a_n=(n+1)a_{n-1}+1\) | Tuyến tính không thuần nhất nhưng hệ số không hằng |
| \(a_n=(a_{n-1})^2+1\) | Không tuyến tính |
| \(T(n)=2T(n/2)+n\) | Không thuộc dạng chỉ số dịch cố định đang giải ở đây |

Ở dòng cuối, quan hệ vẫn có ý nghĩa trong phân tích đệ quy nếu miền đối số và điều kiện đầu được nêu rõ. Tuy nhiên, không được thay \(T(n/2)\) bằng một hạng cách \(n\) một số bước cố định rồi lập đa thức đặc trưng như đối với \(a_{n-1}\).

## 3. Nguyên lý: nghiệm thuần nhất cộng nghiệm riêng

### 3.1. Phần thuần nhất liên kết

Từ truy hồi đã cho, bỏ hạng \(g(n)\) để được:

\[
h_n=c_1h_{n-1}+\cdots+c_rh_{n-r}.
\]

Đây là **truy hồi thuần nhất liên kết**. Ta tìm nghiệm tổng quát của nó bằng phương trình đặc trưng:

\[
P(\lambda)=\lambda^r-c_1\lambda^{r-1}-\cdots-c_r=0.
\]

Ví dụ, với \(a_n=2a_{n-1}+3\), phần thuần nhất có nghiệm \(h_n=C2^n\).

### 3.2. Nghiệm riêng là gì?

Một dãy \((p_n)\) được gọi là nghiệm riêng nếu nó thỏa **toàn bộ** quan hệ không thuần nhất:

\[
p_n=c_1p_{n-1}+\cdots+c_rp_{n-r}+g(n).
\]

Nghiệm riêng chưa cần thỏa các điều kiện đầu của bài toán. Nó chỉ cần thỏa quy luật truy hồi trên miền áp dụng. Các hệ số tự do trong phần thuần nhất sẽ được dùng để khớp điều kiện đầu sau đó.

Với \(a_n=2a_{n-1}+3\), dãy hằng \(p_n=-3\) là một nghiệm riêng vì:

\[
-3=2(-3)+3.
\]

Nó không cần có \(p_0=1\), dù bài toán ban đầu có \(a_0=1\).

### 3.3. Vì sao tổng hai phần là nghiệm?

Nếu \(h\) thỏa phần thuần nhất và \(p\) là nghiệm riêng, thì:

\[
\begin{aligned}
h_n+p_n
&=\sum_{j=1}^{r}c_jh_{n-j}
+\sum_{j=1}^{r}c_jp_{n-j}+g(n)\\
&=\sum_{j=1}^{r}c_j(h_{n-j}+p_{n-j})+g(n).
\end{aligned}
\]

Do đó \(a_n=h_n+p_n\) thỏa truy hồi không thuần nhất.

Ngược lại, nếu \(a\) là một nghiệm bất kỳ và \(p\) là một nghiệm riêng đã biết, thì lấy hiệu hai quan hệ sẽ có:

\[
a_n-p_n=\sum_{j=1}^{r}c_j(a_{n-j}-p_{n-j}).
\]

Vì thế \(a-p\) là nghiệm của phần thuần nhất. Ta thu được nguyên lý đầy đủ:

\[
\boxed{\text{Nghiệm tổng quát}=
\text{nghiệm thuần nhất tổng quát}+\text{một nghiệm riêng}.}
\]

### 3.4. Nghiệm riêng không duy nhất

Nếu \(p\) là nghiệm riêng và \(h\) là một nghiệm thuần nhất, thì \(p+h\) cũng là nghiệm riêng. Do đó, hai người có thể tìm hai nghiệm riêng khác nhau nhưng vẫn thu được cùng họ nghiệm tổng quát sau khi kết hợp phần thuần nhất.

Điều kiện đầu, cùng quy luật tường minh hợp lệ, mới chọn ra một dãy duy nhất trong họ đó.

## 4. Ví dụ đầu tiên: hạng bổ sung là hằng số

Giải:

\[
a_n=2a_{n-1}+3\quad(n\ge1),\qquad a_0=1.
\]

**Phần thuần nhất:** \(h_n=C2^n\).

**Tìm nghiệm riêng:** vì hạng bổ sung là hằng số, thử \(p_n=K\). Thay vào:

\[
K=2K+3\quad\Longrightarrow\quad K=-3.
\]

**Kết hợp:**

\[
a_n=C2^n-3.
\]

**Dùng điều kiện đầu:** \(1=C-3\), nên \(C=4\).

Vậy:

\[
\boxed{a_n=4\cdot2^n-3.}
\]

Kiểm tra tại \(n=0\) cho \(1\). Với \(n\ge1\):

\[
2(4\cdot2^{n-1}-3)+3=4\cdot2^n-3.
\]

Trong ví dụ này, thêm \(3\) ở mỗi bước không chỉ tạo một hạng tuyến tính \(3n\), vì các phần được thêm ở những bước trước còn tiếp tục bị nhân đôi ở các bước sau.

## 5. Phương pháp hệ số bất định và hiện tượng cộng hưởng

### 5.1. Ý tưởng của phương pháp

Nếu \(g(n)\) có dạng đơn giản, ta đoán một **dạng biểu thức** cho \(p_n\), chứa một số hệ số chưa biết. Sau đó, thay vào quan hệ và giải các phương trình để xác định những hệ số đó.

Ta không đoán tùy ý từng số hạng. Dạng thử được chọn theo cấu trúc của \(g(n)\) và sự trùng lặp với phần thuần nhất.

Ví dụ:

- \(g(n)\) là hằng số: thường thử một hằng số.
- \(g(n)\) là đa thức bậc \(d\): thường thử một đa thức đủ các hạng từ bậc \(0\) đến bậc \(d\).
- \(g(n)=\alpha^n\): thường thử \(K\alpha^n\).
- \(g(n)=Q_d(n)\alpha^n\): thường thử một đa thức bậc tối đa \(d\) nhân \(\alpha^n\).

Từ “thường” ở đây cần được bổ sung bằng quy tắc cộng hưởng dưới đây.

### 5.2. Vì sao dạng thử có thể thất bại?

Xét:

\[
a_n=2a_{n-1}+2^n.
\]

Nếu thử \(p_n=K2^n\), thay vào sẽ được:

\[
K2^n=2K2^{n-1}+2^n=K2^n+2^n,
\]

tức \(0=2^n\), vô lý. Nguyên nhân là \(K2^n\) đã thuộc họ nghiệm thuần nhất; khi đưa sang cùng một phía, nó bị triệt tiêu và không thể tạo hạng bổ sung.

Sự trùng giữa cơ số của hạng bổ sung với nghiệm đặc trưng thường được gọi là **cộng hưởng**.

### 5.3. Quy tắc chọn dạng thử có xét bội số

Giả sử:

\[
g(n)=Q_d(n)\alpha^n,
\qquad \alpha\ne0,
\]

với \(Q_d\) là đa thức bậc \(d\). Gọi \(s\) là bội số của \(\alpha\) trong đa thức đặc trưng \(P\); nếu \(\alpha\) không phải nghiệm, đặt \(s=0\).

Dạng thử phù hợp là:

\[
\boxed{
p_n=n^s\alpha^n(A_dn^d+A_{d-1}n^{d-1}+\cdots+A_0).
}
\]

Hệ số \(n^s\) giúp dạng thử vượt ra khỏi phần đã nằm trong nghiệm thuần nhất.

Một đa thức \(g(n)=Q_d(n)\) được xem là \(Q_d(n)1^n\), nên cần xét bội số của nghiệm \(1\). Với hạng bổ sung hằng số khác \(0\), ta có \(d=0\), \(\alpha=1\).

Phải giữ đủ các hệ số \(A_d,\ldots,A_0\), ngay cả khi \(g(n)\) chỉ có một hạng. Sau khi thay vào, một số hệ số có thể bằng \(0\); không nên loại chúng trước khi có lập luận.

### 5.4. Bảng mẫu

Trong bảng, \(s\) luôn là bội số của cơ số được ghi trong \(P\), bằng \(0\) nếu cơ số đó không phải nghiệm.

| Hạng bổ sung \(g(n)\) | Cơ số cần xét | Dạng thử cho \(p_n\) |
|---|---:|---|
| \(7\) | \(1\) | \(n^sA\) |
| \(2n+1\) | \(1\) | \(n^s(An+B)\) |
| \(n^2\) | \(1\) | \(n^s(An^2+Bn+C)\) |
| \(3^n\) | \(3\) | \(n^sA3^n\) |
| \((n+2)2^n\) | \(2\) | \(n^s(An+B)2^n\) |

Các ký hiệu \(A,B,C\) trong từng dòng là những hệ số chưa biết riêng của dòng đó. Phương pháp này không phải một mẫu hữu hạn áp dụng trực tiếp cho mọi hàm \(g\), chẳng hạn các hàm bất kỳ không có dạng đa thức nhân hàm mũ.

## 6. Ví dụ cộng hưởng với hàm mũ

Giải:

\[
a_n=2a_{n-1}+2^n\quad(n\ge1),\qquad a_0=1.
\]

Phần thuần nhất có nghiệm \(h_n=C2^n\). Đa thức đặc trưng \(\lambda-2\) có nghiệm \(2\) bội \(1\), nên thử:

\[
p_n=Kn2^n.
\]

Thay vào quan hệ dưới dạng hiệu:

\[
p_n-2p_{n-1}
=Kn2^n-2K(n-1)2^{n-1}
=K2^n.
\]

Muốn bằng \(2^n\), chọn \(K=1\). Vậy:

\[
a_n=C2^n+n2^n.
\]

Từ \(a_0=1\), có \(C=1\). Nghiệm là:

\[
\boxed{a_n=(n+1)2^n.}
\]

Hạng bổ sung có cùng cơ số với phần thuần nhất đã tạo thêm một thừa số \(n\). Vì vậy, nghiệm không thuộc \(\Theta(2^n)\), mà thuộc \(\Theta(n2^n)\).

## 7. Ví dụ hạng bổ sung đa thức

Giải:

\[
a_n=a_{n-1}+n\quad(n\ge1),\qquad a_0=0.
\]

Phần thuần nhất là \(h_n=h_{n-1}\), có nghiệm \(h_n=C\). Đa thức đặc trưng là \(\lambda-1\), nên \(1\) là nghiệm bội \(1\).

Vì \(g(n)=n\) là đa thức bậc \(1\), dạng thử là:

\[
p_n=n(An+B)=An^2+Bn.
\]

Tính hiệu:

\[
\begin{aligned}
p_n-p_{n-1}
&=An^2+Bn-A(n-1)^2-B(n-1)\\
&=2An+(B-A).
\end{aligned}
\]

Đồng nhất hệ số với \(n\):

\[
2A=1,\qquad B-A=0.
\]

Suy ra \(A=B=1/2\). Do đó:

\[
a_n=C+\frac{n(n+1)}2.
\]

Điều kiện \(a_0=0\) cho \(C=0\), nên:

\[
\boxed{a_n=\frac{n(n+1)}2.}
\]

Nếu thử ngay một đa thức bậc \(1\) là \(An+B\), hiệu hai số hạng liên tiếp chỉ là hằng số \(A\), không thể bằng \(n\). Thừa số cộng hưởng \(n\) là phần bắt buộc để có đúng bậc tăng trưởng.

## 8. Ví dụ bậc hai có cộng hưởng

Giải:

\[
a_n=3a_{n-1}-2a_{n-2}+2^n\quad(n\ge2),
\qquad a_0=0,\ a_1=1.
\]

### 8.1. Giải phần thuần nhất

Đa thức đặc trưng:

\[
\lambda^2-3\lambda+2=(\lambda-1)(\lambda-2).
\]

Vậy:

\[
h_n=A+B2^n.
\]

### 8.2. Tìm một nghiệm riêng

Cơ số \(2\) của hạng bổ sung là nghiệm đặc trưng bội \(1\). Thử:

\[
p_n=Kn2^n.
\]

Khi đó:

\[
\begin{aligned}
p_n-3p_{n-1}+2p_{n-2}
&=K2^{n-2}\bigl(4n-6(n-1)+2(n-2)\bigr)\\
&=K2^{n-1}.
\end{aligned}
\]

Cho bằng \(2^n\) sẽ có \(K=2\). Một nghiệm riêng là \(p_n=2n2^n\).

### 8.3. Dùng cả hai điều kiện đầu

Nghiệm tổng quát:

\[
a_n=A+B2^n+2n2^n.
\]

Điều kiện đầu cho:

\[
A+B=0,
\qquad A+2B+4=1.
\]

Suy ra \(A=3\), \(B=-3\). Kết quả:

\[
\boxed{a_n=3+(2n-3)2^n.}
\]

Kiểm tra \(a_0=0\), \(a_1=1\). Tại \(n=2\), quan hệ cho \(a_2=3\cdot1-2\cdot0+4=7\), cũng bằng giá trị từ công thức. Để xác minh cho mọi \(n\), ta dùng việc phần thuần nhất và nghiệm riêng đã được kiểm tra đại số; không chỉ dựa vào vài số hạng đầu.

## 9. Cộng hưởng với nghiệm lặp

Xét:

\[
a_n=2a_{n-1}-a_{n-2}+1\quad(n\ge2),
\qquad a_0=0,\ a_1=0.
\]

Đa thức đặc trưng là:

\[
\lambda^2-2\lambda+1=(\lambda-1)^2.
\]

Phần thuần nhất có nghiệm \(h_n=A+Bn\). Hạng bổ sung \(1=1^n\) có cơ số \(1\), là nghiệm bội \(2\), nên dạng thử là:

\[
p_n=Kn^2.
\]

Thay vào:

\[
p_n-2p_{n-1}+p_{n-2}
=K\bigl(n^2-2(n-1)^2+(n-2)^2\bigr)=2K.
\]

Chọn \(K=1/2\). Do đó:

\[
a_n=A+Bn+\frac12n^2.
\]

Điều kiện đầu cho \(A=0\), \(B=-1/2\), nên:

\[
\boxed{a_n=\frac{n(n-1)}2.}
\]

Ví dụ cho thấy khi nghiệm đặc trưng có bội số \(2\), chỉ nhân dạng thử với \(n\) vẫn chưa đủ: hạng tuyến tính đã thuộc phần thuần nhất. Phải nhân với \(n^2\).

## 10. Khi hạng bổ sung là tổng nhiều thành phần

Do tính tuyến tính, nếu:

\[
g(n)=g_1(n)+g_2(n),
\]

ta có thể tìm riêng:

\[
p_n^{(1)}-\sum_{j=1}^{r}c_jp_{n-j}^{(1)}=g_1(n),
\]

\[
p_n^{(2)}-\sum_{j=1}^{r}c_jp_{n-j}^{(2)}=g_2(n).
\]

Khi đó \(p_n=p_n^{(1)}+p_n^{(2)}\) là nghiệm riêng cho tổng hạng bổ sung.

Ví dụ, với:

\[
a_n=2a_{n-1}+n+3^n,
\]

đa thức đặc trưng là \(\lambda-2\). Các cơ số \(1\) và \(3\) đều không phải nghiệm của nó, nên có thể thử:

\[
p_n=An+B+C3^n.
\]

Ta chỉ thêm phần thuần nhất \(D2^n\) một lần sau khi đã tìm được nghiệm riêng cho toàn bộ \(n+3^n\). Không cần ghép nhiều bản sao của cùng các tham số thuần nhất.

Tương tự, khi gặp các hạng lượng giác, có thể dùng dạng thử kết hợp sin và cos hoặc biểu diễn mũ phức với quy tắc cộng hưởng tương ứng. Tuy nhiên, cần kiểm tra dạng hạng bổ sung và đa thức đặc trưng trước khi chọn mẫu; không phải mọi hàm bổ sung đều có một mẫu hệ số bất định đơn giản.

## 11. Một cách nhìn khác cho truy hồi bậc một: tổng tích lũy

Với:

\[
a_n=ca_{n-1}+g(n)\quad(n\ge1),
\qquad a_0\text{ đã cho},\quad c\ne0,
\]

chia cho \(c^n\):

\[
\frac{a_n}{c^n}-\frac{a_{n-1}}{c^{n-1}}
=\frac{g(n)}{c^n}.
\]

Cộng từ \(1\) đến \(n\), các hạng liên tiếp triệt tiêu, cho:

\[
\boxed{
a_n=c^na_0+\sum_{k=1}^{n}c^{n-k}g(k).
}
\]

Đây là biểu thức chính xác: đóng góp được thêm ở bước \(k\) tiếp tục được nhân với \(c\) trong \(n-k\) bước còn lại.

### 11.1. Hạng bổ sung hằng số

Nếu \(g(k)=b\) và \(c\ne1\), tổng hình học cho:

\[
a_n=c^na_0+b\frac{c^n-1}{c-1}.
\]

Với \(c=1\), công thức trở thành:

\[
a_n=a_0+bn.
\]

Đây chính là khác biệt giữa trường hợp không cộng hưởng và cộng hưởng ở cơ số \(1\) đối với hạng bổ sung hằng số.

### 11.2. Hạng bổ sung cùng cơ số

Nếu \(g(k)=c^k\), mỗi hạng trong tổng bằng \(c^n\), nên:

\[
a_n=c^na_0+nc^n.
\]

Với \(c=2\), \(a_0=1\), ta thu lại \((n+1)2^n\). Như vậy, thừa số \(n\) do cộng hưởng có thể được hiểu là số lượng đóng góp bằng nhau sau khi quy về cùng quy mô.

### 11.3. Khi tổng không rút gọn đẹp

Nếu \(g(n)\) không có dạng thuận tiện cho hệ số bất định, biểu thức tổng vẫn có ích để tính giá trị, chứng minh tính chất hoặc tìm cận tăng trưởng. Không có công thức sơ cấp ngắn gọn không đồng nghĩa bài toán truy hồi chưa được mô tả rõ.

## 12. Kiểm tra nghiệm và diễn giải tăng trưởng

### 12.1. Các nghĩa vụ kiểm tra

Một công thức cuối cùng cần thỏa:

1. Mọi điều kiện đầu.
2. Quan hệ không thuần nhất tại mọi chỉ số trong miền áp dụng.
3. Miền giá trị và các phép toán hợp lệ.

Với truy hồi tường minh sử dụng các chỉ số nhỏ hơn và dữ liệu đầu đã đủ, dãy được xác định duy nhất. Vì thế, một công thức đã thỏa hai nhóm điều kiện đầu và quan hệ chính là nghiệm cần tìm.

### 12.2. Không bỏ hạng bổ sung khi phân tích chi phí

Giả sử \(T(n)\) là chi phí của một thuật toán theo mô hình:

\[
T(n)=2T(n-1)+1.
\]

Phần \(+1\) có thể biểu diễn công việc ngoài hai bài toán con. Nó phải được giữ trong mô hình và nghiệm chính xác. Trong ví dụ này, nghiệm vẫn có lớp mũ như phần thuần nhất, nhưng các ví dụ cộng hưởng cho thấy không phải lúc nào hạng bổ sung cũng chỉ thay đổi một hệ số.

Quan hệ \(T(n)=T(n-1)+n\) có phần thuần nhất là hằng, còn nghiệm với điều kiện đầu phù hợp lại tăng bậc hai. Quan hệ \(T(n)=2T(n-1)+2^n\) tạo thêm thừa số \(n\) so với \(2^n\).

### 12.3. Phân tích công thức sau khi dùng điều kiện đầu

Phần thuần nhất và nghiệm riêng có thể chứa các thành phần cùng dạng hoặc có dấu khác nhau. Điều kiện đầu quyết định hệ số thực tế; có thể xảy ra triệt tiêu. Vì vậy, phải xét công thức cuối cùng trước khi khẳng định một lớp \(\Theta\).

Ngoài ra, số hạng của dãy toán học và thời gian tính nó là hai đại lượng khác nhau. Một công thức tăng nhanh không tự chứng minh thuật toán tính dãy phải dùng cùng số bước với độ lớn giá trị; khi tính số nguyên lớn, còn phải xét số bit và chi phí số học.

## 13. Những lỗi thường gặp

- **Lấy phần thuần nhất làm toàn bộ nghiệm:** bỏ \(g(n)\) làm thay đổi quan hệ cần giải.
- **Ép nghiệm riêng thỏa điều kiện đầu ngay:** nghiệm riêng chỉ cần thỏa quan hệ; điều kiện đầu được áp dụng sau khi thêm phần thuần nhất.
- **Thử dạng đã thuộc phần thuần nhất:** nếu cơ số hạng bổ sung là nghiệm đặc trưng, cần nhân thêm \(n\) theo đúng bội số.
- **Chỉ tăng bậc một lần trong mọi trường hợp:** cộng hưởng với nghiệm bội \(s\) cần nhân \(n^s\), không luôn chỉ là \(n\).
- **Bỏ các hệ số thấp của đa thức thử:** chúng có thể cần để khử các hạng phát sinh khi dịch chỉ số.
- **Coi nghiệm riêng là duy nhất:** các nghiệm riêng có thể khác nhau bởi một nghiệm thuần nhất.
- **Áp dụng đa thức đặc trưng cho hệ số phụ thuộc n:** phương pháp đang dùng cần hệ số hằng; trường hợp khác cần lập luận riêng.
- **Chỉ kiểm tra vài số hạng:** đây là cách phát hiện lỗi, không phải chứng minh công thức đúng với mọi chỉ số.

## 14. Bài tập tự kiểm tra có lời giải

### Bài 1: Tìm phần thuần nhất

Với \(a_n=4a_{n-1}-3a_{n-2}+n^2\), hãy viết phần thuần nhất liên kết và đa thức đặc trưng.

**Lời giải:** Phần thuần nhất là \(h_n=4h_{n-1}-3h_{n-2}\). Đa thức là \(\lambda^2-4\lambda+3=(\lambda-1)(\lambda-3)\).

### Bài 2: Chọn dạng thử có cộng hưởng

Với quan hệ ở bài 1, nên thử nghiệm riêng dạng nào?

**Lời giải:** Hạng bổ sung là đa thức bậc \(2\), tương ứng cơ số \(1\). Vì \(1\) là nghiệm đặc trưng bội \(1\), thử \(p_n=n(An^2+Bn+C)\).

### Bài 3: Giải trường hợp không cộng hưởng

Giải \(a_n=3a_{n-1}+2^n\), \(a_0=0\).

**Lời giải:** Phần thuần nhất là \(C3^n\). Thử \(p_n=K2^n\), khi đó \(p_n-3p_{n-1}=-K2^{n-1}\). Cho bằng \(2^n\), được \(K=-2\). Vậy \(a_n=C3^n-2\cdot2^n\). Điều kiện đầu cho \(C=2\), nên:

\[
a_n=2\cdot3^n-2^{n+1}.
\]

### Bài 4: Điều kiện đầu và nghiệm riêng

Trong bài toán \(a_n=2a_{n-1}+3\), \(a_0=1\), nghiệm riêng \(p_n=-3\) không có \(p_0=1\). Vì sao nó vẫn dùng được?

**Lời giải:** Nó thỏa toàn bộ quan hệ không thuần nhất. Phần thuần nhất \(C2^n\) được thêm để điều chỉnh điều kiện đầu; chọn \(C=4\) cho nghiệm đầy đủ.

### Bài 5: Nghiệm riêng có duy nhất không?

Nếu \(p\) và \(q\) cùng là nghiệm riêng của một truy hồi, hiệu \(p-q\) thỏa quan hệ nào?

**Lời giải:** Hiệu thỏa phần thuần nhất liên kết, vì các hạng \(g(n)\) triệt tiêu khi lấy hiệu. Do đó, nghiệm riêng không duy nhất nói chung.

### Bài 6: Chọn đúng bội số cộng hưởng

Nếu đa thức đặc trưng có nhân tử \((\lambda-2)^3\), còn \(g(n)=(n+1)2^n\), nên thử nghiệm riêng dạng nào?

**Lời giải:** Cơ số \(2\) có bội số \(3\), còn đa thức bổ sung có bậc \(1\), nên thử:

\[
p_n=n^3(An+B)2^n.
\]

### Bài 7: Dùng tổng tích lũy

Cho \(a_0=0\), \(a_n=a_{n-1}+n\). Biểu thức tổng cho nghiệm là gì?

**Lời giải:** Với \(c=1\), công thức cho \(a_n=\sum_{k=1}^{n}k=n(n+1)/2\), khớp nghiệm tìm bằng hệ số bất định.

## 15. Các điểm cần nắm chắc

Một truy hồi tuyến tính không thuần nhất gồm quy luật kết hợp các số hạng trước và một hạng bổ sung đã biết. Với hệ số hằng, ta giải phần thuần nhất bằng đa thức đặc trưng, tìm một nghiệm riêng rồi dùng điều kiện đầu để chọn nghiệm cuối cùng.

Khi hạng bổ sung có dạng đa thức nhân \(\alpha^n\), bội số của \(\alpha\) trong đa thức đặc trưng quyết định thừa số \(n^s\) cần thêm vào dạng thử. Việc kiểm tra cộng hưởng là bước thiết yếu để không bỏ mất những thừa số có thể làm thay đổi lớp tăng trưởng của nghiệm.