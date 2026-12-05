# Phân biệt giá trị chính xác, xấp xỉ và cận tiệm cận

Trong toán học và khoa học máy tính, cùng một đại lượng có thể được mô tả theo nhiều mức độ chi tiết. Ta có thể nêu giá trị chính xác, đưa ra một giá trị gần đúng kèm sai số, hoặc chỉ mô tả tốc độ tăng khi đầu vào lớn. Ba cách nói này phục vụ những mục đích khác nhau.

Ví dụ, số phép toán của một thuật toán có thể được mô hình hóa chính xác bởi \(T(n)=3n^2+5n+2\). Với \(n=100\), mô hình cho đúng \(30\,502\) phép toán. Khi \(n\) lớn, số hạng bậc cao nhất \(3n^2\) có thể dùng làm xấp xỉ tương đối tốt. Để phân loại tốc độ tăng, ta có thể kết luận \(T(n)\in\Theta(n^2)\). Giá trị chính xác, xấp xỉ và cận tiệm cận đều nói về \(T\), nhưng không thể thay thế lẫn nhau.

Bài học này xác định từng khái niệm, trình bày cách đo sai số, giải thích các ký hiệu tiệm cận và chỉ ra cách chọn mức mô tả phù hợp khi tính toán hoặc phân tích thuật toán.

## 1. Giá trị chính xác

Một **giá trị chính xác** là giá trị được xác định đầy đủ theo định nghĩa hoặc mô hình, không có sai số làm tròn được ngầm chấp nhận.

Ví dụ:

\[
\frac{1}{8}=0.125
\]

Đây là hai cách viết chính xác của cùng một số hữu tỉ.

Một số khác:

\[
\sqrt{2}
\]

là biểu thức chính xác. Số thập phân \(1.41421356\ldots\) là khai triển vô hạn của nó; nếu chỉ viết \(1.4142\), ta đang dùng một giá trị xấp xỉ.

Giá trị chính xác không nhất thiết phải được viết thành một số thập phân hữu hạn. Các biểu thức \(\pi\), \(\sqrt{2}\), \(e\), \(2^{100}\), hoặc một phân số tối giản đều có thể biểu diễn chính xác.

### Giá trị chính xác phụ thuộc vào mô hình

Trong một mô hình toán học, công thức có thể cho kết quả chính xác theo các giả thiết đã nêu. Chẳng hạn:

\[
T(n)=3n^2+5n+2
\]

là mô hình chính xác của số phép toán nếu ta đã quy định rõ phép toán nào được đếm và thuật toán luôn thực hiện đúng số bước đó.

Đối với thời gian chạy thực tế, công thức này thường không phải giá trị chính xác vì thời gian còn phụ thuộc vào bộ xử lý, bộ nhớ, hệ điều hành, dữ liệu đầu vào và môi trường thực thi. Cần phân biệt tính chính xác bên trong mô hình với mức độ mô hình phản ánh hệ thống thực.

### Biểu diễn khác nhau nhưng cùng giá trị

Các biểu thức sau bằng nhau chính xác:

\[
\frac{3}{4}=0.75=\frac{6}{8}
\]

Các cách viết có thể khác nhau nhưng cùng chỉ một giá trị. Ngược lại, hai chuỗi chữ số trông gần nhau chưa chắc biểu diễn cùng giá trị.

## 2. Giá trị xấp xỉ

Một **giá trị xấp xỉ** \(\hat{x}\) được dùng để đại diện cho giá trị chính xác \(x\) khi ta không cần hoặc không thể giữ toàn bộ biểu diễn chính xác.

Ta thường viết:

\[
x\approx\hat{x}
\]

Ví dụ:

\[
\sqrt{2}\approx1.4142
\]

Ký hiệu \(\approx\) cho biết hai giá trị gần nhau theo một mức sai số nào đó; nó không khẳng định chúng bằng nhau.

