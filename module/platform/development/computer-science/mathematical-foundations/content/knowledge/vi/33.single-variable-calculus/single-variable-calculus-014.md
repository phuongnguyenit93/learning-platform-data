# Đánh giá tổng bằng tích phân trong bài toán tăng trưởng

## 1. Từ tổng rời rạc đến diện tích dưới đồ thị

Trong nhiều bài toán khoa học máy tính, một đại lượng tích lũy được tạo ra qua nhiều bước rời rạc. Ví dụ:

- Một thuật toán thực hiện \(k^2\) phép toán ở bước thứ \(k\).
- Một hệ thống nhận thêm một lượng công việc thay đổi theo thời gian.
- Một quá trình mô phỏng cộng dồn sai số hoặc chi phí sau mỗi vòng lặp.
- Một cấu trúc dữ liệu thực hiện số thao tác giảm dần khi kích thước còn lại nhỏ đi.

Nếu chi phí ở bước \(k\) là \(f(k)\), tổng chi phí sau \(n\) bước là

\[
\boxed{S_n=\sum_{k=1}^{n}f(k).}
\]

Khi \(n\) lớn, việc tính tổng trực tiếp có thể dài hoặc khó tìm công thức đóng. Giải tích một biến cung cấp một cách ước lượng tổng bằng tích phân:

\[
\int f(x)\,dx.
\]

Ý tưởng là xem các giá trị rời rạc \(f(1),f(2),\ldots,f(n)\) như chiều cao của các hình chữ nhật có đáy dài 1. Diện tích dưới đồ thị của \(f\) có thể chặn tổng từ trên hoặc dưới nếu hàm đơn điệu.

Tích phân không tự động bằng tổng. Ta cần dùng tính đơn điệu, xác định đúng khoảng tích phân và kiểm soát sai số do các đầu mút.

## 2. So sánh tổng với tích phân khi hàm tăng

Giả sử \(f:[1,n+1]\to[0,\infty)\) liên tục và không giảm. Khi đó:

\[
\boxed{
\int_1^n f(x)\,dx
\le
\sum_{k=1}^{n}f(k)
\le
\int_1^{n+1}f(x)\,dx.
}
\]

Đây là hai chặn cơ bản cho tổng của một hàm không âm, không giảm.

### 2.1. Giải thích bằng hình chữ nhật

Với mỗi \(k=2,\ldots,n\), do \(f\) không giảm nên trên đoạn \([k-1,k]\),

\[
f(x)\le f(k).
\]

Do đó,

\[
\int_{k-1}^{k}f(x)\,dx\le f(k).
\]

Cộng từ \(k=2\) đến \(n\):

\[
\int_1^n f(x)\,dx
\le\sum_{k=2}^{n}f(k)
\le S_n.
\]

Để có chặn trên, trên đoạn \([k,k+1]\), ta có \(f(x)\ge f(k)\). Vì vậy,

\[
f(k)\le\int_k^{k+1}f(x)\,dx.
\]

Cộng từ \(k=1\) đến \(n\):

\[
S_n\le\int_1^{n+1}f(x)\,dx.
\]

Ghép hai bất đẳng thức thu được công thức cần chứng minh.

### 2.2. Ví dụ với tổng các số nguyên

Xét

\[
S_n=\sum_{k=1}^{n}k.
\]

Chọn \(f(x)=x\), là hàm không âm và tăng trên \([1,\infty)\). Ta có

\[
\int_1^n x\,dx
\le S_n\le
\int_1^{n+1}x\,dx.
\]

Tính tích phân:

\[
\frac{n^2-1}{2}
\le S_n\le
\frac{(n+1)^2-1}{2}.
\]

Hai chặn đều có bậc tăng trưởng \(n^2\), nên

\[
\boxed{S_n=\Theta(n^2).}
\]

Ta biết công thức chính xác là \(S_n=n(n+1)/2\), nhưng phép so sánh tích phân đã đủ để xác định bậc tăng trưởng mà không cần tìm công thức đóng.

## 3. So sánh tổng với tích phân khi hàm giảm

Giả sử \(f:[1,\infty)\to(0,\infty)\) liên tục và không tăng. Khi đó, với mọi \(n\ge1\),

\[
\boxed{
\int_1^{n+1}f(x)\,dx
\le
\sum_{k=1}^{n}f(k)
\le
f(1)+\int_1^n f(x)\,dx.
}
\]

