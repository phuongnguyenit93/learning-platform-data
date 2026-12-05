# Nghiệm đặc trưng lặp và dạng nghiệm tương ứng

Nhiều dãy số trong khoa học máy tính được mô tả bằng truy hồi: giá trị ở bước hiện tại phụ thuộc vào một số giá trị trước đó. Khi quan hệ truy hồi là tuyến tính, thuần nhất và có hệ số hằng, ta có thể tìm nghiệm bằng phương trình đặc trưng. Một trường hợp cần chú ý là **nghiệm đặc trưng lặp**: nếu một nghiệm xuất hiện nhiều lần trong đa thức đặc trưng, dạng nghiệm của dãy phải có thêm các thừa số là lũy thừa của chỉ số \(n\).

Quy tắc này giải thích vì sao nghiệm kép \(r\) tạo ra hai thành phần \(r^n\) và \(nr^n\), còn nghiệm bội ba tạo ra \(r^n,nr^n,n^2r^n\). Đây là kỹ thuật quan trọng để giải truy hồi và phân tích tốc độ tăng trưởng của thuật toán.

## 1. Truy hồi tuyến tính thuần nhất hệ số hằng

Xét truy hồi bậc \(k\):

\[
a_n+c_1a_{n-1}+c_2a_{n-2}
+\cdots+c_ka_{n-k}=0,\qquad n\ge k.
\]

Trong đó \(c_1,\ldots,c_k\) là các hằng số không phụ thuộc vào \(n\). Ta giả sử \(c_k\ne0\), để truy hồi thực sự có bậc \(k\) và đa thức đặc trưng không có nghiệm 0.

Truy hồi được gọi là:

- **Tuyến tính** vì các số hạng \(a_n,a_{n-1},\ldots\) chỉ xuất hiện ở lũy thừa một và không nhân với nhau.
- **Thuần nhất** vì vế phải bằng 0.
- **Hệ số hằng** vì các hệ số \(c_i\) không thay đổi theo chỉ số \(n\).

Để xác định duy nhất một dãy nghiệm, thường cần \(k\) điều kiện đầu như \(a_0,a_1,\ldots,a_{k-1}\).

## 2. Phương trình đặc trưng

Ta thử tìm nghiệm có dạng lũy thừa:

\[
a_n=r^n.
\]

Thay vào truy hồi:

\[
r^n+c_1r^{n-1}+\cdots+c_kr^{n-k}=0.
\]

Với \(r\ne0\), chia hai vế cho \(r^{n-k}\):

\[
r^k+c_1r^{k-1}+\cdots+c_k=0.
\]

Phương trình:

\[
\boxed{p(r)=r^k+c_1r^{k-1}+\cdots+c_k=0}
\]

được gọi là **phương trình đặc trưng**, còn \(p(r)\) là đa thức đặc trưng.

Mỗi nghiệm của phương trình đặc trưng cung cấp một thành phần cho nghiệm của truy hồi. Nếu tất cả \(k\) nghiệm phân biệt, nghiệm tổng quát là tổ hợp tuyến tính của các lũy thừa tương ứng. Nếu có nghiệm lặp, cần bổ sung các thành phần có nhân tử \(n,n^2,\ldots\).

## 3. Dạng nghiệm khi nghiệm đặc trưng bị lặp

Giả sử \(r\) là nghiệm của đa thức đặc trưng với **bội \(m\)**, nghĩa là:

\[
p(x)=(x-r)^m q(x),\qquad q(r)\ne0.
\]

Khi đó, \(m\) nghiệm độc lập tương ứng với \(r\) có dạng:

\[
r^n,\quad nr^n,\quad n^2r^n,\quad\ldots,\quad n^{m-1}r^n.
\]

Do đó, phần nghiệm tổng quát do nghiệm đặc trưng \(r\) tạo ra là:

\[
\boxed{
a_n^{(r)}
=(C_0+C_1n+C_2n^2+\cdots+C_{m-1}n^{m-1})r^n
}
\]

trong đó \(C_0,\ldots,C_{m-1}\) là các hằng số được xác định từ điều kiện đầu.

Các trường hợp thường gặp:

| Bội của nghiệm \(r\) | Các thành phần độc lập | Dạng kết hợp |
|---:|---|---|
| 1 | \(r^n\) | \(C_0r^n\) |
| 2 | \(r^n,nr^n\) | \((C_0+C_1n)r^n\) |
| 3 | \(r^n,nr^n,n^2r^n\) | \((C_0+C_1n+C_2n^2)r^n\) |
| 4 | \(r^n,nr^n,n^2r^n,n^3r^n\) | \((C_0+C_1n+C_2n^2+C_3n^3)r^n\) |