Giá trị xấp xỉ cần được đánh giá cùng độ chính xác, sai số hoặc quy tắc làm tròn. Chỉ ghi một số thập phân mà không nêu yêu cầu chính xác có thể gây hiểu nhầm.

### Làm tròn và cắt bỏ chữ số

**Làm tròn** chọn giá trị biểu diễn gần nhất theo số chữ số được giữ lại. Ví dụ, làm tròn \(\sqrt{2}\) đến bốn chữ số sau dấu thập phân cho:

\[
\sqrt{2}\approx1.4142
\]

**Cắt bỏ chữ số** bỏ phần phía sau vị trí quy định mà không điều chỉnh chữ số cuối. Với số dương, cắt \(\sqrt{2}\) đến bốn chữ số sau dấu thập phân cũng cho \(1.4142\), nhưng đây là kết quả của một quy tắc khác. Với các giá trị khác, làm tròn và cắt bỏ có thể cho kết quả khác nhau.

Nếu làm tròn đến \(k\) chữ số sau dấu thập phân theo quy tắc gần nhất, sai số tuyệt đối không vượt quá:

\[
\frac{1}{2}\cdot10^{-k}
\]

Giới hạn này giả định ta làm tròn một số thực đến lưới thập phân với bước \(10^{-k}\), không xét các quy tắc xử lý trường hợp đúng giữa hai mức biểu diễn.

## 3. Đo sai số của một giá trị xấp xỉ

Giả sử \(x\) là giá trị chính xác và \(\hat{x}\) là giá trị xấp xỉ.

### Sai số tuyệt đối

**Sai số tuyệt đối** là độ lớn của chênh lệch:

\[
E_{\mathrm{abs}}=|x-\hat{x}|
\]

Ví dụ, với:

\[
x=\sqrt{2},\qquad \hat{x}=1.4142
\]

ta có:

\[
E_{\mathrm{abs}}=|\sqrt{2}-1.4142|
\approx0.00001356
\]

Sai số tuyệt đối có cùng đơn vị với đại lượng đang đo. Nếu đo độ dài bằng mét, sai số tuyệt đối cũng tính bằng mét.

### Sai số tương đối

Khi \(x\ne0\), **sai số tương đối** được định nghĩa:

\[
E_{\mathrm{rel}}=\frac{|x-\hat{x}|}{|x|}
\]

Sai số tương đối cho biết sai lệch chiếm bao nhiêu phần so với độ lớn của giá trị thật. Có thể biểu diễn theo phần trăm:

\[
E_{\%}=100\%\cdot E_{\mathrm{rel}}
\]

Với ví dụ trên:

\[
E_{\mathrm{rel}}\approx
\frac{0.00001356}{1.41421356}
\approx9.58\cdot10^{-6}
\]

Tức khoảng \(0.000958\%\).

Sai số tương đối hữu ích khi so sánh độ chính xác giữa các đại lượng có thang đo khác nhau. Nó không được định nghĩa theo công thức này khi giá trị chính xác \(x=0\); khi đó cần dùng sai số tuyệt đối hoặc một chuẩn hóa khác phù hợp với bài toán.

### Sai số có dấu và sai lệch

Đôi khi cần biết giá trị xấp xỉ lớn hơn hay nhỏ hơn giá trị chính xác. Khi đó dùng sai lệch có dấu:

\[
e=\hat{x}-x
\]

- Nếu \(e>0\), xấp xỉ lớn hơn giá trị chính xác.
- Nếu \(e<0\), xấp xỉ nhỏ hơn giá trị chính xác.
- Nếu \(e=0\), hai giá trị bằng nhau.

Sai số tuyệt đối chỉ đo độ lớn nên không giữ thông tin về hướng sai lệch.

## 4. Cận sai số và khoảng chứa giá trị

Trong nhiều trường hợp, ta không biết chính xác sai số là bao nhiêu nhưng có thể chứng minh một giới hạn:

\[
|x-\hat{x}|\le\varepsilon
\]

Trong đó \(\varepsilon\ge0\) là cận sai số tuyệt đối. Khi đó giá trị chính xác nằm trong khoảng:

\[
\hat{x}-\varepsilon\le x\le\hat{x}+\varepsilon
\]

Ví dụ, nếu một phép đo cho \(\hat{x}=12.5\) cm với sai số không quá \(0.1\) cm, ta ghi:

\[
12.4\le x\le12.6\quad\text{(cm)}
\]

Khoảng này biểu diễn điều ta biết về giá trị thật. Nó hữu ích hơn việc ghi \(12.5\) cm mà không nói độ chính xác.

### Khoảng kẹp cho căn bậc hai

Ta có:

\[
1.4142^2=1.99996164<2
\]

và:

\[
1.4143^2=2.00024449>2
\]

Vì hàm bình phương tăng trên các số không âm:

\[
1.4142<\sqrt{2}<1.4143
\]

Đây là một khoảng kẹp có căn cứ toán học cho \(\sqrt2\). Từ đó, nếu dùng \(1.4142\) làm xấp xỉ, ta biết sai số tuyệt đối nhỏ hơn \(0.0001\), dù khoảng cách thực tế còn nhỏ hơn.

### Độ chính xác không giống số chữ số được hiển thị

Một số được hiển thị với nhiều chữ số không tự động có nghĩa là nó chính xác đến từng chữ số đó. Nếu dữ liệu đo ban đầu chỉ chính xác đến 0.1 đơn vị, việc in ra sáu chữ số thập phân không tạo thêm thông tin.

Khi báo cáo kết quả, cần nêu rõ một trong các dạng sau:

- Giá trị chính xác, chẳng hạn \(\sqrt2\).
- Giá trị xấp xỉ, chẳng hạn \(1.4142\).
- Giá trị xấp xỉ kèm sai số, chẳng hạn \(1.4142\pm0.0001\).
- Khoảng chứa giá trị, chẳng hạn \(1.4142<x<1.4143\).

## 5. Cận tiệm cận mô tả tốc độ tăng

Giá trị chính xác và giá trị xấp xỉ thường tập trung vào một giá trị cụ thể. **Cận tiệm cận** mô tả cách một hàm tăng hoặc giảm khi đầu vào tiến đến rất lớn.

Trong phân tích thuật toán, ta thường xét hàm:

\[
T:\mathbb{N}\to\mathbb{R}_{\ge0}
\]

trong đó \(T(n)\) là chi phí, chẳng hạn số phép toán, theo kích thước đầu vào \(n\).

Cận tiệm cận bỏ qua các khác biệt không làm thay đổi lớp tăng trưởng, như hệ số hằng và các số hạng bậc thấp hơn. Các ký hiệu phổ biến gồm \(O\), \(\Omega\), \(\Theta\), \(o\) và \(\omega\).

Trong các định nghĩa dưới đây, xét các hàm không âm từ một chỉ số đủ lớn trở đi và \(g(n)>0\) từ một chỉ số đủ lớn trở đi. Điều kiện này bảo đảm các so sánh theo tỉ lệ có ý nghĩa.

### Big O: cận trên tiệm cận

Với các hàm không âm từ một chỉ số đủ lớn, ta viết:

\[
f(n)\in O(g(n))
\]

nếu tồn tại các hằng số \(c>0\) và \(n_0\) sao cho:

\[
0\le f(n)\le c\,g(n)
\quad\text{với mọi }n\ge n_0
\]

Điều này nói rằng từ một ngưỡng trở đi, \(f\) không tăng nhanh hơn \(g\) quá một hệ số hằng.

Big O là cận trên; nó không nhất thiết là cận chặt. Ví dụ, \(n^2\in O(n^3)\) cũng đúng, dù \(n^3\) tăng nhanh hơn nhiều.