Đây là dạng thường dùng khi các số hạng giảm dần, chẳng hạn \(1/k\), \(1/k^2\) hoặc \(1/k^p\).

### 3.1. Chứng minh hai chặn

Vì \(f\) không tăng, trên đoạn \([k,k+1]\) ta có \(f(x)\le f(k)\). Suy ra

\[
\int_k^{k+1}f(x)\,dx\le f(k).
\]

Cộng từ \(k=1\) đến \(n\):

\[
\int_1^{n+1}f(x)\,dx\le S_n.
\]

Mặt khác, trên đoạn \([k-1,k]\), với \(k\ge2\), ta có \(f(x)\ge f(k)\). Vì vậy,

\[
f(k)\le\int_{k-1}^{k}f(x)\,dx.
\]

Cộng từ \(k=2\) đến \(n\), rồi cộng thêm số hạng \(f(1)\):

\[
S_n\le f(1)+\int_1^n f(x)\,dx.
\]

Hai chặn này cho phép ước lượng tổng mà không phải cộng từng số hạng.

### 3.2. Ví dụ với tổng điều hòa

Xét tổng điều hòa

\[
H_n=\sum_{k=1}^{n}\frac1k.
\]

Hàm \(f(x)=1/x\) dương, liên tục và giảm trên \([1,\infty)\). Áp dụng hai chặn:

\[
\int_1^{n+1}\frac1x\,dx
\le H_n
\le
1+\int_1^n\frac1x\,dx.
\]

Do đó,

\[
\boxed{
\ln(n+1)\le H_n\le1+\ln n.
}
\]

Hai chặn có cùng bậc tăng trưởng, nên

\[
\boxed{H_n=\Theta(\log n).}
\]

Ở đây \(\ln\) là logarit tự nhiên. Trong phân tích độ phức tạp, \(\log n\) thường được dùng mà không cần cố định cơ số vì các cơ số lớn hơn 1 chỉ khác nhau bởi một hằng số nhân.

## 4. Kiểm tra sự hội tụ của chuỗi bằng tích phân

Phương pháp so sánh còn được dùng để quyết định chuỗi vô hạn

\[
\sum_{k=1}^{\infty}a_k
\]

hội tụ hay phân kỳ.

**Định lý kiểm tra tích phân.** Giả sử \(f(x)\) liên tục, dương và không tăng trên \([1,\infty)\), đồng thời \(a_k=f(k)\). Khi đó:

\[
\boxed{
\sum_{k=1}^{\infty}f(k)
\text{ hội tụ}
\iff
\int_1^\infty f(x)\,dx
\text{ hội tụ}.
}
\]

Hai biểu thức có thể có giá trị khác nhau, nhưng chúng cùng hội tụ hoặc cùng phân kỳ.

### 4.1. Chuỗi p

Xét chuỗi

\[
\sum_{k=1}^{\infty}\frac1{k^p},
\qquad p>0.
\]

Hàm \(f(x)=x^{-p}\) dương, liên tục và giảm trên \([1,\infty)\). Ta xét tích phân suy rộng:

\[
\int_1^\infty x^{-p}\,dx.
\]

Nếu \(p\ne1\), tích phân trên đoạn hữu hạn là

\[
\int_1^b x^{-p}\,dx
=\frac{b^{1-p}-1}{1-p}.
\]

- Nếu \(p>1\), \(b^{1-p}\to0\), nên tích phân hội tụ với giá trị \(1/(p-1)\).
- Nếu \(0<p<1\), \(b^{1-p}\to\infty\), nên tích phân phân kỳ.
- Nếu \(p=1\), tích phân bằng \(\ln b\), tiến tới vô cực.

Vì vậy,

\[
\boxed{
\sum_{k=1}^{\infty}\frac1{k^p}
\begin{cases}
\text{hội tụ},&p>1,\\
\text{phân kỳ},&0<p\le1.
\end{cases}
}
\]

Kết quả này rất hữu ích khi đánh giá tổng sai số, chi phí hoặc mức đóng góp giảm dần theo chỉ số.

### 4.2. Ước lượng phần đuôi của chuỗi hội tụ

Nếu \(f\) dương, liên tục và giảm, và chuỗi \(\sum f(k)\) hội tụ, phần đuôi sau \(n\) số hạng là

\[
R_n=\sum_{k=n+1}^{\infty}f(k).
\]

Ta có chặn:

\[
\boxed{
\int_{n+1}^{\infty}f(x)\,dx
\le R_n
\le
\int_n^{\infty}f(x)\,dx.
}
\]

