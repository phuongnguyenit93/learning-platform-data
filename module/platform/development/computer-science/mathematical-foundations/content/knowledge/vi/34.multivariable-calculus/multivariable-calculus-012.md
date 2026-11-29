# Khai triển Taylor nhiều biến và ước lượng cục bộ

Một hàm nhiều biến có thể phức tạp trên toàn miền nhưng đơn giản hơn khi quan sát gần một điểm. Khai triển Taylor xây dựng một đa thức từ các đạo hàm tại điểm đó để mô tả mức giá trị, độ dốc, độ cong và những ảnh hưởng bậc cao hơn.

Để dùng mô hình cho tính toán, cần biết cả đa thức lẫn phần dư. Biểu thức xấp xỉ chỉ cho một dự đoán; một chặn phần dư cùng giả thiết và vùng áp dụng mới biến dự đoán thành bảo đảm sai số.

## 1. Điểm khai triển và vectơ dịch chuyển

Xét hàm vô hướng

\[
f:D\subseteq\mathbb R^n\to\mathbb R
\]

và điểm khai triển \(a\) nằm trong phần trong của miền. Điểm cần đánh giá có dạng

\[
x=a+h,
\qquad h=(h_1,\ldots,h_n)^T.
\]

Taylor là khai triển theo độ dịch chuyển \(h\), không phải mặc nhiên theo tọa độ gốc \(x\).

Trong hai biến, nếu điểm khai triển là \((a,b)\), đặt

\[
h=x-a,\qquad k=y-b.
\]

Các đạo hàm dùng làm hệ số được tính tại \((a,b)\), còn các lũy thừa là theo \(h,k\). Thay nhầm đạo hàm tại điểm mới hoặc dùng \(x,y\) thay \(x-a,y-b\) sẽ tạo một đa thức khác.

Khi xét phần dư trên một bước cụ thể, đoạn thẳng

\[
a+th,\qquad 0\le t\le1,
\]

phải nằm trong miền mà các giả thiết đạo hàm đúng. Một quả cầu đủ nhỏ quanh điểm trong thường là vùng thuận tiện để bảo đảm điều này.

## 2. Mô hình bậc một: gradient

Nếu \(f\) khả vi tại \(a\),

\[
\boxed{
f(a+h)=f(a)+\nabla f(a)^Th+o(\|h\|_2).}
\]

Đa thức Taylor bậc một theo \(h\) là

\[
T_1(h)=f(a)+\nabla f(a)^Th.
\]

Trong hai biến,

\[
T_1(h,k)=f(a,b)+f_x(a,b)h+f_y(a,b)k.
\]

Đây là một hàm affine của điểm đầu vào, mô tả một mặt phẳng khi đồ thị nằm trong không gian ba chiều. Nó giữ thông tin bậc nhất và bỏ ảnh hưởng độ cong.

Ký hiệu \(o(\|h\|_2)\) có nghĩa phần dư chia cho độ lớn bước tiến về không theo mọi cách \(h\to0\). Chỉ biết các đạo hàm riêng tồn tại tại điểm chưa đủ để tự động dùng công thức này; cần tính khả vi hoặc một điều kiện đủ phù hợp.

## 3. Mô hình bậc hai: Hessian và các hạng hỗn hợp

Nếu \(f\in C^2\) trong một lân cận của \(a\), tức các đạo hàm riêng đến cấp hai tồn tại và liên tục, thì

\[
\boxed{
f(a+h)=f(a)+\nabla f(a)^Th
+\frac12h^TH_f(a)h+o(\|h\|_2^2).}
\]

Hessian \(H_f(a)\) là ma trận đạo hàm cấp hai và đối xứng dưới giả thiết này.

Trong hai biến,

\[
\begin{aligned}
T_2(h,k)={}&f(a,b)+f_x(a,b)h+f_y(a,b)k\\
&+\frac12f_{xx}(a,b)h^2
+f_{xy}(a,b)hk
+\frac12f_{yy}(a,b)k^2.
\end{aligned}
\]

Hạng \(hk\) là ảnh hưởng kết hợp giữa hai biến. Nó không thể được tái tạo bằng cách chỉ cộng riêng một đa thức theo \(h\) và một đa thức theo \(k\).

Ví dụ, với \(f(x,y)=xy\) tại gốc, các hạng thuần \(x^2,y^2\) đều bằng không, nhưng Taylor bậc hai vẫn có hạng \(xy\), và đó là toàn bộ hàm.

