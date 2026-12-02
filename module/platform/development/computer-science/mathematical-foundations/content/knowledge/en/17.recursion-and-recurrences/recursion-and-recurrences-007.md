# Nghiệm đặc trưng lặp và dạng nghiệm tương ứng

Khi giải một truy hồi tuyến tính thuần nhất có hệ số hằng, ta thường thử nghiệm dạng \(a_n=r^n\). Các giá trị `r` thỏa mãn một phương trình đa thức gọi là nghiệm đặc trưng. Nếu các nghiệm phân biệt, mỗi nghiệm đóng góp một hàm mũ độc lập.

Nhưng nếu phương trình đặc trưng có nghiệm lặp, viết cùng một hàm mũ nhiều lần không tạo thêm nghiệm độc lập. Khi đó phải bổ sung những thừa số đa thức theo `n`: \(r^n,nr^n,n^2r^n,\ldots\). Bài học này giải thích nguồn gốc của các thừa số ấy, cách lập dạng nghiệm và cách dùng điều kiện đầu để xác định dãy cụ thể.

## 1. Phạm vi của phương pháp

Xét truy hồi bậc `d`:

\[
a_n=c_1a_{n-1}+c_2a_{n-2}+\cdots+c_da_{n-d},
\qquad n\ge d,
\]

trong đó các hệ số \(c_1,\ldots,c_d\) là hằng số và \(c_d\ne0\). Dãy có các giá trị đầu:

\[
a_0,a_1,\ldots,a_{d-1}.
\]

Đây là truy hồi:

- **Tuyến tính:** các số hạng của dãy chỉ xuất hiện ở bậc nhất, không nhân với nhau.
- **Thuần nhất:** không có một hạng độc lập như `n`, `1` hoặc \(2^n\) ở vế phải ngoài các số hạng của dãy.
- **Có hệ số hằng:** các hệ số không thay đổi theo chỉ số `n`.

Điều kiện \(c_d\ne0\) bảo đảm đa thức đặc trưng không có nghiệm `0`. Nhờ đó các biểu thức \(r^n\) và các phép chia theo \(r\) trong bài đều được dùng trên miền \(n\ge0\) mà không cần xử lý nghiệm `0` riêng.

Không nên áp dụng trực tiếp dạng nghiệm trong bài cho truy hồi phi tuyến hoặc có hệ số phụ thuộc `n`.

## 2. Từ truy hồi đến đa thức đặc trưng

Thử một nghiệm dạng:

\[
a_n=r^n,\qquad r\ne0.
\]

Thay vào truy hồi:

\[
r^n=c_1r^{n-1}+c_2r^{n-2}+\cdots+c_dr^{n-d}.
\]

Chia cho \(r^{n-d}\):

\[
r^d-c_1r^{d-1}-c_2r^{d-2}-\cdots-c_d=0.
\]

Đặt:

\[
p(r)=r^d-c_1r^{d-1}-\cdots-c_d.
\]

Đó là đa thức đặc trưng. Nếu \(p(r_0)=0\), dãy \(r_0^n\) là một nghiệm của truy hồi.

### Khi các nghiệm phân biệt

Nếu đa thức bậc `d` có `d` nghiệm phân biệt \(r_1,\ldots,r_d\), dạng nghiệm tổng quát là:

\[
a_n=C_1r_1^n+\cdots+C_dr_d^n.
\]

Các hằng số được xác định từ `d` điều kiện đầu.

Vấn đề xuất hiện khi một nghiệm, chẳng hạn \(r_1\), có bội lớn hơn `1`.

## 3. Tại sao không thể chỉ lặp lại cùng hàm mũ?

Xét:

\[
a_n=6a_{n-1}-9a_{n-2}\qquad(n\ge2).
\]

Đa thức đặc trưng:

\[
r^2-6r+9=(r-3)^2.
\]

Nghiệm `3` có bội `2`. Nếu viết:

\[
a_n=C_1 3^n+C_2 3^n,
\]

thì biểu thức chỉ bằng:

\[
a_n=(C_1+C_2)3^n.
\]

Ta thực chất chỉ có một hằng số tự do. Trong khi đó, truy hồi bậc hai cho phép chọn độc lập hai giá trị đầu \(a_0,a_1\).

Ví dụ, dãy dạng \(C3^n\) luôn có \(a_1=3a_0\), nên không biểu diễn được dữ liệu đầu \(a_0=2,a_1=9\).

