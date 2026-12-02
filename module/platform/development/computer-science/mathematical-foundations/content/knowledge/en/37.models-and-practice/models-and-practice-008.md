# Phân tích dữ liệu với ước lượng và độ bất định

Một tập dữ liệu cho phép tính ra những con số chính xác theo dữ liệu đã ghi nhận. Tuy nhiên, khi dùng chúng để nói về toàn bộ người dùng, các lần chạy tiếp theo hoặc hiệu quả của một thay đổi, ta đang thực hiện suy luận. Kết luận lúc này phụ thuộc vào cách lấy mẫu, sai số đo và các giả định về quá trình tạo dữ liệu.

Trong chương **Mô hình và thực hành** của nền tảng toán học cho khoa học máy tính, bài này dùng xác suất, biến ngẫu nhiên, kỳ vọng và bất đẳng thức để phân biệt điều đã quan sát với điều đang ước lượng. Các ví dụ xoay quanh tỷ lệ yêu cầu thất bại, thời gian xử lý và so sánh hai phiên bản phần mềm.

Sau bài học, người học cần có khả năng xác định đại lượng cần ước lượng, tính một số đo độ bất định phù hợp với giả định, đọc đúng ý nghĩa của khoảng ước lượng và trình bày giới hạn của kết luận.

## 1. Xác định điều cần biết trước khi tính

Giả sử hệ thống ghi nhận 740 yêu cầu thất bại trong 10.000 yêu cầu được quan sát. Phép chia cho ta:

\[
\widehat p=\frac{740}{10\,000}=0{,}074=7{,}4\%.
\]

Con số này có thể trả lời những câu hỏi rất khác nhau:

1. Trong đúng 10.000 yêu cầu đã ghi nhận, tỷ lệ thất bại là bao nhiêu?
2. Với một yêu cầu được lấy ngẫu nhiên từ một quá trình vận hành đã xác định, xác suất thất bại là bao nhiêu?
3. Ngày mai, hệ thống sẽ có tỷ lệ thất bại bao nhiêu?

Câu thứ nhất là mô tả dữ liệu. Nếu bản ghi đầy đủ và phân loại đúng, tỷ lệ 7,4% là kết quả chính xác cho tập đó. Câu thứ hai là ước lượng một tham số xác suất. Câu thứ ba còn cần giả định về việc lưu lượng, loại yêu cầu và điều kiện vận hành có thay đổi hay không.

Trước khi tính, hãy ghi rõ:

| Thành phần | Ví dụ |
|---|---|
| Đại lượng đích | Xác suất một yêu cầu thất bại |
| Đối tượng đích | Yêu cầu của dịch vụ A trong cấu hình và giai đoạn đã xác định |
| Đơn vị quan sát | Một yêu cầu, không phải một người dùng hay một phiên |
| Quy tắc đo | Thế nào được tính là thất bại; yêu cầu thử lại có được tính riêng không? |
| Cách lấy dữ liệu | Mẫu ngẫu nhiên, toàn bộ log hay chỉ các yêu cầu được ghi nhận thành công? |
| Mục đích sử dụng | Mô tả quá khứ, so sánh phiên bản hay dự đoán vận hành |

Đại lượng đích thường được gọi là **estimand**. Đặt câu hỏi rõ giúp tránh một lỗi phổ biến: tính rất chính xác một đại lượng khác với điều cần quyết định.

Ví dụ, tỷ lệ yêu cầu thất bại không bằng tỷ lệ người dùng gặp ít nhất một thất bại. Một người dùng có thể tạo nhiều yêu cầu, và số yêu cầu giữa các người dùng có thể khác nhau.

## 2. Tham số, thống kê và giá trị ước lượng

Ký hiệu cần phân biệt:

- \(p\): tham số của quá trình, chẳng hạn xác suất thất bại chưa biết.
- \(X_1,\ldots,X_n\): các biến ngẫu nhiên mô tả những quan sát có thể nhận được.
- \(\widehat p=\frac1n\sum_{i=1}^nX_i\): một **ước lượng**, tức hàm của mẫu ngẫu nhiên.
- \(0{,}074\): giá trị của ước lượng khi thay dữ liệu đã quan sát vào.

