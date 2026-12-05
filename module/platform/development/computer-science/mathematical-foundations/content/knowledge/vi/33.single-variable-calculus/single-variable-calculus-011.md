# Tích phân suy rộng và điều kiện hội tụ

Tích phân xác định thông thường giả định hàm được xét trên một khoảng hữu hạn và đủ tốt để tích phân tồn tại. Trong nhiều bài toán, ta cần tính diện tích trên một khoảng kéo dài vô hạn, tổng ảnh hưởng của một tín hiệu trong thời gian không giới hạn, hoặc tích phân của hàm tăng vô hạn tại một điểm. Những trường hợp này được mô tả bằng **tích phân suy rộng**.

Tích phân suy rộng được định nghĩa thông qua giới hạn. Ta thay cận vô hạn bằng một cận hữu hạn rồi cho cận đó tiến ra vô cực; hoặc thay điểm kỳ dị bằng một điểm nằm trong miền xác định rồi tiến dần đến điểm kỳ dị. Tích phân chỉ hội tụ khi giới hạn tương ứng tồn tại và hữu hạn. Vì vậy, việc một nguyên hàm có biểu thức đẹp không đủ để kết luận tích phân suy rộng hội tụ.

Bài học thuộc chương **Giải tích một biến** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Module xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; người học rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học.

Sau bài học, người học có thể:

- Phân biệt tích phân xác định thông thường với tích phân suy rộng.
- Viết định nghĩa tích phân suy rộng loại một, loại hai và trường hợp kết hợp bằng giới hạn.
- Kiểm tra riêng từng phía khi khoảng tích phân có điểm kỳ dị bên trong.
- Phân biệt hội tụ, phân kỳ, hội tụ tuyệt đối và hội tụ có điều kiện.
- Dùng các tích phân chuẩn dạng \(p\) để xác định ngưỡng hội tụ ở vô cực và gần điểm kỳ dị.
- Áp dụng tiêu chuẩn so sánh trực tiếp, so sánh giới hạn và tiêu chuẩn Dirichlet.
- Nhận biết giá trị chính Cauchy và phân biệt nó với hội tụ của tích phân suy rộng thông thường.
- Phân tích các ví dụ có hàm phân thức, hàm logarit và hàm dao động.
- Liên hệ tích phân suy rộng với xác suất, kỳ vọng, tín hiệu và mô hình hóa trong khoa học máy tính.

## 1. Vì sao cần tích phân suy rộng?

Tích phân xác định:

\[
\int_a^b f(x)\,dx
\]

thường được xây dựng khi \(a,b\) hữu hạn và \(f\) liên tục hoặc thỏa điều kiện tích phân thích hợp trên \([a,b]\).

Có hai tình huống khiến cách viết này cần được mở rộng:

1. Khoảng lấy tích phân không bị chặn, chẳng hạn \([a,\infty)\).
2. Hàm không bị chặn tại một điểm trong hoặc ở biên của khoảng, chẳng hạn \(f(x)=1/\sqrt{x}\) khi \(x\to0^+\).

Ví dụ:

\[
\int_1^\infty \frac1{x^2}\,dx
\]

có cận trên vô hạn, còn:

\[
\int_0^1 \frac1{\sqrt{x}}\,dx
\]

có hàm tăng vô hạn khi \(x\to0^+\).

Ta không thay \(\infty\) bằng một số rồi xem kết quả là tích phân thông thường. Thay vào đó, ta định nghĩa tích phân thông qua giới hạn của các tích phân trên khoảng hữu hạn.

### 1.1. Hội tụ và phân kỳ

Một tích phân suy rộng **hội tụ** nếu giới hạn dùng để định nghĩa nó tồn tại và là một số thực hữu hạn.

Nếu giới hạn không tồn tại hoặc có độ lớn tiến ra vô cực, tích phân **phân kỳ**.

Ví dụ:

\[
\int_1^\infty\frac1{x^2}\,dx=1
\]

hội tụ, trong khi:

\[
\int_1^\infty\frac1x\,dx
\]

phân kỳ.

Cả hai hàm đều có nguyên hàm sơ cấp, nhưng hành vi tại vô cực khác nhau. Điều kiện hội tụ phải được kiểm tra bằng giới hạn.

## 2. Tích phân suy rộng loại một: khoảng vô hạn

Tích phân có ít nhất một cận vô hạn được gọi là tích phân suy rộng **loại một**.

### 2.1. Cận trên là vô cực

Định nghĩa:

\[
\boxed{
\int_a^\infty f(x)\,dx
=
\lim_{R\to\infty}\int_a^R f(x)\,dx
}
\]

nếu giới hạn bên phải tồn tại và hữu hạn.

Nếu giới hạn bằng \(L\), ta nói tích phân hội tụ và có giá trị \(L\). Nếu giới hạn không hữu hạn hoặc không tồn tại, tích phân phân kỳ.

**Ví dụ 1:**

\[
\int_1^\infty\frac1{x^2}\,dx.
\]

Ta tính trên khoảng hữu hạn:

\[
\begin{aligned}
\int_1^R x^{-2}\,dx
&=\left[-\frac1x\right]_1^R\\
&=1-\frac1R.
\end{aligned}
\]

Lấy giới hạn:

\[
\int_1^\infty\frac1{x^2}\,dx
=\lim_{R\to\infty}\left(1-\frac1R\right)=1.
\]

Vậy tích phân hội tụ.

**Ví dụ 2:**

\[
\int_1^\infty\frac1x\,dx.
\]

Ta có:

\[
\int_1^R\frac1x\,dx=\ln R.
\]

Vì:

