# Thêm số hạng hiệu chỉnh để tránh phép thế không khép kín

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Ta cũng xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Giải truy hồi**. Phương pháp thế (substitution method) chứng minh một cận bằng quy nạp: ta đoán dạng nghiệm, giả sử mệnh đề đúng với các bài toán nhỏ hơn, thay giả thuyết vào truy hồi rồi chứng minh kết quả cho n. Đôi khi dạng nghiệm tiệm cận ta đoán là đúng, nhưng phép thế trực tiếp không khép kín. Sau khi thay giả thuyết, vế phải còn dư một hạng tử hoặc điều kiện cơ sở không thỏa.

Cách xử lý là **tăng cường giả thuyết quy nạp bằng một số hạng hiệu chỉnh**. Ta thêm một hạng tử cấp thấp hơn, một hằng số cộng hoặc trừ, hay một biểu thức khác phù hợp với phần dư. Mục tiêu không phải thay đổi bậc nghiệm, mà là tạo đủ khoảng trống đại số để chứng minh quy nạp chạy được.

## 1. Ôn lại phương pháp thế

Xét một truy hồi mô tả thời gian của thuật toán:

\[
T(n)=aT(n/b)+f(n)
\]

với a và b là các hằng số phù hợp, cùng điều kiện cơ sở tại các kích thước nhỏ.

Phương pháp thế thường gồm các bước:

1. Dự đoán một cận, chẳng hạn \(T(n)=O(g(n))\).
2. Viết giả thuyết quy nạp đủ mạnh cho mọi kích thước nhỏ hơn n.
3. Thay giả thuyết vào các lời gọi con trong truy hồi.
4. Rút gọn và kiểm tra xem có suy ra được cận mong muốn ở kích thước n hay không.
5. Chọn hằng số và kiểm tra riêng các trường hợp cơ sở.

Ví dụ, để chứng minh \(T(n)=O(n)\), ta có thể thử giả thuyết:

\[
T(n)\leq cn
\]

với một hằng số c dương. Nhưng việc đoán đúng bậc \(n\) chưa bảo đảm bất đẳng thức quy nạp sẽ tự khép kín. Khi thay vào truy hồi, ta phải kiểm tra từng hạng tử, kể cả chi phí cục bộ.

### 1.1. “Không khép kín” có nghĩa gì?

Giả sử truy hồi có dạng:

\[
T(n)=2T(n/2)+1
\]

và ta thử \(T(n)\leq cn\). Nếu giả sử cận đúng cho n/2, ta nhận được:

\[
\begin{aligned}
T(n)
&\leq 2c(n/2)+1\\
&=cn+1
\end{aligned}
\]

Kết quả là \(cn+1\), lớn hơn cận cần chứng minh \(cn\). Phép thế trực tiếp không chứng minh được giả thuyết.

Điều đó không có nghĩa \(O(n)\) là kết luận sai. Nó chỉ cho biết giả thuyết \(T(n)\leq cn\) chưa đủ mạnh để dùng trong bước quy nạp này. Ta cần sửa dạng giả thuyết sao cho phần dư được hấp thụ.

### 1.2. Phần dư sau khi thế là manh mối chọn hiệu chỉnh

Khi thay giả thuyết vào truy hồi, hãy giữ lại phần chênh lệch giữa vế phải và cận mong muốn.

Nếu mục tiêu là chứng minh \(T(n)\leq F(n)\), phần dư có thể viết:

\[
R(n)=\sum_i F(n_i)+f(n)-F(n)
\]

Nếu \(R(n)\leq 0\), phép thế đã khép kín. Nếu \(R(n)>0\), cần điều chỉnh F hoặc bổ sung một hạng tử vào giả thuyết để xử lý phần dư.

Phần dư có thể là:

- Một hằng số, như \(+1\).
- Một hạng tử tuyến tính, như \(+n\).
- Một hạng tử do làm tròn, như một hằng số bị cộng thêm ở mỗi mức.
- Một sai lệch ở điều kiện cơ sở.
- Một hạng tử phụ thuộc logarit hoặc một tham số khác.

