# Lỗi thường gặp khi chọn giả thiết hoặc bước cơ sở

Chứng minh quy nạp toán học thường có cấu trúc ngắn: chứng minh mệnh đề đúng ở bước đầu, sau đó chứng minh mỗi khi mệnh đề đúng tại một chỉ số thì nó cũng đúng ở chỉ số kế tiếp. Tuy nhiên, một bài chứng minh có thể sai dù hình thức trông rất giống quy nạp chuẩn. Nguyên nhân thường nằm ở việc chọn sai miền chỉ số, thiếu bước cơ sở, đặt giả thiết quy nạp quá yếu, dùng bước quy nạp ngoài phạm vi đã chứng minh hoặc biến đổi đại số không hợp lệ.

Các lỗi này có ý nghĩa trực tiếp trong khoa học máy tính. Chứng minh độ đúng của thuật toán đệ quy, chứng minh công thức truy hồi, phân tích cấu trúc cây và thiết lập bất biến vòng lặp đều cần xác định đúng trạng thái ban đầu và quan hệ chuyển trạng thái. Một sai lệch ở bước cơ sở có thể làm toàn bộ lập luận mất hiệu lực; một giả thiết không đủ mạnh có thể khiến bước quy nạp không thể hoàn tất.

Bài học thuộc chương Quy nạp và bất biến của COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS. Mục tiêu là rèn khả năng chẩn đoán và sửa một chứng minh, đồng thời phân biệt quy nạp thường, quy nạp mạnh, quy nạp cấu trúc và bất biến vòng lặp.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định chính xác miền chỉ số mà một mệnh đề cần được chứng minh.
- Chọn bước cơ sở phù hợp với miền và công thức truy hồi.
- Nhận ra trường hợp cần nhiều bước cơ sở.
- Phân biệt giả thiết quy nạp đúng nhưng quá yếu với giả thiết đủ mạnh.
- Chọn quy nạp thường, quy nạp mạnh hoặc quy nạp cấu trúc đúng tình huống.
- Phát hiện bước nhảy chỉ chứng minh một lớp chỉ số hoặc một phần dư modulo.
- Tránh lập luận vòng quanh và phép biến đổi đại số không tương đương.
- Thiết lập bất biến vòng lặp đúng tại thời điểm kiểm tra.
- Sửa chứng minh sai bằng cách điều chỉnh miền, cơ sở hoặc giả thiết.
- Tự kiểm tra tính đầy đủ của một chứng minh quy nạp.

## 1. Cấu trúc chuẩn của chứng minh quy nạp

### 1.1. Mệnh đề và miền chỉ số

Giả sử cần chứng minh mệnh đề \(P(n)\) đúng với mọi số nguyên \(n\geq n_0\). Một chứng minh quy nạp thường có hai phần:

**Bước cơ sở:** chứng minh:

\[
P(n_0)
\]

**Bước quy nạp:** với một số nguyên k bất kỳ thỏa \(k\geq n_0\), chứng minh:

\[
P(k)\Longrightarrow P(k+1)
\]

Kết hợp hai phần, suy ra \(P(n)\) đúng với mọi \(n\geq n_0\).

Điều kiện \(k\geq n_0\) trong bước quy nạp là thiết yếu. Ta không được sử dụng công thức hoặc giả thiết ở những chỉ số mà chúng chưa được định nghĩa hay chưa được chứng minh.

### 1.2. Mệnh đề cần chứng minh phải được viết rõ

Trước khi bắt đầu, hãy xác định:

- \(P(n)\) nói điều gì?
- n thuộc tập nào: số tự nhiên, số nguyên, số dương hay một tập có thứ tự khác?
- Chỉ số bắt đầu là \(0\), \(1\), \(2\) hay một giá trị khác?
- Mệnh đề đúng với mọi n trong miền hay chỉ với n thuộc một lớp, chẳng hạn số chẵn?

Không nên bắt đầu bằng câu “ta dùng quy nạp” khi chưa xác định miền. Một chứng minh có thể đúng cho \(n\geq3\) nhưng không chứng minh được kết luận cho \(n\geq1\).

### 1.3. Ví dụ mẫu: tổng các số tự nhiên đầu tiên

Chứng minh:

\[
1+2+\cdots+n=\frac{n(n+1)}2
\quad\text{với mọi }n\geq1.
\]

Đặt \(P(n)\) là đẳng thức trên.

**Bước cơ sở:** với n = 1:

\[
1=\frac{1(1+1)}2=1
\]

Vậy \(P(1)\) đúng.

**Bước quy nạp:** giả sử \(P(k)\) đúng:

\[
1+2+\cdots+k=\frac{k(k+1)}2
\]

Khi đó:

\[
\begin{aligned}
1+2+\cdots+k+(k+1)
&=\frac{k(k+1)}2+(k+1)\\
&=\frac{(k+1)(k+2)}2
\end{aligned}
\]

Đây chính là \(P(k+1)\). Suy ra công thức đúng với mọi \(n\geq1\).

Ví dụ này minh họa đủ ba yếu tố: mệnh đề rõ ràng, cơ sở khớp chỉ số bắt đầu và bước quy nạp dùng đúng giả thiết \(P(k)\).

## 2. Lỗi chọn sai miền chỉ số

### 2.1. Dùng bước cơ sở không khớp miền

