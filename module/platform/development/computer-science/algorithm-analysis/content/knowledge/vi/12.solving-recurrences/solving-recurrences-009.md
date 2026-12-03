# Chọn hằng số, ngưỡng cơ sở và giả thuyết quy nạp đủ mạnh

Khi giải một truy hồi bằng phương pháp thế (substitution method), ta thường dự đoán tốc độ tăng trưởng trước, rồi dùng quy nạp để chứng minh dự đoán đó. Một chứng minh đúng cần chọn được hằng số phù hợp, xác định ngưỡng đầu vào từ đó bất đẳng thức có hiệu lực và kiểm tra đầy đủ các trường hợp cơ sở.

Không phải lúc nào giả thuyết quy nạp ban đầu cũng đủ mạnh. Có trường hợp thay giả thuyết vào truy hồi vẫn còn một số hạng dương chưa được hấp thụ; có trường hợp công thức dự đoán không đúng ở các đầu vào nhỏ; cũng có trường hợp truy hồi gọi nhiều bài toán con với kích thước khác nhau nên cần giả sử kết quả đúng cho mọi kích thước nhỏ hơn. Bài học này tập trung vào cách xử lý những tình huống đó.

## 1. Phương pháp thế và chứng minh quy nạp

Phương pháp thế gồm hai bước:

1. Dự đoán một cận cho nghiệm của truy hồi, thường dựa trên khai triển, cây đệ quy hoặc định lý đã biết.
2. Chứng minh cận dự đoán bằng quy nạp, thay giả thuyết quy nạp vào truy hồi và chọn hằng số sao cho bất đẳng thức được giữ đúng.

Ví dụ, nếu muốn chứng minh \(T(n)=O(f(n))\), ta cần tìm các hằng số \(c>0\) và \(n_0\) sao cho:

\[
T(n)\leq c f(n)\qquad\text{với mọi }n\geq n_0
\]

Hằng số \(c\) và ngưỡng \(n_0\) phải độc lập với \(n\). Chúng có thể phụ thuộc vào điều kiện cơ sở, các hằng số trong truy hồi và mô hình đang xét.

Để chứng minh \(T(n)=\Omega(f(n))\), ta tìm \(c>0,n_0\) sao cho:

\[
T(n)\geq c f(n)\qquad\text{với mọi }n\geq n_0
\]

Nếu chứng minh được cả hai cận với các hằng số và ngưỡng phù hợp, ta kết luận:

\[
T(n)=\Theta(f(n))
\]

Không cần hai cận dùng cùng một hằng số. Ta có thể dùng \(c_1,n_1\) cho cận dưới và \(c_2,n_2\) cho cận trên, rồi chọn ngưỡng chung \(n_0=\max(n_1,n_2)\).

## 2. Vai trò của hằng số c

Trong một chứng minh cận trên, \(c\) là hệ số đủ lớn để bao phủ chi phí thật của thuật toán. Ta không cần tìm giá trị nhỏ nhất của \(c\); chỉ cần chứng minh tồn tại một hằng số dương thỏa mãn cả bước quy nạp và các trường hợp cơ sở.

Một quy trình chọn \(c\) thường là:

1. Viết giả thuyết \(T(n)\leq c f(n)\).
2. Thay giả thuyết vào vế phải của truy hồi.
3. Rút gọn biểu thức và tìm điều kiện cần cho \(c\).
4. Kiểm tra điều kiện đó có đủ để chứng minh bước quy nạp không.
5. Chọn \(c\) đủ lớn để đồng thời xử lý các trường hợp cơ sở.

Ví dụ, nếu phép thế cho kết quả:

\[
T(n)\leq c f(n)-2cn+5n
\]

thì muốn vế phải không vượt quá \(c f(n)\), ta cần \(2c\geq5\), tức \(c\geq 2{,}5\). Sau đó vẫn phải kiểm tra các giá trị cơ sở; nếu chúng đòi hỏi \(c\geq4\), ta chọn \(c=4\) hoặc một giá trị lớn hơn.

