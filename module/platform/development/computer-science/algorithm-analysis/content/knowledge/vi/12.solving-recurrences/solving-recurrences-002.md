# Đổi biến để đưa truy hồi về dạng dễ phân tích

Một số hệ thức truy hồi không có dạng quen thuộc như \(T(n)=aT(n/b)+f(n)\). Kích thước bài toán con có thể là căn bậc hai, lũy thừa phân số hoặc một hàm khác của \(n\). Khi đó, áp dụng định lý Master trực tiếp thường không thuận tiện.

Một cách xử lý là **đổi biến kích thước đầu vào** để biến quan hệ giữa bài toán lớn và bài toán con thành dạng đơn giản hơn. Đặc biệt, phép đặt \(m=\log_b n\) biến phép chia kích thước theo lũy thừa thành phép chia tuyến tính của tham số mới. Sau khi giải truy hồi theo \(m\), ta đổi kết quả trở lại theo \(n\).

Bài học trình bày cách chọn biến mới, cách chuyển từng thành phần của truy hồi, các ví dụ giải đầy đủ và những điều kiện cần kiểm tra để phép đổi biến không làm sai miền xác định hoặc kết luận tiệm cận.

## 1. Khi nào nên đổi biến?

Một truy hồi mô tả chi phí của thuật toán thường có dạng:

\[
T(n)=\text{chi phí tại mức hiện tại}
+\text{chi phí của các bài toán con}.
\]

Ta thường gặp các dạng:

- \(T(n)=aT(n/b)+f(n)\): mỗi bài toán con có kích thước giảm theo một tỷ lệ cố định.
- \(T(n)=aT(n^\alpha)+f(n)\), với \(0<\alpha<1\): kích thước bài toán con là một lũy thừa phân số của kích thước hiện tại.
- \(T(n)=T(\sqrt n)+f(n)\): bài toán con có kích thước căn bậc hai.
- \(T(n)=T(n/2)+f(n)\): kích thước giảm theo phép chia, nhưng chi phí \(f(n)\) có thể chứa logarit hoặc biểu thức khó cộng trực tiếp.

Dạng thứ nhất thường phù hợp với định lý Master. Các dạng còn lại có thể được chuyển về dạng dễ phân tích bằng cách chọn một tham số mới phản ánh đúng cách kích thước thay đổi.

Một phép đổi biến hữu ích khi nó đạt được ít nhất một trong các mục tiêu:

1. Biến phép lấy căn hoặc lũy thừa phân số thành phép nhân với hằng số.
2. Biến phép chia kích thước thành phép giảm một đơn vị.
3. Đưa truy hồi về dạng đã biết như \(S(m)=aS(m/b)+g(m)\) hoặc \(S(m)=S(m-1)+g(m)\).
4. Làm cho độ sâu đệ quy và chi phí mỗi mức dễ tính hơn.

Không phải cứ đổi tên \(n\) thành \(m\) là bài toán đơn giản hơn. Biến mới cần làm rõ cấu trúc của kích thước bài toán con.

## 2. Phép đổi biến logarit

Khi kích thước thay đổi theo lũy thừa của \(n\), phép đổi biến logarit thường là lựa chọn tự nhiên.

Đặt:

\[
m=\log_b n
\qquad\Longleftrightarrow\qquad
n=b^m,
\]

với \(b>1\). Định nghĩa hàm mới:

\[
S(m)=T(b^m).
\]

Như vậy, \(S\) mô tả cùng chi phí thuật toán nhưng dùng \(m\) làm tham số kích thước mới.

### 2.1. Chuyển các biểu thức kích thước

Từ \(n=b^m\), ta có các phép biến đổi:

| Kích thước trong truy hồi gốc | Sau khi đặt \(n=b^m\) |
|---|---|
| \(n\) | \(b^m\) |
| \(n/b\) | \(b^{m-1}\) |
| \(n^c\) | \(b^{cm}\) |
| \(n^\alpha\) | \(b^{\alpha m}\) |
| \(\sqrt n\) | \(b^{m/2}\) |
| \(\log_b n\) | \(m\) |
| \((\log_b n)^q\) | \(m^q\) |

