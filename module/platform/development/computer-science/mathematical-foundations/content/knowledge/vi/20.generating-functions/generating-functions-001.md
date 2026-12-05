# Chuỗi lũy thừa hình thức và cách đọc hệ số

Một dãy số có thể được viết lại thành một biểu thức đại số bằng cách gắn phần tử thứ n của dãy với hệ số của `xⁿ`. Chẳng hạn, dãy `1, 1, 1, 1, ...` được mã hóa bởi `1+x+x²+x³+...`, còn dãy Fibonacci bắt đầu `0,1,1,2,3,5,...` được mã hóa bởi `x+x²+2x³+3x⁴+5x⁵+...`. Biểu thức như vậy gọi là **chuỗi lũy thừa hình thức**.

Từ chuỗi, ta có thể đọc lại từng phần tử bằng cách lấy hệ số trước một lũy thừa cụ thể. Phép cộng chuỗi cộng các hệ số cùng bậc; phép nhân chuỗi tạo ra phép chập của các hệ số. Những phép toán này giúp chuyển bài toán về dãy số thành bài toán đại số, đặc biệt hữu ích khi giải hệ thức truy hồi và đếm cấu hình trong khoa học máy tính.

Bài học thuộc chương **Hàm sinh** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Trọng tâm là định nghĩa chuỗi lũy thừa hình thức, cách so sánh và thao tác với hệ số, cách đọc hệ số bằng ký hiệu `[xⁿ]`, cùng những điều kiện cần thiết khi nhân, chia, lấy đạo hàm hoặc hợp thành chuỗi.

Sau bài học, bạn có thể:

- Viết một dãy thành chuỗi lũy thừa hình thức.
- Phân biệt chuỗi hình thức với chuỗi lũy thừa xét hội tụ trong giải tích.
- Đọc hệ số của một bậc bằng ký hiệu `[xⁿ]F(x)`.
- Cộng và nhân chuỗi bằng các công thức hệ số.
- Giải thích phép nhân chuỗi tạo ra phép chập của hai dãy.
- Xác định khi nào một chuỗi có nghịch đảo nhân và khi nào có thể hợp thành hai chuỗi.
- Dùng chuỗi hình thức để biểu diễn dãy tích lũy và thiết lập hàm sinh cho một hệ thức truy hồi đơn giản.

## 1. Từ dãy số đến chuỗi lũy thừa

Cho một dãy hệ số:

\[
a_0,a_1,a_2,a_3,\ldots
\]

Ta gắn hệ số `aₙ` với lũy thừa `xⁿ` và viết:

\[
\boxed{A(x)=a_0+a_1x+a_2x^2+a_3x^3+\cdots
=\sum_{n=0}^{\infty}a_nx^n.}
\]

Biểu thức A(x) được gọi là chuỗi lũy thừa hình thức (formal power series). Biến x ở đây là ký hiệu hình thức. Ta chưa gán cho x một giá trị số và không yêu cầu chuỗi hội tụ.

Ví dụ:

| Dãy hệ số | Chuỗi hình thức |
|---|---|
| `1,1,1,1,...` | `1+x+x²+x³+...` |
| `0,1,2,3,...` | `x+2x²+3x³+...` |
| `1,0,1,0,1,0,...` | `1+x²+x⁴+x⁶+...` |
| `1,2,4,8,16,...` | `1+2x+4x²+8x³+...` |

Mỗi chuỗi tương ứng với đúng một dãy hệ số. Ngược lại, mọi dãy hệ số trên một tập hệ số đã chọn đều xác định một chuỗi hình thức.

### Trường hệ số

Thông thường, ta chọn hệ số `aₙ` thuộc một trường như số thực `ℝ`, số hữu tỉ `ℚ` hoặc số phức `ℂ`. Tổng quát hơn, có thể làm việc trên một vành giao hoán có phần tử đơn vị R. Khi đó tập các chuỗi hình thức được ký hiệu:

\[
R[[x]].
\]

Ký hiệu này đọc là “R chuỗi lũy thừa hình thức theo x”. Trong phần lớn ví dụ nhập môn, hệ số là số nguyên, hữu tỉ hoặc thực.

