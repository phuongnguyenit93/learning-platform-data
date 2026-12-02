# Tổng điều hòa và cách xây dựng cận

Tổng các nghịch đảo

$$
1+\frac12+\frac13+\cdots+\frac1n
$$

xuất hiện trong nhiều phép đếm và phân tích thuật toán. Các số hạng nhỏ dần, nhưng tổng vẫn tăng không bị chặn. Tốc độ tăng của nó là cỡ logarit, không phải tuyến tính và cũng không phải một hằng số.

Bài học tập trung vào cách chứng minh điều đó bằng cận: nhóm các số hạng, so sánh với tích phân và xử lý những tổng có lấy phần nguyên hoặc chỉ chạy trên một đoạn chỉ số.

## 1. Định nghĩa và các tính chất đầu tiên

Với số nguyên $n\ge1$, **số điều hòa thứ $n$** là

$$
H_n=\sum_{k=1}^{n}\frac1k.
$$

Ta quy ước thêm $H_0=0$ cho tổng rỗng. Không có số hạng $1/0$ trong định nghĩa.

Một vài giá trị:

| $n$ | $H_n$ |
|---|---|
| $1$ | $1$ |
| $2$ | $3/2=1.5$ |
| $3$ | $11/6\approx1.8333$ |
| $4$ | $25/12\approx2.0833$ |
| $8$ | $761/280\approx2.7179$ |

Ta có truy hồi

$$
H_{n+1}=H_n+\frac1{n+1}.
$$

Vì số hạng thêm vào luôn dương, $(H_n)$ tăng nghiêm ngặt. Tuy nhiên, tăng nghiêm ngặt chưa đủ để kết luận tổng không bị chặn; cần một lập luận về cận dưới.

Cũng không thể kết luận tổng hội tụ chỉ vì $1/n\to0$. Điều kiện số hạng tiến về $0$ là cần cho một chuỗi hội tụ, nhưng riêng nó chưa đủ.

## 2. Cận thô: đúng nhưng chưa cho thấy tốc độ tăng

Với $1\le k\le n$:

$$
\frac1n\le\frac1k\le1.
$$

Cộng $n$ bất đẳng thức:

$$
1\le H_n\le n.
$$

Cận này đúng nhưng quá rộng để xác định tốc độ tăng. Nó phù hợp để kiểm tra một kết quả rất bất thường, nhưng chưa cho biết $H_n$ tăng cỡ $\log n$.

Một mục tiêu khi xây dựng cận là giữ đủ thông tin về việc các số hạng giảm dần. Nếu thay mọi số hạng bằng $1$, ta đã bỏ mất gần như toàn bộ cấu trúc của tổng.

## 3. Nhóm theo các lũy thừa của $2$

Phương pháp này chỉ dùng so sánh các tổng hữu hạn.

Xét $n=2^m$ với $m\ge0$. Tách tổng thành các khối:

$$
H_{2^m}
=1+\sum_{j=1}^{m}
\sum_{k=2^{j-1}+1}^{2^j}\frac1k.
$$

Khối thứ $j$ có đúng $2^{j-1}$ số hạng.

### 3.1. Cận dưới của mỗi khối

Trong khối,

$$
k\le2^j\quad\Longrightarrow\quad\frac1k\ge\frac1{2^j}.
$$

Vì có $2^{j-1}$ số hạng:

$$
\sum_{k=2^{j-1}+1}^{2^j}\frac1k
\ge2^{j-1}\cdot\frac1{2^j}=\frac12.
$$

Do đó

$$
\boxed{H_{2^m}\ge1+\frac m2.}
$$

Ví dụ:

$$
H_8
=1+\frac12+\left(\frac13+\frac14\right)
+\left(\frac15+\frac16+\frac17+\frac18\right).
$$

Sau số $1$ ban đầu, mỗi khối đóng góp ít nhất $1/2$.

Khi $m$ tăng, $1+m/2$ tăng không bị chặn. Vậy tổng điều hòa phân kỳ, dù các số hạng tiến về $0$.

