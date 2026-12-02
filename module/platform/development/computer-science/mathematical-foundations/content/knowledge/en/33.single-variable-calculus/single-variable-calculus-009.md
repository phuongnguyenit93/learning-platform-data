# Nguyên hàm và tích phân xác định

Đạo hàm mô tả tốc độ thay đổi tại một điểm. Nguyên hàm đi theo hướng ngược lại: từ một tốc độ thay đổi, tìm một hàm có đạo hàm bằng tốc độ ấy. Tích phân xác định bắt đầu từ một ý tưởng khác: cộng dồn các đóng góp nhỏ trên một khoảng để đo lượng tích lũy.

Định lý cơ bản của giải tích nối hai ý tưởng: với những giả thiết thích hợp, lượng tích lũy trên \([a,b]\) bằng hiệu giá trị của một nguyên hàm tại hai đầu mút. Hiểu riêng từng khái niệm giúp dùng công thức đúng, phân biệt tích lũy ròng với diện tích và nhận ra khi một điểm kỳ dị làm phép tính thông thường không còn hợp lệ.

## 1. Nguyên hàm là gì?

Cho hàm \(f\) trên một khoảng. Một hàm \(F\) được gọi là **nguyên hàm** của \(f\) nếu

\[
F'(x)=f(x)
\]

tại mọi điểm bên trong khoảng đang xét.

Ví dụ,

\[
F(x)=x^3
\]