## 2. Chuỗi hình thức khác chuỗi lũy thừa giải tích

Trong giải tích, chuỗi lũy thừa:

\[
\sum_{n=0}^{\infty}a_nx^n
\]

được xem như một biểu thức có giá trị khi thay x bằng một số thích hợp và chuỗi hội tụ. Khi đó ta quan tâm bán kính hội tụ, miền hội tụ và các định lý về giới hạn.

Trong đại số hình thức, chuỗi được xem là một dãy hệ số vô hạn có các phép toán được định nghĩa trực tiếp trên hệ số. Ta không hỏi tổng vô hạn có hội tụ tại một giá trị x hay không.

Ví dụ, chuỗi hình thức:

\[
1+x+x^2+x^3+\cdots
\]

được ký hiệu gọn là:

\[
\frac{1}{1-x}.
\]

Đây là cách viết đại số vì nó là nghịch đảo hình thức của `1−x`; ta có thể kiểm tra bằng phép nhân hệ số. Không cần giả sử `|x|<1` trong ngữ cảnh hình thức. Nếu xem nó như chuỗi số thực hoặc phức, điều kiện hội tụ sẽ là một vấn đề riêng.

| Góc nhìn | Chuỗi lũy thừa hình thức | Chuỗi lũy thừa giải tích |
|---|---|---|
| Đối tượng | Dãy hệ số | Hàm được biểu diễn bằng chuỗi |
| Biến x | Ký hiệu hình thức | Giá trị thuộc miền số |
| Điều kiện hội tụ | Không yêu cầu | Phải xét hội tụ |
| Bình đẳng | Hai chuỗi bằng nhau khi mọi hệ số bằng nhau | Hai biểu thức có cùng giá trị trên miền đang xét |
| Mục tiêu thường gặp | Đại số, tổ hợp, hệ thức truy hồi | Tính giá trị, xấp xỉ và phân tích hàm |

Một chuỗi có thể vừa được nghiên cứu hình thức vừa hội tụ trong một miền nào đó. Hai cách nhìn có thể hỗ trợ nhau, nhưng các phép biến đổi hình thức không cần dựa vào hội tụ.

## 3. Bình đẳng của hai chuỗi và cách đọc hệ số

Hai chuỗi hình thức:

\[
A(x)=\sum_{n\ge0}a_nx^n,\qquad
B(x)=\sum_{n\ge0}b_nx^n
\]

được xem là bằng nhau khi và chỉ khi mọi hệ số tương ứng bằng nhau:

\[
\boxed{A(x)=B(x)\iff a_n=b_n\text{ với mọi }n\ge0.}
\]

Đây là nguyên tắc cơ bản để đọc và so sánh chuỗi. Không cần thay x bằng số hay tính tổng vô hạn.

### Ký hiệu lấy hệ số

Ký hiệu:

\[
\boxed{[x^n]A(x)=a_n}
\]

được gọi là phép lấy hệ số của `xⁿ` trong A(x).

Ví dụ, với:

\[
A(x)=4-3x+7x^2+0x^3+5x^4+\cdots,
\]

ta có:

\[
[x^0]A(x)=4,\quad [x]A(x)=-3,
\]

\[
[x^2]A(x)=7,\quad [x^3]A(x)=0,\quad [x^4]A(x)=5.
\]

Nếu không ghi số mũ, `[x]A(x)` có nghĩa là hệ số của x, tức hệ số bậc 1. Cần phân biệt `[xⁿ]A(x)` với `A(x)`: một bên là hệ số, bên kia là cả chuỗi.

### Cách đọc hệ số từ một biểu thức

Cho:

\[
F(x)=2+5x+3x^2+8x^3.
\]

Hệ số bậc 2 là:

\[
[x^2]F(x)=3.
\]

Hệ số bậc 5 bằng 0 vì không có hạng tử `x⁵`:

\[
[x^5]F(x)=0.
\]

Ta thường quy ước mọi hệ số không được viết ra đều bằng 0 đối với đa thức hữu hạn. Với chuỗi vô hạn, hệ số của mỗi bậc vẫn được xác định riêng.

## 4. Phép cộng và nhân với hằng số

