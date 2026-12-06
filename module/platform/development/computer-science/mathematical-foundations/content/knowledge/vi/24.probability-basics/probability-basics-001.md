# Phép thử ngẫu nhiên, không gian mẫu và biến cố

Trong khoa học máy tính, nhiều kết quả không thể dự đoán chắc chắn trước khi hệ thống chạy: một gói tin có thể đến hoặc bị mất, một yêu cầu có thể hoàn thành trong một khoảng thời gian khác nhau, một thuật toán ngẫu nhiên có thể chọn các nhánh khác nhau, hoặc dữ liệu được lấy mẫu có thể rơi vào những nhóm khác nhau. Để mô hình hóa các tình huống này, ta dùng **phép thử ngẫu nhiên**, **không gian mẫu** và **biến cố**.

Ba khái niệm này tạo nên ngôn ngữ cơ bản của xác suất. Phép thử mô tả quá trình có kết quả chưa biết trước; không gian mẫu liệt kê mọi kết quả có thể; biến cố mô tả một điều kiện mà kết quả có thể thỏa mãn hoặc không. Khi xác định đúng ba thành phần, ta có thể đặt câu hỏi định lượng như “xác suất nhận được kết quả chẵn là bao nhiêu?” hoặc “xác suất ít nhất một gói tin bị mất là bao nhiêu?”.

## 1. Phép thử ngẫu nhiên

**Phép thử ngẫu nhiên** (random experiment) là một quá trình hoặc thao tác có thể lặp lại trong những điều kiện được mô tả, nhưng kết quả cụ thể của một lần thực hiện chưa thể xác định chắc chắn trước khi quan sát.

Ví dụ:

- Tung một đồng xu và quan sát mặt xuất hiện.
- Tung một con xúc xắc và ghi nhận số chấm.
- Chọn ngẫu nhiên một phần tử từ một tập dữ liệu.
- Gửi một gói tin qua một kênh có khả năng mất gói.
- Chạy một thuật toán ngẫu nhiên và ghi nhận số bước hoặc kết quả trả về.

Một phép thử cần mô tả rõ điều gì được quan sát. Chẳng hạn, “tung hai đồng xu” có thể ghi nhận thứ tự từng mặt, hoặc chỉ ghi nhận số mặt ngửa. Hai cách mô tả tạo ra hai không gian mẫu khác nhau, dù cùng một thao tác vật lý.

### 1.1. Kết quả của phép thử

**Kết quả** (outcome) là một khả năng cụ thể có thể xuất hiện trong một lần thực hiện phép thử.

Khi tung một con xúc xắc sáu mặt, một kết quả có thể là số 4. Khi tung hai đồng xu và ghi nhận theo thứ tự, một kết quả có thể là “ngửa rồi sấp”.

Một kết quả đơn lẻ không phải là toàn bộ phép thử và cũng không nhất thiết là một xác suất. Nó chỉ là một khả năng cụ thể trong tập các khả năng.

## 2. Không gian mẫu

**Không gian mẫu** (sample space), ký hiệu \(\Omega\) hoặc \(S\), là tập hợp tất cả các kết quả có thể của phép thử đang xét.

\[
\boxed{\Omega=\{\text{mọi kết quả có thể của phép thử}\}}
\]

Một mô hình tốt cần bảo đảm:

1. **Đầy đủ:** mọi kết quả có thể đều thuộc \(\Omega\).
2. **Loại trừ lẫn nhau:** trong một lần thực hiện, chỉ một kết quả sơ cấp được ghi nhận theo cách mô tả đã chọn.
3. **Rõ ràng:** mỗi phần tử của \(\Omega\) được mô tả đủ để phân biệt với các phần tử khác.

### 2.1. Ví dụ: tung một đồng xu

Nếu đồng xu có hai mặt và ta ghi nhận mặt xuất hiện:

\[
\Omega=\{N,S\},
\]

trong đó \(N\) là ngửa, \(S\) là sấp.

Một lần tung chỉ cho một trong hai kết quả. Nếu mô hình cần tính xác suất, ta còn phải nêu giả thiết về cơ chế tung hoặc phân phối xác suất; việc có hai kết quả có thể không tự động chứng minh mỗi kết quả có xác suất \(1/2\).

### 2.2. Ví dụ: tung một xúc xắc

Với xúc xắc sáu mặt:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

Không gian mẫu có 6 phần tử:

\[
|\Omega|=6.
\]

Mỗi phần tử là một số chấm quan sát được.

