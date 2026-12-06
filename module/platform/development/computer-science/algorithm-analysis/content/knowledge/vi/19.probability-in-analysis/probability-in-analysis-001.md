# Xác suất trong phân tích

## Không gian mẫu, biến cố và nguồn ngẫu nhiên

Phân tích xác suất mô tả chi phí của thuật toán khi một phần của dữ liệu hoặc quá trình thực thi được xem là ngẫu nhiên. Để lập luận chính xác, trước hết cần xác định điều gì có thể xảy ra, mỗi kết quả được mô tả ra sao, những tập kết quả nào ta quan tâm và tính ngẫu nhiên đến từ đâu. Các khái niệm nền tảng là **không gian mẫu**, **biến cố**, **xác suất** và **nguồn ngẫu nhiên**.

Một lỗi thường gặp là nói “đầu vào ngẫu nhiên” hoặc “thuật toán chọn ngẫu nhiên” mà không xác định không gian các kết quả có thể có. Hai mô hình này khác nhau: đầu vào có thể được lấy từ một phân bố trong khi thuật toán hoàn toàn xác định; ngược lại, đầu vào có thể cố định nhưng thuật toán vẫn dùng các lựa chọn ngẫu nhiên nội bộ. Nếu cả hai cùng ngẫu nhiên, mô hình phải thể hiện cả hai nguồn và mối quan hệ giữa chúng.

Bài học thuộc chương **Xác suất trong phân tích** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Không gian mẫu và biến cố là nền tảng để xây dựng mô hình cho phân tích trung bình, thời gian chạy kỳ vọng, thuật toán ngẫu nhiên và xác suất thành công.

Sau bài học, người học có thể:

- Xác định phép thử ngẫu nhiên và liệt kê các kết quả có thể xảy ra.
- Định nghĩa không gian mẫu \(\Omega\) và biến cố \(A\subseteq\Omega\).
- Phân biệt kết quả đơn lẻ, biến cố và biến ngẫu nhiên.
- Kiểm tra các tiên đề xác suất và sử dụng quy tắc cộng, quy tắc nhân.
- Tính xác suất bằng cách đếm khi các kết quả sơ cấp đồng khả năng.
- Sử dụng xác suất có điều kiện và tính độc lập đúng giả định.
- Phân biệt nguồn ngẫu nhiên từ đầu vào với nguồn ngẫu nhiên nội bộ của thuật toán.
- Mô hình hóa thuật toán ngẫu nhiên bằng một đầu vào cố định và một dãy lựa chọn ngẫu nhiên.
- Giải thích vai trò của hạt giống, bộ sinh số giả ngẫu nhiên và khả năng tái lập thí nghiệm.
- Nhận diện ảnh hưởng của mô hình đối thủ khi phân tích thuật toán ngẫu nhiên.
- Xác định biến cố liên quan đến thời gian chạy, kết quả đúng hoặc số lần va chạm.
- Trình bày rõ giả định xác suất trước khi suy ra kết luận về hiệu năng.

## 1. Phép thử ngẫu nhiên và kết quả

Một phép thử ngẫu nhiên là một quá trình có thể tạo ra nhiều kết quả khác nhau, trong khi trước khi thực hiện ta chưa biết chắc kết quả nào sẽ xuất hiện. Mô hình xác suất mô tả tập kết quả có thể và mức độ có khả năng của các kết quả đó.

Ví dụ:

- Tung một đồng xu: kết quả có thể là ngửa hoặc sấp.
- Tung một con xúc xắc sáu mặt: kết quả có thể là một trong các số 1 đến 6.
- Chọn ngẫu nhiên một phần tử trong mảng: kết quả là chỉ số hoặc giá trị của phần tử được chọn.
- Trộn ngẫu nhiên một dãy n phần tử: kết quả là một hoán vị của dãy.
- Chọn pivot ngẫu nhiên trong quicksort: kết quả là phần tử được chọn làm pivot.

Cần phân biệt phép thử với một kết quả cụ thể. “Tung đồng xu” là phép thử; “ngửa” là một kết quả. “Chọn pivot” là phép thử; “phần tử ở vị trí thứ ba được chọn” là một kết quả.

### 1.1. Kết quả sơ cấp

Một kết quả sơ cấp là một kết quả được mô hình xem như một khả năng riêng biệt. Tập tất cả kết quả sơ cấp tạo nên không gian mẫu.

Kết quả sơ cấp không nhất thiết phải là một con số. Nó có thể là:

- Một chuỗi ký tự.
- Một chỉ số.
- Một hoán vị.
- Một tập con.
- Một dãy bit.
- Một trạng thái của thuật toán sau khi thực hiện lựa chọn ngẫu nhiên.

Ví dụ, khi chọn ngẫu nhiên một phần tử từ mảng có ba phần tử A, B, C, ta có thể chọn không gian mẫu là:

\[
\Omega=\{A,B,C\}
\]

Nếu hai phần tử có cùng giá trị nhưng nằm ở hai vị trí khác nhau, nên dùng chỉ số để phân biệt kết quả sơ cấp. Chọn vị trí 1 và chọn vị trí 2 là hai kết quả khác nhau, ngay cả khi giá trị được lưu giống nhau.

### 1.2. Không gian mẫu

Không gian mẫu, thường ký hiệu \(\Omega\), là tập hợp tất cả kết quả sơ cấp có thể xảy ra trong phép thử đang mô hình hóa.

Ví dụ:

- Tung một đồng xu một lần: \(\Omega=\{N,S\}\).
- Tung xúc xắc: \(\Omega=\{1,2,3,4,5,6\}\).
- Chọn một chỉ số trong mảng n phần tử: \(\Omega=\{0,1,\ldots,n-1\}\).
- Trộn n phần tử phân biệt: \(\Omega\) là tập mọi hoán vị của n phần tử, có \(n!\) kết quả.
- Sinh một chuỗi bit dài k: \(\Omega=\{0,1\}^k\), có \(2^k\) kết quả.

Không gian mẫu phụ thuộc câu hỏi. Nếu chỉ quan tâm phần tử nào được chọn, có thể dùng tập các phần tử. Nếu cần phân biệt hai bản ghi có giá trị giống nhau, phải mô hình hóa bằng chỉ số hoặc định danh bản ghi.

### 1.3. Mô hình phải bao quát đủ kết quả

Không gian mẫu cần bao gồm mọi kết quả mà mô hình cho phép. Nếu bỏ sót một khả năng có xác suất dương, phép tính xác suất có thể sai.

Ví dụ, khi tìm kiếm trong mảng, nếu khóa có thể không xuất hiện thì không gian kết quả không chỉ gồm các vị trí 1 đến n. Cần thêm kết quả “không tìm thấy”.

Nếu thuật toán có thể thất bại do hết bộ nhớ, lỗi I/O hoặc hủy thực thi, ta có thể cần đưa các trạng thái thất bại đó vào mô hình nếu chúng nằm trong phạm vi phân tích. Không nên lặng lẽ loại bỏ kết quả bất lợi chỉ để có một công thức đơn giản.

## 2. Biến cố là tập con của không gian mẫu

Một biến cố là một tập con của không gian mẫu. Biến cố xảy ra khi kết quả của phép thử thuộc tập đó.

Nếu \(\Omega=\{1,2,3,4,5,6\}\) là kết quả tung xúc xắc, biến cố “ra số chẵn” là:

\[
A=\{2,4,6\}
\]

Biến cố “ra số lớn hơn 4” là:

\[
B=\{5,6\}
\]

Một kết quả sơ cấp là một phần tử của \(\Omega\), còn biến cố có thể chứa một hoặc nhiều kết quả sơ cấp.

### 2.1. Biến cố đơn và biến cố ghép

