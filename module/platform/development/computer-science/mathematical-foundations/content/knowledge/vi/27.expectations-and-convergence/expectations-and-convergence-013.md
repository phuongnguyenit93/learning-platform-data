# Định lý giới hạn trung tâm và các giả thiết áp dụng

Tổng số yêu cầu thành công là một biến rời rạc. Tổng thời gian của các tác vụ có thể được tạo từ những thời gian riêng lẻ lệch mạnh về bên phải. Dù các phân bố ban đầu khác nhau, sau khi cộng nhiều đóng góp độc lập và chuẩn hóa phù hợp, phân bố kết quả có thể gần một đường cong chuẩn.

**Định lý giới hạn trung tâm** giải thích hiện tượng đó. Nó là một phát biểu về phân bố của **tổng hoặc trung bình đã chuẩn hóa**, không phải lời khẳng định rằng mọi dữ liệu tự trở thành chuẩn khi có nhiều quan sát.

Trong chương **Kỳ vọng và hội tụ**, bài học này trình bày phiên bản cơ bản, cách sử dụng để xấp xỉ xác suất và những điều kiện không được bỏ qua. Trọng tâm là phân biệt định lý giới hạn, xấp xỉ hữu hạn, luật số lớn và các cận xác suất được chứng minh cho một cỡ mẫu cụ thể.

## 1. Bài toán: phân bố của tổng nhiều đóng góp

Cho các biến \(X_1,\ldots,X_n\), đặt:

\[
S_n=\sum_{i=1}^{n}X_i,
\qquad
\overline X_n=\frac{S_n}{n}.
\]

Nếu các biến độc lập, cùng có trung bình \(\mu\) và phương sai hữu hạn \(\sigma^2\), thì:

\[
\mathbb E[S_n]=n\mu,
\qquad
\operatorname{Var}(S_n)=n\sigma^2,
\]

\[
\mathbb E[\overline X_n]=\mu,
\qquad
\operatorname{Var}(\overline X_n)=\frac{\sigma^2}{n}.
\]

Những công thức này cho vị trí và mức dao động, nhưng chưa cho toàn bộ phân bố. Định lý giới hạn trung tâm mô tả hình dạng phân bố sau khi trừ trung bình và chia độ lệch chuẩn.

## 2. Phát biểu phiên bản độc lập và cùng phân bố

Giả sử \(X_1,X_2,\ldots\) độc lập tương hỗ và cùng phân bố, thường viết i.i.d., với:

\[
\mathbb E[X_i]=\mu,
\qquad
0<\operatorname{Var}(X_i)=\sigma^2<\infty.
\]

Định nghĩa:

\[
\boxed{
Z_n=\frac{S_n-n\mu}{\sigma\sqrt n}
=\frac{\sqrt n(\overline X_n-\mu)}{\sigma}.
}
\]

Khi \(n\to\infty\):

\[
\boxed{Z_n\xrightarrow{d}N(0,1).}
\]

Ký hiệu \(\xrightarrow{d}\) nghĩa là **hội tụ theo phân bố**. Nếu \(\Phi\) là CDF của chuẩn tắc, phát biểu cụ thể là:

\[
\boxed{
\lim_{n\to\infty}P(Z_n\le z)=\Phi(z)
\quad\text{với mọi }z\in\mathbb R.
}
\]

CDF chuẩn tắc liên tục ở mọi điểm nên không cần loại trừ ngưỡng nào trong phát biểu này.

### 2.1. Những gì cần và không cần trong phiên bản này

| Điều kiện | Vai trò |
|---|---|
| Độc lập tương hỗ | Cho phép phân tích tổng từ các đóng góp không phụ thuộc |
| Cùng phân bố | Một cơ chế chung có trung bình và phương sai cố định |
| Kỳ vọng hữu hạn | Xác định tâm \(n\mu\) |
| Phương sai hữu hạn dương | Xác định thang \(\sigma\sqrt n\) không suy biến |

Không yêu cầu từng \(X_i\) có phân bố chuẩn, đối xứng hoặc liên tục. Các biến Bernoulli và các biến có phân bố lệch vẫn có thể đáp ứng định lý.

