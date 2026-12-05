# Độc lập, độc lập từng đôi và phụ thuộc giữa các lựa chọn

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Nội dung còn bao gồm cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Xác suất trong phân tích**. Nhiều thuật toán ngẫu nhiên thực hiện một chuỗi lựa chọn: chọn pivot, lấy mẫu, băm khóa, chọn bucket, hoặc quyết định nhánh tiếp theo. Muốn tính xác suất một chuỗi kết quả xảy ra, ta cần biết các lựa chọn có độc lập với nhau hay không.

Có ba khái niệm cần phân biệt:

- **Độc lập lẫn nhau (mutual independence):** mọi tổ hợp sự kiện hoặc giá trị của các biến đều tuân theo tích xác suất biên.
- **Độc lập từng đôi (pairwise independence):** mọi cặp biến đều độc lập, nhưng các nhóm từ ba biến trở lên vẫn có thể phụ thuộc.
- **Phụ thuộc:** biết kết quả của một lựa chọn làm thay đổi phân bố xác suất của lựa chọn khác.

Độc lập lẫn nhau kéo theo độc lập từng đôi, nhưng chiều ngược lại không đúng. Sự khác biệt này quan trọng khi phân tích phương sai, xác suất đồng thời và cận tập trung. Một số phép tính, như kỳ vọng của tổng, không cần độc lập; một số phép tính khác, như nhân xác suất của nhiều sự kiện hoặc áp dụng trực tiếp bất đẳng thức Chernoff chuẩn, cần giả định mạnh hơn.

## 1. Mô hình các lựa chọn ngẫu nhiên

Một thuật toán ngẫu nhiên có thể được xem là một quá trình tạo ra các lựa chọn:

\[
X_1,X_2,\ldots,X_n
\]

Mỗi \(X_i\) có thể biểu diễn một quyết định hoặc kết quả, ví dụ:

- Chỉ số pivot được chọn ở bước i.
- Bucket mà khóa thứ i được ánh xạ tới.
- Phần tử được lấy trong lần lấy mẫu thứ i.
- Một bit ngẫu nhiên dùng để quyết định nhánh.
- Kết quả thành công/thất bại của một phép thử.

Phân tích xác suất phải xác định không gian kết quả, quy tắc chọn và quan hệ giữa các lần chọn. Chỉ nói “mỗi lựa chọn là ngẫu nhiên” chưa đủ để kết luận chúng độc lập.

### 1.1. Xác suất biên và xác suất chung

Với hai biến ngẫu nhiên X và Y, phân bố biên của X là:

\[
P(X=x)=\sum_yP(X=x,Y=y)
\]

Tương tự cho Y. Phân bố chung \(P(X=x,Y=y)\) mô tả xác suất hai giá trị xuất hiện đồng thời.

Biết hai phân bố biên chưa đủ để xác định phân bố chung. Nhiều cấu trúc phụ thuộc khác nhau có thể có cùng phân bố biên.

### 1.2. Ví dụ về hai lần chọn

Một chương trình chọn một số từ tập {1, 2, 3} rồi chọn tiếp một số nữa. Có ít nhất hai mô hình:

- Chọn có hoàn lại: sau lần đầu, phần tử được đưa lại vào tập trước lần chọn thứ hai.
- Chọn không hoàn lại: phần tử đã chọn bị loại khỏi tập trước lần chọn thứ hai.

Trong mô hình có hoàn lại, nếu mỗi lần chọn đều nhau và dùng nguồn ngẫu nhiên độc lập, hai lần chọn độc lập. Trong mô hình không hoàn lại, kết quả lần thứ hai phụ thuộc kết quả lần đầu.

Cả hai đều là quy trình ngẫu nhiên, nhưng chúng có phân bố chung khác nhau và dẫn đến xác suất khác nhau.

## 2. Độc lập của sự kiện và biến ngẫu nhiên

Hai sự kiện A và B độc lập nếu:

\[
\boxed{P(A\cap B)=P(A)P(B)}
\]

Nếu xác suất của A bằng 0 hoặc 1, cần hiểu công thức theo định nghĩa xác suất; không nên diễn giải bằng cách chia cho xác suất bằng 0.

Một cách tương đương khi \(P(B)>0\) là:

\[
P(A\mid B)=P(A)
\]