Biến cố chỉ chứa một kết quả sơ cấp được gọi là biến cố đơn trong mô hình rời rạc. Ví dụ, “chọn đúng vị trí 2” có thể là \(\{2\}\).

Biến cố ghép chứa nhiều kết quả. Ví dụ, “chọn một vị trí trong nửa đầu mảng” có thể là:

\[
A=\{0,1,\ldots,\lfloor n/2\rfloor-1\}
\]

Biến cố rỗng \(\varnothing\) không chứa kết quả nào và không thể xảy ra. Biến cố chắc chắn là toàn bộ không gian mẫu \(\Omega\).

### 2.2. Phép toán trên biến cố

Các phép toán tập hợp diễn tả mối quan hệ giữa biến cố:

- \(A\cup B\): A hoặc B xảy ra, có thể cùng xảy ra.
- \(A\cap B\): cả A và B cùng xảy ra.
- \(A^c=\Omega\setminus A\): A không xảy ra.
- \(A\setminus B\): A xảy ra nhưng B không xảy ra.

Ví dụ với xúc xắc:

\[
A=\{2,4,6\},\quad B=\{5,6\}
\]

Khi đó:

\[
A\cup B=\{2,4,5,6\}
\]

\[
A\cap B=\{6\}
\]

\[
A^c=\{1,3,5\}
\]

Các phép toán này đặc biệt hữu ích khi phân tích lỗi. Nếu A là “thuật toán trả kết quả sai” và B là “thuật toán vượt giới hạn thời gian”, thì \(A\cup B\) là biến cố thuật toán gặp ít nhất một trong hai vấn đề; \(A\cap B\) là biến cố cả hai cùng xảy ra.

### 2.3. Biến cố xung khắc

Hai biến cố A và B xung khắc nếu:

\[
A\cap B=\varnothing
\]

Chúng không thể xảy ra đồng thời trong một lần thử.

Ví dụ khi chọn một chỉ số duy nhất, biến cố “chọn vị trí 0” và “chọn vị trí 1” xung khắc.

Không nên nhầm xung khắc với độc lập. Hai biến cố xung khắc có xác suất dương thường không độc lập: nếu A đã xảy ra thì B chắc chắn không xảy ra.

## 3. Xác suất và các tiên đề cơ bản

Một mô hình xác suất gán cho mỗi biến cố A một số \(P(A)\) trong đoạn [0,1]. Số này biểu thị mức độ mà mô hình gán cho khả năng A xảy ra.

Một xác suất hợp lệ thỏa ba tiên đề Kolmogorov:

1. **Không âm:** \(P(A)\ge0\) với mọi biến cố A.
2. **Chuẩn hóa:** \(P(\Omega)=1\).
3. **Cộng tính đếm được:** với các biến cố đôi một xung khắc \(A_1,A_2,\ldots\), xác suất hợp của chúng bằng tổng các xác suất.

Với hai biến cố xung khắc:

\[
P(A\cup B)=P(A)+P(B)
\]

Từ các tiên đề, ta có:

\[
P(\varnothing)=0
\]

và:

\[
P(A^c)=1-P(A)
\]

### 3.1. Quy tắc cộng tổng quát

Nếu A và B có thể cùng xảy ra, không được cộng trực tiếp xác suất vì phần giao sẽ bị đếm hai lần.

Công thức đúng là:

\[
P(A\cup B)=P(A)+P(B)-P(A\cap B)
\]

Ví dụ, với xúc xắc công bằng:

- A: ra số chẵn, \(P(A)=3/6\).
- B: ra số lớn hơn 4, \(P(B)=2/6\).
- \(A\cap B=\{6\}\), nên \(P(A\cap B)=1/6\).

Do đó:

\[
P(A\cup B)=\frac{3}{6}+\frac{2}{6}-\frac{1}{6}
=\frac{4}{6}
\]

### 3.2. Quy tắc nhân và xác suất có điều kiện

Xác suất có điều kiện của A khi B đã xảy ra được định nghĩa, nếu \(P(B)>0\), là:

\[
P(A\mid B)=\frac{P(A\cap B)}{P(B)}
\]

Suy ra quy tắc nhân:

\[
P(A\cap B)=P(A\mid B)P(B)
\]

Cũng có thể viết:

\[
P(A\cap B)=P(B\mid A)P(A)
\]

Công thức này hữu ích khi một bước ngẫu nhiên làm thay đổi các khả năng của bước sau. Ví dụ, khi rút phần tử không hoàn lại, xác suất ở lượt thứ hai phụ thuộc kết quả lượt đầu.

### 3.3. Xác suất của hợp nhiều biến cố

Với các biến cố đôi một xung khắc, xác suất hợp là tổng các xác suất. Nếu chúng không xung khắc, cần xử lý các phần giao. Với nhiều biến cố, có thể dùng nguyên lý bao hàm – loại trừ.

Với ba biến cố:

\[
\begin{aligned}
P(A\cup B\cup C)
={}&P(A)+P(B)+P(C)\\
&-P(A\cap B)-P(A\cap C)-P(B\cap C)\\
&+P(A\cap B\cap C)
\end{aligned}
\]

Trong phân tích thuật toán, công thức này có thể dùng để tính xác suất xảy ra ít nhất một loại lỗi, ít nhất một va chạm hoặc ít nhất một sự kiện vượt ngưỡng.

## 4. Khi nào có thể dùng cách đếm đồng khả năng?

Nếu không gian mẫu hữu hạn và mọi kết quả sơ cấp có xác suất bằng nhau, xác suất của biến cố A là:

\[
P(A)=\frac{|A|}{|\Omega|}
\]

Đây là quy tắc đếm cổ điển. Điều kiện đồng khả năng rất quan trọng.

### 4.1. Ví dụ chọn chỉ số đều

Một thuật toán chọn một trong n chỉ số với xác suất như nhau:

\[
\Omega=\{0,1,\ldots,n-1\}
\]

Mỗi chỉ số có xác suất 1/n.

Nếu A là biến cố chọn một trong k chỉ số đầu tiên, với \(0\le k\le n\), thì:

\[
P(A)=\frac{k}{n}
\]

Nếu k = 0, biến cố không thể xảy ra. Nếu k = n, biến cố chắc chắn xảy ra.

### 4.2. Ví dụ hoán vị đều

Một thuật toán trộn n phần tử phân biệt và mọi hoán vị có xác suất như nhau. Không gian mẫu có:

\[
|\Omega|=n!
\]

Nếu quan tâm một phần tử cụ thể đứng đầu, số hoán vị thuận lợi là \((n-1)!\). Vì vậy:

\[
P(\text{phần tử x đứng đầu})
=\frac{(n-1)!}{n!}
=\frac{1}{n}
\]

Nếu quan tâm thứ tự tương đối của hai phần tử x và y, trong mọi hoán vị đều có xác suất 1/2 để x đứng trước y, giả sử x và y phân biệt.

### 4.3. Không phải mọi kết quả trong danh sách đều đồng khả năng

Một không gian mẫu có thể liệt kê các kết quả nhưng không mặc nhiên làm chúng có xác suất bằng nhau.

Ví dụ, nếu một thuật toán chọn chỉ số bằng cách lấy một số ngẫu nhiên từ 0 đến 2^k-1 rồi lấy modulo n, các chỉ số có thể có xác suất khác nhau khi n không chia hết 2^k. Cách liệt kê n chỉ số không đủ để kết luận mỗi chỉ số có xác suất 1/n.

Trước khi dùng công thức |A|/|Ω|, cần chứng minh các kết quả sơ cấp đồng khả năng.

## 5. Không gian mẫu rời rạc và liên tục