Do định nghĩa \(S(x)=T(b^x)\), ta suy ra:

\[
T(n/b)=T(b^{m-1})=S(m-1),
\]

và:

\[
T(n^\alpha)=T(b^{\alpha m})=S(\alpha m).
\]

Đặc biệt:

\[
T(\sqrt n)=S(m/2).
\]

Đây là lý do đổi biến logarit rất hiệu quả với truy hồi có căn bậc hai hoặc lũy thừa phân số.

### 2.2. Công thức chuyển đổi tổng quát

Giả sử truy hồi có dạng:

\[
T(n)=aT(n^\alpha)+f(n),
\qquad 0<\alpha<1.
\]

Đặt \(n=b^m\) và \(S(m)=T(b^m)\). Khi đó:

\[
\begin{aligned}
S(m)
&=T(b^m)\\
&=aT((b^m)^\alpha)+f(b^m)\\
&=aT(b^{\alpha m})+f(b^m)\\
&=aS(\alpha m)+f(b^m).
\end{aligned}
\]

Nếu \(\alpha=1/c\) với \(c>1\), ta nhận được:

\[
\boxed{S(m)=aS(m/c)+f(b^m)}.
\]

Truy hồi mới có thể áp dụng định lý Master nếu các điều kiện của định lý được thỏa mãn.

### 2.3. Đổi lại kết quả sau khi giải

Sau khi tìm được \(S(m)\), không được dừng ở biểu thức theo \(m\). Ta phải thay:

\[
m=\log_b n.
\]

Ví dụ:

- Nếu \(S(m)=\Theta(m)\), thì \(T(n)=\Theta(\log n)\).
- Nếu \(S(m)=\Theta(m^2)\), thì \(T(n)=\Theta((\log n)^2)\).
- Nếu \(S(m)=\Theta(m\log m)\), thì \(T(n)=\Theta(\log n\log\log n)\).

Cơ số của logarit chỉ làm thay đổi hệ số hằng số trong các kết quả này.

## 3. Ví dụ 1: Truy hồi có căn bậc hai và chi phí hằng số

Xét:

\[
T(n)=T(\sqrt n)+1
\]

với điều kiện dừng \(T(n)=\Theta(1)\) khi \(n\) không vượt quá một ngưỡng hằng số lớn hơn 1.

Kích thước bài toán con là \(\sqrt n\), nên độ sâu đệ quy không giảm theo một tỷ lệ cố định của \(n\). Ta đổi biến:

\[
m=\log_2 n,\qquad S(m)=T(2^m).
\]

Khi đó:

\[
\begin{aligned}
S(m)
&=T(2^m)\\
&=T(\sqrt{2^m})+1\\
&=T(2^{m/2})+1\\
&=S(m/2)+1.
\end{aligned}
\]

Ta thu được truy hồi:

\[
S(m)=S(m/2)+1.
\]

Mỗi bước chia đôi \(m\), nên sau khoảng \(\log_2 m\) bước, tham số đạt kích thước hằng số. Mỗi mức trả một chi phí hằng số:

\[
S(m)=\Theta(\log m).
\]

Thay \(m=\log_2 n\):

\[
\boxed{T(n)=\Theta(\log\log n)}.
\]

### 3.1. Kiểm tra bằng độ sâu đệ quy

Sau \(k\) lần gọi đệ quy, kích thước ban đầu trở thành:

\[
n^{1/2^k}.
\]

Ta dừng khi kích thước không vượt quá một hằng số \(n_0>1\):

\[
n^{1/2^k}\leq n_0.
\]

Lấy logarit:

\[
\frac{\log n}{2^k}\leq\log n_0.
\]

Suy ra:

\[
2^k\geq\frac{\log n}{\log n_0}
\quad\Longrightarrow\quad
k=\Theta(\log\log n).
\]