\[
\lim_{R\to\infty}\ln R=+\infty,
\]

nên tích phân phân kỳ.

### 2.2. Cận dưới là âm vô cực

Định nghĩa:

\[
\boxed{
\int_{-\infty}^{b}f(x)\,dx
=
\lim_{A\to-\infty}\int_A^b f(x)\,dx.
}
\]

Tích phân hội tụ khi giới hạn hữu hạn.

Ví dụ:

\[
\int_{-\infty}^{0}e^x\,dx
=
\lim_{A\to-\infty}[e^x]_A^0
=
\lim_{A\to-\infty}(1-e^A)=1.
\]

### 2.3. Cả hai cận đều vô hạn

Với:

\[
\int_{-\infty}^{\infty}f(x)\,dx,
\]

ta phải chọn một điểm hữu hạn \(c\) và tách:

\[
\boxed{
\int_{-\infty}^{\infty}f(x)\,dx
=
\int_{-\infty}^{c}f(x)\,dx
+
\int_c^\infty f(x)\,dx.
}
\]

Tích phân trên toàn trục hội tụ khi **cả hai tích phân một phía đều hội tụ**.

Không được chỉ xét giới hạn đối xứng:

\[
\lim_{R\to\infty}\int_{-R}^{R}f(x)\,dx
\]

rồi kết luận tích phân suy rộng thông thường hội tụ. Hai phía có thể phân kỳ nhưng triệt tiêu nhau trong giới hạn đối xứng.

**Ví dụ:**

\[
\int_{-\infty}^{\infty}\frac1{1+x^2}\,dx.
\]

Tách tại 0:

\[
\int_{-\infty}^{0}\frac1{1+x^2}\,dx
+
\int_0^\infty\frac1{1+x^2}\,dx.
\]

Vì nguyên hàm là \(\arctan x\), mỗi phía bằng \(\pi/2\). Do đó:

\[
\boxed{
\int_{-\infty}^{\infty}\frac1{1+x^2}\,dx=\pi.
}
\]

## 3. Tích phân suy rộng loại hai: hàm không bị chặn

Tích phân suy rộng **loại hai** xuất hiện khi hàm không bị chặn tại một điểm hữu hạn, dù khoảng tích phân có thể hữu hạn.

### 3.1. Hàm không bị chặn tại cận phải

Nếu \(f\) liên tục trên \([a,b)\) nhưng không bị chặn khi \(x\to b^-\), ta định nghĩa:

\[
\boxed{
\int_a^b f(x)\,dx
=
\lim_{t\to b^-}\int_a^t f(x)\,dx.
}
\]

**Ví dụ 1:**

\[
\int_0^1\frac1{\sqrt{x}}\,dx.
\]

Ta thay cận dưới kỳ dị bằng \(\varepsilon>0\):

\[
\begin{aligned}
\int_\varepsilon^1x^{-1/2}\,dx
&=[2\sqrt{x}]_\varepsilon^1\\
&=2-2\sqrt{\varepsilon}.
\end{aligned}
\]

Do đó:

\[
\boxed{
\int_0^1\frac1{\sqrt{x}}\,dx
=\lim_{\varepsilon\to0^+}(2-2\sqrt{\varepsilon})=2.
}
\]

Hàm tăng vô hạn tại 0 nhưng tích phân vẫn hội tụ.

**Ví dụ 2:**

\[
\int_0^1\frac1x\,dx.
\]

Ta có:

\[
\int_\varepsilon^1\frac1x\,dx=-\ln\varepsilon.
\]

Khi \(\varepsilon\to0^+\), kết quả tiến ra \(+\infty\). Vì vậy tích phân phân kỳ.

### 3.2. Hàm không bị chặn tại cận trái

Nếu hàm không bị chặn khi \(x\to a^+\), ta dùng:

\[
\boxed{
\int_a^b f(x)\,dx
=
\lim_{t\to a^+}\int_t^b f(x)\,dx.
}
\]

Điểm kỳ dị ở cận trái phải được xử lý bằng giới hạn từ bên phải.

### 3.3. Điểm kỳ dị nằm bên trong khoảng

Nếu \(f\) không bị chặn tại \(c\in(a,b)\), ta phải tách:

\[
\boxed{
\int_a^b f(x)\,dx
=
\int_a^c f(x)\,dx+\int_c^b f(x)\,dx
}
\]

theo nghĩa suy rộng, trong đó:

\[
\int_a^c f(x)\,dx
=\lim_{t\to c^-}\int_a^t f(x)\,dx,
\]

\[
\int_c^b f(x)\,dx
=\lim_{t\to c^+}\int_t^b f(x)\,dx.
\]

Cả hai giới hạn phải tồn tại và hữu hạn.

**Ví dụ:**

\[
\int_{-1}^{1}\frac1{x^2}\,dx.
\]

Ta tách tại \(0\). Mỗi phía đều chứa tích phân dạng \(\int_\varepsilon^1x^{-2}\,dx\), có giới hạn \(+\infty\). Vì vậy tích phân phân kỳ.

### 3.4. Không cộng hai phía để che giấu phân kỳ

Với:

\[
\int_{-1}^{1}\frac1x\,dx,
\]

nếu tính riêng:

\[
\int_{-1}^{0}\frac1x\,dx=-\infty,
\qquad
\int_0^1\frac1x\,dx=+\infty.
\]

Hai tích phân một phía đều không hội tụ. Vì thế tích phân suy rộng thông thường không tồn tại.

Việc viết \(-\infty+\infty=0\) là không hợp lệ.

## 4. Trường hợp kết hợp

Một tích phân có thể đồng thời có cận vô hạn và điểm kỳ dị. Khi đó phải tách thành các phần và xử lý từng giới hạn.