Ví dụ, với \(f(x)=1/x^2\),

\[
\frac1{n+1}
\le
\sum_{k=n+1}^{\infty}\frac1{k^2}
\le
\frac1n.
\]

Như vậy, phần đuôi có cỡ \(O(1/n)\). Kết quả này giúp xác định cần lấy bao nhiêu số hạng để sai số còn lại nhỏ hơn một ngưỡng cho trước.

## 5. Ước lượng tổng lũy thừa

Một dạng tổng xuất hiện thường xuyên trong phân tích thuật toán là

\[
S_n=\sum_{k=1}^{n}k^p,
\qquad p\ge0.
\]

Vì \(f(x)=x^p\) không giảm trên \([1,\infty)\), ta có

\[
\int_1^n x^p\,dx
\le S_n
\le\int_1^{n+1}x^p\,dx.
\]

Với \(p\ge0\),

\[
\int_1^n x^p\,dx
=\frac{n^{p+1}-1}{p+1}.
\]

Tương tự, tích phân ở chặn trên có bậc \((n+1)^{p+1}\). Vì hai chặn cùng bậc tăng trưởng,

\[
\boxed{
\sum_{k=1}^{n}k^p=\Theta(n^{p+1})
\qquad(p\ge0).
}
\]

Một số trường hợp thường gặp:

| Tổng | Bậc tăng trưởng |
|---|---|
| \(\sum_{k=1}^{n}1\) | \(\Theta(n)\) |
| \(\sum_{k=1}^{n}k\) | \(\Theta(n^2)\) |
| \(\sum_{k=1}^{n}k^2\) | \(\Theta(n^3)\) |
| \(\sum_{k=1}^{n}k^3\) | \(\Theta(n^4)\) |
| \(\sum_{k=1}^{n}\sqrt{k}\) | \(\Theta(n^{3/2})\) |

Công thức chính xác có thể hữu ích trong một số bài toán, nhưng để so sánh hiệu năng thuật toán, bậc \(\Theta\) thường là thông tin cần thiết.

## 6. Ước lượng tổng logarit và giai thừa

Xét tổng

\[
S_n=\sum_{k=1}^{n}\ln k.
\]

Vì \(\ln x\) không giảm trên \([1,\infty)\), ta có

\[
\int_1^n\ln x\,dx
\le S_n
\le\int_1^{n+1}\ln x\,dx.
\]

Nguyên hàm:

\[
\int\ln x\,dx=x\ln x-x+C.
\]

Chặn dưới là

\[
\int_1^n\ln x\,dx
=n\ln n-n+1.
\]

Chặn trên là

\[
\int_1^{n+1}\ln x\,dx
=(n+1)\ln(n+1)-(n+1)+1.
\]

Hai chặn khác nhau một lượng có bậc \(O(\log n)\), nên

\[
\boxed{
\sum_{k=1}^{n}\ln k
=n\ln n-n+O(\log n).
}
\]

Vì \(\sum_{k=1}^{n}\ln k=\ln(n!)\), ta suy ra

\[
\ln(n!)=n\ln n-n+O(\log n).
\]

Lấy hàm mũ, có thể diễn giải gần đúng về quy mô:

\[
n!\approx \left(\frac ne\right)^n
\]

ở mức bậc mũ; công thức Stirling đầy đủ còn cho hệ số \(\sqrt{2\pi n}\). Trong nhiều phép so sánh tăng trưởng, dạng logarit đã đủ để nhận ra giai thừa tăng rất nhanh.

## 7. Tổng hình học và tăng trưởng theo cấp số nhân

Một tổng thường gặp khác là

\[
G_n=\sum_{k=0}^{n}r^k.
\]

Với \(r\ne1\),

\[
\boxed{
G_n=\frac{r^{n+1}-1}{r-1}.
}
\]

Nếu \(r>1\), số hạng cuối chi phối tổng và

\[
G_n=\Theta(r^n).
\]

Nếu \(0<r<1\), tổng bị chặn trên bởi chuỗi hình học vô hạn:

\[
G_n\le\frac1{1-r}.
\]

Do đó \(G_n=\Theta(1)\).

Để liên hệ với tích phân, có thể xem \(f(x)=r^x\). Với \(r>1\), hàm tăng; chặn tích phân trên và dưới cho thấy tổng có cùng bậc \(r^n\). Tuy nhiên, với tổng hình học, công thức chính xác thường đơn giản hơn việc dùng tích phân.