Trong phân tích thuật toán, không gian mẫu thường rời rạc vì dữ liệu là dãy bit, chỉ số, hoán vị hoặc lựa chọn từ tập hữu hạn. Tuy nhiên, một số mô hình dùng biến ngẫu nhiên liên tục.

### 5.1. Không gian mẫu rời rạc

Không gian mẫu rời rạc có hữu hạn hoặc đếm được kết quả. Ta có thể gán xác suất cho từng kết quả sơ cấp.

Ví dụ:

- Chọn một phần tử trong mảng.
- Sinh một bit.
- Chọn một hoán vị.
- Số lần va chạm trong một bảng băm có kích thước cố định.
- Số bước thuật toán thực hiện.

Với không gian rời rạc, xác suất biến cố là tổng xác suất của các kết quả thuộc biến cố đó.

### 5.2. Không gian mẫu liên tục

Một biến ngẫu nhiên liên tục có thể nhận giá trị trong một khoảng thực. Ví dụ, mô hình hóa một giá trị ngẫu nhiên đều trong [0,1].

Với phân bố liên tục, xác suất một giá trị chính xác thường bằng 0; xác suất được tính cho khoảng hoặc tập có độ dài/diện tích/khối lượng phù hợp.

Nếu X phân bố đều trên [0,1], thì:

\[
P(a\le X\le b)=b-a
\]

với \(0\le a\le b\le1\).

Không nên dùng phép đếm số điểm trong khoảng liên tục như thể mọi điểm có xác suất dương bằng nhau. Cần dùng hàm mật độ hoặc hàm phân phối.

### 5.3. Mô hình liên tục trong thuật toán

Một số phân tích xem khóa hoặc tọa độ là số thực để đơn giản hóa phép tính. Đây có thể là mô hình xấp xỉ cho dữ liệu số hữu hạn. Khi triển khai trên máy tính, giá trị thường được biểu diễn bằng số dấu phẩy động với tập giá trị hữu hạn và sai số làm tròn.

Nếu kết luận phụ thuộc vào giả định liên tục, cần nói rõ đó là mô hình toán học; không tự động xem nó là mô tả chính xác mọi dữ liệu máy tính.

## 6. Biến ngẫu nhiên

Biến ngẫu nhiên là một hàm ánh xạ mỗi kết quả sơ cấp trong không gian mẫu sang một giá trị số.

Ký hiệu biến ngẫu nhiên thường dùng chữ in hoa như X, Y hoặc T. Ví dụ:

- X: chỉ số được chọn ngẫu nhiên.
- Y: số lần va chạm trong bảng băm.
- T: số phép so sánh của thuật toán.
- S: lượng bộ nhớ sử dụng.
- I: biến chỉ báo cho một sự kiện.

Nếu phép thử chọn một chỉ số trong \(\{0,\ldots,n-1\}\), biến ngẫu nhiên X có thể trả về chính chỉ số đó. Nếu chỉ quan tâm có chọn nửa đầu hay không, ta có thể định nghĩa biến chỉ báo:

\[
I=
\begin{cases}
1 & \text{nếu chọn nửa đầu}\\
0 & \text{nếu không}
\end{cases}
\]

### 6.1. Phân phối của biến ngẫu nhiên

Phân phối mô tả xác suất biến ngẫu nhiên nhận từng giá trị hoặc thuộc từng khoảng.

Với biến rời rạc X:

\[
P(X=x)
\]

là xác suất X nhận giá trị x.

Hàm phân phối tích lũy (CDF) là:

\[
F_X(t)=P(X\le t)
\]

Với biến liên tục có mật độ f_X, xác suất trên một khoảng được tính bằng tích phân mật độ trên khoảng đó.

Trong phân tích thuật toán, phân phối của T cho biết không chỉ thời gian kỳ vọng mà còn mức độ phân tán và xác suất thời gian vượt ngưỡng.

### 6.2. Biến chỉ báo

Với biến cố A, biến chỉ báo \(I_A\) được định nghĩa bằng 1 khi A xảy ra và 0 khi A không xảy ra.

Kỳ vọng của nó là:

\[
\mathbb{E}[I_A]=P(A)
\]

Biến chỉ báo giúp đếm sự kiện. Nếu X là số lần xảy ra trong n vị trí, ta có thể viết:

\[
X=I_1+I_2+\cdots+I_n
\]

Theo tính tuyến tính của kỳ vọng:

\[
\mathbb{E}[X]=\sum_{i=1}^{n}\mathbb{E}[I_i]
=\sum_{i=1}^{n}P(A_i)
\]

Kết quả này đúng ngay cả khi các biến chỉ báo không độc lập.

### 6.3. Vì sao biến ngẫu nhiên hữu ích?

Một biến cố chỉ trả lời một câu hỏi có/không. Một biến ngẫu nhiên có thể đo mức độ của một đại lượng.

Ví dụ:

- Biến cố A: thuật toán hoàn thành trong 1 giây.
- Biến ngẫu nhiên T: thời gian chạy.
- Biến cố \(T>1\): thuật toán vượt ngưỡng một giây.
- Biến cố \(T=\infty\): thuật toán không kết thúc trong mô hình có thể không dừng.

Để phân tích hiệu năng, ta thường cần phân phối của T, kỳ vọng \(\mathbb{E}[T]\), phương sai hoặc xác suất vượt ngưỡng.

## 7. Độc lập và phụ thuộc

Hai biến cố A và B độc lập nếu việc biết A xảy ra không làm thay đổi xác suất B:

\[
P(A\mid B)=P(A)
\]

khi \(P(B)>0\).

Điều này tương đương:

\[
P(A\cap B)=P(A)P(B)
\]

Độc lập là một giả định quan trọng trong nhiều phân tích xác suất. Không được tự động coi các lần chọn hoặc các sự kiện liên tiếp là độc lập.

### 7.1. Ví dụ độc lập

Tung một đồng xu công bằng hai lần, với hai lần tung không ảnh hưởng nhau.

Không gian mẫu:

\[
\Omega=\{NN,NS,SN,SS\}
\]

Nếu mỗi chuỗi có xác suất 1/4:

- A: lần đầu ra ngửa, \(P(A)=1/2\).
- B: lần thứ hai ra ngửa, \(P(B)=1/2\).
- \(P(A\cap B)=1/4=P(A)P(B)\).

Vì vậy A và B độc lập.

### 7.2. Ví dụ phụ thuộc: lấy không hoàn lại

Một hộp có hai thẻ đỏ và một thẻ xanh. Lấy hai thẻ liên tiếp không hoàn lại.

Biến cố A: thẻ đầu tiên đỏ. Biến cố B: thẻ thứ hai đỏ.

Ta có:

\[
P(A)=\frac{2}{3}
\]

Nếu thẻ đầu tiên đỏ, còn một thẻ đỏ và một thẻ xanh:

\[
P(B\mid A)=\frac{1}{2}
\]

Do đó:

\[
P(A\cap B)=\frac{2}{3}\cdot\frac{1}{2}
=\frac{1}{3}
\]

Trong khi:

\[
P(A)P(B)=\frac{2}{3}\cdot\frac{2}{3}
=\frac{4}{9}
\]

Hai biến cố không độc lập.

### 7.3. Độc lập từng cặp và độc lập toàn bộ

Một tập nhiều biến ngẫu nhiên độc lập toàn bộ nếu mọi tổ hợp biến cố tương ứng có xác suất bằng tích các xác suất thành phần. Độc lập từng cặp không luôn đủ để suy ra độc lập toàn bộ.

Trong phân tích thuật toán, khi cần dùng tích xác suất của nhiều sự kiện, hãy xác định đúng loại độc lập đang có. Không nên suy ra độc lập toàn bộ chỉ từ việc từng cặp có vẻ không liên quan.

## 8. Nhiều bước ngẫu nhiên và không gian mẫu tích

