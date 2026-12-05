# Tăng trưởng nghiêm ngặt với ký hiệu o và ω

Khi phân tích thuật toán, ký hiệu \(O\), \(\Omega\) và \(\Theta\) mô tả cận trên, cận dưới và cấp tăng trưởng chặt. Tuy nhiên, chúng chưa diễn đạt đầy đủ một câu hỏi thường gặp: một hàm có tăng **chậm hơn hẳn** một hàm khác hay không, hoặc có tăng **nhanh hơn hẳn** hay không?

Hai ký hiệu tiệm cận nhỏ giải quyết câu hỏi đó:

- \(f(n)=o(g(n))\), đọc là “\(f\) là little-o của \(g\)”, nghĩa là \(f\) tăng chậm hơn \(g\) theo nghĩa tỷ lệ \(f/g\) tiến về 0.
- \(f(n)=\omega(g(n))\), đọc là “\(f\) là little-omega của \(g\)”, nghĩa là \(f\) tăng nhanh hơn \(g\) theo nghĩa tỷ lệ \(f/g\) tăng không giới hạn.

Hai ký hiệu này diễn tả quan hệ tăng trưởng nghiêm ngặt. Chúng giúp phân biệt một thuật toán có chi phí cùng cấp với \(n^2\) với một thuật toán thực sự tăng chậm hơn bậc hai, hoặc xác định một hàm có vượt xa \(n\log n\) khi kích thước đầu vào lớn hay không.

Bài học thuộc module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, nơi người học rèn khả năng phân tích tăng trưởng thuật toán bằng ký hiệu toán học. Ta sẽ xây dựng định nghĩa hình thức, liên hệ với giới hạn, so sánh với \(O,\Omega,\Theta\), chứng minh các quy tắc thường dùng và áp dụng vào phân tích độ phức tạp.

## 1. Bối cảnh: so sánh tốc độ tăng trưởng

Cho hai hàm \(f(n)\) và \(g(n)\), thường biểu diễn thời gian chạy, bộ nhớ hoặc số phép toán của thuật toán theo kích thước đầu vào \(n\).

Ví dụ:

\[
f(n)=3n+10,\qquad g(n)=n^2
\]

Khi \(n\) lớn, phần \(3n+10\) nhỏ hơn rất nhiều so với \(n^2\). Tỷ lệ hai hàm là:

\[
\frac{f(n)}{g(n)}
=\frac{3n+10}{n^2}
=\frac3n+\frac{10}{n^2}
\]

Khi \(n\to\infty\), tỷ lệ này tiến về 0. Vì vậy \(f\) tăng chậm hơn hẳn \(g\), và ta viết:

\[
3n+10=o(n^2)
\]

Ngược lại, nếu:

\[
f(n)=n^3,\qquad g(n)=n^2
\]

thì:

\[
\frac{f(n)}{g(n)}=n\to\infty
\]

Do đó:

\[
n^3=\omega(n^2)
\]

Điểm quan trọng là so sánh **tỷ lệ** giữa hai hàm khi đầu vào tiến đến vô hạn, thay vì chỉ so sánh giá trị tại một vài kích thước cụ thể.

## 2. Điều kiện và miền xét

Trong phân tích thuật toán, các hàm chi phí thường không âm. Để phát biểu định nghĩa gọn và tránh phép chia cho 0, bài học giả sử:

- \(f(n)\) và \(g(n)\) không âm từ một ngưỡng trở đi.
- \(g(n)>0\) với mọi \(n\) đủ lớn.
- \(n\) là số nguyên dương và xét giới hạn khi \(n\to\infty\).

Các định nghĩa cũng có thể được viết cho hàm thực hoặc hàm có dấu bằng cách dùng trị tuyệt đối. Trong phần còn lại, ta dùng quy ước không âm phù hợp với hàm chi phí thuật toán.

Một số giá trị đầu của hàm không ảnh hưởng đến quan hệ tiệm cận. Nếu hai hàm chỉ khác nhau ở một số hữu hạn đầu vào, chúng vẫn có cùng quan hệ \(o\), \(\omega\), \(O\), \(\Omega\) và \(\Theta\).

## 3. Định nghĩa little-o