Ví dụ, nếu một quá trình tạo ra lượng công việc gấp đôi sau mỗi vòng, tổng công việc qua \(n\) vòng là

\[
1+2+4+\cdots+2^n=2^{n+1}-1=\Theta(2^n).
\]

Đây là tăng trưởng theo cấp số nhân, nhanh hơn mọi đa thức \(n^p\) cố định khi \(n\) đủ lớn.

## 8. Dùng tích phân để phân tích tổng chi phí thuật toán

Giả sử thuật toán thực hiện \(f(k)\) thao tác ở vòng thứ \(k\). Tổng số thao tác sau \(n\) vòng là

\[
T(n)=\sum_{k=1}^{n}f(k).
\]

Tích phân giúp xác định bậc tăng trưởng của \(T(n)\), đặc biệt khi \(f\) đơn điệu và có nguyên hàm đơn giản.

### 8.1. Chi phí mỗi vòng tăng tuyến tính

Nếu vòng thứ \(k\) thực hiện khoảng \(k\) thao tác, ta có

\[
T(n)=\sum_{k=1}^{n}k.
\]

Dùng tích phân của \(f(x)=x\):

\[
T(n)=\Theta\left(\int_1^n x\,dx\right)
=\Theta(n^2).
\]

Vì vậy, thuật toán có tổng chi phí bậc hai.

### 8.2. Chi phí mỗi vòng tăng theo bình phương

Nếu vòng thứ \(k\) thực hiện khoảng \(k^2\) thao tác:

\[
T(n)=\sum_{k=1}^{n}k^2.
\]

Tích phân cho ta

\[
T(n)=\Theta\left(\int_1^n x^2\,dx\right)
=\Theta(n^3).
\]

Một vòng lặp bên ngoài \(n\) lần, với vòng bên trong có chi phí tăng theo chỉ số ngoài, có thể tạo ra tổng chi phí bậc ba.

### 8.3. Chi phí mỗi vòng giảm theo nghịch đảo

Nếu chi phí ở vòng thứ \(k\) tỷ lệ với \(1/k\), tổng chi phí là

\[
T(n)=\sum_{k=1}^{n}\frac1k
=\Theta(\ln n).
\]

Tổng tăng chậm hơn tuyến tính, dù mỗi vòng vẫn có một chi phí dương.

### 8.4. Bảng nhận diện nhanh

| Chi phí ở bước \(k\) | Tổng qua \(n\) bước | Bậc tăng trưởng |
|---|---|---|
| \(1\) | \(\sum 1\) | \(\Theta(n)\) |
| \(k\) | \(\sum k\) | \(\Theta(n^2)\) |
| \(k^2\) | \(\sum k^2\) | \(\Theta(n^3)\) |
| \(k^p,\ p\ge0\) | \(\sum k^p\) | \(\Theta(n^{p+1})\) |
| \(1/k\) | \(\sum 1/k\) | \(\Theta(\log n)\) |
| \(1/k^p,\ p>1\) | \(\sum 1/k^p\) | \(\Theta(1)\) |
| \(r^k,\ r>1\) | \(\sum r^k\) | \(\Theta(r^n)\) |

Các kết quả trên giả sử chi phí thực sự tỷ lệ với biểu thức trong cột đầu, bỏ qua các hệ số dương không đổi.

## 9. Liên hệ với tổng Riemann

So sánh tổng với tích phân còn có nền tảng từ tổng Riemann. Nếu \(f\) liên tục trên đoạn \([a,b]\), chia đoạn thành \(n\) khoảng bằng nhau với độ rộng

\[
\Delta x=\frac{b-a}{n}.
\]

Khi chọn điểm lấy mẫu \(x_k\) trong mỗi khoảng, ta có

\[
\boxed{
\int_a^b f(x)\,dx
=
\lim_{n\to\infty}
\sum_{k=1}^{n}f(x_k)\Delta x.
}
\]

Tổng Riemann là tổng diện tích các hình chữ nhật; khi độ rộng \(\Delta x\) nhỏ dần, tổng tiến tới diện tích dưới đồ thị.

Trong bài toán tăng trưởng rời rạc, tổng \(\sum f(k)\) thường có đáy mỗi hình chữ nhật bằng 1. Các chặn đơn điệu ở những phần trước là một cách kiểm soát sai số giữa tổng hình chữ nhật và diện tích tích phân.

