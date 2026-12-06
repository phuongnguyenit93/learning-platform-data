# Quy tắc đạo hàm và quy tắc dây chuyền

Đạo hàm mô tả tốc độ thay đổi tức thời của một hàm số theo biến đầu vào. Khi xây dựng mô hình, tối ưu một hàm mục tiêu hoặc phân tích độ nhạy của chương trình, ta thường cần tính đạo hàm của những biểu thức được tạo từ nhiều hàm đơn giản. Các quy tắc đạo hàm cho phép tính những biểu thức đó có hệ thống mà không phải quay lại định nghĩa giới hạn ở mỗi bước.

Những quy tắc quan trọng gồm quy tắc hằng số, lũy thừa, tổng, tích và thương. **Quy tắc dây chuyền** đặc biệt quan trọng khi một hàm được đặt bên trong một hàm khác: ta lấy đạo hàm của hàm bên ngoài rồi nhân với đạo hàm của hàm bên trong. Nắm vững thứ tự áp dụng các quy tắc giúp tránh lỗi đại số và là nền tảng cho vi phân nhiều biến, tối ưu hóa và lan truyền ngược trong học máy.

## 1. Nhắc lại ý nghĩa của đạo hàm

Cho hàm số \(y=f(x)\). Đạo hàm của \(f\) tại \(x\), nếu giới hạn tồn tại, được định nghĩa:

\[
\boxed{
f'(x)=\lim_{h\to0}\frac{f(x+h)-f(x)}{h}
}.
\]

Tỷ số trong giới hạn là tốc độ thay đổi trung bình trên đoạn từ \(x\) đến \(x+h\). Khi \(h\) tiến về 0, nó mô tả tốc độ thay đổi tức thời.

