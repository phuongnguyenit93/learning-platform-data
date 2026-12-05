# Kỳ vọng và tính tuyến tính không đòi hỏi độc lập

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Nội dung còn bao gồm cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Xác suất trong phân tích**. Khi một thuật toán có hành vi ngẫu nhiên, ta thường không thể dự đoán chính xác số phép so sánh, số lần va chạm hoặc số bước mà một lần chạy sẽ thực hiện. Thay vào đó, ta mô hình hóa chi phí bằng biến ngẫu nhiên và tính kỳ vọng.

Một tính chất đặc biệt hữu ích là **tính tuyến tính của kỳ vọng**:

\[
\mathbb E[X_1+X_2+\cdots+X_n]
=\mathbb E[X_1]+\mathbb E[X_2]+\cdots+\mathbb E[X_n]
\]

Tính chất này đúng ngay cả khi các biến ngẫu nhiên phụ thuộc lẫn nhau. Ta không cần giả định độc lập để cộng kỳ vọng. Điều này giúp phân tích nhiều thuật toán dễ hơn đáng kể: có thể chia tổng chi phí thành các chỉ báo hoặc thành phần nhỏ, tính kỳ vọng từng phần rồi cộng lại.

Tuy nhiên, không được suy rộng tính chất đó sang mọi phép toán xác suất. Để tính kỳ vọng của tích, xác suất giao của hai sự kiện, phương sai hoặc các cận tập trung, quan hệ phụ thuộc có thể rất quan trọng. Bài học sẽ làm rõ ranh giới này bằng chứng minh, ví dụ số và ứng dụng trong phân tích thuật toán.

## 1. Kỳ vọng của biến ngẫu nhiên

Biến ngẫu nhiên là một đại lượng số được xác định bởi kết quả của một thí nghiệm hoặc quá trình ngẫu nhiên. Trong phân tích thuật toán, các đại lượng thường gặp là:

- Số phép so sánh trong một lần chạy.
- Số lần va chạm của hàm băm.
- Số đỉnh được thăm.
- Số lần một thao tác cụ thể xuất hiện.
- Thời gian hoặc số bước của thuật toán ngẫu nhiên.

Kỳ vọng là giá trị trung bình có trọng số theo xác suất của biến ngẫu nhiên. Nó mô tả trung bình dài hạn qua nhiều lần thực hiện theo cùng một mô hình xác suất.

### 1.1. Biến ngẫu nhiên rời rạc

Nếu X nhận các giá trị rời rạc x với xác suất \(P(X=x)\), kỳ vọng là:

\[
\mathbb E[X]=\sum_x x\,P(X=x)
\]

Tổng được lấy trên tất cả giá trị có thể xảy ra. Với biến ngẫu nhiên không âm, kỳ vọng có thể hữu hạn hoặc vô hạn; trong phân tích thời gian thông thường, ta thường cần kỳ vọng hữu hạn để thu được một cận hữu ích.

Ví dụ, tung một đồng xu công bằng và đặt X = 1 nếu xuất hiện mặt ngửa, X = 0 nếu xuất hiện mặt sấp. Khi đó:

\[
P(X=1)=P(X=0)=\frac12
\]

và:

\[
\mathbb E[X]=1\cdot\frac12+0\cdot\frac12=\frac12
\]

### 1.2. Biến ngẫu nhiên liên tục

Nếu X có mật độ xác suất f(x), kỳ vọng được tính bằng tích phân:

\[
\mathbb E[X]=\int_{-\infty}^{\infty}x f(x)\,dx
\]

miễn là tích phân xác định phù hợp và kỳ vọng tồn tại. Công thức tích phân là phiên bản liên tục của tổng có trọng số.

Trong nhiều phân tích thuật toán, số phép so sánh hoặc số bước là số nguyên không âm nên mô hình rời rạc thường đủ dùng.

### 1.3. Kỳ vọng không nhất thiết là giá trị có thể xảy ra

Một biến ngẫu nhiên có thể chỉ nhận giá trị nguyên nhưng kỳ vọng là số thực. Ví dụ số lần xuất hiện mặt ngửa trong một lần tung đồng xu có thể là 0 hoặc 1, nhưng kỳ vọng là 0,5.

Không nên diễn giải kỳ vọng như lời dự đoán rằng một lần chạy cụ thể sẽ có đúng số bước bằng kỳ vọng. Nó là đại lượng trung bình theo phân bố.

## 2. Tính tuyến tính của kỳ vọng

Với hai biến ngẫu nhiên X và Y có kỳ vọng hữu hạn:

\[
\boxed{\mathbb E[X+Y]=\mathbb E[X]+\mathbb E[Y]}
\]

