# Tổng điều hòa và cách xây dựng cận

Trong phân tích thuật toán, nhiều vòng lặp không thực hiện cùng một số thao tác ở mỗi lượt. Có lượt chỉ làm một thao tác, lượt khác làm khoảng \(n/2\), \(n/3\), hoặc \(n/k\) thao tác. Khi cộng chi phí của các lượt, ta thường gặp tổng:

\[
H_n=1+\frac12+\frac13+\cdots+\frac1n
=\sum_{k=1}^{n}\frac1k
\]

Đây là **số điều hòa thứ \(n\)**. Tổng điều hòa tăng chậm hơn mọi hàm lũy thừa dương, nhưng vẫn tăng không giới hạn. Cận quan trọng nhất là:

\[
\boxed{\ln(n+1)\le H_n\le 1+\ln n}
\qquad(n\ge1)
\]

Vì vậy:

\[
H_n=\Theta(\log n)
\]

Bài học này giải thích cách xây dựng cận cho tổng điều hòa bằng so sánh tích phân, cách chứng minh tổng điều hòa phân kỳ, cách làm chặt cận bằng hằng số Euler, và cách dùng kết quả để phân tích thuật toán. Đây là một công cụ toán học nền tảng của module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, giúp chuyển một tổng nhiều hạng tử thành cận tăng trưởng có thể so sánh.

## 1. Ký hiệu tổng và số điều hòa

Với dãy số \(a_1,a_2,\ldots,a_n\), ký hiệu:

\[
\sum_{k=1}^{n}a_k
\]

có nghĩa là:

\[
a_1+a_2+\cdots+a_n
\]

Chỉ số \(k\) là biến chạy, 1 là cận dưới và \(n\) là cận trên. Ví dụ:

\[
\sum_{k=1}^{4}\frac1k
=1+\frac12+\frac13+\frac14
=\frac{25}{12}
\]

Số điều hòa thứ \(n\) được định nghĩa:

\[
H_n=\sum_{k=1}^{n}\frac1k,\qquad n\ge1
\]

Đôi khi đặt thêm \(H_0=0\) để thuận tiện khi viết công thức truy hồi. Theo định nghĩa:

\[
H_n=H_{n-1}+\frac1n
\]

với \(H_0=0\).

Một vài giá trị đầu:

| \(n\) | \(H_n\) |
|---:|---:|
| 1 | \(1\) |
| 2 | \(3/2=1.5\) |
| 3 | \(11/6\approx1.8333\) |
| 4 | \(25/12\approx2.0833\) |
| 5 | \(137/60\approx2.2833\) |
| 10 | \(\approx2.9290\) |

Các số hạng \(1/k\) giảm dần khi \(k\) tăng, nhưng tổng vẫn tăng vì mỗi số hạng đều dương. Điều cần xác định là tổng tăng nhanh đến mức nào.

## 2. So sánh tổng với diện tích dưới đồ thị

Công cụ chính để chặn \(H_n\) là hàm:

\[
f(x)=\frac1x,\qquad x\ge1
\]

Hàm này dương và giảm. Tính giảm cho phép so sánh mỗi số hạng \(1/k\) với diện tích hình chữ nhật hoặc tích phân trên một khoảng đơn vị.

Trên khoảng \([k,k+1]\), ta có \(1/x\le1/k\). Do đó:

\[
\int_k^{k+1}\frac{1}{x}\,dx\le\frac1k
\]

Cộng từ \(k=1\) đến \(n\):

\[
\int_1^{n+1}\frac1x\,dx
\le\sum_{k=1}^{n}\frac1k
\]

Suy ra:

\[
\boxed{\ln(n+1)\le H_n}
\]

Đây là cận dưới của tổng điều hòa.

Để có cận trên, xét khoảng \([k-1,k]\) với \(k\ge2\). Trên khoảng này \(1/x\ge1/k\), nên:

\[
\frac1k\le\int_{k-1}^{k}\frac1x\,dx
\]

Cộng từ \(k=2\) đến \(n\):

\[
\sum_{k=2}^{n}\frac1k
\le\int_1^n\frac1x\,dx
\]

Thêm số hạng đầu tiên bằng 1:

\[
H_n
=1+\sum_{k=2}^{n}\frac1k
\le1+\int_1^n\frac1x\,dx
\]

Suy ra:

\[
\boxed{H_n\le1+\ln n}
\]

Kết hợp hai phía, với mọi \(n\ge1\):

\[
\boxed{\ln(n+1)\le H_n\le1+\ln n}
\]

Ở đây \(\ln\) là logarit tự nhiên, tức logarit cơ số \(e\).

### 2.1. Vì sao so sánh tích phân có hiệu lực?

Mỗi số hạng \(1/k\) có thể xem là chiều cao của một hình chữ nhật rộng 1. Vì \(1/x\) giảm dần:

- Hình chữ nhật trên khoảng \([k,k+1]\) có chiều cao \(1/k\), nên nằm phía trên đồ thị.
- Hình chữ nhật trên khoảng \([k-1,k]\) có chiều cao \(1/k\), nên nằm phía dưới đồ thị.

Cộng diện tích các hình chữ nhật tạo ra hai bất đẳng thức. Phương pháp này không cần tính chính xác từng số hạng; chỉ cần biết hàm liên tục tương ứng dương và đơn điệu.

### 2.2. Trường hợp \(n=1\)

Khi \(n=1\), tổng chỉ có \(H_1=1\). Hai cận trở thành:

\[
\ln2\le1\le1+\ln1
\]

và đều đúng. Cận trên cũng đúng vì \(\ln1=0\).

## 3. Kết luận tốc độ tăng trưởng

Từ bất đẳng thức tích phân:

\[
\ln(n+1)\le H_n\le1+\ln n
\]

Ta có thể kết luận \(H_n=\Theta(\log n)\).

Để thấy điều này, với \(n\ge2\):

\[
\ln(n+1)\ge\ln n
\]

nên:

\[
\ln n\le H_n\le1+\ln n
\]

Vì \(\ln n\ge\ln2\), hằng số 1 có thể được chặn bởi một bội cố định của \(\ln n\). Do đó tồn tại các hằng số dương \(c_1,c_2\) sao cho:

\[
c_1\ln n\le H_n\le c_2\ln n
\]

với mọi \(n\) đủ lớn. Đây chính là định nghĩa của:

\[
H_n=\Theta(\ln n)=\Theta(\log n)
\]

Cơ số logarit không ảnh hưởng đến lớp \(\Theta\), vì với \(a,b>1\):

\[
\log_a n=\frac{\log_b n}{\log_b a}
\]

Hai hàm logarit chỉ khác nhau bởi một hằng số nhân.

## 4. Một cách xây dựng cận khác: chia thành các khối lũy thừa của 2

So sánh tích phân thường cho cận gọn nhất, nhưng chia tổng thành các khối có kích thước tăng gấp đôi là một cách trực quan khác. Cách này hữu ích khi không có nguyên hàm dễ tính hoặc khi muốn chứng minh trực tiếp tốc độ tăng trưởng.

Chia các chỉ số thành những khối:

\[
[1],\ [2,3],\ [4,7],\ [8,15],\ldots
\]

Khối thứ \(j\), bắt đầu từ \(2^j\), có nhiều nhất \(2^j\) số hạng. Mỗi số hạng trong khối đó không lớn hơn \(1/2^j\). Vì vậy tổng của mỗi khối không vượt quá 1:

\[
\sum_{k=2^j}^{2^{j+1}-1}\frac1k
\le 2^j\cdot\frac1{2^j}=1
\]