Nếu dùng bước lưới \(h\) khác 1, cần giữ hệ số \(h\):

\[
h\sum_k f(x_k)\approx\int f(x)\,dx.
\]

Bỏ quên hệ số này có thể làm sai quy mô của phép xấp xỉ.

## 10. Khi nào phép so sánh tích phân hữu ích?

Phương pháp này đặc biệt hữu ích khi:

- Hàm \(f\) không âm và đơn điệu trên miền xét.
- Tích phân của \(f\) dễ tính hơn tổng rời rạc.
- Mục tiêu là tìm bậc tăng trưởng \(O\), \(\Omega\) hoặc \(\Theta\), thay vì công thức chính xác.
- Cần chứng minh một chuỗi dương hội tụ hoặc phân kỳ.
- Cần chặn sai số của phần đuôi chuỗi.

Tuy nhiên, có những tình huống cần cẩn thận:

- Nếu \(f\) dao động mạnh và không đơn điệu, các chặn đơn giản không còn áp dụng trực tiếp.
- Nếu hàm có điểm gián đoạn hoặc vô hạn tại đầu mút, cần kiểm tra tính khả tích suy rộng.
- Nếu tổng bắt đầu từ \(k=0\) thay vì \(k=1\), phải xử lý riêng số hạng đầu và miền xác định của hàm.
- Nếu cần xấp xỉ rất chính xác, hai chặn tích phân có thể quá rộng; có thể cần khai triển Euler–Maclaurin hoặc phương pháp xấp xỉ khác.
- Với tổng có dấu, không thể dùng trực tiếp định lý kiểm tra tích phân cho hàm dương giảm nếu chưa xử lý dấu hoặc tính hội tụ tuyệt đối.

## 11. Quy trình đánh giá tổng bằng tích phân

Khi gặp một tổng phụ thuộc \(n\), có thể làm theo các bước:

1. Viết rõ tổng \(S_n=\sum_{k=a}^{n}f(k)\) và miền xác định của \(f\).
2. Kiểm tra \(f\) có không âm, liên tục và đơn điệu trên miền cần xét hay không.
3. Chọn chặn phù hợp:
   - Hàm không giảm: \(\int_1^n f\le S_n\le\int_1^{n+1}f\).
   - Hàm dương không tăng: \(\int_1^{n+1}f\le S_n\le f(1)+\int_1^n f\).
4. Tính nguyên hàm và thay đúng cận.
5. Rút gọn hai chặn, bỏ các hạng bậc thấp hơn khi chỉ cần bậc tăng trưởng.
6. So sánh bậc của chặn dưới và chặn trên:
   - Nếu cùng bậc, kết luận \(\Theta\).
   - Nếu chỉ có chặn trên, kết luận \(O\).
   - Nếu chỉ có chặn dưới, kết luận \(\Omega\).
7. Với chuỗi vô hạn, dùng kiểm tra tích phân để kết luận hội tụ hoặc phân kỳ; nếu cần, ước lượng phần đuôi.
8. Diễn giải kết quả theo bài toán: tổng thao tác, tổng sai số, tổng tải hoặc tổng số sự kiện.

Không nên bỏ qua điều kiện đơn điệu chỉ vì đồ thị trông có vẻ tăng hoặc giảm. Trong một chứng minh, điều kiện cần được nêu rõ và phải đúng trên toàn miền tích phân đang dùng.

## 12. Những nhầm lẫn thường gặp

- **Coi tổng bằng tích phân:** tổng rời rạc và tích phân liên tục là hai đại lượng khác nhau; cần dùng bất đẳng thức hoặc giới hạn để liên hệ.
- **Đổi sai cận tích phân:** dịch cận từ \(n\) sang \(n+1\) có vai trò trong chặn trên và dưới.
- **Dùng sai công thức đơn điệu:** hàm tăng và hàm giảm có hướng bất đẳng thức khác nhau.
- **Quên số hạng đầu:** với hàm giảm, chặn trên có thêm \(f(1)\).
- **Kết luận hội tụ chỉ vì số hạng tiến về 0:** điều kiện \(a_k\to0\) là cần nhưng không đủ để chuỗi hội tụ; chuỗi điều hòa là phản ví dụ.
- **Nhầm \(O\) với \(\Theta\):** một chặn trên không đủ để kết luận cùng bậc; cần cả chặn dưới cùng bậc.
- **Dùng kiểm tra tích phân cho hàm không giảm hoặc đổi dấu:** định lý cần hàm dương, liên tục và không tăng trên miền xét.
- **Bỏ qua hệ số bước lưới:** trong tổng Riemann, phải giữ \(\Delta x\) khi độ rộng khoảng không bằng 1.