Ta nói:

\[
\boxed{f(n)=o(g(n))}
\]

nếu với mọi hằng số \(c>0\), tồn tại \(n_0\) sao cho:

\[
0\le f(n)<c\,g(n)
\qquad\text{với mọi }n\ge n_0
\]

Nói cách khác, dù chọn một tỷ lệ dương nhỏ đến đâu, cuối cùng \(f(n)\) vẫn nhỏ hơn tỷ lệ đó của \(g(n)\).

Định nghĩa trên tương đương với giới hạn:

\[
\boxed{
\lim_{n\to\infty}\frac{f(n)}{g(n)}=0
}
\]

Khi tỷ lệ tiến về 0, \(f\) trở nên không đáng kể so với \(g\) về mặt tăng trưởng.

### 3.1. Ví dụ: tuyến tính là little-o của bình phương

Cho:

\[
f(n)=5n+7,\qquad g(n)=n^2
\]

Ta có:

\[
\begin{aligned}
\lim_{n\to\infty}\frac{5n+7}{n^2}
&=\lim_{n\to\infty}
\left(\frac5n+\frac7{n^2}\right)\\
&=0
\end{aligned}
\]

Vậy:

\[
5n+7=o(n^2)
\]

Đây là kết luận mạnh hơn việc nói \(5n+7=O(n^2)\): nó cho biết tỷ lệ chi phí tuyến tính so với bình phương tiến về 0.

### 3.2. Ví dụ: logarit là little-o của mọi lũy thừa dương

Với mọi hằng số \(\alpha>0\):

\[
\boxed{\log n=o(n^\alpha)}
\]

Có thể chứng minh bằng logarit tự nhiên. Đặt \(t=\ln n\), khi \(n\to\infty\) thì \(t\to\infty\):

\[
\frac{\ln n}{n^\alpha}
=\frac{t}{e^{\alpha t}}
\]

Do khai triển của hàm mũ có các số hạng không âm với \(t>0\):

\[
e^{\alpha t}\ge\frac{(\alpha t)^2}{2}
\]

nên:

\[
0\le\frac{t}{e^{\alpha t}}
\le\frac{2}{\alpha^2t}\to0
\]

Vì vậy \(\ln n=o(n^\alpha)\). Cơ số logarit không ảnh hưởng kết luận vì các logarit khác cơ số chỉ khác nhau bởi một hằng số nhân.

Ví dụ cụ thể:

\[
\log n=o(\sqrt n),\qquad
\log n=o(n),\qquad
\log n=o(n^{10})
\]

### 3.3. Ví dụ: đa thức bậc thấp là little-o của đa thức bậc cao

Với \(0\le a<b\):

\[
\frac{n^a}{n^b}
=\frac1{n^{b-a}}\to0
\]

Do đó:

\[
\boxed{n^a=o(n^b)}
\]

Ví dụ:

\[
n=o(n^2),\qquad
n^2=o(n^3),\qquad
n^{10}=o(n^{11})
\]

Kết luận này vẫn đúng khi nhân các hàm với các hằng số dương.

### 3.4. Ví dụ: đa thức là little-o của hàm mũ

Với \(c>1\) và số nguyên cố định \(k\ge0\):

\[
\boxed{n^k=o(c^n)}
\]

Xét logarit của tỷ lệ:

\[
\ln\left(\frac{n^k}{c^n}\right)
=k\ln n-n\ln c
\]

Vì \(\ln n/n\to0\) và \(\ln c>0\), biểu thức trên tiến đến \(-\infty\). Vì vậy:

\[
\frac{n^k}{c^n}\to0
\]

Suy ra mọi đa thức bậc cố định đều tăng chậm hơn một hàm mũ có cơ số lớn hơn 1.

## 4. Định nghĩa little-omega

Ta nói:

\[
\boxed{f(n)=\omega(g(n))}
\]

nếu với mọi hằng số \(c>0\), tồn tại \(n_0\) sao cho:

\[
f(n)>c\,g(n)
\qquad\text{với mọi }n\ge n_0
\]

Nói cách khác, dù chọn một hệ số dương lớn đến đâu, cuối cùng \(f(n)\) vẫn lớn hơn hệ số đó nhân với \(g(n)\).