Nếu \(m=\lfloor\log_2 n\rfloor\), các khối từ \(j=0\) đến \(j=m\) bao phủ các chỉ số từ 1 đến \(n\), với khối cuối có thể chỉ chứa một phần. Có \(m+1\) khối, mỗi khối có tổng không vượt quá 1. Do đó:

\[
\boxed{H_n\le1+\lfloor\log_2 n\rfloor}
\]

Đây là một cận trên đủ để kết luận \(H_n=O(\log n)\).

Ta cũng có thể lấy cận dưới bằng cách xét các khối đầy đủ. Trong khối:

\[
2^j\le k\le2^{j+1}-1
\]

có \(2^j\) số hạng và mỗi số hạng ít nhất là \(1/2^{j+1}\). Tổng khối ít nhất:

\[
2^j\cdot\frac1{2^{j+1}}=\frac12
\]

Vì có số khối đầy đủ tăng theo \(\log_2 n\), tổng \(H_n\) có cận dưới tỷ lệ với \(\log n\). Cách chia khối do đó cũng chứng minh được:

\[
H_n=\Theta(\log n)
\]

Điểm cốt lõi của cách chia khối là mỗi khối có số phần tử gấp đôi khối trước, trong khi độ lớn mỗi số hạng giảm tương ứng. Tổng của từng khối vì vậy vẫn ở mức hằng số.

## 5. Tổng điều hòa phân kỳ

Một dãy tổng riêng phần \(H_n\) được gọi là phân kỳ đến vô hạn nếu tăng không giới hạn khi \(n\) tăng.

Từ cận dưới đã chứng minh:

\[
H_n\ge\ln(n+1)
\]

Mà:

\[
\lim_{n\to\infty}\ln(n+1)=+\infty
\]

nên:

\[
\boxed{\lim_{n\to\infty}H_n=+\infty}
\]

Do đó chuỗi điều hòa:

\[
\sum_{k=1}^{\infty}\frac1k
\]

phân kỳ.

Điều này đáng chú ý vì số hạng \(1/k\) tiến về 0 khi \(k\to\infty\), nhưng tổng vô hạn vẫn không hội tụ. Điều kiện số hạng tiến về 0 là điều kiện cần để một chuỗi hội tụ, chứ không phải điều kiện đủ.

### 5.1. Chứng minh phân kỳ bằng nhóm số hạng

Có thể chứng minh không cần tích phân bằng cách nhóm các số hạng:

\[
\begin{aligned}
H_{2^m}
&=1+\frac12\\
&\quad+\left(\frac13+\frac14\right)\\
&\quad+\left(\frac15+\cdots+\frac18\right)\\
&\quad+\cdots\\
&\quad+\left(
\frac1{2^{m-1}+1}+\cdots+\frac1{2^m}
\right)
\end{aligned}
\]

Khối thứ \(j\), từ \(2^{j-1}+1\) đến \(2^j\), có \(2^{j-1}\) số hạng. Mỗi số hạng không nhỏ hơn \(1/2^j\), nên tổng khối ít nhất:

\[
2^{j-1}\cdot\frac1{2^j}=\frac12
\]

Có \(m\) khối sau số hạng đầu tiên, vì vậy:

\[
H_{2^m}\ge1+\frac m2
\]

Khi \(m\to\infty\), vế phải tiến đến vô hạn. Suy ra tổng điều hòa phân kỳ.

Cách chứng minh này cho thấy chỉ cần gom số hạng theo các khoảng có độ dài tăng gấp đôi là có thể nhận ra sự tăng không giới hạn.

## 6. Cận cho một đoạn tổng điều hòa

Trong nhiều bài toán, tổng không bắt đầu từ 1 mà từ một chỉ số \(m\). Đặt:

\[
S_{m,n}=\sum_{k=m}^{n}\frac1k,\qquad 1\le m\le n
\]

Ta áp dụng cùng cách so sánh tích phân.

Với hàm \(1/x\) giảm:

\[
\int_m^{n+1}\frac1x\,dx
\le\sum_{k=m}^{n}\frac1k
\]