Trước khi thu thập dữ liệu, \(\widehat p\) là biến ngẫu nhiên vì mẫu chưa biết. Sau khi dữ liệu cố định, ta đã biết giá trị số của nó; điều chưa biết là \(p\) và mức độ mẫu đại diện cho đối tượng đích.

Đối với dữ liệu định lượng như thời gian xử lý \(x_1,\ldots,x_n\), những thống kê quen thuộc gồm:

\[
\overline x=\frac1n\sum_{i=1}^nx_i,
\qquad
s^2=\frac{1}{n-1}\sum_{i=1}^n(x_i-\overline x)^2
\quad(n\geq2).
\]

Trung bình và trung vị trả lời các câu hỏi khác nhau. Một vài yêu cầu rất chậm có thể tác động mạnh đến trung bình, trong khi trung vị mô tả điểm giữa của phân bố. Nếu mục tiêu là độ trễ ở phần đuôi như phân vị 99%, không thể chỉ báo trung bình rồi coi đó là câu trả lời tương đương.

Lựa chọn thống kê phải theo đại lượng đích. Tăng số lượng thống kê được tính không tự động làm câu hỏi ban đầu rõ hơn.

## 3. Độ bất định đến từ nhiều nguồn

### 3.1. Dao động lấy mẫu không phải toàn bộ sai số

Các nguồn bất định thường gặp trong dữ liệu phần mềm:

| Nguồn | Ví dụ | Chỉ tăng số bản ghi có giải quyết được không? |
|---|---|---|
| Dao động lấy mẫu | Hai mẫu ngẫu nhiên cho tỷ lệ lỗi khác nhau | Thường giảm khi có thêm quan sát độc lập cùng quá trình |
| Sai số đo | Đồng hồ lệch, nhãn lỗi bị gán sai | Cần sửa hoặc mô hình hóa phép đo |
| Thiên lệch chọn mẫu | Chỉ log yêu cầu đã đi qua một tầng nhất định | Cần xem lại cơ chế thu thập |
| Dữ liệu thiếu | Sự cố làm mất log của các yêu cầu chậm nhất | Cần xét cơ chế thiếu và các kịch bản khả dĩ |
| Phụ thuộc giữa quan sát | Một sự cố làm cả cụm yêu cầu cùng thất bại | Cần mô hình hoặc thiết kế phân tích theo cụm, thời gian |
| Thay đổi quá trình | Mẫu lấy lúc tải thấp, quyết định dùng cho giờ cao điểm | Cần đánh giá phạm vi suy rộng |

Một khoảng tính từ công thức lấy mẫu không tự động bao gồm mọi dòng trong bảng. Báo “sai số ±0,5 điểm phần trăm” mà không nói nguồn sai số nào được xét rất dễ gây hiểu nhầm.

### 3.2. Thiên lệch và độ phân tán

Với ước lượng \(\widehat\theta\) cho tham số \(\theta\), thiên lệch được định nghĩa bởi:

\[
\operatorname{Bias}(\widehat\theta)
=\mathbb E[\widehat\theta]-\theta.
\]

Khi các kỳ vọng liên quan hữu hạn:

\[
\mathbb E[(\widehat\theta-\theta)^2]
=\operatorname{Var}(\widehat\theta)
+\operatorname{Bias}(\widehat\theta)^2.
\]

Đẳng thức này phân tách sai số bình phương trung bình thành độ phân tán và bình phương thiên lệch. Một ước lượng có thể rất ổn định giữa các mẫu nhưng liên tục lệch về cùng một phía.

Ví dụ, lấy hàng triệu yêu cầu từ một máy chủ khỏe không làm mẫu đại diện cho cả cụm đang có máy chủ lỗi. Số lượng lớn giúp tính ổn định hơn cho nhóm đã chọn; nó không tự sửa cách chọn nhóm.

## 4. Mô hình cơ bản cho tỷ lệ thất bại

### 4.1. Định nghĩa biến chỉ báo và giả định

Đặt:

\[
X_i=
\begin{cases}
1,&\text{nếu yêu cầu thứ }i\text{ thất bại},\\
0,&\text{nếu yêu cầu thứ }i\text{ thành công}.
\end{cases}
\]