Nếu một thuật toán thực hiện nhiều lựa chọn ngẫu nhiên, kết quả toàn bộ có thể được mô hình hóa bằng một bộ các kết quả thành phần.

Ví dụ, thuật toán tung đồng xu ba lần có không gian mẫu là:

\[
\Omega=\{N,S\}^3
\]

Mỗi kết quả là một bộ ba. Nếu các lần tung độc lập và đồng xu công bằng, có \(2^3=8\) chuỗi đồng khả năng.

Với hai phép thử có không gian mẫu \(\Omega_1\) và \(\Omega_2\), không gian mẫu tích là:

\[
\Omega=\Omega_1\times\Omega_2
\]

Nếu hai thành phần độc lập, xác suất của một cặp kết quả bằng tích xác suất từng thành phần.

### 8.1. Dãy lựa chọn ngẫu nhiên của thuật toán

Một cách mô hình hóa thuật toán ngẫu nhiên là xem nó nhận một dãy bit hoặc một dãy lựa chọn:

\[
r=(r_1,r_2,\ldots,r_k)
\]

Thuật toán kết hợp đầu vào x với dãy r để tạo quá trình thực thi. Khi cố định x, sự khác nhau giữa các lần chạy đến từ r.

Ví dụ, quicksort ngẫu nhiên có thể dùng một lựa chọn pivot tại mỗi lời gọi đệ quy. Dãy các pivot được chọn quyết định cây đệ quy và số phép so sánh.

### 8.2. Không gian mẫu phụ thuộc đường chạy

Một thuật toán có thể chỉ cần lựa chọn ngẫu nhiên tiếp theo nếu một nhánh cụ thể được thực hiện. Khi đó số lựa chọn thực tế có thể phụ thuộc các lựa chọn trước.

Có thể mô hình hóa bằng một dãy đủ dài các bit ngẫu nhiên, trong đó thuật toán chỉ đọc những bit cần thiết. Các bit chưa dùng không ảnh hưởng đến kết quả.

Cách mô hình hóa này giúp giữ một không gian mẫu cố định ngay cả khi độ dài đường chạy thay đổi.

## 9. Nguồn ngẫu nhiên trong phân tích thuật toán

Cụm từ “ngẫu nhiên” có thể chỉ nhiều nguồn khác nhau. Phải xác định nguồn nào đang được xem là ngẫu nhiên để tránh nhầm lẫn trong công thức.

### 9.1. Ngẫu nhiên từ dữ liệu đầu vào

Dữ liệu đầu vào được mô hình hóa bằng một phân bố. Ví dụ:

- Các khóa được lấy độc lập từ một miền.
- Vị trí truy vấn phân bố theo tần suất sử dụng.
- Đồ thị được sinh theo một mô hình xác suất.
- Dữ liệu đến theo một quá trình ngẫu nhiên.

Thuật toán có thể hoàn toàn xác định. Khi đầu vào thay đổi theo phân bố, thời gian chạy trở thành biến ngẫu nhiên theo dữ liệu.

Đây là cơ sở của phân tích trung bình theo phân bố đầu vào.

### 9.2. Ngẫu nhiên nội bộ của thuật toán

Thuật toán chủ động đưa ra lựa chọn ngẫu nhiên trong quá trình chạy, ví dụ:

- Chọn pivot ngẫu nhiên trong quicksort.
- Chọn mẫu ngẫu nhiên để ước lượng.
- Chọn vị trí bắt đầu trong một phép thử.
- Dùng ngẫu nhiên để phá hòa giữa các lựa chọn.
- Dùng hàm băm có hạt giống ngẫu nhiên.

Trong mô hình này, đầu vào có thể cố định. Chi phí hoặc kết quả của thuật toán vẫn ngẫu nhiên do các lựa chọn nội bộ.

### 9.3. Ngẫu nhiên từ cấu trúc dữ liệu hoặc thư viện

Một thư viện có thể dùng hạt giống ngẫu nhiên để:

- Xây dựng bảng băm chống các mẫu khóa gây va chạm.
- Tạo cấu trúc skip list ngẫu nhiên.
- Chọn thứ tự xử lý để giảm thiên lệch.
- Lấy mẫu hoặc xáo trộn dữ liệu.

Khi dùng thư viện, người phân tích cần biết hạt giống được tạo một lần hay mỗi thao tác, thuật toán có bảo đảm xác suất nào và cách tái lập kết quả ra sao.

### 9.4. Ngẫu nhiên từ môi trường

Môi trường hệ thống có thể tạo ra các yếu tố khó dự đoán như:

- Lịch chạy của luồng.
- Độ trễ mạng.
- Thứ tự thông điệp đến.
- Thời gian hoàn thành I/O.
- Nhiễu từ các tiến trình khác.

Không phải mọi yếu tố biến động đều nên được mô hình hóa như ngẫu nhiên độc lập. Ví dụ, tải mạng có thể có tương quan theo thời gian; độ trễ I/O có thể phụ thuộc kích thước yêu cầu và trạng thái cache.

Nếu phân tích hiệu năng thực tế, cần xác định phạm vi môi trường và phân bố đo được hoặc mô hình được giả định.

### 9.5. Bảng phân biệt nguồn ngẫu nhiên

| Nguồn | Điều được xem là ngẫu nhiên | Ví dụ | Thuật toán có thể xác định không? |
|---|---|---|---|
| Đầu vào | Dữ liệu hoặc truy vấn | Khóa được lấy từ phân bố | Có |
| Nội bộ thuật toán | Các lựa chọn trong khi chạy | Pivot ngẫu nhiên | Không theo kết quả lựa chọn |
| Cấu trúc dữ liệu/thư viện | Hạt giống hoặc cấu trúc được sinh | Hash seed, skip list | Có thể không |
| Môi trường | Lịch chạy, I/O, mạng | Thời gian phản hồi | Thuật toán logic có thể xác định |

## 10. Mô hình xác suất cho thuật toán ngẫu nhiên

Để phân tích thuật toán ngẫu nhiên, ta thường tách đầu vào x và các lựa chọn ngẫu nhiên r.

Ký hiệu:

\[
T(x,r)
\]

là chi phí khi thuật toán chạy trên đầu vào x và sử dụng dãy lựa chọn r.

Có thể nghiên cứu các đại lượng khác nhau:

- Cố định x, lấy kỳ vọng theo r.
- Lấy x theo một phân bố P rồi tính kỳ vọng theo x.
- Lấy kỳ vọng kết hợp theo cả x và r.
- Xét xác suất thuật toán trả kết quả sai.
- Xét xác suất chi phí vượt một ngưỡng.

### 10.1. Đầu vào cố định, lựa chọn ngẫu nhiên

Với đầu vào x cố định, thời gian chạy kỳ vọng là:

\[
\mathbb{E}_{r}[T(x,r)]
\]

Ví dụ, randomized quicksort có thể chạy trên cùng một mảng nhưng tạo ra các cây phân hoạch khác nhau tùy pivot.

Kết quả kỳ vọng này không yêu cầu đầu vào được lấy ngẫu nhiên. Nó chỉ yêu cầu mô hình phân bố cho các lựa chọn của thuật toán.

### 10.2. Đầu vào ngẫu nhiên, thuật toán xác định

Nếu thuật toán xác định và đầu vào X là biến ngẫu nhiên, thời gian chạy là:

\[
T(X)
\]

Kỳ vọng:

\[
\mathbb{E}_{X}[T(X)]
\]

Ví dụ, một thuật toán tìm kiếm xác định có thể được phân tích theo phân bố vị trí truy vấn.

### 10.3. Cả đầu vào và thuật toán đều ngẫu nhiên

Nếu X và R cùng ngẫu nhiên, chi phí là \(T(X,R)\). Nếu X và R độc lập:

\[
P(X=x,R=r)=P(X=x)P(R=r)
\]

và kỳ vọng kết hợp được tính trên không gian tích.

Nếu chúng phụ thuộc, phải dùng phân bố chung hoặc xác suất có điều kiện:

\[
P(X=x,R=r)=P(R=r\mid X=x)P(X=x)
\]

Không được nhân hai xác suất biên nếu chưa chứng minh độc lập.

## 11. Đối thủ và thứ tự chọn đầu vào

Phân tích thuật toán ngẫu nhiên còn phụ thuộc ai hoặc điều gì chọn đầu vào, và thời điểm lựa chọn đó xảy ra.

### 11.1. Đối thủ chọn trước khi biết ngẫu nhiên

Trong mô hình đối thủ không quan sát ngẫu nhiên (oblivious adversary), đầu vào hoặc chuỗi thao tác được chọn trước khi các lựa chọn ngẫu nhiên của thuật toán được tiết lộ.

Thuật toán có thể dùng ngẫu nhiên để tránh một mẫu đầu vào cố định gây ra hành vi xấu. Phân tích kỳ vọng thường cố định đầu vào rồi lấy kỳ vọng theo ngẫu nhiên nội bộ.

### 11.2. Đối thủ thích nghi

Trong mô hình đối thủ thích nghi (adaptive adversary), đối thủ có thể quan sát một phần trạng thái hoặc kết quả trước đó rồi chọn thao tác tiếp theo.

Khi đó, chuỗi thao tác có thể phụ thuộc vào các lựa chọn ngẫu nhiên đã xảy ra. Phân bố của bước tiếp theo không nhất thiết độc lập với lịch sử.

Ví dụ, nếu đối thủ quan sát cấu trúc dữ liệu sau mỗi lần chèn rồi chọn khóa tiếp theo dựa trên trạng thái hiện tại, ta không thể đơn giản giả định chuỗi khóa cố định và độc lập.

### 11.3. Vì sao mô hình đối thủ quan trọng?

Một bảo đảm kỳ vọng đúng với đầu vào được chọn trước không tự động đúng với đầu vào được chọn thích nghi sau khi quan sát ngẫu nhiên.

Khi nêu kết quả, cần ghi rõ:

- Đối thủ chọn toàn bộ đầu vào trước hay từng phần?
- Đối thủ có nhìn thấy hạt giống hoặc lựa chọn ngẫu nhiên không?
- Đối thủ quan sát kết quả trung gian nào?
- Phân tích lấy kỳ vọng theo ngẫu nhiên nào?
- Cận đúng cho mọi đầu vào cố định hay cho mọi chiến lược thích nghi?

Đây là phần của mô hình toán học, không phải chi tiết triển khai phụ.

## 12. Hạt giống và bộ sinh số giả ngẫu nhiên

Máy tính thông thường không cần tạo ra một nguồn vật lý mới cho mỗi lần gọi hàm random. Nhiều chương trình dùng bộ sinh số giả ngẫu nhiên (PRNG).

PRNG là một thuật toán xác định tạo ra dãy giá trị trông có vẻ ngẫu nhiên dựa trên trạng thái ban đầu gọi là hạt giống (seed).

### 12.1. Hạt giống

Nếu dùng cùng thuật toán PRNG và cùng seed, chương trình thường tạo cùng dãy giá trị. Điều này hữu ích để tái lập lỗi và thí nghiệm.

Nếu mỗi lần chạy dùng seed khác nhau, các lần chạy có thể tạo các dãy khác nhau. Tuy nhiên, không nên mặc nhiên xem các đầu ra PRNG là các biến ngẫu nhiên độc lập hoàn hảo; chất lượng phụ thuộc bộ sinh và cách sử dụng.

### 12.2. Tái lập thí nghiệm

Khi benchmark hoặc kiểm tra thuật toán ngẫu nhiên, nên ghi lại:

- Thuật toán PRNG và phiên bản thư viện.
- Seed.
- Kích thước và cách sinh dữ liệu.
- Các tham số phân bố.
- Số lần chạy.
- Phiên bản chương trình và môi trường đo.

Nếu chỉ ghi “chạy ngẫu nhiên 100 lần”, người khác có thể không tái tạo được cùng chuỗi lựa chọn hoặc dữ liệu.

### 12.3. PRNG và nguồn entropy

PRNG thông thường là xác định sau khi seed được cố định. Seed có thể được lấy từ đồng hồ, hệ điều hành hoặc nguồn entropy khác.

Trong phân tích thuật toán, ta thường trừu tượng hóa PRNG như nguồn lựa chọn ngẫu nhiên theo mô hình đã nêu. Trong hệ thống bảo mật, yêu cầu về tính khó đoán và chất lượng entropy nghiêm ngặt hơn; một PRNG phục vụ mô phỏng không nhất thiết phù hợp cho mục đích mật mã.

## 13. Ví dụ: chọn pivot ngẫu nhiên

Giả sử một mảng có năm phần tử phân biệt được xếp theo thứ tự khóa:

\[
A=[10,20,30,40,50]
\]

Thuật toán chọn một pivot bằng cách chọn đều một trong năm vị trí.

Không gian mẫu:

\[
\Omega=\{1,2,3,4,5\}
\]

Mỗi kết quả có xác suất 1/5.

Định nghĩa các biến cố:

- \(A_1\): chọn phần tử nhỏ nhất.
- \(A_2\): chọn phần tử lớn nhất.
- \(A_3\): chọn phần tử trung vị.

Ta có:

\[
P(A_1)=P(A_2)=P(A_3)=\frac{1}{5}
\]

Biến cố chọn pivot ở một trong hai đầu là:

\[
A_{\mathrm{edge}}=\{1,5\}
\]

nên:

\[
P(A_{\mathrm{edge}})=\frac{2}{5}
\]

Biến cố chọn pivot ở một trong ba vị trí giữa là:

\[
A_{\mathrm{middle}}=\{2,3,4\}
\]

và:

\[
P(A_{\mathrm{middle}})=\frac{3}{5}
\]

### 13.1. Biến cố và chi phí phân hoạch

Pivot ở giữa theo thứ hạng thường tạo hai phân vùng cân bằng hơn so với pivot nhỏ nhất hoặc lớn nhất. Tuy nhiên, một lần chọn pivot không tự nó xác định toàn bộ thời gian quicksort; các lời gọi đệ quy tiếp theo còn có các lựa chọn ngẫu nhiên khác.

Để phân tích thời gian, ta cần định nghĩa biến ngẫu nhiên T là tổng số phép so sánh hoặc tổng chi phí. Sau đó, lập quan hệ giữa T và các phân vùng sinh ra bởi pivot.

### 13.2. Nhiều lần chọn pivot

Nếu thuật toán chọn pivot độc lập và đều ở mỗi lời gọi, xác suất của một chuỗi lựa chọn cụ thể bằng tích các xác suất thành phần, với điều kiện các không gian lựa chọn và quy tắc chọn được xác định.

Nhưng kích thước phân vùng ở lời gọi tiếp theo phụ thuộc pivot trước đó. Vì vậy, không gian lựa chọn ở các bước sau có thể khác nhau. Không được coi mọi lời gọi đệ quy có cùng số lựa chọn hoặc cùng phân phối nếu kích thước bài toán đã thay đổi.

## 14. Ví dụ: biến cố va chạm trong bảng băm

Giả sử có N khóa được băm vào một bảng có B bucket. Để xây dựng mô hình đơn giản, giả sử mỗi khóa được ánh xạ độc lập và đều đến một trong B bucket.

Không gian mẫu cho N khóa có thể mô tả bằng bộ:

\[
\Omega=\{0,1,\ldots,B-1\}^{N}
\]