### 2.3. Ví dụ: tung hai đồng xu có xét thứ tự

Ta ghi nhận kết quả đồng xu thứ nhất trước, đồng xu thứ hai sau:

\[
\Omega=\{NN,NS,SN,SS\}.
\]

Trong đó:

- \(NN\): cả hai lần đều ngửa.
- \(NS\): lần đầu ngửa, lần sau sấp.
- \(SN\): lần đầu sấp, lần sau ngửa.
- \(SS\): cả hai lần đều sấp.

Có 4 kết quả sơ cấp. Hai kết quả \(NS\) và \(SN\) được xem là khác nhau vì thứ tự được ghi nhận.

### 2.4. Không gian mẫu phụ thuộc cách quan sát

Nếu chỉ quan tâm số mặt ngửa khi tung hai đồng xu, ta có thể chọn:

\[
\Omega'=\{0,1,2\}.
\]

Hai không gian mẫu \(\Omega\) và \(\Omega'\) mô tả cùng phép thử nhưng giữ lại mức thông tin khác nhau. Không gian mẫu có thứ tự phù hợp khi cần phân biệt lần tung thứ nhất và thứ hai; không gian mẫu \(\{0,1,2\}\) phù hợp khi chỉ cần đếm số mặt ngửa.

Khi chọn không gian mẫu, hãy xác định đại lượng cần quan sát trước. Không nên gộp những kết quả khác nhau nếu việc gộp làm mất thông tin cần cho câu hỏi.

## 3. Phân loại không gian mẫu

Tùy phép thử, không gian mẫu có thể có số phần tử hữu hạn, vô hạn đếm được hoặc vô hạn không đếm được.

### 3.1. Không gian mẫu hữu hạn

Không gian mẫu hữu hạn có số kết quả giới hạn:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

Đây là trường hợp thuận tiện để liệt kê các kết quả và đếm số phần tử.

### 3.2. Không gian mẫu vô hạn đếm được

Ví dụ, tung đồng xu cho đến khi xuất hiện mặt ngửa đầu tiên. Nếu \(k\) là số lần tung:

\[
\Omega=\{N,SN,SSN,SSSN,\ldots\}.
\]

Ta có thể đánh số các kết quả bằng các số nguyên dương, nên không gian mẫu là vô hạn đếm được.

### 3.3. Không gian mẫu liên tục

Ví dụ, thời gian chờ cho đến khi một yêu cầu được xử lý có thể được mô hình hóa bằng:

\[
\Omega=[0,\infty).
\]

Hoặc vị trí một điểm được chọn ngẫu nhiên trên đoạn đơn vị có:

\[
\Omega=[0,1].
\]

Với không gian mẫu liên tục, không thể liệt kê từng kết quả như trong trường hợp hữu hạn. Ta thường xét các khoảng hoặc tập con có thể đo được, chẳng hạn biến cố thời gian chờ không quá 5 giây:

\[
A=[0,5].
\]

## 4. Biến cố là một tập con của không gian mẫu

**Biến cố** (event) là một tập hợp các kết quả của phép thử. Trong mô hình hữu hạn cơ bản, biến cố \(A\) là một tập con của không gian mẫu:

\[
\boxed{A\subseteq\Omega}.
\]

Biến cố xảy ra khi kết quả quan sát được thuộc tập \(A\). Nếu kết quả nằm ngoài \(A\), biến cố không xảy ra.

Ví dụ với xúc xắc:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

Gọi \(A\) là biến cố “xuất hiện số chẵn”:

\[
A=\{2,4,6\}.
\]

Nếu kết quả là 4, biến cố \(A\) xảy ra vì \(4\in A\). Nếu kết quả là 5, biến cố \(A\) không xảy ra vì \(5\notin A\).

Với không gian mẫu liên tục, biến cố cũng là một tập con nhưng trong mô hình xác suất tổng quát, ta chỉ gán xác suất cho các tập thuộc một họ tập hợp được chọn phù hợp (sigma-đại số). Ở mức nhập môn, ta thường xét các biến cố được mô tả rõ như khoảng, hợp khoảng hoặc các tập có thể đo được.

## 5. Các loại biến cố cơ bản

### 5.1. Biến cố sơ cấp

Biến cố sơ cấp (elementary event) chỉ chứa một kết quả:

\[
\{\,\omega\,\},\qquad \omega\in\Omega.
\]

Ví dụ khi tung xúc xắc, biến cố “xuất hiện số 3” là:

\[
A=\{3\}.
\]

### 5.2. Biến cố chắc chắn

Biến cố chắc chắn luôn xảy ra, chính là toàn bộ không gian mẫu:

\[
\boxed{A=\Omega}.
\]

Ví dụ khi tung xúc xắc sáu mặt, biến cố “xuất hiện số từ 1 đến 6” là biến cố chắc chắn.

### 5.3. Biến cố không thể

Biến cố không thể không có kết quả nào:

\[
\boxed{A=\varnothing}.
\]

Ví dụ, khi tung một xúc xắc sáu mặt, biến cố “xuất hiện số 8” là biến cố không thể.

### 5.4. Biến cố đối

Biến cố đối của \(A\), ký hiệu \(A^c\) hoặc \(\overline A\), gồm các kết quả trong \(\Omega\) không thuộc \(A\):

\[
\boxed{A^c=\Omega\setminus A}.
\]

Biến cố \(A^c\) xảy ra khi và chỉ khi \(A\) không xảy ra.

Ví dụ nếu \(A=\{2,4,6\}\) là biến cố ra số chẵn, thì:

\[
A^c=\{1,3,5\}
\]

là biến cố ra số lẻ.

## 6. Các phép toán trên biến cố

Vì biến cố là tập hợp, ta dùng các phép toán tập hợp để kết hợp chúng.

### 6.1. Hợp: \(A\cup B\)

Hợp của hai biến cố xảy ra khi ít nhất một trong hai biến cố xảy ra:

\[
A\cup B=\{\omega\in\Omega\mid \omega\in A\text{ hoặc }\omega\in B\}.
\]

### 6.2. Giao: \(A\cap B\)

Giao của hai biến cố xảy ra khi cả hai biến cố cùng xảy ra:

\[
A\cap B=\{\omega\in\Omega\mid \omega\in A\text{ và }\omega\in B\}.
\]

### 6.3. Hiệu: \(A\setminus B\)

Hiệu \(A\setminus B\) gồm các kết quả thuộc \(A\) nhưng không thuộc \(B\):

\[
A\setminus B=\{\omega\in A\mid \omega\notin B\}.
\]

### 6.4. Biến cố xung khắc

Hai biến cố \(A,B\) xung khắc (mutually exclusive) nếu không thể cùng xảy ra:

\[
\boxed{A\cap B=\varnothing}.
\]

Ví dụ khi tung một xúc xắc:

- \(A=\{1,3,5\}\): ra số lẻ.
- \(B=\{2,4,6\}\): ra số chẵn.

Hai biến cố này xung khắc và \(A\cup B=\Omega\).

### 6.5. Các luật đại số của biến cố

Các phép toán biến cố tuân theo luật tập hợp:

\[
A\cup B=B\cup A,\qquad A\cap B=B\cap A.
\]

\[
A\cup(B\cup C)=(A\cup B)\cup C.
\]

\[
A\cap(B\cap C)=(A\cap B)\cap C.
\]

\[
A\cap(B\cup C)=(A\cap B)\cup(A\cap C).
\]

Luật De Morgan:

\[
(A\cup B)^c=A^c\cap B^c,
\]

\[
(A\cap B)^c=A^c\cup B^c.
\]

Các luật này giúp viết lại một biến cố phức tạp thành những điều kiện đơn giản hơn.

## 7. Mô tả biến cố bằng ngôn ngữ và ký hiệu

Khi giải bài toán xác suất, nên viết rõ:

1. Phép thử được thực hiện như thế nào.
2. Không gian mẫu gồm những kết quả nào.
3. Biến cố cần xét được biểu diễn bằng tập con nào.

Ví dụ, tung một xúc xắc:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

Đặt:

- \(A\): “ra số lớn hơn 3”, \(A=\{4,5,6\}\).
- \(B\): “ra số chẵn”, \(B=\{2,4,6\}\).

Khi đó:

\[
A\cap B=\{4,6\},
\]

tức “ra số lớn hơn 3 và chẵn”.

\[
A\cup B=\{2,4,5,6\},
\]

tức “ra số lớn hơn 3 hoặc ra số chẵn”.

\[
A\setminus B=\{5\},
\]

tức “ra số lớn hơn 3 nhưng không chẵn”.

Và:

\[
A^c=\{1,2,3\}.
\]

## 8. Xác suất của biến cố

Khi đã có không gian mẫu và biến cố, ta có thể gán xác suất cho biến cố. Xác suất \(P(A)\) là một số trong đoạn \([0,1]\), biểu thị mức độ có khả năng xảy ra của \(A\) theo mô hình:

\[
0\le P(A)\le1.
\]

- \(P(A)=0\): biến cố có xác suất bằng 0.
- \(P(A)=1\): biến cố chắc chắn theo mô hình.
- Giá trị gần 1 biểu thị biến cố có xác suất lớn.

Xác suất bằng 0 không nhất thiết có nghĩa biến cố là không thể trong không gian mẫu liên tục; ví dụ, chọn đúng một điểm cụ thể trên đoạn \([0,1]\) theo phân phối đều có xác suất 0, dù điểm đó vẫn thuộc không gian mẫu.

### 8.1. Mô hình cổ điển: các kết quả đồng khả năng

Nếu không gian mẫu hữu hạn và mọi kết quả sơ cấp có khả năng như nhau, xác suất của biến cố \(A\) là:

\[
\boxed{P(A)=\frac{|A|}{|\Omega|}}.
\]

Trong đó:

- \(|A|\): số kết quả thuận lợi cho biến cố.
- \(|\Omega|\): tổng số kết quả có thể.

Ví dụ, tung một xúc xắc cân đối. Biến cố ra số chẵn:

\[
A=\{2,4,6\}.
\]

Do có 3 kết quả thuận lợi trong 6 kết quả đồng khả năng:

\[
P(A)=\frac36=\frac12.
\]

Điều kiện đồng khả năng là thiết yếu. Không được dùng công thức đếm đơn giản nếu các kết quả có xác suất khác nhau.

## 9. Các tiên đề xác suất

Trong mô hình xác suất tổng quát, xác suất là một hàm \(P\) gán cho mỗi biến cố một số thực và thỏa các tiên đề Kolmogorov:

**Tiên đề 1 — Không âm**

\[
P(A)\ge0.
\]

**Tiên đề 2 — Chuẩn hóa**

\[
P(\Omega)=1.
\]

**Tiên đề 3 — Cộng tính đếm được**

Nếu \(A_1,A_2,\ldots\) đôi một xung khắc thì:

\[
P\left(\bigcup_{i=1}^{\infty}A_i\right)
=\sum_{i=1}^{\infty}P(A_i).
\]

Với phép thử hữu hạn, ta thường dùng hệ quả cộng xác suất của các biến cố xung khắc hữu hạn.

### 9.1. Một số hệ quả

Từ các tiên đề:

\[
P(\varnothing)=0.
\]

Với biến cố đối:

\[
\boxed{P(A^c)=1-P(A)}.
\]

Nếu \(A\subseteq B\), thì:

\[
P(A)\le P(B).
\]

Với hai biến cố bất kỳ:

\[
\boxed{P(A\cup B)=P(A)+P(B)-P(A\cap B)}.
\]

Nếu \(A,B\) xung khắc, \(A\cap B=\varnothing\), nên:

\[
P(A\cup B)=P(A)+P(B).
\]

## 10. Ví dụ tổng hợp với xúc xắc

Tung một xúc xắc cân đối. Không gian mẫu:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

Đặt:

\[
A=\{2,4,6\}\quad\text{(ra số chẵn)},
\]

\[
B=\{4,5,6\}\quad\text{(ra số lớn hơn 3)}.
\]

Ta có:

\[
P(A)=\frac36=\frac12,
\qquad
P(B)=\frac36=\frac12.
\]

Giao:

\[
A\cap B=\{4,6\}
\Rightarrow P(A\cap B)=\frac26=\frac13.
\]

Hợp:

\[
A\cup B=\{2,4,5,6\}
\Rightarrow P(A\cup B)=\frac46=\frac23.
\]

Kiểm tra bằng công thức cộng:

\[
\begin{aligned}
P(A\cup B)
&=P(A)+P(B)-P(A\cap B)\\
&=\frac12+\frac12-\frac13\\
&=\frac23.
\end{aligned}
\]

Phép trừ phần giao là cần thiết vì các kết quả 4 và 6 thuộc cả \(A\) lẫn \(B\), nếu chỉ cộng \(P(A)+P(B)\) thì chúng bị đếm hai lần.

## 11. Ví dụ với hai lần tung đồng xu

Tung hai đồng xu cân đối, ghi nhận thứ tự:

\[
\Omega=\{NN,NS,SN,SS\}.
\]

Giả sử bốn kết quả đồng khả năng. Đặt:

- \(A\): có đúng một mặt ngửa, \(A=\{NS,SN\}\).
- \(B\): lần tung đầu là ngửa, \(B=\{NN,NS\}\).

Khi đó:

\[
P(A)=\frac24=\frac12,\qquad
P(B)=\frac24=\frac12.
\]

Giao:

\[
A\cap B=\{NS\},
\qquad P(A\cap B)=\frac14.
\]

Hợp:

\[
A\cup B=\{NN,NS,SN\},
\qquad P(A\cup B)=\frac34.
\]

Ví dụ này cho thấy không gian mẫu có thứ tự giúp mô tả chính xác những biến cố phụ thuộc vào vị trí hoặc thời điểm.

## 12. Không gian mẫu và biến cố trong khoa học máy tính

### 12.1. Gói tin qua kênh truyền

Giả sử một lần gửi gói tin chỉ xét hai kết quả:

\[
\Omega=\{\text{nhận được},\text{bị mất}\}.
\]

Biến cố \(L=\{\text{bị mất}\}\) mô tả sự cố mất gói. Khi mở rộng phép thử để gửi nhiều gói, kết quả có thể là chuỗi trạng thái của từng gói. Chẳng hạn gửi ba gói:

\[
\Omega=\{0,1\}^3,
\]

trong đó 1 biểu thị mất gói và 0 biểu thị nhận được. Biến cố “ít nhất một gói bị mất” là tập các chuỗi có ít nhất một bit 1.

### 12.2. Thuật toán ngẫu nhiên

Một thuật toán có thể chọn ngẫu nhiên một phần tử, một pivot hoặc một nhánh. Không gian mẫu mô tả các lựa chọn có thể của bộ sinh ngẫu nhiên; biến cố mô tả kết quả cần phân tích, chẳng hạn “chọn pivot nằm trong nửa giữa của dãy”.

Muốn tính xác suất, phải mô tả phân phối mà thuật toán sử dụng. Chỉ biết các lựa chọn có thể chưa đủ để xác định xác suất của chúng.

### 12.3. Lấy mẫu dữ liệu

Khi chọn một bản ghi từ tập dữ liệu, không gian mẫu có thể là tập các bản ghi hoặc tập các chỉ số bản ghi. Biến cố có thể là “bản ghi thuộc nhóm cần quan sát”. Nếu việc lấy mẫu không đồng đều, xác suất của biến cố cần tính theo trọng số của từng bản ghi, không chỉ đếm số phần tử.

### 12.4. Kiểm thử hệ thống

Trong kiểm thử, một phép thử có thể là một lần chạy với đầu vào được chọn ngẫu nhiên. Không gian mẫu là các kết quả quan sát được theo mô hình, còn biến cố có thể là “hệ thống phát sinh lỗi”, “thời gian phản hồi vượt ngưỡng” hoặc “đầu ra không thỏa điều kiện”.

Mô hình xác suất giúp định nghĩa câu hỏi kiểm thử rõ ràng, nhưng kết quả thực nghiệm và xác suất lý thuyết cần được phân biệt.

## 13. Quy trình mô hình hóa một bài toán xác suất

Khi bắt đầu một bài toán, hãy thực hiện:

1. **Mô tả phép thử:** xác định thao tác, điều kiện lặp lại và thông tin được quan sát.
2. **Chọn đơn vị kết quả:** xác định một kết quả sơ cấp là gì; có cần ghi nhận thứ tự hay không.
3. **Xây dựng không gian mẫu:** liệt kê hoặc mô tả tập tất cả kết quả có thể.
4. **Định nghĩa biến cố:** chuyển điều kiện bằng lời thành tập con của \(\Omega\).
5. **Xác định mô hình xác suất:** nêu phân phối hoặc giả thiết đồng khả năng.
6. **Tính hoặc suy luận:** dùng đếm, phép toán tập hợp và các tiên đề xác suất phù hợp.
7. **Kiểm tra:** xác suất phải nằm trong \([0,1]\), biến cố chắc chắn có xác suất 1, biến cố không thể có xác suất 0.

Nếu không gian mẫu chưa đầy đủ hoặc kết quả sơ cấp chưa được định nghĩa rõ, các phép tính về sau có thể đúng về đại số nhưng sai với phép thử thực tế.

## 14. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Bỏ sót kết quả có thể | Không gian mẫu không đầy đủ | Xét mọi khả năng theo mô tả phép thử |
| Gộp hai kết quả cần phân biệt | Biến cố phụ thuộc thứ tự hoặc thông tin đã bị mất | Chọn đơn vị kết quả phù hợp |
| Nhầm kết quả với biến cố | Kết quả là một phần tử, biến cố là một tập kết quả | Dùng \(\omega\in\Omega\) cho kết quả và \(A\subseteq\Omega\) cho biến cố |
| Cho rằng mọi kết quả đều đồng khả năng | Không gian mẫu không tự xác định phân phối | Nêu rõ giả thiết hoặc phân phối xác suất |
| Coi biến cố không thể và biến cố xác suất 0 luôn giống nhau | Trong không gian liên tục, biến cố khác rỗng có thể có xác suất 0 | Phân biệt cấu trúc tập hợp với giá trị xác suất |
| Cộng xác suất của hai biến cố có giao mà không trừ phần giao | Đối tượng trong giao bị đếm hai lần | Dùng công thức hợp hai biến cố |
| Dùng số phần tử để tính xác suất trong mô hình không đồng khả năng | Công thức cổ điển không áp dụng | Tính tổng xác suất các kết quả thuận lợi |
| Không nêu rõ có xét thứ tự hay không | Có thể tạo không gian mẫu và số kết quả khác nhau | Ghi quy ước thứ tự ngay từ đầu |
| Nhầm “hoặc” bao hàm với “hoặc loại trừ” | \(A\cup B\) cho phép cả hai cùng xảy ra | Nếu cần đúng một biến cố, mô tả \(A\triangle B\) hoặc điều kiện tương ứng |

## 15. Bài tập tự kiểm tra

**Câu 1.** Thế nào là phép thử ngẫu nhiên? Nêu hai ví dụ trong khoa học máy tính.

**Câu 2.** Viết không gian mẫu khi tung một xúc xắc sáu mặt.

**Câu 3.** Tung hai đồng xu và ghi nhận theo thứ tự. Viết không gian mẫu và biến cố “có đúng một mặt ngửa”.

**Câu 4.** Với xúc xắc sáu mặt, viết biến cố đối của “ra số lớn hơn 4”.

**Câu 5.** Cho \(A=\{2,4,6\}\) và \(B=\{4,5,6\}\) trong \(\Omega=\{1,2,3,4,5,6\}\). Tìm \(A\cap B\), \(A\cup B\) và \(A\setminus B\).

**Câu 6.** Khi nào được dùng công thức \(P(A)=|A|/|\Omega|\)?

**Câu 7.** Hai biến cố xung khắc có đặc điểm gì về giao và xác suất hợp?

**Câu 8.** Vì sao một biến cố có xác suất 0 trong không gian liên tục không nhất thiết là biến cố không thể?

### Gợi ý đáp án

1. Là quá trình có kết quả chưa biết trước nhưng có thể mô tả và lặp lại theo điều kiện xác định. Ví dụ chọn ngẫu nhiên pivot trong thuật toán; gửi gói tin qua kênh có khả năng mất gói.
2. \(\Omega=\{1,2,3,4,5,6\}\).
3. \(\Omega=\{NN,NS,SN,SS\}\); biến cố là \(\{NS,SN\}\).
4. Biến cố “ra số lớn hơn 4” là \(\{5,6\}\); biến cố đối là \(\{1,2,3,4\}\).
5. \(A\cap B=\{4,6\}\); \(A\cup B=\{2,4,5,6\}\); \(A\setminus B=\{2\}\).
6. Khi \(\Omega\) hữu hạn và mọi kết quả sơ cấp đồng khả năng.
7. \(A\cap B=\varnothing\) và \(P(A\cup B)=P(A)+P(B)\).
8. Một điểm đơn lẻ trong phân phối liên tục có thể thuộc không gian mẫu nhưng có xác suất bằng 0; xác suất 0 không đồng nghĩa tập rỗng.

## Kết luận

Phép thử ngẫu nhiên là quá trình có kết quả chưa biết trước; không gian mẫu \(\Omega\) chứa mọi kết quả có thể; biến cố \(A\) là tập con mô tả những kết quả thỏa một điều kiện. Các phép hợp, giao, hiệu và biến cố đối giúp kết hợp điều kiện bằng ngôn ngữ tập hợp. Khi không gian mẫu hữu hạn và các kết quả đồng khả năng, xác suất được tính bằng tỷ số số kết quả thuận lợi trên tổng số kết quả; trong mô hình tổng quát, xác suất tuân theo các tiên đề không âm, chuẩn hóa và cộng tính đếm được. Xác định rõ phép thử, đơn vị kết quả và giả thiết phân phối là bước đầu tiên để lập luận xác suất chính xác trong khoa học máy tính.