Ví dụ:

\[
\int_0^\infty\frac1{\sqrt{x}(1+x)}\,dx.
\]

Hàm không bị chặn tại 0 và khoảng kéo dài đến vô cực. Ta tách tại một điểm hữu hạn, chẳng hạn 1:

\[
\int_0^1\frac1{\sqrt{x}(1+x)}\,dx
+
\int_1^\infty\frac1{\sqrt{x}(1+x)}\,dx.
\]

- Gần 0, hàm có cấp độ tương đương \(x^{-1/2}\), tích phân hội tụ vì số mũ \(1/2<1\).
- Khi \(x\to\infty\), hàm có cấp độ tương đương \(x^{-3/2}\), tích phân hội tụ vì số mũ \(3/2>1\).

Vậy tích phân kết hợp hội tụ. Việc tách miền giúp xác định đúng điều kiện ở mỗi đầu.

## 5. Tiêu chuẩn chuẩn: tích phân dạng p

Hai họ tích phân dạng lũy thừa cung cấp ngưỡng cơ bản để kiểm tra nhiều tích phân khác.

### 5.1. Tích phân ở vô cực

Xét:

\[
\int_1^\infty\frac1{x^p}\,dx.
\]

Với \(p\ne1\):

\[
\int_1^R x^{-p}\,dx
=
\frac{R^{1-p}-1}{1-p}.
\]

- Nếu \(p>1\), \(R^{1-p}\to0\), tích phân hội tụ.
- Nếu \(p<1\), \(R^{1-p}\to\infty\), tích phân phân kỳ.
- Nếu \(p=1\), tích phân bằng \(\ln R\), cũng phân kỳ.

Do đó:

\[
\boxed{
\int_1^\infty\frac1{x^p}\,dx
\text{ hội tụ khi và chỉ khi }p>1.
}
\]

Khi \(p>1\), giá trị là:

\[
\int_1^\infty x^{-p}\,dx=\frac1{p-1}.
\]

### 5.2. Tích phân gần điểm kỳ dị hữu hạn

Xét:

\[
\int_0^1\frac1{x^p}\,dx.
\]

Với \(p\ne1\):

\[
\int_\varepsilon^1x^{-p}\,dx
=
\frac{1-\varepsilon^{1-p}}{1-p}.
\]

- Nếu \(p<1\), \(\varepsilon^{1-p}\to0\), tích phân hội tụ.
- Nếu \(p>1\), \(\varepsilon^{1-p}\to\infty\), tích phân phân kỳ.
- Nếu \(p=1\), tích phân bằng \(-\ln\varepsilon\), phân kỳ.

Vì vậy:

\[
\boxed{
\int_0^1\frac1{x^p}\,dx
\text{ hội tụ khi và chỉ khi }p<1.
}
\]

Khi \(p<1\), giá trị là:

\[
\int_0^1x^{-p}\,dx=\frac1{1-p}.
\]

### 5.3. So sánh hai ngưỡng

| Vùng cần xét | Tích phân chuẩn | Điều kiện hội tụ |
|---|---|---|
| Khi \(x\to\infty\) | \(\int_1^\infty x^{-p}\,dx\) | \(p>1\) |
| Khi \(x\to0^+\) | \(\int_0^1 x^{-p}\,dx\) | \(p<1\) |
| Khi \(x\to c\) | \(\int |x-c|^{-p}\,dx\) gần \(c\) | \(p<1\) ở mỗi phía |

Một lỗi thường gặp là áp dụng cùng một ngưỡng cho cả vô cực và điểm kỳ dị hữu hạn. Ở vô cực cần \(p>1\), còn gần 0 cần \(p<1\).

## 6. Tiêu chuẩn so sánh trực tiếp

Tiêu chuẩn so sánh giúp suy ra hội tụ hoặc phân kỳ mà không cần tính nguyên hàm.

Giả sử \(f,g\) liên tục và không âm trên một khoảng đủ xa về phía vô cực.

### 6.1. So sánh để chứng minh hội tụ

Nếu:

\[
0\leq f(x)\leq g(x)
\]

và:

\[
\int_a^\infty g(x)\,dx
\]

hội tụ, thì:

\[
\boxed{\int_a^\infty f(x)\,dx\text{ hội tụ}.}
\]

Lý do: phần diện tích dưới \(f\) không vượt phần diện tích dưới \(g\), mà diện tích sau hữu hạn.

**Ví dụ:**

\[
\int_1^\infty\frac1{x^2+1}\,dx.
\]

Với \(x\geq1\):

\[
0\leq\frac1{x^2+1}\leq\frac1{x^2}.
\]

Mà:

\[
\int_1^\infty\frac1{x^2}\,dx
\]

hội tụ. Suy ra tích phân cần xét hội tụ.

### 6.2. So sánh để chứng minh phân kỳ

Nếu:

\[
0\leq g(x)\leq f(x)
\]

và:

\[
\int_a^\infty g(x)\,dx
\]

phân kỳ, thì:

\[
\boxed{\int_a^\infty f(x)\,dx\text{ phân kỳ}.}
\]

**Ví dụ:**

\[
\int_1^\infty\frac1{x+1}\,dx.
\]

Với \(x\geq1\):

\[
\frac1{x+1}\geq\frac1{2x}.
\]

Mà:

\[
\int_1^\infty\frac1{2x}\,dx
\]

phân kỳ. Do đó tích phân ban đầu cũng phân kỳ.

### 6.3. So sánh gần điểm kỳ dị

Cùng nguyên tắc được áp dụng khi \(x\to c\). Ví dụ, nếu với \(x\) đủ gần \(c\):