Mỗi kết quả là một dãy N bucket được gán cho các khóa.

### 14.1. Biến cố hai khóa va chạm

Với hai khóa phân biệt i và j, biến cố:

\[
A_{ij}=\{h(i)=h(j)\}
\]

Nếu các giá trị băm độc lập và đều, thì:

\[
P(A_{ij})=\frac{1}{B}
\]

Đây là xác suất của một cặp khóa cụ thể va chạm.

### 14.2. Số cặp va chạm

Định nghĩa biến chỉ báo \(I_{ij}=1\) nếu cặp i,j va chạm, ngược lại bằng 0.

Tổng số cặp va chạm:

\[
X=\sum_{1\le i<j\le N}I_{ij}
\]

Dùng tính tuyến tính của kỳ vọng:

\[
\mathbb{E}[X]
=\sum_{1\le i<j\le N}\mathbb{E}[I_{ij}]
\]

Có \(N(N-1)/2\) cặp và mỗi cặp có xác suất 1/B, nên:

\[
\mathbb{E}[X]=\frac{N(N-1)}{2B}
\]

Lập luận này không cần các biến chỉ báo va chạm theo cặp độc lập; tính tuyến tính của kỳ vọng vẫn đúng.

### 14.3. Giới hạn của mô hình

Kết quả trên dựa trên giả định các giá trị băm độc lập và đều. Một hàm băm thực tế có thể không đáp ứng mô hình này cho mọi tập khóa.

Nếu các khóa được chọn có chủ đích để va chạm, xác suất theo mô hình ngẫu nhiên không mô tả được trường hợp đó trừ khi mô hình hóa cả hành vi chọn khóa của đối thủ.

## 15. Ví dụ: xáo trộn ngẫu nhiên và phân bố hoán vị

Một thuật toán xáo trộn cần tạo các hoán vị với phân bố mong muốn, thường là đồng đều. Với n phần tử phân biệt, có n! hoán vị.

Một cách chuẩn là Fisher–Yates:

    shuffle(A):
        for i = n - 1 down to 1:
            j = random_integer(0, i)
            swap(A[i], A[j])

Ở mỗi bước i, thuật toán chọn đều một chỉ số từ 0 đến i rồi đổi chỗ. Nếu bộ sinh cung cấp các lựa chọn độc lập và đều trên từng khoảng tương ứng, mỗi hoán vị cuối cùng có xác suất 1/n!.

### 15.1. Không gian mẫu của các lựa chọn

Dãy lựa chọn có dạng:

\[
(j_{n-1},j_{n-2},\ldots,j_1)
\]

với:

\[
0\le j_i\le i
\]

Số dãy lựa chọn là:

\[
n(n-1)\cdots2=n!
\]

Mỗi dãy lựa chọn xác định đúng một hoán vị. Quy trình Fisher–Yates tạo ánh xạ một-một giữa dãy lựa chọn hợp lệ và các hoán vị, nên nếu mọi dãy lựa chọn đồng xác suất thì mọi hoán vị đồng xác suất.

### 15.2. Vì sao dùng random modulo có thể sai lệch?

Nếu lấy số nguyên đều trong [0,R-1] rồi tính phần dư modulo n, khi R không chia hết cho n thì một số phần dư có nhiều tiền ảnh hơn các phần dư khác.

Ví dụ R = 8 và n = 3:

- Phần dư 0 xuất hiện từ 0, 3, 6: ba trường hợp.
- Phần dư 1 xuất hiện từ 1, 4, 7: ba trường hợp.
- Phần dư 2 xuất hiện từ 2, 5: hai trường hợp.

Xác suất không đều. Cần dùng phép lấy mẫu không thiên lệch, chẳng hạn rejection sampling hoặc API sinh số nguyên trong đoạn đã xử lý sai lệch.

## 16. Xác suất có điều kiện trong đường chạy thuật toán

Nhiều bước của thuật toán phụ thuộc trạng thái được tạo bởi các bước trước. Xác suất có điều kiện là công cụ mô tả chính xác sự phụ thuộc này.

Ví dụ, một thuật toán lấy mẫu không hoàn lại từ tập n phần tử. Sau khi đã chọn k phần tử khác nhau, không gian lựa chọn ở bước tiếp theo chỉ còn n-k phần tử.

Nếu A là biến cố “phần tử x được chọn ở bước tiếp theo” và B là biến cố “x chưa được chọn trước đó”, thì:

\[
P(A\mid B)=\frac{1}{n-k}
\]

trong mô hình chọn đều trên các phần tử còn lại.

### 16.1. Quy tắc chuỗi

Với các biến cố A1,...,Ak:

\[
P(A_1\cap\cdots\cap A_k)
=P(A_1)P(A_2\mid A_1)\cdots
P(A_k\mid A_1\cap\cdots\cap A_{k-1})
\]

Công thức này không yêu cầu các biến cố độc lập. Nó mô tả xác suất của một chuỗi kết quả bằng các xác suất có điều kiện.

Trong thuật toán, đây là cách phù hợp để tính xác suất của một dãy pivot, dãy lấy mẫu hoặc dãy trạng thái khi mỗi lựa chọn sau phụ thuộc lịch sử trước.

### 16.2. Cây xác suất

Có thể biểu diễn một quá trình nhiều bước bằng cây:

- Mỗi nút là trạng thái hoặc lịch sử lựa chọn.
- Mỗi cạnh là một kết quả tiếp theo.
- Nhãn cạnh là xác suất có điều kiện.
- Xác suất của một đường đi là tích các xác suất trên đường đi.

Cây giúp kiểm tra rằng tổng xác suất các nhánh con của mỗi nút bằng 1 và xác định xác suất của các đường chạy cụ thể.

## 17. Xác suất của kết quả đúng và thời gian chạy

Trong phân tích thuật toán ngẫu nhiên, có thể quan tâm hai đại lượng khác nhau:

1. Xác suất thuật toán trả kết quả đúng.
2. Chi phí hoặc thời gian thuật toán cần để chạy.

Một thuật toán có thể luôn trả kết quả đúng nhưng thời gian chạy là biến ngẫu nhiên. Một thuật toán khác có thể chạy nhanh nhưng có xác suất nhỏ trả kết quả sai.

### 17.1. Thuật toán Las Vegas

Thuật toán Las Vegas luôn trả kết quả đúng, nhưng thời gian chạy có thể phụ thuộc ngẫu nhiên.

Ta thường phân tích:

\[
\mathbb{E}[T(x,R)]
\]

với đầu vào x cố định và R là các lựa chọn ngẫu nhiên.

Ví dụ điển hình là một số thuật toán tìm kiếm hoặc cấu trúc dữ liệu ngẫu nhiên có tính đúng đắn xác định, nhưng số bước phụ thuộc lựa chọn ngẫu nhiên.

### 17.2. Thuật toán Monte Carlo

Thuật toán Monte Carlo có thời gian chạy bị chặn theo thiết kế, nhưng có thể trả kết quả sai với xác suất nhỏ.

Ta quan tâm biến cố E = “kết quả sai” và xác suất:

\[
P(E)
\]

Cần nêu loại sai lầm:

- Sai một phía: chỉ có thể báo dương tính giả hoặc âm tính giả.
- Sai hai phía: có thể sai theo cả hai hướng.
- Xác suất lỗi có thể phụ thuộc đầu vào hoặc được chặn đồng đều trên mọi đầu vào.

Không nên gọi một thuật toán là “chính xác với xác suất cao” nếu chưa định nghĩa biến cố lỗi và mô hình lấy xác suất.

### 17.3. Độ tin cậy qua nhiều lần chạy