Cho:

\[
A(x)=\sum_{n\ge0}a_nx^n,\qquad
B(x)=\sum_{n\ge0}b_nx^n.
\]

Phép cộng được định nghĩa theo từng hệ số:

\[
\boxed{A(x)+B(x)=\sum_{n\ge0}(a_n+b_n)x^n.}
\]

Nhân chuỗi với một hằng số c:

\[
\boxed{cA(x)=\sum_{n\ge0}(ca_n)x^n.}
\]

Ví dụ:

\[
A(x)=1+2x+3x^2+\cdots,
\]

\[
B(x)=4-x+5x^2+\cdots.
\]

Khi đó:

\[
A(x)+B(x)=5+x+8x^2+\cdots.
\]

Ở mỗi bậc, ta chỉ cộng hai hệ số cùng bậc. Không có hạng `x²` nào được cộng với hạng x.

## 5. Phép nhân chuỗi và phép chập hệ số

Phép nhân hai chuỗi được định nghĩa sao cho hệ số của `xⁿ` là tổng các tích có tổng số mũ bằng n:

\[
\boxed{
A(x)B(x)=\sum_{n\ge0}c_nx^n,
\qquad c_n=\sum_{k=0}^{n}a_kb_{n-k}.
}
\]

Công thức:

\[
c_n=a_0b_n+a_1b_{n-1}+\cdots+a_nb_0
\]

được gọi là **phép chập** (convolution) của hai dãy hệ số.

Với mỗi n cố định, tổng chỉ có `n+1` số hạng. Vì vậy, hệ số `cₙ` luôn được tính bằng hữu hạn phép cộng và nhân, dù A và B có vô hạn hệ số.

### Ví dụ tính tích

Cho:

\[
A(x)=1+2x+3x^2,\qquad
B(x)=1-x+x^2.
\]

Hệ số tích được tính:

\[
c_0=1\cdot1=1,
\]

\[
c_1=1\cdot(-1)+2\cdot1=1,
\]

\[
c_2=1\cdot1+2\cdot(-1)+3\cdot1=2,
\]

\[
c_3=2\cdot1+3\cdot(-1)=-1,
\]

\[
c_4=3\cdot1=3.
\]

Do đó:

\[
\boxed{A(x)B(x)=1+x+2x^2-x^3+3x^4.}
\]

### Hình dung phép chập

Để tạo hệ số bậc n, ta ghép mọi cặp hệ số có chỉ số cộng lại bằng n:

| Hệ số cần tìm | Các tích đóng góp |
|---|---|
| `c₀` | `a₀b₀` |
| `c₁` | `a₀b₁ + a₁b₀` |
| `c₂` | `a₀b₂ + a₁b₁ + a₂b₀` |
| `c₃` | `a₀b₃ + a₁b₂ + a₂b₁ + a₃b₀` |

Quy tắc này là nền tảng của tích Cauchy cho chuỗi hình thức và cũng xuất hiện khi kết hợp hai cấu hình độc lập: tổng kích thước của cấu hình kết hợp bằng tổng kích thước hai thành phần.

## 6. Các tính chất đại số cơ bản

Với hệ số trong một vành giao hoán có đơn vị, các chuỗi hình thức tạo thành một vành `R[[x]]` dưới phép cộng và nhân vừa định nghĩa.

Các tính chất quen thuộc được kế thừa:

- Phép cộng có tính giao hoán: `A+B=B+A`.
- Phép cộng có tính kết hợp: `(A+B)+C=A+(B+C)`.
- Chuỗi 0 là phần tử không của phép cộng.
- Chuỗi 1 là phần tử đơn vị của phép nhân.
- Phép nhân có tính kết hợp và giao hoán khi vành hệ số giao hoán.
- Phép nhân phân phối đối với phép cộng.

Phần tử không và phần tử đơn vị là:

\[
0=0+0x+0x^2+\cdots,
\]

\[
1=1+0x+0x^2+\cdots.
\]

Các tính chất này có thể được kiểm tra bằng cách xét hệ số của từng bậc và dùng các tính chất tương ứng trong vành R.

## 7. Chuỗi hình học và nghịch đảo hình thức