Nếu đề bài yêu cầu chứng minh \(P(n)\) với mọi \(n\geq2\), việc chỉ kiểm tra \(P(1)\) không chứng minh được mệnh đề ở điểm bắt đầu của miền. Ngược lại, nếu miền bắt đầu từ n = 0, kiểm tra \(P(1)\) rồi áp dụng bước \(P(k)\Rightarrow P(k+1)\) cho \(k\geq1\) sẽ bỏ sót \(P(0)\).

Quy tắc: bước cơ sở phải bao phủ đúng điểm đầu tiên mà kết luận yêu cầu. Nếu có nhiều điểm khởi đầu, phải kiểm tra tất cả.

### 2.2. Mệnh đề chỉ đúng từ một ngưỡng trở đi

Xét mệnh đề:

\[
P(n):\quad 2^n>n^2
\]

Mệnh đề này không đúng với mọi \(n\geq1\): tại n = 2, ta có \(4=4\); tại n = 3, \(8<9\); tại n = 4, \(16=16\). Mệnh đề cũng đúng riêng tại n = 1, nhưng n = 5 là ngưỡng từ đó trở đi nó đúng với mọi chỉ số.

Muốn chứng minh kết luận đúng với mọi \(n\geq5\), chọn cơ sở \(P(5)\):

\[
2^5=32>25=5^2
\]

Giả sử \(P(k)\) đúng với \(k\geq5\), tức \(2^k>k^2\). Khi đó:

\[
2^{k+1}=2\cdot2^k>2k^2
\]

Vì:

\[
2k^2-(k+1)^2=k^2-2k-1>0
\quad\text{với }k\geq5,
\]

nên \(2^{k+1}>(k+1)^2\). Bước quy nạp hoàn tất.

Nếu giữ nguyên phát biểu “với mọi \(n\geq1\)” thì không thể sửa chứng minh bằng cách chọn cơ sở n = 5; phải sửa cả kết luận hoặc tìm một mệnh đề đúng khác.

### 2.3. Nhầm số tự nhiên bắt đầu từ 0 hay 1

Một số tài liệu định nghĩa:

\[
\mathbb N=\{0,1,2,\ldots\}
\]

trong khi tài liệu khác dùng \(\mathbb N=\{1,2,3,\ldots\}\). Vì vậy, nên ghi miền cụ thể thay vì dựa vào ký hiệu \(\mathbb N\) khi chỉ số bắt đầu có ảnh hưởng đến chứng minh.

Với dãy truy hồi \(a_0=1\), cơ sở tự nhiên là n = 0. Nếu đề bài dùng dãy \(a_1=1\), cơ sở là n = 1. Không thể tự đổi quy ước giữa chừng.

### 2.4. Lỗi dùng công thức ngoài miền xác định

Giả sử \(a_n\) chỉ được định nghĩa cho \(n\geq1\). Khi viết bước quy nạp có \(a_{k-1}\), ta phải bảo đảm \(k-1\geq1\), tức \(k\geq2\). Nếu bước cơ sở chỉ là \(P(1)\), bước chuyển có thể chưa hợp lệ ở k = 1.

Hãy kiểm tra mọi chỉ số xuất hiện trong công thức truy hồi, không chỉ chỉ số của \(P(k)\).

## 3. Lỗi thiếu bước cơ sở hoặc thiếu các cơ sở cần thiết

### 3.1. Chỉ viết bước quy nạp

Mệnh đề:

\[
P(n):\quad n^2+n+41\text{ là số nguyên tố}
\]

không đúng với mọi số nguyên dương n. Chẳng hạn, tại n = 40:

\[
40^2+40+41=1681=41^2
\]

Chỉ viết một phép biến đổi từ \(P(k)\) sang \(P(k+1)\), ngay cả khi phép biến đổi đó đúng, cũng không chứng minh được bất cứ điều gì nếu chưa có một trường hợp khởi đầu đã được xác nhận.

Về logic, quy tắc kéo theo:

\[
P(k)\Rightarrow P(k+1)
\]

cho phép truyền tính đúng từ một điểm đã biết. Nếu chưa chứng minh điểm nào đúng, không có điểm xuất phát để truyền.

### 3.2. Bước cơ sở không đủ cho truy hồi nhiều bước

Xét dãy Fibonacci:

\[
F_0=0,\qquad F_1=1,\qquad
F_n=F_{n-1}+F_{n-2}\quad(n\geq2)
\]

Muốn chứng minh một tính chất của mọi \(F_n\), bước quy nạp dùng hai số hạng trước đó. Vì vậy, thông thường phải có hai bước cơ sở \(P(0)\) và \(P(1)\).

Nếu chỉ kiểm tra \(P(0)\), ta không thể suy ra \(P(1)\) bằng công thức truy hồi vốn chỉ được áp dụng từ n = 2. Nếu bỏ \(P(1)\), chuỗi suy luận bị đứt.

### 3.3. Cần bao nhiêu bước cơ sở?

Nếu bước quy nạp muốn chứng minh \(P(k+1)\) bằng cách sử dụng:

\[
P(k),P(k-1),\ldots,P(k-r+1),
\]

thì thường cần r trường hợp cơ sở liên tiếp để khởi động quy nạp.

Ví dụ, truy hồi:

\[
a_n=2a_{n-1}+a_{n-3}
\]

phụ thuộc các chỉ số cách n lần lượt 1 và 3. Khi xây dựng chứng minh quy nạp, phải kiểm tra các trường hợp ban đầu sao cho bước đầu tiên dùng truy hồi chỉ tham chiếu đến những trường hợp đã được thiết lập.