Ta bắt đầu bằng mô hình đơn giản:

1. \(X_1,\ldots,X_n\) độc lập.
2. Mỗi \(X_i\) có cùng xác suất thất bại \(p\).
3. Các trạng thái thất bại và thành công được ghi nhận đúng.

Khi đó \(X_i\) có phân bố Bernoulli với tham số \(p\):

\[
\mathbb E[X_i]=p,
\qquad
\operatorname{Var}(X_i)=p(1-p).
\]

Ước lượng tỷ lệ là:

\[
\widehat p=\frac{X_1+\cdots+X_n}{n}.
\]

Từ tính tuyến tính của kỳ vọng:

\[
\mathbb E[\widehat p]
=\frac1n\sum_{i=1}^n\mathbb E[X_i]=p.
\]

Vì thế \(\widehat p\) không chệch dưới mô hình này. Nhờ giả định độc lập, phương sai của tổng bằng tổng phương sai:

\[
\operatorname{Var}(\widehat p)
=\frac{p(1-p)}{n}.
\]

Độ lệch chuẩn của phân bố lấy mẫu của một ước lượng được gọi là **sai số chuẩn**, hay standard error:

\[
\operatorname{SE}(\widehat p)
=\sqrt{\frac{p(1-p)}{n}}.
\]

Vì chưa biết \(p\), ta thường dùng giá trị thay thế:

\[
\widehat{\operatorname{SE}}(\widehat p)
=\sqrt{\frac{\widehat p(1-\widehat p)}{n}}.
\]

Đây cũng là một ước lượng, không phải độ lệch đã biết giữa \(\widehat p\) và \(p\).

### 4.2. Đọc đúng đơn vị của sai số chuẩn

Với \(n=10\,000\), \(\widehat p=0{,}074\):

\[
\widehat{\operatorname{SE}}
=\sqrt{\frac{0{,}074\times0{,}926}{10\,000}}
\approx0{,}002618.
\]

Trên thang tỷ lệ, kết quả là khoảng \(0{,}002618\). Trên thang phần trăm, nó tương ứng **0,2618 điểm phần trăm**.

Phân biệt:

- Từ 7,4% lên 8,0% là tăng 0,6 **điểm phần trăm**.
- Mức tăng tương đối là \((8{,}0-7{,}4)/7{,}4\approx8{,}1\%\).

Hai cách biểu diễn đều hữu ích, nhưng không được thay thế lẫn nhau mà không nói rõ.

### 4.3. Vì sao thêm mẫu có lợi ích giảm dần?

Khi giữ \(p\) cố định trong mô hình độc lập:

\[
\operatorname{SE}(\widehat p)\propto\frac1{\sqrt n}.
\]

Muốn giảm sai số chuẩn còn một nửa cần tăng cỡ mẫu lên bốn lần. Muốn giảm còn một phần mười cần tăng cỡ mẫu lên một trăm lần.

Quan hệ này không nói rằng mọi sai số đều giảm theo \(1/\sqrt n\). Nó áp dụng cho thành phần dao động lấy mẫu dưới giả định đang dùng. Nếu quan sát mới chỉ lặp lại cùng một cụm phụ thuộc, thông tin bổ sung có thể ít hơn nhiều so với con số bản ghi tăng thêm.

## 5. Khoảng ước lượng và cách diễn giải

### 5.1. Khoảng tin cậy nói về một thủ tục

Một thủ tục tạo khoảng \(C(X_1,\ldots,X_n)\) có độ bao phủ ít nhất \(1-\alpha\) nếu, dưới mô hình đã nêu:

\[
\Pr_p\bigl(p\in C(X_1,\ldots,X_n)\bigr)\geq1-\alpha
\]

cho các giá trị \(p\) trong phạm vi mà thủ tục bảo đảm.

Trong cách hiểu tần suất, \(p\) là tham số cố định; khoảng thay đổi khi ta lặp lại quá trình lấy mẫu. “Khoảng tin cậy 95%” mô tả tỷ lệ bao phủ của thủ tục trong các lần lấy mẫu lặp lại theo giả định, không tự động có nghĩa xác suất \(p\) nằm trong đúng khoảng đã tính là 95%.