Một ví dụ quan trọng là chuỗi hình học:

\[
G(x)=1+x+x^2+x^3+\cdots.
\]

Nhân với `1−x`:

\[
\begin{aligned}
(1-x)G(x)
&=(1+x+x^2+x^3+\cdots)\\
&\quad-(x+x^2+x^3+x^4+\cdots)\\
&=1.
\end{aligned}
\]

Mọi hệ số bậc dương triệt tiêu, còn hệ số bậc 0 bằng 1. Do đó:

\[
\boxed{1+x+x^2+\cdots=\frac1{1-x}}
\]

theo nghĩa nghịch đảo trong vành chuỗi hình thức.

Tương tự:

\[
\boxed{\frac1{1+x}=1-x+x^2-x^3+\cdots.}
\]

Ta kiểm tra bằng cách nhân `(1+x)` với chuỗi bên phải; các hệ số từ bậc 1 trở đi triệt tiêu.

### Khi nào một chuỗi có nghịch đảo nhân?

Giả sử:

\[
A(x)=a_0+a_1x+a_2x^2+\cdots.
\]

Muốn tìm B(x) sao cho `A(x)B(x)=1`, viết:

\[
B(x)=b_0+b_1x+b_2x^2+\cdots.
\]

So sánh hệ số:

\[
a_0b_0=1,
\]

và với `n≥1`:

\[
\sum_{k=0}^{n}a_kb_{n-k}=0.
\]

Nếu `a₀` khả nghịch trong vành hệ số (đặc biệt, nếu hệ số thuộc một trường và `a₀≠0`), ta xác định được:

\[
\boxed{b_0=a_0^{-1},}
\]

\[
\boxed{
b_n=-a_0^{-1}\sum_{k=1}^{n}a_kb_{n-k}
\quad(n\ge1).
}
\]

Vì bậc n chỉ phụ thuộc các hệ số `b₀,...,bₙ₋₁` đã biết, công thức xác định lần lượt mọi hệ số của nghịch đảo. Điều kiện hệ số tự do khả nghịch cũng là điều kiện cần: từ `a₀b₀=1`, a₀ phải có nghịch đảo.

Ví dụ, tìm nghịch đảo của `A(x)=2+3x+x²` trên hệ số hữu tỉ. Ta có:

\[
b_0=\frac12.
\]

Ở bậc 1:

\[
2b_1+3b_0=0
\Rightarrow b_1=-\frac34.
\]

Ở bậc 2:

\[
2b_2+3b_1+b_0=0
\Rightarrow b_2=\frac78.
\]

Vì vậy ba hệ số đầu của nghịch đảo là:

\[
A(x)^{-1}=\frac12-\frac34x+\frac78x^2+\cdots.
\]

## 8. Dịch chuỗi và đọc lại chỉ số

Nhân một chuỗi với x làm dịch các hệ số lên một bậc:

\[
xA(x)=a_0x+a_1x^2+a_2x^3+\cdots.
\]

Do đó:

\[
[x^0](xA(x))=0,
\]

và với `n≥1`:

\[
\boxed{[x^n](xA(x))=a_{n-1}.}
\]

Tổng quát, với số nguyên dương r:

\[
[x^n](x^rA(x))=
\begin{cases}
0,&n<r,\\
a_{n-r},&n\ge r.
\end{cases}
\]

Ngược lại, bỏ hệ số đầu và dịch chỉ số thường được biểu diễn bằng phép chia cho x khi chuỗi có hệ số tự do bằng 0. Nếu `A(x)=a₁x+a₂x²+...`, thì:

\[
\frac{A(x)}x=a_1+a_2x+a_3x^2+\cdots.
\]

Phép chia cho x ở đây chỉ là dịch chỉ số, không phải nghịch đảo nhân của x trong `R[[x]]`; x không có nghịch đảo trong vành chuỗi hình thức.

## 9. Chuỗi của dãy tích lũy

Cho dãy `a₀,a₁,...` và đặt dãy tổng tiền tố:

\[
b_n=\sum_{k=0}^{n}a_k.
\]

Đặt:

\[
A(x)=\sum_{n\ge0}a_nx^n,\qquad
B(x)=\sum_{n\ge0}b_nx^n.
\]

