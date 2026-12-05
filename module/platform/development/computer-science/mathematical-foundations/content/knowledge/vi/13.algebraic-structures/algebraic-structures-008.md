# Đa thức, phép chia đa thức và nghiệm

Đa thức là một biểu thức đại số được tạo từ các hệ số và lũy thừa nguyên không âm của biến. Đa thức có thể được cộng, trừ, nhân và chia theo một thuật toán có dư tương tự phép chia số nguyên. Khi thay một giá trị vào biến, ta nhận được giá trị của đa thức; nếu kết quả bằng 0 thì giá trị đó là một nghiệm.

Ba ý tưởng liên kết chặt chẽ với nhau: phép chia đa thức tạo ra thương và số dư; định lý dư cho biết số dư khi chia cho `x-a` chính là `f(a)`; định lý nhân tử biến điều kiện `f(a)=0` thành điều kiện chia hết cho `x-a`. Những kết quả này giúp phân tích nghiệm, phân tích nhân tử và xây dựng thuật toán xử lý biểu thức trong khoa học máy tính.

## 1. Định nghĩa đa thức

Cho `F` là một trường số, chẳng hạn `ℚ`, `ℝ` hoặc `ℂ`. Một đa thức một biến `x` trên `F` có dạng:

\[
f(x)=a_nx^n+a_{n-1}x^{n-1}+\cdots+a_1x+a_0,
\]

trong đó `a₀,...,aₙ ∈ F`, `n` là số nguyên không âm và các số `aᵢ` được gọi là hệ số. Nếu `aₙ ≠ 0`, bậc của đa thức là `n`:

\[
\deg f=n.
\]

Hệ số `aₙ` được gọi là hệ số đầu (*leading coefficient*). Hạng tử `aₙxⁿ` là hạng tử đầu.

Ví dụ:

\[
f(x)=3x^4-2x^2+7x-5
\]

có bậc 4, hệ số đầu là 3 và hệ số tự do là -5. Các hệ số của `x³` bằng 0; việc thiếu một lũy thừa ở giữa không làm thay đổi định nghĩa đa thức.

Đa thức không có biến thực chất là đa thức hằng. Ví dụ `f(x)=7` có bậc 0. Với đa thức không `f(x)=0`, quy ước bậc thường dùng là `−∞` hoặc để bậc không xác định; cần nêu quy ước khi một công thức có thể áp dụng cho đa thức không.

## 2. Đa thức là đối tượng hình thức

Một đa thức được xác định bởi dãy hệ số, không chỉ bởi giá trị của nó tại một vài điểm. Chẳng hạn:

\[
f(x)=x^2-1,\qquad g(x)=(x-1)(x+1)
\]

là hai cách viết của cùng một đa thức vì khai triển cho cùng hệ số.

Trên trường vô hạn như `ℚ`, `ℝ` hoặc `ℂ`, hai đa thức khác nhau không thể nhận cùng giá trị tại mọi phần tử của trường. Tuy nhiên, trên trường hữu hạn, hai đa thức hình thức khác nhau có thể xác định cùng một hàm trên các phần tử của trường. Ví dụ trên trường `F₂={0,1}`:

\[
x^2\quad\text{và}\quad x
\]

nhận cùng giá trị tại cả 0 và 1, dù chúng là hai đa thức khác nhau. Khi làm đại số đa thức, cần phân biệt đa thức hình thức với hàm được tạo ra khi đánh giá đa thức trên một miền hữu hạn.

## 3. Các phép toán cơ bản

Hai đa thức được cộng hoặc trừ bằng cách cộng hoặc trừ các hệ số của cùng lũy thừa. Ví dụ:

\[
\begin{aligned}
&(2x^3-x^2+4x+1)\\
&\quad +(x^3+3x^2-2x+5)\\
&=3x^3+2x^2+2x+6.
\end{aligned}
\]

Khi nhân, áp dụng tính phân phối và quy tắc `xᶦ·xʲ=xⁱ⁺ʲ`:

\[
\begin{aligned}
(x+2)(x^2-3x+1)
&=x^3-3x^2+x\\
&\quad+2x^2-6x+2\\
&=x^3-x^2-5x+2.
\end{aligned}
\]

Nếu `f,g` khác đa thức không, các bậc thỏa:

\[
\deg(f+g)\le\max(\deg f,\deg g),
\]

\[
\deg(fg)=\deg f+\deg g.
\]

Bất đẳng thức ở phép cộng có thể là nghiêm ngặt vì các hạng tử đầu có thể triệt tiêu. Ví dụ `(x²+1)+(-x²+3)=4`, bậc của tổng nhỏ hơn bậc của từng đa thức.

## 4. Đánh giá đa thức tại một giá trị

Với đa thức `f(x)` và một giá trị `a∈F`, giá trị `f(a)` được tính bằng cách thay mọi `x` bằng `a` rồi thực hiện phép toán trong trường `F`.

Ví dụ:

\[
f(x)=2x^3-x^2+3x-4.
\]

Tại `x=2`:

\[
f(2)=2(8)-4+6-4=14.
\]

Đánh giá đa thức có thể thực hiện bằng cách tính trực tiếp từng lũy thừa, nhưng cách Horner thường giảm số phép nhân:

\[
a_nx^n+\cdots+a_1x+a_0
=(((a_nx+a_{n-1})x+a_{n-2})x+\cdots)x+a_0.
\]

Với ví dụ trên:

\[
f(x)=((2x-1)x+3)x-4.
\]

Đánh giá theo Horner cần số phép toán tuyến tính theo bậc đa thức.

## 5. Thuật toán chia đa thức

Cho hai đa thức `f(x)` và `g(x)` trên một trường `F`, với `g(x)≠0`. Định lý chia đa thức bảo đảm tồn tại duy nhất hai đa thức `q(x)` và `r(x)` sao cho:

\[
\boxed{f(x)=q(x)g(x)+r(x)}
\]

trong đó:

\[
r(x)=0\quad\text{hoặc}\quad\deg r<\deg g.
\]

`q(x)` là thương và `r(x)` là số dư. Điều kiện bậc của số dư bảo đảm phép chia dừng sau hữu hạn bước và biểu diễn là duy nhất.

### Cách chia từng bước

Giả sử bậc của `f` lớn hơn hoặc bằng bậc của `g`:

1. Chia hạng tử đầu của đa thức đang xét cho hạng tử đầu của `g` để tìm một hạng tử của thương.
2. Nhân hạng tử vừa tìm với `g`.
3. Trừ tích đó khỏi đa thức đang xét để triệt tiêu hạng tử bậc cao nhất.
4. Lặp lại cho đến khi đa thức còn lại bằng 0 hoặc có bậc nhỏ hơn `g`.

Do hệ số đầu của `g` phải có nghịch đảo, phép chia được bảo đảm khi hệ số thuộc một trường. Với hệ số trong một vành như `ℤ`, phép chia có thể không tạo ra thương có hệ số nguyên.

## 6. Ví dụ chia đa thức có số dư

Chia:

\[
f(x)=2x^3-3x^2+4x-5
\]

cho:

\[
g(x)=x-2.
\]

**Bước 1:** chia hạng tử đầu `2x³` cho `x`, được `2x²`. Nhân và trừ:

\[
\begin{aligned}
&(2x^3-3x^2+4x-5)\\
&\quad-(2x^2)(x-2)\\
&=x^2+4x-5.
\end{aligned}
\]

**Bước 2:** chia `x²` cho `x`, được `x`. Nhân và trừ:

\[
(x^2+4x-5)-x(x-2)=6x-5.
\]

**Bước 3:** chia `6x` cho `x`, được `6`. Nhân và trừ:

\[
(6x-5)-6(x-2)=7.
\]

Số dư 7 có bậc 0, nhỏ hơn bậc 1 của `x-2`, nên dừng. Ta có:

\[
\boxed{2x^3-3x^2+4x-5=(x-2)(2x^2+x+6)+7.}
\]

