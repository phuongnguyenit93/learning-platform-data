# Tăng trưởng nghiêm ngặt với ký hiệu o và ω

## 1. Vì sao cần hai ký hiệu này?

Khi nói một hàm \(f(n)\) có chặn trên \(O(g(n))\), ta chỉ khẳng định rằng từ một kích thước đầu vào đủ lớn, \(f\) không vượt quá **một** bội hằng của \(g\). Điều đó vẫn cho phép hai hàm có cùng lớp tăng trưởng.

Chẳng hạn:

\[
3n=O(n),\qquad n=O(n^2).
\]

Hai mệnh đề đều đúng, nhưng chúng thể hiện hai tình huống khác nhau:

- \(3n/n=3\): tỉ số giữ nguyên ở một hằng số dương.
- \(n/n^2=1/n\to0\): \(n\) trở nên nhỏ tùy ý so với \(n^2\).

Ký hiệu **\(o\) nhỏ** và **\(\omega\) nhỏ** mô tả sự chênh lệch theo nghĩa thứ hai. Chúng cho phép nói chính xác rằng một hàm tăng chậm hơn hoặc nhanh hơn hàm kia tới mức không còn cùng lớp tăng trưởng tới hệ số hằng.

Trong bài, \(n\) là số nguyên dương và ta xét \(n\to\infty\). Trừ khi nói khác, các hàm đều dương từ một ngưỡng trở đi. Điều kiện này làm cho tỉ số và phép lấy nghịch đảo có nghĩa; nó cũng phù hợp với nhiều hàm chi phí thuật toán. Các logarit dùng cơ số cố định lớn hơn \(1\).

## 2. Nhắc lại O, Ω và Θ

Với hai hàm dương khi \(n\) đủ lớn:

- \(f(n)=O(g(n))\) nếu tồn tại \(C>0\) và \(n_0\) sao cho \(f(n)\le Cg(n)\) với mọi \(n\ge n_0\).
- \(f(n)=\Omega(g(n))\) nếu tồn tại \(c>0\) và \(n_0\) sao cho \(f(n)\ge cg(n)\) với mọi \(n\ge n_0\).
- \(f(n)=\Theta(g(n))\) nếu đồng thời có cả hai chặn trên và chặn dưới như trên.

Những hằng số và ngưỡng này không được phụ thuộc \(n\). Chúng có thể phụ thuộc vào hai hàm đang xét.

Ví dụ, \(5n+7=\Theta(n)\): với \(n\ge1\),

\[
5n\le5n+7\le12n.
\]

Dấu `=` trong \(f(n)=O(g(n))\) hay \(f(n)=o(g(n))\) là cách viết quy ước cho một quan hệ thuộc lớp hàm, không phải đẳng thức số học thông thường. Có thể đọc \(f\in O(g)\), \(f\in o(g)\) để thấy rõ ý nghĩa này.

## 3. Định nghĩa o nhỏ: nhỏ hơn mọi bội hằng dương

### 3.1. Định nghĩa bằng lượng từ

Ta viết:

\[
\boxed{f(n)=o(g(n))}
\]

nếu:

\[
\boxed{
\forall\varepsilon>0,\ \exists n_0\in\mathbb N_{>0},\
\forall n\ge n_0:\quad f(n)\le\varepsilon g(n).
}
\]

Nghĩa là bất kể ta chọn hệ số dương \(\varepsilon\) nhỏ đến mức nào, luôn có một ngưỡng mà từ đó trở đi \(f\) không lớn hơn \(\varepsilon\) lần \(g\).

Ví dụ, \(f=o(g)\) bảo đảm lần lượt:

\[
f(n)\le\frac1{10}g(n),\qquad
f(n)\le\frac1{1000}g(n),\qquad
f(n)\le10^{-12}g(n),
\]

mỗi bất đẳng thức đúng từ một ngưỡng phù hợp. Những ngưỡng này có thể khác nhau.

### 3.2. Thứ tự lượng từ là điểm quyết định

Trong định nghĩa:

\[
\forall\varepsilon>0\ \exists n_0\ \forall n\ge n_0,
\]

ngưỡng \(n_0\) **được phép phụ thuộc \(\varepsilon\)**. Đòi hỏi cùng một ngưỡng dùng được cho mọi \(\varepsilon>0\) là một điều kiện khác và mạnh quá mức đối với các hàm dương thông thường.

Ta cũng không được chọn một \(\varepsilon\) duy nhất rồi kết luận \(o\). Chứng minh \(f(n)\le100g(n)\) từ một ngưỡng chỉ cho thấy một chặn \(O(g(n))\). Ký hiệu \(o\) yêu cầu chặn với **mọi** hệ số dương, kể cả các hệ số nhỏ tùy ý.

### 3.3. Ví dụ chứng minh trực tiếp

Chứng minh \(n=o(n^2)\).

Cho \(\varepsilon>0\) bất kỳ. Ta cần:

\[
n\le\varepsilon n^2.
\]

Với \(n>0\), điều này tương đương:

\[
n\ge\frac1\varepsilon.
\]

Chọn:

\[
n_0=\max\left(1,\left\lceil\frac1\varepsilon\right\rceil\right).
\]

Khi \(n\ge n_0\), bất đẳng thức cần chứng minh đúng. Vì \(\varepsilon\) được chọn tùy ý, kết luận \(n=o(n^2)\).

Ở đây, việc tìm một công thức cho \(n_0\) làm rõ rằng định nghĩa đã được thỏa mãn với mọi hệ số, chứ không chỉ ở một vài giá trị thử.

## 4. Định nghĩa ω nhỏ: lớn hơn mọi bội hằng dương

### 4.1. Định nghĩa bằng lượng từ

Ta viết:

\[
\boxed{f(n)=\omega(g(n))}
\]

nếu:

\[
\boxed{
\forall M>0,\ \exists n_0\in\mathbb N_{>0},\
\forall n\ge n_0:\quad f(n)\ge Mg(n).
}
\]

Bất kể chọn một hệ số dương \(M\) lớn đến đâu, từ một ngưỡng thích hợp trở đi \(f\) vẫn lớn hơn hoặc bằng \(M\) lần \(g\).

Ví dụ, \(n^2=\omega(n)\), bởi với \(M>0\) tùy ý, chọn \(n_0=\max(1,\lceil M\rceil)\). Khi \(n\ge n_0\):

\[
n^2\ge Mn.
\]

### 4.2. Phân biệt ω với Ω

Hai ký hiệu khác nhau ở lượng từ áp dụng cho hệ số:

| Quan hệ | Điều kiện về hệ số | Ý nghĩa |
|---|---|---|
| \(f=O(g)\) | Có ít nhất một \(C>0\) cho chặn trên | Không vượt một bội hằng của \(g\) |
| \(f=o(g)\) | Mọi \(\varepsilon>0\) đều cho chặn trên từ một ngưỡng | Tỉ lệ so với \(g\) tiến về \(0\) |
| \(f=\Omega(g)\) | Có ít nhất một \(c>0\) cho chặn dưới | Không nhỏ hơn một bội hằng của \(g\) |
| \(f=\omega(g)\) | Mọi \(M>0\) đều cho chặn dưới từ một ngưỡng | Tỉ lệ so với \(g\) tăng không bị chặn theo nghĩa giới hạn |

Hàm \(100n\) thuộc \(\Omega(n)\), vì có thể chọn \(c=100\). Nó không thuộc \(\omega(n)\), vì không thể có \(100n\ge101n\) với \(n>0\).

### 4.3. Tính đối ngẫu

Với \(f,g\) dương từ một ngưỡng:

\[
\boxed{f=o(g)\quad\Longleftrightarrow\quad g=\omega(f).}
\]

Nếu \(f\le\varepsilon g\), chọn \(\varepsilon=1/M\) sẽ có \(g\ge Mf\). Hai định nghĩa chỉ đổi vai trò các hàm và lấy nghịch đảo hệ số.