là một nguyên hàm của \(f(x)=3x^2\), vì \((x^3)'=3x^2\).

Nhưng \(x^3+7\), \(x^3-2\) và mọi \(x^3+C\) cũng có cùng đạo hàm. Đạo hàm không ghi lại một độ dời thẳng đứng không đổi.

Nếu \(F,G\) đều là nguyên hàm của cùng một hàm trên một khoảng, thì

\[
(F-G)'=0.
\]

Theo hệ quả của định lý giá trị trung bình, \(F-G\) là hằng số trên khoảng đó. Vì vậy, họ tất cả nguyên hàm được viết

\[
\boxed{\int f(x)\,dx=F(x)+C.}
\]

Ký hiệu này được gọi là **tích phân bất định**. Nó biểu diễn một họ hàm, không phải một giá trị số.

Điều kiện miền là một khoảng có vai trò quan trọng. Nếu miền bị tách thành các khoảng rời nhau, hằng số nguyên hàm có thể khác nhau trên từng phần. Chẳng hạn, với \(1/x\), công thức \(\ln|x|+C\) được hiểu trên một khoảng không chứa \(0\); các hằng số trên hai nửa trục không bị buộc phải bằng nhau.

## 2. Một số nguyên hàm cơ bản và cách xác minh

Cách trực tiếp để kiểm tra một nguyên hàm là **lấy đạo hàm kết quả**.

| Hàm cần tìm nguyên hàm | Một họ nguyên hàm | Miền cần chú ý |
|---|---|---|
| \(x^p\), \(p\ne-1\) | \(x^{p+1}/(p+1)+C\) | Với số mũ thực tổng quát, có thể xét \(x>0\) |
| \(1/x\) | \(\ln|x|+C\) | Khoảng không chứa \(0\) |
| \(e^x\) | \(e^x+C\) | \(\mathbb R\) |
| \(\cos x\) | \(\sin x+C\) | \(\mathbb R\) |
| \(\sin x\) | \(-\cos x+C\) | \(\mathbb R\) |
| \(1/(1+x^2)\) | \(\arctan x+C\) | \(\mathbb R\) |

Nguyên hàm có tính tuyến tính. Nếu \(F'=f\), \(G'=g\), thì

\[
(\alpha F+\beta G)'=\alpha f+\beta g.
\]

Ví dụ,

\[
\int(3x^2-4x+1)\,dx=x^3-2x^2+x+C.
\]

Có thể kiểm tra ngay bằng đạo hàm của vế phải. Không có quy tắc chung rằng nguyên hàm của một tích bằng tích các nguyên hàm, hoặc nguyên hàm của một thương bằng thương các nguyên hàm.

### Điều kiện ban đầu chọn một nguyên hàm cụ thể

Nếu biết \(F'(x)=2x+3\) và \(F(1)=2\), trước hết

\[
F(x)=x^2+3x+C.
\]

Thay \(x=1\) cho \(4+C=2\), nên \(C=-2\). Khi ấy,

\[
F(x)=x^2+3x-2.
\]

Thông tin về đạo hàm cho một họ hàm; điều kiện ban đầu xác định hằng số trong họ.

## 3. Tích lũy từ các đóng góp nhỏ

Giả sử \(r(t)\) là một tốc độ theo thời gian. Trên một khoảng nhỏ độ dài \(\Delta t\), lượng phát sinh xấp xỉ

\[
r(t)\Delta t.
\]

Chia một khoảng thời gian thành nhiều phần, cộng các lượng nhỏ rồi làm các phần ngày càng ngắn là ý tưởng của tích phân xác định.

Đơn vị giúp kiểm tra mô hình. Nếu \(r(t)\) được đo bằng megabyte mỗi giây và \(t\) bằng giây, thì

\[
\int_a^b r(t)\,dt
\]

được đo bằng megabyte. Nếu hàm là công suất tính bằng watt, tích phân theo giây cho năng lượng tính bằng joule.

Tích lũy có thể mang dấu. Nếu \(r(t)\) là tốc độ thay đổi của một lượng có thể tăng hoặc giảm, tích phân cho **biến thiên ròng**, trong đó phần tăng và phần giảm bù trừ nhau.

## 4. Định nghĩa qua tổng Riemann

Xét hàm bị chặn \(f:[a,b]\to\mathbb R\), với \(a<b\). Chọn một phân hoạch

\[
a=x_0<x_1<\cdots<x_n=b.
\]

Đặt \(\Delta x_i=x_i-x_{i-1}\) và chọn điểm đại diện \(\xi_i\in[x_{i-1},x_i]\). **Tổng Riemann** là

\[
S=\sum_{i=1}^{n}f(\xi_i)\Delta x_i.
\]

Độ mịn của phân hoạch được đo bằng độ dài đoạn con lớn nhất:

\[
\|\mathcal P\|=\max_i\Delta x_i.
\]

Nếu khi \(\|\mathcal P\|\to0\), mọi cách chọn các phân hoạch đủ mịn và các điểm đại diện đều cho tổng tiến về cùng một số \(I\), ta gọi \(f\) là khả tích Riemann và viết

\[
\boxed{I=\int_a^b f(x)\,dx.}
\]

Điểm quan trọng là giới hạn phải không phụ thuộc vào cách chọn điểm đại diện. Chỉ một dãy tổng đặc biệt tình cờ hội tụ chưa đủ làm định nghĩa tổng quát.

Mọi hàm liên tục trên \([a,b]\) đều khả tích Riemann. Tính liên tục là điều kiện đủ thuận tiện, không phải điều kiện cần: một hàm bị chặn có hữu hạn điểm gián đoạn trên khoảng cũng khả tích.

Ký hiệu \(dx\) chỉ biến tích phân. Trong tích phân xác định, biến này là biến giả:

\[
\int_a^b f(x)\,dx=\int_a^b f(t)\,dt.
\]

Giá trị không thay đổi khi đổi tên biến tích phân nhất quán.

## 5. Ví dụ từ tổng Riemann: tích phân của x² trên [0,1]

Chia \([0,1]\) thành \(n\) đoạn bằng nhau, mỗi đoạn dài \(1/n\), và lấy đầu phải làm điểm đại diện. Khi đó,

\[
S_n=\frac1n\sum_{k=1}^{n}\left(\frac{k}{n}\right)^2
=\frac1{n^3}\sum_{k=1}^{n}k^2.
\]

Dùng công thức

\[
\sum_{k=1}^{n}k^2=\frac{n(n+1)(2n+1)}6,
\]

ta được

\[
S_n=\frac{n(n+1)(2n+1)}{6n^3}\to\frac13.
\]

Vì \(x^2\) liên tục trên \([0,1]\), tích phân tồn tại và tổng trên tiến đến chính giá trị tích phân:

\[
\int_0^1x^2\,dx=\frac13.
\]

Tính liên tục bảo đảm việc dùng đầu trái, trung điểm hoặc những điểm đại diện khác cũng dẫn đến cùng một giới hạn khi phân hoạch đủ mịn.

## 6. Tích phân có dấu và diện tích hình học

Nếu \(f(x)\ge0\) trên \([a,b]\), tích phân biểu diễn diện tích dưới đồ thị và phía trên trục hoành. Nếu \(f(x)\le0\), tích phân không dương và bằng đối của diện tích hình học tương ứng.

Khi hàm đổi dấu,

\[
\int_a^b f(x)\,dx
\]

lấy diện tích phía trên trục hoành trừ diện tích phía dưới. Tổng diện tích hình học giữa đồ thị và trục hoành là

\[
\int_a^b|f(x)|\,dx.
\]

Ví dụ, với \(f(x)=x\) trên \([-1,1]\),

\[
\int_{-1}^{1}x\,dx=0,
\]

nhưng

\[
\int_{-1}^{1}|x|\,dx=1.
\]

Hai tam giác có diện tích bằng nhau và trái dấu trong tích phân thứ nhất. Tích phân bằng không không có nghĩa hàm bằng không hay không có tích lũy theo cả hai chiều.

Khi biết vị trí đổi dấu, có thể tách khoảng rồi đổi dấu những phần âm để tính tổng diện tích.

## 7. Các tính chất cơ bản của tích phân xác định

Với các hàm khả tích và hằng số thích hợp:

### 7.1. Tuyến tính

\[
\int_a^b(\alpha f(x)+\beta g(x))\,dx
=\alpha\int_a^bf(x)\,dx+\beta\int_a^bg(x)\,dx.
\]

### 7.2. Cộng theo khoảng

Nếu \(c\in[a,b]\),

\[
\int_a^bf(x)\,dx
=\int_a^cf(x)\,dx+\int_c^bf(x)\,dx.
\]

### 7.3. Hướng của khoảng

Theo quy ước,

\[
\int_a^af(x)\,dx=0,
\qquad
\int_b^af(x)\,dx=-\int_a^bf(x)\,dx.
\]

Đổi cận làm đổi dấu, không làm thay đổi công thức của hàm.

### 7.4. So sánh và chặn

Nếu \(f(x)\le g(x)\) trên \([a,b]\), thì

\[
\int_a^bf(x)\,dx\le\int_a^bg(x)\,dx.
\]

Nếu \(m\le f(x)\le M\), thì

\[
m(b-a)\le\int_a^bf(x)\,dx\le M(b-a).
\]

Ngoài ra,

\[
\left|\int_a^bf(x)\,dx\right|
\le\int_a^b|f(x)|\,dx.
\]

Các tính chất này giúp kiểm tra dấu và độ lớn của kết quả trước khi tính chi tiết. Nếu \(f\) nằm giữa \(2\) và \(5\) trên một khoảng dài \(3\), tích phân phải nằm giữa \(6\) và \(15\).

## 8. Định lý cơ bản giải tích, phần thứ nhất: tích lũy tạo ra nguyên hàm

Giả sử \(f\) liên tục trên \([a,b]\). Định nghĩa hàm tích lũy

\[
G(x)=\int_a^xf(t)\,dt,
\qquad x\in[a,b].
\]

Khi đó, \(G\) liên tục trên đoạn, khả vi tại mọi điểm bên trong và

\[
\boxed{G'(x)=f(x),\qquad a<x<b.}
\]

Như vậy, mọi hàm liên tục đều có nguyên hàm theo cách xây dựng này, dù chưa tìm được công thức bằng những hàm quen thuộc.

### Vì sao đạo hàm của tích lũy bằng tốc độ?

Với \(h\ne0\) đủ nhỏ,

\[
\frac{G(x+h)-G(x)}h
=\frac1h\int_x^{x+h}f(t)\,dt.
\]

Vế phải là một giá trị trung bình của \(f\) trên khoảng rất ngắn. Tính liên tục tại \(x\) bảo đảm mọi \(f(t)\) trong khoảng ấy đều gần \(f(x)\), nên trung bình cũng gần \(f(x)\). Khi \(h\to0\), thương sai phân tiến về \(f(x)\).

Có thể viết chặn sai lệch bằng độ dao động lớn nhất của hàm trên đoạn giữa \(x\) và \(x+h\):

\[
\left|\frac1h\int_x^{x+h}f(t)\,dt-f(x)\right|
\le\sup_{t\text{ giữa }x\text{ và }x+h}|f(t)-f(x)|.
\]

Vế phải tiến về không nhờ liên tục.

Hàm \(G\) có điều kiện chuẩn hóa \(G(a)=0\). Những nguyên hàm khác thu được bằng cách cộng thêm hằng số.

## 9. Định lý cơ bản giải tích, phần thứ hai: công thức Newton–Leibniz

Giả sử \(f\) liên tục trên \([a,b]\), và \(F\) là một nguyên hàm phù hợp: \(F\) liên tục trên \([a,b]\), \(F'(x)=f(x)\) với \(a<x<b\). Khi đó,

\[
\boxed{\int_a^bf(x)\,dx=F(b)-F(a).}
\]

Ta thường dùng ký hiệu

\[
[F(x)]_a^b=F(b)-F(a).
\]

Lấy nguyên hàm tại cận trên rồi trừ tại cận dưới. Dấu trừ tác động lên **toàn bộ** giá trị ở cận dưới.

Có thể suy ra công thức bằng hàm tích lũy \(G\) ở mục 8. Hai hàm \(F,G\) có cùng đạo hàm trong khoảng, nên khác nhau một hằng số. Do \(G(a)=0\), hiệu \(G(b)-G(a)\) chính là \(F(b)-F(a)\).

Hằng số nguyên hàm tự triệt tiêu:

\[
(F(b)+C)-(F(a)+C)=F(b)-F(a).
\]

Vì vậy, tích phân xác định là một số xác định và không có “\(+C\)” ở kết quả cuối.

```mermaid
flowchart LR
    RATE["Hàm f: tốc độ hoặc mật độ"] -->|"Tích lũy từ a đến x"| G["G(x) = tích phân từ a đến x"]
    G -->|"Lấy đạo hàm"| RATE
    F["Một nguyên hàm F của f"] -->|"F(b) − F(a)"| TOTAL["Tích phân xác định trên đoạn"]
```

## 10. Ví dụ tính bằng nguyên hàm

### 10.1. Hàm đa thức

\[
\int_0^2(3x^2-4x+1)\,dx
=[x^3-2x^2+x]_0^2
=2.
\]

Kết quả biểu diễn tích lũy có dấu. Nếu cần diện tích hình học, phải xét dấu của đa thức trên các đoạn con.

### 10.2. Hàm nghịch đảo trên khoảng không chứa điểm kỳ dị

\[
\int_1^3\frac1x\,dx
=[\ln x]_1^3
=\ln3.
\]

Trên \([1,3]\), hàm liên tục và mẫu số cách không một khoảng dương.

### 10.3. Một tốc độ theo thời gian

Giả sử trong mô hình liên tục, tốc độ truyền dữ liệu trên khoảng \(0\le t\le3\) giây là \(r(t)=2t+1\) megabyte mỗi giây. Tổng lượng dữ liệu là

\[
\int_0^3(2t+1)\,dt=[t^2+t]_0^3=12
\]

megabyte. Các hệ số trong công thức tốc độ được hiểu theo đơn vị thời gian đã chọn.

### 10.4. Đạo hàm của tích phân có cận thay đổi

Nếu

\[
H(x)=\int_0^{x^2}\cos t\,dt,
\]

thì từ định lý cơ bản và quy tắc chuỗi,

\[
H'(x)=\cos(x^2)\cdot2x.
\]

Không được bỏ hệ số đạo hàm của cận \(x^2\).

## 11. Đổi biến: quy tắc chuỗi theo chiều tích phân

Nếu \(g\) có đạo hàm liên tục trên \([\alpha,\beta]\) và \(f\) liên tục trên một khoảng chứa toàn bộ các giá trị \(g(t)\), thì

\[
\boxed{
\int_{\alpha}^{\beta}f(g(t))g'(t)\,dt
=\int_{g(\alpha)}^{g(\beta)}f(u)\,du.}
\]

Nếu \(F'=f\), quy tắc chuỗi cho \((F\circ g)'=f(g(t))g'(t)\), nên công thức theo từ Newton–Leibniz. Dưới các giả thiết này, không cần \(g\) đơn điệu; hướng và sự bù trừ đã được phản ánh trong công thức tích phân có dấu.

### Ví dụ

Tính

\[
\int_0^1\frac{2x}{1+x^2}\,dx.
\]

Đặt \(u=1+x^2\), nên \(du=2x\,dx\). Khi \(x=0\), \(u=1\); khi \(x=1\), \(u=2\). Vì vậy,

\[
\int_0^1\frac{2x}{1+x^2}\,dx
=\int_1^2\frac1u\,du
=\ln2.
\]

Có hai cách trình bày nhất quán:

- Đổi cả biến lẫn cận rồi tính theo biến mới.
- Tìm nguyên hàm theo biến mới, thay trở lại biến cũ, rồi dùng cận cũ.

Không được dùng biểu thức theo \(u\) nhưng vẫn thay trực tiếp các cận của \(x\).

## 12. Tích phân từng phần: quy tắc tích theo chiều tích phân

Từ

\[
(uv)'=u'v+uv',
\]

suy ra, với các hàm có đạo hàm liên tục trên khoảng đang xét,

\[
\boxed{
\int_a^bu(x)v'(x)\,dx
=[u(x)v(x)]_a^b-\int_a^bu'(x)v(x)\,dx.}
\]

Dạng bất định thường viết

\[
\int u\,dv=uv-\int v\,du.
\]

Mục tiêu là chọn một thừa số dễ lấy đạo hàm và thừa số còn lại dễ tìm nguyên hàm, sao cho tích phân mới đơn giản hơn.

Ví dụ,

\[
\int_0^1xe^x\,dx
=[xe^x]_0^1-\int_0^1e^x\,dx
=e-(e-1)=1.
\]

Ở đây chọn \(u=x\), \(dv=e^x dx\), nên \(du=dx\), \(v=e^x\).

Cả đổi biến và từng phần đều xuất phát từ các quy tắc đạo hàm. Việc kiểm tra lại bằng đạo hàm là một cách hữu ích để phát hiện thiếu hệ số hoặc sai dấu trong nguyên hàm tìm được.

## 13. Khi có điểm kỳ dị: phải tách khỏi tích phân thông thường

Tích phân Riemann trên một khoảng đóng yêu cầu hàm bị chặn. Do đó,

\[
\int_0^1\frac1x\,dx
\]

không phải một tích phân Riemann thông thường trên \([0,1]\): hàm không được xác định tại \(0\) và tăng không bị chặn gần đó.

Nếu muốn xét tích phân suy rộng, phải định nghĩa bằng giới hạn:

\[
\lim_{\varepsilon\to0^+}
\int_{\varepsilon}^1\frac1x\,dx
=\lim_{\varepsilon\to0^+}(-\ln\varepsilon)=+\infty.
\]

Tích phân suy rộng này phân kỳ, không có giá trị hữu hạn.

Ngược lại,

\[
\lim_{\varepsilon\to0^+}
\int_{\varepsilon}^1\frac1{\sqrt{x}}\,dx
=\lim_{\varepsilon\to0^+}(2-2\sqrt{\varepsilon})=2.
\]

Đây là tích phân suy rộng hội tụ. Cùng có điểm kỳ dị không có nghĩa cùng một kết luận; phải kiểm tra giới hạn.

Nếu điểm kỳ dị nằm giữa hai cận, cần tách tại điểm đó và xét từng phía theo định nghĩa tương ứng. Không được chỉ thay cận vào một biểu thức nguyên hàm rồi bỏ qua điểm không xác định ở giữa. Chẳng hạn, việc lấy \([\ln|x|]_{-1}^1=0\) không chứng minh \(\int_{-1}^1 1/x\,dx\) tồn tại theo nghĩa thông thường hay hội tụ suy rộng.

## 14. Tính gần đúng khi không dùng công thức nguyên hàm

Sự tồn tại của nguyên hàm cho hàm liên tục không bảo đảm ta đã có một công thức thuận tiện để tính bằng các hàm quen thuộc. Có thể xấp xỉ tích phân trực tiếp bằng tổng hữu hạn.

Với \(n\) đoạn bằng nhau, đặt

\[
h=\frac{b-a}{n},\qquad x_i=a+ih.
\]

Một số công thức cơ bản:

| Cách chọn đóng góp trên mỗi đoạn | Công thức |
|---|---|
| Hình chữ nhật trái | \(L_n=h\sum_{i=0}^{n-1}f(x_i)\) |
| Trung điểm | \(M_n=h\sum_{i=0}^{n-1}f((x_i+x_{i+1})/2)\) |
| Hình thang | \(T_n=h((f(a)+f(b))/2+\sum_{i=1}^{n-1}f(x_i))\) |

Với hàm liên tục, các công thức này hội tụ đến tích phân khi \(n\to\infty\). Tốc độ hội tụ và chặn sai số định lượng cần thêm thông tin về hàm.

Ví dụ, nếu \(f\) liên tục trên đoạn, khả vi bên trong và \(|f'(x)|\le L\), thì

\[
|f(t)-f(x_i)|\le L|t-x_i|.
\]

Trên mỗi đoạn con, sai số của hình chữ nhật trái không vượt quá

\[
\int_{x_i}^{x_{i+1}}L(t-x_i)\,dt=\frac{Lh^2}{2}.
\]

Cộng trên \(n\) đoạn cho

\[
\boxed{
\left|\int_a^bf(x)\,dx-L_n\right|
\le\frac{L(b-a)^2}{2n}.}
\]

Đây là một bảo đảm có giả thiết rõ ràng. Số đoạn tăng làm sai số xấp xỉ giảm theo chặn này, nhưng trong cài đặt còn có sai số đánh giá hàm và cộng số dấu phẩy động. Không nên đồng nhất mọi nguồn sai số với sai số chia lưới.

## 15. Dùng tích phân để chặn tổng trong phân tích thuật toán

Tích phân cũng giúp so sánh một tổng rời rạc với một đại lượng liên tục. Nếu \(f\) dương và giảm, các hình chữ nhật ở hai phía của đồ thị tạo ra các chặn cho tổng.

Với tổng điều hòa

\[
H_n=\sum_{k=1}^{n}\frac1k,
\]

hàm \(f(x)=1/x\) dương, giảm trên \([1,+\infty)\). So sánh trên từng khoảng đơn vị cho

\[
\int_1^{n+1}\frac1x\,dx
\le H_n
\le1+\int_1^n\frac1x\,dx.
\]

Do đó,

\[
\boxed{\ln(n+1)\le H_n\le1+\ln n.}
\]

Từ các chặn này suy ra \(H_n=\Theta(\ln n)\) khi \(n\) tăng. Đây là cách nối tổng chi phí rời rạc với tốc độ tăng của một nguyên hàm.

Các bất đẳng thức có hướng cụ thể nhờ hàm giảm. Với hàm tăng hoặc đổi dấu, cần thiết lập lại cách so sánh; không thể giữ nguyên chặn chỉ vì biểu thức trông tương tự.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Nguyên hàm và tích phân xác định là cùng loại đối tượng | Một bên là họ hàm, một bên là số tích lũy trên khoảng |
| Tích phân xác định phải thêm \(+C\) | Hằng số nguyên hàm triệt tiêu khi lấy hiệu hai cận |
| Tích phân luôn là diện tích không âm | Tích phân có dấu; tổng diện tích dùng \(|f|\) |
| Đổi cận không ảnh hưởng giá trị | Đổi thứ tự hai cận làm đổi dấu |
| Có nguyên hàm biểu thức là được thay cận qua mọi điểm | Phải kiểm tra miền, tính khả tích và các điểm kỳ dị |
| Tích phân của tích bằng tích các tích phân | Không có quy tắc chung như vậy |
| Đổi biến chỉ cần thay ký hiệu \(x\) bằng \(u\) | Cần hệ số đạo hàm và cận phù hợp |
| Đạo hàm của tích phân có cận \(g(x)\) chỉ là \(f(g(x))\) | Cần nhân thêm \(g'(x)\) theo quy tắc chuỗi |
| Một tổng Riemann đặc biệt hội tụ là đủ chứng minh mọi trường hợp | Định nghĩa yêu cầu giới hạn chung khi phân hoạch đủ mịn |
| Liên tục là điều kiện cần của khả tích Riemann | Liên tục là điều kiện đủ; một số hàm gián đoạn vẫn khả tích |
| Chia lưới nhỏ luôn giải thích toàn bộ sai số trên máy | Còn có sai số đánh giá hàm và sai số số học |

## 17. Bài tập tự kiểm tra

### Bài 1: Nguyên hàm và điều kiện ban đầu

Tìm \(F\) thỏa \(F'(x)=6x-4\), \(F(0)=5\).

**Lời giải:** \(F(x)=3x^2-4x+C\). Điều kiện ban đầu cho \(C=5\), nên \(F(x)=3x^2-4x+5\).

### Bài 2: Tích phân xác định

Tính \(\int_1^2(2x+1)\,dx\).

**Lời giải:**

\[
\int_1^2(2x+1)\,dx=[x^2+x]_1^2=6-2=4.
\]

Không thêm hằng số vào kết quả số cuối cùng.

### Bài 3: Tích lũy ròng và diện tích

Tính tích phân và tổng diện tích hình học của \(f(x)=x-1\) trên \([0,2]\).

**Lời giải:** Tích phân bằng

\[
[x^2/2-x]_0^2=0.
\]

Hàm âm trên \([0,1)\), dương trên \((1,2]\). Hai tam giác có diện tích \(1/2\), nên tổng diện tích bằng \(1\).

### Bài 4: Đổi biến có đổi cận

Tính \(\int_0^1 2xe^{x^2}\,dx\).

**Lời giải:** Đặt \(u=x^2\), \(du=2x\,dx\), hai cận trở thành \(0,1\). Tích phân bằng \(\int_0^1e^u\,du=e-1\).

### Bài 5: Đạo hàm của hàm tích lũy

Cho \(G(x)=\int_1^x\ln t\,dt\), với \(x>0\). Tìm \(G'(x)\) và \(G(1)\).

**Lời giải:** Hàm logarit liên tục trên mọi đoạn dương thích hợp, nên \(G'(x)=\ln x\). Do hai cận bằng nhau, \(G(1)=0\).

### Bài 6: Phát hiện điểm kỳ dị

Có thể tính \(\int_0^1 1/x\,dx\) bằng cách lấy \([\ln x]_0^1\) như một tích phân thông thường không?

**Lời giải:** Không. Hàm không bị chặn gần \(0\), \(\ln0\) không xác định. Phải xét tích phân suy rộng bằng giới hạn; giới hạn bằng \(+\infty\), nên không có giá trị hữu hạn.

### Bài 7: Chặn sai số hình chữ nhật trái

Biết \(|f'(x)|\le2\) trên một khoảng dài \(3\), với các giả thiết liên tục, khả vi phù hợp. Nếu dùng \(n=100\) đoạn bằng nhau, chặn sai số ở mục 14 là bao nhiêu?

**Lời giải:**

\[
\frac{L(b-a)^2}{2n}
=\frac{2\cdot3^2}{2\cdot100}=0.09.
\]

Đây là chặn cho sai số xấp xỉ của quy tắc hình chữ nhật trái, chưa bao gồm các nguồn sai số tính toán khác.

## 18. Những điểm cần ghi nhớ

Nguyên hàm giải bài toán ngược của đạo hàm và được xác định đến một hằng số trên mỗi khoảng. Tích phân xác định được xây dựng từ giới hạn của các tổng tích lũy có dấu.

Với hàm liên tục, hàm tích lũy là một nguyên hàm, và tích phân trên \([a,b]\) bằng \(F(b)-F(a)\). Đây là cầu nối giữa khái niệm tích lũy và phép tính nguyên hàm.

Khi vận dụng, cần phân biệt giá trị ròng với diện tích, kiểm tra miền và điểm kỳ dị, đổi biến cùng hệ số đạo hàm và cận, đồng thời dùng chặn sai số phù hợp nếu tích phân được tính gần đúng trên máy.