và:

\[
\sum_{k=m}^{n}\frac1k
\le\frac1m+\int_m^n\frac1x\,dx
\]

Suy ra:

\[
\boxed{
\ln\frac{n+1}{m}
\le
\sum_{k=m}^{n}\frac1k
\le
\frac1m+\ln\frac nm
}
\]

Đặc biệt, nếu \(m\) và \(n\) có tỷ lệ cố định, cận này mô tả tổng theo logarit của tỷ số hai đầu mút.

Ví dụ:

\[
\sum_{k=n}^{2n}\frac1k
\]

có cận dưới:

\[
\ln\frac{2n+1}{n}>\ln2
\]

và cận trên:

\[
\frac1n+\ln2
\]

Do đó tổng trên nằm giữa hai hằng số dương khi \(n\) tăng. Nó có cấp \(\Theta(1)\), dù có khoảng \(n+1\) số hạng. Mỗi số hạng chỉ có độ lớn xấp xỉ \(1/n\), nên tổng không tăng như \(n\).

## 7. Xấp xỉ chính xác hơn bằng hằng số Euler–Mascheroni

Cận tích phân đủ để xác định lớp \(\Theta(\log n)\). Nếu cần xấp xỉ chính xác hơn, ta dùng hằng số Euler–Mascheroni:

\[
\gamma=\lim_{n\to\infty}(H_n-\ln n)
\]

Giới hạn này tồn tại. Để thấy điều đó, đặt:

\[
a_n=H_n-\ln n
\]

Ta có:

\[
\begin{aligned}
a_n-a_{n+1}
&=\ln\left(1+\frac1n\right)-\frac1{n+1}
\end{aligned}
\]

Vì:

\[
\ln\left(1+\frac1n\right)
=\int_n^{n+1}\frac1x\,dx
>\frac1{n+1}
\]

nên \(a_n>a_{n+1}\): dãy giảm nghiêm ngặt.

Mặt khác, cận dưới tích phân cho:

\[
a_n=H_n-\ln n
\ge\ln(n+1)-\ln n
=\ln\left(1+\frac1n\right)>0
\]

Dãy \(a_n\) giảm và bị chặn dưới bởi 0, nên hội tụ. Giới hạn của nó được ký hiệu là \(\gamma\).

Hằng số này có giá trị xấp xỉ:

\[
\gamma\approx0.57721
\]

Ta còn có thể xây dựng cận sai số. Vì \(\ln(1+1/k)<1/k\):

\[
\begin{aligned}
0<a_k-a_{k+1}
&=\ln\left(1+\frac1k\right)-\frac1{k+1}\\
&<\frac1k-\frac1{k+1}\\
&=\frac1{k(k+1)}
\end{aligned}
\]

Cộng từ \(k=n\) đến vô hạn, vế phải là tổng rút gọn:

\[
\sum_{k=n}^{\infty}\frac1{k(k+1)}
=\frac1n
\]

Suy ra:

\[
0<a_n-\gamma<\frac1n
\]

hay:

\[
\boxed{
\ln n+\gamma
<
H_n
<
\ln n+\gamma+\frac1n
}
\]

Vì vậy:

\[
H_n=\ln n+\gamma+O\left(\frac1n\right)
\]

Đây là xấp xỉ chặt hơn cận \( \ln(n+1)\le H_n\le1+\ln n \). Trong phân tích độ phức tạp tiệm cận, hạng \(\gamma\) và sai số \(O(1/n)\) thường không làm thay đổi lớp \(\Theta(\log n)\), nhưng hữu ích khi cần ước lượng số thao tác cụ thể.

## 8. Tổng điều hòa tổng quát

Một dạng mở rộng là tổng điều hòa bậc \(p\):

\[
H_n^{(p)}=\sum_{k=1}^{n}\frac1{k^p}
\]

