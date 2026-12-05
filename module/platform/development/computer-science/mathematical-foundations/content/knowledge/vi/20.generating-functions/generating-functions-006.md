# Trích hệ số từ các khai triển quen thuộc

Trong chương **Hàm sinh**, bài học này trình bày cách lấy hệ số của một lũy thừa từ các khai triển thường gặp như chuỗi hình học, nhị thức Newton, hàm mũ, logarit và các hàm lượng giác. Thay vì nhân khai triển dài một cách trực tiếp, ta nhận dạng dạng chuẩn, dùng phép biến đổi đại số hoặc đạo hàm để đưa biểu thức về dạng đã biết, rồi đọc hệ số cần tìm.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Kỹ năng trích hệ số giúp khai thác hàm sinh để đếm cấu hình, giải quan hệ truy hồi và phân tích các thuật toán tổ hợp.

Sau bài học, người học có thể:

- Diễn giải ký hiệu trích hệ số `[xⁿ]F(x)`.
- Nhận dạng và sử dụng khai triển chuỗi hình học, nhị thức Newton và các chuỗi hàm quen thuộc.
- Trích hệ số bằng cách thay biến, dịch chỉ số, đạo hàm và tích phân.
- Dùng tích Cauchy để chuyển tích các hàm sinh thành tổng chập hệ số.
- Phân tích phân thức thành các phần đơn giản để đọc hệ số.
- Kết hợp nhiều khai triển để tính hệ số của biểu thức phức tạp.
- Phân biệt hàm sinh thường và hàm sinh mũ khi đọc hệ số.
- Kiểm tra điều kiện hình thức hoặc điều kiện hội tụ trước khi dùng một khai triển.

## 1. Ký hiệu trích hệ số

Cho một chuỗi lũy thừa:

\[
F(x)=\sum_{n\ge0}a_nx^n
=a_0+a_1x+a_2x^2+\cdots.
\]

Ký hiệu:

\[
\boxed{[x^n]F(x)=a_n}
\]

được gọi là **trích hệ số** (*coefficient extraction*). Nó chỉ lấy hệ số đứng trước `xⁿ` trong khai triển của `F(x)`.

Ví dụ:

\[
F(x)=4-3x+7x^2+0x^3+5x^4+\cdots
\]

thì:

\[
[x^0]F(x)=4,\quad [x^1]F(x)=-3,
\]

\[
[x^2]F(x)=7,\quad [x^3]F(x)=0.
\]

Nếu `F(x)` là hàm sinh thường của dãy `(aₙ)`, tức `F(x)=Σaₙxⁿ`, thì `[xⁿ]F(x)` chính là `aₙ`.

## 2. Hàm sinh hình thức và khai triển giải tích

Một hàm sinh có thể được xem như **chuỗi lũy thừa hình thức** (*formal power series*). Khi đó ta thao tác trên hệ số theo quy tắc đại số, không cần giả sử chuỗi hội tụ tại một giá trị số cụ thể của `x`.

Ví dụ:

\[
\frac{1}{1-x}=1+x+x^2+x^3+\cdots
\]

là đẳng thức chuỗi hình thức vì nhân vế phải với `1−x` cho đúng chuỗi hằng `1`.

Nếu xem các biểu thức là hàm giải tích, cần xét miền hội tụ. Với chuỗi hình học trên, khai triển hội tụ khi:

\[
|x|<1.
\]

Hai cách nhìn phục vụ mục đích khác nhau:

- Trong tổ hợp, chuỗi hình thức thường đủ để trích hệ số và biểu diễn dãy.
- Trong giải tích, miền hội tụ cần được quan tâm khi tính giá trị hàm, đạo hàm hoặc tích phân tại một điểm.

Không nên dùng điều kiện hội tụ để phủ nhận một phép trích hệ số hình thức hợp lệ; ngược lại, cũng không nên kết luận chuỗi hội tụ ở mọi `x` chỉ vì đã viết được khai triển hình thức.

## 3. Chuỗi hình học và các biến thể

Khai triển cơ bản:

\[
\boxed{\frac{1}{1-x}=\sum_{n\ge0}x^n.}
\]

Do đó:

\[
[x^n]\frac{1}{1-x}=1.
\]