Nếu một thuật toán Monte Carlo có xác suất lỗi độc lập p cho mỗi lần chạy, với p < 1/2 và mỗi lần chạy hướng đến cùng một đáp án đúng, chạy lặp lại r lần rồi lấy đa số có thể giảm xác suất lỗi. Mức giảm cụ thể phụ thuộc số lần chạy, quy tắc bỏ phiếu và giả định độc lập.

Nếu các lần chạy dùng cùng seed hoặc các mẫu phụ thuộc, không được tự động dùng công thức xác suất của các phép thử độc lập.

## 18. Xác định biến cố phù hợp với câu hỏi phân tích

Trước khi tính xác suất, hãy viết biến cố bằng ngôn ngữ chính xác.

Ví dụ:

- A: pivot nằm trong nửa giữa theo thứ hạng.
- B: có ít nhất một cặp khóa băm vào cùng bucket.
- C: thuật toán trả kết quả sai.
- D: số phép so sánh vượt ngưỡng q.
- E: thời gian chạy lớn hơn giới hạn L.
- F: một truy vấn tìm thấy khóa ở vị trí i.
- G: bộ sinh tạo ra một hoán vị cụ thể.

Biến cố nên được định nghĩa trên không gian mẫu đã xác định. Tránh dùng cụm “trường hợp xấu” nếu chưa chỉ ra tập kết quả nào được xem là xấu.

### 18.1. Biến cố hiệu năng

Nếu T là biến ngẫu nhiên biểu diễn số phép toán, biến cố “vượt ngưỡng q” là:

\[
A=\{T>q\}
\]

Xác suất:

\[
P(T>q)
\]

có thể hữu ích hơn kỳ vọng nếu hệ thống có giới hạn độ trễ hoặc ngân sách tính toán.

### 18.2. Biến cố đúng đắn

Nếu R là kết quả ngẫu nhiên của thuật toán, có thể định nghĩa:

\[
E=\{r:\text{thuật toán trên đầu vào x với r trả kết quả sai}\}
\]

Khi đó, xác suất lỗi trên đầu vào cố định x là \(P_R(E)\).

Nếu muốn bảo đảm cho mọi đầu vào, cần xét cận:

\[
\sup_x P_R(E\mid X=x)
\]

hoặc một dạng phát biểu tương đương theo mô hình. Một xác suất lỗi trung bình nhỏ theo phân bố dữ liệu không nhất thiết bảo đảm xác suất lỗi nhỏ trên từng đầu vào.

## 19. Mô hình xác suất và giới hạn của kết luận

Một phép tính đúng trong mô hình vẫn có thể không mô tả đúng hệ thống thực tế nếu giả định không phù hợp.

### 19.1. Độc lập

Giả định các lần chọn độc lập thường giúp đơn giản hóa phép tính. Nhưng nếu lựa chọn sau phụ thuộc trạng thái hoặc lựa chọn trước, phải dùng xác suất có điều kiện.

### 19.2. Phân bố đều

Giả định chọn đều là phổ biến nhưng phải được bảo đảm bởi thuật toán sinh số hoặc mô hình đầu vào. Một hàm random không rõ cách hoạt động không đủ để chứng minh tính đồng đều.

### 19.3. Không gian mẫu hữu hạn

Nếu mô hình bỏ qua lỗi hệ thống, dữ liệu lỗi hoặc trường hợp thuật toán không kết thúc, kết luận chỉ áp dụng cho không gian mẫu đã chọn. Phải nêu phạm vi này.

### 19.4. Mô hình đối thủ

Một kết quả xác suất có thể phụ thuộc việc đầu vào được chọn trước khi biết ngẫu nhiên hay được chọn thích nghi. Cần nêu thứ tự thông tin.

### 19.5. Dữ liệu thực tế

Dữ liệu sản xuất có thể có phân bố lệch, tương quan, chu kỳ hoặc thay đổi theo thời gian. Phân bố đều giả định trong bài toán lý thuyết không tự động phản ánh dữ liệu thực.

## 20. Quy trình xây dựng mô hình xác suất

Khi bắt đầu một bài toán phân tích xác suất, hãy làm theo trình tự:

1. Xác định câu hỏi: cần xác suất lỗi, thời gian kỳ vọng, số va chạm hay xác suất vượt ngưỡng?
2. Xác định phép thử hoặc quá trình ngẫu nhiên.
3. Liệt kê kết quả sơ cấp có thể xảy ra.
4. Xây dựng không gian mẫu \(\Omega\).
5. Xác định xác suất của từng kết quả hoặc quy tắc sinh kết quả.
6. Định nghĩa biến cố liên quan đến câu hỏi.
7. Kiểm tra các kết quả có đồng khả năng hay không.
8. Xác định các bước có độc lập hay phụ thuộc.
9. Phân biệt ngẫu nhiên từ đầu vào, thuật toán và môi trường.
10. Nếu có nhiều nguồn, xác định phân bố chung hoặc điều kiện độc lập.
11. Xác định đối thủ chọn dữ liệu trước hay thích nghi.
12. Định nghĩa biến ngẫu nhiên cho chi phí hoặc kết quả.
13. Tính xác suất hoặc kỳ vọng theo đúng mô hình.
14. Nêu giả định và giới hạn khi diễn giải kết quả.

### 20.1. Mẫu mô tả mô hình

Một mô hình có thể được viết ngắn gọn theo mẫu:

- **Đầu vào:** x cố định hay lấy theo phân bố nào?
- **Nguồn ngẫu nhiên:** thuật toán dùng các lựa chọn r nào?
- **Không gian mẫu:** \(\Omega\) gồm những kết quả nào?
- **Phân bố:** xác suất được gán cho các kết quả ra sao?
- **Biến cố:** sự kiện cần phân tích là gì?
- **Biến ngẫu nhiên:** đại lượng T hoặc X đo điều gì?
- **Giả định phụ thuộc:** các bước độc lập hay dùng xác suất có điều kiện?
- **Đối thủ:** đầu vào được chọn trước hay sau khi quan sát ngẫu nhiên?
- **Kết luận:** cận xác suất, kỳ vọng hoặc xác suất lỗi áp dụng trong phạm vi nào?

## 21. Những lỗi thường gặp

1. **Liệt kê không gian mẫu không đầy đủ.** Bỏ sót trường hợp thất bại hoặc kết quả hợp lệ làm sai mẫu số.
2. **Coi mọi kết quả sơ cấp đồng khả năng.** Điều này cần được chứng minh, không suy ra từ việc liệt kê.
3. **Nhầm kết quả với biến cố.** Kết quả là một khả năng; biến cố là tập các khả năng.
4. **Nhầm biến cố xung khắc với độc lập.** Xung khắc thường làm hai biến cố phụ thuộc nếu cả hai có xác suất dương.
5. **Cộng xác suất mà quên phần giao.** Với biến cố không xung khắc, phải trừ xác suất giao.
6. **Nhân xác suất mà không kiểm tra độc lập.** Dùng xác suất có điều kiện khi các bước phụ thuộc.
7. **Gọi dữ liệu là ngẫu nhiên mà không nêu phân bố.** Kỳ vọng không thể tính rõ nếu mô hình chưa xác định.
8. **Nhầm ngẫu nhiên của đầu vào với ngẫu nhiên nội bộ.** Hai nguồn tạo ra hai không gian mẫu khác nhau.
9. **Coi PRNG là nguồn ngẫu nhiên vật lý.** PRNG xác định dãy khi seed và trạng thái được cố định.
10. **Bỏ qua seed trong thí nghiệm.** Kết quả khó tái lập nếu không ghi lại cấu hình sinh ngẫu nhiên.
11. **Dùng modulo không kiểm tra sai lệch.** Phép lấy phần dư có thể làm các chỉ số không đồng xác suất.
12. **Giả định các lần chọn độc lập dù lấy mẫu không hoàn lại.** Xác suất bước sau thay đổi theo lịch sử.
13. **Không phân biệt kỳ vọng và xác suất vượt ngưỡng.** Một kỳ vọng nhỏ không tự động cho cận xác suất cao.
14. **Không xác định đối thủ.** Bảo đảm cho đầu vào chọn trước có thể không áp dụng cho đầu vào thích nghi.
15. **Bỏ qua trường hợp thuật toán trả sai.** Cần định nghĩa biến cố lỗi nếu thuật toán có xác suất sai.
16. **Dùng mô hình lý thuyết như mô tả chắc chắn dữ liệu sản xuất.** Cần kiểm tra giả định với dữ liệu và môi trường thực tế.