Vậy thương là `2x²+x+6` và số dư là 7.

## 7. Chia hết cho một đa thức

Đa thức `g(x)` chia hết `f(x)` nếu tồn tại đa thức `q(x)` sao cho:

\[
f(x)=q(x)g(x).
\]

Điều này tương đương số dư trong phép chia `f` cho `g` bằng đa thức không.

Ví dụ:

\[
x^3-2x^2+4x-8=(x-2)(x^2+4).
\]

Vì số dư bằng 0, `x-2` chia hết đa thức `x³-2x²+4x-8`.

Chú ý: nếu chia đa thức có hệ số nguyên, thương có thể có hệ số hữu tỉ. Ví dụ `x` chia cho `2` có thương `x/2` trong `ℚ[x]`, nhưng không có thương trong `ℤ[x]`. Phát biểu về phép chia luôn cần chỉ rõ trường hoặc vành hệ số đang xét.

## 8. Định lý dư

Nếu chia đa thức `f(x)` cho `x-a`, số dư là một hằng số vì số chia có bậc 1. Định lý dư khẳng định hằng số đó chính là `f(a)`.

**Định lý dư:** Với đa thức `f(x)` trên trường `F` và `a∈F`, khi chia `f(x)` cho `x-a`, ta có:

\[
f(x)=q(x)(x-a)+r,
\]

trong đó `r∈F`. Thay `x=a`:

\[
f(a)=q(a)(a-a)+r=r.
\]

Vì vậy:

\[
\boxed{r=f(a).}
\]

Ví dụ với `f(x)=2x³-3x²+4x-5`, khi chia cho `x-2`, số dư phải là:

\[
f(2)=16-12+8-5=7,
\]

đúng với kết quả phép chia ở phần trước.

Định lý dư cho phép tìm số dư mà không cần thực hiện toàn bộ phép chia đa thức.

## 9. Định lý nhân tử và nghiệm của đa thức

Một phần tử `a∈F` được gọi là nghiệm của đa thức `f` nếu:

\[
f(a)=0.
\]

Định lý nhân tử (*factor theorem*) phát biểu:

\[
\boxed{f(a)=0\quad\Longleftrightarrow\quad(x-a)\text{ chia hết }f(x).}
\]

**Chứng minh:** theo định lý dư, số dư khi chia `f(x)` cho `x-a` là `f(a)`. Số dư bằng 0 khi và chỉ khi phép chia hết, nên điều kiện tương đương đúng.

Ví dụ:

\[
f(x)=x^2-5x+6=(x-2)(x-3).
\]

Do đó `f(2)=0` và `f(3)=0`; hai nghiệm là 2 và 3.

Một ví dụ khác:

\[
g(x)=x^2+1.
\]

Trên trường số thực, `g(x)>0` với mọi `x∈ℝ`, nên không có nghiệm thực. Trên trường số phức, hai nghiệm là `i` và `-i`. Nghiệm luôn được hiểu tương đối với trường đang xét.

## 10. Số nghiệm không vượt quá bậc

Mọi đa thức khác 0 có bậc `n` trên một trường đều có không quá `n` nghiệm phân biệt trong trường đó. Không cần giả định trường có nhiều hơn `n` phần tử.

**Ý tưởng chứng minh bằng quy nạp theo bậc:**

- Bậc 0: đa thức hằng khác 0 không có nghiệm.
- Bước quy nạp: nếu đa thức `f` bậc `n` có nghiệm `a`, theo định lý nhân tử ta viết `f(x)=(x-a)g(x)`, trong đó `g` có bậc `n-1`. Mọi nghiệm của `f` khác `a` đều là nghiệm của `g`. Theo giả thiết quy nạp, `g` có không quá `n-1` nghiệm phân biệt. Cộng thêm `a`, `f` có không quá `n` nghiệm.