với \(p>0\). Ta tiếp tục dùng hàm giảm \(f(x)=1/x^p\) và so sánh tích phân:

\[
\int_1^{n+1}\frac1{x^p}\,dx
\le H_n^{(p)}
\le
1+\int_1^n\frac1{x^p}\,dx
\]

Nếu \(p=1\), ta trở lại tổng điều hòa và có tốc độ \(\Theta(\log n)\).

Nếu \(0<p<1\), tích phân có giá trị:

\[
\int_1^n x^{-p}\,dx
=\frac{n^{1-p}-1}{1-p}
\]

Do đó:

\[
H_n^{(p)}=\Theta(n^{1-p})
\]

Nếu \(p>1\), tích phân:

\[
\int_1^\infty x^{-p}\,dx=\frac1{p-1}
\]

hữu hạn. Vì tổng riêng phần tăng và bị chặn trên, chuỗi:

\[
\sum_{k=1}^{\infty}\frac1{k^p}
\]

hội tụ. Trường hợp \(p=1\) là ranh giới: tổng điều hòa phân kỳ, còn mọi \(p>1\) thì chuỗi hội tụ.

Bảng tóm tắt:

| Giá trị \(p\) | Tăng trưởng của \(H_n^{(p)}\) | Hành vi khi \(n\to\infty\) |
|---|---|---|
| \(0<p<1\) | \(\Theta(n^{1-p})\) | Tăng không giới hạn |
| \(p=1\) | \(\Theta(\log n)\) | Tăng không giới hạn |
| \(p>1\) | \(\Theta(1)\) | Hội tụ đến một giới hạn hữu hạn |

Với \(p>1\), ký hiệu giới hạn là hàm zeta Riemann tại \(p\):

\[
\zeta(p)=\sum_{k=1}^{\infty}\frac1{k^p}
\]

Không cần tính giá trị chính xác của \(\zeta(p)\) để kết luận chuỗi hội tụ; cận tích phân đã đủ.

## 9. Ứng dụng: phân tích vòng lặp có bước nhảy theo bội số

Xét đoạn giả mã:

~~~text
count = 0
for i = 1 to n:
    for j = i; j <= n; j = j + i:
        count = count + 1
~~~

Vòng ngoài chọn \(i\) từ 1 đến \(n\). Với một giá trị \(i\) cố định, vòng trong nhận các giá trị:

\[
i,2i,3i,\ldots,\left\lfloor\frac ni\right\rfloor i
\]

Vì vậy số lần lặp của vòng trong là:

\[
\left\lfloor\frac ni\right\rfloor
\]

Tổng số lần thực hiện câu lệnh tăng biến đếm là:

\[
T(n)=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor
\]

Dùng bất đẳng thức:

\[
\frac{x}{2}\le\lfloor x\rfloor\le x
\qquad(x\ge1)
\]

Bất đẳng thức dưới đúng vì nếu \(1\le x<2\) thì \(\lfloor x\rfloor=1\ge x/2\); nếu \(x\ge2\) thì \(\lfloor x\rfloor\ge x-1\ge x/2\). Bất đẳng thức trên là tính chất cơ bản của phép lấy phần nguyên.

ta có:

\[
\frac{n}{2i}
\le
\left\lfloor\frac ni\right\rfloor
\le
\frac ni
\]

Cộng theo \(i=1,\ldots,n\):

\[
\frac n2\sum_{i=1}^{n}\frac1i
\le T(n)\le
n\sum_{i=1}^{n}\frac1i
\]

Do đó:

\[
\frac n2 H_n\le T(n)\le nH_n
\]

Mà \(H_n=\Theta(\log n)\), nên:

\[
\boxed{T(n)=\Theta(n\log n)}
\]

Ví dụ này cho thấy tổng điều hòa xuất hiện tự nhiên khi số lần lặp của vòng trong tỷ lệ với \(n/i\). Nếu chỉ nhìn vòng ngoài và vòng trong như hai vòng lặp lồng nhau, ta có thể kết luận nhầm là \(O(n^2)\). Cần đếm số lượt thực tế theo từng giá trị \(i\) rồi cộng lại.