### Tổng bậc, không phải bậc theo từng biến riêng

Taylor bậc hai giữ các đơn thức có **tổng bậc** không quá hai:

\[
1,\ h,\ k,\ h^2,\ hk,\ k^2.
\]

Đơn thức \(h^2k^2\) có tổng bậc bốn, nên không thuộc Taylor bậc hai dù mỗi biến chỉ có số mũ hai.

## 4. Từ Taylor một biến đến Taylor nhiều biến

Với một độ dịch chuyển \(h\) cố định, định nghĩa

\[
\varphi(t)=f(a+th),\qquad 0\le t\le1.
\]

Khi hàm đủ trơn, quy tắc chuỗi cho

\[
\varphi'(t)=\nabla f(a+th)^Th,
\]

\[
\varphi''(t)=h^TH_f(a+th)h.
\]

Áp dụng Taylor một biến cho \(\varphi\) quanh \(t=0\), rồi đánh giá tại \(t=1\), ta thu được công thức nhiều biến.

Ở các cấp cao hơn, dùng ký hiệu

\[
D^jf(a)[h,\ldots,h]
\]

cho đạo hàm cấp \(j\), là một ánh xạ đa tuyến tính nhận \(j\) vectơ. Khi các vectơ đều là \(h\), biểu thức là một đa thức thuần nhất bậc \(j\) theo \(h\). Nó cũng bằng \(\varphi^{(j)}(0)\).

Do đó,

\[
\boxed{
T_p(h)=\sum_{j=0}^{p}\frac1{j!}D^jf(a)[h,\ldots,h],}
\]

với hạng \(j=0\) được hiểu là \(f(a)\).

```mermaid
flowchart LR
    A["Hàm f gần điểm a"] --> B["Xét φ(t) = f(a + th)"]
    B --> C["Dùng Taylor một biến theo t"]
    C --> D["Nhận các hạng gradient, Hessian và cấp cao"]
    D --> E["Giữ phần dư và chặn trên đoạn a đến a+h"]
```

Cách suy ra này giúp xác định đúng hệ số giai thừa và vị trí đánh giá các đạo hàm, thay vì học thuộc từng công thức nhiều biến riêng biệt.

## 5. Viết gọn bằng đa chỉ số

Một đa chỉ số là bộ

\[
\alpha=(\alpha_1,\ldots,\alpha_n),
\qquad\alpha_i\in\{0,1,2,\ldots\}.
\]

Đặt

\[
|\alpha|=\alpha_1+\cdots+\alpha_n,
\qquad
\alpha!=\alpha_1!\cdots\alpha_n!,
\]

\[
h^\alpha=h_1^{\alpha_1}\cdots h_n^{\alpha_n},
\qquad
D^\alpha f=
\frac{\partial^{|\alpha|}f}
{\partial x_1^{\alpha_1}\cdots\partial x_n^{\alpha_n}}.
\]

Với tính trơn bảo đảm đổi thứ tự đạo hàm hỗn hợp, Taylor bậc \(p\) viết thành

\[
\boxed{
T_p(h)=\sum_{|\alpha|\le p}
\frac{D^\alpha f(a)}{\alpha!}h^\alpha.}
\]

Trong hai biến, hạng \(h^2k\) có \(\alpha=(2,1)\), nên hệ số là \(f_{xxy}/(2!1!)=f_{xxy}/2\), không phải \(f_{xxy}/6\).

Cụ thể, phần thuần nhất bậc ba là

\[
\frac16\left(
f_{xxx}h^3+3f_{xxy}h^2k
+3f_{xyy}hk^2+f_{yyy}k^3
\right),
\]

trong đó mọi đạo hàm đều tính tại điểm khai triển. Các hệ số \(3\) phản ánh những cách phân bố ba lần đạo hàm vào hai biến.

## 6. Phần dư Peano: thông tin tiệm cận

Nếu \(f\in C^p\) gần \(a\), với \(p\ge1\), thì

\[
\boxed{f(a+h)=T_p(h)+o(\|h\|_2^p).}
\]

Đây là dạng phần dư Peano. Nó nói rằng

\[
\frac{|f(a+h)-T_p(h)|}{\|h\|_2^p}\to0.
\]

Kết luận đúng theo mọi hướng dịch chuyển. Nó không tự cung cấp một hằng số số học cụ thể hay một bán kính để bảo đảm sai số ở mức đã chọn.

