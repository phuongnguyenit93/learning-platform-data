# Đạo hàm và tốc độ biến thiên cục bộ

Trong chương **Giải tích một biến**, bài học này trình bày đạo hàm như giới hạn của tốc độ biến thiên trung bình khi khoảng thay đổi tiến về 0. Đạo hàm của hàm số tại một điểm mô tả mức thay đổi tức thời của đầu ra khi đầu vào thay đổi rất nhỏ; về hình học, nó là hệ số góc của tiếp tuyến với đồ thị tại điểm đó. Khái niệm này cho phép ta đo tốc độ, mô tả độ nhạy, xấp xỉ hàm bằng đường thẳng gần một điểm và xây dựng các thuật toán tối ưu.

Bài học thuộc mô-đun **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Đạo hàm có vai trò trong tối ưu hóa mô hình học máy, phân tích độ nhạy của hệ thống, mô phỏng chuyển động, xử lý tín hiệu và nghiên cứu tốc độ tăng của các đại lượng liên tục.

Sau bài học, người học có thể:

- Phân biệt tốc độ biến thiên trung bình và tốc độ biến thiên tức thời.
- Định nghĩa đạo hàm bằng giới hạn thương sai phân.
- Diễn giải đạo hàm theo hình học, đại số và đơn vị đo.
- Tính đạo hàm tại một điểm từ định nghĩa trong các ví dụ cơ bản.
- Nhận biết đạo hàm trái, đạo hàm phải và điều kiện khả vi.
- Giải thích mối quan hệ giữa tính khả vi và tính liên tục.
- Dùng các quy tắc đạo hàm cơ bản để tính tốc độ biến thiên.
- Viết phương trình tiếp tuyến và xấp xỉ tuyến tính gần một điểm.
- Áp dụng đạo hàm để mô tả tốc độ và độ nhạy trong bài toán thực tế.
- Nhận diện các điểm không khả vi và các giới hạn của phép xấp xỉ cục bộ.

## 1. Tốc độ biến thiên trung bình

Cho hàm số `y=f(x)` và hai giá trị đầu vào `a` và `b`, với `a≠b`. Tốc độ biến thiên trung bình của hàm trên khoảng từ `a` đến `b` là:

\[
\boxed{\frac{f(b)-f(a)}{b-a}.}
\]

Đây là tỷ số giữa mức thay đổi của đầu ra và mức thay đổi của đầu vào. Trên đồ thị, giá trị này là hệ số góc của đường thẳng đi qua hai điểm:

\[
(a,f(a)),\qquad (b,f(b)).
\]

Đường thẳng đó được gọi là **cát tuyến** (*secant line*).

### Ví dụ: vị trí và tốc độ trung bình

Một vật chuyển động theo vị trí:

\[
s(t)=t^2
\]

với `s` tính bằng mét và `t` tính bằng giây. Trong khoảng từ `t=2` đến `t=5`, tốc độ biến thiên trung bình của vị trí là:

\[
\frac{s(5)-s(2)}{5-2}
=\frac{25-4}{3}=7\text{ m/s}.
\]

Con số 7 m/s mô tả mức thay đổi trung bình trong cả khoảng ba giây. Nó chưa cho biết tốc độ chính xác tại từng thời điểm bên trong khoảng.

## 2. Từ tốc độ trung bình đến tốc độ tức thời

Muốn đo tốc độ tại đúng thời điểm `a`, ta xét một khoảng rất nhỏ từ `a` đến `a+h`. Tốc độ biến thiên trung bình trên khoảng đó là:

\[
\frac{f(a+h)-f(a)}{h},\qquad h\ne0.
\]

Khi `h` tiến gần 0, điểm thứ hai trên đồ thị tiến gần điểm thứ nhất. Nếu giới hạn tồn tại và hữu hạn, ta định nghĩa **đạo hàm** (*derivative*) của `f` tại `a` bằng:

\[
\boxed{f'(a)=\lim_{h\to0}\frac{f(a+h)-f(a)}{h}.}
\]

Đạo hàm là tốc độ biến thiên tức thời của hàm số tại điểm đó. Nó cho biết đầu ra thay đổi xấp xỉ bao nhiêu đơn vị khi đầu vào thay đổi một đơn vị, trong phạm vi rất gần điểm đang xét.

Nếu giới hạn không tồn tại hoặc không hữu hạn, đạo hàm hữu hạn tại điểm đó không tồn tại.

## 3. Thương sai phân và ý nghĩa của giới hạn

Biểu thức:

\[
\frac{f(a+h)-f(a)}h
\]

được gọi là **thương sai phân** (*difference quotient*). Tử số là mức thay đổi của hàm, còn mẫu số là mức thay đổi của biến độc lập.

Không được thay `h=0` trực tiếp vào thương sai phân vì mẫu số bằng 0. Ta phải tính giới hạn khi `h` tiến về 0 qua các giá trị khác 0.

Điều quan trọng là giới hạn phải cho cùng một giá trị khi `h` tiến về 0 từ phía dương và phía âm:

\[
\lim_{h\to0^+}\frac{f(a+h)-f(a)}h
=
\lim_{h\to0^-}\frac{f(a+h)-f(a)}h.
\]

Nếu hai giới hạn một phía khác nhau, đạo hàm hai phía không tồn tại.

## 4. Ví dụ tính đạo hàm từ định nghĩa

Xét:

\[
f(x)=x^2.
\]

Ta tính đạo hàm tại một điểm bất kỳ `a`:

\[
\begin{aligned}
f'(a)
&=\lim_{h\to0}\frac{(a+h)^2-a^2}{h}\\
&=\lim_{h\to0}\frac{a^2+2ah+h^2-a^2}{h}\\
&=\lim_{h\to0}(2a+h)\\
&=2a.
\end{aligned}
\]

Vậy:

\[
\boxed{f'(a)=2a.}
\]

Do `a` là điểm bất kỳ, hàm đạo hàm là:

\[
\boxed{f'(x)=2x.}
\]

Tại `x=3`, tốc độ biến thiên tức thời bằng `f'(3)=6`. Nếu `x` đo bằng giây và `f(x)` đo bằng mét, đơn vị của đạo hàm là mét trên giây.

### Ví dụ: hàm tuyến tính

Cho:

\[
f(x)=mx+c.
\]

Theo định nghĩa:

\[
\begin{aligned}
f'(a)
&=\lim_{h\to0}\frac{m(a+h)+c-(ma+c)}h\\
&=\lim_{h\to0}\frac{mh}{h}=m.
\end{aligned}
\]

Do đó:

\[
\boxed{(mx+c)'=m.}
\]

Độ dốc không đổi của đường thẳng chính là đạo hàm tại mọi điểm.

## 5. Đạo hàm theo cách viết giới hạn khác

Đặt `x=a+h`, khi `h→0` thì `x→a`. Định nghĩa đạo hàm cũng có thể viết:

\[
\boxed{f'(a)=\lim_{x\to a}\frac{f(x)-f(a)}{x-a}.}
\]

Hai công thức tương đương:

- Dạng `h` thường thuận tiện khi khai triển `f(a+h)`.
- Dạng `x` thường thuận tiện khi xét thương sai phân trực tiếp quanh `a`.

Ký hiệu thường gặp:

\[
f'(a),\quad
\left.\frac{dy}{dx}\right|_{x=a},\quad
\left.\frac{d}{dx}f(x)\right|_{x=a}.
\]

Nếu xét đạo hàm như một hàm mới, ta viết `f'(x)` hoặc `dy/dx`.

## 6. Ý nghĩa hình học: hệ số góc tiếp tuyến

Đạo hàm `f'(a)` là hệ số góc của **tiếp tuyến** (*tangent line*) với đồ thị `y=f(x)` tại điểm `(a,f(a))`, khi đạo hàm hữu hạn tồn tại.

Đường cát tuyến qua `(a,f(a))` và `(a+h,f(a+h))` có hệ số góc:

\[
m_h=\frac{f(a+h)-f(a)}h.
\]

Khi `h→0`, nếu `m_h→f'(a)`, cát tuyến tiến đến tiếp tuyến.

Phương trình tiếp tuyến tại `x=a` là:

\[
\boxed{y-f(a)=f'(a)(x-a).}
\]

### Ví dụ

Với `f(x)=x²`, tại `a=2`:

\[
f(2)=4,\qquad f'(2)=4.
\]

Tiếp tuyến có phương trình:

\[
y-4=4(x-2)
\]

hay:

\[
\boxed{y=4x-4.}
\]

Đường thẳng này mô tả hướng thay đổi của đồ thị ngay gần điểm `(2,4)`.

## 7. Ý nghĩa vật lý và đơn vị đo

Nếu `s(t)` biểu diễn vị trí theo thời gian, đạo hàm:

\[
v(t)=s'(t)
\]

là vận tốc tức thời. Đạo hàm của vận tốc:

\[
a(t)=v'(t)=s''(t)
\]

là gia tốc tức thời.

Đơn vị của đạo hàm được xác định bằng:

\[
\frac{\text{đơn vị của đầu ra}}{\text{đơn vị của đầu vào}}.
\]

Ví dụ:

| Hàm số | Đạo hàm biểu diễn | Đơn vị |
|---|---|---|
| Quãng đường theo thời gian | Vận tốc | m/s |
| Dung lượng theo thời gian | Tốc độ tăng dung lượng | GB/giây |
| Chi phí theo số sản phẩm | Chi phí biên | đồng/sản phẩm |
| Nhiệt độ theo thời gian | Tốc độ thay đổi nhiệt độ | °C/phút |
| Mức lỗi theo tải hệ thống | Độ nhạy của tỷ lệ lỗi với tải | đơn vị tỷ lệ/đơn vị tải |

Đạo hàm có thể âm: điều đó có nghĩa đầu ra giảm khi đầu vào tăng cục bộ. Đạo hàm bằng 0 cho biết xấp xỉ tuyến tính tại điểm có độ dốc ngang, nhưng chưa đủ để kết luận điểm đó là cực đại hoặc cực tiểu.

## 8. Đạo hàm trái và đạo hàm phải

Đạo hàm trái tại `a` được định nghĩa:

\[
f'_-(a)=\lim_{h\to0^-}\frac{f(a+h)-f(a)}h.
\]

Đạo hàm phải tại `a`:

\[
f'_+(a)=\lim_{h\to0^+}\frac{f(a+h)-f(a)}h.
\]

Đạo hàm hai phía tồn tại khi hai đạo hàm một phía tồn tại, hữu hạn và bằng nhau:

\[
\boxed{f'_-(a)=f'_+(a).}
\]

### Ví dụ: hàm trị tuyệt đối

Xét:

\[
f(x)=|x|.
\]

Tại `a=0`:

\[
f'_-(0)=-1,\qquad f'_+(0)=1.
\]

Hai giá trị khác nhau nên `f'(0)` không tồn tại. Đồ thị có một góc nhọn tại gốc tọa độ.

Ở mọi `x<0`, đạo hàm bằng `−1`; ở mọi `x>0`, đạo hàm bằng `1`.

## 9. Khả vi và tính liên tục

Hàm `f` **khả vi** (*differentiable*) tại `a` nếu đạo hàm hữu hạn `f'(a)` tồn tại.

Một định lý quan trọng:

\[
\boxed{\text{Khả vi tại }a\Longrightarrow\text{liên tục tại }a.}
\]

### Giải thích

Nếu `f'(a)` tồn tại thì:

\[
\frac{f(a+h)-f(a)}h
\]

tiến đến một số hữu hạn khi `h→0`. Ta viết:

\[
f(a+h)-f(a)
=h\cdot\frac{f(a+h)-f(a)}h.
\]

Khi `h→0`, thừa số thứ nhất tiến về 0, thừa số thứ hai tiến về `f'(a)`, nên:

\[
\lim_{h\to0}[f(a+h)-f(a)]=0.
\]

Vì vậy:

\[
\lim_{h\to0}f(a+h)=f(a),
\]

đúng theo định nghĩa liên tục.

Chiều ngược lại không đúng: hàm liên tục chưa chắc khả vi. Ví dụ `f(x)=|x|` liên tục tại 0 nhưng không khả vi tại 0.

## 10. Các nguyên nhân đạo hàm không tồn tại

Đạo hàm hữu hạn có thể không tồn tại tại một điểm vì nhiều lý do:

### Điểm gián đoạn

Nếu hàm không liên tục tại `a`, hàm không thể khả vi tại đó.

Ví dụ:

\[
f(x)=
\begin{cases}
0,&x<0,\\
1,&x\ge0.
\end{cases}
\]

Hàm gián đoạn tại 0 nên không có đạo hàm tại đó.

### Góc nhọn hoặc điểm gấp khúc

Đạo hàm trái và phải có thể tồn tại nhưng khác nhau, như `f(x)=|x|` tại 0.

### Tiếp tuyến đứng

Đạo hàm có thể tăng không giới hạn về độ lớn. Ví dụ:

\[
f(x)=\sqrt[3]{x}.
\]

Với `x≠0`:

\[
f'(x)=\frac1{3x^{2/3}}.
\]

Khi `x→0`, đạo hàm tiến đến `+∞`; đạo hàm hữu hạn tại 0 không tồn tại, dù đồ thị liên tục và có tiếp tuyến đứng.

### Dao động quá mạnh gần điểm

Một hàm có thể liên tục nhưng thương sai phân không có giới hạn do dao động. Ví dụ:

\[
f(x)=
\begin{cases}
x^2\sin(1/x),&x\ne0,\\
0,&x=0
\end{cases}
\]

có đạo hàm tại 0 vì:

\[
\frac{f(h)-f(0)}h=h\sin(1/h)\to0.
\]

Ngược lại, nếu thay `x²` bằng `x` trong tử số, thương sai phân là `sin(1/h)`, không có giới hạn. Ví dụ này cho thấy tính liên tục không đủ để bảo đảm khả vi.

## 11. Quy tắc đạo hàm cơ bản

Sau khi hiểu định nghĩa, ta có thể dùng các quy tắc để tính đạo hàm mà không phải quay lại giới hạn cho từng hàm.

### Hàm hằng và hàm lũy thừa

\[
\frac{d}{dx}c=0,
\qquad
\frac{d}{dx}x^n=nx^{n-1}
\]

với số mũ nguyên dương `n`; quy tắc lũy thừa cũng mở rộng cho các số mũ thực trên miền mà hàm được xác định và khả vi.

Ví dụ:

\[
\frac{d}{dx}x^5=5x^4,\qquad
\frac{d}{dx}\sqrt{x}=\frac1{2\sqrt{x}}
\quad(x>0).
\]

### Nhân với hằng số và tổng

\[
\frac{d}{dx}[cf(x)]=cf'(x),
\]

\[
\frac{d}{dx}[f(x)+g(x)]=f'(x)+g'(x).
\]

Tương tự:

\[
\frac{d}{dx}[f(x)-g(x)]=f'(x)-g'(x).
\]

### Quy tắc tích

\[
\boxed{(fg)'=f'g+fg'.}
\]

### Quy tắc thương

Nếu `g(x)≠0`:

\[
\boxed{\left(\frac fg\right)'=\frac{f'g-fg'}{g^2}.}
\]

### Quy tắc dây chuyền

Nếu `y=f(u)` và `u=g(x)`, thì:

\[
\boxed{\frac{dy}{dx}=\frac{dy}{du}\frac{du}{dx}=f'(g(x))g'(x).}
\]

Quy tắc dây chuyền cho phép tính tốc độ thay đổi qua nhiều tầng biến đổi.

## 12. Ví dụ áp dụng quy tắc

Cho:

\[
f(x)=3x^4-2x^2+5x-7.
\]

Lấy đạo hàm từng số hạng:

\[
\boxed{f'(x)=12x^3-4x+5.}
\]

Tại `x=1`:

\[
f'(1)=12-4+5=13.
\]

### Ví dụ quy tắc tích

Cho:

\[
y=(x^2+1)(3x-2).
\]

Đặt `u=x²+1`, `v=3x−2`. Khi đó `u'=2x`, `v'=3`:

\[
\begin{aligned}
y'
&=u'v+uv'\\
&=2x(3x-2)+3(x^2+1)\\
&=\boxed{9x^2-4x+3.}
\end{aligned}
\]

### Ví dụ quy tắc dây chuyền

Cho:

\[
y=(2x^3+1)^5.
\]

Đặt `u=2x³+1`, nên `du/dx=6x²`. Khi đó:

\[
\frac{dy}{du}=5u^4.
\]

Suy ra:

\[
\boxed{y'=5(2x^3+1)^4\cdot6x^2=30x^2(2x^3+1)^4.}
\]

## 13. Xấp xỉ tuyến tính cục bộ

Nếu `f` khả vi tại `a`, khi `x` gần `a`, ta có thể xấp xỉ:

\[
\boxed{f(x)\approx f(a)+f'(a)(x-a).}
\]

Đường thẳng:

\[
L(x)=f(a)+f'(a)(x-a)
\]

được gọi là **xấp xỉ tuyến tính** (*linear approximation*) hoặc tuyến tính hóa tại `a`.

Một cách viết chính xác hơn về sai số là:

\[
f(a+h)=f(a)+f'(a)h+o(h),\qquad h\to0,
\]

trong đó `o(h)` là phần sai số có tỷ số với `h` tiến về 0. Điều này diễn tả rằng phần tuyến tính mô tả đúng mức thay đổi bậc nhất khi `h` rất nhỏ.

### Ví dụ

Ước lượng `√{4.1}` bằng tuyến tính hóa `f(x)=√x` tại `a=4`.

Ta có:

\[
f(4)=2,\qquad f'(x)=\frac1{2\sqrt{x}},\qquad f'(4)=\frac14.
\]

Do đó:

\[
\sqrt{4.1}\approx2+\frac14(0.1)=2.025.
\]

Giá trị thực gần `2.02485`, nên xấp xỉ khá tốt vì `4.1` gần `4`.

## 14. Vi phân và thay đổi nhỏ

Khi `y=f(x)` khả vi, **vi phân** của `y` được ký hiệu:

\[
dy=f'(x)\,dx.
\]

Trong đó `dx` là một thay đổi nhỏ được chọn của biến đầu vào; `dy` là thay đổi tuyến tính dự đoán của đầu ra.

Với thay đổi thực tế `Δx`, ta có:

\[
Δy=f(x+Δx)-f(x).
\]

Khi `Δx` nhỏ:

\[
Δy\approx f'(x)Δx=dy.
\]

Vi phân giúp ước lượng nhanh tác động của sai số đo đầu vào lên đầu ra. Nó là xấp xỉ tuyến tính; không được mặc định `dy=Δy` chính xác cho thay đổi hữu hạn.

## 15. Đạo hàm và độ nhạy

Đạo hàm đo độ nhạy cục bộ của đầu ra theo đầu vào. Nếu `|f'(a)|` lớn, một thay đổi nhỏ của đầu vào quanh `a` có thể tạo thay đổi lớn hơn về độ lớn ở đầu ra. Nếu `f'(a)` gần 0, đầu ra thay đổi chậm theo hướng đó tại điểm đang xét.

Ví dụ, một hệ thống có thời gian xử lý `T` phụ thuộc tải `r`:

\[
T=f(r).
\]

Đạo hàm:

\[
f'(r)
\]

đo mức thay đổi cục bộ của thời gian xử lý khi tải tăng một đơn vị. Nếu `f'(r)` tăng mạnh khi tải gần giới hạn, hệ thống trở nên nhạy hơn với tải bổ sung.

Độ nhạy tương đối đôi khi được đo bằng độ co giãn:

\[
E(r)=\frac{r f'(r)}{f(r)}
\]

khi `r` và `f(r)` khác 0. Đại lượng này xấp xỉ phần trăm thay đổi của đầu ra khi đầu vào thay đổi 1% trong phạm vi cục bộ.

## 16. Đạo hàm bậc cao

Nếu đạo hàm `f'` cũng khả vi, ta có đạo hàm bậc hai:

\[
f''(x)=\frac{d}{dx}f'(x).
\]

Tương tự, đạo hàm bậc ba và các bậc cao hơn được ký hiệu `f'''(x)`, `f⁽⁴⁾(x)`, ...

Đạo hàm bậc hai mô tả tốc độ thay đổi của đạo hàm bậc nhất. Trong chuyển động:

- `s'(t)` là vận tốc.
- `s''(t)` là gia tốc.

Trong tối ưu hóa, dấu của đạo hàm bậc hai giúp mô tả độ cong cục bộ:

- `f''(a)>0` thường cho biết đồ thị cong lên gần `a`.
- `f''(a)<0` thường cho biết đồ thị cong xuống gần `a`.

Để kết luận cực trị bằng đạo hàm bậc hai, còn cần các điều kiện thích hợp, chẳng hạn `f'(a)=0` và `f''(a)` khác 0.

## 17. Đạo hàm của hàm hợp trong mô hình nhiều tầng

Trong khoa học máy tính, một đại lượng thường được tính qua nhiều hàm. Ví dụ:

\[
x\longrightarrow u=g(x)\longrightarrow y=f(u).
\]

Tốc độ thay đổi tổng thể là:

\[
\frac{dy}{dx}=f'(g(x))g'(x).
\]

Ví dụ, giả sử dung lượng dữ liệu `D` phụ thuộc thời gian `t` thông qua số yêu cầu `r(t)`, còn mỗi yêu cầu tạo ra lượng dữ liệu `g(r)`:

\[
D(t)=g(r(t)).
\]

Khi các hàm khả vi:

\[
\frac{dD}{dt}=g'(r(t))r'(t).
\]

Tốc độ tăng dung lượng bằng độ nhạy dung lượng theo số yêu cầu nhân với tốc độ tăng số yêu cầu theo thời gian.

## 18. Đạo hàm và phép tính số

Trong thực tế, hàm có thể chỉ được biết qua dữ liệu hoặc chương trình tính giá trị. Khi đó ta có thể xấp xỉ đạo hàm bằng sai phân hữu hạn.

### Sai phân tiến

\[
f'(x)\approx\frac{f(x+h)-f(x)}h.
\]

Với hàm đủ trơn, sai số cắt cụt thường có bậc `O(h)`.

### Sai phân lùi

\[
f'(x)\approx\frac{f(x)-f(x-h)}h.
\]

Phương pháp này cũng thường có sai số cắt cụt bậc `O(h)`.

### Sai phân trung tâm

\[
\boxed{f'(x)\approx\frac{f(x+h)-f(x-h)}{2h}.}
\]

Với hàm đủ khả vi và trơn, sai số cắt cụt thường có bậc `O(h²)`, nên sai phân trung tâm thường chính xác hơn hai công thức một phía khi điều kiện phù hợp.

Tuy nhiên, chọn `h` quá lớn làm xấp xỉ kém cục bộ; chọn `h` quá nhỏ có thể gây triệt tiêu số và khuếch đại sai số làm tròn. Trong tính toán dấu phẩy động, không có lợi khi cứ giảm `h` vô hạn.

## 19. Ứng dụng trong khoa học máy tính

### Tối ưu hóa mô hình học máy

Một hàm mất mát `L(θ)` phụ thuộc tham số `θ`. Đạo hàm:

\[
\frac{dL}{d\theta}
\]

cho biết hướng và mức thay đổi cục bộ của mất mát khi tham số thay đổi. Các thuật toán tối ưu dựa trên gradient dùng thông tin này để cập nhật tham số nhằm giảm hàm mục tiêu.

### Phân tích hiệu năng

Nếu thời gian chạy `T(n)` được mô hình hóa như hàm liên tục của kích thước đầu vào `n`, đạo hàm `T'(n)` mô tả mức tăng thời gian cục bộ khi kích thước tăng. Đây là góc nhìn bổ sung cho phân tích tiệm cận; độ phức tạp Big-O vẫn mô tả tốc độ tăng khi `n` lớn, còn đạo hàm mô tả độ nhạy tại một miền cụ thể.

### Đồ họa và mô phỏng

Đạo hàm của quỹ đạo theo thời gian cho vận tốc, còn đạo hàm bậc hai cho gia tốc. Các đại lượng này được dùng trong hoạt ảnh, vật lý trò chơi và mô phỏng.

### Xử lý tín hiệu

Đạo hàm mô tả tốc độ thay đổi của tín hiệu. Những biến thiên nhanh có thể biểu hiện qua độ lớn đạo hàm, nhưng phép lấy đạo hàm cũng khuếch đại nhiễu cao tần nên cần cân nhắc lọc và ổn định số.

## 20. Những lỗi thường gặp

| Lỗi | Vì sao sai hoặc chưa đủ? | Cách khắc phục |
|---|---|---|
| Thay `h=0` trực tiếp vào thương sai phân | Mẫu số bằng 0 | Tính giới hạn khi `h` tiến về 0 |
| Nhầm tốc độ trung bình với tức thời | Một đại lượng đo trên khoảng, một đại lượng là giới hạn tại điểm | Ghi rõ khoảng hoặc điểm đang xét |
| Chỉ xét giới hạn từ bên phải | Đạo hàm hai phía cần hai giới hạn một phía bằng nhau | Kiểm tra cả trái và phải |
| Cho rằng liên tục thì khả vi | Hàm trị tuyệt đối liên tục nhưng có góc nhọn | Kiểm tra thương sai phân hoặc đạo hàm một phía |
| Cho rằng `f'(a)=0` chắc chắn là cực trị | Có thể là điểm uốn ngang hoặc điểm dừng không cực trị | Xét dấu đạo hàm hoặc điều kiện bổ sung |
| Quên đơn vị của đạo hàm | Đạo hàm là tỷ số đầu ra trên đầu vào | Ghi đơn vị theo phép chia đơn vị |
| Nhầm quy tắc tích với tích các đạo hàm | `(fg)'` không bằng `f'g'` | Dùng `(fg)'=f'g+fg'` |
| Bỏ hệ số bên trong ở quy tắc dây chuyền | Bỏ sót tốc độ biến thiên của hàm trong | Nhân đạo hàm ngoài với đạo hàm trong |
| Dùng xấp xỉ tuyến tính quá xa điểm khai triển | Đạo hàm chỉ mô tả hành vi cục bộ | Kiểm tra khoảng cách và sai số |
| Giảm bước sai phân quá nhỏ | Sai số làm tròn có thể chi phối | Chọn bước phù hợp và kiểm tra độ ổn định |

## 21. Quy trình tính và diễn giải đạo hàm

Khi gặp một bài toán tốc độ biến thiên, hãy làm theo:

1. **Xác định biến:** nêu rõ đầu vào, đầu ra và miền đang xét.
2. **Xác định câu hỏi:** cần tốc độ trung bình trên khoảng hay tốc độ tức thời tại một điểm?
3. **Nếu dùng định nghĩa:** viết thương sai phân và tính giới hạn, không thay trực tiếp bước thay đổi bằng 0.
4. **Kiểm tra khả vi:** xem hàm có liên tục, có góc nhọn, gián đoạn hoặc tiếp tuyến đứng tại điểm không.
5. **Tính đạo hàm:** dùng định nghĩa hoặc quy tắc phù hợp.
6. **Thay điểm:** tính `f'(a)` tại giá trị đầu vào cụ thể.
7. **Kiểm tra đơn vị:** lấy đơn vị đầu ra chia cho đơn vị đầu vào.
8. **Diễn giải dấu và độ lớn:** dấu cho biết chiều thay đổi; độ lớn cho biết mức nhạy cục bộ.
9. **Nếu cần tiếp tuyến:** dùng `y−f(a)=f'(a)(x−a)`.
10. **Nếu cần xấp xỉ:** dùng `f(a+h)≈f(a)+f'(a)h` và đánh giá độ gần của `h`.

Trước khi kết luận, hãy tự hỏi:

- Đạo hàm đang được tính tại điểm thuộc miền xác định hay không?
- Giới hạn hai phía có tồn tại và bằng nhau không?
- Có đang nhầm thay đổi trung bình với thay đổi tức thời không?
- Đơn vị và dấu của kết quả có hợp lý với bối cảnh không?
- Xấp xỉ tuyến tính có được dùng đủ gần điểm khai triển không?

## 22. Ghi nhớ

- Tốc độ biến thiên trung bình trên `[a,b]` là `(f(b)−f(a))/(b−a)`.
- Đạo hàm tại `a` là giới hạn `f'(a)=lim_{h→0}(f(a+h)−f(a))/h`, nếu giới hạn hữu hạn tồn tại.
- Đạo hàm là hệ số góc tiếp tuyến và tốc độ biến thiên tức thời.
- Đạo hàm trái và phải phải tồn tại, hữu hạn và bằng nhau để đạo hàm hai phía tồn tại.
- Khả vi tại một điểm kéo theo liên tục tại điểm đó; liên tục không kéo theo khả vi.
- Quy tắc tổng, tích, thương và dây chuyền giúp tính đạo hàm của hàm phức hợp.
- Tiếp tuyến tại `a` có phương trình `y−f(a)=f'(a)(x−a)`.
- Xấp xỉ tuyến tính `f(a+h)≈f(a)+f'(a)h` có hiệu lực khi `h` đủ nhỏ.
- Đơn vị đạo hàm là đơn vị đầu ra chia cho đơn vị đầu vào.
- Sai phân hữu hạn cho xấp xỉ số; bước quá lớn gây sai số cắt cụt, bước quá nhỏ có thể gây sai số làm tròn.
