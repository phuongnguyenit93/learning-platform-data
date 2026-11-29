# Đạo hàm và tốc độ biến thiên cục bộ

Một hàm số cho biết đầu ra tại từng đầu vào. Đạo hàm trả lời câu hỏi tinh hơn: **khi đầu vào thay đổi rất nhỏ quanh một điểm, đầu ra thay đổi theo tốc độ nào?**

Câu hỏi này xuất hiện khi đọc vận tốc tức thời, phân tích độ nhạy của một công thức, xấp xỉ một phép tính và khảo sát một mô hình chi phí. Đạo hàm cũng là nền tảng của nhiều phương pháp tối ưu hóa, nhưng trước hết cần hiểu nó như một giới hạn và một mô tả tuyến tính ở gần điểm đang xét.

Bài học xét hàm thực của một biến thực. Khi nói một hàm có đạo hàm tại một điểm trong miền, ta mặc định đạo hàm là một số thực hữu hạn; trường hợp đầu mút hoặc tốc độ dốc tiến ra vô cực sẽ được phân biệt riêng.

## 1. Tốc độ trung bình trên một khoảng

Cho hàm \(f\), hai đầu vào khác nhau \(a\) và \(a+h\), với \(h\ne0\), đều thuộc miền xác định. Tỷ số:

\[
\boxed{\frac{f(a+h)-f(a)}{h}}
\]

là tốc độ biến thiên trung bình từ đầu vào \(a\) đến \(a+h\). Tử số là mức thay đổi đầu ra; mẫu số là mức thay đổi đầu vào.

Về hình học, đây là hệ số góc của đường cát tuyến đi qua hai điểm:

\[
(a,f(a)),\qquad(a+h,f(a+h)).
\]

### Ví dụ bình phương

Với \(f(x)=x^2\) và \(a=3\):

\[
\frac{f(3+h)-f(3)}h
=\frac{(3+h)^2-9}{h}
=\frac{6h+h^2}{h}=6+h,
\qquad h\ne0.
\]

Một số giá trị:

| \(h\) | \(f(3+h)-f(3)\) | Tốc độ trung bình |
|---:|---:|---:|
| 1 | 7 | 7 |
| 0.1 | 0.61 | 6.1 |
| 0.01 | 0.0601 | 6.01 |
| -0.1 | -0.59 | 5.9 |
| -0.01 | -0.0599 | 5.99 |

Khi \(h\) gần 0 từ cả hai phía, tốc độ trung bình gần 6. Ta muốn dùng giá trị giới hạn đó để mô tả tốc độ tại chính đầu vào 3.

## 2. Định nghĩa đạo hàm tại một điểm

Giả sử \(f\) được xác định trên một khoảng mở chứa \(a\). Nếu giới hạn hữu hạn sau tồn tại, ta gọi nó là đạo hàm của \(f\) tại \(a\):