Không phải cứ nhìn thấy \(a_{n-3}\) là máy móc lấy đúng ba cơ sở trong mọi bài toán. Số cơ sở cần thiết phụ thuộc miền áp dụng truy hồi và cách viết bước quy nạp; hãy xác định chỉ số nhỏ nhất mà công thức được phép dùng.

### 3.4. Cơ sở đúng nhưng không liên quan đến bước quy nạp

Một chứng minh có thể kiểm tra \(P(1)\), rồi chứng minh \(P(k)\Rightarrow P(k+2)\). Hai phần này chưa chứng minh \(P(2)\), \(P(4)\), và có thể chỉ truyền được cho các chỉ số lẻ.

Để chứng minh mọi số nguyên dương, cần bảo đảm các bước chuyển bao phủ toàn bộ miền, chẳng hạn dùng hai cơ sở \(P(1),P(2)\) cùng bước \(P(k)\Rightarrow P(k+2)\), hoặc dùng bước một đơn vị \(P(k)\Rightarrow P(k+1)\).

## 4. Lỗi chọn giả thiết quy nạp quá yếu

### 4.1. Giả thiết đúng chưa chắc đủ dùng

Trong bước quy nạp, ta được phép giả sử mệnh đề \(P(k)\) đúng. Nhưng có những bài toán mà nội dung của \(P(k)\) không cung cấp đủ thông tin để suy ra \(P(k+1)\).

Đây không nhất thiết là bằng chứng mệnh đề sai. Có thể cần thay mệnh đề bằng một phát biểu mạnh hơn, chứa đủ thông tin để bước chuyển hoạt động.

### 4.2. Ví dụ: biểu diễn số bằng các tem 3 và 5

Xét mệnh đề:

\[
P(n):\quad n=3a+5b
\]

với \(a,b\) là các số nguyên không âm. Ta muốn chứng minh mọi \(n\geq8\) đều biểu diễn được như vậy.

Các cơ sở:

\[
\begin{aligned}
8&=3+5\\
9&=3+3+3\\
10&=5+5
\end{aligned}
\]

Một giả thiết quy nạp yếu thường dẫn đến bế tắc: nếu biết n biểu diễn được, ta có thể cộng thêm 3 để biểu diễn \(n+3\), nhưng điều đó không trực tiếp cho biểu diễn \(n+1\).

### 4.3. Sửa bằng quy nạp mạnh

Giả sử mọi số nguyên từ 8 đến k đều biểu diễn được, với \(k\geq10\). Xét \(k+1\):

\[
(k+1)=3+(k-2)
\]

Vì \(8\leq k-2\leq k\), theo giả thiết quy nạp mạnh, \(k-2\) biểu diễn được dưới dạng \(3a+5b\). Cộng thêm một tem 3, \(k+1\) cũng biểu diễn được.

Kết hợp ba cơ sở 8, 9, 10, suy ra mọi \(n\geq8\) đều biểu diễn được.

### 4.4. Sửa bằng cách tăng cường mệnh đề

Một cách khác là dùng quy nạp thường nhưng đặt:

\[
Q(n):\quad P(n)\land P(n+1)\land P(n+2)
\]

Ở bước cơ sở, chứng minh \(Q(8)\) bằng ba đẳng thức ở trên.

Giả sử \(Q(k)\) đúng. Khi đó đã biết \(P(k)\), \(P(k+1)\), \(P(k+2)\). Từ biểu diễn của k, cộng thêm 3 tem để có biểu diễn của \(k+3\). Do đó:

\[
P(k+1),\quad P(k+2),\quad P(k+3)
\]

đều đúng, tức \(Q(k+1)\) đúng.

Hai cách sửa đều làm rõ điều còn thiếu: muốn đi đến chỉ số kế tiếp, cần thông tin về một số chỉ số trước đó hoặc một khối các trường hợp liên tiếp.

## 5. Lỗi dùng sai quy nạp thường và quy nạp mạnh

### 5.1. Quy nạp thường

Quy nạp thường sử dụng giả thiết:

\[
P(k)
\]

để chứng minh \(P(k+1)\). Nó phù hợp khi trạng thái ở bước kế tiếp chỉ cần tính chất tại bước ngay trước.

### 5.2. Quy nạp mạnh

Quy nạp mạnh cho phép giả sử:

\[
P(n_0),P(n_0+1),\ldots,P(k)
\]

đều đúng, rồi dùng một hay nhiều trường hợp trong số đó để chứng minh \(P(k+1)\).

Nó đặc biệt hữu ích khi một đối tượng được phân rã thành các đối tượng nhỏ hơn nhưng không nhất thiết có kích thước đúng bằng k.

### 5.3. Ví dụ: mọi số nguyên lớn hơn 1 có phân tích nguyên tố

Chứng minh mọi số nguyên \(n\geq2\) có thể viết thành tích các số nguyên tố.

**Cơ sở:** n = 2 là số nguyên tố, nên đã có phân tích.

**Bước quy nạp mạnh:** giả sử mọi số nguyên từ 2 đến k đều có phân tích nguyên tố. Xét \(k+1\):

- Nếu \(k+1\) là số nguyên tố, nó đã là tích gồm một thừa số nguyên tố.
- Nếu \(k+1\) là hợp số, tồn tại a, b sao cho:

\[
k+1=ab,\qquad 2\leq a,b\leq k
\]

Theo giả thiết quy nạp mạnh, a và b đều có phân tích nguyên tố. Ghép hai phân tích lại, ta được phân tích nguyên tố của \(k+1\).