Mỗi mức có chi phí hằng số, nên tổng chi phí cũng là \(\Theta(\log\log n)\). Kết quả này khớp với phép đổi biến.

## 4. Ví dụ 2: Truy hồi có căn bậc hai và nhiều bài toán con

Xét:

\[
T(n)=2T(\sqrt n)+1.
\]

Giả sử \(T(n)=\Theta(1)\) khi \(n\leq n_0\), với \(n_0>1\).

Đặt \(m=\log_2 n\) và \(S(m)=T(2^m)\). Khi đó:

\[
\begin{aligned}
S(m)
&=2T(\sqrt{2^m})+1\\
&=2T(2^{m/2})+1\\
&=2S(m/2)+1.
\end{aligned}
\]

Truy hồi mới là:

\[
S(m)=2S(m/2)+1.
\]

Áp dụng định lý Master với:

\[
a=2,\qquad b=2,\qquad f(m)=\Theta(1).
\]

Ta có:

\[
m^{\log_b a}=m^{\log_2 2}=m.
\]

Vì \(f(m)=O(m^{1-\varepsilon})\) với \(\varepsilon=1\), trường hợp 1 của định lý Master cho:

\[
S(m)=\Theta(m).
\]

Đổi lại biến:

\[
\boxed{T(n)=\Theta(\log n)}.
\]

### 4.1. Giải thích bằng cây đệ quy

Ở mức \(j\):

- Có \(2^j\) bài toán con.
- Kích thước mỗi bài toán là \(n^{1/2^j}\).
- Mỗi nút trả chi phí hằng số.

Độ sâu là \(\Theta(\log\log n)\), vì sau từng mức số mũ của \(n\) bị chia đôi. Tổng số nút trong cây là:

\[
1+2+4+\cdots+2^h=\Theta(2^h),
\]

với \(h=\Theta(\log\log n)\). Do đó:

\[
2^h=\Theta(\log n),
\]

nên tổng chi phí là \(\Theta(\log n)\).

Phép đổi biến logarit đã biến cây có kích thước bài toán giảm theo căn bậc hai thành cây nhị phân có kích thước tham số giảm một nửa ở mỗi mức.

## 5. Ví dụ 3: Chi phí mỗi mức là logarit của kích thước gốc

Xét truy hồi:

\[
T(n)=2T(\sqrt n)+\log_2 n.
\]

Giả sử \(T(n)=\Theta(1)\) khi \(n\leq n_0\), với \(n_0>1\).

Đây là ví dụ mà đổi biến giúp đưa truy hồi về đúng dạng Master nhưng vẫn giữ được chi phí tại mỗi mức.

Đặt:

\[
m=\log_2 n,\qquad S(m)=T(2^m).
\]

Ta có:

\[
\begin{aligned}
S(m)
&=2T(2^{m/2})+\log_2(2^m)\\
&=2S(m/2)+m.
\end{aligned}
\]

Truy hồi mới:

\[
S(m)=2S(m/2)+m.
\]

Các tham số Master là:

\[
a=2,\qquad b=2,\qquad f(m)=\Theta(m).
\]

Và:

\[
m^{\log_b a}=m.
\]

Do \(f(m)=\Theta(m^{\log_b a})\), trường hợp 2 của định lý Master cho:

\[
S(m)=\Theta(m\log m).
\]

Thay \(m=\log_2 n\):

\[
\begin{aligned}
T(n)
&=\Theta(\log n\cdot\log(\log n))\\
&=\boxed{\Theta(\log n\log\log n)}.
\end{aligned}
\]

### 5.1. Kiểm tra bằng tổng chi phí từng mức

Ở mức \(j\), có \(2^j\) nút. Kích thước của mỗi bài toán là \(n^{1/2^j}\), nên chi phí tại một nút là:

\[
\log_2(n^{1/2^j})=\frac{\log_2 n}{2^j}.
\]

Tổng chi phí ở mức \(j\):

\[
2^j\cdot\frac{\log_2 n}{2^j}=\log_2 n.
\]