Ta có:

\[
\begin{aligned}
B(x)&=\sum_{n\ge0}\left(\sum_{k=0}^{n}a_k\right)x^n\\
&=\left(\sum_{k\ge0}a_kx^k\right)
  \left(1+x+x^2+\cdots\right).
\end{aligned}
\]

Vì hệ số bậc n của tích là `a₀+a₁+...+aₙ`, nên:

\[
\boxed{B(x)=\frac{A(x)}{1-x}.}
\]

Đây là một ứng dụng trực tiếp của phép chập và chuỗi hình học. Nó cho biết phép cộng dồn một dãy tương ứng với nhân hàm sinh của dãy đó với `1/(1−x)`.

Ví dụ, nếu `aₙ=1` với mọi n thì:

\[
A(x)=\frac1{1-x}.
\]

Dãy tổng tiền tố là `bₙ=n+1`, nên:

\[
B(x)=\frac1{(1-x)^2}
=1+2x+3x^2+4x^3+\cdots.
\]

## 10. Đạo hàm hình thức

Đạo hàm hình thức được định nghĩa trực tiếp trên hệ số:

\[
\boxed{
A'(x)=\sum_{n\ge1}na_nx^{n-1}.
}
\]

Không cần xét giới hạn hay hội tụ. Ví dụ:

\[
A(x)=3+2x+5x^2+4x^3+\cdots
\]

thì:

\[
A'(x)=2+10x+12x^2+\cdots.
\]

Đạo hàm hình thức tuân theo quy tắc tuyến tính và quy tắc tích:

\[
(A+B)'=A'+B',
\]

\[
(AB)'=A'B+AB'.
\]

Các đẳng thức được chứng minh bằng cách so sánh hệ số và dùng phép chập. Nếu cần tích phân hình thức theo cách chia hệ số cho `n+1`, ta cần các số `1,2,3,...` khả nghịch trong vành hệ số; điều này luôn đúng trên `ℚ`, `ℝ` hoặc `ℂ`, nhưng không đúng trong mọi trường hệ số có đặc số dương.

## 11. Hợp thành chuỗi hình thức

Cho:

\[
F(x)=\sum_{n\ge0}a_nx^n,
\qquad G(x)=\sum_{n\ge0}g_nx^n.
\]

Ta muốn thay x trong F bằng G(x), tạo thành `F(G(x))`. Đối với chuỗi hình thức, điều kiện thông dụng để phép hợp thành được xác định là:

\[
\boxed{G(0)=g_0=0.}
\]

Khi đó:

\[
F(G(x))=\sum_{n\ge0}a_nG(x)^n.
\]

Vì G không có hệ số tự do, lũy thừa `G(x)^n` chỉ có các bậc từ n trở lên. Do đó, để tính hệ số của `x^m`, chỉ cần xét các số hạng n không vượt quá m; tổng đóng góp cho mỗi hệ số là hữu hạn.

Nếu `G(0)≠0`, phép hợp thành không được xác định nói chung trong vành chuỗi hình thức: ngay cả hệ số tự do có thể nhận đóng góp từ vô hạn số hạng của F. Vì vậy, không được thay chuỗi này vào chuỗi kia mà bỏ qua điều kiện hệ số tự do.

Ví dụ, với `F(x)=1+x+x²+...` và `G(x)=x+x²` thì `G(0)=0`, nên hợp thành được xác định hình thức. Ta có:

\[
F(G(x))=1+G(x)+G(x)^2+G(x)^3+\cdots.
\]

Muốn lấy hệ số bậc 2, chỉ cần xét `1`, G và `G²`, vì các lũy thừa từ bậc 3 trở lên không thể đóng góp vào `x²`.

## 12. Ví dụ hàm sinh cho dãy Fibonacci

Dãy Fibonacci được xác định bởi:

\[
F_0=0,\quad F_1=1,\quad
F_n=F_{n-1}+F_{n-2}\quad(n\ge2).
\]

Các số hạng đầu là:

\[
0,1,1,2,3,5,8,13,\ldots
\]

Định nghĩa chuỗi hình thức:

\[
F(x)=\sum_{n\ge0}F_nx^n.
\]

Nhân hệ thức truy hồi với `xⁿ` rồi cộng từ n=2 trở đi:

\[
\sum_{n\ge2}F_nx^n
=\sum_{n\ge2}F_{n-1}x^n
+\sum_{n\ge2}F_{n-2}x^n.
\]

Ta có:

\[
\sum_{n\ge2}F_nx^n=F(x)-x,
\]

\[
\sum_{n\ge2}F_{n-1}x^n=xF(x),
\]

\[
\sum_{n\ge2}F_{n-2}x^n=x^2F(x).
\]

Suy ra:

\[
F(x)-x=xF(x)+x^2F(x).
\]

Chuyển vế:

\[
(1-x-x^2)F(x)=x.
\]

Vì hệ số tự do của `1−x−x²` là 1, chuỗi này có nghịch đảo hình thức. Do đó:

\[
\boxed{F(x)=\frac{x}{1-x-x^2}.}
\]

Đẳng thức này là một biểu diễn hình thức của dãy Fibonacci. Nó không có nghĩa ta đã cần xét miền hội tụ; nếu muốn nghiên cứu hàm số thực hoặc phức tương ứng, đó là bước phân tích giải tích riêng.

## 13. Đọc hệ số và thao tác với hàm sinh: quy trình thực hành

Khi được cho một chuỗi hình thức hoặc một dãy cần biểu diễn, hãy làm theo các bước:

1. **Xác định dãy hệ số:** ghi rõ chỉ số bắt đầu từ 0 hay từ 1 và các giá trị ban đầu.
2. **Viết chuỗi:** đặt `A(x)=Σ aₙxⁿ`, không bỏ sót hệ số tự do.
3. **Đọc hệ số:** dùng `[xⁿ]A(x)` để chỉ đúng phần tử cần lấy.
4. **Khi cộng:** cộng các hệ số cùng bậc.
5. **Khi nhân:** dùng `cₙ=Σₖ₌₀ⁿ aₖbₙ₋ₖ`, kiểm tra các cặp chỉ số có tổng bằng n.
6. **Khi lấy nghịch đảo:** kiểm tra hệ số tự do có khả nghịch trước khi giải truy hồi hệ số.
7. **Khi hợp thành:** kiểm tra chuỗi được thay vào có hệ số tự do bằng 0.
8. **Khi dùng cho hệ thức truy hồi:** nhân từng hạng với lũy thừa x thích hợp, cộng theo miền chỉ số và xử lý riêng các giá trị ban đầu.
9. **Kiểm tra:** khai triển vài hệ số đầu để xác nhận công thức chuỗi khớp với dãy ban đầu.

| Mục tiêu | Công cụ |
|---|---|
| Lấy phần tử thứ n của dãy | `[xⁿ]A(x)` |
| Cộng hai dãy theo từng vị trí | `A(x)+B(x)` |
| Kết hợp hai dãy theo tổng chỉ số | Tích `A(x)B(x)` và phép chập |
| Dịch dãy một vị trí | Nhân với x |
| Tạo dãy tổng tiền tố | Nhân với `1/(1−x)` |
| Tìm nghịch đảo | Điều kiện hệ số tự do khả nghịch và công thức truy hồi hệ số |
| Thay biến hình thức | Hợp thành với chuỗi trong có hệ số tự do 0 |

## 14. Những lỗi thường gặp