Điều quan trọng là \(c\) phải là hằng số. Không được chọn \(c=n\), \(c=\log n\) hoặc một đại lượng khác phụ thuộc kích thước đầu vào để làm cho bất đẳng thức đúng.

## 3. Vai trò của ngưỡng cơ sở n₀

Ký hiệu \(O\), \(\Omega\) và \(\Theta\) chỉ yêu cầu bất đẳng thức đúng từ một ngưỡng đủ lớn. Vì vậy, ta không cần ép công thức tiệm cận đúng ở mọi giá trị nhỏ của \(n\).

Ngưỡng \(n_0\) thường được chọn để:

- Truy hồi đã có dạng ổn định và các bài toán con nhỏ hơn \(n\).
- Các biểu thức như \(\log n\) dương và được xác định.
- Các bất đẳng thức dùng trong bước quy nạp đúng.
- Phép chia đôi, lấy sàn hoặc lấy trần không tạo ra trường hợp đặc biệt ngoài miền đã kiểm tra.

Ví dụ, muốn chứng minh \(T(n)=O(n\log n)\), giả thuyết \(T(n)\leq c n\log_2 n\) không thể dùng tại \(n=1\), vì \(\log_2 1=0\), trong khi \(T(1)\) thường dương. Ta có thể đặt \(n_0=2\), kiểm tra riêng \(n=2\) và chỉ chứng minh bước quy nạp cho \(n\geq4\) nếu truy hồi giảm một nửa.

Các giá trị nhỏ hơn ngưỡng không bị bỏ qua. Chúng được kiểm tra trực tiếp như những trường hợp cơ sở. Chọn \(n_0\) lớn hơn chỉ giúp bước quy nạp tránh các trường hợp bất tiện.

## 4. Giả thuyết quy nạp mạnh

Với truy hồi, lời gọi đệ quy có thể dùng \(T(n-1)\), \(T(\lfloor n/2\rfloor)\), \(T(\lceil n/2\rceil)\) hoặc nhiều kích thước con khác nhau. Ta cần một giả thuyết đủ để thay vào mọi lời gọi đó.

Trong quy nạp mạnh, khi chứng minh mệnh đề tại \(n\), ta giả sử mệnh đề đúng với mọi số nguyên nhỏ hơn \(n\) trong miền đã xét:

\[
P(k)\text{ đúng với mọi }n_0\leq k<n
\]

Sau đó dùng các giả thiết này để chứng minh \(P(n)\). Nếu một bài toán con có kích thước nhỏ hơn \(n_0\), ta dùng trực tiếp giá trị cơ sở đã kiểm tra.

Điều này đặc biệt tiện khi truy hồi có nhiều bài toán con kích thước khác nhau. Giả thuyết chỉ nói \(P(n-1)\) không đủ trực tiếp để thay vào \(T(\lfloor n/2\rfloor)\) nếu chưa có thông tin cho kích thước đó; quy nạp mạnh cung cấp đồng thời mọi trường hợp nhỏ hơn.

## 5. Khi giả thuyết ban đầu quá yếu

Một lỗi thường gặp là đoán đúng bậc tăng trưởng nhưng chọn dạng bất đẳng thức không đủ mạnh để chứng minh.

Xét truy hồi:

\[
T(n)=2T(n/2)+1,\qquad T(1)=1
\]

với \(n\) là lũy thừa của 2.

Nghiệm có bậc tuyến tính. Ta thử chứng minh:

\[
T(n)\leq cn
\]

Giả sử điều này đúng với \(n/2\). Khi thay vào truy hồi:

\[
\begin{aligned}
T(n)
&=2T(n/2)+1\\
&\leq2c(n/2)+1\\
&=cn+1
\end{aligned}
\]

Kết quả \(cn+1\) chưa được chặn bởi \(cn\). Phép thế không chứng minh được giả thuyết ban đầu, dù dự đoán \(O(n)\) là đúng.

Ta tăng cường giả thuyết bằng cách dành một khoảng dư:

\[
\boxed{T(n)\leq cn-1}
\]

**Trường hợp cơ sở:** tại \(n=1\), cần \(T(1)\leq c-1\). Vì \(T(1)=1\), chọn \(c\geq2\).