Biết B xảy ra không làm thay đổi xác suất A.

### 2.1. Độc lập của nhiều sự kiện

Các sự kiện \(A_1,\ldots,A_n\) độc lập lẫn nhau nếu với mọi tập con chỉ số không rỗng S:

\[
P\left(\bigcap_{i\in S}A_i\right)
=\prod_{i\in S}P(A_i)
\]

Điều kiện phải đúng cho mọi tập con, không chỉ cho toàn bộ n sự kiện và cũng không chỉ cho từng cặp.

Độc lập từng đôi chỉ yêu cầu:

\[
P(A_i\cap A_j)=P(A_i)P(A_j)
\]

với mọi cặp i khác j. Đây là điều kiện yếu hơn.

### 2.2. Độc lập của biến ngẫu nhiên

Hai biến ngẫu nhiên X và Y độc lập nếu với mọi tập giá trị phù hợp:

\[
P(X\in S,Y\in T)=P(X\in S)P(Y\in T)
\]

Trong trường hợp rời rạc, có thể viết:

\[
P(X=x,Y=y)=P(X=x)P(Y=y)
\]

Các biến \(X_1,\ldots,X_n\) độc lập lẫn nhau nếu phân bố chung phân tích được thành tích các phân bố biên:

\[
P(X_1=x_1,\ldots,X_n=x_n)
=\prod_{i=1}^{n}P(X_i=x_i)
\]

với mọi bộ giá trị có thể.

### 2.3. Độc lập từng đôi của biến

Các biến độc lập từng đôi nếu mọi cặp \((X_i,X_j)\) độc lập. Điều đó không bắt buộc phân bố chung của cả bộ biến phân tích được thành tích.

Do đó:

\[
\text{Độc lập lẫn nhau}\Rightarrow
\text{Độc lập từng đôi}
\]

nhưng không có chiều suy luận ngược lại.

## 3. Ví dụ kinh điển: độc lập từng đôi nhưng không độc lập lẫn nhau

Tung hai đồng xu công bằng và độc lập. Gọi A và B là hai bit kết quả, với 0 biểu diễn sấp và 1 biểu diễn ngửa. Định nghĩa bit thứ ba:

\[
C=A\oplus B
\]

trong đó \(\oplus\) là phép XOR: kết quả bằng 1 khi hai bit khác nhau.

Bốn kết quả có thể xảy ra với xác suất bằng nhau:

| A | B | C = A XOR B | Xác suất |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 1/4 |
| 0 | 1 | 1 | 1/4 |
| 1 | 0 | 1 | 1/4 |
| 1 | 1 | 0 | 1/4 |

Mỗi biến A, B, C đều là bit công bằng:

\[
P(A=0)=P(A=1)=\frac12
\]

và tương tự cho B, C.

### 3.1. Kiểm tra từng cặp

Xét cặp A, B. Hai bit được tạo từ hai đồng xu độc lập, nên A và B độc lập.

Xét cặp A, C. Từ bảng, các cặp giá trị (A,C) là:

\[
(0,0),(0,1),(1,1),(1,0)
\]

mỗi cặp có xác suất 1/4. Do đó:

\[
P(A=a,C=c)=\frac14
=P(A=a)P(C=c)
\]

với mọi a,c thuộc {0,1}. Vậy A và C độc lập.

Tương tự, B và C độc lập. Như vậy, ba biến độc lập từng đôi.

### 3.2. Kiểm tra độc lập lẫn nhau

Nếu A, B, C độc lập lẫn nhau, xác suất bộ giá trị (0,0,0) phải là:

\[
P(A=0)P(B=0)P(C=0)
=\frac12\cdot\frac12\cdot\frac12
=\frac18
\]

Nhưng từ bảng:

\[
P(A=0,B=0,C=0)=\frac14
\]

Hai giá trị khác nhau. Vì vậy A, B, C không độc lập lẫn nhau.

Một cách nhìn khác: luôn có quan hệ xác định:

\[
C=A\oplus B
\]

Khi biết A và B, giá trị C được xác định hoàn toàn. Ba biến có phụ thuộc chung dù mọi cặp đều độc lập.

### 3.3. Ý nghĩa đối với phân tích thuật toán