\[
\boxed{f'(a)=\lim_{h\to0}\frac{f(a+h)-f(a)}{h}.}
\]

Cách viết tương đương là:

\[
\boxed{f'(a)=\lim_{x\to a}\frac{f(x)-f(a)}{x-a}.}
\]

Trong thương sai phân, luôn xét \(h\ne0\), hoặc \(x\ne a\). Ta không thế trực tiếp \(h=0\) vào một phân thức \(0/0\). Đạo hàm là giới hạn của các tỷ số hợp lệ khi bước thay đổi tiến về 0.

Với ví dụ ở trên:

\[
f'(3)=\lim_{h\to0}(6+h)=6.
\]

### 2.1. Đạo hàm là một số ở điểm đã chọn

\(f'(3)=6\) là một giá trị cụ thể. Nếu tính đạo hàm tại mọi điểm mà nó tồn tại, ta có một hàm mới \(f'\). Với \(f(x)=x^2\):

\[
\begin{aligned}
f'(a)
&=\lim_{h\to0}\frac{(a+h)^2-a^2}{h}\\
&=\lim_{h\to0}(2a+h)=2a.
\end{aligned}
\]

Vì vậy hàm đạo hàm là \(f'(x)=2x\), xác định trên toàn \(\mathbb R\).

Miền của \(f'\) không nhất thiết bằng miền của \(f\). Một hàm có thể có giá trị tại một điểm nhưng không có đạo hàm tại điểm đó.

### 2.2. Các ký hiệu thường gặp

Có thể viết \(f'(x)\), \(y'\), \(df/dx\) hoặc \(dy/dx\) tùy ngữ cảnh. Ký hiệu Leibniz \(dy/dx\) làm rõ biến đầu vào là \(x\).

Dù có hình thức giống một phân số, định nghĩa đạo hàm vẫn là một giới hạn. Những phép biến đổi ký hiệu liên quan đến \(dy,dx\) cần được đặt trong các quy tắc hợp lệ, không chỉ thao tác như hai số tùy ý.

## 3. Đạo hàm một phía và điểm biên

Đạo hàm hai phía đòi hỏi hai giới hạn:

\[
f'_+(a)=\lim_{h\to0^+}\frac{f(a+h)-f(a)}h,
\]

\[
f'_-(a)=\lim_{h\to0^-}\frac{f(a+h)-f(a)}h
\]

đều tồn tại hữu hạn và bằng nhau.

Nếu \(a\) là đầu mút miền, có thể chỉ xét được một phía. Ví dụ hàm \(f(x)=x^2\) trên miền \([0,+\infty)\) có đạo hàm phải tại 0 bằng 0. Đây là kết luận một phía theo miền đã cho, cần được nêu rõ khi khác với quy ước hai phía tại điểm trong.

Với \(f(x)=\sqrt x\), đạo hàm trên \((0,+\infty)\) bằng \(1/(2\sqrt x)\). Nhưng tại 0:

\[
\frac{\sqrt h-0}{h}=\frac1{\sqrt h}\to+\infty
\qquad(h\to0^+).
\]

Do đó không có đạo hàm phải hữu hạn tại 0. Có thể mô tả đồ thị có tiếp tuyến đứng ở đó, nhưng không ghi một số thực hữu hạn cho đạo hàm.

## 4. Đường tiếp tuyến và tốc độ tức thời

Nếu \(f'(a)\) tồn tại hữu hạn, đường tiếp tuyến tại \((a,f(a))\) có phương trình:

\[
\boxed{y=f(a)+f'(a)(x-a).}
\]

Hệ số góc là \(f'(a)\), còn điểm đi qua là \((a,f(a))\). Hai thông tin đều cần thiết để xác định đường thẳng.

Với \(f(x)=x^2\), \(a=3\):

\[
y=9+6(x-3)=6x-9.
\]

Không phải \(y=6x\), vì đường thẳng đó không đi qua điểm \((3,9)\).

Hình dưới minh họa một ví dụ khác: trên đồ thị \(y=x^2\), cát tuyến từ \(x=1\) đến \(x=2\) có hệ số góc 3, còn tiếp tuyến tại \(x=1\) có hệ số góc 2.

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 460 320" role="img" aria-labelledby="derivative-title derivative-desc">
  <title id="derivative-title">Cát tuyến và tiếp tuyến của đồ thị x bình phương</title>
  <desc id="derivative-desc">Đường cong x bình phương, cát tuyến qua một, một và hai, bốn có hệ số góc ba, tiếp tuyến tại một, một có hệ số góc hai.</desc>
  <rect width="460" height="320" fill="#ffffff"/>
  <g stroke="#dbe2ea" stroke-width="1">
    <path d="M120 40V290M160 40V290M80 210H205M80 90H205"/>
  </g>
  <g stroke="#334155" stroke-width="1.5" fill="none">
    <path d="M50 250H225M80 300V25M220 246L225 250L220 254M76 30L80 25L84 30"/>
  </g>
  <path d="M80 250Q126 250 172 38.4" fill="none" stroke="#2563eb" stroke-width="3"/>
  <path d="M100 270L168 66" fill="none" stroke="#d97706" stroke-width="2" stroke-dasharray="6 4"/>
  <path d="M80 290L188 74" fill="none" stroke="#059669" stroke-width="2"/>
  <g fill="#1e293b"><circle cx="120" cy="210" r="4"/><circle cx="160" cy="90" r="4"/></g>
  <g fill="#334155" font-family="sans-serif" font-size="13">
    <text x="67" y="269">0</text><text x="116" y="269">1</text><text x="156" y="269">2</text>
    <text x="62" y="214">1</text><text x="62" y="94">4</text><text x="235" y="254">x</text><text x="90" y="25">y</text>
    <text x="245" y="70" fill="#2563eb">Đồ thị y = x²</text>
    <text x="245" y="105" fill="#d97706">Cát tuyến: y = 3x − 2</text>
    <text x="245" y="140" fill="#059669">Tiếp tuyến: y = 2x − 1</text>
    <text x="245" y="185">Điểm tiếp xúc: (1, 1)</text>
    <text x="245" y="220">f′(1) = 2</text>
  </g>
</svg>

Tiếp tuyến không bắt buộc chỉ chạm đồ thị tại một điểm trên toàn miền. Nó cũng có thể cắt xuyên qua đồ thị, như tiếp tuyến \(y=0\) của \(y=x^3\) tại 0. Ý nghĩa của tiếp tuyến là mô tả bậc nhất ở gần điểm xét, không phải quy tắc về số giao điểm toàn cục.

### 4.1. Vận tốc tức thời và đơn vị

Nếu \(s(t)\) là vị trí theo thời gian, \(s'(t)\) là vận tốc tức thời. Nếu \(s\) đo bằng mét và \(t\) đo bằng giây, đạo hàm có đơn vị mét trên giây.

Ví dụ mô hình \(s(t)=t^2\), với hệ đơn vị tương ứng, cho \(s'(3)=6\). Vận tốc trung bình trên một khoảng quanh thời điểm 3 tiến gần 6 khi khoảng thời gian co lại.

Vận tốc có dấu theo trục tọa độ. Tốc độ theo nghĩa độ lớn chuyển động là \(|s'(t)|\) trong mô hình một chiều. Giá trị vị trí dương không buộc vận tốc dương.

Tổng quát, đơn vị của đạo hàm là:

\[
\frac{\text{đơn vị đầu ra}}{\text{đơn vị đầu vào}}.
\]

## 5. Khả vi chính là xấp xỉ tuyến tính cục bộ

Định nghĩa đạo hàm tương đương với việc viết được:

\[
\boxed{f(a+h)=f(a)+f'(a)h+r(h),}
\]

trong đó:

\[
\lim_{h\to0}\frac{r(h)}{|h|}=0.
\]

Hạng \(r(h)\) là phần dư nhỏ hơn bậc nhất theo độ lớn bước thay đổi. Ký hiệu thường dùng là \(r(h)=o(|h|)\).

Vì vậy, với \(h\) đủ nhỏ:

\[
\boxed{\Delta f=f(a+h)-f(a)\approx f'(a)h.}
\]

Hàm được thay gần đúng bằng một hàm affine tại điểm đang xét. Đây là nội dung của **tuyến tính hóa cục bộ**.

### 5.1. Ví dụ có phần dư chính xác

Với \(f(x)=x^2\), quanh \(a=3\):

\[
f(3+h)=9+6h+h^2.
\]

Phần tuyến tính là \(9+6h\), phần dư là \(h^2\). Tại \(h=0.01\):

\[
f(3.01)\approx9+6(0.01)=9.06,
\]

trong khi giá trị chính xác là 9.0601. Sai số bằng 0.0001.

Khi \(h\) giảm 10 lần trong ví dụ này, sai số giảm 100 lần. Nhưng tính chất sai số bậc hai đó đến từ cấu trúc riêng hoặc độ trơn bổ sung, không chỉ từ việc có đạo hàm.

### 5.2. Có đạo hàm chưa bảo đảm sai số bậc hai

Hàm \(f(x)=|x|^{3/2}\) có \(f'(0)=0\), vì:

\[
\frac{|h|^{3/2}}h
=\operatorname{sgn}(h)|h|^{1/2}\to0.
\]

Tuyến tính hóa tại 0 là hàm 0, nhưng phần dư bằng \(|h|^{3/2}\), không bị chặn bởi một hằng số nhân \(h^2\) khi \(h\to0\).

Muốn bảo đảm một chặn sai số bậc hai theo đạo hàm cấp hai, cần thêm giả thiết thích hợp về đạo hàm cấp hai trên một lân cận. Không gán mặc định cùng một mức sai số cho mọi hàm khả vi.

## 6. Có đạo hàm thì liên tục, nhưng chiều ngược lại sai

Nếu \(f'(a)\) tồn tại hữu hạn, với \(h\ne0\):

\[
f(a+h)-f(a)
=h\frac{f(a+h)-f(a)}h.
\]

Khi \(h\to0\), thừa số thứ nhất tiến về 0, thừa số thứ hai tiến về \(f'(a)\) hữu hạn. Do đó:

\[
f(a+h)-f(a)\to0.
\]

Suy ra \(f\) liên tục tại \(a\). Tóm lại:

\[
\boxed{\text{Khả vi tại }a\implies\text{liên tục tại }a.}
\]

Một hàm gián đoạn tại \(a\) không thể có đạo hàm hữu hạn tại đó.

Tuy nhiên, hàm liên tục có thể không có đạo hàm. Ví dụ \(f(x)=|x|\) liên tục tại 0, nhưng:

\[
\frac{|h|-0}{h}=
\begin{cases}
1,&h>0,\\
-1,&h<0.
\end{cases}
\]

Hai đạo hàm một phía khác nhau, nên \(f'(0)\) không tồn tại. Đồ thị có một góc nhọn ở gốc.

## 7. Những cơ chế làm đạo hàm không tồn tại

Có nhiều lý do khác nhau khiến giới hạn thương sai phân thất bại.

| Cơ chế | Ví dụ tại 0 | Điều xảy ra |
|---|---|---|
| Góc nhọn | \(f(x)=|x|\) | Hai giới hạn một phía bằng -1 và 1 |
| Độ dốc không hữu hạn | \(f(x)=\sqrt[3]x\) | Thương sai phân tiến ra \(+\infty\) |
| Dao động | \(f(x)=x\sin(1/x)\) khi \(x\ne0\), \(f(0)=0\) | Thương sai phân là \(\sin(1/h)\), không có giới hạn |
| Gián đoạn | Một hàm bậc thang có bước nhảy tại 0 | Vi phạm điều kiện liên tục cần thiết |

Trong ví dụ dao động, hàm vẫn liên tục tại 0 vì \(|x\sin(1/x)|\le|x|\). Nhưng tốc độ trung bình dao động giữa các giá trị, không tiến tới một hệ số góc duy nhất.

Với \(f(x)=\sqrt[3]x\), ta có:

\[
\frac{\sqrt[3]h}{h}=\frac1{|h|^{2/3}}.
\]

Hai phía cùng tiến về \(+\infty\), nhưng đó không là một đạo hàm hữu hạn theo quy ước đang dùng.

Các ví dụ này cho thấy quan sát “đồ thị trông liền nét” hoặc “giá trị hàm rất nhỏ” chưa đủ xác nhận khả vi.

## 8. Một số đạo hàm cơ bản từ định nghĩa

### 8.1. Hằng số và hàm affine

Nếu \(f(x)=c\):

\[
f'(a)=\lim_{h\to0}\frac{c-c}{h}=0.
\]

Nếu \(f(x)=mx+b\):

\[
f'(a)=\lim_{h\to0}\frac{m(a+h)+b-(ma+b)}h=m.
\]

Đạo hàm là hệ số góc cố định của đường thẳng. Việc thay đổi \(b\) chỉ dịch đồ thị lên hoặc xuống, không thay đổi tốc độ biến thiên.

### 8.2. Hàm nghịch đảo

Với \(f(x)=1/x\), tại \(a\ne0\):

\[
\begin{aligned}
f'(a)
&=\lim_{h\to0}\frac{1/(a+h)-1/a}{h}\\
&=\lim_{h\to0}\frac{-h}{a(a+h)h}\\
&=-\frac1{a^2}.
\end{aligned}
\]

Các bước chỉ dùng \(h\ne0\), \(a+h\ne0\), và xét \(h\) đủ gần 0 để nằm trong miền. Tại \(a=0\), hàm ban đầu không được định nghĩa nên không đặt câu hỏi đạo hàm của chính hàm đó tại 0.

### 8.3. Hàm căn bậc hai

Với \(f(x)=\sqrt x\), tại \(a>0\), nhân liên hợp:

\[
\begin{aligned}
f'(a)
&=\lim_{h\to0}\frac{\sqrt{a+h}-\sqrt a}{h}\\
&=\lim_{h\to0}\frac1{\sqrt{a+h}+\sqrt a}\\
&=\frac1{2\sqrt a}.
\end{aligned}
\]

Điều kiện \(a>0\) vừa bảo đảm có lân cận hai phía trong miền, vừa làm mẫu giới hạn khác 0. Trường hợp đầu mút \(a=0\) phải xét riêng.

## 9. Các quy tắc tính để sử dụng mô hình

Định nghĩa giới hạn cho ý nghĩa của đạo hàm. Khi tính nhiều biểu thức, các quy tắc giúp tránh khai triển lại từ đầu.

Nếu các hàm liên quan khả vi tại các điểm cần thiết:

\[
(\alpha f+\beta g)'=\alpha f'+\beta g',
\]

\[
(fg)'=f'g+fg',
\]

\[
\left(\frac fg\right)'=\frac{f'g-fg'}{g^2},
\qquad g\ne0,
\]

\[
\boxed{(f\circ g)'(x)=f'(g(x))g'(x).}
\]

Công thức cuối là quy tắc dây chuyền. Nó nối tốc độ của hàm ngoài theo đầu vào trung gian với tốc độ của đầu vào trung gian theo \(x\).

Một bảng cơ bản:

| Hàm | Đạo hàm | Miền hoặc quy ước cần chú ý |
|---|---|---|
| \(x^n\), \(n\) nguyên dương | \(nx^{n-1}\) | Trên \(\mathbb R\); trường hợp \(n=1\) cho hằng 1 |
| \(e^x\) | \(e^x\) | Mọi số thực |
| \(\ln x\) | \(1/x\) | \(x>0\) |
| \(\sin x\) | \(\cos x\) | Góc tính bằng radian |
| \(\cos x\) | \(-\sin x\) | Góc tính bằng radian |

### Ví dụ dây chuyền và đơn vị trung gian

Với \(F(x)=(3x+1)^2\), tốc độ của phép bình phương tại đầu vào \(3x+1\) là \(2(3x+1)\), còn tốc độ của \(3x+1\) theo \(x\) là 3. Vì vậy:

\[
F'(x)=2(3x+1)\cdot3=6(3x+1).
\]

Bỏ thừa số 3 là bỏ mất tốc độ thay đổi của đầu vào trung gian. Nếu hàm ngoài đo đầu ra theo một đại lượng trung gian, các đơn vị trong tích của quy tắc dây chuyền cũng triệt tiêu đúng để cho đơn vị đầu ra trên đầu vào ban đầu.

Các quy tắc không thay thế việc kiểm tra miền. Chẳng hạn đạo hàm của \(\ln(x-2)\) là \(1/(x-2)\) trên \(x>2\), dù biểu thức \(1/(x-2)\) tự nó còn tính được tại những số nhỏ hơn 2.

## 10. Đọc dấu của đạo hàm đúng phạm vi

Nếu \(f'(a)>0\), thì thương sai phân dương khi \(h\) đủ gần 0. Khi đó, so với chính điểm \(a\), các đầu vào ngay bên phải cho giá trị lớn hơn \(f(a)\), các đầu vào ngay bên trái cho giá trị nhỏ hơn.

Nếu \(f'(a)<0\), quan hệ đổi chiều. Nếu \(f'(a)=0\), phần thay đổi bậc nhất biến mất, nhưng các phần bậc cao hơn vẫn có thể tạo nhiều hành vi khác nhau.

| Hàm tại 0 | Đạo hàm tại 0 | Hành vi |
|---|---:|---|
| \(x^2\) | 0 | Cực tiểu |
| \(-x^2\) | 0 | Cực đại |
| \(x^3\) | 0 | Vẫn đi từ giá trị âm sang dương, không có cực trị |
| Hàm hằng 0 | 0 | Không đổi |

Một giá trị đạo hàm tại một điểm không tự chứng minh tính tăng giảm trên cả một khoảng. Với hàm khả vi trên một khoảng, điều kiện \(f'(x)>0\) tại **mọi** điểm trong khoảng cho tính tăng nghiêm ngặt; điều kiện \(f'(x)<0\) cho tính giảm nghiêm ngặt. Kết quả đó được giải thích đầy đủ bằng định lý giá trị trung bình.

Tương tự, \(f'(a)=0\) tại một điểm không có nghĩa hàm hằng quanh đó. Điều kiện đạo hàm bằng 0 trên toàn một khoảng mới bảo đảm hàm hằng trên khoảng ấy.

### 10.1. Đạo hàm và điểm cực trị

Nếu hàm khả vi tại một điểm cực trị nằm trong miền mở, đạo hàm tại đó phải bằng 0. Nhưng chiều ngược lại không đúng, như \(x^3\) ở trên.

Hàm có thể có cực trị ở nơi không khả vi, chẳng hạn \(|x|\) đạt cực tiểu tại 0. Hàm cũng có thể đạt cực trị tại đầu mút miền mà đạo hàm một phía không bằng 0: \(f(x)=x\) trên \([0,1]\) đạt cực tiểu tại 0.

Vì vậy tìm nghiệm \(f'(x)=0\) chỉ là một phần của việc tìm cực trị, không phải toàn bộ quy trình.

## 11. Đạo hàm như một độ nhạy cục bộ

Nếu đầu vào có nhiễu nhỏ \(\delta x\), tuyến tính hóa cho:

\[
\delta f=f(a+\delta x)-f(a)\approx f'(a)\delta x.
\]

Độ lớn \(|f'(a)|\) mô tả độ nhạy tuyệt đối bậc nhất của đầu ra đối với nhiễu đầu vào tại điểm đó. Dấu cho biết chiều thay đổi.

Ví dụ với \(f(x)=1/x\):

\[
|f'(a)|=\frac1{a^2}.
\]

Khi \(a\) gần 0 nhưng khác 0, một thay đổi đầu vào nhỏ có thể tạo thay đổi đầu ra lớn theo thang tuyệt đối. Điều này gắn với khoảng cách tới điểm bị loại khỏi miền.

### 11.1. Độ nhạy tương đối

Khi \(a\ne0\) và \(f(a)\ne0\), có thể viết gần đúng:

\[
\frac{\delta f}{f(a)}
\approx\frac{af'(a)}{f(a)}\frac{\delta x}{a}.
\]

Đại lượng:

\[
\boxed{\kappa(a)=\left|\frac{af'(a)}{f(a)}\right|}
\]

mô tả mức khuếch đại tương đối bậc nhất trong mô hình một biến này. Nó khác \(|f'(a)|\): một đạo hàm lớn về trị tuyệt đối có thể đi cùng đầu ra lớn nên độ nhạy tương đối vẫn vừa phải.

Chẳng hạn \(f(x)=1/x\) có \(\kappa(a)=1\) tại mọi \(a\ne0\), dù độ nhạy tuyệt đối tăng khi \(a\) gần 0. Các tỷ số tương đối không được dùng trực tiếp khi đầu vào hoặc đầu ra chuẩn hóa bằng 0.

Xấp xỉ độ nhạy là cục bộ. Nếu bước nhiễu đủ lớn để qua điểm không xác định hoặc tới vùng có hành vi khác, công thức bậc nhất không còn tự bảo đảm mô tả tốt.

## 12. Mô hình liên tục và thay đổi trên đầu vào nguyên

Trong phân tích thuật toán, kích thước đầu vào thường là số nguyên. Có thể mở rộng một mô hình chi phí sang biến thực để dùng giải tích, nhưng cần phân biệt hai đại lượng:

\[
T'(n)
\qquad\text{và}\qquad
T(n+1)-T(n).
\]

Với \(T(x)=x^2\):

\[
T'(n)=2n,
\qquad T(n+1)-T(n)=2n+1.
\]

Đạo hàm cho mức tăng bậc nhất của hàm mở rộng liên tục, còn hiệu sai phân là mức tăng chính xác khi kích thước nguyên tăng một đơn vị trong mô hình này.

Tổng quát, với \(T(x)=ax^2+bx+c\):

\[
T'(n)=2an+b,
\]

\[
T(n+1)-T(n)=2an+a+b.
\]

Khoảng cách giữa hai biểu thức là \(a\). Trong một số chế độ lớn, hiệu chỉnh đó nhỏ tương đối so với phần chính; nhưng không vì vậy mà hai đại lượng bằng nhau.

Ngoài ra, đạo hàm của một công thức chi phí không tự trở thành phép đo thời gian chạy thực tế. Các giả thiết về mô hình, cấu trúc dữ liệu và miền kích thước vẫn phải được giữ rõ.

## 13. Xấp xỉ đạo hàm bằng tính toán số

Khi chỉ có thể tính giá trị hàm, một xấp xỉ thường dùng là sai phân tiến:

\[
D_h^+f(a)=\frac{f(a+h)-f(a)}h.
\]

Nếu có thể đánh giá cả hai phía, dùng sai phân trung tâm:

\[
D_h^0f(a)=\frac{f(a+h)-f(a-h)}{2h}.
\]

Các công thức này trả một xấp xỉ với \(h\ne0\), không phải định nghĩa lại đạo hàm bằng một bước cố định.

Với các giả thiết độ trơn thích hợp trên lân cận, sai số cắt cụt của sai phân tiến có thể ở bậc \(O(h)\), còn sai phân trung tâm ở bậc \(O(h^2)\). Chẳng hạn các chặn tương ứng có thể được suy ra khi đạo hàm cấp hai, hoặc cấp ba, tồn tại và bị chặn phù hợp.

### 13.1. Ví dụ chính xác trong số học lý tưởng

Với \(f(x)=x^2\), sai phân tiến tại \(a\) bằng \(2a+h\), còn sai phân trung tâm là:

\[
\frac{(a+h)^2-(a-h)^2}{2h}=2a.
\]

Sai phân trung tâm cho kết quả chính xác trong số học chính xác với hàm này. Điều đó không có nghĩa mọi hàm đều có sai số bằng 0 với công thức trung tâm.

### 13.2. Bước càng nhỏ không phải lúc nào cũng tốt trên máy

Trong số dấu phẩy động, \(f(a+h)\) và \(f(a)\) có thể gần bằng nhau, khiến phép trừ mất độ chính xác tương đối. Chia sai số đó cho \(h\) nhỏ có thể khuếch đại nó. Nếu \(h\) quá nhỏ so với thang của \(a\), máy còn có thể biểu diễn \(a+h\) giống hệt \(a\).

Vì vậy lựa chọn bước là sự cân bằng giữa sai số cắt cụt và sai số tính toán, còn phụ thuộc thang đầu vào và hàm. Không dùng quy tắc “chọn số dương nhỏ nhất có thể” cho mọi tình huống.

```text
function approximateDerivativeCentral(f, a, h):
    yêu cầu h > 0
    kiểm tra a - h và a + h thuộc miền đánh giá của f
    return (f(a + h) - f(a - h)) / (2 * h)
```

Một vài bước thử cho các giá trị gần nhau có thể hỗ trợ kiểm tra số, nhưng không chứng minh giới hạn tồn tại. Với hàm dao động hoặc không khả vi, các mẫu hữu hạn có thể gây hiểu nhầm.

### 13.3. Đạo hàm của biểu thức và quy ước tại nhánh

Phân biệt việc xấp xỉ bằng sai phân với việc dùng các quy tắc đạo hàm trên biểu thức hay một đồ thị tính toán. Những cách sau có thể tránh bước sai phân, nhưng vẫn không làm một hàm không khả vi trở thành khả vi.

Ví dụ hàm \(\max(0,x)\) có đạo hàm 0 khi \(x<0\), đạo hàm 1 khi \(x>0\), và không có đạo hàm hai phía tại 0. Một công cụ có thể chọn một giá trị quy ước tại điểm gãy để phục vụ thuật toán; giá trị quy ước đó cần được phân biệt với đạo hàm cổ điển không tồn tại.

## 14. Quy trình xử lý một bài đạo hàm tại điểm

Một lời giải có thể đi theo các bước:

1. Kiểm tra điểm \(a\) có thuộc miền và là điểm trong hay đầu mút.
2. Viết thương sai phân với \(h\ne0\), giữ điều kiện để \(a+h\) thuộc miền.
3. Rút gọn bằng các phép biến đổi hợp lệ trước khi lấy giới hạn.
4. Kiểm tra cả hai phía nếu đang xét đạo hàm hai phía.
5. Kết luận một giá trị hữu hạn hoặc giải thích lý do không tồn tại.
6. Nếu cần, viết tiếp tuyến và tuyến tính hóa bằng \(f(a)\), \(f'(a)\).
7. Diễn giải dấu, đơn vị và phạm vi cục bộ theo mô hình.

Khi dùng công thức đạo hàm đã biết, vẫn cần thực hiện việc kiểm tra miền và điều kiện khả vi. Một biểu thức đạo hàm được rút gọn không tự mở rộng miền của hàm ban đầu.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Đạo hàm là thế h = 0 vào thương sai phân | Phải lấy giới hạn qua các bước khác 0. |
| Một sai phân hữu hạn nhỏ chính là đạo hàm | Nó là xấp xỉ, trừ những trường hợp đặc biệt đã được chứng minh. |
| Hàm có giá trị tại điểm thì có đạo hàm tại đó | Cần kiểm tra giới hạn tốc độ biến thiên. |
| Liên tục luôn suy ra khả vi | Hàm giá trị tuyệt đối ở 0 là phản ví dụ. |
| Hai phía cùng tiến ra vô cực thì có đạo hàm hữu hạn | Theo quy ước đang dùng, đạo hàm phải là một số thực hữu hạn. |
| f(a) dương nghĩa là f′(a) dương | Giá trị đầu ra và tốc độ thay đổi là hai đại lượng khác nhau. |
| f′(a) = 0 nghĩa là có cực trị | Có thể là điểm như 0 của hàm x³. |
| f′(a) = 0 nghĩa hàm hằng gần đó | Đạo hàm bằng 0 tại một điểm chưa đủ. |
| Tiếp tuyến không thể cắt xuyên đồ thị | Tiếp tuyến mô tả hành vi bậc nhất, có thể cắt đồ thị. |
| Mọi tuyến tính hóa đều có sai số bậc hai | Khả vi chỉ bảo đảm phần dư nhỏ hơn bậc nhất. |
| Chi phí tăng một đơn vị đầu vào luôn bằng đạo hàm | Sai phân trên số nguyên và đạo hàm của mô hình liên tục khác nhau. |
| Chọn bước số học càng nhỏ thì xấp xỉ càng chính xác | Sai số làm tròn và phép trừ gần nhau cũng ảnh hưởng. |

## 16. Bài tập tự kiểm tra

### Bài 1: Dùng định nghĩa

Với \(f(x)=x^2+3x\), hãy tính \(f'(2)\) từ thương sai phân.

**Đối chiếu:** \(f(2+h)-f(2)=7h+h^2\). Chia cho \(h\ne0\), được \(7+h\), nên đạo hàm bằng 7.

### Bài 2: Viết tiếp tuyến

Với hàm ở Bài 1, tìm tiếp tuyến tại \(x=2\).

**Đối chiếu:** \(f(2)=10\), \(f'(2)=7\), nên \(y=10+7(x-2)=7x-4\).

### Bài 3: Hai phía không bằng nhau

Cho \(f(x)=|x-1|\). Hàm có đạo hàm tại \(x=1\) không?

**Đối chiếu:** Thương sai phân tại 1 là \(|h|/h\), có giới hạn trái -1 và phải 1. Hàm liên tục nhưng không có đạo hàm tại 1.

### Bài 4: Tuyến tính hóa

Dùng tuyến tính hóa của \(f(x)=x^2\) tại \(a=5\) để xấp xỉ \(f(5.02)\), rồi tính sai số chính xác.

**Đối chiếu:** Xấp xỉ \(25+10(0.02)=25.2\). Giá trị chính xác 25.2004, sai số 0.0004.

### Bài 5: Đơn vị và dấu

Một vị trí \(s(t)\) đo bằng mét có \(s'(4)=-3\), với thời gian đo bằng giây. Diễn giải kết quả.

**Đối chiếu:** Vận tốc tức thời tại giây thứ 4 là -3 mét trên giây theo trục đã chọn, tốc độ có độ lớn 3 mét trên giây. Kết quả không nói vị trí tại thời điểm đó là số âm.

### Bài 6: Đạo hàm bằng 0

Hàm \(f(x)=x^3\) có \(f'(0)=0\). Có thể kết luận 0 là điểm cực tiểu hoặc cực đại không?

**Đối chiếu:** Không. Gần 0, giá trị bên trái âm và bên phải dương; hàm vẫn tăng qua điểm đó. Điều kiện đạo hàm bằng 0 chưa đủ cho cực trị.

### Bài 7: Mức tăng rời rạc

Cho \(T(n)=3n^2+2n+1\). So sánh \(T'(n)\) của hàm mở rộng thực với \(T(n+1)-T(n)\).

**Đối chiếu:** Đạo hàm bằng \(6n+2\), còn mức tăng một đơn vị bằng \(6n+5\). Chúng chênh nhau 3.

### Bài 8: Quy tắc dây chuyền và miền

Tìm đạo hàm của \(f(x)=\ln(2x-1)\) và miền áp dụng công thức đó cho hàm đã cho.

**Đối chiếu:** Miền là \(x>1/2\). Đạo hàm \(f'(x)=2/(2x-1)\) trên miền đó, không mở rộng sang \(x<1/2\) chỉ vì phân thức vẫn tính được.

## 17. Những điều cần nắm vững

Đạo hàm tại một điểm là giới hạn hữu hạn của tốc độ biến thiên trung bình khi bước đầu vào tiến về 0. Nó là hệ số góc tiếp tuyến và hệ số tuyến tính mô tả thay đổi đầu ra cục bộ.

Khả vi cho phép viết \(f(a+h)=f(a)+f'(a)h+o(|h|)\), đồng thời kéo theo liên tục. Chiều ngược lại không đúng; góc nhọn, độ dốc không hữu hạn hoặc dao động có thể làm đạo hàm không tồn tại dù hàm có giá trị và thậm chí liên tục tại điểm xét.

Khi sử dụng đạo hàm trong mô hình tính toán, cần giữ rõ miền, đơn vị và phạm vi cục bộ. Một giá trị đạo hàm không tự quyết định tính tăng giảm toàn miền, một điểm dừng chưa đủ xác nhận cực trị, và xấp xỉ sai phân trên máy hay mức tăng trên số nguyên phải được phân biệt với đạo hàm theo định nghĩa.