Cần phân biệt:

- \(o(\|h\|^p)\): nhỏ hơn bậc \(p\) theo nghĩa tỷ số tiến về không.
- \(O(\|h\|^{p+1})\): bị chặn bởi một hằng số nhân bậc kế tiếp trong một vùng.

Kết luận thứ hai thường cần thêm đạo hàm cấp \(p+1\) được kiểm soát. Ví dụ \(|x|^{5/2}\) có đạo hàm cấp hai liên tục tại \(0\), Taylor bậc hai tại đó bằng không, nhưng phần dư \(|x|^{5/2}\) không là \(O(|x|^3)\).

Vì vậy, chỉ từ giả thiết \(C^2\) không được tự báo sai số bậc ba với một hằng số hữu hạn.

## 7. Phần dư Lagrange và chặn định lượng

Nếu \(f\in C^{p+1}\) trên một lân cận của đoạn từ \(a\) đến \(a+h\), thì đối với hàm vô hướng, tồn tại \(\theta\in(0,1)\) sao cho

\[
\boxed{
R_p(h)=f(a+h)-T_p(h)
=\frac1{(p+1)!}
D^{p+1}f(a+\theta h)[h,\ldots,h].}
\]

Điểm \(\theta\) phụ thuộc bước \(h\), không được mặc nhiên lấy bằng \(1/2\).

Nếu chuẩn của ánh xạ đa tuyến tính đạo hàm cấp \(p+1\) được chặn bởi \(M\) trên đoạn, tức

\[
|D^{p+1}f(z)[v_1,\ldots,v_{p+1}]|
\le M\prod_{i=1}^{p+1}\|v_i\|_2,
\]

thì

\[
\boxed{|R_p(h)|\le\frac{M}{(p+1)!}\|h\|_2^{p+1}.}
\]

Đặc biệt:

\[
|R_1(h)|\le\frac{M_2}{2}\|h\|_2^2,
\]

nếu có chặn Hessian \(\|H_f(z)\|_2\le M_2\), và

\[
|R_2(h)|\le\frac{M_3}{6}\|h\|_2^3
\]

nếu đạo hàm cấp ba có chặn đa tuyến tính \(M_3\).

Với đầu ra vectơ, có thể khai triển từng thành phần, nhưng các điểm trung gian trong dạng Lagrange của từng thành phần không nhất thiết giống nhau. Một dạng tích phân hoặc chặn chuẩn chung thường thuận tiện hơn để kiểm soát toàn bộ vectơ.

## 8. Phần dư tích phân và chặn bằng các đạo hàm tọa độ

Dưới giả thiết \(C^{p+1}\) thích hợp, có công thức

\[
\boxed{
R_p(h)=\frac1{p!}\int_0^1(1-t)^p
D^{p+1}f(a+th)[h,\ldots,h]\,dt.}
\]

Nó không dùng một điểm trung gian chưa biết. Từ đây, chặn chuẩn đạo hàm cho cùng hệ số \(1/(p+1)!\).

Nếu mọi đạo hàm riêng hỗn hợp tổng cấp \(p+1\) có trị tuyệt đối không quá \(C\) trên đoạn, công thức đa thức nhiều biến cho

\[
|D^{p+1}f(z)[h,\ldots,h]|
\le C\left(\sum_{i=1}^{n}|h_i|\right)^{p+1}.
\]

Suy ra chặn thuận tiện

\[
\boxed{
|R_p(h)|\le\frac{C}{(p+1)!}\|h\|_1^{p+1}.}
\]

Trong hai biến, với \(p=2\),

\[
|R_2(h,k)|\le\frac C6(|h|+|k|)^3,
\]

nếu tất cả \(f_{xxx},f_{xxy},f_{xyy},f_{yyy}\) đều được chặn bởi \(C\). Chỉ chặn hai đạo hàm thuần \(f_{xxx},f_{yyy}\) mà bỏ các đạo hàm hỗn hợp chưa đủ cho kết luận này.

Chuẩn \(\|h\|_1\) và \(\|h\|_2\) khác nhau về giá trị số. Khi báo một chặn cụ thể, phải dùng đúng chuẩn gắn với hằng số đã chứng minh.

## 9. Ví dụ đa thức: phần dư chính xác và tác dụng của bậc hai

Xét

\[
f(x,y)=x^2y+y^3
\]

quanh \((1,1)\). Ta có

