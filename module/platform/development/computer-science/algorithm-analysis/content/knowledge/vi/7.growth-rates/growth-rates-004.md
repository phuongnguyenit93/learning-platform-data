# So sánh \(n^{\log n}\), \(2^n\) và \(n!\)

Khi kích thước đầu vào tăng, các hàm chi phí có thể tăng theo những tốc độ rất khác nhau. Ba biểu thức \(n^{\log n}\), \(2^n\) và \(n!\) đều tăng nhanh, nhưng chúng không cùng một bậc. Muốn so sánh chính xác, ta cần xét hành vi khi \(n\) tiến tới vô hạn, thay vì chỉ thử một vài giá trị nhỏ.

Kết quả quan trọng của bài học là thứ tự tăng trưởng:

\[
\boxed{n^{\log n}\ll 2^n\ll n!}
\]

Ở đây, dấu \(\ll\) được hiểu theo nghĩa hàm bên trái nhỏ hơn hàm bên phải một cách nghiêm ngặt về tiệm cận: tỷ số giữa hàm bên trái và hàm bên phải tiến về \(0\).

Bài học thuộc môn **Computer Science Algorithm Analysis**, nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán theo quy mô đầu vào. Ta sẽ dùng logarit, tỷ số và công thức Stirling để chứng minh thứ tự tăng trưởng, giải thích ý nghĩa của từng hàm trong thiết kế thuật toán và nhận diện những lỗi thường gặp khi so sánh độ phức tạp.

## 1. Chuẩn bị: hiểu đúng ký hiệu và cơ số logarit

Trong bài này, \(n\) là số nguyên dương và ta xét giới hạn khi \(n\to\infty\). Ký hiệu \(\log n\) có thể dùng bất kỳ cơ số cố định lớn hơn \(1\). Để các phép biến đổi rõ ràng, khi cần tính cụ thể ta chọn:

\[
\log n=\log_2 n.
\]

Đổi cơ số logarit chỉ nhân \(\log n\) với một hằng số dương. Tuy nhiên, trong biểu thức \(n^{\log n}\), thay cơ số của logarit làm thay đổi hằng số trong số mũ. Điều đó không làm thay đổi thứ tự so sánh với \(2^n\) và \(n!\), miễn là cơ số logarit được giữ cố định.

Một vài ký hiệu cần dùng:

- \(f(n)=O(g(n))\): \(f\) có cận trên tiệm cận bởi một bội cố định của \(g\).
- \(f(n)=\Omega(g(n))\): \(f\) có cận dưới tiệm cận bởi một bội dương cố định của \(g\).
- \(f(n)=\Theta(g(n))\): \(f\) và \(g\) chặn nhau bởi hai bội dương cố định từ một ngưỡng trở đi.
- \(f(n)=o(g(n))\): \(f\) nhỏ hơn \(g\) một cách nghiêm ngặt về tiệm cận, nghĩa là \(f(n)/g(n)\to 0\).

Do đó, kết luận \(n^{\log n}\ll 2^n\ll n!\) có thể viết chính xác là:

\[
n^{\log n}=o(2^n),
\qquad
2^n=o(n!).
\]

Đây là những phát biểu về tốc độ tăng trưởng, không phải bất đẳng thức nhất thiết đúng ở mọi giá trị nhỏ của \(n\).

## 2. Nhìn ba hàm dưới dạng logarit

Với các hàm dương, lấy logarit giúp chuyển lũy thừa và giai thừa thành biểu thức dễ so sánh hơn. Vì logarit là hàm tăng, nếu:

\[
\ln f(n)<\ln g(n),
\]

thì \(f(n)<g(n)\). Khi xét tốc độ tăng trưởng, ta thường so sánh hiệu:

\[
\ln f(n)-\ln g(n)
=
\ln\frac{f(n)}{g(n)}.
\]