## 10. Cách xây dựng cận cho một tổng trong phân tích thuật toán

Khi gặp tổng có dạng gần với tổng điều hòa, hãy thực hiện theo các bước:

1. **Viết tổng bằng ký hiệu sigma:** xác định chính xác chỉ số bắt đầu, chỉ số kết thúc và số hạng tổng quát.
2. **Xác định hàm so sánh:** kiểm tra số hạng có thể viết hoặc chặn bởi \(f(k)\), thường là hàm dương và giảm.
3. **Chọn cách chia khoảng:** dùng khoảng đơn vị cho so sánh tích phân, hoặc khối lũy thừa của 2 cho chứng minh theo nhóm.
4. **Xây dựng cận dưới:** tìm một tổng nhỏ hơn hoặc một tích phân nằm dưới tổng cần xét.
5. **Xây dựng cận trên:** tìm một tổng lớn hơn hoặc một tích phân nằm trên tổng cần xét.
6. **Tính tích phân hoặc tổng so sánh:** rút kết quả về hàm quen thuộc như \(\ln n\), \(n^\alpha\) hoặc hằng số.
7. **Đối chiếu hai phía:** nếu hai cận cùng cấp tăng trưởng, kết luận \(\Theta\).
8. **Giữ đúng miền chỉ số:** kiểm tra số hạng đầu, số hạng cuối và các trường hợp \(n=1\) hoặc \(n=0\).

Ví dụ, với tổng:

\[
S(n)=\sum_{k=1}^{n}\frac{3}{2k+1}
\]

Ta có thể so sánh với \(1/k\). Với \(k\ge1\):

\[
\frac{1}{k+1}\le\frac{3}{2k+1}\le\frac{3}{2k}
\]

Do đó:

\[
\sum_{k=1}^{n}\frac1{k+1}
\le S(n)\le
\frac32H_n
\]

Vế trái là \(H_{n+1}-1\), có cấp \(\Theta(\log n)\); vế phải cũng có cấp \(\Theta(\log n)\). Suy ra:

\[
S(n)=\Theta(\log n)
\]

Kỹ thuật so sánh không yêu cầu tổng phải giống hệt \(H_n\). Chỉ cần tìm được hai tổng có cận cùng cấp tăng trưởng.

## 11. Phân biệt cận trên, cận dưới và cận tiệm cận

Khi trình bày kết quả, cần nói rõ loại cận đang chứng minh.

- \(H_n\le1+\ln n\) là một cận trên cụ thể.
- \(H_n\ge\ln(n+1)\) là một cận dưới cụ thể.
- \(H_n=O(\log n)\) nói rằng \(H_n\) không tăng nhanh hơn một bội hằng số của logarit khi \(n\) đủ lớn.
- \(H_n=\Omega(\log n)\) nói rằng \(H_n\) ít nhất tăng theo một bội hằng số của logarit.
- \(H_n=\Theta(\log n)\) kết hợp cả hai phía.

Không nên dùng \(O(\log n)\) để thay cho một đẳng thức chính xác. Ký hiệu Big-O mô tả cận tiệm cận, không nói \(H_n\) bằng đúng \(\log n\).

Cũng cần phân biệt:

\[
H_n=\Theta(\log n)
\]

với:

\[
H_n\approx\ln n+\gamma
\]

Biểu thức thứ nhất mô tả lớp tăng trưởng; biểu thức thứ hai là xấp xỉ có sai số nhỏ hơn và chứa hằng số Euler–Mascheroni.

## 12. Những lỗi thường gặp