Không nên chọn số hạng hiệu chỉnh tùy ý. Hãy chọn nó từ chính bất đẳng thức còn thiếu.

## 2. Ví dụ 1: truy hồi tuyến tính với chi phí cộng hằng số

Xét truy hồi:

\[
T(n)=2T(n/2)+1,\qquad T(1)=1
\]

Giả sử n là lũy thừa của hai để các phép chia đôi là nguyên. Cây đệ quy có n lá, và mỗi nút trong thêm một đơn vị chi phí. Nghiệm có bậc tuyến tính. Ta muốn chứng minh một cận tuyến tính bằng phương pháp thế.

### 2.1. Thử giả thuyết đơn giản

Đặt giả thuyết:

\[
T(n)\leq cn
\]

với c là hằng số dương. Theo giả thuyết quy nạp:

\[
\begin{aligned}
T(n)
&=2T(n/2)+1\\
&\leq 2c(n/2)+1\\
&=cn+1
\end{aligned}
\]

Ta không thể kết luận \(T(n)\leq cn\). Phần dư \(+1\) vẫn còn sau khi hai hạng tử tuyến tính của các lời gọi con cộng lại đúng bằng cn.

Tăng c lên không giải quyết được vấn đề: với bất kỳ c nào, phép thế vẫn tạo ra \(cn+1\), chứ không phải cn. Đây là dấu hiệu cần thay đổi dạng giả thuyết.

### 2.2. Thêm một số hạng hiệu chỉnh âm

Ta thử giả thuyết mạnh hơn về cấu trúc:

\[
T(n)\leq cn-d
\]

trong đó d là hằng số dương. Hạng tử \(-d\) làm cho giả thuyết chặt hơn so với cn, nhưng khi thay vào truy hồi, nó xuất hiện hai lần ở hai lời gọi con:

\[
\begin{aligned}
T(n)
&=2T(n/2)+1\\
&\leq 2\left(c\frac n2-d\right)+1\\
&=cn-2d+1
\end{aligned}
\]

Để suy ra:

\[
T(n)\leq cn-d
\]

ta chỉ cần:

\[
cn-2d+1\leq cn-d
\]

hay:

\[
d\geq 1
\]

Chọn \(d=1\). Điều kiện cơ sở là:

\[
T(1)=1\leq c-1
\]

nên chọn \(c\geq 2\). Với \(c=2,d=1\), giả thuyết trở thành:

\[
T(n)\leq 2n-1
\]

Bất đẳng thức quy nạp khép kín:

\[
2\left(2\frac n2-1\right)+1=2n-1
\]

Do đó \(T(n)\leq 2n-1\) với mọi n là lũy thừa của hai. Suy ra:

\[
T(n)=O(n)
\]

Thực tế, truy hồi này có nghiệm chính xác \(T(n)=2n-1\), nhưng để chứng minh bậc tiệm cận ta chỉ cần cận tuyến tính.

### 2.3. Vì sao hiệu chỉnh âm vẫn là một giả thuyết mạnh hơn?

Ta đang chứng minh cận trên. Phát biểu \(T(n)\leq cn-d\) mạnh hơn \(T(n)\leq cn\), vì vế phải nhỏ hơn. Một giả thuyết mạnh hơn có vẻ khó chứng minh hơn, nhưng nó có cấu trúc phù hợp với truy hồi: hai hạng tử hiệu chỉnh ở con cộng lại thành \(-2d\), đủ hấp thụ chi phí \(+1\) tại nút cha.

Đây là điểm cốt lõi của phép thế tăng cường. Ta không chỉ thêm một số hạng để làm biểu thức dài hơn; ta chọn hạng tử có cách biến đổi dưới truy hồi giúp bất đẳng thức khép kín.

## 3. Ví dụ 2: truy hồi \(n\log n\) và số hạng tuyến tính hiệu chỉnh

Xét truy hồi:

\[
T(n)=2T(n/2)+n,\qquad T(1)=1
\]

với n là lũy thừa của hai. Cây đệ quy cho thấy mỗi mức có tổng chi phí tuyến tính và có \(\log_2 n\) mức, nên ta dự đoán:

\[
T(n)=\Theta(n\log n)
\]

Ta sẽ chứng minh cận trên bằng phương pháp thế.

### 3.1. Thử dạng \(T(n)\leq cn\log_2 n\)

Giả sử:

\[
T(n/2)\leq c\frac n2\log_2(n/2)
\]

Thay vào truy hồi:

\[
\begin{aligned}
T(n)
&\leq 2c\frac n2\log_2(n/2)+n\\
&=cn(\log_2 n-1)+n\\
&=cn\log_2 n+(1-c)n
\end{aligned}
\]

Nếu \(c\geq 1\), hạng tử \((1-c)n\) không dương. Với n lớn hơn 1, bất đẳng thức có vẻ khép kín.

Tuy nhiên, tại điều kiện cơ sở n = 1:

\[
c\cdot 1\cdot\log_2 1=0
\]

trong khi \(T(1)=1\). Giả thuyết \(T(n)\leq cn\log_2 n\) không đúng ở cơ sở, dù phần quy nạp cho các kích thước lớn có thể hoạt động.

Ta cần một hạng tử hiệu chỉnh để bao phủ giá trị cơ sở.

### 3.2. Thêm số hạng tuyến tính \(dn\)

Thử giả thuyết:

\[
T(n)\leq cn\log_2 n+dn
\]

với c và d là các hằng số dương.

Ở kích thước n/2:

\[
T(n/2)\leq
c\frac n2\log_2(n/2)+d\frac n2
\]

Thay vào truy hồi:

\[
\begin{aligned}
T(n)
&\leq 2\left(
c\frac n2\log_2(n/2)+d\frac n2
\right)+n\\
&=cn(\log_2 n-1)+dn+n\\
&=cn\log_2 n+dn+(1-c)n
\end{aligned}
\]

Nếu chọn \(c\geq 1\), ta có:

\[
cn\log_2 n+dn+(1-c)n
\leq cn\log_2 n+dn
\]

Phép quy nạp đã khép kín.

Tại n = 1, điều kiện cơ sở yêu cầu:

\[
1=T(1)\leq d
\]

Chọn \(d\geq 1\), chẳng hạn d = 1, và c = 1. Ta thu được:

\[
T(n)\leq n\log_2 n+n
\]

Vì \(n\log n+n=O(n\log n)\) với n đủ lớn:

\[
T(n)=O(n\log n)
\]

Cận dưới có thể chứng minh bằng cây đệ quy hoặc phép thế theo chiều ngược lại. Do đó:

\[
T(n)=\Theta(n\log n)
\]

### 3.3. Vai trò của số hạng hiệu chỉnh

Số hạng \(dn\) có hai vai trò:

- Nó làm cho giả thuyết đúng tại điều kiện cơ sở, vì \(n\log n\) bằng 0 tại n = 1.
- Khi thay vào hai lời gọi con, \(2\cdot d(n/2)=dn\), nên nó được bảo toàn qua phép chia đôi.

Trong ví dụ này, hạng tử tuyến tính không làm thay đổi bậc tăng trưởng chính \(n\log n\). Nó chỉ tạo đủ độ linh hoạt để chứng minh.

## 4. Một công thức tổng quát để chọn số hạng hiệu chỉnh

Giả sử muốn chứng minh cận trên:

\[
T(n)\leq F(n)
\]

với truy hồi:

\[
T(n)=\sum_{i=1}^{k}T(n_i)+f(n)
\]

Nếu phép thế trực tiếp tạo ra:

\[
\sum_iF(n_i)+f(n)=F(n)+R(n)
\]

thì:

- Nếu \(R(n)\leq 0\), cận đã khép kín.
- Nếu \(R(n)>0\), giả thuyết hiện tại chưa đủ để chứng minh.