Nếu hiệu này tiến tới \(-\infty\), tỷ số \(f(n)/g(n)\) tiến về \(0\). Nếu hiệu tiến tới \(+\infty\), tỷ số tiến tới vô hạn.

Ba biểu thức đang xét có logarit tự nhiên:

\[
\ln(n^{\log_2 n})
=(\log_2 n)\ln n,
\]

\[
\ln(2^n)=n\ln 2,
\]

và:

\[
\ln(n!)=\sum_{i=1}^{n}\ln i.
\]

Nhìn ở dạng này, ta thấy:

- \(n^{\log n}\) tương ứng với một biểu thức có bậc như \((\log n)^2\).
- \(2^n\) tương ứng với một biểu thức tuyến tính theo \(n\).
- \(n!\) tương ứng với một tổng logarit có bậc xấp xỉ \(n\log n\).

Vì:

\[
(\log n)^2\ll n\ll n\log n,
\]

ta kỳ vọng thứ tự tăng trưởng của ba hàm sẽ là \(n^{\log n}\), rồi đến \(2^n\), rồi đến \(n!\). Các phần tiếp theo chứng minh từng quan hệ.

## 3. So sánh \(n^{\log n}\) với \(2^n\)

Đặt \(f(n)=n^{\log_2 n}\) và \(g(n)=2^n\). Ta xét tỷ số:

\[
\frac{f(n)}{g(n)}
=
\frac{n^{\log_2 n}}{2^n}.
\]

Dùng tính chất \(a^b=2^{b\log_2 a}\), ta viết:

\[
n^{\log_2 n}
=
2^{(\log_2 n)(\log_2 n)}
=
2^{(\log_2 n)^2}.
\]

Vì vậy:

\[
\frac{n^{\log_2 n}}{2^n}
=
2^{(\log_2 n)^2-n}.
\]

Ta biết:

\[
\lim_{n\to\infty}\frac{(\log_2 n)^2}{n}=0.
\]

Nói cách khác, \(n\) tăng nhanh hơn \((\log n)^2\). Do đó:

\[
(\log_2 n)^2-n\to-\infty.
\]

Suy ra:

\[
\lim_{n\to\infty}
\frac{n^{\log_2 n}}{2^n}
=
\lim_{n\to\infty}2^{(\log_2 n)^2-n}
=0.
\]

Vậy:

\[
\boxed{n^{\log n}=o(2^n).}
\]

### Vì sao \(n\) lớn hơn \((\log n)^2\)?

Có thể đặt \(x=\log_2 n\), khi đó \(n=2^x\). Tỷ số cần xét trở thành:

\[
\frac{(\log_2 n)^2}{n}
=
\frac{x^2}{2^x}.
\]

Khi \(x\to\infty\), hàm mũ \(2^x\) tăng nhanh hơn đa thức \(x^2\), nên tỷ số tiến về \(0\).

Một cách khác là dùng quy tắc L'Hôpital cho biến liên tục:

\[
\lim_{x\to\infty}\frac{x^2}{2^x}
=
\lim_{x\to\infty}\frac{2x}{2^x\ln 2}
=
\lim_{x\to\infty}\frac{2}{2^x(\ln 2)^2}
=0.
\]

Với \(n\) nguyên, kết luận giới hạn vẫn giữ nguyên khi xét dãy con tại các giá trị nguyên.

### Ý nghĩa của kết quả

Hàm \(n^{\log n}\) lớn hơn mọi đa thức có bậc cố định, nhưng vẫn nhỏ hơn hàm mũ \(2^n\). Nó nằm giữa nhóm đa thức và nhóm hàm mũ.

Để thấy nó lớn hơn mọi \(n^k\) với \(k\) cố định, xét:

\[
\frac{n^{\log_2 n}}{n^k}
=
n^{\log_2 n-k}.
\]

Khi \(n\) đủ lớn, \(\log_2 n-k\) tăng không giới hạn, nên tỷ số tiến tới vô hạn. Do đó:

\[
n^k=o(n^{\log n})
\]