\[
0\leq f(x)\leq C|x-c|^{-p}
\]

với \(p<1\), thì tích phân của \(f\) gần \(c\) hội tụ.

Nếu:

\[
f(x)\geq C|x-c|^{-p}
\]

với \(p\geq1\), \(C>0\), thì tích phân không âm của \(f\) gần \(c\) phân kỳ.

## 7. Tiêu chuẩn so sánh giới hạn

Khi hai hàm có cùng cấp độ tăng hoặc giảm, ta có thể dùng tỉ số.

Giả sử \(f(x),g(x)>0\) khi \(x\) đủ lớn và:

\[
\lim_{x\to\infty}\frac{f(x)}{g(x)}=L,
\qquad 0<L<\infty.
\]

Khi đó:

\[
\boxed{
\int_a^\infty f(x)\,dx
\text{ và }
\int_a^\infty g(x)\,dx
\text{ cùng hội tụ hoặc cùng phân kỳ}.
}
\]

Ý tưởng là khi \(x\) đủ lớn, tỉ số \(f/g\) bị chặn trên và dưới bởi các hằng số dương. Vì vậy hai hàm có cùng hành vi hội tụ.

### 7.1. Ví dụ

Xét:

\[
\int_1^\infty\frac{3x+2}{x^3+1}\,dx.
\]

Chọn hàm so sánh:

\[
g(x)=\frac1{x^2}.
\]

Ta có:

\[
\lim_{x\to\infty}
\frac{(3x+2)/(x^3+1)}{1/x^2}
=
\lim_{x\to\infty}\frac{3x^3+2x^2}{x^3+1}=3.
\]

Giới hạn nằm trong \((0,\infty)\). Vì \(\int_1^\infty x^{-2}\,dx\) hội tụ, tích phân đã cho hội tụ.

### 7.2. Dùng tương đương tiệm cận

Nếu:

\[
f(x)\sim g(x)
\quad\text{khi }x\to\infty,
\]

nghĩa là \(f(x)/g(x)\to1\), thì hai hàm dương có cùng tính hội tụ ở vô cực.

Ví dụ:

\[
\frac{2x^2+1}{x^3+4x}
\sim\frac2x.
\]

Vì \(\int_1^\infty 2/x\,dx\) phân kỳ, tích phân của hàm bên trái cũng phân kỳ.

Cần áp dụng so sánh giới hạn cho các hàm không âm hoặc dương trong vùng đang xét. Với hàm đổi dấu, nên chuyển sang xét trị tuyệt đối hoặc dùng tiêu chuẩn phù hợp khác.

## 8. Tích phân có logarit

Khi hàm có logarit, ta có thể dùng phép đổi biến để đưa về tích phân dạng \(p\).

Xét:

\[
\int_e^\infty\frac1{x(\ln x)^p}\,dx.
\]

Đặt:

\[
u=\ln x,\qquad du=\frac{dx}{x}.
\]

Khi \(x=e\), \(u=1\); khi \(x\to\infty\), \(u\to\infty\). Do đó:

\[
\int_e^\infty\frac{dx}{x(\ln x)^p}
=
\int_1^\infty\frac{du}{u^p}.
\]

Theo tiêu chuẩn tích phân dạng \(p\):

\[
\boxed{
\int_e^\infty\frac{dx}{x(\ln x)^p}
\text{ hội tụ khi và chỉ khi }p>1.
}
\]

Ví dụ:

- \(p=2\): hội tụ.
- \(p=1\): phân kỳ.
- \(p=1/2\): phân kỳ.

Đây là ví dụ cho thấy các thừa số logarit có thể quyết định hành vi hội tụ khi tốc độ giảm của hàm nằm sát ngưỡng \(1/x\).

## 9. Hội tụ tuyệt đối và hội tụ có điều kiện

Với hàm có thể đổi dấu, việc xét tích phân có thêm một lớp phức tạp.

Tích phân:

\[
\int_a^\infty f(x)\,dx
\]

**hội tụ tuyệt đối** nếu:

\[
\boxed{
\int_a^\infty |f(x)|\,dx<\infty.
}
\]

Nếu tích phân có dấu hội tụ nhưng:

\[
\int_a^\infty |f(x)|\,dx
\]

phân kỳ, ta gọi đó là **hội tụ có điều kiện**.

### 9.1. Hội tụ tuyệt đối kéo theo hội tụ

Nếu \(\int_a^\infty|f(x)|\,dx\) hội tụ, thì \(\int_a^\infty f(x)\,dx\) cũng hội tụ.

Lý do:

\[
\left|\int_u^v f(x)\,dx\right|
\leq\int_u^v|f(x)|\,dx.
\]

Vì phần đuôi của tích phân trị tuyệt đối có thể làm nhỏ tùy ý, phần đuôi có dấu cũng làm nhỏ tùy ý. Theo tiêu chuẩn Cauchy, tích phân có dấu hội tụ.

Chiều ngược lại không đúng: tích phân có dấu có thể hội tụ nhờ sự triệt tiêu giữa các vùng dương và âm, trong khi tích phân trị tuyệt đối phân kỳ.

### 9.2. Ví dụ hội tụ tuyệt đối

Xét:

\[
\int_1^\infty\frac{\cos x}{x^2}\,dx.
\]

Ta có:

\[
\left|\frac{\cos x}{x^2}\right|
\leq\frac1{x^2}.
\]

Vì:

\[
\int_1^\infty\frac1{x^2}\,dx
\]

hội tụ, tiêu chuẩn so sánh cho biết:

\[
\int_1^\infty\frac{|\cos x|}{x^2}\,dx
\]