Ta cần một nghiệm thứ hai độc lập với \(3^n\). Nghiệm đó là \(n3^n\).

## 4. Quy tắc cho nghiệm lặp

Nếu \(r\ne0\) là nghiệm của đa thức đặc trưng với bội `m`, thì phần nghiệm tương ứng có dạng:

\[
\boxed{
\left(C_0+C_1n+C_2n^2+\cdots+C_{m-1}n^{m-1}\right)r^n
}.
\]

Nói cách khác, nghiệm bội `m` đóng góp `m` hàm:

\[
r^n,\ nr^n,\ n^2r^n,\ldots,n^{m-1}r^n.
\]

| Bội của nghiệm \(r\) | Phần nghiệm tương ứng |
|---:|---|
| 1 | \(Cr^n\) |
| 2 | \((A+Bn)r^n\) |
| 3 | \((A+Bn+Cn^2)r^n\) |
| \(m\) | \(P_{m-1}(n)r^n\), với \(\deg P_{m-1}\le m-1\) |

Bậc đa thức tối đa là `m - 1`, không phải `m`. Một số hệ số có thể bằng `0` sau khi thay điều kiện đầu.

Nếu:

\[
p(r)=\prod_{i=1}^{s}(r-r_i)^{m_i},
\qquad m_1+\cdots+m_s=d,
\]

với các \(r_i\) phân biệt, thì:

\[
a_n=\sum_{i=1}^{s}P_i(n)r_i^n,
\qquad \deg P_i\le m_i-1.
\]

Tổng số hằng số tự do là `d`, đúng bằng bậc truy hồi.

## 5. Giải thích trực tiếp cho nghiệm kép

Xét dạng tổng quát của một nghiệm kép \(r\ne0\):

\[
a_n=2r\,a_{n-1}-r^2a_{n-2}.
\]

Đa thức đặc trưng là:

\[
x^2-2rx+r^2=(x-r)^2.
\]

Đặt:

\[
b_n=\frac{a_n}{r^n}.
\]

Chia truy hồi cho \(r^n\):

\[
b_n=2b_{n-1}-b_{n-2}.
\]

Chuyển vế:

\[
b_n-b_{n-1}=b_{n-1}-b_{n-2}.
\]

Hiệu giữa hai số hạng liên tiếp là hằng số. Do đó `b` là một cấp số cộng:

\[
b_n=A+Bn.
\]

Suy ra:

\[
a_n=(A+Bn)r^n.
\]

Thừa số `n` không phải một mẹo được thêm tùy ý. Nó xuất hiện vì sau khi loại phần hàm mũ \(r^n\), truy hồi còn lại có sai phân bậc hai bằng `0`, nên phần còn lại là đa thức bậc không quá `1`.

## 6. Vì sao bội m tạo đa thức bậc m - 1?

Có thể hiểu quy tắc bằng toán tử dịch và sai phân. Đây là cách giải thích cấu trúc, không bắt buộc phải dùng trong mọi bài tính.

Đặt toán tử dịch `E` bởi:

\[
(Ea)_n=a_{n+1}.
\]

Với một đa thức \(P(n)\), xét dãy:

\[
a_n=r^nP(n).
\]

Khi đó:

\[
\begin{aligned}
((E-r)a)_n
&=a_{n+1}-ra_n\\
&=r^{n+1}P(n+1)-r^{n+1}P(n)\\
&=r^{n+1}\bigl(P(n+1)-P(n)\bigr).
\end{aligned}
\]

Phép lấy:

\[
\Delta P(n)=P(n+1)-P(n)
\]

được gọi là sai phân tiến. Với đa thức không hằng, sai phân làm giảm bậc đi `1`; sai phân của hằng số bằng `0`.

Lặp `m` lần:

\[
((E-r)^m a)_n=r^{n+m}\Delta^mP(n).
\]

Nếu \(\deg P\le m-1\), thì \(\Delta^mP=0\). Vì vậy những dãy:

\[
r^n,nr^n,\ldots,n^{m-1}r^n
\]

đều bị toán tử \((E-r)^m\) đưa về `0`.

Truy hồi ban đầu có thể viết dưới dạng \(p(E)a=0\), sau khi đặt lại chỉ số. Nếu \((x-r)^m\) là một thừa số của \(p(x)\), thì các dãy trên cũng thỏa mãn truy hồi vì các đa thức theo `E` giao hoán với nhau.