Không yêu cầu MGF hữu hạn quanh 0. Đó là một giả thiết mạnh hơn, hữu ích cho một số cách chứng minh hoặc cận đuôi, nhưng không nằm trong phiên bản cơ bản trên.

### 2.2. Trường hợp phương sai bằng 0

Nếu \(\sigma^2=0\), mỗi \(X_i=\mu\) với xác suất 1, nên tổng không dao động. Công thức \(Z_n\) chia cho 0 và không được xác định.

Trường hợp này dễ mô tả trực tiếp nhưng không tạo giới hạn chuẩn tắc. Điều kiện \(\sigma>0\) không chỉ là chi tiết ký hiệu.

## 3. Chuẩn hóa đúng: ba thang đo khác nhau

Định lý có thể được diễn giải dưới dạng xấp xỉ:

\[
S_n\approx N(n\mu,n\sigma^2),
\]

\[
\overline X_n\approx N\left(\mu,\frac{\sigma^2}{n}\right),
\]

\[
Z_n\approx N(0,1).
\]

Ký hiệu \(N(m,v)\) trong bài dùng tham số thứ hai là **phương sai**.

| Đại lượng | Trung bình | Độ lệch chuẩn |
|---|---:|---:|
| Tổng \(S_n\) | \(n\mu\) | \(\sigma\sqrt n\) |
| Trung bình \(\overline X_n\) | \(\mu\) | \(\sigma/\sqrt n\) |
| Tổng chuẩn hóa \(Z_n\) | 0 | 1 |

Không chia tổng đã trừ trung bình cho \(n\sigma\): mẫu số đúng để có phương sai 1 là \(\sigma\sqrt n\).

Cũng không kết luận \(\overline X_n\) tiến tới chuẩn tắc. Trung bình tiến gần \(\mu\), còn độ lệch của trung bình được phóng đại bởi \(\sqrt n\) mới có giới hạn chuẩn không suy biến.

## 4. Hội tụ theo phân bố có nghĩa và không có nghĩa gì?

### 4.1. Xấp xỉ các ngưỡng chuẩn hóa cố định

Với các số cố định \(a<b\):

\[
P(a<Z_n\le b)\longrightarrow\Phi(b)-\Phi(a).
\]

Điều này cho phép xấp xỉ những xác suất trong vùng cách trung bình một số độ lệch chuẩn cố định.

Chẳng hạn, sự kiện:

\[
|\overline X_n-\mu|\le c\frac\sigma{\sqrt n}
\]

có xác suất tiến tới \(\Phi(c)-\Phi(-c)\), với \(c>0\) cố định.

### 4.2. Không phải từng giá trị chạy đều tiến tới một mẫu chuẩn

Định lý nói về **phân bố** của \(Z_n\). Nó không nói một đường chạy cụ thể của \(Z_n\) tiến tới một giá trị cố định hoặc tới một “giá trị chuẩn” được chọn sẵn.

Nó cũng không bảo đảm rằng ước lượng trên từng đường chạy sẽ gần tham số hơn sau mỗi lần tăng số mẫu. Dao động vẫn có thể làm sai lệch tạm thời tăng lên.

### 4.3. Không làm phân bố rời rạc thành liên tục ở từng \(n\)

Nếu tổng \(S_n\) là số nguyên, nó vẫn rời rạc với mọi \(n\) hữu hạn. Phân phối chuẩn là một xấp xỉ cho cách khối xác suất phân bổ, không phải sự thay đổi miền giá trị của biến gốc.

Việc hai mô hình có miền giá trị khác nhau giải thích vì sao cần chú ý biên, xác suất điểm và hiệu chỉnh liên tục trong các bài đếm.

## 5. Ví dụ nhị thức và hiệu chỉnh liên tục

Gieo 100 bit độc lập cân bằng. Gọi \(S\) là số bit 1:

\[
S\sim\operatorname{Bin}(100,1/2).
\]

Ta có:

\[
\mathbb E[S]=50,
\qquad
\operatorname{Var}(S)=25,
\qquad
\operatorname{SD}(S)=5.
\]

Xấp xỉ chuẩn dùng:

\[
Y\sim N(50,25).
\]