Định nghĩa tương đương bằng giới hạn:

\[
\boxed{
\lim_{n\to\infty}\frac{f(n)}{g(n)}=+\infty
}
\]

Khi tỷ lệ tăng không giới hạn, \(f\) tăng nhanh hơn hẳn \(g\).

### 4.1. Ví dụ: bậc ba là little-omega của bậc hai

Cho:

\[
f(n)=n^3,\qquad g(n)=n^2
\]

Ta có:

\[
\frac{f(n)}{g(n)}=n\to+\infty
\]

Vậy:

\[
n^3=\omega(n^2)
\]

### 4.2. Ví dụ: bình phương là little-omega của \(n\log n\)

Xét:

\[
\frac{n^2}{n\log n}
=\frac{n}{\log n}
\]

Vì \(\log n=o(n)\), tỷ lệ \(n/\log n\) tiến đến \(+\infty\). Do đó:

\[
\boxed{n^2=\omega(n\log n)}
\]

Điều này cho biết một thuật toán có chi phí bậc hai tăng nhanh hơn hẳn một thuật toán có chi phí \(n\log n\).

### 4.3. Little-omega không đồng nghĩa với tăng theo hàm mũ

Xét:

\[
f(n)=n^{3/2},\qquad g(n)=n\log n
\]

Ta có:

\[
\frac{f(n)}{g(n)}
=\frac{\sqrt n}{\log n}\to+\infty
\]

nên:

\[
n^{3/2}=\omega(n\log n)
\]

Tuy nhiên \(n^{3/2}\) vẫn là một hàm đa thức và:

\[
n^{3/2}=O(n^2)
\]

Vì vậy, little-omega chỉ có nghĩa là tăng nhanh hơn hẳn hàm tham chiếu đang xét; nó không có nghĩa là tăng nhanh hơn mọi đa thức hoặc phải là hàm mũ.

## 5. Định nghĩa qua lượng từ: hiểu sự nghiêm ngặt

Có thể ghi nhớ hai định nghĩa bằng cách nhìn vào lượng từ “với mọi \(c>0\)”.

| Ký hiệu | Điều kiện cuối cùng | Cách hiểu |
|---|---|---|
| \(f=o(g)\) | \(f(n)<c\,g(n)\) với mọi \(c>0\) | \(f\) nhỏ hơn mọi tỷ lệ dương của \(g\) khi \(n\) đủ lớn |
| \(f=\omega(g)\) | \(f(n)>c\,g(n)\) với mọi \(c>0\) | \(f\) lớn hơn mọi bội dương cố định của \(g\) khi \(n\) đủ lớn |

Sự khác biệt giữa “một hằng số” và “mọi hằng số” rất quan trọng.

Ví dụ, \(f(n)=3n\) luôn nhỏ hơn \(4n\), nên \(f=O(n)\). Nhưng \(3n\) không nhỏ hơn \(0.1n\) khi \(n\) lớn. Vì vậy \(3n\ne o(n)\).

Tương tự, \(3n\) lớn hơn \(2n\), nhưng không lớn hơn \(4n\). Do đó \(3n\ne\omega(n)\).

## 6. So sánh với Big-O, Big-Omega và Theta

Ba ký hiệu tiệm cận thường gặp được định nghĩa:

\[
f(n)=O(g(n))
\]

nếu tồn tại \(C>0\) sao cho \(f(n)\le Cg(n)\) với mọi \(n\) đủ lớn.

\[
f(n)=\Omega(g(n))
\]

nếu tồn tại \(c>0\) sao cho \(f(n)\ge cg(n)\) với mọi \(n\) đủ lớn.

\[
f(n)=\Theta(g(n))
\]

nếu tồn tại \(c_1,c_2>0\) sao cho:

\[
c_1g(n)\le f(n)\le c_2g(n)
\]

với mọi \(n\) đủ lớn.

Little-o và little-omega dùng điều kiện mạnh hơn: bất đẳng thức phải đúng với **mọi** hằng số dương sau một ngưỡng thích hợp.

Các quan hệ suy ra:

\[
\boxed{f=o(g)\Rightarrow f=O(g)}
\]

