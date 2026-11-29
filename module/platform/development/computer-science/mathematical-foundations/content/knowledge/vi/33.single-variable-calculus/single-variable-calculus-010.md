# Định lý cơ bản của giải tích

Đạo hàm đo tốc độ thay đổi cục bộ. Tích phân cộng dồn các đóng góp trên một khoảng. **Định lý cơ bản của giải tích** nối hai phép toán này: tốc độ thay đổi của một đại lượng tích lũy trả lại hàm đang được tích lũy, còn tích phân của một đạo hàm trả lại mức thay đổi của đại lượng ban đầu.

Mối liên hệ đó giải thích vì sao có thể tính nhiều tích phân xác định bằng cách tìm nguyên hàm rồi lấy hiệu hai giá trị tại cận. Nó cũng cho phép khảo sát một hàm được định nghĩa bằng tích phân mà không cần viết được công thức nguyên hàm đơn giản.

Bài học trình bày phiên bản cơ bản cho hàm thực liên tục trên một đoạn và tích phân Riemann. Các điều kiện về miền, tính liên tục và điểm kỳ dị sẽ được giữ rõ khi áp dụng.

## 1. Hai phép toán trước khi được nối với nhau

### 1.1. Đạo hàm

Đạo hàm của \(G\) tại \(x\) là giới hạn:

\[
G'(x)=\lim_{h\to0}\frac{G(x+h)-G(x)}h,
\]

nếu giới hạn tồn tại hữu hạn. Nó mô tả tốc độ biến thiên của \(G\) theo đầu vào.

### 1.2. Tích phân xác định

Tích phân:

\[
\int_a^b f(t)\,dt
\]

mô tả một giới hạn của các tổng có dạng:

\[
\sum_i f(\xi_i)\Delta t_i.
\]

Khi \(f\ge0\) và \(a<b\), có thể diễn giải nó là diện tích dưới đồ thị. Khi \(f\) đổi dấu, các phần phía dưới trục được tính với dấu âm.

Các quy ước về hướng:

\[
\int_a^a f(t)\,dt=0,
\qquad
\int_b^a f(t)\,dt=-\int_a^b f(t)\,dt.
\]

Tính cộng theo khoảng cho:

\[
\int_a^c f(t)\,dt+\int_c^b f(t)\,dt
=\int_a^b f(t)\,dt
\]

khi các tích phân được xác định thích hợp.

Từ định nghĩa ban đầu, một phép toán là giới hạn của tỷ số thay đổi, còn phép kia là giới hạn của tổng tích lũy. Việc chúng liên hệ như những phép toán ngược nhau cần một định lý, không chỉ một trực giác hình học.

## 2. Hàm tích lũy với cận trên thay đổi

Cho \(f\) liên tục trên \([a,b]\), \(a<b\). Định nghĩa:

\[
\boxed{F(x)=\int_a^x f(t)\,dt,
\qquad x\in[a,b].}
\]

Ở đây \(x\) là đầu vào của hàm mới, còn \(t\) chỉ là biến lấy tích phân. Có thể đổi tên biến đó:

\[
\int_a^x f(t)\,dt=\int_a^x f(u)\,du.
\]

Khi \(x\) thay đổi, phần khoảng được tích lũy thay đổi. Hàm \(F\) được gọi là hàm tích lũy lấy mốc tại \(a\), và luôn thỏa \(F(a)=0\).

### Ví dụ một hàm hằng

Nếu \(f(t)=3\), thì:

\[
F(x)=\int_a^x3\,dt=3(x-a).
\]