Định lý về truy hồi tuyến tính có hệ số hằng bảo đảm rằng các nghiệm ứng với những nghiệm đặc trưng phân biệt, tính đủ theo bội, tạo thành một hệ nghiệm độc lập và bao phủ mọi nghiệm. Quy tắc đếm `d` hằng số dựa vào kết quả này cùng tính duy nhất của dãy khi cho đủ `d` điều kiện đầu.

## 7. Ví dụ đầy đủ: nghiệm kép

Giải:

\[
a_n=6a_{n-1}-9a_{n-2}\quad(n\ge2),
\qquad a_0=2,\ a_1=9.
\]

### Bước 1: lập phương trình đặc trưng

\[
r^2-6r+9=0
\iff(r-3)^2=0.
\]

Nghiệm `3` có bội `2`.

### Bước 2: viết dạng nghiệm

\[
a_n=(A+Bn)3^n.
\]

### Bước 3: thay điều kiện đầu

Tại `n = 0`:

\[
A=2.
\]

Tại `n = 1`:

\[
3(A+B)=9
\Rightarrow A+B=3
\Rightarrow B=1.
\]

Vậy:

\[
\boxed{a_n=(n+2)3^n}.
\]

### Bước 4: kiểm tra lại

Công thức cho \(a_0=2\), \(a_1=9\). Với \(n\ge2\):

\[
\begin{aligned}
6a_{n-1}-9a_{n-2}
&=6(n+1)3^{n-1}-9n3^{n-2}\\
&=\bigl(2(n+1)-n\bigr)3^n\\
&=(n+2)3^n=a_n.
\end{aligned}
\]

Ứng viên thỏa mãn cả điều kiện đầu và truy hồi, nên là nghiệm duy nhất của bài toán.

## 8. Ví dụ: nghiệm bội ba

Xét:

\[
a_n=6a_{n-1}-12a_{n-2}+8a_{n-3}\quad(n\ge3),
\]

với:

\[
a_0=1,\qquad a_1=4,\qquad a_2=20.
\]

Đa thức đặc trưng:

\[
r^3-6r^2+12r-8=(r-2)^3.
\]

Nghiệm `2` có bội `3`, nên:

\[
a_n=(A+Bn+Cn^2)2^n.
\]

Điều kiện đầu cho:

\[
A=1,
\]

\[
2(A+B+C)=4\Rightarrow B+C=1,
\]

\[
4(A+2B+4C)=20\Rightarrow B+2C=2.
\]

Suy ra \(C=1,B=0\), và:

\[
\boxed{a_n=(n^2+1)2^n}.
\]

Kiểm tra thêm chỉ số `3`:

\[
a_3=(9+1)8=80,
\]

còn truy hồi cho:

\[
6\cdot20-12\cdot4+8\cdot1=80.
\]

Phép kiểm tra này giúp phát hiện sai số tính toán; tính đúng với mọi chỉ số được bảo đảm bởi dạng nghiệm tổng quát và các điều kiện đầu, hoặc có thể được xác nhận trực tiếp bằng phép thế như ví dụ trước.

## 9. Ví dụ: kết hợp nghiệm lặp và nghiệm đơn

Cho:

\[
a_n=4a_{n-1}-5a_{n-2}+2a_{n-3}\quad(n\ge3),
\]

với \(a_0=1,a_1=3,a_2=6\).

Đa thức đặc trưng:

\[
r^3-4r^2+5r-2=(r-1)^2(r-2).
\]

- Nghiệm `1` có bội `2`, đóng góp \(A+Bn\).
- Nghiệm `2` có bội `1`, đóng góp \(C2^n\).

Do đó:

\[
a_n=A+Bn+C2^n.
\]

Điều kiện đầu:

\[
\begin{cases}
A+C=1,\\
A+B+2C=3,\\
A+2B+4C=6.
\end{cases}
\]

Lấy phương trình thứ ba trừ hai lần phương trình thứ hai rồi cộng phương trình thứ nhất:

\[
C=6-2\cdot3+1=1.
\]

Suy ra \(A=0,B=1\). Vậy:

\[
\boxed{a_n=n+2^n}.
\]

Không nên gán một đa thức bậc hai cho mọi nghiệm chỉ vì truy hồi bậc ba. Bậc đa thức của mỗi phần phụ thuộc vào **bội của riêng nghiệm đặc trưng đó**.

## 10. Nghiệm âm và nghiệm phức