Nếu một chứng minh chỉ kiểm tra rằng mọi cặp lựa chọn độc lập, nó chưa đủ để sử dụng một kết quả yêu cầu toàn bộ các lựa chọn độc lập lẫn nhau.

Ngược lại, một số kết quả chỉ cần độc lập từng đôi. Ví dụ, khi tính phương sai của tổng các biến chỉ báo, điều kiện hiệp phương sai từng cặp bằng 0 là đủ để triệt tiêu các hạng chéo.

Vì thế, khi dùng một định lý xác suất, phải đọc chính xác giả định của định lý: độc lập lẫn nhau, độc lập từng đôi, không tương quan, hay một dạng phụ thuộc có kiểm soát.

## 4. Lấy mẫu có hoàn lại và không hoàn lại

Một cách dễ thấy phụ thuộc xuất hiện trong thuật toán là lấy mẫu từ một tập hữu hạn.

Giả sử tập có ba phần tử {1, 2, 3}; ta lấy hai lần và mỗi lần chọn đều trên các phần tử hiện có.

### 4.1. Có hoàn lại

Sau lần chọn thứ nhất, phần tử được đưa lại tập. Mỗi lần chọn có xác suất 1/3 cho từng phần tử và kết quả lần đầu không ảnh hưởng lần sau:

\[
P(X_1=a,X_2=b)=\frac13\cdot\frac13=\frac19
\]

với mọi a,b thuộc tập.

Xác suất chọn cùng một phần tử hai lần là:

\[
P(X_1=X_2)=3\cdot\frac19=\frac13
\]

### 4.2. Không hoàn lại

Sau lần đầu, phần tử được loại khỏi tập. Nếu lần đầu chọn 1, lần hai chỉ có thể chọn 2 hoặc 3:

\[
P(X_2=1\mid X_1=1)=0
\]

trong khi xác suất biên của lần hai vẫn là 1/3 do tính đối xứng. Vì:

\[
P(X_1=1,X_2=1)=0
\neq\frac13\cdot\frac13
\]

nên hai lần chọn không độc lập.

Xác suất chọn cùng phần tử hai lần bằng 0.

### 4.3. Phụ thuộc âm trong lấy mẫu không hoàn lại

Khi một phần tử được chọn ở lượt đầu, nó không còn có thể xuất hiện ở lượt sau. Việc chọn một phần tử làm giảm khả năng chọn lại chính phần tử đó. Đây là một dạng phụ thuộc âm.

Phụ thuộc không nhất thiết làm thuật toán xấu đi. Lấy mẫu không hoàn lại có thể là lựa chọn đúng khi cần một tập mẫu không lặp. Điều quan trọng là mô hình phân tích phải phản ánh đúng quy tắc lấy mẫu.

### 4.4. Lấy mẫu trong thuật toán

Các ví dụ:

- Chọn ngẫu nhiên một pivot rồi loại pivot khỏi hai vùng đệ quy.
- Lấy mẫu một tập con các phần tử để ước lượng thống kê.
- Chọn các cạnh hoặc đỉnh trong một thuật toán ngẫu nhiên.
- Phân phối công việc cho các worker mà không gán trùng tài nguyên.

Nếu lựa chọn trước làm thay đổi tập lựa chọn còn lại, các bước có thể phụ thuộc. Cần dùng xác suất có điều kiện thay vì nhân các xác suất biên như thể chúng độc lập.

## 5. Độc lập có điều kiện

Hai sự kiện A và B độc lập có điều kiện theo C nếu, khi đã biết C xảy ra và \(P(C)>0\):

\[
P(A\cap B\mid C)
=P(A\mid C)P(B\mid C)
\]

Độc lập có điều kiện khác độc lập vô điều kiện. Hai biến có thể phụ thuộc khi chưa biết C nhưng trở nên độc lập sau khi cố định C; hoặc có thể độc lập vô điều kiện nhưng phụ thuộc khi điều kiện hóa trên một sự kiện khác.

### 5.1. Vì sao cần phân biệt?

Một thuật toán thích nghi thường đưa ra lựa chọn tiếp theo dựa trên lịch sử đã quan sát. Khi biết trạng thái hiện tại, lựa chọn kế tiếp có thể có phân bố đơn giản; nhưng nếu bỏ qua trạng thái, các lựa chọn qua nhiều bước có thể phụ thuộc.