1. **Cho rằng số hạng tiến về 0 thì tổng hội tụ:** \(1/k\to0\), nhưng chuỗi điều hòa vẫn phân kỳ.
2. **Nhầm tổng điều hòa với tổng cấp số nhân:** các số hạng \(1/k\) không có công bội cố định.
3. **Đảo chiều bất đẳng thức tích phân:** hàm \(1/x\) giảm, nên phải xác định rõ hình chữ nhật nằm trên hay dưới đồ thị.
4. **Bỏ sót số hạng đầu:** cận trên \(H_n\le1+\ln n\) cần tách riêng số hạng \(1\).
5. **Dùng logarit không nêu cơ số:** trong chứng minh tích phân dùng \(\ln\); trong lớp \(\Theta\), có thể đổi cơ số vì chỉ khác hằng số.
6. **Kết luận \(\Theta\) từ một phía:** chỉ có cận trên cho \(O\), chỉ có cận dưới cho \(\Omega\); cần cả hai để kết luận \(\Theta\).
7. **Bỏ qua phần nguyên trong số lượt lặp:** số lần lặp nguyên thường là \(\lfloor n/i\rfloor\), không phải chính xác \(n/i\).
8. **Nhầm cận tiệm cận với giá trị chính xác:** \(H_n\) không bằng \(\ln n\), mà có thêm hằng số và sai số.
9. **Không kiểm tra miền áp dụng:** các cận được nêu ở đây dùng \(n\ge1\); nếu dùng \(H_0\), cần theo quy ước riêng.

## 13. Bài tập tự kiểm tra

**Bài 1.** Dùng cận tích phân để chứng minh:

\[
\ln(n+1)\le H_n\le1+\ln n
\]

**Gợi ý:** xét \(f(x)=1/x\), rồi so sánh \(1/k\) với tích phân trên \([k,k+1]\) và \([k-1,k]\).

**Bài 2.** Chứng minh:

\[
\sum_{k=1}^{n}\frac1{2k}
=\frac12H_n
\]

Từ đó xác định cấp tăng trưởng của tổng.

**Đáp án:** tổng bằng \(\frac12H_n\), nên có cấp \(\Theta(\log n)\).

**Bài 3.** Xác định cấp tăng trưởng của:

\[
S(n)=\sum_{k=1}^{n}\frac1{k+3}
\]

**Gợi ý:** viết tổng thành \(H_{n+3}-H_3\). Việc bỏ hoặc thêm một số hữu hạn số hạng không thay đổi cấp \(\Theta(\log n)\).

**Bài 4.** Một thuật toán thực hiện \(\lfloor n/i\rfloor\) thao tác ở lượt thứ \(i\), với \(i=1,\ldots,n\). Hãy xác định tổng số thao tác.

**Đáp án:** tổng là \(\sum_{i=1}^{n}\lfloor n/i\rfloor\). Dùng \(\frac{n}{2i}\le\lfloor n/i\rfloor\le n/i\), suy ra tổng có cấp \(\Theta(n\log n)\).

## Kết luận

Số điều hòa:

\[
H_n=\sum_{k=1}^{n}\frac1k
\]

là một tổng cơ bản trong toán rời rạc và phân tích thuật toán. Vì hàm \(1/x\) dương và giảm, so sánh diện tích cho ta cận:

\[
\ln(n+1)\le H_n\le1+\ln n
\]

Từ đó suy ra \(H_n=\Theta(\log n)\) và chuỗi điều hòa phân kỳ. Chia các số hạng thành khối lũy thừa của 2 cũng cho một cách chứng minh trực quan. Khi cần xấp xỉ chặt hơn, hằng số Euler–Mascheroni cho:

\[
H_n=\ln n+\gamma+O(1/n)
\]

Trong phân tích thuật toán, tổng điều hòa thường xuất hiện khi số thao tác ở lượt thứ \(i\) tỷ lệ với \(n/i\). Nhận ra dạng tổng, xây dựng cận ở cả hai phía và kiểm tra miền chỉ số giúp xác định đúng cấp tăng trưởng của thuật toán.