### Big Omega: cận dưới tiệm cận

Ta viết:

\[
f(n)\in\Omega(g(n))
\]

nếu tồn tại \(c>0,n_0\) sao cho:

\[
0\le c\,g(n)\le f(n)
\quad\text{với mọi }n\ge n_0
\]

Đây là cận dưới: từ một ngưỡng trở đi, \(f\) ít nhất lớn bằng \(g\) nhân một hằng số dương.

### Big Theta: cận chặt tiệm cận

Ta viết:

\[
f(n)\in\Theta(g(n))
\]

nếu tồn tại \(c_1,c_2>0,n_0\) sao cho:

\[
0\le c_1g(n)\le f(n)\le c_2g(n)
\quad\text{với mọi }n\ge n_0
\]

Điều này tương đương với việc \(f\) vừa thuộc \(O(g)\), vừa thuộc \(\Omega(g)\). Hai hàm có cùng tốc độ tăng đến các hệ số hằng.

### Little-o và little-omega

Ký hiệu \(o(g(n))\) mô tả cận trên chặt hơn:

\[
f(n)\in o(g(n))
\]

nếu với mọi \(c>0\), tồn tại \(n_0\) sao cho:

\[
0\le f(n)<c\,g(n)\quad(n\ge n_0)
\]

Khi các hàm dương và giới hạn tồn tại, điều này thường được kiểm tra qua:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=0
\]

Tương tự, \(f(n)\in\omega(g(n))\) nghĩa là \(f\) tăng nhanh hơn \(g\) theo nghĩa chặt; nếu giới hạn tồn tại thì:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=+\infty
\]

## 6. Ví dụ chứng minh cận tiệm cận

Xét:

\[
f(n)=3n^2+5n+2,\qquad n\ge1
\]

Ta chứng minh \(f(n)\in\Theta(n^2)\).

Vì \(n\ge1\), ta có \(5n\le5n^2\) và \(2\le2n^2\). Do đó:

\[
f(n)=3n^2+5n+2
\le3n^2+5n^2+2n^2=10n^2
\]

Mặt khác:

\[
f(n)=3n^2+5n+2\ge3n^2
\]

Vậy với mọi \(n\ge1\):

\[
3n^2\le f(n)\le10n^2
\]

Chọn \(c_1=3,c_2=10,n_0=1\), ta kết luận:

\[
f(n)\in\Theta(n^2)
\]

Đây là một chứng minh cận tiệm cận. Nó không cho biết giá trị chính xác của \(f(n)\) tại một đầu vào cụ thể; công thức ban đầu mới làm được việc đó.

## 7. Số hạng trội và xấp xỉ tiệm cận

Với đa thức:

\[
f(n)=3n^2+5n+2
\]

số hạng \(3n^2\) chi phối tốc độ tăng khi \(n\) lớn. Ta có thể viết:

\[
f(n)\sim3n^2
\]

Ký hiệu \(\sim\) ở đây có nghĩa là tỉ số tiến đến 1:

\[
\lim_{n\to\infty}\frac{f(n)}{3n^2}=1
\]

Thật vậy:

\[
\frac{3n^2+5n+2}{3n^2}
=1+\frac{5}{3n}+\frac{2}{3n^2}
\longrightarrow1
\]

Đây là **tương đương tiệm cận** (asymptotic equivalence), mạnh hơn việc chỉ nói \(f(n)\in\Theta(n^2)\). Nó cho biết \(3n^2\) là xấp xỉ tương đối ngày càng tốt khi \(n\) tiến đến vô hạn.

Tuy nhiên, \(f(n)\sim3n^2\) không có nghĩa hai hàm bằng nhau tại mọi \(n\). Với \(n=100\):

\[
f(100)=30\,502,\qquad3\cdot100^2=30\,000
\]

Hai giá trị khác nhau 502. Xấp xỉ tiệm cận có ý nghĩa khi xét xu hướng tương đối ở đầu vào lớn, không thay thế phép tính chính xác tại một đầu vào hữu hạn.

