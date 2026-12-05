# Dịch chỉ số và nhân với một lũy thừa

Hàm sinh thông thường (*ordinary generating function*, OGF) mã hóa một dãy số thành một chuỗi lũy thừa. Khi nhân hàm sinh với `x`, `x²` hoặc một lũy thừa `x^r`, các hệ số được dịch vị trí: những hệ số ban đầu chuyển sang các bậc cao hơn và các vị trí mới được điền bằng 0. Ngược lại, muốn bỏ đi một số hệ số đầu rồi đưa phần còn lại về chỉ số bắt đầu từ 0, ta trừ phần đầu trước khi chia cho `x^r`.

Các phép biến đổi này đặc biệt hữu ích khi chuyển phương trình truy hồi thành phương trình đại số của hàm sinh. Chúng giúp xử lý chính xác điều kiện đầu, tránh sai lệch một hoặc hai chỉ số và biến các tổng bắt đầu từ `n=r` thành biểu thức dễ thao tác. Trong toán rời rạc, đây là công cụ nền tảng để giải truy hồi và đếm cấu hình.

## 1. Hàm sinh thông thường của một dãy

Với dãy số `a₀,a₁,a₂,...`, hàm sinh thông thường được định nghĩa là:

\[
\boxed{A(x)=\sum_{n=0}^{\infty}a_nx^n
=a_0+a_1x+a_2x^2+a_3x^3+\cdots.}
\]

Hệ số `aₙ` nằm ở bậc `n` của `x`. Vì vậy, có thể khôi phục dãy từ hàm sinh bằng ký hiệu lấy hệ số:

\[
\boxed{a_n=[x^n]A(x).}
\]

Ví dụ, với dãy `1,2,3,4,...`:

\[
A(x)=1+2x+3x^2+4x^3+\cdots.
\]

Trong bài này, ta dùng chỉ số bắt đầu từ 0. Nếu một dãy được cho từ `a₁`, cần đổi chỉ số hoặc viết rõ quy ước trước khi áp dụng công thức.

### Hàm sinh như chuỗi hình thức

Ta có thể xem `A(x)` là chuỗi lũy thừa hình thức: các phép cộng và nhân được thực hiện theo hệ số, chưa cần giả sử chuỗi hội tụ tại một giá trị số cụ thể của `x`. Khi xem hàm sinh như hàm giải tích, cần xét thêm bán kính hội tụ. Các đồng nhất thức dịch chỉ số trong bài đúng ở cả cách nhìn hình thức và, trong miền hội tụ thích hợp, cách nhìn giải tích.

## 2. Nhân hàm sinh với x

Nhân `A(x)` với `x`:

\[
\begin{aligned}
xA(x)
&=x(a_0+a_1x+a_2x^2+a_3x^3+\cdots)\\
&=a_0x+a_1x^2+a_2x^3+a_3x^4+\cdots.
\end{aligned}
\]

Hệ số `a₀` chuyển từ bậc 0 sang bậc 1, `a₁` chuyển từ bậc 1 sang bậc 2, và cứ tiếp tục như vậy. Có thể viết lại:

\[
\boxed{xA(x)=\sum_{n=1}^{\infty}a_{n-1}x^n.}
\]

Nếu định nghĩa dãy mới `b₀,b₁,...` với `b₀=0` và `bₙ=aₙ₋₁` khi `n≥1`, thì `xA(x)` là hàm sinh của dãy mới:

\[
0,a_0,a_1,a_2,a_3,\ldots
\]

Do đó, nhân với `x` dịch toàn bộ dãy hệ số sang phải một vị trí và thêm một số 0 ở đầu.

**Ví dụ:**

\[
A(x)=1+2x+3x^2+4x^3+\cdots
\]

thì:

\[
xA(x)=x+2x^2+3x^3+4x^4+\cdots.
\]

Hệ số tại bậc 0 bằng 0; hệ số tại bậc 1 là 1; hệ số tại bậc 2 là 2.

## 3. Nhân với lũy thừa x^r

Với số nguyên `r≥0`, nhân hàm sinh với `x^r`:

\[
\begin{aligned}
x^rA(x)
&=x^r\sum_{n=0}^{\infty}a_nx^n\\
&=\sum_{n=0}^{\infty}a_nx^{n+r}\\
&=\sum_{m=r}^{\infty}a_{m-r}x^m.
\end{aligned}
\]