Vậy kết luận đúng với mọi \(n\geq2\).

### 5.4. Khi nào không cần quy nạp mạnh?

Quy nạp mạnh không tự động tốt hơn quy nạp thường. Nếu bước kế tiếp chỉ phụ thuộc \(P(k)\), quy nạp thường ngắn gọn và đủ dùng. Hai dạng quy nạp tương đương về sức mạnh logic trên số nguyên không âm, nhưng cách trình bày phù hợp với cấu trúc phụ thuộc của bài toán có thể khác nhau.

Lỗi thường gặp là cố dùng quy nạp thường trong khi cần một kết quả ở chỉ số xa hơn, rồi âm thầm sử dụng những trường hợp chưa được giả sử. Hãy viết rõ giả thiết nào đang được dùng.

## 6. Lỗi bước quy nạp không bao phủ toàn bộ miền

### 6.1. Bước nhảy hai đơn vị

Giả sử ta chứng minh được:

\[
P(k)\Longrightarrow P(k+2)
\]

và đã kiểm tra \(P(1)\). Khi đó ta chỉ suy ra:

\[
P(1),P(3),P(5),P(7),\ldots
\]

Không có kết luận nào về các chỉ số chẵn. Muốn chứng minh mọi số nguyên dương, cần thêm \(P(2)\) làm cơ sở và dùng bước nhảy hai đơn vị, hoặc dùng bước quy nạp một đơn vị.

Đây là lỗi về phạm vi bao phủ: từng bước chuyển có thể hoàn toàn đúng nhưng chuỗi bước không đi qua mọi phần tử trong miền.

### 6.2. Bước nhảy theo modulo

Tổng quát, nếu bước quy nạp chỉ chuyển từ k sang \(k+r\), các chỉ số có thể được chia thành r lớp đồng dư modulo r. Cần ít nhất một cơ sở cho mỗi lớp mà ta muốn chứng minh, hoặc một lập luận bổ sung nối các lớp.

Ví dụ, bước \(P(k)\Rightarrow P(k+3)\) không tự chứng minh các trường hợp có phần dư 0, 1 và 2 modulo 3 cùng lúc.

### 6.3. Bước quy nạp có điều kiện khởi đầu mạnh hơn cơ sở

Có khi phép biến đổi chỉ đúng với \(k\geq2\), nhưng ta lại viết nó như đúng với mọi \(k\geq1\). Khi đó cơ sở \(P(1)\) không đủ để khởi động bước đầu tiên. Cần:

- Chứng minh riêng trường hợp \(P(2)\), rồi áp dụng bước chuyển từ k = 2; hoặc
- Tìm một bước chuyển khác hợp lệ ngay từ k = 1.

Không được bỏ qua trường hợp đầu tiên chỉ vì công thức có vẻ đúng ở các chỉ số lớn.

## 7. Lỗi giả thiết quy nạp bị dùng vòng quanh

### 7.1. Dùng điều cần chứng minh như một giả thiết

Trong bước quy nạp, ta chỉ được giả sử \(P(k)\) hoặc các mệnh đề đã có trong giả thiết quy nạp mạnh. Không được giả sử trực tiếp \(P(k+1)\), một kết quả tương đương với nó, hoặc một trường hợp lớn hơn chưa được chứng minh.

Một cách tự kiểm tra là đánh dấu từng dòng:

- Dòng nào là giả thiết quy nạp?
- Dòng nào là định nghĩa hoặc kết quả đã biết?
- Dòng nào cần được suy ra?

Nếu kết luận \(P(k+1)\) đã xuất hiện trong các tiền đề, lập luận đang vòng quanh.

### 7.2. Ví dụ: lập luận hai nhóm có phần tử chung

Một lập luận sai nổi tiếng cho rằng trong bất kỳ nhóm ngựa nào, tất cả ngựa đều cùng màu:

1. \(P(n)\): trong mọi nhóm gồm n con ngựa, tất cả ngựa có cùng màu.
2. \(P(1)\) đúng vì một nhóm chỉ có một con.
3. Giả sử \(P(k)\) đúng với mọi nhóm k con ngựa.
4. Xét một nhóm gồm k+1 con. Nhóm gồm k con đầu có cùng màu theo giả thiết; nhóm gồm k con cuối cũng có cùng màu theo giả thiết. Nếu hai nhóm có phần tử chung, màu của chúng phải trùng nhau, nên cả k+1 con cùng màu.

Sai sót nằm ở bước 4 khi k = 1. Nhóm đầu chỉ có con ngựa thứ nhất, nhóm cuối chỉ có con ngựa thứ hai; hai nhóm không có phần tử chung. Vì vậy không thể nối màu của hai con ngựa. Bước quy nạp không chứng minh được \(P(2)\), nên toàn bộ lập luận thất bại.

Với k lớn hơn, phần giao có thể không rỗng, nhưng quy nạp cần bước chuyển đúng tại mọi k trong miền, đặc biệt là bước đầu tiên sau cơ sở.

### 7.3. Giả thiết một trường hợp chưa được chứng minh

Trong quy nạp mạnh, nếu muốn dùng \(P(k-2)\) để chứng minh \(P(k+1)\), phải bảo đảm:

\[
k-2\geq n_0
\]

và \(P(k-2)\) nằm trong dải giả thiết đã có. Nếu \(k-2<n_0\), ta đang dùng một trường hợp chưa được chứng minh. Hãy tăng số cơ sở hoặc điều chỉnh ngưỡng bắt đầu của bước quy nạp.