**Bước quy nạp:** giả sử \(T(n/2)\leq c(n/2)-1\). Khi đó:

\[
\begin{aligned}
T(n)
&=2T(n/2)+1\\
&\leq2\left(c\frac n2-1\right)+1\\
&=cn-1
\end{aligned}
\]

Vậy mệnh đề đúng với mọi \(n\) là lũy thừa của 2. Suy ra \(T(n)=O(n)\). Mặt khác, truy hồi cho \(T(n)\geq2T(n/2)\), nên lặp lại đến \(T(1)=1\) cho \(T(n)\geq n\). Do đó:

\[
T(n)=\Theta(n)
\]

Ví dụ này cho thấy có thể cần một giả thuyết mạnh hơn cận tiệm cận ta muốn chứng minh. Số hạng \(-1\) tạo khoảng dư để hấp thụ chi phí hằng số được cộng ở mỗi lời gọi.

## 6. Chọn ngưỡng để xử lý logarit tại trường hợp cơ sở

Xét truy hồi:

\[
T(n)=2T(n/2)+n,\qquad T(1)=1
\]

với \(n\) là lũy thừa của 2. Dự đoán nghiệm là \(\Theta(n\log n)\).

Ta muốn chứng minh cận trên:

\[
T(n)\leq c n\log_2 n
\]

Nếu áp dụng tại \(n=1\), vế phải bằng 0 nên bất đẳng thức không đúng. Ta chọn ngưỡng \(n_0=2\) và chứng minh mệnh đề cho \(n\geq2\).

**Trường hợp cơ sở:** từ truy hồi, \(T(2)=2T(1)+2=4\). Vì vậy cần:

\[
4\leq2c\log_2 2=2c
\]

Chọn \(c\geq2\).

**Bước quy nạp:** với \(n\geq4\), giả sử:

\[
T(n/2)\leq c\frac n2\log_2(n/2)
\]

Thay vào truy hồi:

\[
\begin{aligned}
T(n)
&=2T(n/2)+n\\
&\leq2c\frac n2\log_2(n/2)+n\\
&=cn(\log_2 n-1)+n\\
&=cn\log_2 n-(c-1)n\\
&\leq cn\log_2 n
\end{aligned}
\]

với \(c\geq1\). Kết hợp với trường hợp cơ sở, ta có \(T(n)=O(n\log n)\).

Để có cận dưới, chứng minh bằng quy nạp rằng \(T(n)\geq n\log_2 n\). Trường hợp \(n=1\) đúng vì \(T(1)=1\geq0\). Nếu mệnh đề đúng tại \(n/2\):

\[
\begin{aligned}
T(n)
&=2T(n/2)+n\\
&\geq2\frac n2\log_2(n/2)+n\\
&=n(\log_2 n-1)+n\\
&=n\log_2 n
\end{aligned}
\]

Do đó \(T(n)=\Omega(n\log n)\), và:

\[
T(n)=\Theta(n\log n)
\]

Điểm cần nhớ: ngưỡng \(n_0\) giúp ta chọn miền mà giả thuyết có ý nghĩa; các trường hợp nhỏ hơn ngưỡng vẫn phải được kiểm tra riêng.

## 7. Quy nạp mạnh với bài toán con có kích thước sàn và trần

Trong thuật toán thực tế, kích thước thường không chia hết cho 2. Xét truy hồi:

\[
T(n)=T(\lfloor n/2\rfloor)
+T(\lceil n/2\rceil)+n,\qquad n\geq4
\]

với \(T(1),T(2),T(3)\) là các hằng số dương. Ta dự đoán:

\[
T(n)=O(n\log n)
\]

Đặt \(a=\lfloor n/2\rfloor\), \(b=\lceil n/2\rceil\). Khi \(n\geq4\), ta có \(2\leq a,b<n\) và \(a+b=n\). Vì cả hai kích thước con đều nhỏ hơn \(n\), ta dùng quy nạp mạnh:

\[
T(k)\leq c k\log_2 k
\quad\text{với mọi }2\leq k<n
\]

**Bước quy nạp:** thay giả thuyết vào cả hai lời gọi:

\[
\begin{aligned}
T(n)
&\leq c a\log_2 a+c b\log_2 b+n\\
&\leq c(a+b)\log_2\lceil n/2\rceil+n\\
&=cn\log_2\lceil n/2\rceil+n
\end{aligned}
\]

Ta dùng:

\[
\begin{aligned}
\lceil n/2\rceil
&\leq(n+1)/2\\
\log_2\lceil n/2\rceil
&\leq\log_2 n-1+\log_2(1+1/n)\\
&\leq\log_2 n-1+2/n
\end{aligned}
\]

Bất đẳng thức cuối đúng với \(n\geq4\), vì \(\log_2(1+x)\leq x/\ln2<2x\) khi \(x>0\). Do đó:

\[
\begin{aligned}
T(n)
&\leq cn(\log_2 n-1+2/n)+n\\
&=cn\log_2 n-(c-1)n+2c
\end{aligned}
\]

Chọn \(c\geq2\). Với \(n\geq4\), ta có \((c-1)n\geq2c\), nên:

\[
T(n)\leq cn\log_2 n
\]

**Trường hợp cơ sở:** chọn \(c\) đủ lớn để bất đẳng thức đúng tại \(n=2\) và \(n=3\), đồng thời vẫn có \(c\geq2\). Cụ thể, có thể chọn:

\[
c\geq\max\left\{
2,\frac{T(2)}{2\log_2 2},
\frac{T(3)}{3\log_2 3}
\right\}
\]

Như vậy, cận trên được chứng minh bằng quy nạp mạnh. Việc dùng mọi \(k<n\) làm cho phép thay thế hợp lệ với cả kích thước sàn và trần; ngưỡng \(n_0=4\) bảo đảm các bài toán con nằm trong miền giả thuyết đã chọn.

## 8. Cách chọn dạng giả thuyết mạnh hơn

Khi phép thế không khép kín, không nên tùy tiện tăng \(c\) mãi. Nếu phần dư phụ thuộc vào \(n\), một hệ số hằng lớn hơn có thể vẫn không giải quyết được vấn đề. Ta cần thay đổi dạng mệnh đề.

Một số cách tăng cường thường dùng:

**Thêm số hạng bậc thấp.** Thay \(T(n)\leq cn\log n\) bằng:

\[
T(n)\leq cn\log n+dn
\]

Hạng \(dn\) có thể hấp thụ sai số do làm tròn hoặc các chi phí tuyến tính.

**Thêm một khoảng dư âm.** Thay \(T(n)\leq cn\) bằng \(T(n)\leq cn-d\), như ví dụ \(2T(n/2)+1\). Khoảng dư được thiết kế để bù chi phí cộng thêm trong truy hồi.

**Chọn hàm tham chiếu lớn hơn một chút.** Nếu dự đoán \(O(n)\) nhưng chứng minh bị vướng một hạng tăng chậm, có thể thử \(O(n\log n)\). Cần bảo đảm đây vẫn là cận đủ hữu ích cho bài toán.

**Đưa thêm tham số trạng thái.** Nếu kích thước bài toán con phụ thuộc vào tính chất dữ liệu, chỉ dùng \(T(n)\) có thể không đủ. Có thể cần \(T(n,s)\), trong đó \(s\) mô tả trạng thái liên quan.

**Dùng quy nạp mạnh.** Khi truy hồi gọi nhiều kích thước nhỏ hơn khác nhau, giả sử mệnh đề đúng cho tất cả các kích thước nhỏ hơn thường giúp bước quy nạp rõ ràng và đầy đủ.

Giả thuyết mạnh hơn phải thực sự suy ra được kết luận cần chứng minh. Chứng minh một mệnh đề mạnh hơn không làm thay đổi mục tiêu cuối cùng; nó chỉ cung cấp đủ thông tin để phép thế đi qua.

## 9. Chứng minh cận trên và cận dưới riêng biệt

Để kết luận \(\Theta(f(n))\), ta cần hai chứng minh:

**Cận trên:** tìm \(c_2>0,n_2\) sao cho:

\[
T(n)\leq c_2 f(n)\quad(n\geq n_2)
\]