Ở bước cuối, ta đổi chỉ số `m=n+r`. Vì vậy:

\[
\boxed{[x^m](x^rA(x))=
\begin{cases}
0,&0\le m<r,\\
a_{m-r},&m\ge r.
\end{cases}}
\]

Nói cách khác, nhân với `x^r` dịch dãy hệ số sang phải `r` vị trí và chèn `r` số 0 ở đầu.

**Ví dụ:** nếu:

\[
A(x)=2+5x+7x^2+\cdots,
\]

thì:

\[
x^3A(x)=2x^3+5x^4+7x^5+\cdots.
\]

Ba hệ số tại bậc 0, 1, 2 đều bằng 0. Hệ số cũ `a₀=2` nằm ở bậc 3.

## 4. Công thức hệ số khi nhân với x^r

Phép nhân với `x^r` có thể được mô tả ngắn gọn bằng toán tử lấy hệ số:

\[
\boxed{[x^n](x^rA(x))=[x^{n-r}]A(x)}
\]

với `n≥r`. Nếu `n<r`, hệ số bằng 0.

Ví dụ, muốn tìm hệ số bậc 8 của `x³A(x)`, ta chỉ cần lấy hệ số bậc 5 của `A(x)`:

\[
[x^8](x^3A(x))=[x^5]A(x)=a_5.
\]

Không cần khai triển toàn bộ chuỗi. Quy tắc này rất hữu ích khi biểu thức hàm sinh dài hoặc chỉ cần một hệ số cụ thể.

## 5. Bỏ các số hạng đầu của hàm sinh

Từ định nghĩa:

\[
A(x)=a_0+a_1x+a_2x^2+\cdots,
\]

nếu muốn giữ lại các số hạng từ bậc `r` trở đi, ta trừ `r` số hạng đầu:

\[
\boxed{
\sum_{n=r}^{\infty}a_nx^n
=A(x)-\sum_{j=0}^{r-1}a_jx^j.
}
\]

Ví dụ, bỏ hai số hạng đầu:

\[
A(x)-a_0-a_1x=a_2x^2+a_3x^3+a_4x^4+\cdots.
\]

Phép trừ này giữ nguyên bậc ban đầu của mỗi hệ số: `a₂` vẫn gắn với `x²`, `a₃` vẫn gắn với `x³`.

Đây là biểu thức thường xuất hiện khi một truy hồi chỉ đúng từ `n=r` trở đi. Ta cần loại các giá trị đầu chưa thuộc miền áp dụng của truy hồi trước khi đổi chỉ số.

## 6. Dịch phần đuôi về chỉ số bắt đầu từ 0

Sau khi trừ các số hạng đầu, ta có:

\[
A(x)-\sum_{j=0}^{r-1}a_jx^j
=\sum_{n=r}^{\infty}a_nx^n.
\]

Đặt `k=n-r`, hay `n=k+r`, ta được:

\[
\begin{aligned}
\sum_{n=r}^{\infty}a_nx^n
&=\sum_{k=0}^{\infty}a_{k+r}x^{k+r}\\
&=x^r\sum_{k=0}^{\infty}a_{k+r}x^k.
\end{aligned}
\]

Chia hai vế cho `x^r` dưới dạng chuỗi đã loại bỏ các bậc thấp:

\[
\boxed{
\sum_{k=0}^{\infty}a_{k+r}x^k
=\frac{A(x)-a_0-a_1x-\cdots-a_{r-1}x^{r-1}}{x^r}.
}
\]

Vế trái là hàm sinh của dãy đã dịch trái `r` vị trí:

\[
a_r,a_{r+1},a_{r+2},\ldots.
\]

### Ví dụ dịch trái hai vị trí

Cho:

\[
A(x)=1+2x+3x^2+4x^3+5x^4+\cdots.
\]

Muốn tạo hàm sinh cho dãy `3,4,5,...`, ta trừ hai số hạng đầu rồi chia cho `x²`:

\[
\begin{aligned}
B(x)&=\frac{A(x)-1-2x}{x^2}\\
&=3+4x+5x^2+6x^3+\cdots.
\end{aligned}
\]

Việc trừ `1+2x` trước khi chia là bắt buộc để không xuất hiện số hạng âm `x^{-2}` hoặc `x^{-1}`.

## 7. Các công thức dịch chỉ số cần nhớ