## 8. Lỗi biến đổi đại số trong bước quy nạp

### 8.1. Chia cho biểu thức có thể bằng 0

Một phép biến đổi thường gặp là chia hai vế cho một biểu thức. Phép chia chỉ hợp lệ khi đã chứng minh biểu thức đó khác 0 trong toàn bộ miền đang xét.

Ví dụ, từ \(a=b\) suy ra:

\[
a^2=ab
\]

Trừ \(b^2\):

\[
(a-b)(a+b)=b(a-b)
\]

Nếu chia hai vế cho \(a-b\), ta thu được \(a+b=b\), tức a = 0. Nhưng ban đầu \(a=b\), nên \(a-b=0\); phép chia đã chia cho 0 và không hợp lệ.

Trong chứng minh quy nạp, lỗi này có thể xuất hiện khi chia cho k, \(k-1\), \(P(k)\) hoặc một biểu thức phụ thuộc chỉ số. Phải kiểm tra điều kiện khác 0 trước khi chia.

### 8.2. Rút gọn mất trường hợp

Khi bình phương hai vế, lấy căn, nhân với một biểu thức có dấu chưa biết hoặc khử mẫu, ta có thể tạo ra hoặc làm mất nghiệm. Một phép biến đổi chỉ tương đương nếu điều kiện của nó được bảo đảm.

Ví dụ:

\[
x^2=4
\]

có hai nghiệm \(x=2\) và \(x=-2\), không chỉ \(x=2\). Nếu lấy căn mà quên dấu \(\pm\), chứng minh có thể bỏ sót trường hợp.

### 8.3. Dùng công thức chưa được chứng minh

Trong bước quy nạp, không nên viện dẫn chính công thức đang chứng minh dưới dạng một phép biến đổi trung gian. Nếu dùng một đồng nhất thức, bất đẳng thức hoặc công thức truy hồi, hãy chỉ rõ nó đã được chứng minh hoặc là giả thiết hợp lệ.

### 8.4. Kiểm tra đại số bằng phép thế ngược

Sau khi biến đổi, có thể:

- Khai triển hai vế để kiểm tra đẳng thức.
- Thay một giá trị nhỏ hợp lệ của k để phát hiện sai dấu hoặc lệch chỉ số.
- Kiểm tra điều kiện mẫu số khác 0.
- Kiểm tra các trường hợp biên mà phép biến đổi có thể mất hiệu lực.

Phép thử số không thay thế chứng minh, nhưng thường phát hiện nhanh lỗi tính toán.

## 9. Lỗi chọn sai mệnh đề cần chứng minh

### 9.1. Mệnh đề không chứa đủ thông tin

Đôi khi kết luận đúng nhưng \(P(n)\) được chọn quá hẹp. Bước quy nạp cần một thông tin bổ sung mà mệnh đề hiện tại không lưu giữ.

Ví dụ, để chứng minh một thuật toán sắp xếp luôn trả về dãy tăng không giảm, chỉ chứng minh “phần tử cuối là phần tử lớn nhất” có thể chưa đủ để suy ra tính có thứ tự của toàn bộ tiền tố. Một mệnh đề mạnh hơn có thể là:

> Sau khi xử lý i phần tử, tiền tố độ dài i đã được sắp xếp và chứa đúng đa tập các phần tử đã xử lý.

Mệnh đề này lưu cả hai thông tin cần cho bước tiếp theo: thứ tự và tính bảo toàn dữ liệu.

### 9.2. Tăng cường mệnh đề một cách có kiểm soát

Một chiến lược hữu ích:

1. Viết rõ điều cần chứng minh ở \(k+1\).
2. Liệt kê các dữ kiện cần để suy ra kết luận.
3. Kiểm tra giả thiết \(P(k)\) có cung cấp đủ các dữ kiện đó không.
4. Nếu thiếu, bổ sung thông tin vào \(P(k)\).
5. Chứng minh mệnh đề mới đúng ở cơ sở.
6. Chứng minh mệnh đề mới kéo theo chính nó ở bước kế tiếp.
7. Cuối cùng suy ra kết luận ban đầu từ mệnh đề mạnh hơn.

Không được tự ý thêm một điều kiện không đúng ở cơ sở hoặc không được bảo toàn qua bước quy nạp. Mệnh đề mạnh hơn phải vẫn đúng trên toàn miền.

### 9.3. Phân biệt “mạnh hơn” và “dễ chứng minh hơn”

Mệnh đề mạnh hơn có nhiều thông tin hơn, nhưng đôi khi lại dễ chứng minh hơn vì nó khớp với cấu trúc truy hồi. Mệnh đề yếu hơn có thể khó dùng vì không cung cấp đủ tiền đề.

Ví dụ với dãy số, phát biểu “mọi số hạng không âm” có thể quá yếu để chứng minh một cận tăng trưởng. Có thể cần mệnh đề mạnh hơn như:

\[
0\leq a_n\leq C r^n
\]

để bước quy nạp có thể kiểm soát trực tiếp tốc độ tăng.

## 10. Quy nạp cấu trúc và lỗi bỏ sót trường hợp tạo thành

### 10.1. Khi đối tượng không được đánh chỉ số tự nhiên

Không phải mọi bài toán quy nạp đều diễn tiến theo n = 0, 1, 2, ... Đối tượng như danh sách, cây, biểu thức cú pháp và công thức logic được tạo bằng các quy tắc đệ quy. Khi đó ta dùng **quy nạp cấu trúc**.

Một định nghĩa đệ quy thường có:

- Các đối tượng cơ sở.
- Các quy tắc tạo đối tượng mới từ đối tượng đã có.

Chứng minh quy nạp cấu trúc phải chứng minh mệnh đề đúng cho mọi đối tượng cơ sở và được bảo toàn qua từng quy tắc tạo thành.

### 10.2. Ví dụ: tính chất của danh sách

Danh sách số nguyên được xây dựng từ:

- Danh sách rỗng.
- Nếu L là danh sách và x là một số nguyên, thì danh sách có phần tử đầu x và phần đuôi L cũng là một danh sách.

Muốn chứng minh mọi danh sách L có số phần tử không âm, ta cần:

**Cơ sở:** danh sách rỗng có độ dài 0, nên \(0\geq0\).

**Bước cấu trúc:** giả sử độ dài L là không âm. Khi thêm một phần tử:

\[
|\operatorname{cons}(x,L)|=1+|L|\geq1
\]

Do đó độ dài vẫn không âm.

Nếu định nghĩa danh sách còn có một quy tắc tạo thành khác, chứng minh phải bao phủ quy tắc đó. Bỏ sót một constructor đồng nghĩa chưa chứng minh cho mọi đối tượng.

### 10.3. Ví dụ: số lá và nút trong cây nhị phân đầy đủ

Một cây nhị phân đầy đủ có thể được định nghĩa đệ quy:

- Một lá là cây nhị phân đầy đủ.
- Nếu T1 và T2 là cây nhị phân đầy đủ, tạo một nút trong có T1 và T2 làm hai cây con.

Gọi L(T) là số lá và I(T) là số nút trong. Ta chứng minh:

\[
L(T)=I(T)+1
\]

**Cơ sở:** nếu T chỉ là một lá:

\[
L(T)=1,\qquad I(T)=0
\]

Đẳng thức đúng.

**Bước cấu trúc:** giả sử tính chất đúng cho T1 và T2. Tạo cây T có một nút trong mới và hai cây con đó:

\[
\begin{aligned}
L(T)&=L(T_1)+L(T_2)\\
&=(I(T_1)+1)+(I(T_2)+1)\\
&=I(T_1)+I(T_2)+2\\
&=I(T)+1
\end{aligned}
\]

Vậy tính chất đúng với mọi cây nhị phân đầy đủ.

### 10.4. Lỗi thường gặp

- Chỉ chứng minh trường hợp lá mà quên bước tạo nút trong.
- Tự thêm điều kiện hai cây con phải có cùng kích thước dù định nghĩa không yêu cầu.
- Giả sử tính chất cho cây con nhưng không chứng minh được nó được bảo toàn khi ghép.
- Dùng quy nạp theo số nút nhưng không chỉ ra mọi cây lớn hơn được tạo từ một cây nhỏ hơn theo cách nào.

Hãy bám sát định nghĩa đệ quy của cấu trúc, không tự thêm hoặc bỏ quy tắc tạo thành.

## 11. Bất biến vòng lặp: bước cơ sở và bước duy trì

### 11.1. Bất biến là một mệnh đề theo số vòng lặp

Một **bất biến vòng lặp** là mệnh đề luôn đúng tại một thời điểm xác định trong quá trình thực thi vòng lặp. Ta có thể xem số lần lặp i là chỉ số và chứng minh bất biến bằng quy nạp:

- **Khởi tạo:** bất biến đúng trước lần lặp đầu tiên.
- **Duy trì:** nếu bất biến đúng trước một lần lặp và thân vòng lặp thực hiện hợp lệ, bất biến vẫn đúng ở lần kiểm tra tiếp theo.
- **Kết thúc:** khi vòng lặp dừng, kết hợp bất biến với điều kiện dừng để suy ra kết quả cần chứng minh.

Ba phần này tương ứng với cơ sở, bước quy nạp và việc dùng mệnh đề tại trạng thái cuối.

### 11.2. Ví dụ: tính tổng từ 1 đến n

Xét thuật toán:

~~~text
sum = 0
i = 1
while i <= n:
    sum = sum + i
    i = i + 1
return sum
~~~

Giả sử n là số nguyên không âm.

Chọn bất biến tại **đầu mỗi lần kiểm tra điều kiện while**:

\[
\boxed{
sum=\frac{(i-1)i}{2}
}
\]

**Khởi tạo:** trước lần kiểm tra đầu tiên, \(i=1\), \(sum=0\):

\[
0=\frac{(1-1)\cdot1}{2}
\]

Bất biến đúng.

**Duy trì:** giả sử trước một vòng lặp, bất biến đúng và \(i\leq n\). Sau lệnh cộng i vào sum:

\[
sum_{\mathrm{mới}}
=\frac{(i-1)i}{2}+i
=\frac{i(i+1)}2
\]

Sau khi tăng i lên 1, chỉ số mới là \(i_{\mathrm{mới}}=i+1\). Do đó:

\[
sum_{\mathrm{mới}}
=\frac{(i_{\mathrm{mới}}-1)i_{\mathrm{mới}}}{2}
\]

Bất biến vẫn đúng tại đầu lần kiểm tra kế tiếp.

**Kết thúc:** vòng lặp dừng khi \(i=n+1\). Thay vào bất biến:

\[
sum=\frac{n(n+1)}2
\]

Vì vậy thuật toán trả về tổng cần tính.

### 11.3. Lỗi lệch thời điểm