\[
f(1,1)=2,
\qquad
\nabla f(1,1)=\begin{bmatrix}2\\4\end{bmatrix},
\]

\[
H_f(1,1)=\begin{bmatrix}2&2\\2&6\end{bmatrix}.
\]

Do đó,

\[
T_1(h,k)=2+2h+4k,
\]

\[
T_2(h,k)=2+2h+4k+h^2+2hk+3k^2.
\]

Khai triển trực tiếp cho

\[
\boxed{
f(1+h,1+k)=T_2(h,k)+h^2k+k^3.}
\]

Phần dư bậc hai chính xác là

\[
R_2(h,k)=h^2k+k^3=k(h^2+k^2).
\]

Vì vậy,

\[
|R_2(h,k)|\le(h^2+k^2)^{3/2}.
\]

Ta có một chặn số học rõ ràng theo chuẩn Euclid, không chỉ một ký hiệu tiệm cận.

| Bước \((h,k)\) | \(T_1\) | \(T_2\) | Giá trị đúng | \(|R_2|\) |
|---|---:|---:|---:|---:|
| \((0.1,-0.1)\) | 1.8 | 1.82 | 1.818 | 0.002 |
| \((0.05,-0.05)\) | 1.9 | 1.905 | 1.90475 | 0.00025 |

Khi giảm cả hai thành phần bước còn một nửa, phần dư bậc ba trong ví dụ giảm đúng tám lần. Phần hiệu chỉnh bậc hai giảm bốn lần.

Điều quan trọng là ta đã biết phần dư cụ thể. Không được suy mọi hàm đều có cùng hệ số hoặc cùng quan hệ sai số chính xác chỉ vì dùng Taylor bậc hai.

## 10. Ví dụ hàm mũ với các hạng tương tác

Xét

\[
f(x,y)=e^{x+y}
\]

quanh gốc. Tại \((0,0)\), mọi đạo hàm riêng của hàm đều bằng \(1\). Do đó,

\[
T_1(h,k)=1+h+k,
\]

\[
T_2(h,k)=1+h+k+\frac12h^2+hk+\frac12k^2.
\]

Đặt \(s=h+k\), ta nhận ra

\[
T_2=1+s+\frac{s^2}{2}.
\]

Nếu \(|h|+|k|\le\rho\), mọi điểm trên đoạn có \(|x+y|\le\rho\), nên các đạo hàm cấp ba đều có trị tuyệt đối không quá \(e^\rho\). Vì vậy,

\[
\boxed{|R_2(h,k)|\le\frac{e^\rho}{6}(|h|+|k|)^3.}
\]

Với \(h=k=0.1\), có thể lấy \(\rho=0.2\). Ta có

\[
T_1=1.2,\qquad T_2=1.22,
\qquad e^{0.2}\approx1.221402758.
\]

Sai số bậc một khoảng \(0.021402758\), sai số bậc hai khoảng \(0.001402758\). Chặn đã chứng minh cho sai số bậc hai là

\[
\frac{e^{0.2}}6(0.2)^3<0.001629.
\]

Nếu \(h=-k\), hàm bằng \(1\) chính xác dọc hướng đó, và các hạng theo \(s\) triệt tiêu. Một chặn dùng trị tuyệt đối có thể không phản ánh hết sự triệt tiêu này; chặn an toàn không nhất thiết là dự báo sát nhất của sai số thực.

## 11. Miền xác định ảnh hưởng đến bán kính sử dụng

Xét

\[
f(x,y)=\ln(1+x+y)
\]

quanh gốc. Miền xác định là \(1+x+y>0\). Đặt \(s=h+k\), ta có

\[
T_2(h,k)=s-\frac{s^2}{2}.
\]

Muốn dùng một chặn trên vùng \(|s|\le\rho<1\), xét hàm một biến \(g(s)=\ln(1+s)\). Đạo hàm cấp ba là

\[
g'''(s)=\frac2{(1+s)^3}.
\]

Trên vùng này,

\[
|g'''(s)|\le\frac2{(1-\rho)^3},
\]

nên

\[
\boxed{
|R_2(h,k)|\le
\frac{|h+k|^3}{3(1-\rho)^3},
\qquad |h+k|\le\rho<1.}
\]

Khi \(\rho\) tiến gần \(1\), chặn xấu đi do vùng đang tiến sát điểm kỳ dị \(s=-1\). Không thể giữ một hằng số sai số tốt mà bỏ qua khoảng cách đến biên miền.