Nó cũng không có nghĩa 95% yêu cầu riêng lẻ nằm trong khoảng đó. Mỗi \(X_i\) chỉ bằng 0 hoặc 1; khoảng đang mô tả sự không chắc chắn về tham số \(p\).

### 5.2. Một khoảng bảo thủ có thể suy ra trực tiếp

Bất đẳng thức Chebyshev cho biến ngẫu nhiên \(Y\) có phương sai hữu hạn phát biểu rằng, với \(\varepsilon>0\):

\[
\Pr(|Y-\mathbb E[Y]|\geq\varepsilon)
\leq\frac{\operatorname{Var}(Y)}{\varepsilon^2}.
\]

Vì \(p(1-p)\leq1/4\) cho \(p\in[0,1]\), mô hình Bernoulli độc lập cho:

\[
\Pr(|\widehat p-p|\geq\varepsilon)
\leq\frac{1}{4n\varepsilon^2}.
\]

Chọn:

\[
\varepsilon=\frac{1}{2\sqrt{n\alpha}},
\qquad 0<\alpha<1.
\]

Ta nhận được khoảng có độ bao phủ ít nhất \(1-\alpha\):

\[
C=\left[
\max(0,\widehat p-\varepsilon),
\min(1,\widehat p+\varepsilon)
\right].
\]

Cắt khoảng về \([0,1]\) không loại bỏ giá trị \(p\) hợp lệ nào, vì \(p\) vốn nằm trong tập này.

Với \(n=10\,000\), \(\widehat p=0{,}074\), \(\alpha=0{,}05\):

\[
\varepsilon=\frac{1}{2\sqrt{500}}
\approx0{,}02236.
\]

Khoảng thu được xấp xỉ:

\[
[0{,}05164,\;0{,}09636]
=[5{,}164\%,\;9{,}636\%].
\]

Khoảng này khá rộng vì dùng giới hạn phương sai lớn nhất và một bất đẳng thức tổng quát. Điểm hữu ích là ta thấy rõ bảo đảm đến từ đâu và phụ thuộc vào những giả định nào. Nó không cần thay \(p\) bằng \(\widehat p\) trong công thức phương sai.

### 5.3. Khoảng xấp xỉ chuẩn thường hẹp hơn nhưng cần điều kiện

Khi cỡ mẫu đủ lớn và tỷ lệ không quá sát 0 hoặc 1, một xấp xỉ thường dùng là:

\[
\widehat p\pm1{,}96
\sqrt{\frac{\widehat p(1-\widehat p)}n}.
\]

Hệ số 1,96 tương ứng khoảng 95% ở giữa của phân bố chuẩn tắc. Đây là khoảng xấp xỉ, không có cùng bảo đảm hữu hạn mẫu như khoảng vừa suy ra bằng Chebyshev.

Với 740 thất bại trên 10.000 yêu cầu, khoảng này xấp xỉ:

\[
0{,}074\pm0{,}00513,
\]

tức khoảng **6,887% đến 7,913%**. Nó hẹp hơn đáng kể nhờ dùng một xấp xỉ cụ thể hơn cho phân bố lấy mẫu.

Không áp dụng công thức một cách máy móc khi số thất bại hoặc số thành công quá ít. Đặc biệt, nếu không thấy thất bại nào thì \(\widehat p=0\), sai số chuẩn thay thế bằng 0 và công thức trên cho khoảng \([0,0]\). Mẫu hữu hạn không cho phép kết luận xác suất thất bại thực sự bằng 0. Khi đó cần một phương pháp khoảng phù hợp với dữ liệu hiếm hoặc một giới hạn có bảo đảm phù hợp.

Phương pháp tạo khoảng nên được chọn theo mục tiêu và điều kiện trước khi dùng kết quả để ra quyết định. Không chọn khoảng chỉ vì nó tạo ra kết luận thuận tiện nhất.

## 6. Ước lượng trung bình và dữ liệu có phụ thuộc

### 6.1. Độ lệch chuẩn khác sai số chuẩn