Hệ quả quan trọng: nếu hai đa thức bậc không quá `n` trên một trường có nhiều hơn `n` phần tử nhận cùng giá trị tại hơn `n` điểm phân biệt, thì chúng là cùng một đa thức. Xét hiệu của chúng, ta được một đa thức bậc không quá `n` có quá `n` nghiệm; hiệu phải là đa thức không.

Trong trường hữu hạn có `q` phần tử, kết luận vẫn đúng nếu số nghiệm phân biệt vượt quá bậc, nhưng một đa thức bậc lớn có thể triệt tiêu tại mọi phần tử của trường. Ví dụ `x^q-x` bằng 0 trên mọi phần tử của trường hữu hạn có `q` phần tử.

## 11. Bội của nghiệm

Nếu `a` là nghiệm và có thể phân tích:

\[
f(x)=(x-a)^m g(x),\qquad g(a)\ne0,
\]

thì `a` là nghiệm bội `m` (*multiplicity m*). Khi `m=1`, nghiệm được gọi là nghiệm đơn; khi `m≥2`, đó là nghiệm bội.

Ví dụ:

\[
f(x)=(x-1)^2(x+2).
\]

Nghiệm `1` có bội 2, còn nghiệm `-2` có bội 1. Tổng bội của các nghiệm đã tách được không vượt quá bậc của đa thức.

Trong trường có đặc số 0, có thể dùng đạo hàm để kiểm tra nghiệm bội: nếu `f(a)=0` và `f'(a)≠0`, thì `a` là nghiệm đơn. Nếu `f(a)=f'(a)=0`, nghiệm có bội ít nhất 2. Trong trường có đặc số dương, cần cẩn thận vì đạo hàm hình thức có thể bằng 0 với đa thức khác đa thức hằng, chẳng hạn đạo hàm của `x^p` trong đặc số `p` là 0.

## 12. Chia tổng hợp (synthetic division)

Khi chia cho đa thức tuyến tính `x-a`, có thể dùng phép chia tổng hợp để tính thương và số dư nhanh hơn. Với đa thức:

\[
f(x)=a_nx^n+a_{n-1}x^{n-1}+\cdots+a_0,
\]

ta chỉ cần làm việc với dãy hệ số `aₙ,...,a₀` và giá trị `a`.

Ví dụ chia `2x³-3x²+4x-5` cho `x-2`:

```text
2 |  2  -3   4  -5
  |      4   2  12
  ----------------
     2   1   6   7
```

Hàng cuối cho hệ số thương `2,1,6` và số dư `7`. Do đó:

\[
f(x)=(x-2)(2x^2+x+6)+7.
\]

Chia tổng hợp là cách tổ chức phép chia đa thức cho `x-a`; nó không thay thế phép chia tổng quát khi số chia có bậc lớn hơn 1.

## 13. Biểu diễn và chia đa thức trong chương trình

Một cách biểu diễn đa thức là mảng hệ số theo thứ tự tăng dần của lũy thừa:

```text
coeff[i] = hệ số của x^i
```

Ví dụ `3x³ - 2x + 5` được lưu thành `[5, -2, 0, 3]`. Cách này thuận tiện cho việc truy cập hệ số và thực hiện phép cộng, nhân hoặc chia.

### Mã giả phép chia dài

Giả sử hệ số thuộc một trường và mảng đã được loại bỏ các hệ số 0 ở cuối, trừ trường hợp đa thức không được biểu diễn bằng mảng rỗng:

```text
divide(f, g):
    require g is not the zero polynomial
    q = zero polynomial
    r = copy(f)

    while r is not zero and degree(r) >= degree(g):
        k = degree(r) - degree(g)
        c = leadingCoefficient(r) / leadingCoefficient(g)
        q[k] = q[k] + c

        for i from 0 to degree(g):
            r[i + k] = r[i + k] - c * g[i]

        trimTrailingZeroCoefficients(r)

    return (q, r)
```

Ở mỗi vòng lặp, hạng tử đầu của `r` bị triệt tiêu. Bậc của phần dư giảm nghiêm ngặt, nên thuật toán dừng. Kết quả thỏa `f=qg+r` và `r=0` hoặc `deg(r)<deg(g)`.