Mỗi mức tốn \(\Theta(\log n)\). Số mức là \(\Theta(\log\log n)\). Do đó tổng chi phí:

\[
\Theta(\log n)\cdot\Theta(\log\log n)
=\Theta(\log n\log\log n).
\]

Cách tính bằng cây đệ quy xác nhận kết quả từ phép đổi biến.

## 6. Ví dụ 4: Biến phép chia kích thước thành giảm một đơn vị

Không phải lúc nào ta cũng cần truy hồi có căn. Phép đổi biến logarit còn biến \(n/b\) thành tham số mới giảm một đơn vị.

Xét:

\[
T(n)=T(n/2)+\log_2 n,
\]

với \(T(n)=\Theta(1)\) khi \(n\) nhỏ hơn một ngưỡng cố định.

Đặt \(m=\log_2 n\), \(S(m)=T(2^m)\). Khi đó:

\[
\begin{aligned}
S(m)
&=T(2^{m-1})+m\\
&=S(m-1)+m.
\end{aligned}
\]

Mở rộng truy hồi:

\[
\begin{aligned}
S(m)
&=S(m-1)+m\\
&=S(m-2)+(m-1)+m\\
&=\cdots+1+2+\cdots+m+S(0).
\end{aligned}
\]

Vì tổng các số nguyên từ 1 đến \(m\) là \(\Theta(m^2)\):

\[
S(m)=\Theta(m^2).
\]

Thay lại \(m=\log_2 n\):

\[
\boxed{T(n)=\Theta((\log n)^2)}.
\]

### 6.1. Nhận xét

Truy hồi ban đầu giảm kích thước từ \(n\) xuống \(n/2\), nên có \(\Theta(\log n)\) mức. Chi phí tại các mức lần lượt là:

\[
\log n,\ \log n-1,\ \log n-2,\ \ldots,\ 1.
\]

Tổng các chi phí này là \(\Theta((\log n)^2)\). Phép đổi biến đã biểu diễn chính xác chuỗi chi phí đó thành tổng \(1+2+\cdots+m\).

## 7. Chọn biến mới từ dạng kích thước bài toán con

Có thể dùng bảng sau để nhận diện phép đổi biến thường gặp.

| Dạng trong truy hồi | Phép đặt gợi ý | Quan hệ sau đổi biến |
|---|---|---|
| \(T(\sqrt n)\) | \(m=\log n\) | \(S(m/2)\) |
| \(T(n^{1/c})\), \(c>1\) | \(m=\log n\) | \(S(m/c)\) |
| \(T(n^\alpha)\), \(0<\alpha<1\) | \(m=\log n\) | \(S(\alpha m)\) |
| \(T(n/b)\), \(b>1\) | \(m=\log_b n\) | \(S(m-1)\) |
| \(T(cn)\), \(c>0\) | \(m=\log_b n\) | \(S(m+\log_b c)\) |
| \(T(n^c)\), \(c>0\) | \(m=\log_b n\) | \(S(cm)\) |

Cần chọn cơ số logarit thuận tiện để phép biến đổi có biểu thức đơn giản. Cơ số không làm thay đổi bậc tiệm cận, nhưng có thể làm đại số dễ theo dõi hơn.

### 7.1. Khi nào dùng phép đặt lũy thừa?

Nếu quan hệ kích thước có dạng cộng hoặc tuyến tính nhưng tham số đầu vào gốc lại là logarit của một đại lượng khác, đôi khi ta có thể đặt \(n=b^m\) để đưa bài toán về tham số \(m\).

Ví dụ, truy hồi theo \(n\) có thể xuất hiện trong thuật toán xử lý số nguyên có giá trị lớn. Nếu kích thước biểu diễn nhị phân của số là \(m\) bit thì giá trị số có thể lên tới \(2^m\); chính xác hơn, số nguyên dương có độ dài \(m\) bit nằm trong khoảng từ \(2^{m-1}\) đến \(2^m-1\). Vì vậy, \(m=\Theta(\log n)\). Cần phân biệt rõ:

- \(n\): giá trị số hoặc kích thước logic của bài toán.
- \(m=\lfloor\log_2 n\rfloor+1\): số bit cần để biểu diễn số nguyên dương \(n\).

Đổi biến không thay đổi công việc của thuật toán; nó chỉ biểu diễn chi phí theo một thước đo khác. Phải chọn thước đo phù hợp với câu hỏi đang phân tích.

## 8. Quy trình giải truy hồi bằng đổi biến

Một lời giải rõ ràng nên có các bước sau:

1. **Viết truy hồi gốc:** xác định số bài toán con, kích thước mỗi bài toán con, chi phí ngoài đệ quy và điều kiện dừng.
2. **Nhận diện quan hệ kích thước:** kiểm tra kích thước con là \(n/b\), \(n^\alpha\), \(\sqrt n\) hay dạng khác.
3. **Chọn biến mới:** với kích thước theo lũy thừa, thử \(m=\log_b n\).
4. **Định nghĩa hàm mới:** viết rõ \(S(m)=T(b^m)\), không chỉ đổi ký hiệu trong đầu.
5. **Thay từng thành phần:** biến đổi cả lời gọi đệ quy, chi phí ngoài đệ quy và điều kiện dừng.
6. **Giải truy hồi mới:** dùng định lý Master, tổng, cây đệ quy hoặc phương pháp phù hợp.
7. **Đổi kết quả trở lại:** thay \(m=\log_b n\) để thu được độ phức tạp theo kích thước ban đầu.
8. **Kiểm tra điều kiện:** xác nhận miền xác định, điều kiện dừng, phép làm tròn và các giả định về hằng số.

Bước 5 rất dễ bị bỏ sót. Ví dụ, nếu chi phí gốc là \((\log n)^2\), sau đổi biến nó trở thành \(m^2\), chứ không phải vẫn là \((\log m)^2\).

## 9. Điều kiện dừng, phép làm tròn và miền xác định

Đổi biến phải giữ được ý nghĩa của điều kiện dừng.

### 9.1. Chuyển ngưỡng cơ sở

Giả sử truy hồi gốc dừng khi \(n\leq n_0\), với \(n_0>1\). Khi \(m=\log_b n\), điều kiện trở thành:

\[
m\leq\log_b n_0.
\]

Vế phải là một hằng số. Vì vậy, điều kiện dừng trong truy hồi mới vẫn là một miền cơ sở có kích thước hằng số.

### 9.2. Đối số không nguyên

Kích thước bài toán thường là số nguyên. Biểu thức \(\sqrt n\), \(n/2\) hoặc \(n^\alpha\) có thể không nguyên. Cài đặt thực tế dùng floor hoặc ceiling.

Ví dụ:

\[
T(n)=2T(\lfloor\sqrt n\rfloor)+1.
\]

Sau khi đặt \(m=\log_2 n\), đối số mới không nhất thiết bằng đúng \(m/2\), nhưng thường có dạng \(m/2+O(1)\) hoặc sai khác bị chặn ở miền đủ lớn. Với truy hồi đơn điệu và các điều kiện đều đặn phù hợp, sai khác làm tròn như vậy không đổi bậc tiệm cận.

Tuy nhiên, không được tự động bỏ floor hoặc ceiling trong mọi truy hồi. Nếu hàm không đơn điệu, miền xác định đặc biệt hoặc các bước nhảy có ảnh hưởng lớn, cần chặn riêng để chứng minh kết quả.

### 9.3. Tham số mới có thể là số thực

Dù \(n\) là số nguyên, \(m=\log_b n\) thường là số thực. Trong phân tích tiệm cận, có thể mở rộng hàm truy hồi trên các giá trị thực hoặc dùng các giá trị nguyên gần nhất. Điều quan trọng là phần sai khác phải được kiểm soát và không làm thay đổi bậc tăng trưởng.