Ví dụ, một quy trình chọn một nhánh dựa trên kết quả của bước trước. Nếu điều kiện hóa theo trạng thái đã đạt tới, xác suất của bước tiếp theo có thể được mô tả rõ. Nhưng không thể tự động xem chuỗi lựa chọn không điều kiện là độc lập.

### 5.2. Xác suất có điều kiện trong phân tích chuỗi

Quy tắc nhân luôn đúng:

\[
P(A_1\cap\cdots\cap A_n)
=P(A_1)\prod_{i=2}^{n}
P(A_i\mid A_1\cap\cdots\cap A_{i-1})
\]

Công thức này không yêu cầu độc lập. Nếu các sự kiện độc lập lẫn nhau, mọi xác suất có điều kiện trong tích bằng xác suất biên:

\[
P(A_i\mid A_1,\ldots,A_{i-1})=P(A_i)
\]

Khi đó tích rút gọn thành:

\[
P(A_1\cap\cdots\cap A_n)=\prod_iP(A_i)
\]

Đây là cách chính xác để thấy giả định độc lập đơn giản hóa xác suất chuỗi như thế nào.

### 5.3. Thuật toán thích nghi

Trong thuật toán thích nghi, quyết định tại bước i có thể phụ thuộc dữ liệu đã quan sát ở các bước trước. Thay vì tuyên bố các quyết định độc lập, hãy mô tả:

- Trạng thái trước bước i.
- Phân bố lựa chọn có điều kiện theo trạng thái.
- Quy tắc cập nhật trạng thái.
- Xác suất chuyển từ trạng thái này sang trạng thái khác.

Mô hình Markov là một ví dụ: trạng thái tiếp theo phụ thuộc trạng thái hiện tại theo một quy tắc chuyển, không nhất thiết phụ thuộc toàn bộ lịch sử sau khi đã biết trạng thái hiện tại. Điều kiện Markov là một giả định về phụ thuộc, không phải khẳng định các trạng thái qua thời gian độc lập.

## 6. Phụ thuộc giữa các lựa chọn trong thuật toán

Khi phân tích thuật toán ngẫu nhiên, nguồn phụ thuộc thường đến từ việc lựa chọn trước làm thay đổi dữ liệu hoặc tập lựa chọn cho bước sau.

### 6.1. Chọn pivot và phân hoạch dữ liệu

Trong Quicksort ngẫu nhiên, pivot được chọn từ đoạn hiện tại. Sau phân hoạch, hai đoạn con chứa các phần tử còn lại và không giao nhau. Kích thước, nội dung và các pivot có thể được chọn ở các lời gọi sau phụ thuộc vào pivot trước.

Ta có thể mô hình hóa lựa chọn pivot tiếp theo là đều có điều kiện trên đoạn con hiện tại. Nhưng không nên tự động kết luận các giá trị pivot qua toàn bộ cây đệ quy là các biến độc lập có cùng phân bố trên tập ban đầu.

Một chứng minh Quicksort chuẩn thường phân tích xác suất một cặp khóa được so sánh hoặc dùng thứ tự ưu tiên ngẫu nhiên. Cách đó tránh phải giả định không chính xác rằng mọi pivot quan sát được độc lập.

### 6.2. Băm khóa

Nếu mỗi khóa được gán bucket bởi một hàm băm ngẫu nhiên, ta cần biết tính chất của họ hàm băm:

- Một hàm băm phân bố đều cho từng khóa chỉ mô tả phân bố biên.
- Một họ hàm băm phổ quát thường bảo đảm xác suất va chạm cho từng cặp khóa.
- Một họ độc lập từng đôi bảo đảm các giá trị băm của mọi cặp khóa độc lập theo định nghĩa thích hợp.
- Độc lập lẫn nhau của toàn bộ giá trị băm là điều kiện mạnh hơn.

Để tính kỳ vọng số cặp va chạm, xác suất va chạm của từng cặp có thể đủ. Để kiểm soát đuôi phân bố, bucket lớn nhất hoặc nhiều sự kiện đồng thời, cần xem các giả định phụ thuộc mạnh hơn.

### 6.3. Phân phối công việc song song