hội tụ. Do đó tích phân ban đầu hội tụ tuyệt đối.

### 9.3. Ví dụ hội tụ có điều kiện: \(\sin x/x\)

Xét:

\[
\int_1^\infty\frac{\sin x}{x}\,dx.
\]

Tích phân này hội tụ theo tiêu chuẩn Dirichlet ở phần tiếp theo. Tuy nhiên:

\[
\int_1^\infty\frac{|\sin x|}{x}\,dx
\]

phân kỳ. Vì vậy tích phân \(\int_1^\infty\sin x/x\,dx\) hội tụ có điều kiện.

Sự triệt tiêu giữa các vùng \(\sin x>0\) và \(\sin x<0\) giúp tích phân có dấu hội tụ, nhưng không đủ để làm tổng diện tích tuyệt đối hữu hạn.

## 10. Tiêu chuẩn Dirichlet cho tích phân

Tiêu chuẩn Dirichlet là công cụ quan trọng cho các tích phân dao động.

Giả sử:

1. \(F(x)=\int_a^x f(t)\,dt\) bị chặn trên \([a,\infty)\).
2. \(g(x)\) đơn điệu và tiến về 0 khi \(x\to\infty\).

Khi đó:

\[
\boxed{
\int_a^\infty f(x)g(x)\,dx
\text{ hội tụ}.
}
\]

Trực giác: các dao động của \(f\) tạo ra sự triệt tiêu, còn \(g\) giảm dần về 0 nên biên độ đóng góp ngày càng nhỏ.

### 10.1. Phác thảo chứng minh bằng tích phân từng phần

Đặt:

\[
F(x)=\int_a^x f(t)\,dt.
\]