## 13. Bài tập tự kiểm tra

**Bài 1.** Dùng tích phân để chứng minh

\[
\sum_{k=1}^{n}k^2=\Theta(n^3).
\]

**Bài 2.** Dùng chặn tích phân để chứng minh

\[
\ln(n+1)\le
\sum_{k=1}^{n}\frac1k
\le1+\ln n.
\]

Từ đó kết luận bậc tăng trưởng của tổng điều hòa.

**Bài 3.** Dùng kiểm tra tích phân để xác định các giá trị \(p>0\) sao cho chuỗi

\[
\sum_{k=1}^{\infty}\frac1{k^p}
\]

hội tụ.

**Bài 4.** Một thuật toán thực hiện \(3k+2\) phép toán ở vòng thứ \(k\). Viết tổng chi phí sau \(n\) vòng và xác định bậc tăng trưởng bằng so sánh tích phân.

**Bài 5.** Cho \(R_n=\sum_{k=n+1}^{\infty}1/k^2\). Dùng chặn tích phân để tìm một khoảng chứa \(R_n\).

**Bài 6.** Vì sao điều kiện \(a_k\to0\) chưa đủ để kết luận \(\sum a_k\) hội tụ? Dùng tổng điều hòa để minh họa.

**Bài 7.** Nếu \(f\) không đơn điệu trên đoạn đang xét, ta có thể áp dụng ngay các chặn tổng–tích phân trong bài không? Nêu cách xử lý có thể dùng.

**Đáp án kiểm tra:**

- Bài 1: Hàm \(f(x)=x^2\) không âm và tăng. Vì thế,

\[
\int_1^n x^2\,dx
\le\sum_{k=1}^{n}k^2
\le\int_1^{n+1}x^2\,dx.
\]

Suy ra

\[
\frac{n^3-1}{3}
\le\sum_{k=1}^{n}k^2
\le\frac{(n+1)^3-1}{3}.
\]

Hai chặn cùng bậc \(n^3\), nên tổng là \(\Theta(n^3)\).

- Bài 2: Hàm \(1/x\) dương, liên tục và giảm. Công thức chặn cho hàm giảm cho

\[
\int_1^{n+1}\frac{dx}{x}
\le H_n
\le1+\int_1^n\frac{dx}{x}.
\]

Tính tích phân thu được \(\ln(n+1)\le H_n\le1+\ln n\), nên \(H_n=\Theta(\log n)\).

- Bài 3: Tích phân \(\int_1^\infty x^{-p}dx\) hội tụ khi và chỉ khi \(p>1\). Vì vậy chuỗi hội tụ khi \(p>1\), phân kỳ khi \(0<p\le1\).

- Bài 4:

\[
T(n)=\sum_{k=1}^{n}(3k+2)
=3\sum_{k=1}^{n}k+2n.
\]

Từ \(\sum k=\Theta(n^2)\), suy ra \(T(n)=\Theta(n^2)\). Có thể dùng tích phân của \(3x+2\) để thu được cùng bậc.

- Bài 5: Hàm \(1/x^2\) dương và giảm, nên

\[
\boxed{
\frac1{n+1}
\le R_n
\le\frac1n.
}
\]

- Bài 6: \(a_k\to0\) chỉ nói từng số hạng nhỏ dần, không kiểm soát tổng tích lũy. Với \(a_k=1/k\), số hạng tiến về 0 nhưng tổng điều hòa tăng như \(\log n\), nên chuỗi phân kỳ.

- Bài 7: Không thể áp dụng trực tiếp các chặn đơn điệu đã nêu. Có thể chia miền thành những đoạn mà hàm đơn điệu, tìm chặn riêng cho từng đoạn, hoặc dùng các kỹ thuật khác như tổng Riemann và chặn sai số phù hợp.

Đánh giá tổng bằng tích phân chuyển một bài toán cộng dồn rời rạc thành bài toán diện tích liên tục. Khi hàm không âm và đơn điệu, các chặn tích phân cho phép chứng minh bậc tăng trưởng, xác định hội tụ của chuỗi và kiểm soát phần đuôi sai số. Đây là công cụ hữu ích để phân tích tổng chi phí của thuật toán và các quá trình tích lũy trong khoa học máy tính.