### 3.2. Cận trên của mỗi khối

Trong cùng khối, $k>2^{j-1}$ nên

$$
\frac1k\le\frac1{2^{j-1}}.
$$

Vì có $2^{j-1}$ số hạng, tổng khối không vượt quá $1$. Suy ra

$$
\boxed{H_{2^m}\le1+m.}
$$

Kết hợp:

$$
1+\frac m2\le H_{2^m}\le1+m.
$$

Vì $m=\log_2 n$ trên các giá trị $n=2^m$, ta đã thấy nguồn gốc của tốc độ logarit: mỗi lần nhân đôi phạm vi chỉ số, chỉ thêm một khối có đóng góp bị chặn bởi các hằng số.

## 4. Mở rộng cận theo khối cho mọi $n$

Với $n\ge1$, đặt

$$
m=\lfloor\log_2 n\rfloor.
$$

Khi đó

$$
2^m\le n<2^{m+1}.
$$

Do $H_n$ tăng:

$$
H_n\ge H_{2^m}\ge1+\frac12\lfloor\log_2 n\rfloor.
$$

Để có cận trên, lấy $r=\lceil\log_2 n\rceil$, nên $n\le2^r$. Khi ấy

$$
H_n\le H_{2^r}\le1+\lceil\log_2 n\rceil.
$$

Vậy

$$
\boxed{
1+\frac12\lfloor\log_2 n\rfloor
\le H_n
\le1+\lceil\log_2 n\rceil.
}
$$

Các cận này chưa sát về hằng số, nhưng đủ cho nhiều bài toán phân tích tăng trưởng và không cần dùng tích phân.

Điều cần kiểm tra khi nhóm khối là số lượng số hạng và hai đầu mút. Chẳng hạn, đoạn từ $2^{j-1}+1$ đến $2^j$ có $2^{j-1}$ phần tử, không phải $2^{j-1}+1$.

## 5. Cận tích phân: so sánh bằng tính giảm

Nếu sử dụng tích phân, hàm

$$
f(x)=\frac1x
$$

trên $x>0$ cho một cách ngắn gọn để xây dựng cận.

Vì hàm giảm, trên đoạn $[k,k+1]$:

$$
\frac1{k+1}\le\frac1x\le\frac1k.
$$

Tích phân trên đoạn có độ dài $1$ cho

$$
\frac1{k+1}
\le\int_k^{k+1}\frac{dx}{x}
\le\frac1k.
$$

Đây là bất đẳng thức nền tảng. Dấu so sánh đến từ giá trị lớn nhất ở đầu trái và nhỏ nhất ở đầu phải.

### 5.1. Cận dưới cho $H_n$

Với mỗi $k=1,\ldots,n$:

$$
\int_k^{k+1}\frac{dx}{x}\le\frac1k.
$$

Cộng lại:

$$
\int_1^{n+1}\frac{dx}{x}\le H_n.
$$

Do đó

$$
\boxed{\ln(n+1)\le H_n.}
$$

### 5.2. Cận trên cho $H_n$

Với $k\ge2$, trên $[k-1,k]$ ta có $1/x\ge1/k$, nên

$$
\frac1k\le\int_{k-1}^{k}\frac{dx}{x}.
$$

Tách số hạng đầu rồi cộng:

$$
H_n=1+\sum_{k=2}^{n}\frac1k
\le1+\int_1^n\frac{dx}{x}.
$$

Suy ra

$$
\boxed{H_n\le1+\ln n.}
$$

Cả hai cận cùng đúng với $n=1$, trong đó cận trên đạt đẳng thức.

### Kết quả cần nhớ

$$
\boxed{\ln(n+1)\le H_n\le1+\ln n\qquad(n\ge1).}
$$

Ký hiệu $\ln$ là logarit tự nhiên. Không thay nó bằng logarit cơ số khác trong một bất đẳng thức có hằng số cụ thể mà không đổi hệ số tương ứng.

## 6. Từ cận cụ thể đến kết luận tiệm cận