Nếu `deg(f)=n` và `deg(g)=m≤n`, cách cài đặt trực tiếp này thực hiện tối đa `n-m+1` vòng; mỗi vòng cập nhật tối đa `m+1` hệ số. Độ phức tạp theo số phép toán trường là `O((n-m+1)(m+1))`, thường viết gọn `O(nm)` khi `n,m` dương. Các thuật toán nhân/chia đa thức nhanh hơn có thể cải thiện độ phức tạp với đa thức bậc lớn, nhưng không cần thiết cho ví dụ cơ bản.

### Lưu ý về số học dấu phẩy động

Nếu hệ số được lưu bằng `double`, các phép chia và trừ có thể tạo sai số làm tròn. Một hệ số lý thuyết bằng 0 có thể trở thành một số rất nhỏ khác 0, khiến việc xác định bậc hoặc số dư bằng phép so sánh chính xác `== 0.0` không đáng tin cậy. Với bài toán cần kết quả chính xác, có thể dùng số hữu tỉ hoặc số học chính xác; nếu dùng dấu phẩy động, cần quy định ngưỡng sai số và phân tích ảnh hưởng của nó.

## 14. Ứng dụng trong khoa học máy tính

### Nội suy đa thức

Với `n+1` điểm có tọa độ thuộc một trường và hoành độ đôi một phân biệt, tồn tại duy nhất đa thức hệ số trong trường đó, bậc không quá `n`, đi qua tất cả các điểm. Đây là cơ sở của nội suy Lagrange và Newton, được dùng trong xấp xỉ dữ liệu, tính toán số và mã hóa.

### Hash đa thức và đánh giá modulo

Một chuỗi hệ số có thể được xem như đa thức:

\[
H(x)=c_0+c_1x+\cdots+c_nx^n\pmod p.
\]

Đánh giá tại một cơ sở `b` tạo ra một giá trị băm dạng đa thức. Nếu `p` là số nguyên tố, phép tính được thực hiện trong trường hữu hạn `F_p`. Hiệu của hai chuỗi khác nhau có thể tạo thành một đa thức khác 0; theo định lý số nghiệm, đa thức bậc `n` có không quá `n` nghiệm trong `F_p`. Điều này là cơ sở cho một số phân tích xác suất va chạm khi cơ sở được chọn ngẫu nhiên. Tuy nhiên, cách chọn tham số, cách mã hóa chuỗi và mô hình đối thủ đều ảnh hưởng đến bảo đảm thực tế; hash đa thức đơn giản không tự động là hàm băm mật mã.

### Phát hiện nghiệm và kiểm tra biểu thức

Định lý dư cho phép kiểm tra nhanh một giá trị có phải nghiệm hay không bằng cách tính `f(a)`. Định lý nhân tử cho phép loại bỏ nhân tử `x-a` khi đã xác nhận `f(a)=0`. Các kỹ thuật này được dùng trong hệ thống đại số máy tính, bộ xử lý biểu thức và một số thuật toán tìm nghiệm.

## 15. Những lỗi thường gặp

**Chia khi số chia là đa thức không.** Định lý chia yêu cầu `g(x)≠0`. Không thể lấy nghịch đảo hệ số đầu của đa thức không.

**Quên điều kiện bậc của số dư.** Kết quả phép chia chỉ hoàn tất khi `r=0` hoặc `deg(r)<deg(g)`. Nếu số dư còn bậc lớn hơn hoặc bằng số chia, phép chia chưa xong.

**Dùng phép chia hệ số ngoài trường.** Trên `ℤ[x]`, thương có thể không có hệ số nguyên. Cần xác định hệ số thuộc `ℚ`, `ℝ`, `ℂ` hay một cấu trúc khác.

**Nhầm nghiệm với hệ số tự do bằng 0.** Hệ số tự do `a₀=0` cho biết `f(0)=0`, nên 0 là nghiệm; nhưng đa thức có thể có nghiệm khác ngay cả khi hệ số tự do khác 0.