Cần tính \(P(45\le S\le55)\).

### 5.1. Ý tưởng hiệu chỉnh liên tục

Mỗi khối xác suất tại số nguyên \(k\) được đối chiếu với vùng liên tục quanh \(k\), thường là khoảng \([k-0{,}5,k+0{,}5]\).

Vì thế:

\[
P(45\le S\le55)
\approx P(44{,}5\le Y\le55{,}5).
\]

Chuẩn hóa:

\[
\begin{aligned}
P(44{,}5\le Y\le55{,}5)
&=P\left(-1{,}1\le\frac{Y-50}{5}\le1{,}1\right)\\
&=\Phi(1{,}1)-\Phi(-1{,}1)\\
&\approx0{,}7287.
\end{aligned}
\]

Đây là xấp xỉ, không phải kết quả được bảo đảm chính xác chỉ bởi tên định lý.

### 5.2. Dấu biên của biến nguyên

Một số cách chuyển thường dùng:

| Biến cố rời rạc | Biến cố chuẩn có hiệu chỉnh |
|---|---|
| \(S\le k\) | \(Y\le k+0{,}5\) |
| \(S\ge k\) | \(Y\ge k-0{,}5\) |
| \(S=k\) | \(k-0{,}5\le Y\le k+0{,}5\) |
| \(a\le S\le b\) | \(a-0{,}5\le Y\le b+0{,}5\) |

Không lấy \(P(Y=k)=0\) làm xấp xỉ trực tiếp cho khối xác suất dương \(P(S=k)\). Cần một vùng quanh điểm hoặc một phương pháp xấp xỉ cục bộ phù hợp.

Hiệu chỉnh liên tục thường cải thiện xấp xỉ cho biến trên lưới số nguyên, nhưng không sửa được những giả thiết sai hoặc việc phân bố quá xa chế độ phù hợp.

## 6. Ví dụ thời gian lệch nhưng trung bình có thể gần chuẩn

Giả sử \(T_1,\ldots,T_n\) độc lập và cùng có phân phối mũ với tốc độ \(0{,}2\) mỗi giây. Khi đó:

\[
\mu=5\text{ giây},
\qquad
\sigma=5\text{ giây}.
\]

Mỗi thời gian riêng lẻ không âm và lệch phải. Với \(n=100\), trung bình có:

\[
\mathbb E[\overline T]=5,
\qquad
\operatorname{SD}(\overline T)=\frac5{10}=0{,}5.
\]

Dùng xấp xỉ giới hạn trung tâm:

\[
\overline T\approx N(5,0{,}25).
\]

Ví dụ:

\[
\begin{aligned}
P(4{,}5\le\overline T\le5{,}5)
&\approx\Phi(1)-\Phi(-1)\\
&\approx0{,}6827.
\end{aligned}
\]

Từng \(T_i\) vẫn có phân phối mũ. Đại lượng đang được xấp xỉ chuẩn là trung bình của chúng, không phải một quan sát thời gian đơn lẻ.

Con số \(n=100\) không tạo một bảo đảm sai số chung cho mọi phân bố. Ví dụ này cần được đọc trong cơ chế đã nêu; nếu muốn chứng nhận mức chính xác cụ thể, cần công thức chính xác hoặc một đánh giá sai số bổ sung.

## 7. Không có quy tắc cỡ mẫu duy nhất cho mọi phân bố

Một câu như “có ít nhất 30 mẫu thì dùng chuẩn” chỉ là một kinh nghiệm trong một số tình huống, không phải phát biểu của định lý giới hạn trung tâm.

Tốc độ gần chuẩn phụ thuộc vào hình dạng phân bố, mức lệch, đuôi và tham số. Nó cũng phụ thuộc xác suất cần tính nằm gần trung tâm hay ở vùng rất hiếm.

### 7.1. Một nghìn phép thử vẫn có thể chưa gần chuẩn

Cho:

\[
S\sim\operatorname{Bin}(1000,10^{-4}).
\]

Số phép thử là 1000 nhưng trung bình chỉ bằng:

\[
\mu=0{,}1.
\]

Xác suất không có thành công:

\[
P(S=0)=(1-10^{-4})^{1000}\approx0{,}9048.
\]