Ta có thể thay F bằng một dạng có hiệu chỉnh \(H(n)\):

\[
T(n)\leq F(n)+H(n)
\]

Điều kiện quy nạp trở thành:

\[
\sum_i[F(n_i)+H(n_i)]+f(n)
\leq F(n)+H(n)
\]

Hay:

\[
R(n)+\sum_iH(n_i)\leq H(n)
\]

Đây là bất đẳng thức cần giải khi chọn H. Ta muốn H đủ lớn hoặc có dấu phù hợp để hấp thụ phần dư, đồng thời vẫn giữ:

\[
F(n)+H(n)=O(F(n))
\]

nếu mục tiêu ban đầu là cận O(F(n)).

Đối với cận dưới, chiều bất đẳng thức đảo ngược. Ta cần chọn hiệu chỉnh để phần dư không làm mất điều kiện \(T(n)\geq F(n)\).

### 4.1. Không phải lúc nào cũng thêm một hạng tử dương

Từ hai ví dụ:

- \(T(n)=2T(n/2)+1\): cận tuyến tính \(cn\) thiếu khoảng trống ở mỗi nút. Hạng tử hiệu chỉnh \(-d\) làm hai lời gọi con có tổng hiệu chỉnh \(-2d\), đủ hấp thụ +1.
- \(T(n)=2T(n/2)+n\): dạng \(cn\log n\) có khoảng trống trong bước quy nạp, nhưng không bao phủ điều kiện cơ sở. Hạng tử \(+dn\) giải quyết vấn đề đó.

Vì vậy, “thêm số hạng hiệu chỉnh” không có nghĩa lúc nào cũng cộng một hạng tử dương. Dấu và dạng của hạng tử phụ thuộc vào bất đẳng thức cần chứng minh.

### 4.2. Chọn hạng tử theo phần dư

Một số gợi ý thường gặp:

| Phần dư hoặc trở ngại | Dạng hiệu chỉnh có thể thử |
|---|---|
| Một hằng số \(+c_0\) ở mỗi nút | Hằng số cộng hoặc trừ, tùy cận và số nhánh |
| Điều kiện cơ sở không được bao phủ | \(+d\), \(+dn\) hoặc một hạng tử đủ lớn tại kích thước nhỏ |
| Sai lệch tuyến tính | \(dn\) hoặc hiệu chỉnh tuyến tính phù hợp |
| Sai lệch logarit | \(d\log n\), \(dn\log n\) hoặc một hạng tử tương ứng |
| Sai lệch do làm tròn | Hằng số hoặc hạng tử thấp hơn có thể chặn sai số tích lũy |

Bảng chỉ là hướng tìm kiếm. Phải thay dạng ứng viên vào truy hồi và giải bất đẳng thức để xác nhận.

## 5. Tăng cường giả thuyết bằng một hạng tử bậc thấp hơn

Một dạng phổ biến là nghiệm chính có dạng \(n\log n\), nhưng phép thế cần một thành phần tuyến tính. Ta thử:

\[
F(n)=cn\log n+dn
\]

Vì \(n=O(n\log n)\) khi n đủ lớn, hạng tử dn không làm thay đổi bậc tiệm cận. Nó chỉ đóng vai trò hiệu chỉnh.

Tương tự, nếu nghiệm chính là \(n^2\), có thể thử một dạng:

\[
F(n)=cn^2+dn
\]

hoặc:

\[
F(n)=cn^2+dn+e
\]

Tùy truy hồi, các hạng tử bậc thấp có thể giúp xử lý phần dư và điều kiện cơ sở.

Tuy nhiên, không nên thêm tùy tiện một hạng tử lớn hơn hoặc cùng bậc nhưng không kiểm soát. Nếu mục tiêu là chứng minh \(O(n^2)\), một giả thuyết \(cn^3\) có thể đúng nhưng không chứng minh được cận mong muốn. Hạng tử hiệu chỉnh cần thỏa hai điều kiện:

1. Nó làm cho bất đẳng thức quy nạp khép kín.
2. Nó không làm thay đổi bậc tăng trưởng mà ta muốn chứng minh.

## 6. Ví dụ 3: truy hồi giảm một đơn vị và hiệu chỉnh hằng số

Xét:

\[
T(n)=T(n-1)+n,\qquad T(1)=1
\]

Ta dự đoán nghiệm là \(\Theta(n^2)\), vì tổng chi phí qua các mức là:

\[
2+3+\cdots+n=\Theta(n^2)
\]

Thử chứng minh cận trên \(T(n)\leq cn^2\):

\[
\begin{aligned}
T(n)
&=T(n-1)+n\\
&\leq c(n-1)^2+n\\
&=cn^2-2cn+c+n
\end{aligned}
\]

Muốn vế phải không vượt \(cn^2\), cần:

\[
-2cn+c+n\leq 0
\]

Điều kiện này tương đương:

\[
(2c-1)n\geq c
\]

Với c đủ lớn, bất đẳng thức đúng cho n đủ lớn. Nhưng ta vẫn cần kiểm tra các giá trị cơ sở.

Nếu muốn một dạng chặt hơn, ta có thể đoán:

\[
T(n)\leq cn^2+dn
\]

Thay vào:

\[
\begin{aligned}
T(n)
&\leq c(n-1)^2+d(n-1)+n\\
&=cn^2+dn+(-2c+1)n+(c-d)
\end{aligned}
\]

Để vế phải không vượt \(cn^2+dn\), cần:

\[
(-2c+1)n+(c-d)\leq 0
\]

Chọn c đủ lớn và d phù hợp để bất đẳng thức đúng trên miền n cần xét; sau đó chọn c, d đủ lớn để bao phủ các điều kiện cơ sở. Trong ví dụ này, \(cn^2\) đơn giản đã có thể đủ, nhưng dạng hiệu chỉnh cho thấy cách xử lý khi một hạng tử bậc thấp còn xuất hiện.

Có thể giải chính xác bằng khai triển:

\[
T(n)=1+\sum_{i=2}^{n}i
=\frac{n(n+1)}2
\]

nên \(T(n)=\Theta(n^2)\).

Ví dụ này cũng nhắc rằng không phải truy hồi nào cũng cần hiệu chỉnh. Chỉ dùng khi phép thế trực tiếp chưa chứng minh được cận hoặc giả thuyết chưa bao phủ điều kiện cơ sở.

## 7. Xử lý điều kiện cơ sở và nhiều kích thước nhỏ

Một chứng minh quy nạp thường bị hỏng ở điều kiện cơ sở dù bước quy nạp đã đúng. Điều này thường xảy ra khi dạng ứng viên bằng 0 hoặc quá nhỏ ở n = 1.

Ví dụ:

\[
T(n)=2T(n/2)+n
\]

và ứng viên \(cn\log n\) bằng 0 tại n = 1. Ta có thể:

- Thêm \(dn\), như ví dụ trước.
- Bắt đầu chứng minh từ n đủ lớn rồi kiểm tra riêng một số hữu hạn kích thước nhỏ.
- Dùng \(\log(n+1)\) thay cho \(\log n\) nếu dạng đó thuận tiện và tương đương tiệm cận.

Cần kiểm tra tất cả kích thước thuộc miền cơ sở của truy hồi. Nếu truy hồi chỉ áp dụng khi n lớn hơn một ngưỡng n₀, có thể cần xác minh các giá trị từ 1 đến n₀ riêng.

### 7.1. Dùng logarit có dịch chuyển

Một dạng khác là:

\[
T(n)\leq cn\log(n+1)
\]

Với n = 1, vế phải là \(c\log 2\), dương và có thể bao phủ giá trị cơ sở nếu chọn c phù hợp. Tuy nhiên, khi thế vào truy hồi, cần kiểm tra bất đẳng thức với \(\log(n/2+1)\), không được tự động dùng đẳng thức của \(\log(n/2)\).