Với các thời gian xử lý độc lập, cùng phân bố và có phương sai hữu hạn \(\sigma^2\):

\[
\operatorname{Var}(\overline X)=\frac{\sigma^2}{n},
\qquad
\widehat{\operatorname{SE}}(\overline X)=\frac{s}{\sqrt n}.
\]

- \(s\) mô tả mức phân tán của **thời gian từng yêu cầu** trong mẫu.
- \(s/\sqrt n\) ước lượng mức dao động lấy mẫu của **trung bình**.

Ví dụ, nếu \(n=400\), \(\overline x=120\) ms và \(s=60\) ms, sai số chuẩn ước lượng của trung bình là \(3\) ms. Điều này không có nghĩa phần lớn yêu cầu có thời gian nằm trong \(120\pm3\) ms.

Nếu muốn dự đoán thời gian của một yêu cầu mới, phải xét biến thiên của từng yêu cầu và hình dạng phân bố. Nếu muốn kiểm soát độ trễ đuôi, cần phân tích phân vị tương ứng. Cỡ mẫu đủ cho trung bình chưa chắc đủ để ước lượng ổn định một phân vị rất cao.

### 6.2. Công thức phương sai cho thấy vai trò của phụ thuộc

Không giả định độc lập, phương sai trung bình có dạng:

\[
\operatorname{Var}(\overline X)
=\frac1{n^2}\left(
\sum_{i=1}^n\operatorname{Var}(X_i)
+2\sum_{i<j}\operatorname{Cov}(X_i,X_j)
\right).
\]

Các hiệp phương sai dương có thể làm phương sai lớn hơn công thức bỏ qua phụ thuộc. Trong log vận hành, một đợt quá tải có thể ảnh hưởng liên tiếp hàng nghìn yêu cầu; số bản ghi không đồng nghĩa với cùng số quan sát độc lập.

Một cách tiếp cận là xác định đơn vị độc lập hợp lý hơn, chẳng hạn phiên người dùng, máy chủ hoặc khối thời gian, rồi thiết kế phép lấy mẫu và phân tích phù hợp. Không có một quy tắc gộp cố định giải quyết được mọi dạng phụ thuộc; cần hiểu cơ chế tạo dữ liệu.

## 7. So sánh hai phiên bản bằng ước lượng chênh lệch

Giả sử phiên bản A có 740 thất bại trên 10.000 yêu cầu, phiên bản B có 680 thất bại trên 10.000 yêu cầu:

\[
\widehat p_A=0{,}074,
\qquad
\widehat p_B=0{,}068.
\]

Đặt đại lượng đích là:

\[
\Delta=p_B-p_A.
\]

Giá trị ước lượng:

\[
\widehat\Delta=-0{,}006,
\]

tương ứng giảm 0,6 điểm phần trăm, hay giảm khoảng 8,1% so với tỷ lệ của A.

Nếu hai mẫu độc lập và mỗi mẫu thỏa mô hình Bernoulli cùng xác suất trong nhóm, sai số chuẩn thay thế của chênh lệch là:

\[
\widehat{\operatorname{SE}}(\widehat\Delta)
=\sqrt{
\frac{\widehat p_A(1-\widehat p_A)}{n_A}
+\frac{\widehat p_B(1-\widehat p_B)}{n_B}}
\approx0{,}003632.
\]

Khoảng xấp xỉ 95% cho chênh lệch là:

\[
-0{,}006\pm1{,}96\times0{,}003632
\approx[-0{,}01312,\;0{,}00112].
\]

Trên thang điểm phần trăm, khoảng trải từ **−1,312 đến +0,112 điểm phần trăm**. Giá trị quan sát nghiêng về B có ít lỗi hơn, nhưng khoảng xấp xỉ này vẫn chứa 0 và cả một mức tăng nhỏ.

Điều đó không chứng minh hai phiên bản tương đương. Kết luận tương đương cần nêu trước biên chênh lệch được xem là không đáng kể và dùng phương pháp phù hợp với câu hỏi ấy.

Phân tích còn cần trả lời:

- Hai nhóm có được phân bổ để so sánh công bằng không?
- A và B có nhận loại yêu cầu, người dùng và thời điểm tải tương tự nhau không?
- Hai mẫu có thực sự độc lập, hay cùng người dùng tạo dữ liệu ở cả hai nhóm?
- Chênh lệch có ý nghĩa thực tế đủ lớn so với chi phí triển khai không?

Một khoảng hẹp không tự biến so sánh quan sát thành kết luận nhân quả. Nếu B chỉ được chạy vào giờ ít tải, chênh lệch có thể phản ánh điều kiện vận hành thay vì tác động của phiên bản.

## 8. Bootstrap: dùng dữ liệu để xấp xỉ dao động lấy mẫu

Khi thống kê khó có công thức sai số chuẩn đơn giản, ta có thể cân nhắc bootstrap. Với mẫu được xem là các quan sát độc lập, cùng phân bố, quy trình cơ bản là:

1. Từ mẫu gốc có \(n\) quan sát, lấy lại \(n\) quan sát **có hoàn lại**.
2. Tính thống kê cần quan tâm trên mẫu lấy lại đó.
3. Lặp lại nhiều lần để có một tập giá trị thống kê bootstrap.
4. Dùng độ lệch chuẩn của các giá trị này để xấp xỉ sai số chuẩn; hoặc dùng một phương pháp khoảng bootstrap thích hợp.

“Có hoàn lại” nghĩa là một quan sát có thể xuất hiện nhiều lần hoặc không xuất hiện trong một mẫu bootstrap. Số lần lặp bootstrap không làm tăng số quan sát thật; nó chỉ giảm sai số mô phỏng của phép xấp xỉ đang thực hiện.

Bootstrap không tự khắc phục:

- Một nhóm người dùng bị thiếu hoàn toàn khỏi dữ liệu.
- Sai nhãn hoặc sai đơn vị đo.
- Phụ thuộc thời gian khi lấy lại từng dòng như thể độc lập.
- Mẫu quá ít thông tin về các sự kiện hiếm hoặc phần đuôi cần ước lượng.

Với dữ liệu theo cụm hoặc chuỗi thời gian, cách lấy lại cần phản ánh cấu trúc phụ thuộc. Việc dùng các phân vị bootstrap trực tiếp để tạo khoảng cũng cần xem xét điều kiện và tính chất của thống kê; không phải mọi khoảng lấy từ mô phỏng đều có độ bao phủ đúng như mong muốn.

## 9. Phân tích kịch bản khi thiếu dữ liệu

Giả sử 10.000 yêu cầu có log gồm 740 thất bại, nhưng ta biết còn 800 yêu cầu bị thiếu trạng thái. Đối với toàn bộ 10.800 yêu cầu này, không cần giả định xác suất để lập hai biên đơn giản:

- Nếu cả 800 yêu cầu thiếu đều thành công, tỷ lệ thất bại là \(740/10\,800\approx6{,}85\%\).
- Nếu cả 800 yêu cầu thiếu đều thất bại, tỷ lệ là \(1540/10\,800\approx14{,}26\%\).

Vì vậy tỷ lệ trên đúng tập 10.800 yêu cầu nằm trong khoảng **6,85% đến 14,26%**, nếu các bản ghi đã biết được phân loại đúng. Đây là khoảng giới hạn do dữ liệu thiếu, không phải khoảng tin cậy do lấy mẫu.

Khoảng lấy mẫu hẹp cho 10.000 yêu cầu có log không giải quyết được việc thiếu trạng thái của 800 yêu cầu. Nếu việc mất log liên quan đến thất bại, giả định “phần thiếu giống phần quan sát” cần được giải thích và kiểm tra.

Ta có thể lập các kịch bản hẹp hơn nếu có thông tin đáng tin cậy về nhóm thiếu. Khi báo cáo, cần tách điều được dữ liệu xác định với điều đến từ giả định của kịch bản.

## 10. Ví dụ tính toán bằng Java

Đoạn mã sau báo tỷ lệ, sai số chuẩn thay thế và khoảng bảo thủ suy ra từ Chebyshev. Mã chỉ dùng số đếm; giả định thống kê cần được kiểm tra từ cách thu thập dữ liệu.