Với chuẩn hóa \(Z=(S-\mu)/\sigma\), sự kiện \(Z\le0\) chính là \(S\le0{,}1\), tương đương \(S=0\). Vì vậy:

\[
P(Z\le0)\approx0{,}9048,
\]

rất khác \(\Phi(0)=0{,}5\).

Nhiều phép thử chưa đủ nếu phần lớn khối xác suất vẫn nằm ở một điểm. Với tham số \(p=10^{-4}\) giữ cố định, định lý vẫn đúng khi \(n\) tiến tới vô hạn, nhưng cỡ mẫu cụ thể này chưa phản ánh chế độ gần chuẩn tốt.

Trong bài nhị thức, việc xem cả \(np\) và \(n(1-p)\) là một phép kiểm tra thực hành hữu ích. Các ngưỡng kinh nghiệm cho hai đại lượng này không thay cho một bảo đảm sai số áp dụng cho mọi câu hỏi.

## 8. Berry–Esseen: một đánh giá sai số khi có moment bậc ba

Phiên bản cơ bản của định lý giới hạn trung tâm chỉ nói hội tụ, không cung cấp tốc độ. Nếu có thêm:

\[
\rho=\mathbb E[|X_1-\mu|^3]<\infty,
\]

thì bất đẳng thức Berry–Esseen cho một hằng số phổ quát hữu hạn \(C\) sao cho:

\[
\boxed{
\sup_{z\in\mathbb R}
|P(Z_n\le z)-\Phi(z)|
\le\frac{C\rho}{\sigma^3\sqrt n}.
}
\]

Điều quan trọng ở đây là cấu trúc đánh giá, không phải một giá trị hằng số cụ thể:

- Sai số CDF được khống chế theo \(1/\sqrt n\).
- Hệ số \(\rho/\sigma^3\) không có đơn vị và phụ thuộc phân bố.
- Các phân bố khác nhau có thể cần cỡ mẫu rất khác để đạt cùng cận sai số.

Moment bậc ba hữu hạn là điều kiện của đánh giá tốc độ này, không phải điều kiện bắt buộc cho phiên bản i.i.d. của định lý giới hạn trung tâm với phương sai hữu hạn.

### 8.1. Sai số tuyệt đối khác sai số tương đối ở đuôi

Giả sử một đánh giá chỉ bảo đảm sai số xác suất không quá 0,01. Nó có thể hữu ích khi xác suất khoảng 0,5, nhưng không đủ để xác nhận một xác suất đuôi khoảng \(10^{-6}\).

Cận sai số tuyệt đối nhỏ không tự cho sai số tương đối nhỏ đối với sự kiện cực hiếm. Đó là lý do cần thận trọng khi dùng xấp xỉ chuẩn để báo những xác suất rất nhỏ.

### 8.2. Ngưỡng thay đổi theo \(n\)

Định lý phát biểu hội tụ CDF tại mỗi ngưỡng chuẩn hóa cố định. Một sự kiện có độ lệch tỷ lệ cố định của tổng, chẳng hạn \(S_n\ge(1+\delta)n\mu\), thường tương ứng với ngưỡng chuẩn hóa tăng theo \(\sqrt n\).

Phát biểu giới hạn cơ bản không tự bảo đảm độ chính xác tương đối ở vùng ngưỡng di chuyển đó. Các cận Chernoff, công thức phân bố chính xác hoặc lý thuyết sai lệch lớn có thể phù hợp hơn, tùy giả thiết và mục tiêu.

## 9. Luật số lớn và giới hạn trung tâm trả lời hai câu hỏi

Với các giả thiết i.i.d. hữu hạn phương sai:

\[
\overline X_n\xrightarrow{P}\mu
\]

là một phát biểu luật số lớn: trung bình tiến gần tham số theo xác suất.

Định lý giới hạn trung tâm nói:

\[
\frac{\sqrt n(\overline X_n-\mu)}\sigma\xrightarrow{d}N(0,1).
\]

Nó mô tả hình dạng của dao động sau khi phóng đại độ lệch theo thang \(\sqrt n\).