Ví dụ, với \(h=0.02\), \(k=-0.01\), \(s=0.01\), có thể dùng \(\rho=0.1\). Giá trị xấp xỉ là \(0.00995\), với chặn sai số

\[
\frac{0.01^3}{3(0.9)^3}<4.573\cdot10^{-7}.
\]

## 12. Từ chặn phần dư đến lựa chọn kích thước bước

Giả sử trên một quả cầu quanh \(a\), ta đã chứng minh

\[
|R_p(h)|\le C\|h\|_2^{p+1}.
\]

Muốn sai số không vượt quá \(\varepsilon\), đủ chọn

\[
\boxed{\|h\|_2\le(\varepsilon/C)^{1/(p+1)},}
\]

đồng thời bước phải ở trong quả cầu nơi chặn này hợp lệ.

Với ví dụ đa thức ở mục 9, \(C=1\), \(p=2\), nên \(\|h\|_2\le0.1\) bảo đảm sai số bậc hai không quá \(10^{-3}\).

Nếu từng tọa độ có chặn \(|h_i|\le\varepsilon_i\), ta có thể dùng

\[
\|h\|_2\le\sqrt{\sum_i\varepsilon_i^2}
\]

hoặc trực tiếp \(\|h\|_1\le\sum_i\varepsilon_i\), tùy dạng chặn đạo hàm đã có.

Các bước này làm rõ ba thông tin cần đi cùng nhau: hằng số đạo hàm, chuẩn đo bước và vùng hợp lệ. Chỉ ghi \(R=O(\|h\|^3)\) chưa đủ để chọn một bước số học đáp ứng yêu cầu cụ thể.

## 13. Dùng mô hình Taylor trong tối ưu cục bộ

Mô hình bậc hai theo bước \(p\) là

\[
m(p)=f(a)+\nabla f(a)^Tp
+\frac12p^TH_f(a)p.
\]

Nó dự đoán sự thay đổi bằng độ dốc và độ cong tại điểm hiện tại. Nếu chọn được một bước mà

\[
m(p)-f(a)\le-d<0
\]

và có chặn phần dư

\[
|R_2(p)|<d,
\]

thì

\[
f(a+p)-f(a)
=m(p)-f(a)+R_2(p)<0.
\]

Như vậy, mô hình dự đoán giảm đủ lớn so với sai số mô hình sẽ bảo đảm hàm thực sự giảm.

Tại điểm dừng \(\nabla f(a)=0\), phần bậc hai còn cho thông tin phân loại: Hessian xác định dương tạo tăng giá trị theo mọi hướng đủ nhỏ; Hessian không xác định cho cả hướng tăng và giảm. Nếu có hướng mà phần bậc hai bằng không, các hạng cao hơn có thể quyết định.

Ví dụ \(f(x,y)=x^2+y^4\) tại gốc có Taylor bậc hai là \(x^2\), không thấy tác động bậc bốn theo \(y\). Không được kết luận hàm hằng theo hướng \(y\) chỉ vì mô hình bậc hai bằng không ở hướng đó.

## 14. Bậc cao hơn có chi phí và phạm vi riêng

Một đa thức Taylor tổng bậc không quá \(p\) trong \(n\) biến có

\[
\binom{n+p}{p}
\]

đơn thức có thể xuất hiện. Chẳng hạn, bậc hai có

\[
1+n+\frac{n(n+1)}2
\]

hệ số độc lập khi dùng tính đối xứng. Với \(n=100\), con số là \(5151\).

Tăng bậc đòi nhiều thông tin đạo hàm hơn, có thể tốn bộ nhớ và công tính hơn. Nếu chỉ cần đánh giá dạng \(p^THp\), đôi khi có thể dùng tích Hessian–vectơ mà không lưu toàn bộ Hessian.

Một chặn dạng \(C\|h\|^{p+1}\) cho biết giảm bước làm chặn giảm theo lũy thừa tương ứng khi \(C\) vẫn dùng được trên vùng đó. Nó không bảo đảm cứ tăng bậc là xấp xỉ tốt hơn ở một điểm xa tùy ý: các hệ số đạo hàm có thể lớn và mô hình vẫn chỉ được kiểm soát trong vùng giả thiết.

Trong tính toán dấu phẩy động, nhiều hạng lớn trái dấu có thể triệt tiêu, khiến sai số đánh giá đa thức đáng kể. Sai số cắt Taylor và sai số tính toán đa thức là hai thành phần khác nhau của tổng sai số.