```java
static void reportFailureRate(long failures, long total, double alpha) {
    if (total <= 0 || failures < 0 || failures > total
            || !(alpha > 0.0 && alpha < 1.0)) {
        throw new IllegalArgumentException("Invalid sample or alpha");
    }

    double rate = (double) failures / total;
    double estimatedSe = Math.sqrt(rate * (1.0 - rate) / total);

    // Assumes independent Bernoulli observations with one common p.
    double radius = 1.0 / (2.0 * Math.sqrt(total * alpha));
    double lower = Math.max(0.0, rate - radius);
    double upper = Math.min(1.0, rate + radius);

    System.out.printf(java.util.Locale.ROOT,
            "rate=%.3f%%, estimated SE=%.3f percentage points%n",
            100.0 * rate, 100.0 * estimatedSe);
    System.out.printf(java.util.Locale.ROOT,
            "Chebyshev interval: [%.3f%%, %.3f%%]%n",
            100.0 * lower, 100.0 * upper);
}
```

Với lời gọi:

```java
reportFailureRate(740, 10_000, 0.05);
```

kết quả sau khi làm tròn là:

```text
rate=7.400%, estimated SE=0.262 percentage points
Chebyshev interval: [5.164%, 9.636%]
```

Các chi tiết cần chú ý:

- Ép kiểu sang `double` trước phép chia để tránh phép chia nguyên.
- Không tính ước lượng tỷ lệ khi `total == 0`.
- `failures` phải nằm trong đoạn từ 0 đến `total`.
- `alpha` là mức thiếu bao phủ được chọn, không phải tỷ lệ lỗi quan sát được.
- `estimatedSe == 0` khi không thấy thất bại không có nghĩa đã biết chắc \(p=0\); khoảng Chebyshev vẫn có bề rộng khác 0.
- Làm tròn chỉ dành cho trình bày; các bước tính dùng giá trị chưa làm tròn.

Chạy được đoạn mã không xác nhận giả định độc lập hay chất lượng log. Cài đặt đúng công thức và kiểm chứng mô hình là hai phần bổ sung cho nhau.

## 11. Cỡ mẫu và quyết định thực tế

### 11.1. Cỡ mẫu cần gắn với độ chính xác mong muốn

Từ giới hạn Chebyshev, muốn bảo đảm:

\[
\Pr(|\widehat p-p|\geq\varepsilon)\leq\alpha,
\]

ta có thể chọn:

\[
n\geq\frac{1}{4\alpha\varepsilon^2}.
\]

Ví dụ, với \(\alpha=0{,}05\) và \(\varepsilon=0{,}01\), tức một điểm phần trăm, điều kiện đủ này cho \(n\geq50\,000\). Đây là thiết kế bảo thủ theo giới hạn đang dùng, không phải cỡ mẫu tối thiểu duy nhất cho mọi phương pháp.

Điều kiện có ý nghĩa khi dữ liệu đáp ứng mô hình. Thu thập 50.000 dòng phụ thuộc hoặc thiên lệch không tạo ra cùng bảo đảm.

### 11.2. So sánh với ngưỡng cần xét cả khoảng

Nếu yêu cầu vận hành là tỷ lệ thất bại không quá 7,5%, giá trị quan sát 7,4% nằm dưới ngưỡng. Tuy nhiên, cả khoảng xấp xỉ chuẩn lẫn khoảng bảo thủ trong ví dụ đều kéo dài lên trên 7,5%.

Vì thế, chỉ nhìn 7,4% chưa đủ để đưa ra cam kết về tham số chưa biết ở mức bảo đảm đã chọn. Có thể cần thêm dữ liệu phù hợp, thiết kế đánh giá khác hoặc quyết định dựa trên chi phí của hai loại sai lầm.

Độ bất định cũng không tự biến thành quyết định duy nhất. Một thay đổi giảm nhẹ tỷ lệ lỗi nhưng tăng mạnh độ trễ có thể không đáng triển khai. Phân tích dữ liệu cần giữ mối liên hệ giữa đại lượng thống kê và mục tiêu thực tế.

## 12. Trình bày kết quả sao cho người khác kiểm tra được