**Cận dưới:** tìm \(c_1>0,n_1\) sao cho:

\[
T(n)\geq c_1 f(n)\quad(n\geq n_1)
\]

Sau đó chọn:

\[
n_0=\max(n_1,n_2)
\]

và giữ hai hằng số tương ứng. Không nên suy ra cận dưới chỉ từ một chứng minh cận trên, hoặc dùng cùng một bất đẳng thức theo chiều ngược lại mà chưa kiểm tra.

Ví dụ, chứng minh \(T(n)\leq cn\log n\) không đủ để kết luận \(\Theta(n\log n)\). Có thể thuật toán thực tế chỉ tốn \(\Theta(n)\) nhưng vẫn thỏa cận trên đó. Cần một lập luận độc lập cho cận dưới.

## 10. Xử lý số hạng làm tròn và miền xác định

Truy hồi thường có dạng:

\[
T(n)=aT(\lfloor n/b\rfloor)+g(n)
\]

hoặc:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+g(n)
\]

Khi chứng minh bằng quy nạp, cần kiểm tra:

- Các kích thước con có phải số nguyên dương không?
- Có chắc chúng nhỏ hơn \(n\) không?
- Có trường hợp nào rơi dưới ngưỡng \(n_0\) không?
- Số hạng \(g(n)\) có bị chặn đúng trên miền đang xét không?
- Việc thay \(\lfloor n/b\rfloor\) bằng \(n/b\) là cận trên hay cận dưới theo chiều cần chứng minh?

Không được bỏ dấu sàn hoặc trần nếu việc đó làm thay đổi chiều bất đẳng thức. Một cách an toàn là giữ nguyên chúng trong bước đầu, sau đó dùng các bất đẳng thức như:

\[
\lfloor x\rfloor\leq x,\qquad
\lceil x\rceil\leq x+1
\]

và kiểm tra điều kiện để các hàm tham chiếu có tính đơn điệu cần thiết.

## 11. Quy trình chứng minh truy hồi bằng quy nạp

Khi giải một truy hồi bằng phương pháp thế, hãy thực hiện lần lượt:

1. **Dự đoán nghiệm:** dùng khai triển, cây đệ quy hoặc trực giác thuật toán để chọn \(f(n)\).
2. **Chọn loại cận:** quyết định cần chứng minh \(O(f(n))\), \(\Omega(f(n))\) hay cả hai.
3. **Viết mệnh đề chính xác:** nêu \(c\), \(n_0\) và miền số nguyên đang xét.
4. **Thế giả thuyết vào truy hồi:** dùng giả thiết tại mọi kích thước con cần thiết.
5. **Giải bất đẳng thức theo c:** tìm điều kiện đủ để bước quy nạp đúng.
6. **Chọn ngưỡng cơ sở:** bảo đảm truy hồi và các bất đẳng thức phụ đều hợp lệ.
7. **Kiểm tra mọi trường hợp cơ sở:** chọn \(c\) đủ lớn để bao phủ chúng.
8. **Tăng cường giả thuyết nếu cần:** thêm hạng bậc thấp, khoảng dư hoặc tham số trạng thái.
9. **Chứng minh cận còn lại:** nếu cần \(\Theta\), làm một chứng minh độc lập cho chiều bất đẳng thức kia.
10. **Kết luận phạm vi:** nêu rõ kết quả đúng với mọi \(n\) hay chỉ trên một dãy như lũy thừa của 2.

Một chứng minh tốt không chỉ ghi “chọn \(c\) đủ lớn”. Nó chỉ ra điều kiện nào buộc \(c\) phải thỏa mãn, ngưỡng nào làm bất đẳng thức đúng và các trường hợp cơ sở nào đã được kiểm tra.

## 12. Những lỗi thường gặp

**Chọn \(c\) trước khi xem bước quy nạp.** Hằng số cần thỏa cả bất đẳng thức quy nạp lẫn trường hợp cơ sở. Hãy suy ra điều kiện từ phép thế rồi chọn một giá trị đáp ứng tất cả.