Với `A(x)=Σₙ₌₀∞ aₙxⁿ` và số nguyên `r≥1`:

| Biểu thức | Khai triển theo chỉ số | Ý nghĩa |
|---|---|---|
| `xA(x)` | `Σₙ₌₁∞ aₙ₋₁xⁿ` | Dịch phải 1 vị trí, thêm 0 đầu |
| `x^rA(x)` | `Σₙ₌ᵣ∞ aₙ₋ᵣxⁿ` | Dịch phải `r` vị trí, thêm `r` số 0 |
| `A(x)-a₀` | `Σₙ₌₁∞ aₙxⁿ` | Bỏ hệ số bậc 0, giữ nguyên bậc |
| `(A(x)-a₀)/x` | `Σₙ₌₀∞ aₙ₊₁xⁿ` | Dịch phần đuôi trái 1 vị trí |
| `A(x)-Σⱼ₌₀ʳ⁻¹aⱼxʲ` | `Σₙ₌ᵣ∞ aₙxⁿ` | Bỏ `r` số hạng đầu |
| `[A(x)-Σⱼ₌₀ʳ⁻¹aⱼxʲ]/x^r` | `Σₙ₌₀∞ aₙ₊ᵣxⁿ` | Dịch phần đuôi trái `r` vị trí |

Đặc biệt:

\[
\boxed{\sum_{n=1}^{\infty}a_nx^n=A(x)-a_0,}
\]

\[
\boxed{\sum_{n=1}^{\infty}a_{n-1}x^n=xA(x),}
\]

\[
\boxed{\sum_{n=0}^{\infty}a_{n+1}x^n
=\frac{A(x)-a_0}{x}.}
\]

Các công thức này là những phép đổi chỉ số xuất hiện thường xuyên nhất khi chuyển truy hồi sang hàm sinh.

## 8. Vì sao không thể chia A(x) cho x một cách tùy ý?

Nếu:

\[
A(x)=a_0+a_1x+a_2x^2+\cdots
\]

thì chia hình thức cho `x` cho:

\[
\frac{A(x)}x=a_0x^{-1}+a_1+a_2x+\cdots.
\]

Nếu `a₀≠0`, biểu thức chứa lũy thừa âm `x^{-1}` và không còn là chuỗi lũy thừa thông thường có bậc bắt đầu từ 0.

Muốn dịch trái một vị trí, phải bỏ số hạng `a₀` trước:

\[
\boxed{\frac{A(x)-a_0}{x}
=a_1+a_2x+a_3x^2+\cdots.}
\]

Tổng quát, muốn dịch trái `r` vị trí, phải trừ toàn bộ đa thức đầu:

\[
a_0+a_1x+\cdots+a_{r-1}x^{r-1}
\]

rồi mới chia cho `x^r`. Đây là cách tránh lỗi điều kiện đầu trong các bài giải truy hồi.

## 9. Dịch chỉ số khi lập hàm sinh cho truy hồi

Xét truy hồi:

\[
a_n=a_{n-1}+a_{n-2},\qquad n\ge2,
\]

với điều kiện đầu `a₀=0`, `a₁=1`. Đặt:

\[
A(x)=\sum_{n=0}^{\infty}a_nx^n.
\]

Ta nhân truy hồi với `x^n` và cộng từ `n=2` đến vô hạn:

\[
\sum_{n=2}^{\infty}a_nx^n
=\sum_{n=2}^{\infty}a_{n-1}x^n
+\sum_{n=2}^{\infty}a_{n-2}x^n.
\]

Xử lý từng vế.

**Vế trái:** bỏ hai số hạng đầu của `A(x)`:

\[
\sum_{n=2}^{\infty}a_nx^n=A(x)-a_0-a_1x=A(x)-x.
\]

**Tổng thứ nhất bên phải:** đặt `k=n-1`, hoặc dùng công thức nhân với `x`:

\[
\begin{aligned}
\sum_{n=2}^{\infty}a_{n-1}x^n
&=x\sum_{k=1}^{\infty}a_kx^k\\
&=x(A(x)-a_0)=xA(x).
\end{aligned}
\]

**Tổng thứ hai bên phải:** đặt `k=n-2`:

\[
\sum_{n=2}^{\infty}a_{n-2}x^n
=x^2\sum_{k=0}^{\infty}a_kx^k=x^2A(x).
\]

Thay vào phương trình:

\[
A(x)-x=xA(x)+x^2A(x).
\]

Chuyển các hạng tử chứa `A(x)` về một phía:

\[
A(x)(1-x-x^2)=x.
\]

Vậy:

\[
\boxed{A(x)=\frac{x}{1-x-x^2}.}
\]

Đây là hàm sinh của dãy Fibonacci theo quy ước `a₀=0`, `a₁=1`. Ví dụ cho thấy việc xử lý hai số hạng đầu và dịch chỉ số đúng là bước quyết định để lập phương trình đại số.

## 10. Ví dụ truy hồi có số hạng không đồng nhất

Xét:

\[
a_n=2a_{n-1}+1,\qquad n\ge1,\qquad a_0=0.
\]

Đặt `A(x)=Σₙ₌₀∞aₙxⁿ`. Nhân truy hồi với `x^n` rồi cộng từ `n=1`:

\[
\sum_{n=1}^{\infty}a_nx^n
=2\sum_{n=1}^{\infty}a_{n-1}x^n
+\sum_{n=1}^{\infty}x^n.
\]

Dùng các công thức dịch chỉ số:

\[
A(x)-a_0=2xA(x)+\frac{x}{1-x}.
\]

Vì `a₀=0`:

\[
A(x)=2xA(x)+\frac{x}{1-x}.
\]

Suy ra:

\[
\begin{aligned}
A(x)(1-2x)&=\frac{x}{1-x},\\
\boxed{A(x)}&=\boxed{\frac{x}{(1-x)(1-2x)}}.
\end{aligned}
\]

Ta có thể kiểm tra bằng phân tích phân thức:

\[
\frac{x}{(1-x)(1-2x)}
=\frac1{1-2x}-\frac1{1-x}.
\]

Vì:

\[
\frac1{1-2x}=\sum_{n=0}^{\infty}2^nx^n,
\qquad
\frac1{1-x}=\sum_{n=0}^{\infty}x^n,
\]

nên:

\[
A(x)=\sum_{n=0}^{\infty}(2^n-1)x^n.
\]

Do đó `aₙ=2ⁿ-1`, thỏa `a₀=0` và `aₙ=2aₙ₋₁+1`.

## 11. Dịch chỉ số với truy hồi bậc cao hơn

Giả sử truy hồi có dạng:

\[
a_n=c_1a_{n-1}+c_2a_{n-2}+\cdots+c_ra_{n-r},
\qquad n\ge r.
\]

Nhân hai vế với `x^n` rồi cộng từ `n=r` đến vô hạn. Vế trái là:

\[
\sum_{n=r}^{\infty}a_nx^n
=A(x)-\sum_{j=0}^{r-1}a_jx^j.
\]

Với một số hạng bên phải có độ trễ `i`:

\[
\begin{aligned}
\sum_{n=r}^{\infty}a_{n-i}x^n
&=x^i\sum_{k=r-i}^{\infty}a_kx^k\\
&=x^i\left(A(x)-\sum_{j=0}^{r-i-1}a_jx^j\right),
\end{aligned}
\]

với `1≤i≤r`. Các số hạng đầu phải được giữ lại đúng theo cận dưới `r-i`.

Nếu truy hồi bắt đầu từ `n=r`, công thức tổng quát này cho:

\[
\boxed{
A(x)-\sum_{j=0}^{r-1}a_jx^j
=\sum_{i=1}^{r}c_ix^i
\left(A(x)-\sum_{j=0}^{r-i-1}a_jx^j\right).
}
\]

Đây là một cách viết thống nhất, nhưng khi tính toán cụ thể nên khai triển từng tổng để tránh nhầm cận. Đặc biệt, với `i=r`, tổng các số hạng đầu ở ngoặc là tổng rỗng bằng 0, nên phần đó là `A(x)`.

## 12. Nhân với x^r khác với thay x bằng x^r

Hai phép biến đổi trông gần giống nhau nhưng có tác dụng khác nhau.

### Nhân với `x^r`

\[
x^rA(x)=\sum_{n=0}^{\infty}a_nx^{n+r}.
\]

Mỗi hệ số được chuyển sang bậc cao hơn `r`; mọi bậc từ 0 đến `r-1` có hệ số 0.

### Thay biến `x` bằng `x^r`

\[
A(x^r)=\sum_{n=0}^{\infty}a_nx^{rn}.
\]