Điều này giúp tránh ghi nhớ hai danh sách ví dụ riêng: từ \(\log n=o(n)\) suy ra ngay \(n=\omega(\log n)\).

## 5. Tiêu chuẩn giới hạn của tỉ số

Trong giả thiết các hàm dương từ một ngưỡng, các định nghĩa tương đương với:

\[
\boxed{f(n)=o(g(n))\quad\Longleftrightarrow\quad
\lim_{n\to\infty}\frac{f(n)}{g(n)}=0,}
\]

\[
\boxed{f(n)=\omega(g(n))\quad\Longleftrightarrow\quad
\lim_{n\to\infty}\frac{f(n)}{g(n)}=+\infty.}
\]

Ở công thức thứ hai, tiến về \(+\infty\) nghĩa là vượt mọi ngưỡng dương rồi luôn ở trên ngưỡng đó. Chỉ lớn tùy ý ở một số đầu vào là chưa đủ.

| Giới hạn của \(f/g\) | Kết luận |
|---|---|
| \(0\) | \(f=o(g)\), đồng thời \(f=O(g)\) |
| \(L\) với \(0<L<\infty\) | \(f=\Theta(g)\); không có \(f=o(g)\) hay \(f=\omega(g)\) |
| \(+\infty\) | \(f=\omega(g)\), đồng thời \(f=\Omega(g)\) |
| Không tồn tại | Cần xét định nghĩa hoặc các chặn; không tự suy ra một lớp cụ thể |

Ví dụ:

\[
\frac{7n+3}{n^2}=\frac7n+\frac3{n^2}\to0,
\]

nên \(7n+3=o(n^2)\). Trong khi đó:

\[
\frac{7n+3}{n}=7+\frac3n\to7,
\]

nên \(7n+3=\Theta(n)\), không phải \(o(n)\).

Cùng một hàm có thể là \(\Theta\) của một hàm, \(o\) của một hàm khác và \(\omega\) của hàm thứ ba. Không có nhãn “hàm o nhỏ” độc lập với hàm được đem ra so sánh.

## 6. “Nghiêm ngặt” không có nghĩa là bất đẳng thức tại mọi điểm

### 6.1. Nhỏ hơn chưa đủ để là o nhỏ

Với mọi \(n>0\), ta có \(n<2n\). Tuy nhiên:

\[
\frac n{2n}=\frac12,
\]

nên \(n\ne o(2n)\). Hai hàm vẫn thuộc cùng lớp tuyến tính.

Quan hệ \(o\) yêu cầu chênh lệch **tương đối** đủ mạnh để tỉ số tiến về \(0\), không chỉ chênh lệch dương hay bất đẳng thức nghiêm.

### 6.2. Hiệu tiến ra vô hạn cũng chưa đủ

Ta có \(2n-n=n\to\infty\), nhưng \(2n/n=2\). Vì thế, \(2n\ne\omega(n)\).

Để phân biệt lớp tăng trưởng, cần xét tỉ số thay vì chỉ xét hiệu. Một khoảng cách tuyệt đối lớn dần vẫn có thể xảy ra giữa hai hàm cùng lớp \(\Theta\).

### 6.3. Quan hệ tiệm cận không đòi hàm đơn điệu

Xét:

\[
f(n)=2+(-1)^n,
\qquad g(n)=n.
\]

Hàm \(f\) luân phiên giữa \(1\) và \(3\), không tăng đơn điệu. Nhưng:

\[
0<\frac{f(n)}n\le\frac3n\to0,
\]

nên \(f=o(n)\).

“Tăng trưởng nghiêm ngặt” ở đây là cách mô tả quan hệ giữa hai hàm khi đầu vào lớn, không phải khẳng định đạo hàm dương, dãy luôn tăng hay bất đẳng thức đúng với mọi đầu vào nhỏ.

## 7. Các quan hệ mẫu thường dùng

### 7.1. Hằng so với hàm tăng không bị chặn

Nếu \(c>0\) cố định và \(g(n)\to\infty\), thì:

\[
\frac c{g(n)}\to0,
\]

nên \(c=o(g(n))\). Chẳng hạn:

\[
1=o(\log n),\qquad 1000=o(\sqrt n).
\]

Cần \(g(n)\) thực sự tiến về vô hạn, không chỉ có những giá trị lớn tùy ý ở một số vị trí.

### 7.2. Hai lũy thừa khác số mũ

Với \(p<q\) là các hằng số thực:

\[
\frac{n^p}{n^q}=n^{p-q}=\frac1{n^{q-p}}\to0.
\]

Do đó:

\[
n^p=o(n^q),\qquad n^q=\omega(n^p).
\]

Ví dụ, \(\sqrt n=o(n)\), \(n^2=o(n^3)\). Quan hệ cũng có thể dùng cho các hàm giảm: \(1/n^2=o(1/n)\), mặc dù cả hai đều tiến về \(0\).

Điều này cho thấy ký hiệu đo **độ lớn tương đối**, không bắt buộc mỗi hàm phải tăng ra vô hạn.

### 7.3. Logarit và lũy thừa

Với \(b>1\), \(p>0\) cố định:

\[
\log_b n=o(n^p).
\]

Từ đó:

\[
n\log n=o(n^{1+p}).
\]

Chẳng hạn:

\[
\frac{n\log n}{n^2}=\frac{\log n}{n}\to0.
\]

Đổi giữa các cơ số logarit cố định chỉ nhân một hằng số, nên không ảnh hưởng những quan hệ này. Tuy vậy, \(\log_2 n\) không phải \(o(\log_{10}n)\): tỉ số của chúng là hằng số dương \(\log_2 10\).

### 7.4. Đa thức và hàm mũ

Với \(a>1\) và \(p>0\) cố định:

\[
n^p=o(a^n),\qquad a^n=\omega(n^p).
\]

Một cách giải thích là đặt \(u_n=n^p/a^n\), khi đó:

\[
\frac{u_{n+1}}{u_n}
=\frac{(1+1/n)^p}{a}\to\frac1a<1.
\]

Từ một ngưỡng, tỉ số này nhỏ hơn một hằng số \(q<1\). Vì vậy, \(u_n\) được chặn bởi một dãy hình học giảm về \(0\).

Với hai cơ số \(1<a<b\):

\[
\frac{a^n}{b^n}=\left(\frac ab\right)^n\to0,
\]

nên \(a^n=o(b^n)\). Cả hai cùng là hàm mũ nhưng không cùng lớp tăng trưởng tới hệ số hằng.

## 8. Phủ định o và ω để tìm phản ví dụ

### 8.1. Không thuộc o nhỏ

Phủ định định nghĩa \(f=o(g)\) là:

\[
\exists\varepsilon_0>0,\ \forall n_0,\
\exists n\ge n_0:\quad f(n)>\varepsilon_0g(n).
\]

Nghĩa là có một mức tỉ lệ dương mà \(f/g\) vẫn vượt qua ở những đầu vào lớn tùy ý. Chỉ cần tìm một \(\varepsilon_0\) và các đầu vào như vậy là đủ để bác bỏ \(o\).

Ví dụ, để bác bỏ \(3n=o(n)\), chọn \(\varepsilon_0=1\). Với mọi \(n>0\), \(3n>n\), nên không thể tìm ngưỡng làm tỉ số không quá \(1\).

### 8.2. Không thuộc ω nhỏ

Phủ định định nghĩa \(f=\omega(g)\) là:

\[
\exists M_0>0,\ \forall n_0,\
\exists n\ge n_0:\quad f(n)<M_0g(n).
\]

Chẳng hạn, \(3n\ne\omega(n)\): chọn \(M_0=4\), ta luôn có \(3n<4n\).

### 8.3. Không có o không đồng nghĩa có Θ

Xét hàm:

\[
f(n)=
\begin{cases}
n,&n\text{ chẵn},\\
n^2,&n\text{ lẻ},
\end{cases}
\qquad g(n)=n^2.
\]