## 15. Taylor hữu hạn không đồng nghĩa chuỗi Taylor hội tụ về hàm

Công thức hữu hạn với phần dư là một phát biểu cục bộ theo một bậc cố định. Muốn cho bậc tăng đến vô hạn và thu lại hàm, cần kiểm soát phần dư theo bậc, không chỉ theo bước.

Ngay cả khả vi vô hạn cũng chưa đủ để hàm bằng chuỗi Taylor của nó. Một ví dụ là hàm không phụ thuộc \(y\):

\[
f(x,y)=
\begin{cases}
e^{-1/x^2},&x\ne0,\\
0,&x=0.
\end{cases}
\]

Mọi đạo hàm theo \(x\) tại \(0\) đều bằng không; các đạo hàm theo \(y\) cũng bằng không. Điều này theo từ việc nhân \(e^{-1/x^2}\) với bất kỳ lũy thừa hữu hạn nào của \(1/x\) vẫn cho giới hạn bằng không.

Mọi đa thức Taylor tại gốc đều bằng không, nhưng hàm dương tại mọi điểm có \(x\ne0\). Không có mâu thuẫn: với mỗi bậc hữu hạn, hàm nhỏ hơn mọi lũy thừa đủ gần gốc, song không bằng không trong một lân cận.

Cần phân biệt “có khai triển Taylor hữu hạn với phần dư” với “bằng một chuỗi lũy thừa hội tụ”.

## 16. Quy trình lập một ước lượng cục bộ

Có thể thực hiện theo các bước sau:

1. **Chọn điểm khai triển và độ dịch chuyển.** Viết rõ \(x=a+h\).
2. **Chọn bậc phù hợp mục tiêu.** Bậc một cho độ nhạy, bậc hai thêm độ cong, bậc cao khi cần và có đủ thông tin.
3. **Kiểm tra miền và tính trơn.** Giữ đoạn nối trong vùng các đạo hàm cần thiết tồn tại và được kiểm soát.
4. **Tính hệ số tại điểm khai triển.** Với bậc hai, cần giá trị, gradient và Hessian.
5. **Giữ mọi hạng hỗn hợp đúng tổng bậc.** Kiểm tra hệ số giai thừa.
6. **Chọn dạng phần dư.** Dùng Peano cho kết luận tiệm cận, Lagrange hoặc tích phân cho chặn số học.
7. **Báo giá trị cùng sai số và vùng hợp lệ.** Nếu tính trên máy, tách sai số cắt khỏi sai số đánh giá.

Đối với đa thức, khai triển trực tiếp là một cách dễ kiểm tra các hệ số. Đối với hàm hợp như \(e^{x+y}\), nhận diện một biến trung gian có thể làm công thức đơn giản hơn và cho chặn sát hơn.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Taylor quanh a dùng trực tiếp lũy thừa của x | Dùng độ dịch chuyển \(h=x-a\) |
| Chỉ cần các hạng thuần theo từng biến | Các hạng hỗn hợp mô tả tương tác và có thể là phần chính |
| Bậc p nghĩa mỗi biến có số mũ không quá p | Phải kiểm tra tổng bậc của đơn thức |
| Hệ số mọi hạng cấp ba đều chia cho 6 | Đa chỉ số và số cách xuất hiện tạo hệ số khác nhau cho hạng hỗn hợp |
| C² tự cho chặn phần dư bậc ba | C² cho Peano bậc hai; chặn bậc ba cần thêm kiểm soát |
| Điểm trung gian Lagrange là trung điểm | Chỉ biết nó nằm trên đoạn và phụ thuộc bước |
| Chặn đạo hàm tại điểm khai triển đủ cho cả đoạn | Cần chặn ở vùng có thể chứa điểm trung gian |
| Dùng chuẩn nào cũng giữ nguyên hằng số | Các chuẩn tương đương về hội tụ nhưng hằng số chặn có thể đổi |
| Mô hình bậc hai bằng không theo một hướng thì hàm hằng theo hướng đó | Các bậc cao hơn có thể quyết định |
| Tăng bậc luôn cải thiện mọi điểm trên miền | Tính địa phương và chặn phần dư vẫn phải được giữ |
| Khả vi vô hạn bảo đảm bằng chuỗi Taylor | Cần điều kiện hội tụ về hàm mạnh hơn |

## 18. Bài tập tự kiểm tra