Quy tắc cốt lõi là: nghiệm bội \(m\) tạo ra một đa thức theo \(n\) có bậc tối đa \(m-1\), nhân với \(r^n\).

### 3.1. Dạng nghiệm tổng quát cho mọi nghiệm đặc trưng

Giả sử đa thức đặc trưng có các nghiệm phân biệt \(r_1,\ldots,r_s\), với bội tương ứng \(m_1,\ldots,m_s\). Khi đó:

\[
m_1+m_2+\cdots+m_s=k.
\]

Dạng nghiệm tổng quát là:

\[
\boxed{
a_n=\sum_{i=1}^{s}
\left(\sum_{j=0}^{m_i-1}C_{i,j}n^j\right)r_i^n
}
\]

Mỗi nghiệm đặc trưng đóng góp đúng số thành phần bằng bội của nó. Tổng số hằng số độc lập là \(k\), phù hợp với số điều kiện đầu cần để xác định nghiệm của truy hồi bậc \(k\).

## 4. Vì sao nghiệm lặp tạo ra nhân tử \(n\)?

Ta có thể hiểu quy tắc bằng toán tử dịch \(E\), được định nghĩa:

\[
(Ea)_n=a_{n+1}.
\]

Với một dãy có dạng:

\[
a_n=r^nP(n),
\]

trong đó \(P(n)\) là đa thức, ta tính:

\[
\begin{aligned}
((E-r)a)_n
&=a_{n+1}-ra_n\\
&=r^{n+1}P(n+1)-r^{n+1}P(n)\\
&=r^{n+1}(P(n+1)-P(n)).
\end{aligned}
\]

Hiệu \(P(n+1)-P(n)\) có bậc thấp hơn \(P(n)\) một đơn vị nếu \(P\) là đa thức không hằng. Vì vậy, mỗi lần áp dụng \(E-r\) sẽ giảm bậc của đa thức đi một.

Nếu \(P(n)\) có bậc nhỏ hơn \(m\), sau \(m\) lần áp dụng \(E-r\), kết quả bằng 0:

\[
(E-r)^m(r^nP(n))=0.
\]

Điều này giải thích vì sao khi nhân tử \((x-r)^m\) xuất hiện trong đa thức đặc trưng, các dãy \(r^nP(n)\) với \(\deg P<m\) là nghiệm của phần toán tử tương ứng.

Đa thức đặc trưng bậc \(k\) có tổng số nghiệm tính cả bội bằng \(k\) trên trường phức. Các thành phần tạo bởi mọi nghiệm và bội của chúng cho đủ \(k\) nghiệm độc lập của truy hồi bậc \(k\). Vì vậy, chúng tạo thành nghiệm tổng quát.

## 5. Ví dụ nghiệm kép

Xét truy hồi:

\[
a_n-2a_{n-1}+a_{n-2}=0,\qquad n\ge2.
\]

### Bước 1: Lập phương trình đặc trưng

Thay \(a_n=r^n\):

\[
r^2-2r+1=0.
\]

Phân tích:

\[
(r-1)^2=0.
\]

Nghiệm \(r=1\) có bội 2.

### Bước 2: Viết dạng nghiệm

Vì nghiệm có bội 2, dạng nghiệm tổng quát là:

\[
\boxed{a_n=C_0+C_1n}.
\]

Nếu chỉ viết \(a_n=C_0\cdot1^n\), ta sẽ thiếu một nghiệm độc lập và không thể thỏa mãn hai điều kiện đầu tùy ý.

### Bước 3: Dùng điều kiện đầu

Cho \(a_0=3\), \(a_1=5\). Từ dạng nghiệm:

\[
a_0=C_0=3,
\]

\[
a_1=C_0+C_1=5.
\]

Suy ra \(C_1=2\). Do đó:

\[
\boxed{a_n=3+2n}.
\]

### Bước 4: Kiểm tra

Ta có:

\[
a_n-2a_{n-1}+a_{n-2}
=(3+2n)-2(3+2(n-1))+(3+2(n-2))=0.
\]

Vậy dãy tìm được thỏa mãn truy hồi và điều kiện đầu.

## 6. Ví dụ nghiệm kép khác 1

Xét:

\[
a_n-4a_{n-1}+4a_{n-2}=0,\qquad n\ge2.
\]

Phương trình đặc trưng:

\[
r^2-4r+4=(r-2)^2=0.
\]

Nghiệm \(r=2\) có bội 2, nên:

\[
a_n=(C_0+C_1n)2^n.
\]

Cho \(a_0=1\), \(a_1=4\):

\[
a_0=C_0=1,
\]

\[
a_1=2(C_0+C_1)=4
\Rightarrow C_1=1.
\]

Vậy:

\[
\boxed{a_n=(1+n)2^n}.
\]

Kiểm tra vài số hạng:

| \(n\) | \(a_n\) |
|---:|---:|
| 0 | 1 |
| 1 | 4 |
| 2 | 12 |
| 3 | 32 |
| 4 | 80 |

Nhân tử \(n\) xuất hiện bên cạnh \(2^n\). Về tốc độ tăng trưởng, dãy này có quy mô \(\Theta(n2^n)\), lớn hơn \(2^n\) một hệ số tuyến tính.

## 7. Ví dụ nghiệm bội ba

Xét truy hồi:

\[
a_n-3a_{n-1}+3a_{n-2}-a_{n-3}=0,\qquad n\ge3.
\]

Phương trình đặc trưng:

\[
r^3-3r^2+3r-1=(r-1)^3=0.
\]

Nghiệm \(r=1\) có bội 3. Vì vậy dạng nghiệm tổng quát là:

\[
\boxed{a_n=C_0+C_1n+C_2n^2}.
\]

Cho các điều kiện đầu:

\[
a_0=1,\qquad a_1=2,\qquad a_2=5.
\]

Thay vào:

\[
C_0=1,
\]

\[
C_0+C_1+C_2=2,
\]

\[
C_0+2C_1+4C_2=5.
\]

Giải hệ được:

\[
C_0=1,\qquad C_1=0,\qquad C_2=1.
\]

Do đó:

\[
\boxed{a_n=1+n^2}.
\]

Ta thấy nghiệm bội ba tạo ra đa thức bậc hai theo \(n\), đúng với quy tắc bậc \(m-1\).

## 8. Nhiều nghiệm, trong đó có một nghiệm lặp

Không phải mọi nghiệm đặc trưng đều phải lặp. Xét đa thức đặc trưng:

\[
p(r)=(r-1)^2(r+2).
\]

Nghiệm \(r=1\) có bội 2, còn \(r=-2\) có bội 1. Dạng nghiệm tổng quát là:

\[
\boxed{a_n=(C_0+C_1n)1^n+C_2(-2)^n}
\]

hay:

\[
a_n=C_0+C_1n+C_2(-2)^n.
\]

Mỗi nghiệm đóng góp số thành phần bằng bội của nó. Tổng số hằng số độc lập là \(2+1=3\), bằng bậc của đa thức đặc trưng.

## 9. Nghiệm phức lặp

Nếu truy hồi có hệ số thực, đa thức đặc trưng có thể có nghiệm phức. Các nghiệm phức không thực luôn xuất hiện thành cặp liên hợp:

\[
r=\rho(\cos\theta+i\sin\theta),\qquad
\overline r=\rho(\cos\theta-i\sin\theta).
\]

Với nghiệm phức đơn, hai thành phần phức \(r^n,\overline r^{\,n}\) có thể kết hợp thành hai nghiệm thực:

\[
\rho^n\cos(n\theta),\qquad
\rho^n\sin(n\theta).
\]

Nếu cặp nghiệm liên hợp có cùng bội \(m\), dạng nghiệm thực tương ứng là:

\[
\rho^n n^j\cos(n\theta),\qquad
\rho^n n^j\sin(n\theta),
\]

với:

\[
j=0,1,\ldots,m-1.
\]

Như vậy, với nghiệm phức lặp, ta vẫn nhân các thành phần lượng giác với các lũy thừa của \(n\) đến bậc \(m-1\).

Ví dụ, nếu các nghiệm \(i\) và \(-i\) đều có bội 2, các thành phần thực có thể viết:

\[
\cos\left(\frac{\pi n}{2}\right),\quad
\sin\left(\frac{\pi n}{2}\right),\quad
n\cos\left(\frac{\pi n}{2}\right),\quad
n\sin\left(\frac{\pi n}{2}\right).
\]

## 10. Xác định hằng số từ điều kiện đầu

Sau khi viết dạng nghiệm tổng quát, ta cần dùng các điều kiện đầu để xác định các hằng số chưa biết.