- **Coi chuỗi hình thức là tổng số đã hội tụ:** trong đại số hình thức, x là ký hiệu và không cần điều kiện hội tụ.
- **Nhầm `[xⁿ]A(x)` với A(x):** ký hiệu ngoặc vuông lấy một hệ số, không trả về cả chuỗi.
- **Đọc sai chỉ số:** hệ số của `x⁰` là `a₀`; hệ số của x là `a₁`.
- **Nhân hệ số cùng chỉ số:** hệ số bậc n của tích là tổng `aₖbₙ₋ₖ`, không phải chỉ `aₙbₙ`.
- **Cho rằng tích hai chuỗi cần cộng vô hạn số hạng để tính một hệ số:** mỗi hệ số tích chỉ có hữu hạn `n+1` đóng góp.
- **Chia cho chuỗi có hệ số tự do bằng 0:** một chuỗi chỉ có nghịch đảo nhân trong R[[x]] khi hệ số tự do là phần tử khả nghịch.
- **Coi x có nghịch đảo trong R[[x]]:** chia cho x trong một số phép biến đổi là dịch chỉ số trên chuỗi có hệ số tự do 0, không phải phép nhân với nghịch đảo của x trong vành.
- **Hợp thành khi chuỗi trong có hệ số tự do khác 0:** phép hợp thành có thể không xác định hình thức vì một hệ số nhận vô hạn đóng góp.
- **Bỏ qua điều kiện hệ số khi tích phân:** chia cho số nguyên dương có thể không hợp lệ trong mọi vành hệ số.
- **Quên giá trị ban đầu khi biến đổi truy hồi:** các hạng đầu bị loại khỏi tổng phải được đưa vào phương trình hàm sinh.
- **Dùng một biểu thức hữu tỉ mà quên ý nghĩa hình thức:** phân số biểu diễn nghịch đảo chuỗi khi mẫu có hệ số tự do khả nghịch.

## 15. Bài tập tự kiểm tra

**Bài 1 – Viết chuỗi.** Viết chuỗi hình thức cho các dãy: (a) `2,2,2,2,...`; (b) `0,1,0,1,...`; (c) `1,3,9,27,...`.

**Bài 2 – Đọc hệ số.** Cho `A(x)=5−2x+4x³+7x⁵`. Tính `[x⁰]A(x)`, `[x]A(x)`, `[x²]A(x)` và `[x⁵]A(x)`.

**Bài 3 – Phép cộng.** Cho `A(x)=1+2x+3x²+...` và `B(x)=2−x+4x²+...`. Viết ba hệ số đầu của `A(x)+B(x)`.

**Bài 4 – Phép nhân.** Cho `A(x)=1+x+x²` và `B(x)=1−x+2x²`. Dùng phép chập để tính các hệ số từ bậc 0 đến bậc 4 của tích.

**Bài 5 – Chuỗi hình học.** Chứng minh bằng cách nhân hệ số rằng `(1−x)(1+x+x²+...)=1` trong vành chuỗi hình thức.

**Bài 6 – Nghịch đảo.** Tìm ba hệ số đầu của nghịch đảo hình thức của `A(x)=1−2x`, rồi kiểm tra bằng cách nhân lại.

**Bài 7 – Dãy tích lũy.** Nếu `A(x)=1+2x+3x²+...`, hãy viết biểu thức hàm sinh cho dãy tổng tiền tố và tính ba hệ số đầu.

**Bài 8 – Hợp thành.** Với `F(x)=1+x+x²+...` và `G(x)=x+x²`, giải thích vì sao `F(G(x))` được xác định hình thức. Tìm hệ số bậc 0, 1 và 2.

**Bài 9 – Fibonacci.** Dùng hệ thức truy hồi Fibonacci để suy ra `F(x)=x/(1−x−x²)`. Nêu rõ các số hạng ban đầu cần tách ra khi cộng từ n=2.

**Bài tập tổng hợp:** Một dãy `aₙ` được xác định bởi `a₀=1` và `aₙ=2aₙ₋₁+1` với `n≥1`. Đặt `A(x)=Σₙ≥0 aₙxⁿ`. Hãy nhân hệ thức truy hồi với `xⁿ`, cộng theo n, tách số hạng đầu, tìm biểu thức hình thức của A(x), rồi khai triển vài hệ số đầu để kiểm tra chúng khớp với dãy ban đầu.

Chuỗi lũy thừa hình thức mã hóa một dãy bằng cách đặt hệ số `aₙ` trước `xⁿ`; ký hiệu `[xⁿ]` đọc lại đúng phần tử đó. Phép nhân chuỗi tạo phép chập, còn nghịch đảo và hợp thành cần các điều kiện riêng về hệ số tự do. Khi dùng hàm sinh để giải bài toán dãy, hãy giữ rõ chỉ số và các giá trị ban đầu để mỗi hệ số được xác định chính xác.