### Bài 1: Taylor quanh điểm khác gốc

Cho \(f(x,y)=x^2+xy\). Tìm Taylor bậc hai quanh \((1,2)\), với \(h=x-1\), \(k=y-2\).

**Lời giải:** \(f(1,2)=3\), gradient bằng \((4,1)^T\), Hessian bằng \(\begin{bmatrix}2&1\\1&0\end{bmatrix}\). Do đó,

\[
T_2(h,k)=3+4h+k+h^2+hk.
\]

Vì hàm bậc hai, phần dư bằng không.

### Bài 2: Tổng bậc

Trong các đơn thức \(h^3,h^2k,hk,k^2,h^2k^2\), những hạng nào được giữ trong Taylor bậc hai?

**Lời giải:** Chỉ \(hk\) và \(k^2\), vì tổng bậc bằng hai. Hai hạng đầu có bậc ba; hạng cuối có bậc bốn.

### Bài 3: Hệ số hỗn hợp cấp ba

Nếu \(f_{xxy}(a,b)=10\), hệ số của \(h^2k\) trong Taylor bậc ba là bao nhiêu?

**Lời giải:** Hệ số là \(10/(2!1!)=5\).

### Bài 4: Chặn sai số bậc hai

Giả sử đạo hàm cấp ba theo chuẩn đa tuyến tính được chặn bởi \(M_3=12\) trên đoạn dịch chuyển, và \(\|h\|_2\le0.1\). Chặn sai số khi dùng \(T_2\) là bao nhiêu?

**Lời giải:**

\[
|R_2(h)|\le\frac{12}{6}(0.1)^3=0.002.
\]

### Bài 5: Chặn bằng chuẩn 1

Trong hai biến, mọi đạo hàm riêng tổng cấp ba có trị tuyệt đối không quá \(6\) trên đoạn. Với \(|h|+|k|\le0.1\), hãy chặn phần dư bậc hai.

**Lời giải:**

\[
|R_2(h,k)|\le\frac66(0.1)^3=0.001.
\]

Chặn yêu cầu cả các đạo hàm hỗn hợp cấp ba cùng được kiểm soát.

### Bài 6: Một hàm hợp đơn giản

Tìm Taylor bậc hai của \(e^{x-y}\) tại gốc.

**Lời giải:** Đặt \(s=x-y\). Đa thức là

\[
1+s+\frac{s^2}{2}
=1+x-y+\frac12x^2-xy+\frac12y^2.
\]

Dấu âm của hạng hỗn hợp đến từ bình phương \((x-y)^2\).

### Bài 7: Kiểm tra mức trơn trước khi báo bậc sai số

Biết \(f\in C^2\) gần \(a\). Có thể tự kết luận \(|f(a+h)-T_2(h)|\le C\|h\|_2^3\) với một hằng số hữu hạn không?

**Lời giải:** Không chỉ từ giả thiết đó. Kết luận chung là phần dư \(o(\|h\|_2^2)\). Muốn chặn bậc ba cần thêm thông tin, chẳng hạn đạo hàm cấp ba được chặn trên vùng thích hợp.

### Bài 8: Mô hình dự đoán giảm

Một bước có thay đổi theo mô hình bậc hai bằng \(-0.05\), và có chặn sai số mô hình \(|R_2|\le0.01\). Có thể bảo đảm hàm thực sự giảm không?

**Lời giải:** Có. Thay đổi thực không vượt quá \(-0.05+0.01=-0.04<0\), với điều kiện chặn phần dư đúng cho bước đó.

## 19. Những điểm cần ghi nhớ

Taylor nhiều biến là một đa thức theo độ dịch chuyển, giữ các đơn thức theo tổng bậc. Gradient cho phần bậc một, Hessian cho phần bậc hai, còn các đạo hàm hỗn hợp mô tả tương tác giữa các biến.

Công thức có thể suy ra từ Taylor một biến dọc đoạn nối điểm khai triển với điểm cần đánh giá. Cách suy ra này cũng cho các dạng phần dư và cho thấy vì sao đạo hàm phải được kiểm soát trên cả đoạn.

Khi dùng để ước lượng, cần báo cả mô hình, phần dư, chuẩn và vùng hợp lệ. Kết luận tiệm cận không tự là một chặn sai số số học, và một khai triển hữu hạn đúng không tự bảo đảm chuỗi Taylor vô hạn biểu diễn lại hàm.