với mọi hằng số \(k>0\).

Vì vậy, \(n^{\log n}\) thường được xếp vào nhóm *quasi-polynomial* (giả đa thức): nó tăng nhanh hơn mọi đa thức bậc cố định nhưng chậm hơn \(2^n\).

## 4. So sánh \(2^n\) với \(n!\)

Giai thừa được định nghĩa:

\[
n!=1\cdot2\cdot3\cdots n.
\]

Ta muốn chứng minh:

\[
2^n=o(n!),
\]

hay tương đương:

\[
\frac{2^n}{n!}\to 0.
\]

Có thể chứng minh bằng cách lấy logarit và dùng công thức Stirling.

### 4.1. Dùng công thức Stirling

Công thức Stirling cho biết:

\[
n!\sim \sqrt{2\pi n}\left(\frac{n}{e}\right)^n.
\]

Lấy logarit cơ số \(2\):

\[
\log_2(n!)
=
\frac12\log_2(2\pi n)
+n\log_2 n
-n\log_2 e
+o(1).
\]

Trong khi đó:

\[
\log_2(2^n)=n.
\]

Hiệu hai logarit là:

\[
\begin{aligned}
\log_2(n!)-\log_2(2^n)
&=n\log_2 n
-n\log_2 e
-n\\
&\quad+\frac12\log_2(2\pi n)+o(1).
\end{aligned}
\]

Gom các số hạng tuyến tính theo \(n\):

\[
n(\log_2 n-\log_2 e-1)+O(\log n).
\]

Vì \(\log_2 n\to\infty\), số hạng chính tăng như \(n\log n\) và hiệu tiến tới \(+\infty\). Vì vậy:

\[
\frac{n!}{2^n}\to\infty,
\]

hay:

\[
\boxed{2^n=o(n!).}
\]

### 4.2. Một chứng minh đơn giản bằng tích các thừa số cuối

Không nhất thiết phải dùng Stirling để chứng minh thứ tự này. Với \(n\) chẵn, trong tích:

\[
n!=1\cdot2\cdots\frac n2
\cdot\left(\frac n2+1\right)\cdots n,
\]

có \(n/2\) thừa số cuối, mỗi thừa số ít nhất là \(n/2\). Các thừa số còn lại đều ít nhất bằng \(1\). Do đó:

\[
n!\geq \left(\frac n2\right)^{n/2}.
\]

Chia hai vế cho \(2^n\):

\[
\frac{n!}{2^n}
\geq
\frac{(n/2)^{n/2}}{2^n}
=
\left(\sqrt{\frac n8}\right)^n.
\]

Vế phải tiến tới vô hạn khi \(n\to\infty\). Vì vậy, \(n!/2^n\to\infty\), xác nhận:

\[
2^n=o(n!).
\]

Với \(n\) lẻ, có thể lấy \(\lfloor n/2\rfloor\) thừa số cuối và lập luận tương tự; kết luận không thay đổi.

### Ý nghĩa của kết quả

\(2^n\) đếm số chuỗi nhị phân độ dài \(n\), hay số tập con của một tập có \(n\) phần tử. \(n!\) đếm số hoán vị của \(n\) phần tử phân biệt.

Mỗi phần tử có hai trạng thái chọn/không chọn tạo ra \(2^n\) tập con. Trong khi đó, khi xây dựng một hoán vị, số lựa chọn giảm dần từ \(n\), \(n-1\), ..., đến \(1\), tạo ra \(n!\) thứ tự. Về mặt tăng trưởng, số hoán vị vượt số tập con theo một tỷ lệ ngày càng lớn.

## 5. Thứ tự tăng trưởng tổng hợp

Từ hai kết quả đã chứng minh:

\[
n^{\log n}=o(2^n)
\]

và:

\[
2^n=o(n!),
\]

ta có thứ tự nghiêm ngặt:

\[
\boxed{
n^{\log n}\ll 2^n\ll n!
}
\]