Nếu các tác vụ được gán ngẫu nhiên cho worker, thời gian hoàn thành của từng worker có thể phụ thuộc do chúng chia sẻ tổng số tác vụ hoặc tài nguyên. Ví dụ, khi gán mỗi tác vụ vào một trong các worker, số tác vụ trên các worker không độc lập lẫn nhau vì tổng số tác vụ cố định.

Kỳ vọng số tác vụ trên mỗi worker vẫn có thể tính bằng biến chỉ báo và tính tuyến tính. Nhưng xác suất một worker bị quá tải hoặc xác suất nhiều worker đồng thời quá tải phụ thuộc cấu trúc chung của phép gán.

### 6.4. Lấy mẫu và loại trùng

Một thuật toán lấy phần tử rồi loại phần tử đó khỏi tập lựa chọn tạo ra các bước phụ thuộc. Nếu thuật toán lấy mẫu có hoàn lại, các bước có thể độc lập khi nguồn ngẫu nhiên được gọi độc lập. Phải mô tả đúng việc phần tử có được đưa lại hay không.

## 7. Hệ quả đối với kỳ vọng, phương sai và cận tập trung

Mức độc lập cần thiết phụ thuộc đại lượng muốn tính.

### 7.1. Kỳ vọng của tổng không cần độc lập

Với các biến có kỳ vọng hữu hạn:

\[
\mathbb E\left[\sum_iX_i\right]
=\sum_i\mathbb E[X_i]
\]

Công thức đúng dù các biến phụ thuộc. Nếu X_i là chỉ báo cho sự kiện A_i:

\[
\mathbb E\left[\sum_iI_{A_i}\right]
=\sum_iP(A_i)
\]

Do đó, để tính kỳ vọng số lần va chạm, số ô được dùng hoặc số phép so sánh, có thể chỉ cần xác suất biên của từng sự kiện.

### 7.2. Phương sai cần thông tin về từng cặp

Với hai biến:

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

Nếu X và Y độc lập, covariance bằng 0. Độc lập từng đôi của một tập biến bảo đảm mọi covariance giữa các cặp khác nhau bằng 0. Vì thế:

\[
\operatorname{Var}\left(\sum_iX_i\right)
=\sum_i\operatorname{Var}(X_i)
\]

nếu các biến có phương sai hữu hạn và độc lập từng đôi.

Độc lập lẫn nhau là điều kiện đủ, nhưng không cần thiết cho đẳng thức phương sai này; không tương quan từng đôi cũng đủ.

### 7.3. Độc lập từng đôi không bảo đảm cận đuôi mạnh

Ví dụ XOR ở phần 3 cho ba biến chỉ báo độc lập từng đôi nhưng không độc lập lẫn nhau. Tổng S = A+B+C chỉ nhận các giá trị:

- S = 0 với xác suất 1/4.
- S = 2 với xác suất 3/4.

Nếu ba bit là các biến Bernoulli độc lập lẫn nhau, tổng có phân bố nhị thức và xác suất S = 0 chỉ là 1/8. Hai mô hình có cùng kỳ vọng và phương sai, nhưng xác suất ở một số vùng đuôi khác nhau.

Vì vậy, biết kỳ vọng và phương sai hoặc độc lập từng đôi chưa chắc đủ để áp dụng một cận Chernoff chuẩn. Cần kiểm tra chính xác giả định của định lý tập trung đang dùng.

### 7.4. Một số công cụ và giả định

| Công cụ | Giả định chính | Có cần độc lập? |
|---|---|---|
| Tuyến tính của kỳ vọng | Kỳ vọng tồn tại hữu hạn | Không |
| Union bound | Các sự kiện bất kỳ | Không |
| Nhân xác suất các sự kiện | Các sự kiện độc lập lẫn nhau (hoặc điều kiện tương đương được chứng minh) | Có, trong dạng tích đơn giản |
| Cộng phương sai | Covariance chéo bằng 0 | Cần không tương quan từng đôi |
| Markov | Biến không âm, kỳ vọng hữu hạn | Không |
| Chebyshev | Phương sai hữu hạn | Không cần độc lập, nhưng cần tính phương sai đúng |
| Chernoff chuẩn cho tổng Bernoulli | Thường yêu cầu các biến độc lập | Có, trừ khi dùng biến thể cho phụ thuộc có cấu trúc |