Nếu chọn bất biến tại đầu vòng lặp nhưng lại viết công thức đúng cho cuối vòng lặp, bước khởi tạo có thể sai. Hãy ghi rõ mệnh đề áp dụng:

- Trước khi kiểm tra điều kiện.
- Sau khi kiểm tra điều kiện nhưng trước thân vòng lặp.
- Sau khi thực hiện thân vòng lặp.

Ba thời điểm này có trạng thái biến khác nhau. Chuyển đổi giữa chúng mà không cập nhật chỉ số thường gây lỗi lệch một đơn vị.

### 11.4. Bất biến quá yếu

Giả sử chỉ chứng minh sum không âm trong vòng lặp tính tổng các số dương. Bất biến đó đúng, nhưng khi vòng lặp kết thúc, nó không đủ để suy ra:

\[
sum=1+2+\cdots+n
\]

Một bất biến hữu ích phải đủ mạnh để chứng minh tính đúng đắn khi kết hợp với điều kiện dừng. Có thể cần bổ sung cả công thức tổng và thông tin về phần tử đã xử lý.

### 11.5. Bất biến không bảo đảm vòng lặp kết thúc

Chứng minh bất biến đúng không chứng minh thuật toán dừng. Cần thêm một đại lượng biến thiên (variant) như số phần tử chưa xử lý, luôn không âm và giảm nghiêm ngặt qua mỗi vòng lặp. Khi đại lượng đó là số nguyên không âm, nó không thể giảm mãi.

## 12. Quy trình chẩn đoán và sửa một chứng minh

Khi đọc một chứng minh quy nạp, hãy lần lượt kiểm tra:

1. **Phát biểu:** mệnh đề \(P(n)\) có rõ nghĩa và đủ chính xác không?
2. **Miền:** chỉ số n chạy từ đâu, thuộc tập nào và có giới hạn nào?
3. **Cơ sở:** đã kiểm tra đúng điểm đầu tiên chưa?
4. **Số cơ sở:** truy hồi hoặc bước chuyển có cần nhiều trường hợp khởi đầu không?
5. **Bước chuyển:** có chứng minh đúng \(P(k)\Rightarrow P(k+1)\) trên toàn miền cần thiết không?
6. **Giả thiết:** mọi mệnh đề được dùng có thực sự nằm trong giả thiết quy nạp không?
7. **Chỉ số:** các chỉ số k−1, k−2 hoặc k+r có nằm trong miền đã chứng minh không?
8. **Đại số:** có chia cho 0, rút gọn mất trường hợp hoặc dùng phép biến đổi một chiều như thể tương đương không?
9. **Độ mạnh:** giả thiết có đủ thông tin để hoàn tất bước quy nạp không?
10. **Bao phủ:** bước chuyển có đến được mọi chỉ số, hay chỉ một lớp đồng dư?
11. **Kết luận:** cơ sở và bước chuyển có thực sự bao phủ toàn bộ miền phát biểu không?

Nếu chứng minh thất bại, hãy sửa đúng nguyên nhân. Có thể cần thay ngưỡng bắt đầu, thêm cơ sở, tăng cường mệnh đề, dùng quy nạp mạnh hoặc viết lại thời điểm của bất biến.

## 13. Bảng tổng hợp lỗi và cách sửa

| Lỗi | Dấu hiệu | Cách sửa |
|---|---|---|
| Sai miền chỉ số | Cơ sở không trùng điểm bắt đầu | Viết rõ miền và chọn đúng cơ sở |
| Thiếu cơ sở | Chỉ có bước quy nạp | Chứng minh trường hợp khởi đầu |
| Thiếu nhiều cơ sở | Truy hồi dùng nhiều số hạng trước | Bổ sung các trường hợp cần để khởi động |
| Giả thiết quá yếu | Không suy ra được bước kế tiếp | Tăng cường mệnh đề hoặc dùng quy nạp mạnh |
| Bước nhảy không bao phủ | Chỉ đi qua một lớp đồng dư | Thêm cơ sở cho các lớp hoặc đổi bước chuyển |
| Dùng chỉ số ngoài miền | Có \(P(k-r)\) chưa được chứng minh | Điều chỉnh ngưỡng hoặc thêm cơ sở |
| Lập luận vòng quanh | Giả sử điều đang cần chứng minh | Tách rõ giả thiết và kết luận |
| Chia cho 0 | Mẫu số có thể bằng 0 | Chứng minh mẫu số khác 0 hoặc tách trường hợp |
| Bỏ constructor | Thiếu trường hợp tạo đối tượng | Chứng minh cho mọi quy tắc cấu trúc |
| Bất biến sai thời điểm | Khởi tạo hoặc duy trì lệch một bước | Ghi rõ thời điểm kiểm tra |
| Bất biến quá yếu | Không suy ra kết quả lúc dừng | Bổ sung thông tin cần cho hậu điều kiện |
| Chưa chứng minh kết thúc | Chỉ có bất biến | Dùng đại lượng giảm nghiêm ngặt để chứng minh dừng |

## 14. Bài tập tự kiểm tra

### Bài 1: Chọn miền bắt đầu

Muốn chứng minh \(P(n)\) đúng với mọi \(n\geq4\), bước cơ sở tối thiểu của quy nạp thường là gì?

**Đáp án:** Chứng minh \(P(4)\), sau đó chứng minh \(P(k)\Rightarrow P(k+1)\) với mọi \(k\geq4\).

### Bài 2: Truy hồi hai bước