| Câu hỏi | Công cụ điển hình |
|---|---|
| Trung bình có tiến gần \(\mu\) không? | Luật số lớn |
| Dao động quanh \(\mu\) có hình dạng gì sau chuẩn hóa? | Định lý giới hạn trung tâm |
| Với đúng \(n\), xác suất sai lệch không vượt mức nào? | Cận tập trung hoặc đánh giá sai số hữu hạn |
| Xác suất chính xác của một sự kiện cụ thể là bao nhiêu? | Phân bố chính xác nếu có thể tính |

Các kết quả liên hệ với nhau nhưng không thể thay thế hoàn toàn. Một định lý hội tụ không tự đưa ra một mức rủi ro hữu hạn, còn một cận trên có thể bảo đảm mục tiêu mà không xấp xỉ sát giá trị thật.

## 10. Điều gì xảy ra nếu các giả thiết sai?

### 10.1. Phụ thuộc hoàn toàn

Cho một biến không hằng \(Y\) có phương sai hữu hạn và đặt:

\[
X_1=X_2=\cdots=Y.
\]

Khi đó:

\[
S_n=nY,
\qquad
\overline X_n=Y.
\]

Trung bình không tập trung thêm quanh \(\mathbb E[Y]\) khi tăng \(n\). Phương sai tổng là \(n^2\operatorname{Var}(Y)\), không phải \(n\operatorname{Var}(Y)\).

Dùng chuẩn hóa i.i.d. trong trường hợp này sẽ sai ngay ở mức phương sai. Nhiều bản sao không tạo nhiều thông tin độc lập.

### 10.2. Phương sai vô hạn

Một phân bố có đuôi nặng có thể không có phương sai hữu hạn; khi đó \(\sigma\sqrt n\) không phải thang chuẩn hóa được xác định như trong định lý.

Ví dụ nổi bật là các biến độc lập có phân phối Cauchy chuẩn. Kỳ vọng và phương sai không tồn tại, và trung bình của \(n\) biến vẫn có phân phối Cauchy chuẩn. Nó không tiến gần chuẩn hay tập trung quanh một kỳ vọng hữu hạn.

Một số phân bố có phương sai vô hạn có các định lý giới hạn khác với cách chuẩn hóa khác. Không áp phát biểu chuẩn chỉ vì có nhiều số được cộng.

### 10.3. Một thành phần chi phối

Nếu các biến không cùng phân bố, số lượng số hạng lớn chưa đủ. Trong một họ bài toán, có thể có \(n-1\) số hạng bằng 0 và chỉ một số hạng Bernoulli không hằng. Tổng chuẩn hóa vẫn chỉ có hai giá trị, dù số số hạng được gọi là \(n\).

Để có một giới hạn chuẩn tổng quát, cần kiểm soát việc một vài đóng góp chiếm phần lớn dao động của tổng.

### 10.4. Lựa chọn mẫu và dừng theo dữ liệu

Nếu liên tục xem dữ liệu rồi dừng đúng khi trung bình vượt một ngưỡng, cỡ mẫu là ngẫu nhiên và phụ thuộc các quan sát. Phân bố của kết quả tại lúc dừng không được xác định tự động bằng công thức cho một \(n\) cố định.

Tương tự, chỉ lưu các lần chạy nhanh hoặc thành công làm thay đổi phân bố quan sát. Cần mô hình hóa quy tắc dừng và bước chọn trước khi áp dụng một định lý tương ứng.

## 11. Không cùng phân bố vẫn có thể có định lý giới hạn

Giả thiết i.i.d. là một phiên bản đủ đơn giản, không phải cách duy nhất để có giới hạn chuẩn.

Ví dụ, xét các biến độc lập \(X_i\) với trung bình \(\mu_i\), phương sai \(\sigma_i^2\), đặt:

\[
s_n^2=\sum_{i=1}^{n}\sigma_i^2.
\]

Một điều kiện đủ quen thuộc, cùng với \(s_n^2\to\infty\), là **điều kiện Lindeberg**: với mọi \(\varepsilon>0\),

\[
\frac1{s_n^2}\sum_{i=1}^{n}
\mathbb E\left[(X_i-\mu_i)^2
\mathbf1_{\{|X_i-\mu_i|>\varepsilon s_n\}}\right]
\longrightarrow0.
\]