Không nên học thuộc một định lý mà bỏ qua giả định. Một cận đúng dưới độc lập lẫn nhau có thể sai nếu chỉ biết các biến độc lập từng đôi.

## 8. Ví dụ phân tích số biến cố bằng mức độc lập phù hợp

### 8.1. Kỳ vọng số cặp va chạm

Có n khóa được băm vào m bucket. Với mỗi cặp i,j, đặt \(I_{ij}=1\) nếu hai khóa cùng bucket.

Nếu xác suất va chạm của mỗi cặp là 1/m:

\[
\mathbb E[I_{ij}]=\frac1m
\]

Tổng số cặp va chạm:

\[
C=\sum_{i<j}I_{ij}
\]

Suy ra:

\[
\mathbb E[C]=\binom n2\frac1m
\]

Để có kết quả kỳ vọng này, không cần mọi chỉ báo cặp độc lập lẫn nhau. Chỉ cần xác suất va chạm biên của từng cặp đúng bằng 1/m.

### 8.2. Phương sai số cặp va chạm

Nếu muốn tính phương sai:

\[
\operatorname{Var}(C)
=\sum_{i<j}\operatorname{Var}(I_{ij})
+2\sum_{(i,j)<(k,l)}
\operatorname{Cov}(I_{ij},I_{kl})
\]

Ta phải xem xét các cặp chỉ báo có dùng chung khóa hay không và các giá trị băm có độc lập đến mức nào. Không thể bỏ tất cả covariance chỉ vì mỗi khóa có phân bố bucket đều.

### 8.3. Xác suất không có va chạm

Nếu n khóa được gán độc lập, đều vào m bucket với hoàn lại, xác suất không có va chạm (khi n ≤ m) là:

\[
P(\text{không va chạm})
=\frac{m}{m}\cdot\frac{m-1}{m}\cdots
\frac{m-n+1}{m}
\]

\[
=\prod_{i=0}^{n-1}\left(1-\frac{i}{m}\right)
\]

Phép nhân này dựa trên xác suất có điều kiện: sau i khóa đã vào các bucket khác nhau, còn m−i bucket chưa được dùng. Không cần viết sai thành tích các xác suất biên độc lập; các sự kiện “khóa i không va chạm với khóa trước” phụ thuộc nhau.

### 8.4. Phân biệt hai câu hỏi

- Kỳ vọng số cặp va chạm có thể tính bằng cách cộng xác suất va chạm từng cặp.
- Xác suất không có va chạm cần phân tích chuỗi điều kiện hoặc phân bố chung.

Hai câu hỏi liên quan nhưng đòi hỏi thông tin khác nhau về phụ thuộc.

## 9. Cách mô hình hóa phụ thuộc trong chứng minh

Khi các lựa chọn không độc lập, có một số cách tiếp cận.

### 9.1. Dùng xác suất có điều kiện

Viết xác suất bước sau theo lịch sử trước đó:

\[
P(X_i=x\mid X_1=x_1,\ldots,X_{i-1}=x_{i-1})
\]

Sau đó dùng quy tắc nhân hoặc tổng xác suất. Đây là cách tự nhiên cho thuật toán thích nghi.

### 9.2. Điều kiện hóa theo trạng thái

Nếu trạng thái hiện tại tóm tắt đủ thông tin liên quan, hãy tính xác suất bước tiếp theo có điều kiện theo trạng thái. Đây là kỹ thuật thường dùng trong phân tích quá trình Markov, random walk và thuật toán ngẫu nhiên theo từng bước.

### 9.3. Dùng biến chỉ báo

Nếu mục tiêu là kỳ vọng số sự kiện xảy ra, viết tổng bằng các chỉ báo và cộng xác suất biên. Cách này thường tránh phải mô tả phân bố chung phức tạp.

### 9.4. Tính covariance khi cần phương sai

Với tổng các biến chỉ báo, tính phương sai bằng tổng phương sai riêng cộng các covariance. Xác định các cặp sự kiện nào có thể phụ thuộc; nhiều cặp có thể độc lập hoặc không tương quan theo cấu trúc bài toán.

### 9.5. Dùng định lý dành cho phụ thuộc có cấu trúc