Một báo cáo ngắn nên chứa đủ các thành phần:

1. Đại lượng đích và phạm vi đối tượng, thời gian, cấu hình.
2. Cỡ mẫu, cách lấy mẫu và đơn vị quan sát.
3. Ước lượng điểm cùng đơn vị rõ ràng.
4. Khoảng hoặc số đo bất định, phương pháp và giả định.
5. Những nguồn bất định chưa được bao gồm.
6. Ý nghĩa đối với quyết định cụ thể.

Ví dụ:

> Trong mẫu 10.000 yêu cầu của cấu hình A, 740 yêu cầu thất bại, tương ứng 7,4%. Nếu các yêu cầu là những quan sát Bernoulli độc lập có cùng xác suất thất bại và được ghi nhận đúng, khoảng bảo thủ từ bất đẳng thức Chebyshev với độ bao phủ ít nhất 95% là 5,164%–9,636%. Khoảng này chỉ xét dao động lấy mẫu theo mô hình, chưa xử lý dữ liệu thiếu hoặc thay đổi điều kiện vận hành. Kết quả chưa đủ để bảo đảm tỷ lệ thất bại không quá 7,5% trên phạm vi đang xét.

Báo cáo này cho phép người đọc kiểm tra cả phép tính lẫn phạm vi kết luận. Nếu giả định thay đổi, họ biết phần nào cần tính lại.

## 13. Bài tập tự thực hành

### Bài 1: Quan sát chính xác hay ước lượng?

Một tệp log đầy đủ có 2.000 yêu cầu và 120 thất bại. Hãy giải thích sự khác nhau giữa phát biểu “6% yêu cầu trong tệp thất bại” và “xác suất thất bại của yêu cầu ngày mai là 6%”.

**Gợi ý:** phát biểu đầu mô tả đúng tập dữ liệu; phát biểu sau cần giả định về tính đại diện và sự ổn định của quá trình giữa hai thời điểm.

### Bài 2: Phân biệt độ phân tán và sai số chuẩn

Có 900 thời gian xử lý độc lập, cùng phân bố với trung bình mẫu 80 ms và độ lệch chuẩn mẫu 45 ms. Tính sai số chuẩn ước lượng của trung bình. Có thể nói 95% yêu cầu nằm trong khoảng 80 ± 1,5 ms không?

**Gợi ý:** sai số chuẩn là \(45/\sqrt{900}=1{,}5\) ms. Nó mô tả độ bất định của ước lượng trung bình, không phải khoảng chứa các thời gian xử lý riêng lẻ.

### Bài 3: Không thấy lỗi có nghĩa gì?

Một mẫu 100 yêu cầu không có thất bại. Với \(\alpha=0{,}05\), tính khoảng Chebyshev đã giới thiệu. So sánh với việc thay \(\widehat p=0\) vào khoảng xấp xỉ chuẩn đơn giản.

**Gợi ý:** bán kính Chebyshev là \(1/(2\sqrt5)\approx0{,}2236\), nên khoảng sau khi cắt là \([0,0{,}2236]\). Khoảng rộng nhưng thể hiện rằng dữ liệu hữu hạn không chứng minh \(p=0\). Khoảng xấp xỉ chuẩn đơn giản suy biến thành \([0,0]\) và không phù hợp với trường hợp này.

### Bài 4: Nhận diện đơn vị quan sát

Một mẫu có 1.000 yêu cầu nhưng chỉ đến từ 10 người dùng. Hãy nêu lý do không thể tự động áp dụng mọi công thức dành cho 1.000 quan sát độc lập khi câu hỏi quan tâm đến trải nghiệm người dùng.

**Gợi ý:** các yêu cầu của cùng người dùng có thể phụ thuộc và một người có thể đóng góp nhiều dòng hơn người khác. Cần xác định lại đại lượng đích, cách lấy mẫu và cấu trúc phụ thuộc trước khi chọn cách tính bất định.

Một ước lượng hữu ích luôn đi cùng câu trả lời cho ba câu hỏi: nó ước lượng điều gì, độ bất định được tính dưới giả định nào và những giới hạn nào còn ảnh hưởng đến quyết định.