\[
\boxed{f=\omega(g)\Rightarrow f=\Omega(g)}
\]

Nhưng chiều ngược lại không đúng.

### 6.1. Ví dụ cho thấy Big-O không kéo theo little-o

Với:

\[
f(n)=7n^2,\qquad g(n)=n^2
\]

ta có:

\[
f(n)=O(g(n))
\]

nhưng:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=7\ne0
\]

nên \(f\ne o(g)\). Thực tế \(f=\Theta(g)\).

### 6.2. Ví dụ cho thấy Big-Omega không kéo theo little-omega

Với cùng hai hàm:

\[
f(n)=7n^2,\qquad g(n)=n^2
\]

ta có \(f=\Omega(g)\), nhưng tỷ lệ bằng 7 chứ không tiến đến vô hạn. Vì vậy \(f\ne\omega(g)\).

### 6.3. Bảng so sánh tổng quát

| Ký hiệu | Tỷ lệ \(f(n)/g(n)\) | Ý nghĩa |
|---|---|---|
| \(f=O(g)\) | Bị chặn trên bởi một hằng số | Không tăng nhanh hơn \(g\) quá một hệ số cố định |
| \(f=\Omega(g)\) | Bị chặn dưới bởi một hằng số dương | Không nhỏ hơn \(g\) quá một hệ số cố định |
| \(f=\Theta(g)\) | Bị chặn trên và dưới bởi hằng số dương | Cùng cấp tăng trưởng |
| \(f=o(g)\) | Tiến về 0 | Tăng chậm hơn hẳn \(g\) |
| \(f=\omega(g)\) | Tiến đến \(+\infty\) | Tăng nhanh hơn hẳn \(g\) |

Một cách nhớ hữu ích:

- Chữ thường \(o\) và \(\omega\) nói về quan hệ nghiêm ngặt theo tỷ lệ.
- Chữ hoa \(O\) và \(\Omega\) chỉ yêu cầu tồn tại một hằng số chặn.
- \(\Theta\) kết hợp cận trên và cận dưới cùng cấp.

## 7. Phân loại bằng giới hạn tỷ lệ

Nếu giới hạn:

\[
L=\lim_{n\to\infty}\frac{f(n)}{g(n)}
\]

tồn tại, ta có thể phân loại nhanh:

| Giá trị giới hạn | Kết luận |
|---|---|
| \(L=0\) | \(f=o(g)\) |
| \(0<L<+\infty\) | \(f=\Theta(g)\) |
| \(L=+\infty\) | \(f=\omega(g)\) |

Ví dụ:

**Trường hợp 1:**

\[
\lim_{n\to\infty}\frac{n\log n}{n^2}
=\lim_{n\to\infty}\frac{\log n}{n}=0
\]

nên \(n\log n=o(n^2)\).

**Trường hợp 2:**

\[
\lim_{n\to\infty}\frac{4n^2+3n}{n^2}=4
\]

nên \(4n^2+3n=\Theta(n^2)\).

**Trường hợp 3:**

\[
\lim_{n\to\infty}\frac{n^3+2n}{n^2}
=\lim_{n\to\infty}\left(n+\frac2n\right)
=+\infty
\]

nên \(n^3+2n=\omega(n^2)\).

Nếu giới hạn không tồn tại hoặc không thuộc ba dạng trên, không thể dùng bảng này để kết luận. Ta cần quay lại định nghĩa hoặc tìm cận trực tiếp.

## 8. Khi giới hạn tỷ lệ không tồn tại

Một tỷ lệ không có giới hạn vẫn có thể cho biết một số quan hệ \(O\) hoặc \(\Omega\), nhưng không nhất thiết cho phép kết luận little-o hoặc little-omega.

Xét:

\[
f(n)=
\begin{cases}
n,&n\text{ chẵn}\\
2n,&n\text{ lẻ}
\end{cases},
\qquad g(n)=n
\]

Khi \(n\) chẵn, tỷ lệ \(f(n)/g(n)=1\); khi \(n\) lẻ, tỷ lệ bằng 2. Vì tỷ lệ không tiến về 0 và cũng không tiến đến vô hạn, ta có \(f\ne o(g)\) và \(f\ne\omega(g)\). Tuy nhiên:

\[
1\le\frac{f(n)}{g(n)}\le2
\]

với mọi \(n\), nên \(f=\Theta(g)\). Ví dụ này cho thấy \(\Theta\) không đòi hỏi tỷ lệ phải hội tụ đến một hằng số; chỉ cần tỷ lệ được chặn trên và dưới bởi các hằng số dương.

Một ví dụ khác:

\[
h(n)=
\begin{cases}
n^2,&n\text{ chẵn}\\
1,&n\text{ lẻ}
\end{cases}
,\qquad g(n)=n
\]

Tỷ lệ \(h/g\) bằng \(n\) trên chỉ số chẵn và bằng \(1/n\) trên chỉ số lẻ. Nó không bị chặn trên và cũng không bị chặn dưới bởi một hằng số dương. Do đó \(h\) không thuộc \(O(n)\), không thuộc \(\Omega(n)\), và cũng không thuộc \(o(n)\) hoặc \(\omega(n)\).

## 9. Các quy tắc đại số thường dùng

Các quy tắc sau giả sử các hàm không âm và các mẫu số liên quan dương khi \(n\) đủ lớn.

### 9.1. Đối ngẫu giữa little-o và little-omega

\[
\boxed{f=o(g)\iff g=\omega(f)}
\]

Theo định nghĩa lượng từ, quan hệ này vẫn đúng khi \(f\) có thể bằng 0 tại một số chỉ số: nếu \(f=o(g)\), thì với mọi \(c>0\), cuối cùng \(f(n)<g(n)/c\), tức \(g(n)>c f(n)\). Nếu \(f\) dương cuối cùng, ta cũng có thể nhìn trực tiếp qua tỷ lệ nghịch \(g/f\to+\infty\).

Cách hiểu: nếu \(f\) nhỏ hơn hẳn \(g\), thì \(g\) lớn hơn hẳn \(f\).

### 9.2. Quan hệ với Big-O và Big-Omega

\[
f=o(g)\Rightarrow f=O(g)
\]

\[
f=\omega(g)\Rightarrow f=\Omega(g)
\]

Ngược lại, \(f=O(g)\) không bảo đảm \(f=o(g)\), và \(f=\Omega(g)\) không bảo đảm \(f=\omega(g)\).

### 9.3. Tính bắc cầu

Nếu:

\[
f=o(g),\qquad g=o(h)
\]

thì:

\[
f=o(h)
\]

Thật vậy:

\[
\frac{f}{h}=\frac{f}{g}\cdot\frac{g}{h}\to0\cdot0=0
\]

Tương tự, nếu \(f=o(g)\) và \(g=O(h)\), thì \(f=o(h)\). Nếu \(f=O(g)\) và \(g=o(h)\), thì cũng có \(f=o(h)\).

Đối với little-omega, nếu \(f=\omega(g)\) và \(g=\omega(h)\), thì \(f=\omega(h)\), vì:

\[
\frac{f}{h}=\frac{f}{g}\cdot\frac{g}{h}\to+\infty
\]

### 9.4. Cộng các hàm little-o

Nếu:

\[
f=o(h),\qquad g=o(h)
\]

thì:

\[
f+g=o(h)
\]

Vì:

\[
\frac{f+g}{h}=\frac fh+\frac gh\to0+0=0
\]

Tổng hữu hạn của các hàm đều là little-o của cùng một hàm tham chiếu cũng có tính chất tương tự.

### 9.5. Nhân với hằng số

Với hằng số \(c\ge0\) cố định:

\[
f=o(g)\Rightarrow cf=o(g)
\]

nếu \(c\) hữu hạn. Hệ số hằng không thay đổi việc tỷ lệ có tiến về 0 hay không.

Tương tự, nếu \(f=\omega(g)\) và \(c>0\), thì \(cf=\omega(g)\).

### 9.6. Nâng lũy thừa dương

Nếu \(f,g\) dương cuối cùng, \(f=o(g)\) và \(\alpha>0\), thì:

\[
f^\alpha=o(g^\alpha)
\]

Vì:

\[
\frac{f^\alpha}{g^\alpha}
=\left(\frac fg\right)^\alpha\to0
\]

Tương tự, \(f=\omega(g)\) kéo theo \(f^\alpha=\omega(g^\alpha)\).

## 10. So sánh các họ hàm tăng trưởng

Các họ hàm thường gặp trong phân tích thuật toán có thứ tự tăng trưởng:

\[
1
\prec
\log n
\prec
n^\alpha
\prec
n^\beta
\prec
c^n
\prec
n!
\]

với \(0<\alpha<\beta\) và \(c>1\). Ký hiệu \(f\prec g\) trong sơ đồ này có nghĩa \(f=o(g)\).

Một số quan hệ tiêu biểu:

\[
\log n=o(n^\alpha)\quad(\alpha>0)
\]

\[
n^\alpha=o(n^\beta)\quad(0\le\alpha<\beta)
\]

\[
n^k=o(c^n)\quad(k\ge0,\ c>1)
\]

\[
c^n=o(n!)\quad(c>0\text{ cố định})
\]

Quan hệ cuối đúng vì:

\[
\frac{c^n}{n!}\to0
\]

Có thể thấy bằng tỷ lệ hai số hạng liên tiếp:

\[
\frac{c^{n+1}/(n+1)!}{c^n/n!}
=\frac{c}{n+1}\to0
\]

Từ một ngưỡng trở đi, tỷ lệ này nhỏ hơn một hằng số \(q<1\), nên dãy \(c^n/n!\) bị chặn bởi một cấp số nhân giảm và tiến về 0.

Sơ đồ tăng trưởng chỉ có ý nghĩa khi các tham số được cố định. Chẳng hạn, nếu \(k\) tăng theo \(n\), kết luận \(n^k=o(c^n)\) không còn tự động đúng.

## 11. Dùng quy tắc L'Hôpital khi so sánh hàm liên tục

Trong một số bài toán, ta có thể chuyển \(n\) thành biến thực \(x\) và xét giới hạn khi \(x\to\infty\). Nếu tỷ lệ có dạng vô định phù hợp, quy tắc L'Hôpital có thể giúp tính giới hạn.

Ví dụ:

\[
\lim_{x\to\infty}\frac{\ln x}{x^\alpha}
\]

là dạng \(\infty/\infty\). Lấy đạo hàm tử và mẫu:

\[
\lim_{x\to\infty}
\frac{1/x}{\alpha x^{\alpha-1}}
=
\lim_{x\to\infty}\frac1{\alpha x^\alpha}
=0
\]

Do đó:

\[
\ln n=o(n^\alpha)
\]

Quy tắc L'Hôpital chỉ được áp dụng khi thỏa các điều kiện của định lý: các hàm khả vi trên một lân cận thích hợp, mẫu có đạo hàm khác 0, và giới hạn của tỷ lệ đạo hàm tồn tại hoặc là vô hạn theo dạng được phép. Không nên dùng quy tắc này chỉ vì thấy một phân số có tử và mẫu cùng tăng.

Trong phân tích thuật toán, các chứng minh bằng bất đẳng thức thường dễ kiểm soát hơn và không cần mở rộng hàm rời rạc sang biến thực. L'Hôpital là một công cụ bổ sung khi biểu thức giới hạn phù hợp.

## 12. Ứng dụng trong phân tích thuật toán

Little-o và little-omega thường được dùng khi muốn đưa ra một tuyên bố nghiêm ngặt về hiệu quả hoặc mức tăng trưởng.

### 12.1. Chứng minh thuật toán tăng chậm hơn bậc hai

Giả sử một thuật toán có số phép toán:

\[
T(n)=12n\log n+4n
\]

Ta xét:

\[
\frac{T(n)}{n^2}
=\frac{12\log n}{n}+\frac4n
\to0
\]

Vậy:

\[
\boxed{T(n)=o(n^2)}
\]

Kết quả cho biết thuật toán có chi phí tăng chậm hơn hẳn \(n^2\). Ta cũng suy ra \(T(n)=O(n^2)\), nhưng little-o diễn đạt rõ hơn rằng không có hằng số dương cố định nào khiến \(T(n)\) duy trì tỷ lệ ít nhất bằng hằng số đó so với \(n^2\).