Do tính bắc cầu của quan hệ \(o\), cũng suy ra:

\[
n^{\log n}=o(n!).
\]

Có thể đặt ba hàm trong một bảng:

| Hàm | Cách viết sau khi lấy logarit | Nhóm tăng trưởng | Vị trí |
|---|---|---|---|
| \(n^{\log n}\) | \(\Theta((\log n)^2)\) ở thang logarit | Quasi-polynomial | Chậm nhất trong ba hàm |
| \(2^n\) | \(\Theta(n)\) ở thang logarit | Hàm mũ | Nằm giữa |
| \(n!\) | \(\Theta(n\log n)\) ở thang logarit | Giai thừa, tăng nhanh hơn \(c^n\) với mọi \(c\) cố định | Nhanh nhất |

Cột “sau khi lấy logarit” mô tả bậc của \(\log f(n)\), không phải bậc trực tiếp của \(f(n)\). Ví dụ, \(\log(n!)=\Theta(n\log n)\) không có nghĩa \(n!=\Theta(n\log n)\); giai thừa là hàm lớn hơn rất nhiều.

### Bậc tăng trưởng không phải giá trị tại một đầu vào cụ thể

Với \(\log=\log_2\), tại \(n=16\):

\[
16^{\log_2 16}=16^4=2^{16}.
\]

Hai hàm bằng nhau tại giá trị này. Điều đó không mâu thuẫn với kết luận:

\[
n^{\log_2 n}=o(2^n).
\]

Ký hiệu \(o\) chỉ nói rằng tỷ số tiến về \(0\) khi \(n\) tăng không giới hạn. Hai hàm vẫn có thể bằng nhau hoặc có thứ tự ngược tại một số giá trị nhỏ.

## 6. Cách so sánh các hàm tăng nhanh

Khi cần so sánh hai hàm dương \(f(n)\) và \(g(n)\), một quy trình hữu ích là:

1. Xác định miền \(n\) và cơ số logarit.
2. Xét tỷ số \(f(n)/g(n)\).
3. Nếu hai hàm có lũy thừa hoặc giai thừa, lấy logarit để đơn giản hóa tỷ số.
4. So sánh các số hạng chi phối trong \(\ln f(n)\) và \(\ln g(n)\).
5. Nếu hiệu logarit tiến tới \(-\infty\), suy ra \(f=o(g)\); nếu tiến tới \(+\infty\), suy ra \(f/g\to\infty\).
6. Nếu hiệu tiến tới một hằng số hữu hạn, tỷ số tiến tới một hằng số dương; do đó hai hàm cùng bậc \(\Theta\).
7. Ghi rõ kết luận là \(O\), \(\Omega\), \(\Theta\) hay \(o\), không dùng từ “nhanh hơn” mà thiếu chiều so sánh.

### Ví dụ so sánh \(n^3\) và \(n^{\log n}\)

Xét:

\[
\frac{n^3}{n^{\log_2 n}}
=
n^{3-\log_2 n}.
\]

Khi \(n\) đủ lớn, \(\log_2 n>3\), nên số mũ âm và độ lớn của số mũ tăng không giới hạn. Vì vậy:

\[
\frac{n^3}{n^{\log_2 n}}\to 0.
\]

Suy ra:

\[
n^3=o(n^{\log n}).
\]

Ví dụ này minh họa rằng \(n^{\log n}\) lớn hơn mọi đa thức bậc cố định, dù vẫn nhỏ hơn hàm mũ \(2^n\).

### Ví dụ so sánh \(3^n\) và \(2^n\)

Ta có:

\[
\frac{2^n}{3^n}=\left(\frac23\right)^n\to 0.
\]

Do đó:

\[
2^n=o(3^n).
\]

Hai hàm đều là hàm mũ, nhưng cơ số lớn hơn tạo ra tốc độ tăng lớn hơn khi cơ số được giữ cố định.

## 7. Liên hệ với phân tích thuật toán