Dạng dịch chuyển có thể tiện cho điều kiện cơ sở, nhưng không thay thế bước kiểm tra quy nạp.

### 7.2. Cơ số logarit và miền xác định

Trong các ví dụ chia đôi, dùng \(\log_2 n\) giúp biểu diễn chính xác số mức. Nếu đổi sang logarit cơ số khác lớn hơn 1, kết quả chỉ thay đổi hằng số nhân. Nhưng tại điều kiện cơ sở, giá trị số học có thể khác; hãy giữ nhất quán trong toàn bộ chứng minh.

Nếu n không phải lũy thừa của hai, truy hồi thường có floor hoặc ceiling. Có thể chứng minh trên n là lũy thừa của hai trước để hiểu ý tưởng, sau đó xử lý làm tròn bằng cận phù hợp hoặc mở rộng giả thuyết cho mọi n.

## 8. Số hạng hiệu chỉnh trong chứng minh cận dưới

Phương pháp thế cũng dùng để chứng minh cận dưới. Khi muốn chứng minh:

\[
T(n)\geq G(n)
\]

ta giả sử cận dưới đúng cho các bài toán con rồi thay vào truy hồi. Nếu phần dư làm vế phải thấp hơn G(n), giả thuyết chưa đủ mạnh.

Ví dụ với:

\[
T(n)=2T(n/2)+1
\]

ta có thể thử:

\[
T(n)\geq cn-d
\]

Thay vào:

\[
\begin{aligned}
T(n)
&\geq 2\left(c\frac n2-d\right)+1\\
&=cn-2d+1
\end{aligned}
\]

Muốn suy ra \(T(n)\geq cn-d\), cần:

\[
cn-2d+1\geq cn-d
\]

hay \(d\leq 1\). Chọn d = 1 và c phù hợp với điều kiện cơ sở. Với \(T(1)=1\), chọn c = 2 cho ta cận \(T(n)\geq 2n-1\), đúng với nghiệm chính xác.

Trong chứng minh cận dưới, hạng tử hiệu chỉnh cũng có thể mang dấu âm. Điều quan trọng là chiều bất đẳng thức và phần dư sau phép thế.

## 9. Khi nào nên dùng phép thế tăng cường?

Phép thế tăng cường đặc biệt hữu ích khi:

- Cây đệ quy hoặc định lý Master đã gợi ý bậc nghiệm, nhưng chứng minh quy nạp trực tiếp bị vướng một hạng tử phụ.
- Giả thuyết đúng về tiệm cận nhưng không đúng tại điều kiện cơ sở.
- Một hằng số cộng ở mỗi lời gọi không được hấp thụ bởi cận đang thử.
- Floor, ceiling hoặc các hạng tử thấp hơn tạo ra phần dư cần chặn.
- Muốn chứng minh một cận chặt hơn thay vì chỉ dùng một cận lỏng.

Nó cũng là cách kiểm tra chất lượng của dự đoán. Nếu không tìm được hạng tử hiệu chỉnh hợp lý, có thể dạng nghiệm ban đầu sai, truy hồi chưa tính đủ chi phí cục bộ hoặc giả thuyết đang dùng thiếu một tham số.

### 9.1. Khi nào không cần hiệu chỉnh?

Nếu phép thế trực tiếp đã khép kín và điều kiện cơ sở đúng, không cần thêm hạng tử. Ví dụ, với một truy hồi mà cận \(cn\) tạo ra đủ khoảng trống để hấp thụ chi phí cục bộ, giả thuyết đơn giản là tốt nhất.

Hiệu chỉnh làm chứng minh dài hơn và có thể khiến việc chọn hằng số phức tạp. Chỉ thêm khi có một trở ngại cụ thể cần giải quyết.

## 10. Một quy trình thực hành để tìm hạng tử hiệu chỉnh

Khi phép thế không khép kín, hãy làm theo các bước sau:

1. **Viết lại truy hồi đầy đủ:** nêu rõ kích thước con, chi phí cục bộ và điều kiện cơ sở.
2. **Ghi giả thuyết ban đầu:** ví dụ \(T(n)\leq cn\), \(T(n)\leq cn\log n\) hoặc \(T(n)\geq cn^2\).
3. **Thế từng lời gọi con:** không bỏ qua số hạng cộng thêm.
4. **Thu gọn phần dư:** viết biểu thức sau thế thành cận mục tiêu cộng hoặc trừ một phần dư.
5. **Phân loại trở ngại:** phần dư là hằng số, tuyến tính, logarit, do làm tròn hay do điều kiện cơ sở?
6. **Chọn dạng hiệu chỉnh:** thử \(+d\), \(-d\), \(+dn\), \(+d\log n\) hoặc dạng phù hợp với phần dư.
7. **Giải điều kiện cho các hằng số:** xác định c, d và các hằng số khác cần thỏa bất đẳng thức.
8. **Kiểm tra điều kiện cơ sở:** kiểm tra mọi kích thước nhỏ nơi truy hồi chưa áp dụng.
9. **Xác nhận bậc tiệm cận:** chứng minh hạng tử hiệu chỉnh là bậc thấp hơn hoặc bị chặn bởi hàm chính.
10. **Kết luận đúng phạm vi:** nêu rõ cận trên, cận dưới hay cận chặt và giả định về miền n.

Một mẫu trình bày gọn:

- Dự đoán \(T(n)=O(g(n))\).
- Phép thế trực tiếp còn dư \(R(n)\).
- Chọn giả thuyết tăng cường \(T(n)\leq cg(n)+h(n)\).
- Chứng minh \(R(n)+\sum_i h(n_i)\leq h(n)\).
- Chọn hằng số để điều kiện cơ sở đúng.
- Kết luận \(T(n)=O(g(n))\) nếu \(h(n)=O(g(n))\).

## 11. Những lỗi thường gặp

**Tăng hằng số c nhưng không thay đổi dạng giả thuyết.** Nếu phần dư luôn là +1 sau khi các hạng tử cn triệt tiêu, tăng c không làm mất số hạng +1. Cần thêm một cấu trúc hiệu chỉnh phù hợp.

**Chỉ kiểm tra bước quy nạp mà quên điều kiện cơ sở.** Một cận có thể đúng cho n đủ lớn nhưng không đúng tại n = 1. Hãy thêm hạng tử hoặc kiểm tra riêng miền cơ sở.

**Thêm hạng tử hiệu chỉnh quá lớn.** Nếu mục tiêu là \(O(n\log n)\), thêm \(n^2\) có thể làm bất đẳng thức dễ đúng nhưng không chứng minh được cận mong muốn.

**Chọn dấu hiệu chỉnh không phù hợp.** Cận trên và cận dưới có chiều bất đẳng thức ngược nhau. Hãy suy ra dấu từ phần dư thay vì đoán.

**Không kiểm tra hiệu chỉnh qua các lời gọi con.** Hạng tử \(dn\) có thể được bảo toàn khi chia đôi, nhưng một hằng số d có thể được nhân với số nhánh. Cần tính tổng hiệu chỉnh của tất cả lời gọi con.

**Nhầm cận tiệm cận với đẳng thức chính xác.** Hạng tử hiệu chỉnh có thể giúp chứng minh một bất đẳng thức; không có nghĩa nghiệm chính xác bằng biểu thức giả thuyết.

**Bỏ qua floor và ceiling.** Với kích thước không chia hết, cần chặn các bài toán con và phần dư làm tròn. Không thể thay mọi \(\lfloor n/2\rfloor\) bằng n/2 trong chứng minh chính xác mà không giải thích.

**Kết luận Θ chỉ từ một phía.** Chứng minh cận trên bằng phép thế chưa đủ để kết luận \(\Theta\). Cần thêm cận dưới.

**Không nêu miền kích thước.** Nếu chứng minh chỉ áp dụng cho n là lũy thừa của hai, hãy nói rõ hoặc mở rộng lập luận cho mọi n.