Tổng quát, với một số hữu hạn biến ngẫu nhiên \(X_1,\ldots,X_n\) có kỳ vọng hữu hạn:

\[
\boxed{
\mathbb E\left[\sum_{i=1}^{n}X_i\right]
=\sum_{i=1}^{n}\mathbb E[X_i]
}
\]

Nếu \(a_1,\ldots,a_n\) là các hằng số:

\[
\mathbb E\left[\sum_{i=1}^{n}a_iX_i\right]
=\sum_{i=1}^{n}a_i\mathbb E[X_i]
\]

Đây là tính tuyến tính: kỳ vọng phân phối qua phép cộng và nhân với hằng số.

### 2.1. Chứng minh cho hai biến rời rạc

Giả sử X và Y có phân bố chung \(P(X=x,Y=y)\). Ta có:

\[
\begin{aligned}
\mathbb E[X+Y]
&=\sum_x\sum_y(x+y)P(X=x,Y=y)\\
&=\sum_x\sum_y xP(X=x,Y=y)
+\sum_x\sum_y yP(X=x,Y=y)\\
&=\sum_x xP(X=x)+\sum_y yP(Y=y)\\
&=\mathbb E[X]+\mathbb E[Y]
\end{aligned}
\]

Bước quan trọng là dùng các phân bố biên:

\[
\sum_yP(X=x,Y=y)=P(X=x)
\]

và:

\[
\sum_xP(X=x,Y=y)=P(Y=y)
\]

Ta không hề tách xác suất chung thành tích:

\[
P(X=x,Y=y)\neq P(X=x)P(Y=y)
\]

trong trường hợp tổng quát. Việc tách như vậy chỉ được phép khi X và Y độc lập. Chứng minh tính tuyến tính không cần bước đó.

### 2.2. Chứng minh tổng quát bằng tổng theo kết quả

Mỗi kết quả ngẫu nhiên \(\omega\) xác định đồng thời các giá trị \(X_1(\omega),\ldots,X_n(\omega)\). Với một phân bố rời rạc:

\[
\begin{aligned}
\mathbb E\left[\sum_iX_i\right]
&=\sum_\omega P(\omega)\sum_iX_i(\omega)\\
&=\sum_i\sum_\omega P(\omega)X_i(\omega)\\
&=\sum_i\mathbb E[X_i]
\end{aligned}
\]

Ta chỉ đổi thứ tự hai tổng hữu hạn. Không có giả định độc lập giữa các \(X_i\).

### 2.3. Trường hợp có hệ số

Nếu chi phí của thành phần i là \(c_iX_i\), với \(c_i\) là hằng số, thì:

\[
\mathbb E[c_iX_i]=c_i\mathbb E[X_i]
\]

Do đó, nếu tổng chi phí là:

\[
T=\sum_i c_iX_i
\]

ta có:

\[
\mathbb E[T]=\sum_i c_i\mathbb E[X_i]
\]

Đây là cách xử lý các thao tác có chi phí khác nhau. Ví dụ, một lần truy cập bộ nhớ ngoài có thể đắt hơn một phép so sánh trong RAM; ta gán trọng số chi phí tương ứng rồi cộng kỳ vọng.

## 3. Độc lập và phụ thuộc: điều gì thay đổi?

Hai biến ngẫu nhiên X và Y độc lập nếu việc biết giá trị của X không làm thay đổi phân bố xác suất của Y. Nếu chúng phụ thuộc, kết quả của biến này cung cấp thông tin về biến kia.

Tính tuyến tính của kỳ vọng đúng trong cả hai trường hợp. Độc lập không phải điều kiện của công thức cộng kỳ vọng.

### 3.1. Hai biến phụ thuộc hoàn toàn

Tung một đồng xu công bằng một lần. Đặt:

- X = 1 nếu kết quả là ngửa, ngược lại X = 0.
- Y = 1 nếu chính kết quả đó là ngửa, ngược lại Y = 0.

Vì X và Y được xác định bởi cùng một lần tung nên chúng phụ thuộc hoàn toàn; thực tế X = Y ở mọi kết quả.

Ta có:

\[
\mathbb E[X]=\mathbb E[Y]=\frac12
\]

và:

\[
\mathbb E[X+Y]=
0\cdot\frac12+2\cdot\frac12=1
\]

Đồng thời:

\[
\mathbb E[X]+\mathbb E[Y]=\frac12+\frac12=1
\]

Công thức tuyến tính vẫn đúng dù hai biến không độc lập.

### 3.2. Hai biến phụ thuộc âm