Các hàm tăng trưởng thường xuất hiện khi thuật toán liệt kê các khả năng hoặc cấu hình.

### 7.1. \(2^n\): duyệt tất cả tập con

Một tập có \(n\) phần tử có \(2^n\) tập con. Vì vậy, số cấu hình cần xét là \(2^n\). Nếu mỗi tập con được xử lý với chi phí \(\Theta(1)\), tổng thời gian xử lý các cấu hình là \(\Theta(2^n)\). Nếu chi phí mỗi tập con phụ thuộc vào \(n\), cần nhân thêm chi phí đó khi lập hàm thời gian.

Ví dụ, một bài toán chọn một tập con thỏa điều kiện có thể dùng vét cạn: với mỗi phần tử, quyết định chọn hoặc không chọn. Có hai lựa chọn cho từng phần tử, nên tổng số cấu hình là \(2^n\).

### 7.2. \(n!\): duyệt tất cả hoán vị

Một tập gồm \(n\) phần tử phân biệt có \(n!\) hoán vị. Thuật toán liệt kê tất cả thứ tự có thể phải xử lý:

\[
\Theta(n!)
\]

cấu hình, chưa tính chi phí tạo, lưu hoặc kiểm tra mỗi hoán vị.

Các bài toán tìm thứ tự tối ưu, lập lịch hoặc sắp xếp tuyến đường có thể có cách vét cạn dựa trên hoán vị. Đây thường là phương án chỉ phù hợp với \(n\) nhỏ.

### 7.3. \(n^{\log n}\): ở giữa đa thức và hàm mũ

Một chi phí dạng \(n^{\log n}\) tăng nhanh hơn mọi đa thức cố định. Vì vậy, nó không thể được xem là thời gian đa thức theo \(n\). Tuy nhiên, nó vẫn nhỏ hơn \(2^n\) về tiệm cận.

Dạng tăng trưởng này thường được gọi là quasi-polynomial. Nó có thể xuất hiện trong các thuật toán hoặc phân tích có số lựa chọn phụ thuộc theo một hàm logarit của kích thước đầu vào. Khi gặp biểu thức này, đừng nhầm nó với \(n^k\) trong đó \(k\) là hằng số.

### 7.4. Vì sao khác biệt có ý nghĩa thực tế?

Nếu thời gian xử lý mỗi cấu hình là hằng số, tăng kích thước đầu vào thêm một đơn vị sẽ có tác động rất khác:

- Với \(2^n\), số cấu hình tăng gấp đôi.
- Với \(n!\), tỷ lệ giữa hai kích thước liên tiếp là \(n+1\), vì \((n+1)!=(n+1)n!\).
- Với \(n^{\log_2 n}\), tỷ lệ tăng không cố định mà tăng dần theo \(n\), nhưng vẫn thấp hơn tỷ lệ của hàm mũ \(2^n\) về dài hạn.

Vì thế, một thuật toán có độ phức tạp giai thừa thường chỉ xử lý được đầu vào rất nhỏ. Thuật toán hàm mũ cũng khó mở rộng, còn quasi-polynomial tuy lớn hơn đa thức nhưng có thể khả thi trên những kích thước mà thuật toán hàm mũ không xử lý nổi.

Đây là nhận xét về xu hướng tăng trưởng. Thời gian thực tế còn phụ thuộc hằng số, cấu trúc dữ liệu, bộ nhớ, I/O và khả năng song song.

## 8. Cách đọc và trình bày kết luận

Khi so sánh các thuật toán có độ phức tạp dạng \(n^{\log n}\), \(2^n\) và \(n!\), cần nêu:

- \(n\) biểu diễn kích thước nào của đầu vào.
- Logarit dùng cơ số cố định nào nếu biểu thức có \(n^{\log n}\).
- Chi phí đang xét là thời gian, bộ nhớ hay số cấu hình.
- Cận áp dụng cho trường hợp tốt nhất, xấu nhất hay kỳ vọng.
- Các giả thiết về việc xử lý mỗi cấu hình.