Với $n\ge3$, $\ln n\ge1$, nên

$$
\ln n\le H_n\le1+\ln n\le2\ln n.
$$

Vậy

$$
\boxed{H_n=\Theta(\log n).}
$$

Trong ký hiệu tiệm cận, cơ số logarit bất kỳ cố định lớn hơn $1$ đều cho cùng lớp tăng trưởng, vì đổi cơ số chỉ nhân với một hằng số.

Từ cận tích phân còn có:

$$
0<H_n-\ln n\le1,
$$

nên

$$
H_n=\ln n+O(1).
$$

Chia cho $\ln n$ khi $n\to\infty$:

$$
\frac{H_n}{\ln n}\to1.
$$

Ta viết kết quả mạnh hơn này là

$$
H_n\sim\ln n.
$$

Ba phát biểu có mức thông tin khác nhau:

- $H_n=O(\log n)$ chỉ cho cận trên theo bậc tăng trưởng.
- $H_n=\Theta(\log n)$ cho cả cận trên và dưới cùng bậc.
- $H_n\sim\ln n$ cho tỉ số tiến đến $1$.

Không phát biểu nào trong số đó nói $H_n$ bằng đúng $\ln n$ tại từng $n$.

## 7. Cận cho tổng trên một đoạn chỉ số

Trong thuật toán, tổng có thể không bắt đầu từ $1$. Cho $1\le m\le n$, đặt

$$
S_{m,n}=\sum_{k=m}^{n}\frac1k.
$$

Cùng cách so sánh cho cận dưới:

$$
\int_m^{n+1}\frac{dx}{x}\le S_{m,n},
$$

nên

$$
S_{m,n}\ge\ln\frac{n+1}{m}.
$$

Để có cận trên hợp lệ cả khi $m=1$, tách số hạng $1/m$:

$$
S_{m,n}
\le\frac1m+\int_m^n\frac{dx}{x}
=\frac1m+\ln\frac nm.
$$

Do đó

$$
\boxed{
\ln\frac{n+1}{m}
\le\sum_{k=m}^{n}\frac1k
\le\frac1m+\ln\frac nm.
}
$$

Với $1\le m<n$, một cách viết thường gặp là

$$
\boxed{
\ln\frac{n+1}{m+1}
\le H_n-H_m
\le\ln\frac nm.
}
$$

Công thức sau xét các số hạng từ $m+1$ đến $n$. Việc đổi điểm bắt đầu làm thay đổi các cận tích phân.

### Ví dụ: nửa sau của tổng chỉ có độ lớn hằng số

Xét

$$
H_{2m}-H_m=\sum_{k=m+1}^{2m}\frac1k.
$$

Có $m$ số hạng, mỗi số hạng nằm giữa $1/(2m)$ và $1/(m+1)$. Vậy

$$
\frac12\le H_{2m}-H_m\le\frac{m}{m+1}<1.
$$

Do đó tổng trên nửa sau có bậc $\Theta(1)$, không phải $\Theta(\log m)$.

Cận tích phân còn cho

$$
\ln\frac{2m+1}{m+1}
\le H_{2m}-H_m
\le\ln2,
$$

nên hiệu này tiến đến $\ln2$ khi $m\to\infty$.

## 8. Dịch chỉ số và thay đổi hệ số

Một vài phép biến đổi giúp nhận diện tổng điều hòa trong biểu thức khác.

### 8.1. Mẫu số chẵn

$$
\sum_{k=1}^{n}\frac1{2k}=\frac12H_n.
$$

Tổng vẫn có bậc $\Theta(\log n)$, với hệ số khác.

### 8.2. Mẫu số lẻ

Tách số hạng chẵn và lẻ của $H_{2n}$:

$$
H_{2n}
=\sum_{k=1}^{n}\frac1{2k-1}
+\sum_{k=1}^{n}\frac1{2k}.
$$

Vậy

$$
\sum_{k=1}^{n}\frac1{2k-1}
=H_{2n}-\frac12H_n.
$$

### 8.3. Dịch mẫu số