Khi đó:

\[
\frac{\sum_i(X_i-\mu_i)}{s_n}\xrightarrow{d}N(0,1).
\]

Trực giác của điều kiện là phần phương sai đến từ những đóng góp rất lớn so với thang tổng phải trở nên không đáng kể. Nó giúp loại bỏ tình huống một số ít số hạng hoặc những lần nhảy cực lớn chi phối tổng.

Không cần dùng định lý mở rộng này cho mọi bài cơ bản. Nhưng khi các biến không cùng phân bố, phải xác định một phiên bản phù hợp và kiểm tra giả thiết của nó, thay vì chỉ bỏ chữ “cùng phân bố” khỏi phát biểu cũ.

Đối với dữ liệu phụ thuộc theo thời gian, cũng có các định lý giới hạn riêng, thường kèm điều kiện về mức phụ thuộc và thang phương sai dài hạn. Công thức sai số chuẩn \(\sigma/\sqrt n\) không tự đúng cho mọi chuỗi thời gian.

## 12. Khi phương sai chưa biết: chuẩn hóa bằng độ lệch chuẩn mẫu

Trong mô hình i.i.d. với phương sai hữu hạn dương, độ lệch chuẩn thật \(\sigma\) thường chưa biết. Với \(n\ge2\), đặt:

\[
\widehat\sigma_n^2
=\frac1{n-1}\sum_{i=1}^{n}(X_i-\overline X_n)^2.
\]

Ước lượng này hội tụ về \(\sigma^2\) theo xác suất. Kết hợp với định lý giới hạn trung tâm và định lý Slutsky cho:

\[
\boxed{
\frac{\sqrt n(\overline X_n-\mu)}{\widehat\sigma_n}
\xrightarrow{d}N(0,1).
}
\]

Ở những mẫu có \(\widehat\sigma_n=0\), tỷ số thông thường chưa được xác định; dưới giả thiết phương sai thật dương, xác suất gặp tình huống suy biến này giảm đi khi số mẫu tăng.

Một hệ quả thực hành là khoảng xấp xỉ:

\[
\overline X_n\pm1{,}96\frac{\widehat\sigma_n}{\sqrt n}.
\]

Trong phạm vi giả thiết và khi xấp xỉ đủ phù hợp, quy trình tạo khoảng có xác suất bao phủ tiệm cận khoảng 95% qua những mẫu lặp lại.

### 12.1. Không nhầm khoảng cho trung bình với khoảng cho một quan sát

Độ lệch chuẩn của trung bình là \(\sigma/\sqrt n\), nhỏ hơn độ lệch chuẩn \(\sigma\) của một quan sát. Khoảng ước lượng trung bình không phải khoảng dự đoán cho thời gian của yêu cầu tiếp theo.

Một hệ thống có thể có trung bình được ước lượng rất chính xác nhưng từng yêu cầu vẫn biến động mạnh.

### 12.2. Xấp xỉ không là kết quả đúng tuyệt đối cho mọi mẫu

Khoảng trên không tự có bao phủ đúng 95% ở mọi \(n\) và mọi phân bố. Nếu dữ liệu gốc chuẩn, thống kê dùng độ lệch chuẩn mẫu có phân phối Student với \(n-1\) bậc tự do, cho một kết quả hữu hạn riêng. Với phân bố tổng quát, kết luận chuẩn hóa ở trên là tiệm cận.

Không biến một quy tắc xấp xỉ thành một bảo đảm chính xác nếu chưa có định lý hoặc đánh giá sai số tương ứng.

## 13. Vì sao một dạng chuẩn xuất hiện? Phác thảo bằng hàm đặc trưng

Đặt:

\[
Y_i=\frac{X_i-\mu}{\sigma}.
\]

Khi đó \(\mathbb E[Y_i]=0\), \(\mathbb E[Y_i^2]=1\). Hàm đặc trưng của một biến thực là:

\[
\varphi_Y(t)=\mathbb E[e^{itY}],
\]

với \(i^2=-1\). Khác MGF, hàm này luôn tồn tại vì \(|e^{itY}|=1\).