Ta có \(f(n)\le g(n)\) với mọi \(n\ge1\), nên \(f=O(g)\). Tuy nhiên:

\[
\frac{f(n)}{g(n)}=
\begin{cases}
1/n,&n\text{ chẵn},\\
1,&n\text{ lẻ}.
\end{cases}
\]

- Không có \(f=o(g)\), vì với \(\varepsilon_0=1/2\), mọi ngưỡng đều còn những số lẻ có tỉ số bằng \(1\).
- Không có \(f=\Omega(g)\), vì dọc theo các số chẵn, tỉ số \(1/n\) nhỏ hơn mọi hằng số dương khi \(n\) đủ lớn.
- Vì không có \(\Omega\), cũng không có \(\Theta\).

Do đó, phát biểu “\(f=O(g)\) nhưng \(f\ne o(g)\), nên \(f=\Theta(g)\)” là sai nếu không có giả thiết bổ sung. Khi biết tỉ số có giới hạn hữu hạn dương thì mới có thể kết luận \(\Theta\) bằng tiêu chuẩn đó.

### 8.4. Không bị chặn trên chưa đủ để tiến về vô hạn

Xét:

\[
f(n)=
\begin{cases}
n,&n\text{ chẵn},\\
n^3,&n\text{ lẻ},
\end{cases}
\qquad g(n)=n^2.
\]

Tỉ số \(f/g\) bằng \(1/n\) ở số chẵn và bằng \(n\) ở số lẻ. Nó không bị chặn trên, nhưng không tiến về \(+\infty\), vì vẫn có những đầu vào lớn tùy ý làm tỉ số gần \(0\).

Ở đây không có \(f=o(g)\), cũng không có \(f=\omega(g)\) hay \(f=\Theta(g)\). Quan hệ giữa các lớp hàm tổng quát không buộc mọi cặp rơi vào đúng một trong ba khả năng này.

## 9. Một số quy tắc suy luận hữu ích

Các quy tắc dưới đây dùng các hàm dương từ một ngưỡng và các hằng số dương cố định.

### 9.1. Nhân hệ số hằng

Nếu \(f=o(g)\), thì với \(a,b>0\):

\[
af=o(bg),
\]

vì:

\[
\frac{af}{bg}=\frac ab\frac fg\to0.
\]

Tương tự, nếu \(f=\omega(g)\), thì \(af=\omega(bg)\). Hệ số có thể lớn trong thực tế nhưng không thay đổi kết luận về giới hạn tỉ số.

### 9.2. Tính bắc cầu

Nếu \(f=o(g)\) và \(g=o(h)\), thì:

\[
\frac fh=\frac fg\frac gh\to0,
\]

nên \(f=o(h)\). Quan hệ \(\omega\) cũng có tính bắc cầu theo chiều tương ứng.

Một quy tắc rộng hơn là: nếu \(f=o(g)\) và \(g=O(h)\), thì \(f=o(h)\). Thật vậy, từ một ngưỡng có \(g/h\le C\), nên:

\[
0\le\frac fh\le C\frac fg\to0.
\]

Ví dụ, từ \(\log n=o(n)\) và \(n=O(n\log n)\), suy ra \(\log n=o(n\log n)\).

### 9.3. Tổng hữu hạn các hạng nhỏ

Nếu \(f_1=o(g)\) và \(f_2=o(g)\), thì:

\[
\frac{f_1+f_2}{g}=\frac{f_1}{g}+\frac{f_2}{g}\to0,
\]

nên \(f_1+f_2=o(g)\). Quy tắc mở rộng cho một số lượng **cố định, hữu hạn** các hạng.

Không tự mở rộng sang số hạng tăng theo \(n\). Chẳng hạn, mỗi hạng \(1\) là \(o(n)\), nhưng tổng của \(n\) hạng bằng \(n\), và \(n\ne o(n)\).

### 9.4. Nhân hoặc chia cả hai hàm với cùng một hàm dương

Nếu \(h(n)>0\) từ một ngưỡng, thì:

\[
\frac{f(n)h(n)}{g(n)h(n)}=\frac{f(n)}{g(n)}.
\]

Do đó, \(f=o(g)\) tương đương \(fh=o(gh)\). Ví dụ, từ \(\log n=o(n)\), nhân cả hai hàm với \(n\) cho \(n\log n=o(n^2)\).

### 9.5. Biểu diễn hạng sai lệch tương đối

Nếu \(r=o(g)\), thì:

\[
\frac{g+r}{g}=1+\frac rg\to1.
\]

Vì vậy, \(g+r\) không phải \(o(g)\); nó có cùng giá trị dẫn đầu theo tỉ số. Ta thường viết:

\[
g+r=g(1+o(1)).
\]

Ví dụ:

\[
3n^2+5n+7=3n^2+o(n^2)
=3n^2(1+o(1)).
\]

Trong cách viết này, \(o(1)\) chỉ một hàm sai lệch tiến về \(0\), không phải một hằng số bí ẩn. Nếu sai lệch có thể âm, tiêu chuẩn tương ứng xét độ lớn tuyệt đối của sai lệch; các ví dụ ở trên chỉ dùng sai lệch không âm.

## 10. Ứng dụng khi đánh giá thuật toán

### 10.1. So sánh hai hàm chi phí

Giả sử trong cùng một mô hình đếm thao tác:

\[
T_A(n)=20n\log_2 n+100n,
\qquad T_B(n)=n^2.
\]

Khi đó:

\[
\frac{T_A(n)}{T_B(n)}
=20\frac{\log_2 n}{n}+\frac{100}{n}\to0.
\]

Vậy \(T_A=o(T_B)\). Không chỉ có một hệ số để chặn \(T_A\) theo \(T_B\): khi \(n\) đủ lớn, tỉ lệ chi phí này nhỏ hơn mọi hằng số dương được chọn trước.

Kết luận không nói \(A\) nhanh hơn ở mọi đầu vào nhỏ. Nó cũng không thay thế việc kiểm tra hai thuật toán có giải cùng nhiệm vụ, cùng loại trường hợp đầu vào và cùng mô hình thao tác hay không.

### 10.2. Dùng Θ để suy ra quan hệ giữa chi phí thực

Giả sử:

\[
T_A(n)=\Theta(n\log n),\qquad
T_B(n)=\Theta(n^2).
\]

Từ các định nghĩa, tồn tại \(C_A,c_B>0\) sao cho từ một ngưỡng:

\[
T_A(n)\le C_A n\log n,
\qquad T_B(n)\ge c_Bn^2.
\]

Do đó:

\[
0\le\frac{T_A(n)}{T_B(n)}
\le\frac{C_A}{c_B}\frac{\log n}{n}\to0.
\]

Suy ra \(T_A=o(T_B)\).

Hai phát biểu chặn trên đơn thuần \(T_A=O(n\log n)\), \(T_B=O(n^2)\) không đủ cho cùng kết luận, vì \(T_B\) có thể thực ra là hằng hoặc tuyến tính. Cần thông tin chặn dưới thích hợp cho hàm ở mẫu.

### 10.3. Cải thiện hệ số và cải thiện lớp tăng trưởng

Nếu hai chi phí là \(100n\) và \(2n\), thuật toán thứ hai giảm mạnh hệ số, nhưng:

\[
\frac{2n}{100n}=\frac1{50}\ne0.
\]

Không có quan hệ \(2n=o(100n)\). Cả hai cùng lớp tuyến tính.

Nếu thay chi phí \(n^2\) bằng \(n\log n\), tỉ số tiến về \(0\). Đây là một cải thiện về lớp tăng trưởng. Cả hai loại cải thiện đều có thể hữu ích; ký hiệu toán học giúp mô tả chính xác loại thay đổi đang xảy ra.

## 11. Bài tập tự kiểm tra có lời giải

### Bài 1: Viết đúng định nghĩa