Với số nguyên cố định $a\ge0$:

$$
\sum_{k=1}^{n}\frac1{k+a}=H_{n+a}-H_a.
$$

Nếu $a$ cố định và $n$ tăng, tổng có bậc logarit. Nhưng nếu $a$ cũng phụ thuộc vào $n$, cần phân tích lại. Ví dụ, $a=n$ cho

$$
H_{2n}-H_n=\Theta(1).
$$

Không nên bỏ qua việc tham số nào cố định và tham số nào tăng.

## 9. Ứng dụng vào vòng lặp có bước nhảy thay đổi

Xét mã giả với mỗi thao tác bên trong có chi phí hằng số:

```text
for step from 1 to n:
    for j = step; j <= n; j = j + step:
        doOneUnitOfWork()
```

Với một `step = k`, vòng trong ghé các giá trị

$$
k,2k,3k,\ldots,\left\lfloor\frac nk\right\rfloor k.
$$

Số lần chạy chính xác là

$$
\left\lfloor\frac nk\right\rfloor.
$$

Do đó tổng số thao tác là

$$
T(n)=\sum_{k=1}^{n}\left\lfloor\frac nk\right\rfloor.
$$

Đây chưa bằng đúng $nH_n$, vì có phép lấy phần nguyên.

### 9.1. Cận trên

Vì $\lfloor x\rfloor\le x$:

$$
T(n)\le\sum_{k=1}^{n}\frac nk=nH_n.
$$

### 9.2. Cận dưới cùng bậc

Với $x\ge1$, ta có

$$
\lfloor x\rfloor\ge\frac x2.
$$

Nếu $1\le x<2$, vế trái bằng $1$. Nếu $x\ge2$, dùng $\lfloor x\rfloor\ge x-1\ge x/2$.

Vì $n/k\ge1$ trên miền tổng:

$$
T(n)\ge\frac n2\sum_{k=1}^{n}\frac1k=\frac n2H_n.
$$

Kết hợp:

$$
\frac n2H_n\le T(n)\le nH_n.
$$

Vậy

$$
\boxed{T(n)=\Theta(n\log n).}
$$

### 9.3. Cận sai số do lấy phần nguyên

Từ $x-1<\lfloor x\rfloor\le x$:

$$
nH_n-n<T(n)\le nH_n.
$$

Do đó $T(n)=nH_n+O(n)$. Phép thay tổng lấy phần nguyên bằng $nH_n$ có thể dùng trong phân tích tiệm cận nếu ghi rõ sai số; không nên viết thành đẳng thức chính xác.

## 10. Cách chọn cận theo mục tiêu

Không phải bài toán nào cũng cần một xấp xỉ sát. Hãy xác định kết luận mong muốn trước khi chọn công cụ.

| Mục tiêu | Công cụ phù hợp |
|---|---|
| Chứng minh tổng không bị chặn | Nhóm các khối có đóng góp ít nhất $1/2$ |
| Chứng minh bậc tăng trưởng logarit | Cận theo khối hoặc cận tích phân hai phía |
| Ước lượng $H_n$ với sai số cộng bị chặn | $\ln(n+1)\le H_n\le1+\ln n$ |
| Phân tích một tổng từ $m$ đến $n$ | Tích phân trên đúng đoạn chỉ số hoặc hiệu hai số điều hòa |
| Xử lý vòng lặp có lấy phần nguyên | Chặn phần nguyên trước, rồi dùng cận của $H_n$ |
| Cần xấp xỉ chính xác hơn hằng số cộng | Phân tích phần sai khác $H_n-\ln n$ |

Một cận trên tốt không thay thế cho cận dưới nếu cần kết luận $\Theta$. Ngược lại, nếu chỉ cần chứng minh không vượt quá một ngân sách, cận trên có thể là thông tin chính.

## 11. Mở rộng: phần sai khác với logarit

Đặt

$$
\gamma_n=H_n-\ln n\qquad(n\ge1).
$$

Ta đã biết $0<\gamma_n\le1$. Hơn nữa:

$$
\gamma_{n+1}-\gamma_n
=\frac1{n+1}-\ln\left(1+\frac1n\right).
$$

Do $1/x$ giảm:

$$
\ln\left(1+\frac1n\right)
=\int_n^{n+1}\frac{dx}{x}
>\frac1{n+1}.
$$

Vậy $(\gamma_n)$ giảm nghiêm ngặt và bị chặn dưới. Nó hội tụ đến một hằng số, gọi là hằng số Euler–Mascheroni:

$$
\gamma=\lim_{n\to\infty}(H_n-\ln n)\approx0.5772.
$$

Do đó:

$$
H_n=\ln n+\gamma+\varepsilon_n,
$$

với $\varepsilon_n\to0$.

Một cận đơn giản cho phần dư là

$$
0<\varepsilon_n<\frac1n.
$$

Có thể thấy điều này từ:

$$
0<\gamma_k-\gamma_{k+1}
=\ln\left(1+\frac1k\right)-\frac1{k+1}
<\frac1k-\frac1{k+1},
$$

rồi cộng từ $k=n$ trở đi; vế phải là một tổng rút gọn có giá trị $1/n$.

Phần mở rộng này hữu ích khi cần xấp xỉ sát. Để chứng minh $H_n=\Theta(\log n)$, các cận sơ cấp trước đó đã đủ.

## 12. Vì sao số mũ $1$ là một trường hợp đặc biệt?

Xét họ tổng

$$
H_n^{(p)}=\sum_{k=1}^{n}\frac1{k^p},\qquad p\ge0.
$$

Với $p>0$, hàm $x^{-p}$ giảm, nên có thể áp dụng cùng cách so sánh tích phân. Khi $p\ne1$:

$$
\int x^{-p}\,dx=\frac{x^{1-p}}{1-p}+C.
$$

Khi $p=1$, nguyên hàm là $\ln x$. Vì vậy xuất hiện ba kiểu tăng trưởng:

| Miền của $p$ | Bậc tăng trưởng của tổng |
|---|---|
| $0\le p<1$ | $\Theta(n^{1-p})$ |
| $p=1$ | $\Theta(\log n)$ |
| $p>1$ | $\Theta(1)$, các tổng riêng bị chặn |

Ví dụ, $\sum1/\sqrt{k}$ tăng cỡ $\sqrt n$, còn $\sum1/k^2$ bị chặn. Không thể suy ra mọi tổng có số hạng tiến về $0$ đều tăng logarit; hình dạng cụ thể của số hạng quyết định cận.

Đây cũng là một bài học phương pháp: nhận diện một tổng gần giống điều hòa là bước đầu, nhưng cần kiểm tra số mũ và phạm vi chỉ số trước khi áp dụng kết quả.

## 13. Những lỗi thường gặp khi xây dựng cận

| Lỗi | Cách sửa |
|---|---|
| $1/k\to0$ nên tổng điều hòa hội tụ | Kiểm tra tổng tích lũy; nhóm khối cho cận dưới không bị chặn. |
| Viết $H_n=\ln n$ | Dùng cận, $\Theta$, $O(1)$ hoặc $\sim$ theo đúng ý nghĩa. |
| Đảo chiều cận tích phân của hàm giảm | Trên $[k,k+1]$, giá trị đầu trái $1/k$ là cận trên. |
| Tích phân qua $0$ khi tổng bắt đầu từ $1$ | Tách số hạng đầu hoặc chọn đúng đoạn tích phân dương. |
| Đếm sai số hạng trong một khối | Đoạn $a$ đến $b$ có $b-a+1$ chỉ số nguyên. |
| Có cận trên logarit rồi kết luận $\Theta(\log n)$ | Cần thêm cận dưới cùng bậc. |
| Thay $\lfloor n/k\rfloor$ bằng $n/k$ như đẳng thức | Ghi rõ bất đẳng thức hoặc sai số cộng. |
| Mọi đoạn của tổng điều hòa đều có bậc logarit | Đoạn từ $n+1$ đến $2n$ chỉ có bậc hằng số. |
| Đổi cơ số logarit nhưng giữ nguyên hằng số trong cận chính xác | Dùng công thức đổi cơ số. |
| Áp dụng công thức $\ln n$ tại $n=0$ | Xử lý tổng rỗng $H_0=0$ riêng. |