Điều kiện moment bậc hai cho khai triển gần 0:

\[
\varphi_Y(u)=1-\frac{u^2}{2}+o(u^2).
\]

Vì:

\[
Z_n=\frac1{\sqrt n}\sum_iY_i,
\]

độc lập và cùng phân bố cho:

\[
\begin{aligned}
\varphi_{Z_n}(t)
&=\left(\varphi_Y\left(\frac t{\sqrt n}\right)\right)^n\\
&=\left(1-\frac{t^2}{2n}+o\left(\frac1n\right)\right)^n\\
&\longrightarrow e^{-t^2/2}.
\end{aligned}
\]

Biểu thức cuối là hàm đặc trưng của chuẩn tắc. Định lý liên tục của hàm đặc trưng chuyển kết quả này thành hội tụ theo phân bố.

Phác thảo cho thấy ba yếu tố cùng làm việc: trừ trung bình loại hạng bậc nhất, chia theo \(\sqrt n\) giữ hạng phương sai, và độc lập biến tổng thành tích. Một chứng minh chỉ bằng MGF thường cần thêm điều kiện hữu hạn hàm mũ, nên không tự chứng minh phiên bản đầy đủ chỉ có moment bậc hai.

## 14. Quy trình áp dụng có thể kiểm tra

Trước khi tính một xác suất chuẩn xấp xỉ, hãy:

1. Xác định đang xét một quan sát, tổng, trung bình hay một thống kê khác.
2. Nêu cơ chế lấy mẫu và các giả thiết độc lập, cùng phân bố hoặc một phiên bản mở rộng phù hợp.
3. Kiểm tra kỳ vọng và phương sai hữu hạn; xử lý riêng phương sai 0.
4. Tính đúng trung bình và độ lệch chuẩn của chính đại lượng đang xét.
5. Chuyển các biên sang ngưỡng chuẩn hóa, giữ đơn vị nhất quán.
6. Nếu biến rời rạc, xem xét hiệu chỉnh liên tục hoặc một cách tính phù hợp hơn.
7. Đánh giá cỡ mẫu, độ lệch, đuôi và mức xác suất cần độ chính xác.
8. Ghi rõ kết quả là xấp xỉ, hoặc bổ sung một cận sai số khi cần bảo đảm.

Nếu giả thiết còn không chắc chắn, có thể dùng mô hình chính xác khi biết cơ chế, hoặc một cận chỉ cần những thông tin đã được xác lập. Không cần cố dùng chuẩn cho mọi bài toán có nhiều quan sát.

## 15. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Có nhiều dữ liệu thì từng quan sát trở thành chuẩn | Định lý nói về tổng hoặc trung bình chuẩn hóa. |
| Cứ \(n\ge30\) là xấp xỉ luôn chính xác | Không có một ngưỡng chung bảo đảm cho mọi phân bố và mọi câu hỏi. |
| Chia tổng đã trừ trung bình cho \(n\sigma\) | Thang độ lệch chuẩn đúng là \(\sigma\sqrt n\). |
| Dùng \(\sigma\) làm sai số chuẩn của trung bình | Sai số chuẩn theo mô hình i.i.d. là \(\sigma/\sqrt n\). |
| Chỉ cần cùng phân bố, không cần xét phụ thuộc | Các bản sao hoặc trạng thái chung có thể làm kết luận thất bại. |
| Phương sai vô hạn vẫn dùng công thức chuẩn hóa cũ | Phiên bản cơ bản không áp dụng; cần mô hình và định lý khác. |
| Định lý giới hạn cho xác suất đuôi cực nhỏ chính xác | Hội tụ CDF không tự bảo đảm sai số tương đối tốt ở đuôi. |
| Lấy xác suất điểm của chuẩn để xấp xỉ khối rời rạc | Cần tích phân trên một vùng, thường có hiệu chỉnh liên tục. |
| Trung bình hội tụ nghĩa sai số giảm sau mỗi mẫu | Hội tụ không phải đơn điệu trên từng đường quan sát. |
| Khoảng cho trung bình là khoảng dự đoán yêu cầu tiếp theo | Hai đối tượng có mức dao động khác nhau. |