Tăng cận trên một lượng \(h\) làm tích lũy tăng đúng \(3h\), nên \(F'(x)=3=f(x)\).

### Ví dụ có dấu

Nếu \(f(t)\) âm trên một khoảng, mở rộng cận trên trong khoảng đó có thể làm \(F\) giảm. Hàm tích lũy không nhất thiết luôn tăng; dấu của hàm được tích lũy quyết định chiều biến thiên.

## 3. Phần thứ nhất: đạo hàm của hàm tích lũy

**Định lý:** Nếu \(f\) liên tục trên \([a,b]\) và:

\[
F(x)=\int_a^x f(t)\,dt,
\]

thì \(F\) liên tục trên \([a,b]\), khả vi trên \((a,b)\), và:

\[
\boxed{F'(x)=f(x),\qquad a<x<b.}
\]

Tại đầu mút, các phiên bản đạo hàm một phía tương ứng cũng cho giá trị \(f(a)\), \(f(b)\).

Điều này nói rằng tích lũy một tốc độ rồi lấy đạo hàm sẽ thu lại tốc độ đó. Nó đồng thời chứng minh mọi hàm liên tục trên một khoảng đều có nguyên hàm trên khoảng ấy.

### 3.1. Chứng minh qua tốc độ trung bình trên một đoạn nhỏ

Với \(x,x+h\in[a,b]\), tính cộng của tích phân cho:

\[
F(x+h)-F(x)=\int_x^{x+h}f(t)\,dt.
\]

Do đó:

\[
\frac{F(x+h)-F(x)}h
=\frac1h\int_x^{x+h}f(t)\,dt.
\]

Vế phải là giá trị trung bình của \(f\) trên đoạn nhỏ giữa \(x\) và \(x+h\), với quy ước hướng tích phân đã nêu.

Trừ \(f(x)\):

\[
\frac{F(x+h)-F(x)}h-f(x)
=\frac1h\int_x^{x+h}[f(t)-f(x)]\,dt.
\]

Vì \(f\) liên tục tại \(x\), với mỗi \(\varepsilon>0\), khi \(|h|\) đủ nhỏ thì mọi \(t\) nằm giữa \(x\) và \(x+h\) đều thỏa:

\[
|f(t)-f(x)|<\varepsilon.
\]

Suy ra:

\[
\left|\frac1h\int_x^{x+h}[f(t)-f(x)]\,dt\right|
\le\frac{\varepsilon|h|}{|h|}=\varepsilon.
\]

Lập luận áp dụng cho cả \(h>0\) và \(h<0\). Giới hạn thương sai phân vì vậy bằng \(f(x)\).

### 3.2. Vì sao hàm tích lũy liên tục?

Hàm \(f\) liên tục trên đoạn nên bị chặn: có \(M\) sao cho \(|f(t)|\le M\). Với \(x,y\in[a,b]\):

\[
|F(y)-F(x)|
=\left|\int_x^y f(t)\,dt\right|
\le M|y-x|.
\]

Vì vậy \(y\to x\) kéo theo \(F(y)\to F(x)\), kể cả khi xét một phía tại đầu mút.

## 4. Nguyên hàm và hằng số tích phân

Một hàm \(G\) là nguyên hàm của \(f\) trên một khoảng nếu:

\[
G'(x)=f(x)
\]

trên khoảng đó.

Nếu \(G\) là một nguyên hàm thì \(G+C\) cũng là nguyên hàm, vì đạo hàm hằng số bằng 0. Ngược lại, hai nguyên hàm của cùng một hàm trên một khoảng chỉ khác nhau bởi một hằng số: hiệu của chúng có đạo hàm bằng 0 nên là hàm hằng.

Ký hiệu tích phân bất định:

\[
\int f(x)\,dx=G(x)+C
\]

mô tả họ nguyên hàm, không phải một số duy nhất.

Trong khi đó:

\[
\int_a^b f(x)\,dx
\]

là một số khi \(a,b\) đã cố định và tích phân tồn tại.

Hàm tích lũy \(F(x)=\int_a^x f(t)\,dt\) là nguyên hàm cụ thể được chọn bởi điều kiện \(F(a)=0\).

## 5. Phần thứ hai: công thức Newton–Leibniz

**Định lý:** Cho \(f\) liên tục trên \([a,b]\). Nếu \(G\) liên tục trên \([a,b]\), khả vi trên \((a,b)\) và \(G'(x)=f(x)\) ở phần trong, thì:

\[
\boxed{\int_a^b f(x)\,dx=G(b)-G(a).}
\]

Trong những bài tính cơ bản, \(G\) chính là một nguyên hàm được xác định liên tục tới hai cận. Công thức thường được viết gọn:

\[
\int_a^b f(x)\,dx=[G(x)]_a^b.
\]

Ký hiệu ngoặc này nghĩa là **giá trị ở cận trên trừ giá trị ở cận dưới**.

### 5.1. Suy ra từ phần thứ nhất

Đặt:

\[
F(x)=\int_a^x f(t)\,dt.
\]

Phần thứ nhất cho \(F'=f\), nên:

\[
(G-F)'=0
\]

trên \((a,b)\). Hiệu \(G-F\) liên tục trên đoạn và có đạo hàm bằng 0 ở phần trong, vì vậy là hằng số.

Tại \(a\), \(F(a)=0\), nên hằng số đó là \(G(a)\). Do đó:

\[
F(b)=G(b)-G(a).
\]

Vế trái chính là tích phân cần tính.

### 5.2. Vì sao hằng số nguyên hàm không ảnh hưởng?

Nếu chọn \(G+C\), hiệu tại hai cận là:

\[
[G(b)+C]-[G(a)+C]=G(b)-G(a).
\]

Vì vậy tích phân xác định không cần thêm một hằng số \(+C\) vào kết quả cuối cùng. Hằng số chỉ xuất hiện khi mô tả họ nguyên hàm hoặc khi xác định một đại lượng ban đầu chưa biết.

## 6. Hai phép toán ngược nhau theo nghĩa nào?

Đặt phép tích lũy lấy mốc \(a\):

\[
(I_af)(x)=\int_a^x f(t)\,dt.
\]

Với những điều kiện liên tục và khả vi phù hợp:

\[
\boxed{\frac{d}{dx}(I_af)(x)=f(x),}
\]

nhưng theo chiều ngược lại:

\[
\boxed{\int_a^x G'(t)\,dt=G(x)-G(a).}
\]

Ta thu lại \(G\) **trừ giá trị ban đầu**, không tự thu lại đúng \(G\). Đạo hàm đã loại mất hằng số, nên cần một điều kiện ban đầu để khôi phục nó.

| Phép thực hiện | Kết quả |
|---|---|
| Tích lũy \(f\) từ \(a\), rồi đạo hàm | \(f(x)\) |
| Đạo hàm \(G\), rồi tích lũy từ \(a\) tới \(x\) | \(G(x)-G(a)\) |
| Biết \(G'\) và \(G(a)\) | Khôi phục \(G(x)=G(a)+\int_a^xG'(t)\,dt\) |

Đây là ý nghĩa chính xác của việc đạo hàm và tích phân liên hệ như phép toán ngược, trong phạm vi giả thiết đang xét.

## 7. Tính tích phân xác định bằng nguyên hàm

### 7.1. Ví dụ đa thức

Tính:

\[
\int_1^3(2x+1)\,dx.
\]

Hàm liên tục trên \([1,3]\), có nguyên hàm \(G(x)=x^2+x\). Vì vậy:

\[
\int_1^3(2x+1)\,dx
=[x^2+x]_1^3
=(9+3)-(1+1)=10.
\]

Không cần tính trực tiếp giới hạn của tổng Riemann cho từng bài đa thức sau khi đã có định lý.

### 7.2. Ví dụ lượng giác

Với góc tính bằng radian:

\[
\int_0^\pi\sin x\,dx
=[-\cos x]_0^\pi
=1-(-1)=2.
\]

### 7.3. Đảo cận

\[
\int_3^1(2x+1)\,dx
=[x^2+x]_3^1=2-12=-10.
\]

Dấu âm phản ánh hướng lấy tích phân. Không đổi thành số dương chỉ vì đang hình dung một vùng hình học.

### 7.4. Quy trình áp dụng

1. Kiểm tra miền của hàm trên toàn khoảng giữa hai cận.
2. Xác nhận điều kiện của phiên bản định lý đang dùng.
3. Tìm một nguyên hàm đúng trên khoảng phù hợp.
4. Thay cận trên, trừ giá trị ở cận dưới bằng dấu ngoặc rõ ràng.
5. Kiểm tra dấu, đơn vị và độ lớn có phù hợp với mô hình không.

## 8. Đạo hàm khi cận tích phân là một hàm

Cho \(f\) liên tục và \(g\) khả vi, với các giá trị \(g(x)\) nằm trong khoảng mà tích phân được xác định. Đặt:

\[
H(x)=\int_a^{g(x)}f(t)\,dt.
\]

Nếu \(F(u)=\int_a^u f(t)\,dt\), thì \(H=F\circ g\). Dùng phần thứ nhất cùng quy tắc dây chuyền:

\[
\boxed{H'(x)=f(g(x))g'(x).}
\]

Không chỉ thay \(t\) bằng \(g(x)\); còn phải nhân tốc độ thay đổi của cận.

### Ví dụ cận x bình phương

\[
H(x)=\int_0^{x^2}e^{-t^2}\,dt.
\]

Hàm dưới tích phân liên tục trên mọi số thực, nên:

\[
\boxed{H'(x)=e^{-x^4}\cdot2x.}
\]

Không cần tìm một công thức nguyên hàm sơ cấp để tính đạo hàm này.

### 8.1. Cận dưới thay đổi

Vì \(\int_{g(x)}^a f=-\int_a^{g(x)}f\), ta có:

\[
\boxed{\frac{d}{dx}\int_{g(x)}^a f(t)\,dt
=-f(g(x))g'(x).}
\]

Dấu trừ xuất phát từ việc đổi hướng tích phân.

### 8.2. Cả hai cận thay đổi

Với \(u,v\) khả vi và \(f\) liên tục trên một khoảng chứa các cận liên quan:

\[
\boxed{\frac{d}{dx}\int_{u(x)}^{v(x)}f(t)\,dt
=f(v(x))v'(x)-f(u(x))u'(x).}
\]

Có thể suy ra bằng cách viết tích phân thành hiệu hai hàm tích lũy có cùng một mốc cố định. Công thức vẫn dùng được khi thứ tự hai cận đổi, nhờ quy ước tích phân có hướng.

Ví dụ:

\[
J(x)=\int_x^{2x}(1+t^2)\,dt
\]

cho:

\[
J'(x)=2(1+4x^2)-(1+x^2)=1+7x^2.
\]

Có thể đối chiếu bằng \(J(x)=x+7x^3/3\).

### 8.3. Không bỏ qua sự phụ thuộc tham số trong biểu thức dưới tích phân

Các công thức vừa nêu giả sử hàm dưới tích phân là \(f(t)\), không phụ thuộc thêm vào \(x\). Nếu \(x\) còn xuất hiện trong biểu thức, chỉ tính phần do cận sẽ bị thiếu.

Ví dụ:

\[
K(x)=\int_0^x xt\,dt
=x\int_0^x t\,dt=\frac{x^3}{2}.
\]

Do đó \(K'(x)=3x^2/2\), không phải chỉ \(x^2\) thu được khi thay cận vào \(xt\). Có hai nguồn thay đổi: cận và chính hàm dưới tích phân. Các quy tắc tổng quát cho tích phân có tham số cần xử lý cả hai nguồn đó.

## 9. Khảo sát một hàm tích lũy không cần tính nguyên hàm

Xét:

\[
F(x)=\int_0^x e^{-t^2}\,dt,
\qquad x\in\mathbb R.
\]

Với mỗi \(x\) hữu hạn, hàm dưới tích phân liên tục trên đoạn nối 0 và \(x\), nên tích phân được xác định. Định lý cho:

\[
F'(x)=e^{-x^2}>0.
\]

Do đó \(F\) tăng nghiêm ngặt trên \(\mathbb R\), có \(F(0)=0\), và tiếp tuyến tại 0 là \(y=x\).

Lấy đạo hàm thêm một lần:

\[
F''(x)=-2xe^{-x^2}.
\]

Vì vậy \(F\) cong lên khi \(x<0\), cong xuống khi \(x>0\), với sự đổi chiều cong tại 0.

Hàm dưới tích phân là hàm chẵn, nên đổi biến hoặc dùng đối xứng khoảng cho \(F(-x)=-F(x)\). Ta đã tìm được nhiều thông tin về đồ thị dù chưa viết \(F\) thành một công thức nguyên hàm quen thuộc.

### 9.1. Tốc độ tích lũy và cực trị

Tổng quát, nếu \(A(x)=\int_a^x f(t)\,dt\), thì:

- \(f>0\) trên một khoảng làm \(A\) tăng trên khoảng đó.
- \(f<0\) làm \(A\) giảm.
- Nếu \(f\) đổi dấu từ âm sang dương tại một điểm và thỏa điều kiện liên tục cần thiết, hàm tích lũy có cực tiểu tại đó.

Ví dụ \(A(x)=\int_0^x(t-2)\,dt\) có \(A'(x)=x-2\), nên đạt giá trị nhỏ nhất tại \(x=2\). Không cần nhầm điều kiện \(f(x)=0\) với điều kiện \(A(x)=0\).

## 10. Tích phân tốc độ: mức thay đổi và tổng quãng đường

Nếu \(s\) là vị trí và \(v=s'\) là vận tốc liên tục trên \([a,b]\), phần thứ hai cho:

\[
\boxed{s(b)-s(a)=\int_a^b v(t)\,dt.}
\]

Đây là độ dời có dấu. Tổng quãng đường trong mô hình một chiều là:

\[
\boxed{\int_a^b|v(t)|\,dt.}
\]

Hai đại lượng không giống nhau khi vật đổi chiều.

### Ví dụ đổi chiều chuyển động

Giả sử \(v(t)=2t-3\), với \(0\le t\le3\), thời gian tính bằng giây và vận tốc bằng mét trên giây.

Độ dời:

\[
\int_0^3(2t-3)\,dt
=[t^2-3t]_0^3=0.
\]

Vận tốc đổi dấu tại \(t=3/2\). Quãng đường:

\[
\begin{aligned}
\int_0^3|2t-3|\,dt
&=\int_0^{3/2}(3-2t)\,dt
+\int_{3/2}^3(2t-3)\,dt\\
&=\frac94+\frac94=\frac92\text{ mét}.
\end{aligned}
\]

Vật trở về vị trí ban đầu nhưng đã đi được 4.5 mét. Một tích phân có dấu bằng 0 không đồng nghĩa không có hoạt động tích lũy theo độ lớn.

## 11. Điều kiện liên tục và trường hợp không áp dụng trực tiếp

Giả thiết liên tục bảo đảm phiên bản định lý đơn giản ở trên. Có những kết quả rộng hơn, nhưng khi thay giả thiết phải dùng đúng phát biểu tương ứng.

Nếu \(f\) chỉ khả tích Riemann, hàm tích lũy vẫn liên tục, và tại một điểm mà \(f\) liên tục, lập luận ở phần thứ nhất vẫn cho \(F'=f\) tại điểm đó. Tại điểm gián đoạn, không có bảo đảm chung như vậy.

### 11.1. Một bước nhảy tạo góc nhọn cho hàm tích lũy

Trên \([-1,1]\), đặt:

\[
f(t)=
\begin{cases}
-1,&t<0,\\
1,&t\ge0.
\end{cases}
\]

Xét:

\[
F(x)=\int_0^x f(t)\,dt.
\]

Tính riêng hai phía được \(F(x)=|x|\). Hàm tích lũy liên tục nhưng không có đạo hàm tại 0, nơi hàm dưới tích phân nhảy từ -1 sang 1.

### 11.2. Giá trị tại một điểm và giá trị tích phân

Nếu thay \(f\) tại một điểm riêng lẻ, tích phân Riemann trên một đoạn không đổi, miễn vẫn xét các hàm khả tích. Nhưng đạo hàm của hàm tích lũy là một giới hạn, nên không buộc khôi phục một giá trị đơn lẻ bị thay tùy ý.

Ví dụ \(f(t)=0\) khi \(t\ne0\), \(f(0)=1\). Hàm tích lũy \(F(x)=\int_0^x f(t)\,dt\) luôn bằng 0. Do đó \(F'(0)=0\ne f(0)\).

Điều này cho thấy không nên bỏ giả thiết liên tục tại điểm rồi áp dụng máy móc công thức \(F'(x)=f(x)\).

### 11.3. Điểm kỳ dị ở giữa khoảng

Xét biểu thức:

\[
\int_{-1}^1\frac1x\,dx.
\]

Không được dùng \([\ln|x|]_{-1}^1=0\) để kết luận tích phân bằng 0. Hàm không xác định và không bị chặn tại 0, nên phiên bản tích phân Riemann trên đoạn liên tục không áp dụng.

Nếu xét tích phân suy rộng thông thường, phải tách tại 0 và yêu cầu từng giới hạn một phía hội tụ. Ở đây phần bên trái phân kỳ về \(-\infty\), phần bên phải về \(+\infty\), nên tích phân suy rộng không tồn tại. Việc cắt đối xứng rồi cho hai phần triệt tiêu là một khái niệm giá trị chính khác, không phải sự hội tụ thông thường của tích phân này.

Một điểm kỳ dị không phải lúc nào cũng gây phân kỳ. Chẳng hạn:

\[
\int_0^1\frac1{\sqrt x}\,dx
=\lim_{\varepsilon\to0^+}
\int_\varepsilon^1x^{-1/2}\,dx
=\lim_{\varepsilon\to0^+}(2-2\sqrt\varepsilon)=2.
\]

Ở mỗi đoạn \([\varepsilon,1]\), công thức Newton–Leibniz áp dụng bình thường; bước giới hạn bổ sung mới xử lý được đầu mút kỳ dị.

## 12. Hệ quả: đổi biến và tích phân từng phần

Hai công thức quen thuộc có thể được hiểu từ đạo hàm kết hợp với định lý cơ bản, thay vì chỉ là các thao tác ký hiệu.

### 12.1. Đổi biến

Nếu \(f\) liên tục trên khoảng chứa các giá trị của \(g\), còn \(g\) có đạo hàm liên tục trên \([a,b]\), thì quy tắc dây chuyền và Newton–Leibniz cho:

\[
\boxed{\int_a^b f(g(x))g'(x)\,dx
=\int_{g(a)}^{g(b)}f(u)\,du.}
\]

Cận mới được tạo bằng cách áp dụng \(g\) vào hai cận cũ. Trong công thức này, dấu và thứ tự cận xử lý hướng thay đổi.

Ví dụ:

\[
\int_0^1 2x e^{x^2}\,dx
=\int_0^1e^u\,du=e-1.
\]

### 12.2. Tích phân từng phần

Nếu \(u,v\) có đạo hàm liên tục trên \([a,b]\), từ \((uv)'=u'v+uv'\) suy ra:

\[
\boxed{\int_a^b u(x)v'(x)\,dx
=[u(x)v(x)]_a^b-\int_a^b u'(x)v(x)\,dx.}
\]

Đây là quy tắc đạo hàm tích được viết lại dưới dạng tích phân. Giữ hạng biên \([uv]_a^b\) là một phần thiết yếu của công thức.

Các hệ quả này không thay thế việc kiểm tra miền. Nếu phép đổi biến hoặc các biểu thức xuất hiện đi qua điểm kỳ dị, cần xử lý bằng một phát biểu và giới hạn thích hợp.

## 13. Hàm tích lũy trong mô hình tính toán

### 13.1. Từ tốc độ xử lý đến tổng khối lượng

Giả sử một mô hình cho tốc độ xử lý:

\[
r(t)=100+20t
\]

đơn vị yêu cầu trên giây, trong khoảng \(0\le t\le5\). Tổng khối lượng theo mô hình là:

\[
\int_0^5r(t)\,dt
=[100t+10t^2]_0^5=750
\]

yêu cầu.

Nếu \(N(0)\) là khối lượng tích lũy sẵn có, thì:

\[
N(t)=N(0)+\int_0^tr(s)\,ds.
\]

Theo định lý, \(N'(t)=r(t)\). Đơn vị cũng phù hợp: tốc độ theo yêu cầu trên giây nhân khoảng thời gian theo giây cho số yêu cầu.

Đây là mô hình liên tục của khối lượng xử lý. Nếu dữ liệu gốc là các sự kiện rời rạc, cần phân biệt mô hình tốc độ với việc đếm chính xác từng sự kiện.

### 13.2. Tổng tiền tố là một liên hệ rời rạc

Với dãy \(a_1,\ldots,a_N\), đặt:

\[
S_k=\sum_{i=1}^k a_i,
\qquad S_0=0.
\]

Ta có:

\[
S_k-S_{k-1}=a_k,
\qquad
\sum_{i=l+1}^r a_i=S_r-S_l.
\]

Phép sai phân của đại lượng tích lũy trả lại đóng góp từng bước, tương tự vai trò đạo hàm đối với tích phân liên tục. Tổng trên một đoạn được tính bằng hiệu hai giá trị tích lũy, tương tự công thức Newton–Leibniz.

Đây là một sự tương ứng về cấu trúc, không đồng nhất đạo hàm liên tục với sai phân một bước.

### 13.3. Tích lũy dữ liệu tốc độ lấy mẫu

Cho các mốc \(t_0<t_1<\cdots<t_N\) và mô hình tốc độ hằng \(r_i\) trên mỗi khoảng \([t_i,t_{i+1})\). Tạo:

\[
P_0=0,
\qquad P_{i+1}=P_i+r_i(t_{i+1}-t_i).
\]

Khi đó tích phân của mô hình trên đoạn có biên trùng các mốc là:

\[
\int_{t_l}^{t_r}r(t)\,dt=P_r-P_l.
\]

```text
P[0] = 0
for i từ 0 đến N - 1:
    P[i + 1] = P[i] + rate[i] * (time[i + 1] - time[i])

khối lượng trên [time[l], time[r]] = P[r] - P[l]
```

Tiền xử lý cần \(O(N)\) phép tính và mỗi truy vấn theo các mốc cần \(O(1)\). Nếu \(r_i\) chỉ là một mẫu đại diện của một tốc độ liên tục chưa biết đầy đủ, công thức trở thành xấp xỉ; tính chính xác ở đây thuộc mô hình từng khoảng đã chọn.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Đạo hàm và tích phân luôn triệt tiêu hoàn toàn trong mọi trường hợp | Cần điều kiện áp dụng; chiều tích phân đạo hàm còn có giá trị ban đầu. |
| Tích phân xác định cần cộng C ở kết quả cuối | Hiệu hai giá trị nguyên hàm làm hằng số triệt tiêu. |
| Hàm tích lũy luôn tăng | Nó tăng hay giảm theo dấu của hàm dưới tích phân. |
| Đạo hàm của tích phân cận g(x) chỉ là f(g(x)) | Cần nhân thêm g′(x). |
| Đổi cận dưới không tạo dấu trừ | Cận dưới biến thiên đóng góp với dấu âm. |
| Biến t trong tích phân là cùng biến ngoài x | t là biến bị ràng buộc trong tích phân; phải phân biệt các vai trò. |
| Tích phân có dấu luôn là diện tích hình học hoặc quãng đường | Với hàm đổi dấu, cần tích phân giá trị tuyệt đối để tính tổng theo độ lớn. |
| Chỉ cần tìm một nguyên hàm ở hai cận là đủ | Phải kiểm tra hàm và điều kiện trên toàn khoảng giữa hai cận. |
| Một điểm gián đoạn vẫn luôn thỏa F′ = f | Không có bảo đảm chung; cần xét đúng giả thiết tại điểm. |
| Điểm kỳ dị luôn làm tích phân phân kỳ | Một số tích phân suy rộng hội tụ, nhưng cần bước giới hạn riêng. |
| Khi tích phân còn phụ thuộc x trong biểu thức, chỉ tính phần cận | Cần xử lý cả sự thay đổi của biểu thức dưới tích phân. |
| Có thể lấy +∞ và -∞ triệt tiêu tùy ý | Tích phân suy rộng thông thường yêu cầu các phần cần thiết hội tụ riêng. |

## 15. Bài tập tự kiểm tra

### Bài 1: Newton–Leibniz

Tính \(\int_0^2(3x^2+1)\,dx\).

**Đối chiếu:** Nguyên hàm \(x^3+x\), nên kết quả \([x^3+x]_0^2=10\).

### Bài 2: Đạo hàm hàm tích lũy

Cho \(F(x)=\int_2^x\cos(t^2)\,dt\). Tìm \(F'(x)\).

**Đối chiếu:** Hàm dưới tích phân liên tục, nên \(F'(x)=\cos(x^2)\). Không cần tìm nguyên hàm để thực hiện bước này.

### Bài 3: Cận là hàm căn

Với \(H(x)=\int_0^{\sqrt x}e^t\,dt\), tìm đạo hàm tại \(x>0\).

**Đối chiếu:** \(H'(x)=e^{\sqrt x}/(2\sqrt x)\). Điều kiện \(x>0\) được giữ khi lấy đạo hàm hai phía của cận căn.

### Bài 4: Hai cận thay đổi

Tìm đạo hàm của \(J(x)=\int_x^{2x}(1+t^2)\,dt\).

**Đối chiếu:** \(J'(x)=2(1+4x^2)-(1+x^2)=1+7x^2\).

### Bài 5: Có dấu và không dấu

So sánh \(\int_{-1}^1x\,dx\) và \(\int_{-1}^1|x|\,dx\).

**Đối chiếu:** Tích phân thứ nhất bằng 0 do hai phần có dấu triệt tiêu. Tích phân thứ hai bằng 1, là tổng diện tích của hai tam giác.

### Bài 6: Điều kiện ban đầu

Biết \(y'(x)=3x^2\), \(y(2)=5\). Hãy viết \(y(x)\) bằng một tích phân rồi tính công thức.

**Đối chiếu:** \(y(x)=5+\int_2^x3t^2\,dt=5+x^3-8=x^3-3\).

### Bài 7: Kiểm tra điểm kỳ dị

Vì sao không thể dùng \([\ln|x|]_{-1}^1=0\) để kết luận \(\int_{-1}^1 1/x\,dx=0\)?

**Đối chiếu:** Khoảng tích phân đi qua 0, nơi hàm không xác định và không bị chặn. Hai tích phân suy rộng một phía không hội tụ hữu hạn, nên tích phân thông thường không tồn tại.

### Bài 8: Dấu của tốc độ tích lũy

Cho \(A(x)=\int_0^x(t-2)\,dt\). Hàm tăng, giảm ở đâu và đạt giá trị nhỏ nhất tại đâu?

**Đối chiếu:** \(A'(x)=x-2\), nên hàm giảm trên \((-\infty,2)\), tăng trên \((2,+\infty)\), đạt giá trị nhỏ nhất \(A(2)=-2\).

## 16. Những điều cần nắm vững

Với hàm liên tục, đạo hàm của hàm tích lũy \(F(x)=\int_a^x f(t)\,dt\) bằng \(f(x)\) tại các điểm trong. Ngược lại, tích phân một đạo hàm cho mức thay đổi của nguyên hàm giữa hai cận. Đó là hai phần liên kết đạo hàm với tích phân trong định lý cơ bản của giải tích.

Công thức Newton–Leibniz biến nhiều bài tích phân thành việc tìm nguyên hàm và lấy hiệu đúng thứ tự cận. Với cận biến, quy tắc dây chuyền và dấu của cận dưới phải được tính đầy đủ; nếu biểu thức dưới tích phân còn phụ thuộc tham số, cần xử lý sự phụ thuộc đó riêng.

Ý nghĩa tích lũy giúp liên hệ tốc độ với tổng khối lượng và so sánh với cấu trúc tổng tiền tố trong tính toán. Các kết luận vẫn phụ thuộc miền, tính liên tục và cách xử lý điểm kỳ dị; một thao tác thay cận đúng hình thức chưa đủ nếu các giả thiết trên khoảng không được thỏa.