Đạo hàm \(f'(x)\) có hai cách diễn giải quen thuộc:

- **Hình học:** hệ số góc của tiếp tuyến với đồ thị \(y=f(x)\) tại điểm có hoành độ \(x\), khi đạo hàm tồn tại.
- **Ứng dụng:** tốc độ thay đổi tức thời của đại lượng \(f(x)\) theo biến \(x\).

Ví dụ, nếu \(s(t)\) là vị trí của một vật theo thời gian, \(s'(t)\) là vận tốc tức thời. Nếu \(C(q)\) là chi phí để sản xuất \(q\) sản phẩm, \(C'(q)\) mô tả chi phí biên theo mô hình liên tục.

Ký hiệu đạo hàm có thể gồm:

\[
f'(x),\qquad \frac{dy}{dx},\qquad Df(x).
\]

Chúng biểu diễn cùng một ý tưởng trong các ngữ cảnh ký hiệu khác nhau. Với đạo hàm cấp hai, ta viết \(f''(x)\) hoặc \(\frac{d^2y}{dx^2}\).

## 2. Quy tắc đạo hàm của hằng số và hàm đồng nhất

Nếu \(c\) là hằng số, hàm \(f(x)=c\) không thay đổi khi x thay đổi. Do đó:

\[
\boxed{\frac{d}{dx}c=0}.
\]

Hàm đồng nhất \(f(x)=x\) có tốc độ thay đổi bằng 1:

\[
\boxed{\frac{d}{dx}x=1}.
\]

Ví dụ:

\[
\frac{d}{dx}(7)=0,\qquad
\frac{d}{dx}x=1.
\]

Đây là hai quy tắc cơ bản được dùng trong hầu hết các phép tính đạo hàm.

## 3. Quy tắc lũy thừa

Với số mũ nguyên dương \(n\):

\[
\boxed{\frac{d}{dx}x^n=nx^{n-1}}.
\]

Quy tắc này cũng áp dụng cho số mũ thực trong miền mà hàm \(x^n\) được xác định và khả vi. Chẳng hạn với \(x>0\), công thức đúng cho mọi số thực \(n\):

\[
\frac{d}{dx}x^n=nx^{n-1}.
\]

Ví dụ:

\[
\frac{d}{dx}x^5=5x^4,
\]

\[
\frac{d}{dx}x^{-2}=-2x^{-3},
\]

và với \(x>0\):

\[
\frac{d}{dx}\sqrt{x}
=\frac{d}{dx}x^{1/2}
=\frac{1}{2\sqrt{x}}.
\]

Khi số mũ không phải số nguyên, cần chú ý miền xác định. Ví dụ \(x^{1/2}\) là hàm thực trên \(x\geq0\), nhưng đạo hàm theo công thức trên chỉ hữu hạn khi \(x>0\).

### Ví dụ: Đạo hàm đa thức

Cho:

\[
f(x)=4x^5-3x^3+2x-8.
\]

Lấy đạo hàm từng hạng tử:

\[
\begin{aligned}
f'(x)
&=4\cdot5x^4-3\cdot3x^2+2-0\\
&=\boxed{20x^4-9x^2+2}.
\end{aligned}
\]

## 4. Quy tắc nhân với hằng số và quy tắc tổng

Nếu \(c\) là hằng số và \(f\) khả vi, ta có:

\[
\boxed{\frac{d}{dx}[cf(x)]=cf'(x)}.
\]

Đạo hàm của tổng hoặc hiệu bằng tổng hoặc hiệu các đạo hàm:

\[
\boxed{
\frac{d}{dx}[f(x)\pm g(x)]
=f'(x)\pm g'(x)
}.
\]

Quy tắc này mở rộng cho tổng hữu hạn:

\[
\frac{d}{dx}\left(\sum_{i=1}^{n}f_i(x)\right)
=\sum_{i=1}^{n}f_i'(x).
\]

Ví dụ:

\[
\begin{aligned}
f(x)&=3x^4+5\sin x-2e^x,\\
f'(x)&=12x^3+5\cos x-2e^x.
\end{aligned}
\]

Ta lấy đạo hàm từng thành phần, giữ nguyên hệ số hằng và cộng các kết quả.

## 5. Đạo hàm của hàm mũ và logarit

Với hàm mũ cơ số tự nhiên:

\[
\boxed{\frac{d}{dx}e^x=e^x}.
\]

Với cơ số \(a>0\), \(a\neq1\):

\[
\boxed{\frac{d}{dx}a^x=a^x\ln a}.
\]

Với logarit tự nhiên:

\[
\boxed{\frac{d}{dx}\ln x=\frac1x,\qquad x>0}.
\]

Với logarit cơ số \(a>0\), \(a\neq1\):

\[
\boxed{\frac{d}{dx}\log_a x=\frac{1}{x\ln a},\qquad x>0}.
\]

Ví dụ:

\[
\frac{d}{dx}(2^x)=2^x\ln2,
\qquad
\frac{d}{dx}\ln(3x)=\frac1x
\]

ở miền \(x>0\). Công thức thứ hai có thể kiểm tra bằng quy tắc dây chuyền: đạo hàm \(\ln(3x)\) là \(\frac{1}{3x}\cdot3=\frac1x\).

## 6. Đạo hàm của các hàm lượng giác cơ bản

Các công thức cơ bản, với góc đo bằng radian, là:

\[
\begin{aligned}
\frac{d}{dx}\sin x&=\cos x,\\
\frac{d}{dx}\cos x&=-\sin x,\\
\frac{d}{dx}\tan x&=\sec^2x,
\qquad \cos x\neq0.
\end{aligned}
\]

Trong đó \(\sec x=1/\cos x\). Với các hàm lượng giác ngược:

\[
\begin{aligned}
\frac{d}{dx}\arcsin x
&=\frac{1}{\sqrt{1-x^2}},\quad -1<x<1,\\
\frac{d}{dx}\arccos x
&=-\frac{1}{\sqrt{1-x^2}},\quad -1<x<1,\\
\frac{d}{dx}\arctan x
&=\frac{1}{1+x^2},\quad x\in\mathbb{R}.
\end{aligned}
\]

Nếu góc được đo bằng độ thay vì radian, các công thức đạo hàm lượng giác phải có thêm hệ số chuyển đổi \(\pi/180\). Trong giải tích, radian là đơn vị chuẩn để dùng các công thức trên.

## 7. Quy tắc tích

Đạo hàm của tích hai hàm khả vi không phải là tích hai đạo hàm. Quy tắc đúng là:

\[
\boxed{
\frac{d}{dx}[f(x)g(x)]
=f'(x)g(x)+f(x)g'(x)
}.
\]

Có thể ghi nhớ: đạo hàm hàm thứ nhất nhân hàm thứ hai, cộng hàm thứ nhất nhân đạo hàm hàm thứ hai.

### Ví dụ

Cho:

\[
y=x^2\sin x.
\]

Đặt \(f(x)=x^2\), \(g(x)=\sin x\). Khi đó \(f'(x)=2x\), \(g'(x)=\cos x\), nên:

\[
\boxed{y'=2x\sin x+x^2\cos x}.
\]

Nếu nhầm thành \(2x\cos x\), ta đã lấy tích hai đạo hàm và bỏ mất hai hạng tử theo quy tắc tích.

Quy tắc tích mở rộng cho ba hàm:

\[
\frac{d}{dx}(fgh)
=f'gh+fg'h+fgh'.
\]

Với nhiều thừa số, mỗi hạng tử lấy đạo hàm đúng một thừa số và giữ nguyên các thừa số còn lại.

## 8. Quy tắc thương

Với \(g(x)\neq0\), đạo hàm của thương hai hàm khả vi là:

\[
\boxed{
\left(\frac{f}{g}\right)'
=\frac{f'g-fg'}{g^2}
}.
\]

Thứ tự trong tử số cần được giữ đúng: đạo hàm tử nhân mẫu, trừ tử nhân đạo hàm mẫu.

### Ví dụ

Cho:

\[
y=\frac{x^2+1}{x-2},\qquad x\neq2.
\]

Ta có:

\[
f=x^2+1,\quad f'=2x,\qquad
g=x-2,\quad g'=1.
\]

Áp dụng quy tắc thương:

\[
\begin{aligned}
y'
&=\frac{2x(x-2)-(x^2+1)}{(x-2)^2}\\
&=\frac{x^2-4x-1}{(x-2)^2}.
\end{aligned}
\]

Một cách khác là viết thương thành tích với \(g^{-1}\) rồi dùng quy tắc tích và quy tắc dây chuyền. Cả hai cách cho cùng kết quả.

## 9. Quy tắc dây chuyền: đạo hàm của hàm hợp

Quy tắc dây chuyền được dùng khi biến \(x\) ảnh hưởng đến kết quả thông qua một hàm trung gian. Giả sử:

\[
y=f(u),\qquad u=g(x).
\]

Khi đó \(y=f(g(x))\), và nếu các hàm khả vi tại những điểm tương ứng:

\[
\boxed{
\frac{dy}{dx}
=\frac{dy}{du}\cdot\frac{du}{dx}
}.
\]

Viết theo ký hiệu hàm:

\[
\boxed{
(f\circ g)'(x)=f'(g(x))g'(x)
}.
\]

Nói bằng lời:

1. Lấy đạo hàm của hàm bên ngoài, vẫn giữ biểu thức bên trong.
2. Nhân với đạo hàm của hàm bên trong.

### Ví dụ 1: Hàm lũy thừa của biểu thức tuyến tính

Cho:

\[
y=(3x+2)^5.
\]

Đặt \(u=3x+2\), khi đó \(y=u^5\). Ta có:

\[
\frac{dy}{du}=5u^4,\qquad
\frac{du}{dx}=3.
\]

Vậy:

\[
\begin{aligned}
\frac{dy}{dx}
&=5u^4\cdot3\\
&=\boxed{15(3x+2)^4}.
\end{aligned}
\]

Nếu chỉ viết \(5(3x+2)^4\), ta đã quên nhân đạo hàm của hàm bên trong là 3.

### Ví dụ 2: Hàm lượng giác của đa thức

Cho:

\[
y=\sin(x^2+1).
\]

Hàm bên ngoài là \(\sin u\), hàm bên trong là \(u=x^2+1\). Do đó:

\[
\boxed{y'=2x\cos(x^2+1)}.
\]

### Ví dụ 3: Logarit của hàm

Cho:

\[
y=\ln(1+x^2).
\]

Áp dụng quy tắc dây chuyền:

\[
y'=\frac{1}{1+x^2}\cdot2x
=\boxed{\frac{2x}{1+x^2}}.
\]

## 10. Hàm hợp nhiều tầng

Một biểu thức có thể gồm nhiều lớp hàm lồng nhau. Khi đó ta áp dụng quy tắc dây chuyền từ ngoài vào trong, nhân đạo hàm của từng lớp.

Ví dụ:

\[
y=e^{\sin(2x^3-1)}.
\]

Đặt:

\[
u=2x^3-1,\qquad v=\sin u,\qquad y=e^v.
\]

Các đạo hàm từng tầng:

\[
\frac{dy}{dv}=e^v,\qquad
\frac{dv}{du}=\cos u,\qquad
\frac{du}{dx}=6x^2.
\]

Nhân lại:

\[
\begin{aligned}
\frac{dy}{dx}
&=\frac{dy}{dv}\frac{dv}{du}\frac{du}{dx}\\
&=e^v\cos u\cdot6x^2\\
&=\boxed{6x^2e^{\sin(2x^3-1)}
\cos(2x^3-1)}.
\end{aligned}
\]

Một cách trình bày an toàn là đặt tên cho từng biểu thức trung gian, tính đạo hàm từng tầng rồi thay ngược vào kết quả cuối.

## 11. Kết hợp quy tắc tích, thương và dây chuyền

Trong bài toán thực tế, một biểu thức thường cần nhiều quy tắc cùng lúc. Ta nên nhận diện cấu trúc bên ngoài trước, sau đó tiếp tục đạo hàm các thành phần bên trong.

### Ví dụ: Tích có một hàm hợp

Cho:

\[
y=x^2e^{3x}.
\]

Dùng quy tắc tích:

\[
y'=2xe^{3x}+x^2\frac{d}{dx}e^{3x}.
\]

Dùng quy tắc dây chuyền:

\[
\frac{d}{dx}e^{3x}=3e^{3x}.
\]

Vậy:

\[
\boxed{y'=e^{3x}(2x+3x^2)}.
\]

### Ví dụ: Thương có hàm hợp

Cho:

\[
y=\frac{\sin(2x)}{x^2+1}.
\]

Đặt \(f=\sin(2x)\), \(g=x^2+1\). Ta có:

\[
f'=2\cos(2x),\qquad g'=2x.
\]

Theo quy tắc thương:

\[
\boxed{
y'=\frac{2(x^2+1)\cos(2x)-2x\sin(2x)}
{(x^2+1)^2}
}.
\]

## 12. Đạo hàm hàm ngược

Nếu \(f\) khả vi và có hàm ngược \(f^{-1}\) trong một lân cận thích hợp, đồng thời \(f'(x)\neq0\), thì:

\[
\boxed{
(f^{-1})'(y)
=\frac{1}{f'(f^{-1}(y))}
}.
\]

Ý tưởng xuất phát từ:

\[
f(f^{-1}(y))=y.
\]

Lấy đạo hàm theo y và dùng quy tắc dây chuyền:

\[
f'(f^{-1}(y))(f^{-1})'(y)=1.
\]

Giải ra công thức trên.

Ví dụ, hàm \(f(x)=e^x\) có hàm ngược là \(\ln x\). Vì \(f'(x)=e^x\), nên:

\[
(\ln x)'=\frac{1}{e^{\ln x}}=\frac1x,\qquad x>0.
\]

Điều kiện \(f'(x)\neq0\) là cần thiết cho công thức dạng này tại điểm đang xét. Nếu đạo hàm bằng 0, hàm ngược có thể không khả vi tại giá trị tương ứng.

## 13. Đạo hàm hàm ẩn

Không phải lúc nào ta cũng biểu diễn được \(y\) tường minh dưới dạng \(y=f(x)\). Một quan hệ như:

\[
x^2+y^2=25
\]

định nghĩa \(y\) một cách ẩn theo x trên từng nhánh thích hợp.

Ta lấy đạo hàm hai vế theo x. Vì y phụ thuộc vào x, quy tắc dây chuyền cho:

\[
2x+2y\frac{dy}{dx}=0.
\]

Giải theo đạo hàm:

\[
\boxed{\frac{dy}{dx}=-\frac{x}{y}},\qquad y\neq0.
\]

Kết quả mô tả hệ số góc tiếp tuyến của đường tròn tại những điểm có \(y\neq0\). Tại các điểm \(y=0\), tiếp tuyến đứng và đạo hàm \(dy/dx\) không hữu hạn.

### Ví dụ khác

Cho:

\[
x^2+xy+y^2=7.
\]

Lấy đạo hàm theo x:

\[
2x+\left(x\frac{dy}{dx}+y\right)
+2y\frac{dy}{dx}=0.
\]

Nhóm các hạng tử chứa \(dy/dx\):

\[
(x+2y)\frac{dy}{dx}=-(2x+y).
\]

Do đó:

\[
\boxed{
\frac{dy}{dx}=-\frac{2x+y}{x+2y}
}
\]

khi \(x+2y\neq0\).

## 14. Đạo hàm logarit

Khi một hàm là tích, thương hoặc lũy thừa phức tạp, lấy logarit tự nhiên hai vế có thể làm phép tính đơn giản hơn. Phương pháp này gọi là **lấy đạo hàm logarit**.

Ví dụ:

\[
y=x^x,\qquad x>0.
\]

Lấy logarit:

\[
\ln y=x\ln x.
\]

Lấy đạo hàm hai vế theo x, dùng quy tắc dây chuyền ở vế trái và quy tắc tích ở vế phải:

\[
\frac{y'}{y}=\ln x+1.
\]

Vì \(y=x^x\), suy ra:

\[
\boxed{y'=x^x(\ln x+1)},\qquad x>0.
\]

Phương pháp này hữu ích khi cả cơ số và số mũ đều phụ thuộc vào biến. Cần chú ý miền xác định khi lấy logarit; trong số thực, biểu thức bên trong logarit phải dương.

## 15. Bảng tóm tắt các quy tắc

Với các hàm khả vi và các biểu thức được xác định trên miền đang xét:

| Hàm | Đạo hàm |
|---|---|
| \(c\) | \(0\) |
| \(x\) | \(1\) |
| \(x^n\) | \(nx^{n-1}\) |
| \(cf\) | \(cf'\) |
| \(f+g\) | \(f'+g'\) |
| \(fg\) | \(f'g+fg'\) |
| \(f/g\) | \((f'g-fg')/g^2\), \(g\neq0\) |
| \(f(g(x))\) | \(f'(g(x))g'(x)\) |
| \(e^x\) | \(e^x\) |
| \(\ln x\) | \(1/x\), \(x>0\) |
| \(\sin x\) | \(\cos x\) |
| \(\cos x\) | \(-\sin x\) |
| \(\tan x\) | \(\sec^2x\), \(\cos x\neq0\) |

## 16. Ứng dụng trong khoa học máy tính

### Tối ưu hóa hàm mục tiêu

Trong tối ưu hóa một biến, đạo hàm cho biết hướng thay đổi cục bộ của hàm mục tiêu. Nếu \(f'(x)>0\), hàm tăng tại điểm đó theo nghĩa đạo hàm dương; nếu \(f'(x)<0\), hàm giảm cục bộ. Điểm bên trong miền mà \(f'(x)=0\) là điểm tới hạn cần được kiểm tra thêm, không tự động là cực tiểu.

Ví dụ, hàm mất mát đơn giản:

\[
L(w)=(aw-b)^2
\]

có đạo hàm:

\[
L'(w)=2a(aw-b).
\]

Đạo hàm cho biết cách thay đổi tham số \(w\) ảnh hưởng đến mất mát. Các thuật toán tối ưu dựa trên gradient dùng thông tin này để cập nhật tham số.

### Lan truyền ngược trong mạng nơ-ron

Một mạng nơ-ron là chuỗi các phép biến đổi và hàm kích hoạt. Đầu ra là hàm hợp của nhiều lớp. Quy tắc dây chuyền cho phép tính đạo hàm của hàm mất mát theo tham số ở từng lớp bằng cách truyền các đạo hàm qua chuỗi phép biến đổi.

Ở một chuỗi vô hướng:

\[
z=f(g(h(x))),
\]

ta có:

\[
\frac{dz}{dx}
=f'(g(h(x)))g'(h(x))h'(x).
\]

Mạng nơ-ron nhiều chiều dùng phiên bản ma trận của quy tắc dây chuyền, trong đó đạo hàm được biểu diễn bằng ma trận Jacobian. Đây là nền tảng toán học của backpropagation.

### Phân tích độ nhạy

Nếu \(y=f(x)\) mô tả đầu ra của một chương trình hoặc mô hình theo tham số đầu vào, đạo hàm \(f'(x)\) cho biết đầu ra nhạy đến mức nào với thay đổi nhỏ của x. Giá trị đạo hàm có độ lớn lớn cho thấy một thay đổi nhỏ của đầu vào có thể tạo ra thay đổi lớn ở đầu ra quanh điểm đang xét.

### Tốc độ và chi phí

Đạo hàm có thể mô tả tốc độ thay đổi của độ trễ, mức sử dụng tài nguyên hoặc chi phí theo tải. Chẳng hạn, nếu \(C(n)\) là chi phí ước lượng theo kích thước đầu vào \(n\), đạo hàm \(C'(n)\) mô tả tốc độ tăng cục bộ của chi phí trong mô hình liên tục. Đối với thuật toán rời rạc, cần diễn giải kết quả như một xấp xỉ hoặc dùng sai phân hữu hạn khi thích hợp.

## 17. Kiểm tra đạo hàm bằng sai phân hữu hạn

Đạo hàm có thể được xấp xỉ số bằng sai phân tiến:

\[
f'(x)\approx\frac{f(x+h)-f(x)}{h}
\]

với \(h\) nhỏ. Một xấp xỉ thường chính xác hơn là sai phân trung tâm:

\[
\boxed{
f'(x)\approx\frac{f(x+h)-f(x-h)}{2h}
}.
\]

Sai phân trung tâm thường có sai số cắt cụt bậc \(O(h^2)\) khi hàm đủ trơn, trong khi sai phân tiến có sai số cắt cụt bậc \(O(h)\). Tuy nhiên, chọn h quá nhỏ có thể làm sai số làm tròn dấu phẩy động trở nên đáng kể.

Ví dụ Python:

~~~python
def f(x):
    return x**3 + 2*x


def derivative_central(function, x, h=1e-5):
    return (function(x + h) - function(x - h)) / (2 * h)


x = 2.0
approximation = derivative_central(f, x)
exact = 3 * x**2 + 2

print(approximation)
print(exact)
~~~

Với hàm \(f(x)=x^3+2x\), đạo hàm chính xác là \(3x^2+2\). Sai phân hữu hạn là công cụ kiểm tra gần đúng, không thay thế chứng minh hoặc công thức đạo hàm giải tích.

## 18. Quy trình tính đạo hàm một biểu thức phức hợp

Khi gặp một biểu thức mới, có thể thực hiện theo thứ tự:

1. **Xác định miền xác định:** kiểm tra mẫu số khác 0, đối số logarit dương, căn thức hợp lệ và miền của hàm lượng giác ngược.
2. **Nhìn cấu trúc ngoài cùng:** biểu thức là tổng, tích, thương hay hàm hợp?
3. **Chọn quy tắc tương ứng:** không dùng quy tắc tích cho tổng hoặc quy tắc dây chuyền cho hai hàm chỉ cộng với nhau.
4. **Đặt biến trung gian nếu cần:** giúp nhìn rõ các tầng của hàm hợp.
5. **Tính đạo hàm từng thành phần:** giữ đúng các hệ số và đạo hàm của hàm bên trong.
6. **Thay lại biểu thức ban đầu:** kiểm tra kết quả đã được viết theo biến x.
7. **Rút gọn và kiểm tra:** thử một giá trị đơn giản hoặc so sánh với sai phân hữu hạn nếu có thể.

## 19. Lỗi thường gặp

- **Quên đạo hàm của hàm bên trong:** với \(\sin(3x)\), kết quả là \(3\cos(3x)\), không phải chỉ \(\cos(3x)\).
- **Nhầm quy tắc tích:** \((fg)'\) là \(f'g+fg'\), không phải \(f'g'\).
- **Sai thứ tự quy tắc thương:** tử số phải là \(f'g-fg'\).
- **Bỏ bình phương mẫu trong quy tắc thương:** mẫu số là \(g^2\).
- **Đạo hàm tổng thành tích:** đạo hàm của \(f+g\) là \(f'+g'\).
- **Không phân biệt hàm hợp và tích:** \(\sin(x^2)\) là hàm hợp, còn \(x^2\sin x\) là tích hai hàm.
- **Quên điều kiện miền:** \(\ln x\) yêu cầu \(x>0\); thương yêu cầu mẫu khác 0.
- **Dùng công thức lượng giác với góc độ:** các công thức chuẩn giả định góc tính bằng radian.
- **Coi \(f'(x)=0\) chắc chắn là cực trị:** điểm dừng có thể là cực đại, cực tiểu hoặc điểm uốn nằm ngang.
- **Chọn bước sai phân quá nhỏ:** sai số làm tròn có thể làm xấp xỉ kém đi dù h nhỏ hơn.

## 20. Bài tập tự kiểm tra

**Bài 1.** Tính đạo hàm:

\[
f(x)=5x^4-3x^2+7.
\]

**Đáp án:**

\[
f'(x)=20x^3-6x.
\]

**Bài 2.** Tính đạo hàm:

\[
y=(x^2+1)\cos x.
\]

**Đáp án:** Dùng quy tắc tích:

\[
y'=2x\cos x-(x^2+1)\sin x.
\]

**Bài 3.** Tính đạo hàm:

\[
y=\frac{2x+1}{x^2+1}.
\]

**Đáp án:** Dùng quy tắc thương:

\[
\begin{aligned}
y'
&=\frac{2(x^2+1)-(2x+1)2x}{(x^2+1)^2}\\
&=\frac{-2x^2-2x+2}{(x^2+1)^2}.
\end{aligned}
\]

**Bài 4.** Tính đạo hàm:

\[
y=\sqrt{4x^2+3}.
\]

**Đáp án:** Viết \(y=(4x^2+3)^{1/2}\), áp dụng quy tắc dây chuyền:

\[
y'=\frac12(4x^2+3)^{-1/2}\cdot8x
=\frac{4x}{\sqrt{4x^2+3}}.
\]

**Bài 5.** Tính đạo hàm:

\[
y=\ln(\sin x)
\]

trên miền \(\sin x>0\).

**Đáp án:**

\[
y'=\frac{1}{\sin x}\cos x=\cot x.
\]

**Bài 6.** Cho quan hệ \(x^2+xy+y^2=7\). Tìm \(dy/dx\).

**Đáp án:** Lấy đạo hàm ẩn:

\[
2x+y+x\frac{dy}{dx}+2y\frac{dy}{dx}=0.
\]

Suy ra:

\[
\frac{dy}{dx}=-\frac{2x+y}{x+2y},
\]

khi \(x+2y\neq0\).

**Bài 7.** Tính đạo hàm \(y=x^x\) với \(x>0\).

**Đáp án:** Lấy logarit hai vế:

\[
\ln y=x\ln x.
\]

Lấy đạo hàm:

\[
\frac{y'}y=\ln x+1.
\]

Do đó:

\[
y'=x^x(\ln x+1).
\]

**Bài 8.** Dùng sai phân trung tâm với \(h\) nhỏ để xấp xỉ đạo hàm của \(f(x)=x^2\) tại \(x=3\). Giá trị chính xác là bao nhiêu?

**Đáp án:** Công thức sai phân trung tâm:

\[
\frac{f(3+h)-f(3-h)}{2h}
=\frac{(3+h)^2-(3-h)^2}{2h}
=6.
\]

Đạo hàm chính xác \(f'(x)=2x\), nên \(f'(3)=6\). Với hàm bậc hai này, sai phân trung tâm cho kết quả chính xác trong số học lý tưởng với mọi \(h\neq0\).

Các quy tắc đạo hàm giúp phân rã một biểu thức phức tạp thành những phép tính nhỏ có thể kiểm tra. Quy tắc tích và thương xử lý các phép toán giữa hàm, còn quy tắc dây chuyền xử lý quan hệ lồng nhau giữa các hàm. Khi luôn kiểm tra miền xác định và giữ đủ đạo hàm của từng tầng, ta có thể áp dụng giải tích một biến vào tối ưu hóa, phân tích độ nhạy và các thuật toán học máy một cách đáng tin cậy.