Thay `x` bằng `cx`:

\[
\frac{1}{1-cx}=\sum_{n\ge0}c^nx^n,
\]

nên:

\[
\boxed{[x^n]\frac{1}{1-cx}=c^n.}
\]

Thay `x` bằng `−x`:

\[
\frac{1}{1+x}=\sum_{n\ge0}(-1)^nx^n,
\]

nên:

\[
[x^n]\frac{1}{1+x}=(-1)^n.
\]

### Ví dụ

Tìm `[x⁷] 1/(1−3x)`. Từ chuỗi hình học với `c=3`:

\[
\frac{1}{1-3x}=\sum_{n\ge0}3^nx^n.
\]

Vậy:

\[
\boxed{[x^7]\frac{1}{1-3x}=3^7=2187.}
\]

## 4. Lũy thừa của chuỗi hình học

Với số nguyên `r≥1`:

\[
\boxed{
\frac{1}{(1-x)^r}
=\sum_{n\ge0}\binom{n+r-1}{r-1}x^n.
}
\]

Vì vậy:

\[
\boxed{
[x^n](1-x)^{-r}
=\binom{n+r-1}{r-1}.
}
\]

Đây là khai triển nhị thức âm với số mũ nguyên âm. Nó cũng có thể được hiểu bằng tích của `r` chuỗi hình học:

\[
(1-x)^{-r}
=\underbrace{(1+x+x^2+\cdots)\cdots
(1+x+x^2+\cdots)}_{r\text{ thừa số nhân}}.
\]

Hệ số của `xⁿ` đếm số cách viết `n` thành tổng của `r` số nguyên không âm có thứ tự. Theo phương pháp chia sao và vạch, số cách là `C(n+r−1,r−1)`.

### Ví dụ: mẫu số bình phương

\[
\frac{1}{(1-x)^2}
=1+2x+3x^2+4x^3+\cdots
\]

Do đó:

\[
[x^n](1-x)^{-2}=n+1.
\]

Với mẫu số lũy thừa ba:

\[
\frac{1}{(1-x)^3}
=\sum_{n\ge0}\binom{n+2}{2}x^n,
\]

nên hệ số của `xⁿ` là `(n+1)(n+2)/2`.

## 5. Nhị thức Newton với số mũ nguyên không âm

Với số nguyên `m≥0`:

\[
\boxed{(1+x)^m
=\sum_{k=0}^{m}\binom{m}{k}x^k.}
\]

Vì vậy:

\[
[x^k](1+x)^m=\binom{m}{k}
\]

nếu `0≤k≤m`; ngoài miền đó, hệ số bằng 0.

Với biểu thức `(a+bx)^m`, ta có:

\[
(a+bx)^m
=\sum_{k=0}^{m}\binom{m}{k}a^{m-k}b^kx^k,
\]

nên:

\[
\boxed{[x^k](a+bx)^m
=\binom{m}{k}a^{m-k}b^k.}
\]

### Ví dụ

Tìm hệ số của `x⁴` trong `(2+3x)⁶`:

\[
\begin{aligned}
[x^4](2+3x)^6
&=\binom64 2^{6-4}3^4\\
&=15\cdot4\cdot81\\
&=4860.
\end{aligned}
\]

Ta chỉ cần chọn đúng số hạng `k=4` trong khai triển, không cần viết toàn bộ bảy số hạng.

## 6. Nhị thức tổng quát và số mũ không nguyên

Với một tham số `α`, định nghĩa hệ số nhị thức tổng quát:

\[
\binom{\alpha}{n}
=\frac{\alpha(\alpha-1)\cdots(\alpha-n+1)}{n!},
\]

trong đó `C(α,0)=1`.

Khai triển nhị thức tổng quát là:

\[
\boxed{
(1+x)^\alpha
=\sum_{n\ge0}\binom{\alpha}{n}x^n.
}
\]

Khi `α` không phải số nguyên không âm, chuỗi thường có vô hạn số hạng. Xét như chuỗi giải tích quanh `x=0`, khai triển này hội tụ với `|x|<1` (trừ trường hợp số mũ nguyên không âm, khi chuỗi dừng thành đa thức).

Với số mũ âm nguyên `−r`, `r≥1`:

\[
\binom{-r}{n}=(-1)^n\binom{n+r-1}{r-1}.
\]

Vì thế:

\[
(1+x)^{-r}
=\sum_{n\ge0}(-1)^n
\binom{n+r-1}{r-1}x^n.
\]

### Ví dụ

\[
\frac{1}{(1+x)^3}
=1-3x+6x^2-10x^3+15x^4-\cdots.
\]

Do đó:

\[
[x^4](1+x)^{-3}
=(-1)^4\binom{6}{2}=15.
\]

## 7. Khai triển hàm mũ

Khai triển Maclaurin của hàm mũ là:

\[
\boxed{e^x=\sum_{n\ge0}\frac{x^n}{n!}.}
\]

Tổng quát:

\[
e^{cx}=\sum_{n\ge0}\frac{c^n}{n!}x^n,
\]

nên:

\[
\boxed{[x^n]e^{cx}=\frac{c^n}{n!}.}
\]

Với `e^{x^2}`:

\[
e^{x^2}=\sum_{n\ge0}\frac{x^{2n}}{n!}.
\]

Hệ số của lũy thừa bậc lẻ bằng 0, còn:

\[
[x^{2n}]e^{x^2}=\frac1{n!}.
\]

Ví dụ:

\[
[x^6]e^{2x}=\frac{2^6}{6!}=\frac{4}{45}.
\]

Lưu ý rằng hàm sinh mũ của dãy `(aₙ)` thường được viết `Σ aₙxⁿ/n!`. Vì vậy hệ số `[xⁿ]` của hàm sinh mũ là `aₙ/n!`, không phải trực tiếp `aₙ`.

## 8. Khai triển logarit

Hai khai triển quen thuộc quanh `x=0` là:

\[
\boxed{\log(1-x)
=-\sum_{n\ge1}\frac{x^n}{n}}
\]

và:

\[
\boxed{\log(1+x)
=\sum_{n\ge1}(-1)^{n+1}\frac{x^n}{n}.}
\]

Do đó, với `n≥1`:

\[
[x^n]\log(1-x)=-\frac1n,
\]

\[
[x^n]\log(1+x)=\frac{(-1)^{n+1}}n.
\]

Không có số hạng hằng vì `log(1)=0`.

### Ví dụ

\[
[x^5]\log(1-x)=-\frac15.
\]

Nếu cần hệ số của `xⁿ` trong `log(1−cx)`, thay `x` bằng `cx`:

\[
\log(1-cx)
=-\sum_{n\ge1}\frac{c^n}{n}x^n,
\]

nên hệ số là `−cⁿ/n`.

## 9. Khai triển lượng giác

Khai triển Maclaurin của sin và cos:

\[
\boxed{
\sin x=\sum_{n\ge0}(-1)^n
\frac{x^{2n+1}}{(2n+1)!}
}
\]

\[
\boxed{
\cos x=\sum_{n\ge0}(-1)^n
\frac{x^{2n}}{(2n)!}.
}
\]

Vì `sin x` chỉ có lũy thừa bậc lẻ, hệ số của `x^{2n}` bằng 0. Tương tự, `cos x` chỉ có lũy thừa bậc chẵn.

Ví dụ:

\[
[x^7]\sin x=-\frac1{7!}=-\frac1{5040},
\]

\[
[x^6]\cos x=-\frac1{6!}=-\frac1{720}.
\]

Với `sin(cx)` hoặc `cos(cx)`, hệ số tương ứng được nhân thêm `c` mũ bậc của `x`.

## 10. Trích hệ số bằng đạo hàm

Nếu `F(x)` có khai triển:

\[
F(x)=\sum_{n\ge0}a_nx^n,
\]

thì đạo hàm bậc `n` tại 0 cho:

\[
F^{(n)}(0)=n!a_n.
\]

Vì vậy:

\[
\boxed{[x^n]F(x)=\frac{F^{(n)}(0)}{n!}.}
\]

Đây là công thức trích hệ số từ khai triển Taylor. Nó hữu ích khi đạo hàm biểu thức gốc dễ hơn việc nhân khai triển.

### Ví dụ

Tìm `[x³] e^{2x}`. Ta có:

\[
F^{(3)}(x)=8e^{2x},
\]

nên:

\[
[x^3]e^{2x}=\frac{F^{(3)}(0)}{3!}
=\frac8{6}=\frac43.
\]

Đạo hàm cũng cho quy tắc dịch chỉ số. Nếu:

\[
F'(x)=\sum_{n\ge0}(n+1)a_{n+1}x^n,
\]

thì:

\[
\boxed{[x^n]F'(x)=(n+1)[x^{n+1}]F(x).}
\]

Tổng quát, với `k≥0`:

\[
[x^n]F^{(k)}(x)
=\frac{(n+k)!}{n!}[x^{n+k}]F(x).
\]

## 11. Trích hệ số bằng tích phân

Tích phân hình thức của chuỗi lũy thừa được xác định bằng cách tích phân từng số hạng:

\[
\int F(x)\,dx
=C+\sum_{n\ge0}\frac{a_n}{n+1}x^{n+1}.
\]

Nếu chọn hằng số tích phân bằng 0, ta có:

\[
\boxed{[x^n]\int_0^x F(t)\,dt
=\frac{[x^{n-1}]F(x)}{n}\quad(n\ge1).}
\]

Ví dụ:

\[
\int_0^x\frac{1}{1-t}\,dt
=\sum_{n\ge0}\frac{x^{n+1}}{n+1}
=-\log(1-x).
\]

Vì vậy hệ số của `xⁿ` trong `−log(1−x)` là `1/n` với `n≥1`.

## 12. Thay biến và dịch chỉ số

Cho:

\[
F(x)=\sum_{n\ge0}a_nx^n.
\]

### Thay `x` bằng `cx`

\[
F(cx)=\sum_{n\ge0}a_nc^nx^n,
\]

nên:

\[
\boxed{[x^n]F(cx)=c^na_n.}
\]

### Nhân với lũy thừa `x^m`

\[
x^mF(x)=\sum_{n\ge0}a_nx^{n+m}.
\]

Do đó:

\[
[x^n]x^mF(x)=
\begin{cases}
0,&n<m,\\
a_{n-m},&n\ge m.
\end{cases}
\]

### Chia cho `x^m`

Nếu `a₀=a₁=...=aₘ₋₁=0`, thì:

\[
\frac{F(x)}{x^m}
=\sum_{n\ge0}a_{n+m}x^n,
\]

nên `[xⁿ]F(x)/xᵐ=aₙ₊ₘ`.

### Đổi dấu biến

\[
F(-x)=\sum_{n\ge0}(-1)^na_nx^n,
\]

nên:

\[
[x^n]F(-x)=(-1)^na_n.
\]

Các phép thay biến và dịch chỉ số là những cách nhanh để chuyển một khai triển quen thuộc sang biểu thức cần tính.

## 13. Tích Cauchy và tổng chập hệ số

Cho hai chuỗi:

\[
F(x)=\sum_{n\ge0}a_nx^n,\qquad
G(x)=\sum_{n\ge0}b_nx^n.
\]

Tích của chúng có khai triển:

\[
F(x)G(x)=\sum_{n\ge0}c_nx^n,
\]

trong đó:

\[
\boxed{c_n=\sum_{k=0}^{n}a_kb_{n-k}.}
\]

Do đó:

\[
\boxed{[x^n]F(x)G(x)
=\sum_{k=0}^{n}[x^k]F(x)\,[x^{n-k}]G(x).}
\]

Đây là **tích Cauchy**; dãy `(cₙ)` là tổng chập của hai dãy hệ số.

### Ví dụ

Tìm hệ số của `x⁴` trong:

\[
\frac{1}{1-x}\cdot\frac{1}{1-x}.
\]

Mỗi thừa số có mọi hệ số bằng 1. Vì vậy:

\[
[x^4](1-x)^{-2}
=\sum_{k=0}^{4}1\cdot1=5.
\]

Kết quả cũng khớp với công thức `C(4+2−1,2−1)=5` ở phần lũy thừa chuỗi hình học.

## 14. Kết hợp nhị thức và chuỗi hình học

Một biểu thức thường gặp có dạng:

\[
(1+x)^m(1-x)^{-r}.
\]

Ta khai triển từng thừa số:

\[
(1+x)^m=\sum_{j=0}^{m}\binom mjx^j,
\]

\[
(1-x)^{-r}
=\sum_{k\ge0}\binom{k+r-1}{r-1}x^k.
\]

Theo tích Cauchy:

\[
\boxed{
[x^n](1+x)^m(1-x)^{-r}
=\sum_{j=0}^{\min(m,n)}
\binom mj\binom{n-j+r-1}{r-1}.
}
\]

### Ví dụ tính cụ thể

Tìm `[x⁴](1+3x)^5(1−x)⁻²`.

Ta có:

\[
(1+3x)^5=\sum_{j=0}^{5}\binom5j3^jx^j,
\]

và:

\[
(1-x)^{-2}=\sum_{k\ge0}(k+1)x^k.
\]

Do đó:

\[
\begin{aligned}
[x^4]& (1+3x)^5(1-x)^{-2}\\
={}&\binom50 3^0\cdot5
+\binom51 3^1\cdot4\\
&+\binom52 3^2\cdot3
+\binom53 3^3\cdot2\\
&+\binom54 3^4\cdot1\\
= {}&5+60+270+540+405\\
= {}&1280.
\end{aligned}
\]

Ta chỉ cần ghép những cặp số mũ có tổng bằng 4.

## 15. Phân tích phân thức để trích hệ số

Khi hàm sinh là một phân thức hữu tỉ, ta có thể phân tích thành các phần đơn giản có khai triển đã biết.

Ví dụ:

\[
F(x)=\frac{1}{(1-x)^2(1-2x)}.
\]

Phân tích thành phân thức đơn giản:

\[
\frac{1}{(1-x)^2(1-2x)}
=-\frac{1}{(1-x)^2}
-\frac{2}{1-x}
+\frac{4}{1-2x}.
\]

Dùng các khai triển:

\[
\frac1{(1-x)^2}=\sum_{n\ge0}(n+1)x^n,
\]

\[
\frac1{1-x}=\sum_{n\ge0}x^n,
\]

\[
\frac4{1-2x}=4\sum_{n\ge0}2^nx^n,
\]

ta thu được:

\[
\begin{aligned}
[x^n]F(x)
&=-(n+1)-2+4\cdot2^n\\
&=\boxed{2^{n+2}-n-3}.
\end{aligned}
\]

Với `n=6`, hệ số là:

\[
2^8-6-3=247.
\]

Phương pháp này đặc biệt hiệu quả khi mẫu số phân tích được thành các nhân tử tuyến tính hoặc lũy thừa của chúng.

## 16. Khai triển đa thức nhiều biến

Định lý đa thức cho biết:

\[
(x_1+x_2+\cdots+x_k)^n
=\sum_{a_1+\cdots+a_k=n}
\frac{n!}{a_1!a_2!\cdots a_k!}
x_1^{a_1}\cdots x_k^{a_k}.
\]

Vì vậy hệ số của `x₁^{a₁}...xₖ^{aₖ}` là:

\[
\boxed{\frac{n!}{a_1!a_2!\cdots a_k!}}
\]

khi `a₁+...+aₖ=n`; nếu tổng số mũ khác `n`, hệ số bằng 0.

### Ví dụ

Hệ số của `x²y³z` trong `(x+y+z)⁶` là:

\[
\frac{6!}{2!3!1!}=60.
\]

Đây là cách trích hệ số trực tiếp từ khai triển đa thức mà không cần viết tất cả số hạng.

## 17. Hàm sinh thường và hàm sinh mũ

Hai loại hàm sinh có quy ước hệ số khác nhau.

**Hàm sinh thường** của dãy `(aₙ)`:

\[
A(x)=\sum_{n\ge0}a_nx^n.
\]

Khi đó:

\[
a_n=[x^n]A(x).
\]

**Hàm sinh mũ** của dãy `(aₙ)`:

\[
\widehat A(x)=\sum_{n\ge0}a_n\frac{x^n}{n!}.
\]

Khi đó:

\[
a_n=n![x^n]\widehat A(x).
\]

Ví dụ, `eˣ=Σxⁿ/n!` là hàm sinh mũ của dãy hằng `aₙ=1`. Nếu đọc nó như hàm sinh thường thì dãy hệ số lại là `1/n!`. Vì vậy cần xác định loại hàm sinh trước khi diễn giải hệ số.

## 18. Bảng khai triển thường dùng

| Hàm | Khai triển quanh `x=0` | Hệ số cần nhớ |
|---|---|---|
| `1/(1−x)` | `Σₙ≥₀ xⁿ` | `[xⁿ]=1` |
| `1/(1−cx)` | `Σₙ≥₀ cⁿxⁿ` | `[xⁿ]=cⁿ` |
| `(1−x)⁻²` | `Σₙ≥₀(n+1)xⁿ` | `[xⁿ]=n+1` |
| `(1−x)⁻ʳ` | `Σₙ≥₀ C(n+r−1,r−1)xⁿ` | `C(n+r−1,r−1)` |
| `(1+x)^m` | `Σₖ₌₀ᵐ C(m,k)xᵏ` | `C(m,n)` trong miền `0≤n≤m` |
| `eˣ` | `Σₙ≥₀ xⁿ/n!` | `1/n!` |
| `log(1−x)` | `−Σₙ≥₁ xⁿ/n` | `−1/n` với `n≥1` |
| `log(1+x)` | `Σₙ≥₁(−1)ⁿ⁺¹xⁿ/n` | `(−1)ⁿ⁺¹/n` |
| `sin x` | `Σₙ≥₀(−1)ⁿx²ⁿ⁺¹/(2n+1)!` | chỉ bậc lẻ |
| `cos x` | `Σₙ≥₀(−1)ⁿx²ⁿ/(2n)!` | chỉ bậc chẵn |

Trong bảng, `C(a,b)` là ký hiệu cho hệ số nhị thức `\binom ab`. Các công thức chuỗi vô hạn được hiểu hình thức; khi xét hội tụ giải tích, cần dùng miền hội tụ tương ứng.

## 19. Ứng dụng trong đếm tổ hợp và truy hồi

Hàm sinh thường biến một dãy số thành một biểu thức đại số. Khi biểu thức được phân tích thành tích hoặc phân thức quen thuộc, ta có thể trích hệ số để khôi phục số lượng cấu hình.

### Đếm cách phân phối vật giống nhau

Hàm sinh của một hộp có thể chứa số vật không âm là:

\[
1+x+x^2+\cdots=\frac1{1-x}.
\]

Với `r` hộp phân biệt, hàm sinh là:

\[
(1-x)^{-r}.
\]

Hệ số:

\[
[x^n](1-x)^{-r}
=\binom{n+r-1}{r-1}
\]

đếm số cách phân phối `n` vật giống nhau vào `r` hộp phân biệt.

### Giải truy hồi Fibonacci bằng hàm sinh

Với `F₀=0`, `F₁=1` và `Fₙ=Fₙ₋₁+Fₙ₋₂`, hàm sinh thường:

\[
F(x)=\sum_{n\ge0}F_nx^n
\]

thỏa:

\[
F(x)=x+xF(x)+x^2F(x).
\]

Suy ra:

\[
F(x)=\frac{x}{1-x-x^2}.
\]

Trích hệ số `[xⁿ]F(x)` cho lại số Fibonacci. Phân tích mẫu số thành các nhân tử tuyến tính trên trường số thực hoặc số phức sẽ đưa ta về các khai triển hình học và công thức đóng.

## 20. Những lỗi thường gặp khi trích hệ số

| Lỗi | Vì sao sai hoặc chưa đủ? | Cách khắc phục |
|---|---|---|
| Đọc nhầm `[xⁿ]F(x)` thành giá trị `F(n)` | Ký hiệu lấy hệ số, không thay `x=n` | Viết khai triển theo lũy thừa rồi xác định hệ số |
| Quên hệ số `cⁿ` khi thay `x` bằng `cx` | Mỗi số hạng `xⁿ` được nhân với `cⁿ` | Dùng `[xⁿ]F(cx)=cⁿ[xⁿ]F(x)` |
| Dùng nhị thức Newton hữu hạn cho số mũ tùy ý | Số mũ không nguyên hoặc âm thường cho chuỗi vô hạn | Dùng hệ số nhị thức tổng quát và xét miền hội tụ khi cần |
| Quên dấu luân phiên trong `(1+x)⁻ʳ` hoặc `log(1+x)` | Thay dấu biến làm xuất hiện `(-1)ⁿ` | Viết rõ khai triển trước khi trích hệ số |
| Quên cận của tổng chập | Chỉ các cặp số mũ có tổng bằng `n` mới đóng góp | Dùng `Σₖ₌₀ⁿ aₖbₙ₋ₖ` |
| Nhầm hàm sinh thường với hàm sinh mũ | Hàm sinh mũ có hệ số `aₙ/n!` | Nhân hệ số trích được với `n!` khi khôi phục `aₙ` |
| Phân tích phân thức sai | Các hệ số của phần đơn giản sai kéo theo mọi hệ số sai | Quy đồng kiểm tra lại đẳng thức phân thức |
| Bỏ qua điều kiện hội tụ khi tính giá trị hàm | Khai triển có thể không hội tụ tại điểm đang xét | Phân biệt thao tác hình thức và đánh giá giải tích |
| Không xét hệ số ngoài miền | Một số khai triển hữu hạn có hệ số bằng 0 ngoài bậc tối đa | Ghi rõ miền chỉ số của hệ số nhị thức |

## 21. Quy trình trích một hệ số

Khi cần tính `[xⁿ]F(x)`, hãy thực hiện:

1. **Xác định loại biểu thức:** đa thức, phân thức hữu tỉ, tích chuỗi hay hàm giải tích quen thuộc.
2. **Nhận dạng dạng chuẩn:** chuỗi hình học, nhị thức, hàm mũ, logarit hoặc lượng giác.
3. **Đưa về biến chuẩn:** dùng thay biến `cx`, đổi dấu hoặc tách nhân tử.
4. **Chọn phép biến đổi:** dùng đạo hàm, tích phân, tích Cauchy hoặc phân tích phân thức nếu phù hợp.
5. **Theo dõi chỉ số:** kiểm tra dịch chỉ số khi nhân/chia với `xᵐ` hoặc khi lấy đạo hàm.
6. **Tính hệ số:** áp dụng công thức cho đúng bậc `n`.
7. **Kiểm tra dấu và miền:** xác nhận dấu luân phiên, điều kiện tham số và cận chỉ số.
8. **Đối chiếu:** khai triển vài số hạng đầu hoặc thay một giá trị nhỏ để kiểm tra nếu biểu thức cho phép.
9. **Diễn giải:** nếu là hàm sinh, liên hệ hệ số với số lượng hoặc số hạng của dãy ban đầu.

Trước khi kết luận, tự hỏi:

- Hệ số cần lấy là của `xⁿ` hay của một lũy thừa khác?
- Biểu thức đã được viết theo đúng biến và đúng dạng chuẩn chưa?
- Có hệ số nhân thêm do thay biến hoặc dịch chỉ số không?
- Tích hai chuỗi đã được xử lý bằng tổng chập đúng cận chưa?
- Đây là hàm sinh thường hay hàm sinh mũ?
- Có điều kiện tham số hoặc điều kiện hội tụ nào cần nêu không?

## 22. Ghi nhớ

- `[xⁿ]F(x)` là hệ số của `xⁿ` trong khai triển của `F(x)`.
- Chuỗi hình học cho `[xⁿ](1−cx)⁻¹=cⁿ`.
- Với `r≥1`, `[xⁿ](1−x)⁻ʳ=C(n+r−1,r−1)`.
- Nhị thức Newton cho hệ số `C(m,n)` trong `(1+x)^m`; nhị thức tổng quát mở rộng cho số mũ không nguyên.
- Đạo hàm và tích phân giúp dịch chỉ số và thay đổi hệ số theo công thức xác định.
- Tích Cauchy biến phép nhân hàm sinh thành tổng chập hệ số.
- Phân tích phân thức đưa hàm hữu tỉ về các khai triển quen thuộc.
- Hàm sinh mũ có hệ số `aₙ/n!`, vì vậy cần nhân `n!` để khôi phục dãy.
- Phải theo dõi dấu, chỉ số, tham số và miền hội tụ khi dùng các khai triển.