Tung một đồng xu công bằng và đặt X = 1 nếu kết quả là ngửa, Y = 1 nếu kết quả là sấp. Khi đó luôn có đúng một biến bằng 1:

\[
X+Y=1
\]

X và Y phụ thuộc vì nếu biết X = 1 thì chắc chắn Y = 0. Ta vẫn có:

\[
\mathbb E[X+Y]=1
=\frac12+\frac12
\]

Ví dụ này cho thấy phụ thuộc có thể làm các biến biến thiên theo hướng ngược nhau; tính tuyến tính vẫn không thay đổi.

### 3.3. So sánh với hai đồng xu độc lập

Nếu tung hai đồng xu độc lập và đặt X, Y là chỉ báo ngửa của từng đồng xu, ta cũng có:

\[
\mathbb E[X+Y]=\frac12+\frac12=1
\]

Phân bố của tổng trong trường hợp độc lập khác trường hợp hai biến trùng nhau hoặc luôn bổ sung cho nhau. Tuy nhiên, kỳ vọng của tổng vẫn là 1.

Nói cách khác, phụ thuộc có thể thay đổi phân bố của tổng, phương sai và xác suất đạt các giá trị cụ thể, nhưng không thay đổi kỳ vọng tổng.

### 3.4. Điều kiện thực sự cần có

Với một tổng hữu hạn, điều kiện chuẩn là các biến có kỳ vọng tồn tại và hữu hạn. Không cần chúng độc lập, không cần có cùng phân bố, cũng không cần có cùng kỳ vọng.

Các biến có thể:

- Có phân bố khác nhau.
- Có phương sai khác nhau.
- Phụ thuộc dương hoặc phụ thuộc âm.
- Được xác định từ cùng một nguồn ngẫu nhiên.
- Có tương quan mạnh.

Miễn các kỳ vọng cần thiết tồn tại, ta vẫn cộng được kỳ vọng.

## 4. Biến chỉ báo (indicator variable)

Biến chỉ báo là công cụ rất hữu ích để áp dụng tính tuyến tính. Với một sự kiện A, định nghĩa:

\[
I_A=
\begin{cases}
1,&\text{nếu A xảy ra}\\
0,&\text{nếu A không xảy ra}
\end{cases}
\]

Kỳ vọng của biến chỉ báo là:

\[
\begin{aligned}
\mathbb E[I_A]
&=1\cdot P(A)+0\cdot P(\overline A)\\
&=\boxed{P(A)}
\end{aligned}
\]

Nhờ đó, kỳ vọng của một đại lượng đếm có thể được tính bằng cách cộng xác suất của từng sự kiện.

### 4.1. Đếm số sự kiện xảy ra

Giả sử có n sự kiện \(A_1,\ldots,A_n\). Gọi N là số sự kiện xảy ra:

\[
N=\sum_{i=1}^{n}I_{A_i}
\]

Áp dụng tính tuyến tính:

\[
\begin{aligned}
\mathbb E[N]
&=\mathbb E\left[\sum_{i=1}^{n}I_{A_i}\right]\\
&=\sum_{i=1}^{n}\mathbb E[I_{A_i}]\\
&=\boxed{\sum_{i=1}^{n}P(A_i)}
\end{aligned}
\]

Không cần các sự kiện \(A_i\) độc lập. Đây là một trong những ứng dụng quan trọng nhất của tính tuyến tính.

### 4.2. Ví dụ: số lần xuất hiện mặt ngửa

Tung một đồng xu công bằng n lần. Gọi \(A_i\) là sự kiện lần tung i xuất hiện mặt ngửa và \(I_i\) là chỉ báo tương ứng.

Số mặt ngửa:

\[
H=\sum_{i=1}^{n}I_i
\]

Mỗi lần tung có xác suất ngửa 1/2, nên:

\[
\mathbb E[H]=\sum_{i=1}^{n}\frac12=\frac n2
\]

Trong ví dụ này các lần tung độc lập, nhưng chứng minh kỳ vọng n/2 chỉ dùng xác suất biên của từng lần tung và tính tuyến tính.

Nếu các kết quả bị phụ thuộc nhưng mỗi lần vẫn có xác suất ngửa 1/2, kỳ vọng số mặt ngửa vẫn là n/2.

### 4.3. Ví dụ: số đỉnh cô lập trong đồ thị ngẫu nhiên

Xét đồ thị ngẫu nhiên \(G(n,p)\): mỗi cạnh giữa một cặp đỉnh khác nhau được đưa vào độc lập với xác suất p.

Đặt \(I_v=1\) nếu đỉnh v cô lập, tức không có cạnh nào nối v với đỉnh khác. Với một đỉnh v, có n−1 cạnh tiềm năng kề với nó. Xác suất tất cả đều vắng mặt là:

\[
P(I_v=1)=(1-p)^{n-1}
\]

Gọi Z là tổng số đỉnh cô lập:

\[
Z=\sum_{v\in V}I_v
\]

Suy ra:

\[
\boxed{\mathbb E[Z]=n(1-p)^{n-1}}
\]

Các chỉ báo cô lập không độc lập: sự kiện u cô lập và v cô lập cùng phụ thuộc vào việc cạnh \(\{u,v\}\) có tồn tại hay không. Dù vậy, ta vẫn cộng kỳ vọng từng chỉ báo mà không cần tính phân bố chung.

Đây là ví dụ điển hình về cách tính kỳ vọng một đại lượng toàn cục từ các thành phần cục bộ phụ thuộc nhau.

## 5. Ứng dụng: kỳ vọng số ô được sử dụng

Giả sử n vật được đặt ngẫu nhiên vào m ô. Mỗi vật chọn độc lập một ô và tất cả ô có xác suất được chọn như nhau.

Ta muốn tính kỳ vọng số ô có ít nhất một vật.

Với mỗi ô j, định nghĩa:

\[
I_j=
\begin{cases}
1,&\text{nếu ô j có ít nhất một vật}\\
0,&\text{nếu ô j trống}
\end{cases}
\]

Số ô được sử dụng là:

\[
U=\sum_{j=1}^{m}I_j
\]

Một ô trống nếu cả n vật đều không chọn nó. Xác suất một vật không chọn ô j là \(1-1/m\), nên:

\[
P(I_j=1)=1-\left(1-\frac1m\right)^n
\]

Từ tính tuyến tính:

\[
\boxed{
\mathbb E[U]
=m\left[1-\left(1-\frac1m\right)^n\right]
}
\]

Các chỉ báo \(I_j\) phụ thuộc nhau vì tổng số vật được đặt là n. Nếu một ô nhận nhiều vật, các ô còn lại có ít cơ hội nhận vật hơn. Nhưng ta không cần tính sự phụ thuộc để tìm kỳ vọng số ô được dùng.

### 5.1. Giới hạn khi số vật lớn

Khi n và m lớn, tỷ lệ n/m có thể quyết định số ô kỳ vọng được sử dụng. Dùng gần đúng:

\[
\left(1-\frac1m\right)^n\approx e^{-n/m}
\]

ta có:

\[
\mathbb E[U]\approx m(1-e^{-n/m})
\]

Nếu n nhỏ hơn nhiều m, số ô được dùng xấp xỉ n. Nếu n lớn hơn nhiều m, số ô được dùng tiến gần m.

### 5.2. Liên hệ với băm

Trong bảng băm, việc nhiều khóa ánh xạ vào cùng một ô hoặc bucket tạo ra va chạm. Chỉ báo có thể dùng để đếm:

- Số bucket không rỗng.
- Số bucket chứa ít nhất hai khóa.
- Số cặp khóa va chạm.
- Số bucket có độ dài vượt một ngưỡng.

Với mỗi đại lượng đếm, ta viết nó thành tổng các chỉ báo rồi cộng xác suất từng sự kiện. Không cần giả định các chỉ báo độc lập để tính kỳ vọng tổng.

## 6. Ứng dụng: kỳ vọng số cặp va chạm

Giả sử n khóa được băm độc lập và đều vào m bucket. Với mỗi cặp khóa i, j, đặt \(C_{ij}=1\) nếu hai khóa rơi vào cùng bucket.

Xác suất cặp i, j va chạm là:

\[
P(C_{ij}=1)=\frac1m
\]

Tổng số cặp va chạm:

\[
C=\sum_{1\leq i<j\leq n}C_{ij}
\]

Có \(\binom n2\) cặp khóa. Bởi tính tuyến tính:

\[
\begin{aligned}
\mathbb E[C]
&=\sum_{1\leq i<j\leq n}\mathbb E[C_{ij}]\\
&=\binom n2\frac1m\\
&=\boxed{\frac{n(n-1)}{2m}}
\end{aligned}
\]

### 6.1. Các chỉ báo va chạm phụ thuộc nhau

Xét ba khóa a, b, c. Sự kiện a va chạm b và sự kiện a va chạm c cùng phụ thuộc bucket mà khóa a được gán. Các chỉ báo cặp vì thế không độc lập nói chung.

Tuy nhiên, kỳ vọng tổng số cặp va chạm vẫn là tổng kỳ vọng từng chỉ báo. Không cần tính xác suất đồng thời hai cặp va chạm để có kết quả trên.