Để chứng minh \(f=o(g)\), có đủ khi tìm một \(\varepsilon=0.001\) sao cho \(f(n)\le\varepsilon g(n)\) từ một ngưỡng không?

**Lời giải:** Không. Cần chứng minh với mọi \(\varepsilon>0\). Tỉ số không đổi bằng \(0.0001\) sẽ thỏa hệ số đã cho nhưng không tiến về \(0\).

### Bài 2: Chứng minh bằng ngưỡng

Chứng minh \(5n=o(n^2)\) bằng định nghĩa.

**Lời giải:** Cho \(\varepsilon>0\). Chọn \(n_0=\max(1,\lceil5/\varepsilon\rceil)\). Với \(n\ge n_0\), ta có \(n\ge5/\varepsilon\), nên \(5n\le\varepsilon n^2\).

### Bài 3: Chuyển sang ω

Từ \(n\log n=o(n^2)\), viết quan hệ đối ngẫu.

**Lời giải:** \(n^2=\omega(n\log n)\), xét \(n\ge2\) để các hàm dương.

### Bài 4: Chọn quan hệ thích hợp

So sánh \(f(n)=4n^3+2n\) với \(g(n)=n^3\).

**Lời giải:** \(f/g=4+2/n^2\to4\), nên \(f=\Theta(g)\). Không có \(f=o(g)\) hay \(f=\omega(g)\).

### Bài 5: Hàm mũ

Có đúng là \(2^n=o(2^{n+10})\) không? Còn \(2^n=o(3^n)\)?

**Lời giải:** Mệnh đề đầu sai vì tỉ số bằng \(2^{-10}\), một hằng số dương. Mệnh đề sau đúng vì tỉ số \((2/3)^n\to0\).

### Bài 6: Phát hiện suy luận thiếu thông tin

Biết \(T_A=O(n)\), \(T_B=O(n^2)\). Có chắc \(T_A=o(T_B)\) không?

**Lời giải:** Không. Chọn \(T_A(n)=n\), \(T_B(n)=1\) thì cả hai giả thiết đều đúng, nhưng \(T_A/T_B=n\to\infty\). Chặn trên của \(T_B\) không cho biết nó thực sự lớn đến đâu.

### Bài 7: Hạng sai lệch

Giải thích vì sao \(n^2+3n=n^2+o(n^2)\), nhưng \(n^2+3n\ne o(n^2)\).

**Lời giải:** Hạng \(3n\) là \(o(n^2)\), vì \(3n/n^2\to0\). Cả biểu thức chia cho \(n^2\) lại tiến về \(1\), không phải \(0\).

### Bài 8: Phân biệt giới hạn với dao động

Cho \(f(n)=n\) khi \(n\) chẵn và \(f(n)=n^3\) khi \(n\) lẻ. Có thể kết luận \(f=\omega(n^2)\) vì tỉ số lớn tùy ý ở các số lẻ không?

**Lời giải:** Không. Ở các số chẵn, tỉ số bằng \(1/n\to0\). Định nghĩa \(\omega\) yêu cầu vượt mỗi hệ số từ một ngưỡng cho **mọi** đầu vào tiếp theo.

## 12. Những điều cần nắm chắc

- \(f=o(g)\) nghĩa là \(f/g\to0\), mạnh hơn một chặn trên \(O(g)\).
- \(f=\omega(g)\) nghĩa là \(f/g\to+\infty\), mạnh hơn một chặn dưới \(\Omega(g)\).
- Trong định nghĩa, hệ số được chọn tùy ý trước; ngưỡng đầu vào có thể phụ thuộc hệ số đó.
- Nhỏ hơn, có hiệu lớn dần hay cùng thuộc một họ hàm chưa đủ để kết luận \(o\) hoặc \(\omega\).
- Hai quan hệ là đối ngẫu khi các hàm dương từ một ngưỡng: \(f=o(g)\) tương đương \(g=\omega(f)\).
- Khi tỉ số dao động, cần trở lại lượng từ hoặc xét các dãy đầu vào; không ép mọi cặp hàm vào một thứ tự tăng trưởng duy nhất.