## 10. Những trường hợp đổi biến không giúp ích

Không phải mọi truy hồi đều trở nên đơn giản hơn sau phép đặt logarit.

- Nếu kích thước bài toán con đã là \(n/b\) và chi phí ngoài đệ quy đơn giản, định lý Master có thể áp dụng trực tiếp.
- Nếu phép đổi biến khiến \(f(b^m)\) phức tạp hơn, truy hồi mới có thể khó giải hơn truy hồi gốc.
- Nếu kích thước bài toán con không có quan hệ đơn giản với biến mới, một phép đặt khác hoặc cây đệ quy có thể phù hợp hơn.
- Nếu truy hồi có nhiều loại bài toán con với các kích thước không cùng quy luật, một biến mới có thể không đưa được tất cả về cùng dạng.
- Nếu điều kiện dừng hoặc các phép làm tròn có ảnh hưởng đáng kể, cần xử lý riêng thay vì áp dụng máy móc định lý Master.

Mục tiêu của đổi biến là làm cấu trúc truy hồi rõ hơn. Nếu biểu thức sau đổi biến dài và khó kiểm soát hơn, nên xem xét phương pháp khác.

## 11. Những lỗi thường gặp

- **Đổi biến nhưng không định nghĩa hàm mới.** Phải nêu rõ \(S(m)=T(b^m)\) để tránh nhầm đối số.
- **Chỉ đổi đối số đệ quy mà quên chi phí ngoài đệ quy.** Mọi thành phần \(f(n)\) phải được chuyển thành \(f(b^m)\).
- **Giữ nguyên điều kiện dừng cũ.** Ngưỡng \(n\leq n_0\) phải được đổi thành ngưỡng theo \(m\).
- **Giải xong nhưng quên đổi lại biến.** Kết quả \(S(m)\) chưa phải câu trả lời theo kích thước gốc \(n\).
- **Nhầm \(\log(\log n)\) với \((\log n)^2\).** Đây là hai tốc độ tăng rất khác nhau.
- **Áp dụng định lý Master trước khi đưa truy hồi về đúng dạng.** Cần kiểm tra số bài toán con, tỷ lệ giảm kích thước và hàm chi phí mới.
- **Bỏ qua làm tròn.** Có thể dùng xấp xỉ khi sai khác được kiểm soát, nhưng phải nêu giả định.
- **Không xác định tham số kích thước.** Với số nguyên lớn, số bit biểu diễn và giá trị số là hai thước đo khác nhau.

## 12. Câu hỏi tự kiểm tra

1. Vì sao đặt \(m=\log_2 n\) biến \(T(\sqrt n)\) thành \(S(m/2)\)?
2. Nếu \(T(n)=T(n/2)+\log n\), truy hồi theo \(m=\log_2 n\) có dạng gì?
3. Giải \(T(n)=T(\sqrt n)+1\) bằng đổi biến và giải thích vì sao kết quả là \(\Theta(\log\log n)\).
4. Với \(T(n)=2T(\sqrt n)+\log n\), hàm chi phí ngoài đệ quy trở thành gì sau đổi biến?
5. Sau khi tìm được \(S(m)=\Theta(m\log m)\), cần thay thế thế nào để có kết quả theo \(n\)?
6. Điều kiện dừng \(T(n)=\Theta(1)\) khi \(n\leq n_0\) được chuyển thành điều kiện nào cho \(S(m)\)?
7. Vì sao không thể bỏ qua floor hoặc ceiling trong mọi truy hồi mà không kiểm tra?
8. Khi nào nên giữ truy hồi gốc và áp dụng phương pháp khác thay vì đổi biến?

Đổi biến là công cụ để biểu diễn lại kích thước bài toán theo thước đo phù hợp với cách truy hồi thu nhỏ đầu vào. Khi chọn đúng biến, chuyển đủ các thành phần và đổi kết quả trở lại theo kích thước gốc, ta có thể dùng các phương pháp quen thuộc để giải những truy hồi vốn trông không chuẩn.