### 6.2. Kỳ vọng số cặp va chạm không cho biết độ dài bucket lớn nhất

Hai bảng băm có thể có cùng kỳ vọng số cặp va chạm nhưng phân bố va chạm khác nhau. Một bảng có thể có nhiều va chạm rải đều; bảng khác có thể có một bucket rất dài.

Kỳ vọng tổng là một đại lượng trung bình hữu ích, nhưng không tự động mô tả xác suất xảy ra bucket quá tải hoặc độ dài lớn nhất. Muốn có bảo đảm xác suất, cần phân tích thêm phương sai hoặc cận đuôi.

## 7. Ứng dụng trong phân tích thuật toán ngẫu nhiên

Một thuật toán ngẫu nhiên thường có tổng chi phí là tổng của nhiều sự kiện: phép so sánh xảy ra hay không, một nhánh được thực hiện hay không, một phần tử được lấy mẫu hay không.

Tách chi phí thành các biến chỉ báo giúp tránh phải mô tả toàn bộ phân bố chung của mọi bước.

### 7.1. Đếm số phép so sánh

Giả sử một thuật toán có thể so sánh từng cặp phần tử i, j. Đặt \(I_{ij}=1\) nếu cặp đó được so sánh trong lần chạy, bằng 0 nếu không.

Tổng số phép so sánh:

\[
C=\sum_{i<j}I_{ij}
\]

Do đó:

\[
\mathbb E[C]=\sum_{i<j}P(I_{ij}=1)
\]

Các sự kiện so sánh có thể phụ thuộc mạnh vì cùng một pivot hoặc cùng một nhánh đệ quy ảnh hưởng đến nhiều cặp. Tính tuyến tính vẫn áp dụng.

Ví dụ, trong một mô hình Quicksort ngẫu nhiên trên các khóa phân biệt, nếu hai khóa có hạng i < j được so sánh với xác suất \(2/(j-i+1)\), ta có thể cộng xác suất qua mọi cặp để thu kỳ vọng tổng số phép so sánh. Việc các chỉ báo cặp phụ thuộc nhau không cản trở phép cộng kỳ vọng.

### 7.2. Đếm số lần một vòng lặp chạy

Giả sử thuật toán có tối đa M lượt có thể xảy ra. Đặt \(I_t=1\) nếu lượt t thực sự được thực hiện, ngược lại bằng 0. Số lượt:

\[
L=\sum_{t=1}^{M}I_t
\]

Suy ra:

\[
\mathbb E[L]=\sum_{t=1}^{M}P(I_t=1)
\]

Các lượt sau thường phụ thuộc vào trạng thái do lượt trước tạo ra. Công thức vẫn đúng.

Nếu mỗi lượt có chi phí c_t cố định, tổng chi phí:

\[
T=\sum_{t=1}^{M}c_tI_t
\]

và:

\[
\mathbb E[T]=\sum_{t=1}^{M}c_tP(I_t=1)
\]

Đây là mô hình tổng quát cho các thao tác có chi phí không đồng đều.

### 7.3. Thời gian chạy với số bước có thể không bị chặn cố định

Một số thuật toán có số bước ngẫu nhiên không có giới hạn M cố định. Khi chi phí mỗi bước không âm, có thể viết:

\[
T=\sum_{t=1}^{\infty}I_t
\]

trong đó I_t chỉ báo bước t có xảy ra. Với các biến không âm, định lý hội tụ đơn điệu cho phép đổi thứ tự kỳ vọng và tổng dưới các điều kiện thích hợp:

\[
\mathbb E[T]=\sum_{t=1}^{\infty}\mathbb E[I_t]
=\sum_{t=1}^{\infty}P(I_t=1)
\]

Nếu mỗi bước có chi phí c_t không âm, thay I_t bằng \(c_tI_t\). Cần kiểm tra tổng kỳ vọng hội tụ; nếu không, thời gian kỳ vọng có thể vô hạn.

## 8. Vì sao tính tuyến tính không cần độc lập nhưng các phép tính khác thì cần?

Tính tuyến tính chỉ liên quan đến kỳ vọng của tổng. Một số đại lượng khác phụ thuộc vào cách các biến đồng biến hoặc cùng xảy ra.

### 8.1. Kỳ vọng của tích

Nói chung:

\[
\mathbb E[XY]\neq\mathbb E[X]\mathbb E[Y]
\]

Nếu X và Y độc lập và các kỳ vọng tích phân phù hợp, ta có thể viết:

\[
\mathbb E[XY]=\mathbb E[X]\mathbb E[Y]
\]

Nhưng nếu phụ thuộc, đẳng thức có thể sai.