## 16. Bài tập tự kiểm tra

### Bài 1: Chuẩn hóa tổng và trung bình

Các biến i.i.d. có trung bình 10, phương sai 9. Với \(n=100\), viết trung bình và độ lệch chuẩn của tổng, của trung bình mẫu.

**Gợi ý đối chiếu:** Tổng có trung bình 1000, độ lệch chuẩn 30. Trung bình mẫu có trung bình 10, độ lệch chuẩn 0,3.

### Bài 2: Đổi ngưỡng

Với Bài 1, dùng xấp xỉ chuẩn để viết \(P(\overline X_{100}\le10{,}6)\) theo \(\Phi\).

**Gợi ý đối chiếu:** Ngưỡng chuẩn hóa bằng \((10{,}6-10)/0{,}3=2\), nên xác suất xấp xỉ \(\Phi(2)\), nếu xấp xỉ phù hợp.

### Bài 3: Hiệu chỉnh liên tục

Một biến đếm \(S\) được xấp xỉ bởi chuẩn \(Y\). Muốn tính \(P(S\ge20)\), biên liên tục thường dùng là 19,5 hay 20,5?

**Gợi ý đối chiếu:** Dùng \(P(Y\ge19{,}5)\), để bao gồm khối tại 20.

### Bài 4: Phụ thuộc

Có một biến Bernoulli \(B\), và mọi \(X_i=B\). Trung bình mẫu có phương sai giảm theo \(1/n\) không?

**Gợi ý đối chiếu:** Không. Trung bình luôn bằng \(B\), nên phương sai giữ nguyên. Giả thiết độc lập bị vi phạm.

### Bài 5: Phân biệt đại lượng

Thu thập một triệu giá trị thời gian có phân phối mũ i.i.d. Có thể nói một thời gian riêng lẻ gần chuẩn vì có nhiều dữ liệu không?

**Gợi ý đối chiếu:** Không. Phân phối của một quan sát vẫn là mũ. Trung bình hoặc tổng chuẩn hóa là đối tượng của định lý giới hạn trung tâm.

### Bài 6: Mức chính xác ở đuôi

Một đánh giá bảo đảm sai số tuyệt đối của một xác suất xấp xỉ không quá 0,005. Có đủ để xác nhận xác suất thật xấp xỉ \(10^{-7}\) với sai số tương đối nhỏ không?

**Gợi ý đối chiếu:** Không. Cận sai số lớn hơn rất nhiều mức xác suất đang quan tâm. Cần công cụ kiểm soát phù hợp với đuôi hiếm.

### Bài 7: Cỡ mẫu và sự kiện hiếm

Có 1000 phép thử độc lập, mỗi phép thành công với xác suất \(10^{-4}\). Vì sao số lần thành công không được xem là gần chuẩn chỉ từ con số 1000?

**Gợi ý đối chiếu:** Trung bình chỉ bằng 0,1 và xác suất số thành công bằng 0 khoảng 0,9048. Phân bố vẫn tập trung mạnh vào một điểm và lệch rõ rệt.

## 17. Những điều cần nắm vững

Phiên bản cơ bản của định lý giới hạn trung tâm áp dụng cho các biến i.i.d. có phương sai hữu hạn dương. Tổng được trừ \(n\mu\) và chia \(\sigma\sqrt n\) hội tụ theo phân bố tới chuẩn tắc; trung bình cần thang tương ứng \(\sigma/\sqrt n\).

Định lý mô tả phân bố của dao động, trong khi luật số lớn mô tả việc trung bình tiến gần tham số. Một kết quả giới hạn không tự đưa ra sai số hữu hạn hoặc độ chính xác tương đối cho những sự kiện cực hiếm.

Khi vận dụng, phải kiểm tra cơ chế phụ thuộc, đuôi phân bố, quy tắc chọn dữ liệu và đối tượng đang được chuẩn hóa. Xấp xỉ chuẩn là một công cụ mạnh khi có cơ sở, nhưng giá trị của nó nằm ở việc áp dụng đúng giả thiết và đúng loại câu hỏi, không ở một quy tắc cỡ mẫu cố định cho mọi tình huống.