Hệ số `aₙ` được chuyển từ bậc `n` sang bậc `rn`. Chỉ các bậc là bội của `r` có thể có hệ số khác 0.

Ví dụ với:

\[
A(x)=1+2x+3x^2+4x^3+\cdots,
\]

ta có:

\[
x^2A(x)=x^2+2x^3+3x^4+4x^5+\cdots,
\]

nhưng:

\[
A(x^2)=1+2x^2+3x^4+4x^6+\cdots.
\]

Phép thứ nhất dịch toàn bộ dãy sang phải hai vị trí; phép thứ hai chèn các hệ số 0 giữa các vị trí liên tiếp.

## 13. Dịch chỉ số trong dãy hữu hạn

Các quy tắc trên cũng áp dụng cho đa thức, tức hàm sinh của dãy hữu hạn. Ví dụ, dãy `2,0,5` có đa thức:

\[
A(x)=2+5x^2.
\]

Nhân với `x³`:

\[
x^3A(x)=2x^3+5x^5,
\]

tương ứng dãy hệ số:

\[
0,0,0,2,0,5.
\]

Điều này hữu ích khi biểu diễn các trạng thái có độ trễ, thời điểm bắt đầu muộn hoặc một chuỗi sự kiện chỉ xuất hiện từ bước thứ `r`.

## 14. Ý nghĩa tổ hợp của phép nhân với lũy thừa

Nếu `aₙ` đếm số cấu hình có kích thước hoặc trọng số `n`, thì `x^rA(x)` biểu diễn một họ cấu hình mới mà mỗi cấu hình cũ được gắn thêm một phần có trọng số cố định `r`. Trọng số tổng tăng từ `n` lên `n+r`, nên hệ số được chuyển từ bậc `n` sang bậc `n+r`.

Ví dụ, nếu `A(x)` đếm các chuỗi nhị phân theo độ dài và ta bắt buộc thêm một tiền tố cố định dài 3 bit, mỗi chuỗi cũ dài `n` tạo ra một chuỗi mới dài `n+3`. Hàm sinh mới là:

\[
x^3A(x).
\]

Nếu tiền tố có nhiều lựa chọn, cần nhân thêm hệ số đếm số tiền tố; nếu phần thêm có nhiều độ dài khác nhau, cần nhân với hàm sinh của phần thêm thay vì chỉ với một đơn thức.

## 15. Những lỗi thường gặp

**Nhân với `x^r` nhưng dịch hệ số sang trái.** Nhân với lũy thừa làm tăng số mũ, nên hệ số chuyển sang phải `r` vị trí và xuất hiện `r` số 0 đầu.

**Chia `A(x)` cho `x` mà không trừ hệ số đầu.** Nếu `a₀≠0`, phép chia tạo số hạng `a₀x⁻¹`. Muốn dịch phần đuôi trái, phải dùng `(A(x)-a₀)/x`.

**Quên trừ đủ các số hạng đầu.** Dịch trái `r` vị trí cần trừ `a₀+a₁x+...+aᵣ₋₁xᵣ⁻¹`, không chỉ trừ `a₀`.

**Nhầm cận bắt đầu của truy hồi.** Nếu truy hồi chỉ đúng từ `n=r`, phải cộng từ `n=r`; các giá trị ban đầu `a₀,...,aᵣ₋₁` không được thay bằng công thức truy hồi.

**Đổi chỉ số nhưng quên đổi cận.** Khi đặt `k=n-r`, cận `n=r` trở thành `k=0`. Phải đổi cả biểu thức và cận tổng.

**Nhầm `x^rA(x)` với `A(x^r)`.** Nhân với `x^r` dịch mọi hệ số cùng `r` bậc; thay biến bằng `x^r` đưa hệ số vào các bậc là bội của `r`.

**Dùng công thức dịch chỉ số với quy ước chỉ số khác.** Nếu hàm sinh bắt đầu từ `a₁` thay vì `a₀`, các số hạng đầu và cận tổng phải được điều chỉnh.

**Quên điều kiện hội tụ khi thay `x` bằng số cụ thể.** Các phép biến đổi hình thức vẫn hợp lệ ở cấp hệ số; nếu đánh giá chuỗi tại một giá trị số, phải nằm trong miền hội tụ thích hợp.

## 16. Quy trình dịch chỉ số khi giải truy hồi