Một cách trình bày rõ ràng:

\[
n^{\log n}=o(2^n),\qquad
2^n=o(n!).
\]

Do đó:

\[
n^{\log n}=o(2^n)=o(n!)
\]

không phải là cách viết phù hợp cho quan hệ bắc cầu, vì biểu thức giữa có thể gây hiểu nhầm về dấu bằng. Nên viết riêng hai quan hệ \(o\) như trên, rồi nói bằng lời rằng \(n^{\log n}\) tăng chậm hơn \(2^n\), và \(2^n\) tăng chậm hơn \(n!\).

Nếu chỉ cần mô tả bậc tăng trưởng theo ký hiệu cận chặt, ta có thể viết:

\[
n^{\log n}=\Theta(n^{\log n}),\quad
2^n=\Theta(2^n),\quad
n!=\Theta(n!),
\]

nhưng các biểu thức này không thể hiện thứ tự. Để so sánh thứ tự, ký hiệu \(o\) hoặc tỷ số giới hạn là phù hợp hơn.

## 9. Những lỗi thường gặp

**Nhầm \(n^{\log n}\) với \(n^k\).** Trong \(n^k\), \(k\) thường là hằng số. Trong \(n^{\log n}\), số mũ tăng theo \(n\), nên hàm lớn hơn mọi đa thức bậc cố định.

**Cho rằng \(n^{\log n}\) là hàm mũ theo \(n\).** Lấy logarit cho thấy \(\log(n^{\log n})\) có bậc \((\log n)^2\), nhỏ hơn tuyến tính theo \(n\). Vì vậy, nó tăng chậm hơn \(2^n\).

**So sánh \(n!\) với \(2^n\) chỉ bằng vài giá trị nhỏ.** Giai thừa ban đầu có thể chưa vượt xa lũy thừa. Cần dùng Stirling hoặc một bất đẳng thức áp dụng cho \(n\) đủ lớn.

**Quên cơ số logarit.** Trong \(n^{\log_b n}\), cơ số \(b>1\) cố định ảnh hưởng đến hằng số trong số mũ. Hãy nêu quy ước, dù thứ tự lớn giữa ba nhóm vẫn giữ nguyên.

**Nhầm giá trị lớn với tốc độ tăng lớn.** Một hàm có thể lớn hơn hàm khác tại một số \(n\) nhỏ nhưng không tăng nhanh hơn về tiệm cận. Phải xét tỷ số hoặc hiệu logarit khi \(n\to\infty\).

**Dùng \(\Theta\) để diễn tả thứ tự nghiêm ngặt.** Nếu \(f=o(g)\), hai hàm không cùng bậc \(\Theta\). Dùng đúng ký hiệu để phân biệt cận chặt với quan hệ tăng trưởng nghiêm ngặt.

**Bỏ qua chi phí xử lý mỗi cấu hình.** Nếu thuật toán liệt kê \(2^n\) tập con nhưng xử lý mỗi tập con mất \(O(n)\), tổng thời gian có thể là \(O(n2^n)\), không chỉ \(O(2^n)\). Tương tự, liệt kê hoán vị có thể cần thêm chi phí tạo hoặc kiểm tra từng hoán vị.

## 10. Bài tập tự kiểm tra

### Bài 1 — So sánh với hàm mũ

Chứng minh:

\[
n^{\log_2 n}=o(2^n).
\]

**Gợi ý:** Viết \(n^{\log_2 n}=2^{(\log_2 n)^2}\), rồi xét hiệu \((\log_2 n)^2-n\).

### Bài 2 — So sánh giai thừa và hàm mũ

Dùng công thức Stirling để chứng minh:

\[
2^n=o(n!).
\]

**Gợi ý:** Xét \(\log_2(n!)-n\) và chỉ ra số hạng chính là \(n\log_2 n\).