Với truy hồi bậc \(k\), nếu đa thức đặc trưng có tổng bội \(k\), dạng nghiệm tổng quát có \(k\) hằng số độc lập. Ta thường cần \(k\) điều kiện đầu để tìm chúng.

Quy trình:

1. Tìm đa thức đặc trưng.
2. Phân tích đa thức thành các nhân tử và xác định từng nghiệm cùng bội.
3. Viết đủ thành phần nghiệm ứng với từng nghiệm, kể cả các nhân tử \(n^j\).
4. Cộng các thành phần để tạo nghiệm tổng quát.
5. Thay \(n=0,1,\ldots,k-1\) hoặc các chỉ số đầu đã cho để lập hệ phương trình.
6. Giải hệ tìm các hằng số.
7. Thay nghiệm vào truy hồi để kiểm tra.

Không được bỏ bớt thành phần ứng với nghiệm lặp. Nếu thiếu một hằng số, nghiệm có thể không thỏa được toàn bộ điều kiện đầu.

## 11. Ảnh hưởng của nghiệm lặp đến tốc độ tăng trưởng

Nghiệm lặp bổ sung một thừa số đa thức theo \(n\). Với nghiệm thực \(r>0\) có bội \(m\), thành phần có bậc cao nhất có dạng:

\[
n^{m-1}r^n.
\]

Ví dụ:

| Nghiệm đặc trưng | Bội | Thành phần tăng trưởng |
|---|---:|---|
| \(r=1\) | 1 | \(1\) |
| \(r=1\) | 2 | \(n\) |
| \(r=1\) | 3 | \(n^2\) |
| \(r=2\) | 1 | \(2^n\) |
| \(r=2\) | 2 | \(n2^n\) |
| \(r=2\) | 3 | \(n^2 2^n\) |

Nếu có nhiều nghiệm khác nhau, nghiệm có mô-đun lớn nhất thường quyết định tốc độ tăng trưởng chính, trừ khi hệ số tương ứng bị triệt tiêu bởi điều kiện đầu. Khi nhiều nghiệm cùng có mô-đun lớn nhất, có thể xuất hiện dao động do dấu âm hoặc phần lượng giác của nghiệm phức.

Với nghiệm bội, nhân tử đa thức không làm thay đổi cơ số mũ nhưng làm thay đổi hệ số đa thức. Chẳng hạn:

\[
n2^n
\]

tăng nhanh hơn \(2^n\), nhưng vẫn chậm hơn \(3^n\) khi \(n\) đủ lớn.

## 12. Truy hồi không thuần nhất và hiện tượng cộng hưởng

Chủ đề chính ở đây là truy hồi thuần nhất. Với truy hồi không thuần nhất:

\[
a_n+c_1a_{n-1}+\cdots+c_ka_{n-k}=g(n),
\]

nghiệm tổng quát thường gồm:

\[
a_n=a_n^{(h)}+a_n^{(p)},
\]

trong đó \(a_n^{(h)}\) là nghiệm tổng quát của truy hồi thuần nhất tương ứng, còn \(a_n^{(p)}\) là một nghiệm riêng của phương trình không thuần nhất.

Khi dạng dự đoán của nghiệm riêng trùng với một thành phần nghiệm thuần nhất, ta gặp hiện tượng **cộng hưởng**. Khi đó phải nhân dạng dự đoán với \(n^s\), trong đó \(s\) là bội của nghiệm đặc trưng liên quan, để tạo ra một nghiệm riêng độc lập.

Ví dụ, nếu vế phải là \(2^n\) và \(r=2\) là nghiệm đặc trưng bội 2, một dạng dự đoán nghiệm riêng cần bắt đầu với \(n^2K2^n\), thay vì chỉ \(K2^n\). Đây là quy tắc điều chỉnh khi giải truy hồi không thuần nhất; cần thay vào phương trình để tìm hằng số \(K\).