1. **Viết rõ hàm sinh:** chọn `A(x)=Σₙ₌₀∞aₙxⁿ` và ghi các điều kiện đầu.
2. **Ghi đúng miền truy hồi:** xác định truy hồi bắt đầu tại `n=r` nào.
3. **Nhân với `x^n`:** chuyển từng số hạng của truy hồi thành một tổng lũy thừa.
4. **Xử lý vế trái:** trừ các số hạng đầu `a₀,...,aᵣ₋₁` để biểu diễn tổng từ `n=r` bằng `A(x)`.
5. **Xử lý từng số hạng trễ:** với `aₙ₋ᵢ`, đặt `k=n-i`, đưa ra thừa số `x^i` và kiểm tra cận mới.
6. **Giữ các điều kiện đầu:** không loại bỏ những số hạng cần thiết ở phần đuôi của mỗi tổng.
7. **Giải phương trình theo `A(x)`:** chuyển các hạng tử chứa `A(x)` về cùng một phía.
8. **Kiểm tra:** khai triển vài hệ số đầu và đối chiếu với điều kiện đầu và truy hồi ban đầu.

Một bảng phụ ghi `n`, `k=n-i`, cận dưới mới và thừa số `x^i` cho từng tổng thường giúp tránh sai sót ở truy hồi bậc cao.

## 17. Tự kiểm tra

1. Nếu `A(x)=1+2x+3x²+...`, hãy viết `xA(x)`.
2. Với cùng `A(x)`, hãy viết `x³A(x)` và nêu ba hệ số đầu.
3. Nếu `A(x)=a₀+a₁x+a₂x²+...`, biểu thức nào là hàm sinh của dãy `a₁,a₂,a₃,...`?
4. Viết hàm sinh của dãy `a₂,a₃,a₄,...` theo `A(x)`.
5. Vì sao không thể dùng `A(x)/x` để dịch trái nếu `a₀≠0`?
6. Phân biệt `x²A(x)` và `A(x²)`.
7. Cho `aₙ=aₙ₋₁+1` với `n≥1`, `a₀=0`. Hãy lập phương trình hàm sinh.
8. Với truy hồi Fibonacci `aₙ=aₙ₋₁+aₙ₋₂` từ `n=2`, vì sao vế trái là `A(x)-a₀-a₁x`?
9. Tìm hàm sinh của dãy `aₙ=2aₙ₋₁+1`, `a₀=0`, `n≥1`.
10. Nếu cần lấy hệ số bậc 9 của `x⁴A(x)`, cần lấy hệ số bậc nào của `A(x)`?

**Gợi ý trả lời:**

1. `x+2x²+3x³+...`.
2. `x³+2x⁴+3x⁵+...`; ba hệ số bậc 0, 1, 2 đều bằng 0.
3. `(A(x)-a₀)/x`.
4. `(A(x)-a₀-a₁x)/x²`.
5. Vì xuất hiện số hạng `a₀x⁻¹`, không còn là chuỗi lũy thừa bắt đầu từ bậc 0.
6. `x²A(x)` dịch mọi hệ số sang phải hai vị trí; `A(x²)` đưa hệ số bậc `n` sang bậc `2n`.
7. `A(x)=xA(x)+x/(1-x)`, nên `A(x)=x/(1-x)^2`.
8. Vì truy hồi chỉ đúng từ `n=2`; tổng từ `n=2` bỏ hai số hạng đầu của hàm sinh.
9. `A(x)=x/[(1-x)(1-2x)]`.
10. Bậc `9-4=5` của `A(x)`.

## Kết luận

Với hàm sinh `A(x)=Σₙ₌₀∞aₙxⁿ`, nhân với `x^r` dịch hệ số sang phải `r` vị trí và thêm `r` số 0 ở đầu: `x^rA(x)=Σₙ₌ᵣ∞aₙ₋ᵣxⁿ`. Muốn dịch phần đuôi `aᵣ,aᵣ₊₁,...` về chỉ số bắt đầu từ 0, phải trừ `r` số hạng đầu rồi chia cho `x^r`. Các công thức này cho phép đổi chỉ số chính xác trong tổng truy hồi, giữ đúng điều kiện đầu và lập phương trình đại số cho hàm sinh. Cần phân biệt nhân với `x^r` với thay biến bằng `x^r`, đồng thời luôn kiểm tra cận tổng sau mỗi lần đổi chỉ số.