**Cho rằng mọi đa thức đều có nghiệm thực.** `x²+1` không có nghiệm trong `ℝ`, dù có nghiệm trong `ℂ`.

**Nhầm số nghiệm với bậc khi có nghiệm lặp.** Đa thức bậc `n` có nhiều nhất `n` nghiệm phân biệt; nếu đếm theo bội, tổng bội của các nghiệm cũng không vượt quá `n`.

**Dùng so sánh dấu phẩy động chính xác để xác định số dư bằng 0.** Sai số có thể làm một hệ số rất nhỏ khác 0. Cần chọn biểu diễn số học phù hợp.

## 16. Quy trình giải bài toán về đa thức

1. Xác định trường hệ số và viết đa thức theo thứ tự lũy thừa.
2. Xác định bậc và hệ số đầu; xử lý riêng đa thức không nếu cần.
3. Nếu cần chia, bảo đảm số chia khác 0 và hệ số đầu có nghịch đảo.
4. Thực hiện phép chia dài hoặc chia tổng hợp nếu số chia có dạng `x-a`.
5. Kiểm tra lại đẳng thức `f=qg+r` và điều kiện bậc của số dư.
6. Nếu cần kiểm tra nghiệm `a`, tính `f(a)`; nếu bằng 0, dùng định lý nhân tử.
7. Khi đếm nghiệm, phân biệt trường đang xét và bội của từng nghiệm.
8. Nếu cài đặt, chọn cách biểu diễn hệ số và phân tích sai số/độ phức tạp.

## 17. Tự kiểm tra

1. Xác định bậc và hệ số đầu của `f(x)=4x⁵-3x²+7`.
2. Chia `2x³-3x²+4x-5` cho `x-2`; tìm thương và số dư.
3. Theo định lý dư, số dư khi chia `f(x)=x³-4x+1` cho `x-2` là bao nhiêu?
4. Vì sao `a` là nghiệm của `f` khi và chỉ khi `x-a` chia hết `f(x)`?
5. Đa thức khác 0 bậc 4 có thể có tối đa bao nhiêu nghiệm phân biệt trong một trường?
6. `x²+1` có nghiệm trong `ℝ` không? Còn trong `ℂ`?
7. Vì sao phép chia đa thức được bảo đảm trên `ℚ[x]`, nhưng không phải lúc nào cũng có thương trong `ℤ[x]`?
8. Với `f(x)=(x-1)²(x+2)`, hãy nêu các nghiệm và bội của chúng.

**Gợi ý trả lời:**

1. Bậc 5, hệ số đầu 4.
2. Thương `2x²+x+6`, số dư 7.
3. `f(2)=8-8+1=1`, nên số dư là 1.
4. Theo định lý dư, số dư khi chia cho `x-a` chính là `f(a)`; số dư bằng 0 khi và chỉ khi chia hết.
5. Tối đa 4 nghiệm phân biệt.
6. Không có nghiệm thực; có hai nghiệm phức `i` và `-i`.
7. Vì hệ số đầu của số chia có thể không có nghịch đảo trong `ℤ`; ví dụ chia `x` cho 2 cần hệ số `1/2`.
8. Nghiệm 1 có bội 2; nghiệm -2 có bội 1.

## Kết luận

Đa thức là biểu thức hữu hạn theo lũy thừa nguyên không âm của biến với hệ số thuộc một trường. Phép chia đa thức tạo duy nhất thương và số dư có bậc nhỏ hơn số chia. Khi chia cho `x-a`, số dư bằng `f(a)`, nên `a` là nghiệm khi và chỉ khi `x-a` là nhân tử của `f`. Một đa thức khác 0 bậc `n` có không quá `n` nghiệm phân biệt; bội nghiệm mô tả số lần nhân tử tuyến tính xuất hiện. Các kết quả này là nền tảng cho thuật toán xử lý đa thức, nội suy, tính toán modulo và phân tích biểu thức trong khoa học máy tính.