**Bỏ qua trường hợp cơ sở vì ký hiệu là tiệm cận.** Cận chỉ cần đúng từ \(n_0\), nhưng phải chứng minh đúng tại các giá trị cơ sở liên quan để khởi động quy nạp.

**Dùng \(n_0=1\) theo thói quen.** Một biểu thức như \(n\log n\) bằng 0 tại \(n=1\). Chọn ngưỡng lớn hơn hoặc đổi dạng hàm tham chiếu.

**Dùng giả thuyết quá yếu.** Nếu thay vào truy hồi còn dư một số hạng dương, cần tăng cường mệnh đề thay vì khẳng định nó đã được hấp thụ.

**Chỉ giả sử đúng tại \(n-1\) trong truy hồi có nhiều kích thước con.** Dùng quy nạp mạnh hoặc chứng minh riêng mọi kích thước cần thiết.

**Bỏ qua làm tròn.** Với floor và ceiling, phải xác định các kích thước con thực sự nằm trong miền giả thuyết.

**Nhầm cận trên với cận chặt.** Chứng minh \(O(f(n))\) không tự động cho \(\Theta(f(n))\); cần cận dưới.

**Chọn hằng số phụ thuộc n.** Một hệ số như \(c(n)=\log n\) không phải hằng số trong định nghĩa \(O\).

## 13. Bài tập tự kiểm tra

**Bài 1.** Với truy hồi \(T(n)=2T(n/2)+1\), giả thuyết \(T(n)\leq cn\) cho kết quả gì khi thế vào?

Đáp án:

\[
T(n)\leq cn+1
\]

Kết quả chưa đủ để chứng minh \(T(n)\leq cn\). Có thể tăng cường thành \(T(n)\leq cn-1\).

**Bài 2.** Vì sao không nên dùng \(T(n)\leq cn\log_2 n\) làm trường hợp cơ sở tại \(n=1\) khi \(T(1)>0\)?

Đáp án: Vì vế phải bằng 0. Chọn ngưỡng \(n_0\geq2\) và kiểm tra các giá trị cơ sở từ ngưỡng đó, hoặc dùng một hàm tham chiếu có giá trị dương tại \(n=1\).

**Bài 3.** Truy hồi có hai bài toán con kích thước \(\lfloor n/2\rfloor\) và \(\lceil n/2\rceil\). Vì sao quy nạp mạnh thuận tiện?

Đáp án: Vì cả hai kích thước đều nhỏ hơn \(n\), nhưng không nhất thiết bằng nhau. Quy nạp mạnh giả sử mệnh đề đúng cho mọi kích thước nhỏ hơn \(n\), nên có thể thay vào cả hai lời gọi.

**Bài 4.** Muốn chứng minh \(\Theta(f(n))\), cần chứng minh những gì?

Đáp án: Cần một cận trên \(O(f(n))\) và một cận dưới \(\Omega(f(n))\), với các hằng số và ngưỡng thích hợp.

**Bài 5.** Nếu bước quy nạp chỉ đúng với \(n\geq8\), có thể chọn \(n_0=8\) không?

Đáp án: Có, miễn là kiểm tra trực tiếp tất cả trường hợp cơ sở nhỏ hơn hoặc bằng ngưỡng cần thiết và bảo đảm mọi kích thước con nằm trong miền giả thuyết hoặc đã được kiểm tra.

## 14. Kết luận

Chứng minh một nghiệm truy hồi bằng phương pháp thế đòi hỏi ba lựa chọn có liên hệ chặt chẽ: hằng số \(c\), ngưỡng cơ sở \(n_0\) và dạng giả thuyết quy nạp. Hằng số phải hấp thụ được các hệ số và số hạng phụ; ngưỡng phải làm cho các bất đẳng thức có hiệu lực; giả thuyết phải đủ mạnh để áp dụng cho mọi bài toán con.

Nếu phép thế không khép kín, hãy kiểm tra phần dư và tăng cường giả thuyết bằng một hạng phù hợp. Nếu truy hồi có nhiều kích thước con, dùng quy nạp mạnh để bao phủ mọi trường hợp nhỏ hơn. Cuối cùng, chỉ kết luận \(\Theta\) khi đã chứng minh riêng cả cận trên và cận dưới.