### 12.2. Chứng minh một chi phí tăng nhanh hơn \(n\log n\)

Giả sử:

\[
T(n)=n^{3/2}+n
\]

Khi đó:

\[
\frac{T(n)}{n\log n}
=\frac{\sqrt n}{\log n}+\frac1{\log n}
\to+\infty
\]

Do đó:

\[
\boxed{T(n)=\omega(n\log n)}
\]

Thuật toán tăng nhanh hơn hẳn \(n\log n\), dù vẫn có thể nằm dưới một cận lớn hơn như \(O(n^2)\).

### 12.3. So sánh hai thuật toán

Giả sử:

\[
T_A(n)=20n\log n+5n
\]

và:

\[
T_B(n)=n^{1.4}+100n
\]

Xét tỷ lệ:

\[
\frac{T_A(n)}{T_B(n)}
\]

Hạng chi phối ở tử là \(n\log n\), còn ở mẫu là \(n^{1.4}\). Vì:

\[
\frac{n\log n}{n^{1.4}}
=\frac{\log n}{n^{0.4}}\to0
\]

nên:

\[
T_A=o(T_B)
\]

Về mặt tăng trưởng tiệm cận, thuật toán A có chi phí nhỏ hơn hẳn thuật toán B. Điều này không bảo đảm A nhanh hơn với mọi kích thước đầu vào nhỏ, vì hằng số và chi phí triển khai vẫn có thể ảnh hưởng thực tế.

### 12.4. Đọc một phát biểu độ phức tạp

Nếu tài liệu nói:

\[
T(n)=o(n^2)
\]

ta hiểu rằng:

\[
\lim_{n\to\infty}\frac{T(n)}{n^2}=0
\]

Nếu tài liệu nói:

\[
T(n)=\omega(n\log n)
\]

ta hiểu rằng:

\[
\lim_{n\to\infty}\frac{T(n)}{n\log n}=+\infty
\]

Các phát biểu này so sánh hàm chi phí với một mốc cụ thể. Chúng không tự xác định một lớp độ phức tạp chính xác như \(O(n\log n)\) hoặc \(\Theta(n^2)\); cần thêm cận khác nếu muốn phân loại chặt hơn.

## 13. Quy trình chứng minh một quan hệ little-o hoặc little-omega

Khi cần chứng minh \(f=o(g)\) hoặc \(f=\omega(g)\), có thể làm theo trình tự:

1. **Xác định hai hàm:** ghi rõ \(f(n)\), \(g(n)\) và miền \(n\) đủ lớn.
2. **Kiểm tra mẫu số:** bảo đảm \(g(n)>0\) từ một ngưỡng trở đi.
3. **Lập tỷ lệ:** viết \(f(n)/g(n)\).
4. **Rút gọn biểu thức:** chia cho lũy thừa lớn nhất, tách các hạng tử hoặc lấy logarit nếu cần.
5. **Tính giới hạn:** tìm giới hạn khi \(n\to\infty\).
6. **Kết luận đúng ký hiệu:** giới hạn 0 cho little-o; giới hạn \(+\infty\) cho little-omega.
7. **Nếu giới hạn không tồn tại:** không kết luận vội; dùng định nghĩa lượng từ hoặc tìm cận riêng.
8. **Phân biệt với Big-O/Big-Omega:** một cận một phía không đủ để chứng minh quan hệ nghiêm ngặt.

Ví dụ, chứng minh:

\[
4n\log n+9n=o(n^{3/2})
\]

Ta chia cho \(n^{3/2}\):

\[
\frac{4n\log n+9n}{n^{3/2}}
=
\frac{4\log n}{\sqrt n}
+\frac9{\sqrt n}
\]

Cả hai hạng tử đều tiến về 0, nên giới hạn của tổng bằng 0. Do đó kết luận được quan hệ little-o.

## 14. Những lỗi thường gặp