## 13. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Nghiệm kép \(r\) chỉ viết \(Cr^n\) | Thiếu một nghiệm độc lập | Dùng \((C_0+C_1n)r^n\) |
| Nghiệm bội ba chỉ viết hai thành phần | Thiếu thành phần \(n^2r^n\) | Với bội \(m\), dùng đủ \(n^jr^n\) từ \(j=0\) đến \(m-1\) |
| Nhầm bội nghiệm với số nghiệm phân biệt | Tổng số nghiệm tính cả bội mới bằng bậc đa thức | Phân tích nhân tử và ghi rõ bội từng nghiệm |
| Quên điều kiện đầu | Chưa xác định các hằng số trong nghiệm tổng quát | Lập hệ từ đủ \(k\) điều kiện đầu |
| Chỉ thử vài số hạng để xác nhận nghiệm | Kiểm tra hữu hạn không thay thế lập luận tổng quát | Thay dạng nghiệm vào truy hồi hoặc dùng toán tử đặc trưng |
| Bỏ qua nghiệm phức | Có thể làm mất các thành phần dao động | Ghép cặp liên hợp thành sin và cos |
| Dùng dạng nghiệm thuần nhất cho truy hồi có vế phải | Chưa tính nghiệm riêng | Tách nghiệm thuần nhất và nghiệm riêng |
| Quên nhân \(n^s\) khi có cộng hưởng | Dạng dự đoán trùng nghiệm thuần nhất, không tạo nghiệm riêng | Nhân với lũy thừa \(n\) theo bội nghiệm tương ứng |

## 14. Bài tập tự kiểm tra

**Câu 1.** Viết dạng nghiệm tương ứng khi \(r=3\) là nghiệm đặc trưng bội 2.

**Câu 2.** Giải truy hồi:

\[
a_n-2a_{n-1}+a_{n-2}=0,
\quad a_0=2,\ a_1=7.
\]

**Câu 3.** Giải truy hồi:

\[
a_n-4a_{n-1}+4a_{n-2}=0,
\quad a_0=2,\ a_1=8.
\]

**Câu 4.** Nếu đa thức đặc trưng là \((r-1)^3(r+2)^2\), dạng nghiệm tổng quát có bao nhiêu hằng số và có dạng nào?

**Câu 5.** Với nghiệm đặc trưng phức \(r=\rho e^{i\theta}\) có bội 2 và cặp liên hợp của nó, hãy viết các thành phần nghiệm thực.

**Câu 6.** Vì sao nghiệm bội \(m\) tạo ra nhân tử đa thức có bậc tối đa \(m-1\)?

**Câu 7.** Một truy hồi không thuần nhất có vế phải \(2^n\), trong khi \(r=2\) là nghiệm đặc trưng bội 2. Vì sao dạng dự đoán nghiệm riêng cần nhân với \(n^2\)?

### Gợi ý đáp án

1. \(a_n=(C_0+C_1n)3^n\).
2. Đa thức đặc trưng \((r-1)^2\), nên \(a_n=C_0+C_1n\). Từ điều kiện đầu \(C_0=2\), \(C_1=5\), do đó \(a_n=2+5n\).
3. Đa thức đặc trưng \((r-2)^2\), nên \(a_n=(C_0+C_1n)2^n\). Từ \(a_0=2\) có \(C_0=2\); từ \(a_1=8\), \(2(2+C_1)=8\), nên \(C_1=2\). Do đó \(a_n=2(1+n)2^n\).
4. Có \(3+2=5\) hằng số. Dạng nghiệm là \((C_0+C_1n+C_2n^2)1^n+(D_0+D_1n)(-2)^n\).
5. \(\rho^n\cos(n\theta)\), \(\rho^n\sin(n\theta)\), \(n\rho^n\cos(n\theta)\), \(n\rho^n\sin(n\theta)\).
6. Mỗi lần áp dụng toán tử \(E-r\) tương ứng với lấy hiệu tiến của đa thức và làm giảm bậc đi một; sau \(m\) lần, đa thức bậc nhỏ hơn \(m\) bị triệt tiêu.
7. Vì \(2^n\) đã thuộc nghiệm thuần nhất do \(r=2\) là nghiệm bội 2. Nhân với \(n^2\) tạo dạng độc lập với hai thành phần thuần nhất \(2^n\) và \(n2^n\).

## Kết luận

Với truy hồi tuyến tính thuần nhất hệ số hằng, nghiệm được xây dựng từ các nghiệm của đa thức đặc trưng. Nếu một nghiệm \(r\) có bội \(m\), các thành phần tương ứng là \(r^n,nr^n,\ldots,n^{m-1}r^n\), tức một đa thức bậc tối đa \(m-1\) nhân với \(r^n\). Sau khi ghép các thành phần từ mọi nghiệm, dùng điều kiện đầu để xác định hằng số. Quy tắc nghiệm lặp giúp giải truy hồi chính xác và hiểu tác động của nhân tử đa thức lên tốc độ tăng trưởng thuật toán.