## 8. Ba mức mô tả trên cùng một ví dụ

Vẫn xét mô hình:

\[
T(n)=3n^2+5n+2
\]

Với \(n=100\), ta có thể diễn đạt theo ba cách:

| Mức mô tả | Phát biểu | Ý nghĩa |
|---|---|---|
| Chính xác | \(T(100)=30\,502\) | Giá trị theo công thức tại đầu vào 100 |
| Xấp xỉ | \(T(100)\approx30\,000\) | Dùng số hạng \(3n^2\) để ước lượng |
| Tiệm cận | \(T(n)\in\Theta(n^2)\) | Tốc độ tăng của hàm khi \(n\) đủ lớn |

Phát biểu xấp xỉ trong bảng có sai khác 502 phép toán, tương đương khoảng \(1.64\%\) so với giá trị chính xác. Phát biểu tiệm cận không nhằm đo sai số tại \(n=100\); nó phân loại tốc độ tăng khi \(n\) tăng không giới hạn.

Một cận \(O(n^2)\) cũng không phải ước lượng gần đúng của \(T(100)\). Nó chỉ khẳng định có một hằng số và ngưỡng sao cho hàm được chặn trên bởi bội của \(n^2\) sau ngưỡng đó.

## 9. Cận tiệm cận không phải thời gian chạy thực tế

Phân tích độ phức tạp thường đếm số phép toán hoặc lượng bộ nhớ theo kích thước đầu vào. Thời gian thực tế lại được đo bằng giây, mili giây hoặc một đơn vị thời gian khác.

Hai thuật toán có cùng độ phức tạp \(\Theta(n\log n)\) vẫn có thể có thời gian chạy rất khác nhau do:

- Hệ số hằng ẩn trong mô hình.
- Chi phí truy cập bộ nhớ và bộ nhớ đệm.
- Đặc điểm dữ liệu đầu vào.
- Ngôn ngữ, trình biên dịch và cách cài đặt.
- Phần cứng và tải của hệ thống.

Vì vậy:

- Phân tích tiệm cận giúp dự đoán xu hướng khi kích thước đầu vào tăng.
- Đo thực nghiệm giúp biết thời gian trên một môi trường cụ thể.
- Công thức chính xác của số phép toán có thể giúp so sánh mô hình nếu đã xác định rõ cách đếm.
- Ước lượng số học có thể hỗ trợ dự báo, nhưng cần kèm giả thiết và sai số.

Không thể suy ra thời gian thực tế chính xác chỉ từ ký hiệu \(O\), \(\Omega\) hoặc \(\Theta\).

## 10. Chọn cách mô tả phù hợp

Khi trình bày kết quả, hãy tự hỏi câu hỏi đang cần trả lời:

1. **Cần giá trị tại một đầu vào cụ thể?** Dùng công thức hoặc phép tính chính xác nếu có thể.
2. **Cần giá trị gần đúng?** Nêu số xấp xỉ và sai số tuyệt đối, sai số tương đối hoặc khoảng chứa giá trị.
3. **Cần so sánh tốc độ tăng?** Dùng cận tiệm cận \(O\), \(\Omega\), \(\Theta\), \(o\) hoặc \(\omega\).
4. **Cần dự báo thời gian trên máy thật?** Dùng đo đạc hoặc mô hình thực nghiệm, nêu môi trường và giới hạn áp dụng.

Một báo cáo tốt có thể kết hợp cả ba mức. Ví dụ, báo cáo một thuật toán có thể nêu công thức số phép toán, đưa ra số đo trung bình trên bộ dữ liệu thử và chứng minh cận \(\Theta(n\log n)\).

## 11. Những lỗi thường gặp