### Bài 3 — Đếm cấu hình

Một thuật toán thử mọi tập con của tập có \(n\) phần tử. Một thuật toán khác thử mọi hoán vị của cùng tập đó. Thuật toán nào có số cấu hình tăng nhanh hơn về tiệm cận? Vì sao?

**Đáp án:** Thuật toán thử mọi hoán vị có \(n!\) cấu hình, tăng nhanh hơn \(2^n\) vì \(2^n=o(n!)\).

### Bài 4 — Quasi-polynomial

Chứng minh với mọi hằng số \(k>0\):

\[
n^k=o(n^{\log_2 n}).
\]

**Gợi ý:** Xét tỷ số \(n^{k-\log_2 n}\). Số mũ tiến tới âm vô hạn.

### Bài 5 — Đổi cơ số logarit

Giả sử biểu thức là \(n^{\log_3 n}\). Hãy viết nó dưới dạng lũy thừa cơ số \(2\), rồi giải thích vì sao nó vẫn nhỏ hơn \(2^n\) về tiệm cận.

**Gợi ý:**

\[
n^{\log_3 n}
=2^{(\log_2 n)^2/\log_2 3}.
\]

Số mũ có bậc \((\log n)^2\), nhỏ hơn \(n\).

### Bài 6 — Chi phí xử lý cấu hình

Một thuật toán duyệt tất cả \(2^n\) tập con và với mỗi tập con thực hiện tối đa \(n\) thao tác. Hãy cho cận trên thời gian theo \(n\). So sánh với trường hợp mỗi tập con chỉ cần thời gian hằng số.

**Đáp án:** Cận trên là \(O(n2^n)\). Nếu mỗi tập con được xử lý trong \(O(1)\), cận là \(O(2^n)\).

### Bài 7 — Nhận diện quan hệ tiệm cận

Điền ký hiệu thích hợp vào chỗ trống:

\[
n^{\log n}\ \_\_\ 2^n,
\qquad
2^n\ \_\_\ n!,
\]

trong đó cần thể hiện hàm bên trái nhỏ hơn nghiêm ngặt về tiệm cận.

**Đáp án:** Cả hai chỗ đều là \(o\).

## 11. Tiêu chí hoàn thành bài học

Bạn đã nắm được cách so sánh \(n^{\log n}\), \(2^n\) và \(n!\) khi có thể:

- Nêu rõ quy ước cơ số logarit và kích thước đầu vào.
- Dùng logarit để chuyển so sánh lũy thừa thành so sánh số mũ.
- Chứng minh \(n^{\log n}=o(2^n)\).
- Dùng Stirling hoặc bất đẳng thức tích các thừa số cuối để chứng minh \(2^n=o(n!)\).
- Giải thích vì sao \(n^{\log n}\) lớn hơn mọi đa thức bậc cố định nhưng nhỏ hơn hàm mũ.
- Phân biệt nhóm quasi-polynomial, hàm mũ và giai thừa.
- Liên hệ \(2^n\) với số tập con và \(n!\) với số hoán vị.
- Tính thêm chi phí xử lý từng cấu hình khi phân tích thuật toán vét cạn.
- Dùng \(o\), \(O\), \(\Omega\) và \(\Theta\) đúng với quan hệ đang mô tả.

Thứ tự \(n^{\log n}\ll 2^n\ll n!\) cho thấy sự khác biệt lớn giữa các kiểu tăng trưởng thường gặp trong phân tích thuật toán. Lấy logarit giúp làm rõ cấu trúc của từng hàm; tỷ số giới hạn xác nhận thứ tự nghiêm ngặt; còn các ví dụ đếm tập con và hoán vị giải thích vì sao những tốc độ tăng này xuất hiện trong thuật toán. Khi kết hợp chứng minh toán học với mô hình chi phí đã nêu, ta có thể đánh giá rõ hơn khả năng mở rộng của một lời giải khi đầu vào lớn dần.