### Nghiệm âm lặp

Nếu `-2` là nghiệm kép, phần nghiệm tương ứng là:

\[
(A+Bn)(-2)^n.
\]

Thừa số \((-2)^n\) khiến dấu có thể luân phiên. Quy tắc về bội vẫn giữ nguyên; không được thay \((-2)^n\) bằng \(2^n\) khi cần công thức chính xác.

### Cặp nghiệm phức liên hợp

Với các hệ số thực, nghiệm phức không thực xuất hiện thành cặp liên hợp. Nếu:

\[
r=\rho e^{i\theta},\qquad \overline r=\rho e^{-i\theta},
\]

và mỗi nghiệm có bội `m`, phần nghiệm thực có thể viết:

\[
\rho^n\sum_{j=0}^{m-1}n^j
\left(A_j\cos(n\theta)+B_j\sin(n\theta)\right).
\]

Mỗi cặp đóng góp `2m` hằng số thực. Các thừa số \(n^j\) vẫn xuất hiện do nghiệm lặp, còn sin và cos biểu diễn phần dao động.

Khi mới làm quen, nên giải thành thạo nghiệm thực trước, rồi dùng dạng này nếu phương trình đặc trưng có nghiệm phức.

## 11. Liên hệ với tăng trưởng của dãy

Nếu:

\[
a_n=(A+Bn)r^n,
\]

thì mức tăng không chỉ phụ thuộc \(|r|\) mà còn phụ thuộc hệ số nào thực sự khác `0`.

Ví dụ:

\[
a_n=(n+2)3^n=\Theta(n3^n),
\]

nhưng không phải \(\Theta(3^n)\), vì tỉ số \(a_n/3^n=n+2\) tăng không bị chặn.

Ngược lại, nếu điều kiện đầu dẫn tới \(B=0\) và \(A>0\), ta có \(a_n=A3^n=\Theta(3^n)\), dù đa thức đặc trưng vẫn có nghiệm `3` bội `2`.

Với một nghiệm thực dương `r`, phần đa thức có bậc thực sự `k` và hệ số đầu dương, ta có:

\[
P(n)r^n=\Theta(n^kr^n).
\]

Đối với dãy đổi dấu hoặc dao động, cần nói rõ đang xét giá trị hay độ lớn tuyệt đối; không tự động dùng kết luận cận dưới dương cho một dãy thường xuyên bằng `0` hoặc âm.

### Nghiệm 1 lặp tạo tăng trưởng đa thức

Nếu đa thức đặc trưng là \((r-1)^m\), dạng nghiệm là một đa thức theo `n` có bậc không quá `m - 1`, vì \(1^n=1\).

Ví dụ, truy hồi \(a_n=2a_{n-1}-a_{n-2}\) có nghiệm tổng quát \(a_n=A+Bn\). Bội lớn hơn của nghiệm `1` tạo khả năng xuất hiện đa thức bậc cao hơn.

## 12. Không nhầm với truy hồi không thuần nhất

Xét:

\[
a_n-2a_{n-1}+a_{n-2}=1.
\]

Phần thuần nhất có đa thức đặc trưng \((r-1)^2\), nên nghiệm thuần nhất là:

\[
a_n^{(h)}=A+Bn.
\]

Nhưng \(A+Bn\) thế vào vế trái luôn cho `0`, không thể bằng `1`. Đó chưa phải toàn bộ nghiệm của truy hồi đang xét.

Ta cần thêm một nghiệm riêng. Vì:

\[
n^2-2(n-1)^2+(n-2)^2=2,
\]

có thể chọn:

\[
a_n^{(p)}=\frac{n^2}{2}.
\]

Vậy dạng đầy đủ là:

\[
a_n=A+Bn+\frac{n^2}{2}.
\]

Ví dụ này giúp xác định đúng phạm vi: quy tắc nghiệm lặp trực tiếp mô tả phần thuần nhất. Hạng không thuần nhất đòi hỏi một bước xử lý bổ sung.

## 13. Các lỗi thường gặp