Một số cận tập trung áp dụng cho biến phụ thuộc âm, martingale differences, hoặc các quá trình có điều kiện. Không nên thay giả định độc lập bằng một nhận xét mơ hồ rằng “các biến gần như độc lập”. Phải nêu đúng điều kiện và định lý tương ứng.

## 10. Kiểm tra giả định độc lập trong thiết kế thuật toán

Trước khi dùng một công thức xác suất, hãy đặt các câu hỏi:

1. Mỗi lựa chọn có dùng một nguồn ngẫu nhiên mới hay tái sử dụng kết quả cũ?
2. Tập lựa chọn có thay đổi sau mỗi bước không?
3. Có hoàn lại phần tử đã chọn không?
4. Thuật toán có thích nghi dựa trên kết quả quan sát trước đó không?
5. Hai sự kiện có cùng phụ thuộc vào một biến ẩn hoặc một nguồn ngẫu nhiên chung không?
6. Chỉ cần độc lập từng đôi hay định lý cần độc lập lẫn nhau?
7. Có thể chứng minh độc lập bằng cách phân tích phân bố chung không?
8. Nếu không độc lập, có thể dùng xác suất có điều kiện, covariance hoặc martingale không?

### 10.1. Một quy trình chứng minh ngắn

- Định nghĩa các biến hoặc sự kiện chính xác.
- Nêu không gian kết quả và quy tắc sinh ngẫu nhiên.
- Tính phân bố biên.
- Tính phân bố chung hoặc xác suất có điều kiện cần thiết.
- Kiểm tra đẳng thức tích cho mọi cặp hoặc mọi tập con theo yêu cầu.
- Chọn định lý phù hợp với mức độc lập đã chứng minh.
- Tách phần kết luận kỳ vọng khỏi kết luận về xác suất cao.

## 11. Những lỗi thường gặp

**Đồng nhất độc lập từng đôi với độc lập lẫn nhau.** Ba biến XOR cho thấy mọi cặp có thể độc lập nhưng cả bộ vẫn phụ thuộc.

**Nhân xác suất biên của các bước lấy mẫu không hoàn lại.** Sau mỗi lần lấy, tập còn lại thay đổi; cần dùng xác suất có điều kiện.

**Cho rằng lựa chọn ngẫu nhiên tự động độc lập.** Một lựa chọn có thể thay đổi trạng thái và tập lựa chọn của bước sau.

**Dùng giả định độc lập để tính kỳ vọng tổng.** Tính tuyến tính không cần độc lập; thêm giả định không cần thiết có thể khiến chứng minh phức tạp hoặc sai mô hình.

**Dùng độc lập từng đôi cho định lý yêu cầu độc lập lẫn nhau.** Hãy kiểm tra giả định của Chernoff hoặc định lý tập trung cụ thể.

**Bỏ covariance trong phương sai.** Chỉ được bỏ hạng covariance khi đã chứng minh không tương quan hoặc độc lập từng đôi.

**Nhầm độc lập có điều kiện với độc lập vô điều kiện.** Hai biến có thể độc lập khi biết trạng thái nhưng phụ thuộc nếu không điều kiện hóa, hoặc ngược lại.

**Suy ra không tương quan đồng nghĩa độc lập.** Độc lập kéo theo không tương quan khi mômen tồn tại, nhưng chiều ngược lại nói chung sai.

**Mô hình hóa pivot trong đệ quy như các mẫu độc lập trên toàn bộ mảng.** Tập phần tử ở lời gọi sau đã phụ thuộc vào các phân hoạch trước.

**Không nêu cơ chế sinh ngẫu nhiên.** “Hash ngẫu nhiên”, “chọn đều” hoặc “lấy mẫu” cần nói rõ phân bố, có hoàn lại và quan hệ giữa các lần gọi.

**Từ kỳ vọng suy ra bảo đảm high-probability.** Kỳ vọng không tự kiểm soát đuôi phân bố; cần thêm phương sai hoặc định lý tập trung phù hợp.

## 12. Bài tập tự kiểm tra

**Bài 1.** Phát biểu định nghĩa độc lập của hai sự kiện A và B.

**Bài 2.** Độc lập lẫn nhau có kéo theo độc lập từng đôi không? Chiều ngược lại có đúng không?

**Bài 3.** Cho A, B là hai bit độc lập công bằng và C = A XOR B. Hãy liệt kê bốn bộ giá trị có thể của (A,B,C).