## 22. Bài tập tự kiểm tra

### Bài 1: Không gian mẫu

Một thuật toán chọn đều một trong bốn chỉ số 0, 1, 2, 3. Viết không gian mẫu.

**Đáp án:**

\[
\Omega=\{0,1,2,3\}
\]

Mỗi kết quả có xác suất 1/4 theo giả định chọn đều.

### Bài 2: Biến cố

Với không gian mẫu ở Bài 1, biến cố chọn chỉ số chẵn là gì và có xác suất bao nhiêu?

**Đáp án:**

\[
A=\{0,2\}
\]

Do hai trong bốn chỉ số đồng khả năng:

\[
P(A)=\frac{2}{4}=\frac12
\]

### Bài 3: Phần bù

Một thuật toán chọn đều một số từ 1 đến 10. Biến cố A là chọn số lớn hơn 7. Tính xác suất A và phần bù.

**Đáp án:**

\[
A=\{8,9,10\},\quad P(A)=3/10
\]

Phần bù có bảy kết quả, nên \(P(A^c)=7/10=1-P(A)\).

### Bài 4: Quy tắc cộng

Tung xúc xắc công bằng. A là ra số chẵn, B là ra số lớn hơn 4. Tính \(P(A\cup B)\).

**Đáp án:**

A = {2,4,6}, B = {5,6}, giao = {6}. Vì vậy:

\[
P(A\cup B)=3/6+2/6-1/6=4/6=2/3
\]

### Bài 5: Xác suất có điều kiện

Một hộp có hai thẻ đỏ và một thẻ xanh. Lấy một thẻ đỏ đầu tiên và không hoàn lại. Xác suất thẻ thứ hai đỏ là bao nhiêu?

**Đáp án:**

Sau khi lấy một thẻ đỏ, còn một đỏ và một xanh. Xác suất thẻ tiếp theo đỏ là 1/2.

### Bài 6: Độc lập

Tung đồng xu công bằng hai lần. A là lần đầu ngửa, B là lần hai ngửa. A và B có độc lập không?

**Đáp án:**

Có. \(P(A)=P(B)=1/2\) và \(P(A\cap B)=1/4=P(A)P(B)\).

### Bài 7: Biến chỉ báo

I bằng 1 nếu một khóa được chọn trong n vị trí đều và bằng 0 nếu không. A là biến cố chọn đúng một tập gồm k vị trí. Tính \(\mathbb{E}[I]\).

**Đáp án:**

\[
\mathbb{E}[I]=P(A)=k/n
\]

với 0 ≤ k ≤ n.

### Bài 8: Nhiều lần chọn độc lập

Một thuật toán tung đồng xu công bằng ba lần. Xác suất cả ba lần đều ngửa là bao nhiêu?

**Đáp án:**

Các lần tung độc lập, nên:

\[
P(NNN)=\frac12\cdot\frac12\cdot\frac12=\frac18
\]

### Bài 9: Chọn pivot

Một mảng có bảy phần tử phân biệt và thuật toán chọn đều một pivot. Xác suất chọn phần tử có hạng thứ tư là bao nhiêu?

**Đáp án:**

Có bảy vị trí đồng khả năng và chỉ một vị trí là hạng thứ tư, nên xác suất là 1/7.

### Bài 10: Va chạm băm

Hai khóa được ánh xạ độc lập và đều vào B bucket. Xác suất chúng va chạm là bao nhiêu?

**Đáp án:**

Sau khi cố định bucket của khóa thứ nhất, khóa thứ hai phải vào đúng bucket đó. Xác suất là 1/B.

### Bài 11: Nguồn ngẫu nhiên

Đầu vào của quicksort được cố định, nhưng pivot được chọn ngẫu nhiên. Kỳ vọng thời gian lấy theo nguồn nào?

**Đáp án:**

Lấy kỳ vọng theo các lựa chọn pivot nội bộ của thuật toán, với đầu vào được giữ cố định.

### Bài 12: PRNG

Hai lần chạy dùng cùng PRNG và cùng seed. Điều gì thường xảy ra nếu chương trình gọi các hàm random theo cùng thứ tự?

**Đáp án:**

PRNG xác định nên thường tạo cùng dãy giá trị và cùng các lựa chọn ngẫu nhiên. Điều này hỗ trợ tái lập thí nghiệm và lỗi.

### Bài 13: Modulo bias

Một số nguyên được chọn đều từ 0 đến 7 rồi lấy modulo 3. Xác suất nhận các phần dư 0, 1, 2 có bằng nhau không?

**Đáp án:**

Không. Có ba giá trị tạo phần dư 0, ba giá trị tạo phần dư 1 và hai giá trị tạo phần dư 2. Xác suất lần lượt là 3/8, 3/8 và 2/8.

### Bài 14: Đối thủ thích nghi

Nếu đối thủ quan sát kết quả ngẫu nhiên trước rồi mới chọn đầu vào tiếp theo, có thể dùng nguyên xi phân tích cho đầu vào cố định trước khi chạy không?

**Đáp án:**

Không. Chuỗi đầu vào có thể phụ thuộc lịch sử ngẫu nhiên. Cần mô hình hóa chiến lược thích nghi và xác suất có điều kiện tương ứng.

## 23. Kết luận về không gian mẫu, biến cố và nguồn ngẫu nhiên

Không gian mẫu \(\Omega\) liệt kê các kết quả sơ cấp có thể xảy ra; biến cố là tập con của không gian mẫu; xác suất gán một giá trị từ 0 đến 1 cho mỗi biến cố theo các tiên đề. Các phép toán tập hợp, quy tắc cộng, quy tắc nhân và xác suất có điều kiện giúp mô tả quan hệ giữa các sự kiện. Biến ngẫu nhiên ánh xạ kết quả thành đại lượng có thể đo, chẳng hạn số phép so sánh, số va chạm hoặc thời gian chạy.

Trong phân tích thuật toán, nguồn ngẫu nhiên có thể đến từ dữ liệu đầu vào, lựa chọn nội bộ của thuật toán, cấu trúc dữ liệu/thư viện hoặc môi trường. Cần tách các nguồn này để xác định đúng không gian mẫu và phép lấy kỳ vọng. Nếu nhiều bước phụ thuộc nhau, dùng xác suất có điều kiện thay vì tự giả định độc lập. Nếu kết quả được sinh bằng PRNG, seed và cấu hình bộ sinh giúp tái lập thí nghiệm; chúng không tự chứng minh dãy đầu ra đồng đều hoặc độc lập hoàn hảo.

Một kết luận xác suất chỉ có ý nghĩa trong phạm vi mô hình đã nêu. Trước khi tính xác suất lỗi hay thời gian chạy kỳ vọng, hãy xác định kết quả nào có thể xảy ra, phân bố nào được giả định, biến cố nào cần đo và ai có quyền chọn đầu vào. Đây là nền tảng để các bài phân tích kỳ vọng, thuật toán ngẫu nhiên và xác suất thành công có thể được chứng minh rõ ràng.