Dãy được định nghĩa bởi \(a_0=2\), \(a_1=3\) và \(a_n=a_{n-1}+a_{n-2}\) với \(n\geq2\). Khi chứng minh một tính chất của mọi số hạng, vì sao thường phải kiểm tra cả \(P(0)\) và \(P(1)\)?

**Đáp án:** Vì bước truy hồi dùng hai số hạng trước. Để bắt đầu tại n = 2, cả hai trường hợp đầu tiên phải được thiết lập.

### Bài 3: Phát hiện bước nhảy

Ta có \(P(1)\) và chứng minh \(P(k)\Rightarrow P(k+2)\). Có thể kết luận P(n) đúng với mọi n dương không?

**Đáp án:** Không. Chỉ các chỉ số lẻ được bao phủ. Cần thêm cơ sở cho lớp chẵn hoặc thay bằng bước chuyển một đơn vị.

### Bài 4: Giả thiết quy nạp yếu

Với bài toán tem 3 và 5, vì sao từ “k biểu diễn được” không trực tiếp suy ra “k+1 biểu diễn được” bằng cách cộng thêm một tem?

**Đáp án:** Phép cộng thêm tem chỉ tăng tổng thêm 3 hoặc 5, không tăng đúng 1. Cần dùng quy nạp mạnh để xét \(k-2\), hoặc tăng cường mệnh đề thành ba số liên tiếp đều biểu diễn được.

### Bài 5: Chọn quy nạp mạnh

Trong chứng minh mọi số nguyên \(n\geq2\) có thể phân tích thành tích các số nguyên tố, vì sao quy nạp mạnh phù hợp?

**Đáp án:** Một hợp số \(k+1\) có thể phân tích thành \(ab\) với a và b là các số nhỏ hơn \(k+1\), không nhất thiết bằng k. Quy nạp mạnh cho phép dùng tính chất của mọi số nhỏ hơn.

### Bài 6: Tìm lỗi phần giao

Một chứng minh cho rằng hai nhóm \(\{a_1,\ldots,a_k\}\) và \(\{a_2,\ldots,a_{k+1}\}\) luôn có phần tử chung. Điều này đúng tại k = 1 không?

**Đáp án:** Không. Khi k = 1, hai nhóm là \(\{a_1\}\) và \(\{a_2\}\), rời nhau. Bước quy nạp thất bại ngay tại bước đầu tiên.

### Bài 7: Chia cho biểu thức

Trong một chứng minh, ta chia hai vế cho \(k-1\). Cần kiểm tra điều gì?

**Đáp án:** Phải chứng minh \(k-1\ne0\) trên toàn miền của bước quy nạp. Nếu k = 1 được phép, cần tách trường hợp hoặc điều chỉnh ngưỡng.

### Bài 8: Quy nạp cấu trúc

Một kiểu dữ liệu cây có hai quy tắc tạo: cây lá và nút trong ghép hai cây con. Chứng minh tính chất cho cây lá nhưng bỏ qua nút trong đã đủ chưa?

**Đáp án:** Chưa. Phải chứng minh tính chất được bảo toàn khi áp dụng quy tắc ghép hai cây con.

### Bài 9: Bất biến tổng

Với vòng lặp cộng i từ 1 đến n, bất biến \(sum=i(i-1)/2\) được phát biểu tại thời điểm nào?

**Đáp án:** Tại đầu mỗi lần kiểm tra điều kiện while, trước khi thực hiện thân vòng lặp.

### Bài 10: Bất biến và kết thúc

Nếu đã chứng minh một bất biến vòng lặp đúng ở mọi lần lặp, có thể kết luận thuật toán chắc chắn dừng không?

**Đáp án:** Không. Cần chứng minh thêm điều kiện kết thúc, thường bằng một đại lượng không âm giảm nghiêm ngặt qua mỗi lần lặp.

### Bài 11: Sửa phát biểu sai

Mệnh đề \(2^n>n^2\) được yêu cầu đúng với mọi \(n\geq1\). Có thể chỉ chứng minh từ n = 5 rồi kết luận cho toàn miền không?

**Đáp án:** Không. Mệnh đề sai tại n = 3 và n = 4. Có thể sửa kết luận thành đúng với mọi \(n\geq5\), sau đó chứng minh cơ sở n = 5 và bước quy nạp.

### Bài 12: Tăng cường mệnh đề

Khi giả thiết quy nạp không đủ để chứng minh bước kế tiếp, cần làm gì?

**Đáp án:** Xác định thông tin còn thiếu, xây dựng một mệnh đề mạnh hơn nhưng vẫn đúng, chứng minh cơ sở cho mệnh đề mới và chứng minh nó được bảo toàn qua bước quy nạp.

## Kết luận

Một chứng minh quy nạp đúng phải khớp cả miền chỉ số, bước cơ sở và quan hệ chuyển. Cơ sở thiếu hoặc sai làm chuỗi suy luận không có điểm xuất phát; giả thiết quá yếu khiến bước chuyển không đủ dữ kiện; bước nhảy không phù hợp có thể chỉ bao phủ một phần miền. Các lỗi đại số, lập luận vòng quanh và bỏ sót quy tắc tạo cấu trúc cũng làm chứng minh mất hiệu lực. Khi chứng minh thuật toán, bất biến phải đúng tại thời điểm khởi tạo, được duy trì qua mỗi vòng lặp và đủ mạnh để kết hợp với điều kiện dừng suy ra hậu điều kiện. Việc viết rõ mệnh đề, miền, giả thiết và từng chỉ số là cách đáng tin cậy nhất để phát hiện và sửa các lỗi này.