Ví dụ X = Y là chỉ báo ngửa của một đồng xu công bằng. Khi đó X² = X, nên:

\[
\mathbb E[XY]=\mathbb E[X^2]=\frac12
\]

trong khi:

\[
\mathbb E[X]\mathbb E[Y]=\frac14
\]

### 8.2. Phương sai của tổng

Phương sai đo mức độ dao động quanh kỳ vọng. Với hai biến:

\[
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y)
\]

Trong đó:

\[
\operatorname{Cov}(X,Y)
=\mathbb E[XY]-\mathbb E[X]\mathbb E[Y]
\]

Nếu X và Y độc lập, hiệp phương sai bằng 0. Nếu không độc lập, hạng tử hiệp phương sai có thể dương hoặc âm.

Với n biến:

\[
\operatorname{Var}\left(\sum_iX_i\right)
=\sum_i\operatorname{Var}(X_i)
+2\sum_{i<j}\operatorname{Cov}(X_i,X_j)
\]

Do đó, cộng phương sai như thể các biến độc lập có thể dẫn đến kết quả sai.

### 8.3. Xác suất giao

Để tính xác suất hai sự kiện cùng xảy ra, ta cần:

\[
P(A\cap B)
\]

Chỉ khi A và B độc lập mới được thay bằng:

\[
P(A\cap B)=P(A)P(B)
\]

Tính tuyến tính của kỳ vọng không cung cấp công thức này. Nếu cần phân tích xác suất một thuật toán đồng thời gặp hai điều kiện, phải xét quan hệ phụ thuộc hoặc dùng cận phù hợp.

### 8.4. Cận tập trung

Các bất đẳng thức như Chernoff thường yêu cầu độc lập hoặc những điều kiện phụ thuộc có cấu trúc đặc biệt. Markov chỉ cần biến không âm và kỳ vọng hữu hạn:

\[
P(X\geq a)\leq\frac{\mathbb E[X]}a
\]

với a > 0. Nhưng cận Markov có thể khá lỏng.

Vì vậy, kỳ vọng là bước đầu để mô tả chi phí trung bình; muốn kết luận một lần chạy có xác suất cao nằm gần kỳ vọng, cần thêm thông tin về phân bố, phương sai, độc lập hoặc cấu trúc phụ thuộc.

## 9. Kỳ vọng không phải bảo đảm cho từng lần chạy

Giả sử một thuật toán có thời gian chạy T và:

\[
\mathbb E[T]=100
\]

Điều đó không có nghĩa mọi lần chạy đều mất khoảng 100 bước. Có thể hầu hết lần chạy rất nhanh nhưng một số ít lần chạy cực kỳ chậm; cũng có thể thời gian tập trung quanh 100. Hai tình huống có thể có cùng kỳ vọng.

Để đánh giá thuật toán, cần phân biệt:

- **Kỳ vọng:** chi phí trung bình theo mô hình xác suất.
- **Worst-case:** chi phí lớn nhất trên mọi đầu vào hoặc mọi lựa chọn ngẫu nhiên được xét.
- **High probability:** một cận đúng với xác suất ít nhất \(1-\delta\).
- **Phân vị:** giá trị mà một tỷ lệ xác định của các lần chạy không vượt qua.
- **Phương sai:** mức dao động quanh kỳ vọng.

### 9.1. Ví dụ kỳ vọng thấp nhưng có đuôi dài

Giả sử T bằng 1 với xác suất 0,99 và bằng 100 với xác suất 0,01. Khi đó:

\[
\mathbb E[T]=0.99(1)+0.01(100)=1.99
\]

Kỳ vọng nhỏ hơn 2, nhưng vẫn có 1% lần chạy tốn 100 đơn vị. Nếu ứng dụng có yêu cầu độ trễ p99 hoặc không được vượt ngưỡng, chỉ báo cáo kỳ vọng là chưa đủ.

### 9.2. Markov cho một bảo đảm xác suất đơn giản

Với T không âm và kỳ vọng hữu hạn:

\[
P(T\geq a)\leq\frac{\mathbb E[T]}a
\]

Ví dụ nếu \(\mathbb E[T]=100\), ta chỉ suy ra:

\[
P(T\geq1000)\leq0.1
\]

Cận này đúng nhưng có thể lỏng. Muốn có cận tốt hơn, ta thường cần thêm thông tin như phương sai hoặc độc lập.

## 10. Quy trình áp dụng tính tuyến tính của kỳ vọng

Khi phân tích một thuật toán ngẫu nhiên, hãy thực hiện:

1. **Xác định biến đích:** số phép so sánh, số va chạm, số đỉnh được thăm hay tổng thời gian?
2. **Viết biến đích thành tổng:** tách thành các thành phần hoặc biến chỉ báo dễ phân tích.
3. **Xác định sự kiện:** mô tả chính xác khi nào mỗi chỉ báo bằng 1.
4. **Tính xác suất biên:** tìm \(P(I_i=1)\) cho từng thành phần.
5. **Cộng kỳ vọng:** dùng \(\mathbb E[\sum I_i]=\sum P(I_i=1)\).
6. **Không tự giả định độc lập:** không cần phân bố chung nếu chỉ tính kỳ vọng tổng.
7. **Tính hệ số chi phí:** nếu thành phần i có giá c_i, dùng \(c_iI_i\).
8. **Kiểm tra kỳ vọng hữu hạn:** với tổng hữu hạn, kiểm tra từng thành phần; với tổng vô hạn, cần điều kiện hội tụ phù hợp.
9. **Phân biệt mục tiêu:** kỳ vọng không tự cho worst-case hoặc bảo đảm xác suất cao.
10. **Nếu cần phương sai:** tính các hiệp phương sai; chỉ bỏ chúng khi có căn cứ.
11. **Nếu cần xác suất đồng thời:** kiểm tra độc lập hoặc mô hình phụ thuộc.
12. **Nêu rõ mô hình ngẫu nhiên:** đầu vào ngẫu nhiên, lựa chọn ngẫu nhiên của thuật toán hay cả hai.

### 10.1. Mẫu trình bày lời giải

Một lời giải gọn và chặt có thể theo mẫu:

- Gọi \(I_i\) là chỉ báo cho sự kiện i.
- Viết đại lượng cần tính \(X=\sum_i I_i\).
- Tính \(\mathbb E[I_i]=P(A_i)\).
- Áp dụng tính tuyến tính:
  \[
  \mathbb E[X]=\sum_iP(A_i)
  \]
- Kết luận và nêu giả định của mô hình xác suất.

Nếu các chỉ báo phụ thuộc, có thể ghi rõ rằng tính tuyến tính không yêu cầu độc lập. Câu này giúp tránh một bước chứng minh thừa hoặc một giả định sai.

## 11. Những lỗi thường gặp

**Cho rằng phải độc lập mới được cộng kỳ vọng.** Đây là nhầm lẫn phổ biến. Tính tuyến tính đúng cho các biến có kỳ vọng hữu hạn dù phụ thuộc.

**Tách xác suất chung thành tích khi chưa có độc lập.** Không được viết \(P(A\cap B)=P(A)P(B)\) nếu chưa chứng minh A và B độc lập.

**Cho rằng các chỉ báo luôn độc lập.** Các sự kiện như hai đỉnh cùng cô lập, hai cặp khóa cùng va chạm hoặc hai vị trí cùng được chiếm có thể phụ thuộc nhau.

**Cộng phương sai giống như cộng kỳ vọng.** Phương sai tổng có các hạng tử hiệp phương sai. Bỏ qua chúng khi các biến phụ thuộc có thể sai.

**Dùng kỳ vọng để kết luận worst-case.** Kỳ vọng mô tả trung bình theo phân bố, không giới hạn mọi lần chạy nếu không có thêm lập luận.

**Nghĩ kỳ vọng phải là một giá trị có thể xảy ra.** Kỳ vọng có thể là số thực như 0,5 dù biến chỉ nhận 0 hoặc 1.

**Quên xác suất biên.** Để dùng biến chỉ báo, cần tính đúng xác suất sự kiện của từng thành phần, không cần biết phân bố chung của tất cả chỉ báo.

**Không tính trọng số chi phí.** Nếu các thao tác có chi phí khác nhau, tổng số thao tác không nhất thiết bằng tổng thời gian. Dùng tổng \(c_iI_i\).

**Dùng công thức tổng hữu hạn cho chuỗi vô hạn mà không điều kiện.** Với tổng vô hạn, cần bảo đảm biến không âm hoặc điều kiện khả tích cho phép đổi thứ tự tổng và kỳ vọng.

**Nhầm độc lập với không tương quan.** Độc lập kéo theo hiệp phương sai bằng 0 khi các mômen tồn tại, nhưng không tương quan không nhất thiết kéo theo độc lập.

**Suy ra cận tập trung chỉ từ kỳ vọng.** Muốn có bảo đảm high-probability, cần dùng thêm bất đẳng thức và giả định phù hợp.

## 12. Bài tập tự kiểm tra

**Bài 1.** Phát biểu tính tuyến tính của kỳ vọng cho hai biến ngẫu nhiên X và Y.