- **Dùng dấu bằng cho giá trị gần đúng:** \(1.4142\ne\sqrt2\); nên dùng \(\approx\).
- **Ghi xấp xỉ mà không nói sai số:** số chữ số hiển thị không tự xác định độ chính xác của phép đo.
- **Nhầm sai số tuyệt đối với sai số tương đối:** sai số tuyệt đối đo độ chênh theo đơn vị gốc; sai số tương đối chuẩn hóa theo độ lớn giá trị thật.
- **Dùng sai số tương đối khi giá trị thật bằng 0:** công thức chia cho \(|x|\) không áp dụng tại \(x=0\).
- **Nhầm \(O(g)\) với \(\Theta(g)\):** \(O(g)\) chỉ là cận trên; \(\Theta(g)\) yêu cầu cả cận trên và cận dưới cùng bậc.
- **Xem Big O là giá trị xấp xỉ:** \(O(n^2)\) không cho một con số gần đúng tại đầu vào cụ thể.
- **Cho rằng Big O luôn là cận chặt:** \(n^2\in O(n^3)\) vẫn đúng nhưng không chặt.
- **Bỏ qua ngưỡng \(n_0\):** định nghĩa tiệm cận chỉ yêu cầu bất đẳng thức đúng từ một ngưỡng đủ lớn trở đi.
- **Bỏ qua hệ số và số hạng thấp trong tính toán hữu hạn:** chúng có thể ảnh hưởng đáng kể với đầu vào vừa và nhỏ.
- **Suy ra thời gian chạy từ lớp tiệm cận:** cần thêm hệ số, môi trường và đo đạc để ước lượng thời gian thực.
- **Nhầm tương đương tiệm cận với bằng nhau:** \(f(n)\sim g(n)\) nói tỉ số tiến đến 1, không nói \(f(n)=g(n)\) với mọi \(n\).

## 12. Tự kiểm tra

**Bài 1.** Trong hai biểu thức \(3/8\) và \(0.375\), biểu thức nào là chính xác?

Cả hai đều chính xác và bằng nhau vì \(3/8=0.375\).

**Bài 2.** Nếu dùng \(1.4142\) để xấp xỉ \(\sqrt2\), sai số tuyệt đối được tính như thế nào?

\[
E_{\mathrm{abs}}=|\sqrt2-1.4142|
\approx0.00001356
\]

**Bài 3.** Phát biểu \(f(n)\in O(n^3)\) có chứng minh \(f(n)\in\Theta(n^3)\) không?

Không. Nó chỉ cho cận trên. Cần thêm một cận dưới \(\Omega(n^3)\) để kết luận \(\Theta(n^3)\).

**Bài 4.** Cho \(f(n)=4n^2+7n+1\). Tốc độ tăng tiệm cận là gì?

Với \(n\ge1\), ta có \(4n^2\le f(n)\le12n^2\), nên:

\[
f(n)\in\Theta(n^2)
\]

**Bài 5.** Nếu một phép đo báo \(20.0\) ms với sai số không quá \(0.2\) ms, khoảng giá trị được bảo đảm là gì?

\[
19.8\le t\le20.2\quad\text{ms}
\]

**Bài 6.** \(f(n)\sim3n^2\) có nghĩa là \(f(n)=3n^2\) không?

Không. Nó có nghĩa:

\[
\lim_{n\to\infty}\frac{f(n)}{3n^2}=1
\]

Hai hàm có tỉ số tiến đến 1, nhưng có thể khác nhau tại mọi đầu vào hữu hạn.

Giá trị chính xác trả lời “đại lượng bằng bao nhiêu theo mô hình?”, xấp xỉ trả lời “có thể biểu diễn gần đúng đến mức nào?”, còn cận tiệm cận trả lời “đại lượng tăng theo tốc độ nào khi đầu vào lớn?”. Phân biệt ba câu hỏi này giúp báo cáo kết quả trung thực, chọn đúng công cụ toán học và tránh nhầm lẫn giữa sai số số học với độ phức tạp thuật toán.