## 14. Bài tập tự kiểm tra

### Bài 1: Chứng minh phân kỳ không dùng tích phân

Giải thích vì sao $H_{2^m}\ge1+m/2$.

**Lời giải:** Chia phần sau số hạng đầu thành các khối từ $2^{j-1}+1$ đến $2^j$. Mỗi khối có $2^{j-1}$ số hạng, mỗi số hạng ít nhất $1/2^j$, nên đóng góp ít nhất $1/2$. Có $m$ khối.

### Bài 2: Dùng cận tích phân

Cho một cận dưới và một cận trên cho $H_{100}$ chỉ dùng logarit.

**Lời giải:**

$$
\ln101\le H_{100}\le1+\ln100.
$$

Đây là cận, không phải một công thức bằng đúng.

### Bài 3: Tổng trên nửa sau

Xác định bậc tăng trưởng của

$$
S_n=\sum_{k=n+1}^{2n}\frac1k.
$$

**Lời giải:** Có $n$ số hạng và mỗi số hạng nằm giữa $1/(2n)$ và $1/(n+1)$. Vì thế $1/2\le S_n<1$, nên $S_n=\Theta(1)$.

### Bài 4: Hệ số bên ngoài

Tìm bậc tăng trưởng của

$$
A_n=\sum_{k=1}^{n}\frac{3n}{k}.
$$

**Lời giải:** $A_n=3nH_n=\Theta(n\log n)$.

### Bài 5: Tổng lấy phần nguyên

Vì sao

$$
\sum_{k=1}^{n}\left\lfloor\frac nk\right\rfloor
\le nH_n
$$

và tại sao riêng bất đẳng thức này chưa đủ chứng minh $\Theta(n\log n)$?

**Lời giải:** Mỗi phần nguyên không vượt giá trị ban đầu. Cận đó chỉ chứng minh $O(n\log n)$. Muốn kết luận $\Theta$, cần cận dưới, chẳng hạn $\lfloor n/k\rfloor\ge n/(2k)$ trên miền $1\le k\le n$.

### Bài 6: Dịch chỉ số

Viết

$$
\sum_{k=1}^{n}\frac1{k+4}
$$

bằng các số điều hòa và nêu bậc tăng trưởng.

**Lời giải:** Tổng bằng $H_{n+4}-H_4$. Vì $4$ cố định, nó có bậc $\Theta(\log n)$.

### Bài 7: Chọn đúng chiều so sánh

Điền quan hệ đúng giữa $1/(k+1)$, $\int_k^{k+1}dx/x$ và $1/k$ với $k\ge1$.

**Lời giải:**

$$
\frac1{k+1}\le\int_k^{k+1}\frac{dx}{x}\le\frac1k.
$$

Hàm giảm nên hình chữ nhật theo giá trị đầu phải nằm dưới đồ thị, còn theo giá trị đầu trái nằm trên đồ thị.

## 15. Cách xây dựng cận trong một bài toán mới

Trước hết viết đúng tổng, miền chỉ số và các tham số đang tăng. Kiểm tra tính dương, tính đơn điệu rồi chọn cách nhóm số hạng hoặc so sánh với tích phân. Khi cần kết luận cùng bậc, xây dựng cả hai phía và giữ nguyên chiều bất đẳng thức ở từng bước.

Với tổng điều hòa, các cận $\ln(n+1)\le H_n\le1+\ln n$ là một công cụ nền tảng. Giá trị lớn hơn của bài học nằm ở phương pháp: giữ cấu trúc giảm của số hạng, đếm đúng số phần tử mỗi khối và kiểm soát sai số khi chuyển từ phép đếm rời rạc sang một biểu thức dễ phân tích hơn.