## 12. Bài tập tự kiểm tra

**Bài 1.** Với \(T(n)=2T(n/2)+1\), vì sao giả thuyết \(T(n)\leq cn\) không khép kín? Hãy tìm một hạng tử hiệu chỉnh để chứng minh cận tuyến tính.

**Bài 2.** Với \(T(n)=2T(n/2)+n\), \(T(1)=1\), vì sao giả thuyết \(T(n)\leq cn\log_2 n\) gặp vấn đề tại điều kiện cơ sở? Hãy tăng cường giả thuyết.

**Bài 3.** Khi muốn chứng minh \(T(n)\leq F(n)+H(n)\), hãy viết bất đẳng thức cần thỏa cho H(n) theo phần dư R(n).

**Bài 4.** Vì sao tăng c trong giả thuyết \(T(n)\leq cn\) không giải quyết được phần dư +1 của truy hồi \(2T(n/2)+1\)?

**Bài 5.** Nếu giả thuyết cận trên đã đúng với mọi n lớn hơn n₀ nhưng không đúng với các n nhỏ hơn, có thể xử lý thế nào?

**Bài 6.** Một giả thuyết thêm hạng tử \(n^2\) giúp chứng minh một cận cho truy hồi có nghiệm thực tế \(n\log n\). Vì sao điều đó chưa đủ để kết luận \(O(n\log n)\)?

**Bài 7.** Trong truy hồi có a lời gọi con, hạng tử hiệu chỉnh hằng số d xuất hiện bao nhiêu lần sau khi thay giả thuyết? Vì sao phải tính hệ số này?

### Gợi ý đáp án

1. Thế \(T(n/2)\leq cn/2\) cho kết quả \(T(n)\leq cn+1\), không suy ra cn. Thử \(T(n)\leq cn-d\); phép thế cho \(cn-2d+1\), nên chọn d ≥ 1. Với \(T(1)=1\), chọn d = 1 và c ≥ 2.
2. Vì \(\log_2 1=0\), vế phải tại n = 1 bằng 0 trong khi T(1)=1. Dùng \(T(n)\leq cn\log_2 n+dn\), chọn c ≥ 1 và d ≥ 1.
3. Nếu phần dư của F là \(R(n)\), cần \(R(n)+\sum_i H(n_i)\leq H(n)\) để cận trên khép kín.
4. Sau thế, hai phần cn/2 cộng lại đúng cn với mọi c; số hạng +1 vẫn còn. Tăng c không tạo khoảng trống.
5. Chọn ngưỡng n₀ đủ lớn để bước quy nạp đúng, rồi kiểm tra trực tiếp hữu hạn trường hợp cơ sở từ miền nhỏ đến n₀.
6. Vì \(n^2\) lớn hơn \(n\log n\) về tiệm cận. Chứng minh \(T(n)=O(n^2)\) không chứng minh được cận chặt hơn \(O(n\log n)\).
7. Có a lời gọi con thì hạng tử d xuất hiện a lần, tổng là ad. Hệ số này quyết định hiệu chỉnh có được khuếch đại, triệt tiêu hay đủ hấp thụ chi phí tại nút cha.

## Kết luận

Phép thế không khép kín thường cho thấy giả thuyết quy nạp còn thiếu một hạng tử để xử lý phần dư hoặc điều kiện cơ sở. Ta có thể tăng cường giả thuyết bằng một số hạng hiệu chỉnh như \(-d\), \(+dn\) hoặc một biểu thức khác được chọn từ bất đẳng thức sau khi thế.

Hãy xác định phần dư, chọn dạng hiệu chỉnh phù hợp với số nhánh và kích thước bài toán con, giải điều kiện cho các hằng số rồi kiểm tra điều kiện cơ sở. Hạng tử bổ sung phải giúp chứng minh khép kín mà vẫn giữ nguyên bậc tiệm cận cần tìm. Cách làm này biến một dự đoán đúng nhưng khó chứng minh thành một lập luận quy nạp rõ ràng và kiểm tra được.