Ta có \(F'(x)=f(x)\). Với \(R>a\):

\[
\int_a^R f(x)g(x)\,dx
=
F(R)g(R)-\int_a^R F(x)g'(x)\,dx
\]

vì \(F(a)=0\).

Do \(F\) bị chặn, tồn tại \(M\) sao cho \(|F(x)|\leq M\). Vì \(g\) đơn điệu và tiến về 0, tích phân của \(|g'|\) trên đuôi hữu hạn:

\[
\int_A^\infty |g'(x)|\,dx
\]

bằng độ giảm tổng cộng của \(g\), là hữu hạn. Đồng thời \(F(R)g(R)\to0\). Vì vậy phần đuôi của tích phân có giới hạn hữu hạn, suy ra tích phân hội tụ.

### 10.2. Áp dụng cho \(\sin x/x\)

Chọn:

\[
f(x)=\sin x,\qquad g(x)=\frac1x.
\]

Ta có:

\[
F(x)=\int_1^x\sin t\,dt
=\cos1-\cos x,
\]

nên \(F\) bị chặn. Hàm \(g(x)=1/x\) giảm đơn điệu và tiến về 0.

Theo tiêu chuẩn Dirichlet:

\[
\int_1^\infty\frac{\sin x}{x}\,dx
\]

hội tụ.

Như đã nêu, tích phân trị tuyệt đối phân kỳ. Đây là ví dụ điển hình của hội tụ có điều kiện.

## 11. Giá trị chính Cauchy không đồng nghĩa hội tụ

Với một số tích phân có điểm kỳ dị bên trong hoặc hai cận vô hạn, ta có thể xét **giá trị chính Cauchy** (Cauchy principal value). Đây là giới hạn đối xứng được định nghĩa theo một quy tắc riêng.

Ví dụ:

\[
\operatorname{PV}\int_{-1}^{1}\frac1x\,dx
=
\lim_{\varepsilon\to0^+}
\left(
\int_{-1}^{-\varepsilon}\frac1x\,dx
+
\int_{\varepsilon}^{1}\frac1x\,dx
\right)=0.
\]

Hai phần có giá trị đối nhau nên triệt tiêu trong giới hạn đối xứng.

Tuy nhiên, tích phân suy rộng thông thường:

\[
\int_{-1}^{1}\frac1x\,dx
\]

không hội tụ, vì hai tích phân một phía phân kỳ riêng rẽ.

Giá trị chính Cauchy hữu ích trong một số lĩnh vực như biến đổi Hilbert và phương trình tích phân, nhưng không được dùng thay cho định nghĩa hội tụ thông thường.

## 12. Các ví dụ tổng hợp

### 12.1. Hàm phân thức ở vô cực

Xét:

\[
\int_1^\infty\frac{2x+1}{x^3+2}\,dx.
\]

Khi \(x\to\infty\):

\[
\frac{2x+1}{x^3+2}\sim\frac2{x^2}.
\]

Tích phân chuẩn \(\int_1^\infty 2/x^2\,dx\) hội tụ. Theo so sánh giới hạn, tích phân ban đầu hội tụ.

### 12.2. Hàm logarit gần 0

Xét:

\[
\int_0^1|\ln x|\,dx.
\]

Vì \(\ln x\leq0\) trên \((0,1]\), ta có:

\[
\int_\varepsilon^1|\ln x|\,dx
=
\int_\varepsilon^1-\ln x\,dx.
\]

Một nguyên hàm là:

\[
-x\ln x+x.
\]

Do đó:

\[
\begin{aligned}
\int_0^1|\ln x|\,dx
&=\lim_{\varepsilon\to0^+}
[-x\ln x+x]_\varepsilon^1\\
&=1-\lim_{\varepsilon\to0^+}(-\varepsilon\ln\varepsilon+\varepsilon)\\
&=1.
\end{aligned}
\]

Tích phân hội tụ tuyệt đối. Dù \(|\ln x|\to\infty\) khi \(x\to0^+\), tốc độ tăng này đủ chậm để diện tích hữu hạn.

### 12.3. Một tích phân có cả hai đầu cần kiểm tra

Xét:

\[
\int_0^\infty\frac1{\sqrt{x}(1+x)}\,dx.
\]

Tách tại 1.

Gần 0:

\[
0\leq\frac1{\sqrt{x}(1+x)}
\leq\frac1{\sqrt{x}},
\]

mà \(\int_0^1x^{-1/2}\,dx\) hội tụ.

Ở vô cực, với \(x\geq1\):

\[
0\leq\frac1{\sqrt{x}(1+x)}
\leq\frac1{x^{3/2}},
\]

mà \(\int_1^\infty x^{-3/2}\,dx\) hội tụ.

Vậy tích phân ban đầu hội tụ. Cách chứng minh này không cần tìm nguyên hàm.

### 12.4. Hàm dao động có hệ số suy giảm

Xét:

\[
\int_1^\infty\frac{\cos x}{x}\,dx.
\]

Nguyên hàm không biểu diễn bằng hàm sơ cấp. Ta dùng Dirichlet:

- Nguyên hàm từng phần của \(\cos x\) là \(\sin x\), bị chặn.
- \(1/x\) giảm đơn điệu về 0.

Do đó tích phân hội tụ. Nhưng \(\int_1^\infty|\cos x|/x\,dx\) phân kỳ, nên đây là hội tụ có điều kiện.

## 13. Tiêu chuẩn Cauchy cho tích phân suy rộng

Một tích phân suy rộng hội tụ khi và chỉ khi phần đuôi của nó có thể làm nhỏ tùy ý.

Với tích phân ở vô cực, tiêu chuẩn Cauchy phát biểu:

\[
\boxed{
\forall\varepsilon>0,\ \exists A
\text{ sao cho }
\left|\int_u^v f(x)\,dx\right|<\varepsilon
}
\]

với mọi \(v>u\geq A\).

Ý nghĩa: sau một điểm đủ lớn, tích phân trên mọi khoảng con ở phần đuôi đều nhỏ hơn bất kỳ sai số cho trước.

Với điểm kỳ dị tại \(b\), ta dùng điều kiện tương tự: tồn tại \(\delta>0\) sao cho mọi đoạn đủ gần \(b\) có tích phân với độ lớn nhỏ hơn \(\varepsilon\), theo đúng một phía.

Tiêu chuẩn Cauchy là cơ sở lý thuyết để chứng minh hội tụ mà không cần biết trước giá trị tích phân.

### 13.1. Trường hợp hàm không âm

Nếu \(f(x)\geq0\), hàm:

\[
F(R)=\int_a^R f(x)\,dx
\]

không giảm theo \(R\). Vì vậy tích phân ở vô cực hội tụ khi và chỉ khi \(F(R)\) bị chặn trên.

Nếu tổng diện tích tích lũy không tăng vô hạn, giới hạn hữu hạn tồn tại. Nếu nó tăng không bị chặn, tích phân phân kỳ đến \(+\infty\).

Đối với hàm đổi dấu, tính đơn điệu này không còn đúng; cần dùng tiêu chuẩn Cauchy hoặc các tiêu chuẩn dành cho dao động.

## 14. Ứng dụng trong xác suất và khoa học máy tính

### 14.1. Chuẩn hóa hàm mật độ xác suất

Một biến ngẫu nhiên liên tục có mật độ \(f(x)\) phải thỏa:

\[
f(x)\geq0,\qquad
\int_{-\infty}^{\infty}f(x)\,dx=1.
\]

Tích phân trên toàn trục là tích phân suy rộng. Ta phải kiểm tra hội tụ và tính đúng giá trị chuẩn hóa.

Ví dụ, mật độ Cauchy chuẩn:

\[
f(x)=\frac1{\pi(1+x^2)}
\]

có:

\[
\int_{-\infty}^{\infty}f(x)\,dx=1.
\]

### 14.2. Kỳ vọng có thể vô hạn

Với biến ngẫu nhiên liên tục có mật độ \(f\), kỳ vọng khi tồn tại theo nghĩa tuyệt đối được viết:

\[
E[X]=\int_{-\infty}^{\infty}x f(x)\,dx.
\]

Để kỳ vọng hữu hạn theo nghĩa thông thường, cần:

\[
\int_{-\infty}^{\infty}|x|f(x)\,dx<\infty.
\]

Một mật độ có thể tích phân bằng 1 nhưng kỳ vọng không hữu hạn. Ví dụ, phân phối Cauchy chuẩn có mật độ tích phân được, nhưng kỳ vọng thông thường không tồn tại vì hai phần dương và âm phân kỳ riêng. Giá trị chính đối xứng bằng 0 không biến nó thành kỳ vọng tồn tại.

Điều này rất quan trọng khi dùng trung bình lý thuyết để mô tả độ trễ, thời gian chờ hoặc kích thước dữ liệu có đuôi nặng.

### 14.3. Tổng ảnh hưởng của tín hiệu theo thời gian

Trong xử lý tín hiệu, một đại lượng tích lũy trên khoảng thời gian vô hạn có thể được mô tả bằng:

\[
\int_0^\infty |s(t)|\,dt.
\]

Nếu tích phân này hữu hạn, tín hiệu khả tích tuyệt đối. Điều kiện đó thường thuận tiện cho việc phân tích biến đổi và đáp ứng hệ thống.

### 14.4. Biến đổi Laplace

Biến đổi Laplace của \(f\) được định nghĩa bởi:

\[
\mathcal L\{f\}(s)
=
\int_0^\infty e^{-st}f(t)\,dt.
\]

Đây là tích phân suy rộng do cận trên vô hạn. Miền giá trị \(s\) mà tích phân hội tụ phụ thuộc tốc độ tăng của \(f(t)\) và hệ số suy giảm \(e^{-st}\).

Ví dụ, với \(f(t)=1\) và \(s>0\):

\[
\mathcal L\{1\}(s)
=\int_0^\infty e^{-st}\,dt
=\frac1s.
\]

Tích phân hội tụ vì hàm mũ giảm đủ nhanh.

### 14.5. Đánh giá đuôi trong mô hình tính toán

Trong mô hình xác suất hoặc mô phỏng, ta có thể cần đánh giá đóng góp của những giá trị rất lớn. Nếu mật độ hoặc hàm trọng số giảm theo lũy thừa, tiêu chuẩn \(p\) giúp xác định liệu tổng ảnh hưởng kỳ vọng có hữu hạn hay không.

Chẳng hạn, một đuôi có dạng \(1/x^p\) có tích phân hữu hạn ở vô cực khi \(p>1\). Nếu cần tính kỳ vọng, còn phải xét thêm hệ số \(x\), khiến điều kiện hội tụ có thể thay đổi. Không nên suy ra kỳ vọng hữu hạn chỉ từ việc mật độ đã chuẩn hóa được.

## 15. Quy trình kiểm tra hội tụ

Khi gặp một tích phân suy rộng, hãy thực hiện theo thứ tự:

1. **Xác định nguyên nhân suy rộng.** Cận vô hạn, hàm không bị chặn hay cả hai?
2. **Tách các điểm cần kiểm tra.** Mỗi đầu vô hạn hoặc điểm kỳ dị phải có giới hạn riêng.
3. **Viết định nghĩa bằng giới hạn.** Không thay trực tiếp vô cực hoặc điểm kỳ dị vào nguyên hàm.
4. **Thử tính trực tiếp nếu thuận tiện.** Tìm nguyên hàm trên khoảng hữu hạn rồi lấy giới hạn.
5. **Nếu khó tính, chọn hàm so sánh.** Dùng \(1/x^p\), hàm logarit hoặc hàm mũ có hành vi tương tự.
6. **Với hàm đổi dấu, xét trị tuyệt đối trước.** Nếu tích phân trị tuyệt đối hội tụ thì tích phân gốc hội tụ tuyệt đối.
7. **Nếu có dao động, xem xét Dirichlet.** Kiểm tra nguyên hàm của một thừa số có bị chặn và thừa số còn lại có giảm về 0 hay không.
8. **Phân biệt giá trị chính Cauchy.** Không dùng giới hạn đối xứng thay cho các giới hạn một phía.
9. **Kết luận rõ.** Ghi hội tụ, phân kỳ, hội tụ tuyệt đối hay hội tụ có điều kiện; nếu hội tụ, nêu giá trị khi tính được.

## 16. Những lỗi thường gặp

**Thay trực tiếp \(\infty\) vào cận tích phân.** Vô cực không phải một số thực; phải định nghĩa tích phân bằng giới hạn.

**Dùng nguyên hàm để kết luận mà không lấy giới hạn.** Một nguyên hàm tồn tại không bảo đảm tích phân suy rộng hội tụ.

**Bỏ qua một phía tại điểm kỳ dị bên trong.** Cả giới hạn trái và phải phải hội tụ riêng.

**Cộng hai phần phân kỳ để nhận một kết quả hữu hạn.** Biểu thức \(+\infty-\infty\) không xác định; không được dùng triệt tiêu hình thức.

**Nhầm giá trị chính Cauchy với tích phân suy rộng thông thường.** Giá trị chính có quy tắc lấy giới hạn đối xứng riêng và có thể tồn tại dù tích phân thông thường phân kỳ.

**Dùng sai ngưỡng của tích phân \(p\).** Ở vô cực cần \(p>1\); gần điểm kỳ dị hữu hạn với \(x^{-p}\) cần \(p<1\).

**Dùng tiêu chuẩn so sánh cho hàm đổi dấu mà không xét trị tuyệt đối.** Các tiêu chuẩn so sánh trực tiếp cơ bản yêu cầu hàm không âm; với hàm đổi dấu nên xét \(|f|\) hoặc dùng tiêu chuẩn dao động.

**Cho rằng hàm không bị chặn thì tích phân luôn phân kỳ.** Ví dụ \(\int_0^1x^{-1/2}\,dx=2\) hội tụ.

**Cho rằng tích phân có dấu hội tụ thì tích phân trị tuyệt đối cũng hội tụ.** \(\int_1^\infty\sin x/x\,dx\) hội tụ có điều kiện nhưng tích phân trị tuyệt đối phân kỳ.

**Dùng một phép so sánh không đúng hướng.** Muốn chứng minh hội tụ, cần chặn hàm cần xét bằng một hàm lớn hơn có tích phân hội tụ. Muốn chứng minh phân kỳ, cần chặn dưới bằng một hàm nhỏ hơn có tích phân phân kỳ.

**Chỉ kiểm tra một điểm trong tích phân kết hợp.** Cần kiểm tra từng đầu và từng điểm kỳ dị; chỉ một phần phân kỳ cũng làm toàn bộ tích phân không hội tụ.

**Dựa vào tính toán số trên một cận lớn để kết luận hội tụ.** Một tích phân có thể tăng rất chậm; giá trị gần ổn định trên một đoạn hữu hạn không thay thế được chứng minh giới hạn.

## 17. Bài tập tự kiểm tra

**Bài 1 — Cận vô hạn.** Tính và kết luận hội tụ hay phân kỳ:

\[
\int_1^\infty\frac1{x^3}\,dx.
\]

**Bài 2 — Ngưỡng p ở vô cực.** Với giá trị nào của \(p\), tích phân \(\int_1^\infty x^{-p}\,dx\) hội tụ?

**Bài 3 — Điểm kỳ dị ở cận.** Tính:

\[
\int_0^1\frac1{\sqrt[3]{x}}\,dx.
\]

**Bài 4 — Ngưỡng p gần 0.** Với giá trị nào của \(p\), tích phân \(\int_0^1x^{-p}\,dx\) hội tụ?

**Bài 5 — So sánh trực tiếp.** Chứng minh:

\[
\int_1^\infty\frac1{x^2+3}\,dx
\]

hội tụ.

**Bài 6 — So sánh giới hạn.** Xét hội tụ của:

\[
\int_1^\infty\frac{5x^2+1}{x^3+2x}\,dx.
\]

**Bài 7 — Logarit.** Với giá trị nào của \(p\), tích phân:

\[
\int_e^\infty\frac{dx}{x(\ln x)^p}
\]

hội tụ?

**Bài 8 — Hàm log gần 0.** Tính:

\[
\int_0^1-\ln x\,dx.
\]

**Bài 9 — Hàm đổi dấu.** Giải thích vì sao:

\[
\int_1^\infty\frac{\cos x}{x^2}\,dx
\]

hội tụ tuyệt đối.

**Bài 10 — Dirichlet.** Dùng tiêu chuẩn Dirichlet để kết luận về:

\[
\int_1^\infty\frac{\sin(2x)}x\,dx.
\]

**Bài 11 — Giá trị chính Cauchy.** Vì sao giá trị chính Cauchy của \(\int_{-1}^{1}1/x\,dx\) bằng 0 nhưng tích phân suy rộng thông thường phân kỳ?

**Bài 12 — Tích phân kết hợp.** Xét hội tụ của:

\[
\int_0^\infty\frac1{\sqrt{x}(1+x)}\,dx
\]

bằng cách tách tại \(x=1\) và dùng so sánh.

**Đáp án gợi ý:**

1. \(\int_1^R x^{-3}dx=\frac12-\frac1{2R^2}\), nên tích phân hội tụ và bằng \(1/2\).
2. Hội tụ khi và chỉ khi \(p>1\).
3. \(\int_0^1x^{-1/3}dx=\left[\frac32x^{2/3}\right]_0^1=3/2\), hội tụ.
4. Hội tụ khi và chỉ khi \(p<1\).
5. Với \(x\geq1\), \(0\leq1/(x^2+3)\leq1/x^2\); tích phân so sánh hội tụ.
6. Tỉ số với \(1/x\) tiến tới 5. Vì \(\int_1^\infty1/x\,dx\) phân kỳ, tích phân đã cho phân kỳ.
7. Đổi biến \(u=\ln x\) đưa về \(\int_1^\infty u^{-p}du\); hội tụ khi và chỉ khi \(p>1\).
8. Một nguyên hàm là \(-x\ln x+x\); giới hạn tại 0 bằng 0, nên giá trị tích phân là 1.
9. \(0\leq|\cos x|/x^2\leq1/x^2\), và tích phân của \(1/x^2\) hội tụ; do đó hội tụ tuyệt đối.
10. Chọn \(f(x)=\sin(2x)\), có nguyên hàm \(-\cos(2x)/2\) bị chặn; \(g(x)=1/x\) giảm về 0. Tích phân hội tụ theo Dirichlet.
11. Hai tích phân một phía lần lượt phân kỳ đến \(-\infty\) và \(+\infty\). Giới hạn đối xứng triệt tiêu nhưng không làm từng giới hạn một phía hữu hạn.
12. Trên \((0,1]\), hàm không vượt \(x^{-1/2}\); trên \([1,\infty)\), hàm không vượt \(x^{-3/2}\). Cả hai tích phân so sánh đều hội tụ, nên tích phân kết hợp hội tụ.

## 18. Kết luận học tập

Tích phân suy rộng được định nghĩa bằng giới hạn khi khoảng tích phân kéo dài đến vô cực hoặc khi hàm không bị chặn tại một điểm. Mỗi cận vô hạn và mỗi điểm kỳ dị phải được xử lý bằng giới hạn riêng; tích phân chỉ hội tụ nếu mọi giới hạn cần thiết đều hữu hạn.

Các tích phân dạng \(p\) cho hai ngưỡng quan trọng:

\[
\int_1^\infty x^{-p}\,dx
\text{ hội tụ khi }p>1,
\]

\[
\int_0^1x^{-p}\,dx
\text{ hội tụ khi }p<1.
\]

Tiêu chuẩn so sánh và so sánh giới hạn giúp chuyển bài toán khó về các dạng chuẩn. Với hàm đổi dấu, hội tụ tuyệt đối bảo đảm hội tụ; khi có dao động, tiêu chuẩn Dirichlet có thể chứng minh hội tụ có điều kiện. Giá trị chính Cauchy là một khái niệm riêng và không thay thế hội tụ thông thường.

Trong xác suất, xử lý tín hiệu và mô hình hóa hệ thống, tích phân suy rộng giúp kiểm tra chuẩn hóa mật độ, sự tồn tại của kỳ vọng, tổng ảnh hưởng trên thời gian vô hạn và hành vi của các đuôi phân phối. Khi giải bài toán, hãy xác định đúng điểm cần lấy giới hạn, chọn tiêu chuẩn phù hợp và phân biệt rõ hội tụ với việc một biểu thức nguyên hàm có vẻ hữu hạn.