**Bài 2.** Tính tuyến tính có yêu cầu X và Y độc lập không? Giải thích ngắn gọn.

**Bài 3.** Tung một đồng xu công bằng một lần. Đặt X và Y cùng bằng 1 nếu xuất hiện ngửa, ngược lại bằng 0. Tính \(\mathbb E[X+Y]\).

**Bài 4.** Tung một đồng xu công bằng. Đặt X là chỉ báo ngửa và Y là chỉ báo sấp. Tính kỳ vọng tổng và giải thích quan hệ phụ thuộc.

**Bài 5.** Có n sự kiện \(A_i\), với xác suất \(p_i\). Viết kỳ vọng số sự kiện xảy ra.

**Bài 6.** Trong đồ thị ngẫu nhiên G(n,p), tính kỳ vọng số đỉnh cô lập.

**Bài 7.** Đặt n khóa độc lập và đều vào m bucket. Tính kỳ vọng số cặp khóa va chạm.

**Bài 8.** Vì sao không cần giả định các chỉ báo bucket độc lập để tính kỳ vọng số bucket được sử dụng?

**Bài 9.** Một thuật toán có tổng chi phí \(T=\sum_i c_iI_i\). Viết công thức kỳ vọng của T.

**Bài 10.** Nêu công thức phương sai của X+Y và cho biết đại lượng nào phản ánh sự phụ thuộc.

**Bài 11.** Nếu \(\mathbb E[T]=100\) với T không âm, dùng Markov để chặn \(P(T\geq500)\).

**Bài 12.** Vì sao kỳ vọng O(n) không tự chứng minh rằng thời gian chạy là O(n) với xác suất cao?

### Gợi ý đáp án

1. \(\mathbb E[X+Y]=\mathbb E[X]+\mathbb E[Y]\), nếu các kỳ vọng tồn tại hữu hạn.
2. Không. Chứng minh dùng phân bố biên hoặc tổng theo kết quả; không cần phân rã xác suất chung thành tích.
3. X = Y là chỉ báo ngửa, nên \(\mathbb E[X+Y]=2(1/2)=1\).
4. X+Y luôn bằng 1, nên kỳ vọng là 1. Hai biến phụ thuộc vì nếu X=1 thì Y=0 và ngược lại.
5. Nếu \(N=\sum_i I_{A_i}\), thì \(\mathbb E[N]=\sum_i p_i\), không cần các sự kiện độc lập.
6. Mỗi đỉnh cô lập với xác suất \((1-p)^{n-1}\), nên kỳ vọng là \(n(1-p)^{n-1}\).
7. Có \(\binom n2\) cặp, mỗi cặp va chạm với xác suất 1/m. Kỳ vọng là \(n(n-1)/(2m)\).
8. Viết số bucket được dùng thành tổng các chỉ báo. Tính tuyến tính cộng kỳ vọng từng chỉ báo mà không cần quan hệ độc lập.
9. \(\mathbb E[T]=\sum_i c_i\mathbb E[I_i]=\sum_i c_iP(I_i=1)\).
10. \(\operatorname{Var}(X+Y)=\operatorname{Var}(X)+\operatorname{Var}(Y)+2\operatorname{Cov}(X,Y)\). Hiệp phương sai thể hiện quan hệ phụ thuộc tuyến tính.
11. \(P(T\geq500)\leq100/500=0.2\).
12. Kỳ vọng chỉ kiểm soát trung bình. Muốn có cận xác suất cao cần thêm thông tin về phương sai, đuôi phân bố, độc lập hoặc cấu trúc phụ thuộc.

## Kết luận

Tính tuyến tính của kỳ vọng cho phép tách một đại lượng tổng thành các thành phần đơn giản và cộng kỳ vọng của chúng:

\[
\mathbb E\left[\sum_iX_i\right]=\sum_i\mathbb E[X_i]
\]

Điều kiện độc lập không cần thiết. Vì vậy, ta có thể dùng biến chỉ báo để tính kỳ vọng số sự kiện xảy ra, số ô được sử dụng, số cặp va chạm, số đỉnh cô lập hoặc số phép so sánh ngay cả khi các sự kiện phụ thuộc nhau.

Điều cần thận trọng là không chuyển tính chất này sang phép nhân, phương sai, xác suất giao hoặc cận tập trung. Những đại lượng đó có thể phụ thuộc vào cấu trúc tương quan. Khi phân tích thuật toán, hãy viết tổng chi phí thành các biến thành phần, tính xác suất biên, cộng kỳ vọng và nêu rõ khi nào cần thêm giả định độc lập để đi xa hơn kỳ vọng.