| Lỗi | Cách sửa |
|---|---|
| Viết \(Ar^n+Br^n\) cho nghiệm kép | Dùng \((A+Bn)r^n\) |
| Nghiệm bội `m` nhưng dùng đa thức bậc `m` | Bậc tối đa là `m - 1` |
| Truy hồi bậc `d` nhưng chỉ có ít hơn `d` hằng số trong dạng tổng quát | Đếm lại bội của các nghiệm và các hàm độc lập |
| Chỉ kiểm tra phương trình đặc trưng | Cần thay đủ điều kiện đầu để chọn dãy cụ thể |
| Mặc định hệ số của bậc cao nhất luôn khác `0` | Giải hệ điều kiện đầu trước khi kết luận tăng trưởng |
| Bỏ dấu của nghiệm âm | Giữ nguyên \(r^n\) trong công thức chính xác |
| Áp dụng nguyên dạng cho truy hồi có hạng ngoài | Tách nghiệm thuần nhất và nghiệm riêng |

Khi xác định bội bằng phép đạo hàm của đa thức, nghiệm `r` có bội đúng `m` nếu:

\[
p(r)=p'(r)=\cdots=p^{(m-1)}(r)=0,
\qquad p^{(m)}(r)\ne0.
\]

Với đa thức có thể phân tích nhân tử chính xác, dạng nhân tử thường là cách nhìn bội rõ nhất. Một bộ giải số cho ra hai giá trị rất gần nhau chưa đủ tự nó xác nhận một nghiệm kép chính xác; sai số tính toán có thể làm sai cách nhận dạng bội.

## 14. Quy trình giải một bài có nghiệm lặp

1. Chuyển truy hồi về đúng dạng tuyến tính thuần nhất với hệ số hằng.
2. Lập đa thức đặc trưng, kiểm tra dấu của từng hệ số.
3. Phân tích nghiệm và xác định bội chính xác.
4. Với mỗi nghiệm bội `m`, viết đủ \(r^n,nr^n,\ldots,n^{m-1}r^n\).
5. Cộng các phần nghiệm, kiểm tra tổng số hằng số bằng bậc truy hồi.
6. Thay điều kiện đầu và giải hệ tuyến tính.
7. Kiểm tra công thức thu được bằng điều kiện đầu và phép thế vào truy hồi.
8. Nếu cần phân tích tăng trưởng, xác định phần nào có hệ số khác `0` sau khi giải hệ.

## 15. Bài tập tự luyện

### Bài 1: nghiệm kép đơn giản

Giải:

\[
a_n=4a_{n-1}-4a_{n-2},\qquad
 a_0=1,\ a_1=4.
\]

**Gợi ý:** đa thức đặc trưng là \((r-2)^2\). Dùng \(a_n=(A+Bn)2^n\), rồi kiểm tra đủ hai điều kiện đầu.

### Bài 2: nghiệm 1 có bội ba

Cho:

\[
a_n=3a_{n-1}-3a_{n-2}+a_{n-3}.
\]

Hãy viết dạng nghiệm tổng quát. Nếu \(a_0=0,a_1=1,a_2=4\), dãy cụ thể là gì?

**Gợi ý:** đa thức đặc trưng là \((r-1)^3\); thử đa thức bậc không quá `2`.

### Bài 3: đếm hằng số

Một đa thức đặc trưng là:

\[
(r-2)^3(r+1)^2.
\]

Hãy viết dạng nghiệm thực tổng quát và cho biết cần bao nhiêu điều kiện đầu để xác định duy nhất dãy.

### Bài 4: điều kiện đầu loại bỏ thừa số n

Với truy hồi \(a_n=6a_{n-1}-9a_{n-2}\), tìm điều kiện giữa \(a_0\) và \(a_1\) để nghiệm có dạng \(A3^n\), không có phần \(Bn3^n\).

### Bài 5: đánh giá một dự đoán sai

Một bạn nói: “Nghiệm đặc trưng lớn nhất là `3`, nên mọi nghiệm của truy hồi có bậc \(\Theta(3^n)\).” Hãy dùng nghiệm kép và vai trò của điều kiện đầu để giải thích vì sao kết luận này không đúng nói chung.

## 16. Điều cần nắm vững

Một nghiệm đặc trưng `r` có bội `m` đóng góp một đa thức bậc không quá `m - 1` nhân với \(r^n\). Các thừa số `n` xuất hiện vì phép sai phân liên tiếp làm giảm bậc đa thức, tạo đủ nghiệm độc lập cho truy hồi.

Sau khi viết đúng dạng nghiệm, điều kiện đầu quyết định những hệ số nào thực sự xuất hiện. Chỉ từ dãy cụ thể đó mới có thể kết luận chính xác về giá trị và tốc độ tăng trưởng.