**Bài 4.** Với ví dụ XOR, vì sao A và C độc lập từng đôi nhưng A, B, C không độc lập lẫn nhau?

**Bài 5.** Hai lần lấy mẫu đều từ tập {1,2,3}. So sánh xác suất hai lần cùng nhận 1 trong mô hình có hoàn lại và không hoàn lại.

**Bài 6.** Viết quy tắc nhân xác suất cho ba sự kiện A, B, C bằng xác suất có điều kiện.

**Bài 7.** Vì sao tính tuyến tính của kỳ vọng không cần độc lập, trong khi phương sai của tổng có covariance?

**Bài 8.** Độc lập từng đôi có đủ để tính phương sai tổng bằng tổng phương sai không? Nêu điều kiện mômen cần có.

**Bài 9.** Vì sao độc lập từng đôi chưa đủ để áp dụng mọi dạng Chernoff chuẩn?

**Bài 10.** Trong bảng băm, vì sao xác suất va chạm từng cặp có thể đủ để tính kỳ vọng số cặp va chạm nhưng chưa đủ để mô tả bucket lớn nhất?

**Bài 11.** Trong thuật toán thích nghi, tại sao xác suất lựa chọn bước tiếp theo thường phải được viết có điều kiện theo lịch sử hoặc trạng thái?

**Bài 12.** Một thuật toán chọn phần tử rồi loại nó khỏi tập ứng viên. Các lần chọn có độc lập không? Giải thích.

### Gợi ý đáp án

1. \(P(A\cap B)=P(A)P(B)\).
2. Có. Chiều ngược lại không đúng; ví dụ ba bit A, B, C với C=A XOR B độc lập từng đôi nhưng không độc lập lẫn nhau.
3. 000, 011, 101 và 110, mỗi bộ có xác suất 1/4.
4. Mọi cặp giá trị có xác suất 1/4, nhưng \(P(A=0,B=0,C=0)=1/4\), khác tích các xác suất biên là 1/8.
5. Có hoàn lại: xác suất là 1/9. Không hoàn lại: xác suất là 0.
6. \(P(A\cap B\cap C)=P(A)P(B\mid A)P(C\mid A\cap B)\), với các điều kiện xác suất có nghĩa.
7. Kỳ vọng phân phối qua phép cộng; phương sai còn phụ thuộc hiệp phương sai giữa các thành phần.
8. Có, nếu các biến có phương sai hữu hạn và độc lập từng đôi, vì covariance của mọi cặp bằng 0.
9. Chernoff chuẩn thường cần độc lập lẫn nhau hoặc điều kiện phụ thuộc cụ thể mạnh hơn. Độc lập từng đôi không kiểm soát đầy đủ phân bố đuôi.
10. Kỳ vọng số cặp chỉ cần cộng xác suất từng cặp. Bucket lớn nhất phụ thuộc đồng thời nhiều khóa và phân bố chung của các va chạm.
11. Vì các lựa chọn trước làm thay đổi trạng thái hoặc tập ứng viên, nên phân bố của lựa chọn kế tiếp có thể thay đổi.
12. Thông thường không độc lập: phần tử đã chọn không còn trong tập, làm thay đổi phân bố của các lần sau.

## Kết luận

Độc lập lẫn nhau và độc lập từng đôi là hai giả định khác nhau. Độc lập lẫn nhau kéo theo độc lập từng đôi, nhưng ví dụ XOR cho thấy mọi cặp biến độc lập vẫn có thể tạo thành một bộ phụ thuộc. Trong thuật toán, lấy mẫu không hoàn lại, lựa chọn thích nghi, phân hoạch đệ quy và phân phối tài nguyên đều có thể tạo ra phụ thuộc giữa các bước.

Hãy xác định đúng cơ chế sinh lựa chọn trước khi nhân xác suất hoặc dùng định lý tập trung. Tính tuyến tính của kỳ vọng không cần độc lập; phương sai cần xét covariance; các cận Chernoff chuẩn thường cần độc lập lẫn nhau hoặc một giả định phụ thuộc có cấu trúc. Khi không có độc lập, dùng xác suất có điều kiện, biến chỉ báo và mô hình trạng thái để giữ chứng minh chính xác.