1. **Nhầm \(o\) với \(O\):** \(f=O(g)\) chỉ yêu cầu một hằng số chặn trên; \(f=o(g)\) yêu cầu tỷ lệ tiến về 0.
2. **Nhầm \(\omega\) với \(\Omega\):** \(\Omega\) yêu cầu một cận dưới cố định; \(\omega\) yêu cầu tỷ lệ tiến đến vô hạn.
3. **Dùng một ví dụ hữu hạn để kết luận tiệm cận:** cần xét hành vi khi \(n\) tiến đến vô hạn.
4. **Quên điều kiện mẫu số dương:** tỷ lệ \(f/g\) cần được xác định từ một ngưỡng trở đi.
5. **Kết luận little-o từ việc \(f(n)<g(n)\):** nhỏ hơn tại mọi \(n\) chưa đủ; tỷ lệ phải tiến về 0.
6. **Kết luận little-omega từ việc \(f(n)>g(n)\):** lớn hơn tại mọi \(n\) chưa đủ; tỷ lệ phải tăng không giới hạn.
7. **Cho rằng little-omega phải là hàm mũ:** \(n^{3/2}=\omega(n\log n)\) là ví dụ tăng nhanh hơn nhưng vẫn là đa thức.
8. **Giả sử tỷ lệ không có giới hạn thì không thể so sánh:** vẫn có thể chứng minh \(O\), \(\Omega\), hoặc các quan hệ khác bằng cận trực tiếp.
9. **Bỏ qua hằng số và số hạng bậc thấp:** các thành phần này có thể ảnh hưởng giá trị thực tế nhưng thường không làm đổi quan hệ little-o/omega khi số hạng chi phối đã xác định.
10. **Dùng quy tắc giới hạn sai điều kiện:** L'Hôpital chỉ dùng được khi các điều kiện của định lý được thỏa mãn.

## 15. Bài tập tự kiểm tra

**Bài 1.** Xác định quan hệ giữa \(f(n)=4n+9\) và \(g(n)=n^2\).

**Đáp án:** 

\[
\lim_{n\to\infty}\frac{4n+9}{n^2}=0
\]

nên \(f=o(g)\).

**Bài 2.** Xác định quan hệ giữa \(f(n)=n^3+2n\) và \(g(n)=n^2\).

**Đáp án:**

\[
\lim_{n\to\infty}\frac{n^3+2n}{n^2}
=\lim_{n\to\infty}\left(n+\frac2n\right)
=+\infty
\]

nên \(f=\omega(g)\).

**Bài 3.** Có thể kết luận \(3n^2+5n=o(n^2)\) không?

**Đáp án:** Không. Tỷ lệ tiến đến 3, nên \(3n^2+5n=\Theta(n^2)\).

**Bài 4.** Chứng minh \(n\log n=o(n^{1.2})\).

**Gợi ý:** chia tỷ lệ cho \(n^{1.2}\), thu được \(\log n/n^{0.2}\), rồi dùng kết quả \(\log n=o(n^\alpha)\) với \(\alpha=0.2\).

**Bài 5.** Nếu \(f=o(g)\), có thể kết luận \(g=\omega(f)\) không?

**Đáp án:** Có, theo quan hệ đối ngẫu của hai ký hiệu, với các hàm dương cuối cùng.

## Kết luận

Ký hiệu little-o mô tả một hàm tăng chậm hơn hẳn hàm tham chiếu:

\[
f=o(g)
\iff
\lim_{n\to\infty}\frac{f(n)}{g(n)}=0
\]

Ký hiệu little-omega mô tả một hàm tăng nhanh hơn hẳn:

\[
f=\omega(g)
\iff
\lim_{n\to\infty}\frac{f(n)}{g(n)}=+\infty
\]

Chúng mạnh hơn các cận một phía \(O\) và \(\Omega\), còn \(\Theta\) mô tả hai hàm cùng cấp tăng trưởng. Các quan hệ này giúp chứng minh logarit nhỏ hơn mọi lũy thừa dương, đa thức nhỏ hơn hàm mũ, và so sánh chi phí thuật toán một cách nghiêm ngặt. Khi sử dụng, cần lập tỷ lệ, kiểm tra điều kiện miền và tính giới hạn hoặc chứng minh trực tiếp bằng định nghĩa; không nên suy luận chỉ từ việc một hàm lớn hơn hay nhỏ hơn hàm kia tại một số đầu vào.
