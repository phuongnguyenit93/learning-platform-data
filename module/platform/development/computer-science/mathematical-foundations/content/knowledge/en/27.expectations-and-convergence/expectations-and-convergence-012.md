# Luật số lớn và ý nghĩa của trung bình mẫu

Một đồng xu cân bằng không cần cho đúng 50 lần ngửa trong 100 lần tung. Một thuật toán có thời gian chạy kỳ vọng 10 cũng không cần tạo ra trung bình đúng bằng 10 sau một số lượt thử cố định. Tuy nhiên, dưới những điều kiện phù hợp, trung bình của nhiều quan sát sẽ tiến gần kỳ vọng của mô hình.

**Luật số lớn** làm chính xác phát biểu đó. Nó là cơ sở để dùng tần suất và trung bình thực nghiệm nhằm ước lượng xác suất, chi phí thuật toán hoặc các đại lượng kỳ vọng. Để diễn giải đúng, cần phân biệt sự hội tụ khi số quan sát tăng với một bảo đảm tuyệt đối cho một tập dữ liệu hữu hạn.

## 1. Trung bình mẫu là một biến ngẫu nhiên

Cho các biến ngẫu nhiên \(X_1,X_2,\ldots\), trong đó \(X_i\) là giá trị của lần quan sát thứ i. Trung bình của n quan sát là:

\[
\boxed{\bar X_n=\frac1n\sum_{i=1}^{n}X_i.}
\]

Trước khi thu dữ liệu, \(\bar X_n\) là một biến ngẫu nhiên. Sau khi quan sát các giá trị \(x_1,\ldots,x_n\), ta tính con số:

\[
\bar x_n=\frac1n\sum_{i=1}^{n}x_i.
\]

Kỳ vọng \(\mu=\mathbb E[X_i]\) là đặc trưng của phân bố mô hình, còn \(\bar x_n\) là kết quả từ dữ liệu hữu hạn. Hai số không bắt buộc bằng nhau.

Nếu mọi \(X_i\) có cùng kỳ vọng hữu hạn \(\mu\), tính tuyến tính cho:

\[
\mathbb E[\bar X_n]=\mu.
\]

Tính chất này chưa đủ để khẳng định \(\bar X_n\) tập trung gần \(\mu\). Nó chỉ nói về trung bình của phân phối trung bình mẫu; cần kiểm soát mức biến động hoặc dùng một định lý hội tụ.

## 2. Các giả định quen thuộc: độc lập và cùng phân phối

Dãy \(X_1,X_2,\ldots\) được gọi là **độc lập, cùng phân phối**, thường viết tắt i.i.d., khi:

- Các biến độc lập đồng thời: các nhóm hữu hạn có phân phối chung tách thành tích theo định nghĩa độc lập.
- Mỗi biến có cùng một phân phối.

Trong mô hình lặp thí nghiệm, điều này biểu diễn việc các lượt được tạo theo cùng cơ chế và không cung cấp thông tin xác suất về nhau.

Luật số lớn có nhiều phiên bản dưới những điều kiện khác nhau. Bài học lấy mô hình i.i.d. làm điểm xuất phát vì nó cho phát biểu rõ ràng và phù hợp với nhiều phép mô phỏng cơ sở.

Độc lập, cùng phân phối là một điều kiện đủ thường dùng, không phải điều kiện cần cho mọi dạng luật số lớn. Các dãy không cùng phân phối hoặc có phụ thuộc cũng có thể có luật số lớn nếu có những giả thiết khác kiểm soát được cấu trúc đó.

## 3. Luật số lớn yếu

Giả sử \(X_1,X_2,\ldots\) i.i.d. và:

\[
\mathbb E[|X_1|]<\infty,
\qquad \mu=\mathbb E[X_1].
\]

Luật số lớn yếu phát biểu:

\[
\boxed{\bar X_n\xrightarrow{P}\mu.}
\]

Nghĩa là với mọi \(\varepsilon>0\):

\[
\boxed{
\lim_{n\to\infty}P(|\bar X_n-\mu|\ge\varepsilon)=0.
}
\]

Ký hiệu \(\xrightarrow{P}\) chỉ **hội tụ theo xác suất**. Khi tăng n, khả năng trung bình mẫu sai lệch ít nhất một mức cố định \(\varepsilon\) tiến về 0.

Một cách đọc theo lượng từ là: với mọi sai số \(\varepsilon>0\) và mọi mức xác suất \(\delta>0\), tồn tại \(n_0\) sao cho với mọi \(n\ge n_0\):

\[
P(|\bar X_n-\mu|\ge\varepsilon)<\delta.
\]

Mức \(n_0\) có thể phụ thuộc \(\varepsilon\), \(\delta\) và phân phối của các quan sát. Phát biểu giới hạn tự nó chưa đưa ra một công thức cụ thể cho \(n_0\).

### 3.1. Luật yếu không bảo đảm gì?

Nó không khẳng định:

- Trung bình mẫu bằng chính xác kỳ vọng sau một số lượt hữu hạn.
- Mỗi lần thêm dữ liệu, sai số đều nhỏ hơn lần trước.
- Có một cỡ mẫu dùng được với cùng độ chính xác cho mọi phân phối.
- Mọi chuỗi kết quả có thể nghĩ ra đều hội tụ về kỳ vọng.

Luật yếu là một phát biểu về xác suất của sai lệch tại cỡ mẫu n khi n tăng.

## 4. Chứng minh bản có phương sai hữu hạn

Nếu bổ sung:

\[
\operatorname{Var}(X_i)=\sigma^2<\infty,
\]

thì có một chứng minh ngắn bằng bất đẳng thức Chebyshev.

Do độc lập, các hiệp phương sai giữa những quan sát khác nhau bằng 0. Vì vậy:

\[
\operatorname{Var}(\bar X_n)
=\frac1{n^2}\sum_{i=1}^{n}\operatorname{Var}(X_i)
=\frac{\sigma^2}{n}.
\]

Áp dụng Chebyshev:

\[
\boxed{
P(|\bar X_n-\mu|\ge\varepsilon)
\le\frac{\sigma^2}{n\varepsilon^2}.
}
\]

Với \(\varepsilon>0\) cố định, vế phải tiến về 0. Do đó \(\bar X_n\) hội tụ theo xác suất về \(\mu\).

Mỗi giả định có vai trò rõ:

- Cùng kỳ vọng giúp xác định trung tâm của trung bình mẫu.
- Không tương quan giữa các lượt giúp phương sai tổng không chứa số hạng chéo.
- Phương sai hữu hạn cho phép áp dụng Chebyshev với một cận hữu hạn.

Chứng minh này dùng điều kiện mạnh hơn phát biểu luật yếu i.i.d. với kỳ vọng tuyệt đối hữu hạn. Nó chứng minh một trường hợp quan trọng, không phải mọi trường hợp của định lý tổng quát.

### 4.1. Một bảo đảm ở cỡ mẫu hữu hạn

Nếu biết \(\sigma^2\), muốn:

\[
P(|\bar X_n-\mu|\ge\varepsilon)\le\delta,
\]

một điều kiện đủ là:

\[
\boxed{n\ge\frac{\sigma^2}{\delta\varepsilon^2}.}
\]

Đây là cỡ mẫu đủ từ Chebyshev, có thể bảo thủ. Không được gọi nó là cỡ mẫu tối thiểu chính xác cho mọi phân phối có phương sai đó.

## 5. Luật số lớn mạnh

Vẫn với dãy i.i.d. và \(\mathbb E[|X_1|]<\infty\), luật số lớn mạnh phát biểu:

\[
\boxed{\bar X_n\xrightarrow{\text{gần như chắc chắn}}\mu.}
\]

Nghĩa là:

\[
\boxed{
P\left(\left\{\omega:
\lim_{n\to\infty}\bar X_n(\omega)=\mu
\right\}\right)=1.
}
\]

Hãy hình dung tạo ra một lịch sử vô hạn của các quan sát. Với xác suất 1, dãy trung bình dọc lịch sử đó hội tụ về \(\mu\).

Trên một lịch sử thuộc tập xác suất 1 này, với mỗi \(\varepsilon>0\), tồn tại một chỉ số hữu hạn sau đó mọi trung bình đều nằm trong khoảng sai số \(\varepsilon\). Chỉ số ấy có thể phụ thuộc chính lịch sử quan sát; không phải một thời điểm cố định áp dụng cho mọi lịch sử.

Luật mạnh kéo theo luật yếu vì hội tụ gần như chắc chắn kéo theo hội tụ theo xác suất. Trong các dãy biến ngẫu nhiên nói chung, chiều ngược lại không tự động đúng. Hai định nghĩa kiểm soát những khía cạnh khác nhau của sự hội tụ.

| Dạng luật | Nội dung chính |
|---|---|
| Yếu | Xác suất sai lệch lớn tại cỡ mẫu n tiến về 0 |
| Mạnh | Với xác suất 1, cả dãy trung bình theo một lịch sử hội tụ |

Từ “mạnh” không có nghĩa trung bình gần kỳ vọng hơn ở mọi cỡ mẫu hữu hạn, cũng không tự cho một tốc độ hội tụ cụ thể.

## 6. Tần suất là trung bình của các chỉ báo

Lặp một phép thử độc lập theo cùng mô hình. Gọi \(I_i\) là chỉ báo thành công ở lần i:

\[
I_i=
\begin{cases}
1,&\text{thành công},\\
0,&\text{thất bại}.
\end{cases}
\]

Nếu xác suất thành công là p:

\[
\mathbb E[I_i]=p,
\qquad\operatorname{Var}(I_i)=p(1-p).
\]

Tần suất thành công sau n lần là:

\[
\widehat p_n=\frac1n\sum_{i=1}^{n}I_i.
\]

Luật số lớn cho:

\[
\boxed{\widehat p_n\longrightarrow p}
\]

theo xác suất và gần như chắc chắn dưới các giả định i.i.d. đã nêu. Đây là cầu nối giữa xác suất mô hình và tần suất thực nghiệm.

### 6.1. Một cận sai số không cần biết p

Vì \(p(1-p)\le1/4\):

\[
P(|\widehat p_n-p|\ge\varepsilon)
\le\frac{p(1-p)}{n\varepsilon^2}
\le\frac1{4n\varepsilon^2}.
\]

Muốn sai lệch ít nhất 0.02 có xác suất không quá 0.05, một cỡ mẫu đủ là:

\[
n\ge\frac1{4\cdot0.05\cdot0.02^2}=12500.
\]

Cận này đúng cho mọi p trong mô hình các phép thử độc lập cùng tham số. Nó không phải một xấp xỉ chuẩn, không phải cỡ mẫu nhỏ nhất và không bảo đảm sai số thực tế luôn dưới 0.02.

### 6.2. Không có cơ chế bù trừ bắt buộc

Nếu đồng xu cân bằng và các lần tung độc lập, đã có nhiều lần ngửa không làm xác suất ngửa ở lần tiếp theo giảm xuống để “bù lại”. Xác suất lần tiếp theo vẫn là \(1/2\).

Tần suất có thể tiến về \(1/2\) vì ảnh hưởng tương đối của một đoạn đầu hữu hạn giảm khi tổng số lần tăng, không phải vì tương lai buộc phải sửa lại quá khứ.

Ví dụ, chênh lệch 10 lần ngửa ở đầu chuỗi đóng góp \(10/n\) vào tần suất khi tính trên n lần. Phần đóng góp đó nhỏ dần mà không đòi hỏi những kết quả tương lai phải ngược chiều với đoạn đầu.

## 7. Sai số tuyệt đối và sai số tương đối của tổng

Đặt:

\[
S_n=\sum_{i=1}^{n}X_i.
\]

Luật số lớn có thể viết:

\[
\frac{S_n-n\mu}{n}\longrightarrow0.
\]

Nó kiểm soát độ lệch so với quy mô n. Không được bỏ mẫu số rồi kết luận:

\[
S_n-n\mu\longrightarrow0.
\]

Trong mô hình độc lập có phương sai \(\sigma^2\), phương sai của tổng là \(n\sigma^2\), còn phương sai của trung bình là \(\sigma^2/n\). Tổng có thể dao động trên thang lớn hơn khi n tăng, trong khi sai lệch sau khi chia n lại nhỏ đi.

Với số lần ngửa của đồng xu, tỉ lệ ngửa có thể rất gần \(1/2\) dù chênh lệch giữa số ngửa và một nửa số lần tung vẫn là một số lớn theo đơn vị đếm.

Phân biệt tổng và trung bình là điều cần thiết khi đọc biểu đồ hoặc đánh giá sai số mô phỏng.

## 8. Cùng phân phối và không chệch chưa đủ nếu thiếu kiểm soát phụ thuộc

Cho Z là một biến Bernoulli cân bằng, rồi đặt:

\[
X_1=X_2=\cdots=Z.
\]

Mỗi \(X_i\) đều có cùng phân phối, cùng kỳ vọng \(1/2\). Với mọi n:

\[
\bar X_n=Z,
\qquad\mathbb E[\bar X_n]=\frac12.
\]

Nhưng:

\[
P\left(\left|\bar X_n-\frac12\right|\ge\frac14\right)=1.
\]

Trung bình không tiến về \(1/2\). Mỗi quan sát chỉ lặp lại cùng một thông tin ngẫu nhiên, nên tăng n không tạo thêm sự ổn định.

Trong một hệ thống, tình huống tương tự có thể xuất hiện khi mọi phép đo dùng chung một trạng thái chưa thay đổi, hoặc khi cùng một kết quả được sao chép nhiều lần rồi coi là dữ liệu mới.

### 8.1. Kiểm tra qua hiệp phương sai

Tổng quát:

\[
\operatorname{Var}(\bar X_n)
=\frac1{n^2}\left(
\sum_i\operatorname{Var}(X_i)
+2\sum_{i<j}\operatorname{Cov}(X_i,X_j)
\right).
\]

Trong ví dụ, mọi hiệp phương sai đều bằng \(1/4\), nên phương sai trung bình luôn bằng \(1/4\), không giảm theo n.

Độc lập là một điều kiện đủ làm các số hạng chéo bằng 0. Nếu có phụ thuộc, vẫn có thể chứng minh luật số lớn bằng những điều kiện khác, nhưng phải phân tích ảnh hưởng của các số hạng này hoặc dùng một định lý thích hợp.

## 9. Phương sai hữu hạn không phải điều kiện bắt buộc của luật i.i.d.

Luật số lớn i.i.d. nêu trên yêu cầu kỳ vọng tuyệt đối hữu hạn, không bắt buộc phương sai hữu hạn.

Ví dụ, cho X có mật độ:

\[
f_X(x)=
\begin{cases}
\frac32x^{-5/2},&x\ge1,\\
0,&x<1.
\end{cases}
\]

Mật độ có tổng tích phân bằng 1. Vì X không âm:

\[
\mathbb E[|X|]=\mathbb E[X]
=\frac32\int_1^\infty x^{-3/2}\,dx=3.
\]

Nhưng:

\[
\mathbb E[X^2]
=\frac32\int_1^\infty x^{-1/2}\,dx=+\infty.
\]

Các quan sát i.i.d. theo phân phối này vẫn có trung bình hội tụ về 3 theo luật số lớn. Tuy nhiên, không thể dùng cận \(\sigma^2/(n\varepsilon^2)\) với một phương sai hữu hạn, vì phương sai không hữu hạn.

Ví dụ minh họa hai vấn đề khác nhau:

- Một định lý có thể bảo đảm sự hội tụ.
- Một công cụ cụ thể để đánh giá sai số hữu hạn có thể không áp dụng được.

Ngược lại, nếu không có kỳ vọng hữu hạn hoặc kỳ vọng không xác định, không được viện dẫn phiên bản luật số lớn này để khẳng định trung bình hội tụ về một số \(\mu\) hữu hạn.

## 10. Một điều kiện đủ khác qua trung bình bình phương

Giả sử \(\bar X_n\) có mômen bậc hai hữu hạn. Đối với một số mục tiêu \(\mu\):

\[
\mathbb E[(\bar X_n-\mu)^2]
=\operatorname{Var}(\bar X_n)
+(\mathbb E[\bar X_n]-\mu)^2.
\]

Nếu:

\[
\operatorname{Var}(\bar X_n)\to0,
\qquad\mathbb E[\bar X_n]\to\mu,
\]

thì trung bình bình phương của sai số tiến về 0. Áp dụng Markov cho bình phương sai số:

\[
P(|\bar X_n-\mu|\ge\varepsilon)
\le\frac{\mathbb E[(\bar X_n-\mu)^2]}{\varepsilon^2}\to0.
\]

Ta thu được hội tụ theo xác suất mà không cần trực tiếp giả sử các biến cùng phân phối.

Chẳng hạn, nếu các \(X_i\) không tương quan từng đôi, có cùng kỳ vọng \(\mu\), và mọi phương sai đều không vượt một hằng K, thì:

\[
\operatorname{Var}(\bar X_n)
\le\frac{nK}{n^2}=\frac Kn\to0.
\]

Đây là một điều kiện đủ cho luật yếu trong một lớp mô hình rộng hơn. Nó cũng cho thấy không nên coi i.i.d. là định nghĩa của luật số lớn: i.i.d. là một bộ giả thiết thuận tiện để bảo đảm định lý.

## 11. Ý nghĩa đối với mô phỏng và phân tích thuật toán

Giữ cố định đầu vào của một thuật toán ngẫu nhiên. Gọi \(C_i\) là chi phí ở lượt chạy thứ i, với các lựa chọn ngẫu nhiên được tạo độc lập theo cùng cơ chế. Nếu \(\mathbb E[|C_i|]<\infty\), trung bình chi phí có thể được dùng để ước lượng kỳ vọng trên đầu vào đó theo luật số lớn.

Nếu thay đổi cả đầu vào giữa các lượt, cần nêu phân bố chọn đầu vào. Trung bình lúc đó có thể đang ước lượng một kỳ vọng khác, lấy trung bình trên cả đầu vào và lựa chọn nội bộ.

Một quy trình mô phỏng cơ sở là:

```text
sum = 0
với i từ 1 đến n:
    tạo một lượt thử theo cùng mô hình
    ghi nhận giá trị X_i
    sum += X_i

trả về sum / n
```

Để dùng luật số lớn i.i.d., dòng “tạo một lượt thử” phải phản ánh đúng cơ chế độc lập cùng phân phối đã giả định. Lặp lại cùng seed và cùng trạng thái ban đầu của một chương trình xác định có thể chỉ tạo lại một kết quả, không tạo các lượt ngẫu nhiên độc lập trong mô hình.

Trong mô phỏng số, còn phải phân biệt giả định xác suất lý tưởng với cách bộ sinh số giả ngẫu nhiên được triển khai. Một biểu đồ trung bình có vẻ ổn định không tự chứng minh mọi điều kiện của định lý đã được thỏa mãn.

### 11.1. Thêm dữ liệu không tự sửa thiên lệch của mô hình

Nếu các quan sát thực sự i.i.d. Bernoulli với tham số q, tần suất hội tụ về q. Nếu mục tiêu cần ước lượng là một p khác q, thu thêm dữ liệu từ cơ chế cũ không làm giới hạn đổi thành p.

Ví dụ, chỉ đo những yêu cầu đã hoàn tất có thể bỏ qua những yêu cầu hết thời gian chờ. Trung bình có thể hội tụ tốt cho nhóm được quan sát nhưng không ước lượng đúng trung bình của toàn bộ yêu cầu.

Luật số lớn giúp kiểm soát dao động khi lấy mẫu theo một mô hình; nó không tự xác nhận rằng mô hình hoặc cách chọn mẫu khớp với câu hỏi cần trả lời.

## 12. Phân biệt luật số lớn với định lý giới hạn trung tâm

| Nội dung | Luật số lớn | Định lý giới hạn trung tâm dạng quen thuộc |
|---|---|---|
| Đại lượng trung tâm | \(\bar X_n\) | \(\sqrt n(\bar X_n-\mu)/\sigma\) |
| Kết luận | Trung bình tiến gần \(\mu\) | Sai số đã chuẩn hóa có phân phối giới hạn chuẩn |
| Vai trò | Tính nhất quán khi tăng số quan sát | Xấp xỉ phân phối sai số theo thang \(1/\sqrt n\) |
| Điều kiện i.i.d. thường dùng | Kỳ vọng tuyệt đối hữu hạn | Phương sai hữu hạn, dương |

Luật số lớn không nói dữ liệu ban đầu có phân phối chuẩn, cũng không tự cung cấp công thức xác suất sai số theo chuẩn. Tốc độ \(1/\sqrt n\) của độ lệch chuẩn trung bình trong mô hình phương sai hữu hạn đến từ phép tính phương sai; những xấp xỉ phân phối cần định lý riêng.

Khi báo cáo một trung bình mô phỏng, nên phân biệt giá trị ước lượng, cơ sở hội tụ và phương pháp đánh giá sai số hữu hạn. Ba phần này hỗ trợ nhau nhưng không đồng nhất.

## 13. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Coi số lần lớn bảo đảm trung bình đúng tuyệt đối | Định lý là phát biểu hội tụ xác suất | Nêu sai số và mức xác suất phù hợp |
| Coi sai số giảm sau mọi quan sát mới | Dãy hội tụ vẫn có thể dao động | Phân biệt hội tụ với tính đơn điệu |
| Coi kết quả tương lai phải bù lại quá khứ | Trái với độc lập trong mô hình | Giữ xác suất có điều kiện đúng của lần tiếp theo |
| Dùng \(\sigma^2/n\) cho các bản sao cùng một biến | Bỏ qua hiệp phương sai | Kiểm tra đơn vị quan sát độc lập |
| Coi phương sai vô hạn làm mọi luật số lớn thất bại | Luật i.i.d. có thể chỉ cần kỳ vọng tuyệt đối hữu hạn | Phân biệt định lý tổng quát với chứng minh Chebyshev |
| Coi hội tụ của tỉ lệ là chênh lệch số đếm tiến về 0 | Bỏ mất phép chia theo n | Viết rõ tổng và trung bình |
| Coi luật mạnh có một cỡ mẫu cố định đúng cho mọi lịch sử | Chỉ số sau cùng có thể phụ thuộc lịch sử | Đọc đúng lượng từ của hội tụ gần như chắc chắn |
| Coi hội tụ tốt là chọn mẫu đúng | Dữ liệu có thể hội tụ về sai đại lượng mục tiêu | Xác định cơ chế chọn mẫu và phạm vi kỳ vọng |
| Dùng luật số lớn để khẳng định xấp xỉ chuẩn | Hai định lý có nội dung khác nhau | Nêu riêng điều kiện của xấp xỉ phân phối |

## 14. Bài tập tự kiểm tra

### Bài 1: Trung bình và phương sai

Các quan sát i.i.d. có kỳ vọng 10 và phương sai 9. Với 100 quan sát, tìm kỳ vọng và phương sai của trung bình.

**Lời giải:**

\[
\mathbb E[\bar X_{100}]=10,
\qquad\operatorname{Var}(\bar X_{100})=\frac9{100}=0.09.
\]

### Bài 2: Cỡ mẫu đủ từ Chebyshev

Với các giả định của Bài 1, cần một cỡ mẫu đủ để xác suất sai lệch ít nhất 0.5 không vượt 0.05.

**Lời giải:**

\[
n\ge\frac9{0.05\cdot0.5^2}=720.
\]

Đây là cỡ mẫu đủ từ cận Chebyshev, không phải cỡ mẫu tối thiểu theo mọi phân phối.

### Bài 3: Tần suất thành công

Các phép thử độc lập cùng có xác suất thành công 0.3. Tần suất thành công hội tụ về đâu? Điều đó có bảo đảm đúng 30 thành công trong 100 lần không?

**Lời giải:** Tần suất hội tụ về 0.3 theo luật số lớn. Không bảo đảm đúng 30 thành công trong 100 lần; đó là một sự kiện cụ thể của số đếm hữu hạn.

### Bài 4: Quan sát phụ thuộc hoàn toàn

Z nhận 0 hoặc 1 đều nhau, và mọi \(X_i=Z\). Trung bình n quan sát có hội tụ về \(\mathbb E[Z]=1/2\) không?

**Lời giải:** Không. Trung bình luôn bằng Z, nên luôn là 0 hoặc 1. Các quan sát không cung cấp thông tin độc lập mới.

### Bài 5: Đọc luật mạnh

Luật số lớn mạnh có nghĩa với mọi lịch sử có thể xảy ra đều tồn tại một n cố định chung để trung bình luôn nằm trong sai số \(\varepsilon\) sau n không?

**Lời giải:** Không. Sự hội tụ đúng trên một tập lịch sử có xác suất 1, và chỉ số đủ lớn có thể phụ thuộc từng lịch sử cũng như \(\varepsilon\). Không có bảo đảm như phát biểu trong câu hỏi.

### Bài 6: Hội tụ về đúng đại lượng nào?

Một mô phỏng chọn đầu vào theo phân bố Q, nhưng người dùng cần trung bình theo phân bố P khác Q. Nếu tăng số lượt độc lập theo Q, luật số lớn có tự làm trung bình hội tụ về kỳ vọng theo P không?

**Lời giải:** Không. Trung bình hội tụ về kỳ vọng của cơ chế lấy mẫu theo Q, dưới điều kiện phù hợp. Muốn ước lượng theo P phải đổi mô hình chọn mẫu hoặc dùng một phương pháp hiệu chỉnh có căn cứ.

## 15. Các điểm cần ghi nhớ

Luật số lớn nối trung bình mẫu với kỳ vọng của mô hình. Dưới giả thiết i.i.d. và kỳ vọng tuyệt đối hữu hạn, trung bình hội tụ theo xác suất và gần như chắc chắn về kỳ vọng. Hai dạng hội tụ có định nghĩa khác nhau và không phải một bảo đảm đúng tuyệt đối ở mọi cỡ mẫu hữu hạn.

Khi có phương sai hữu hạn, Chebyshev cho một chứng minh luật yếu cùng cận sai số \(\sigma^2/(n\varepsilon^2)\). Phương sai hữu hạn thuận tiện cho cận này nhưng không bắt buộc cho mọi phiên bản luật số lớn.

Trong mô phỏng và phân tích thuật toán, phải xác định rõ đơn vị quan sát, nguồn ngẫu nhiên và cơ chế chọn dữ liệu. Tăng số quan sát giúp giảm dao động theo những giả thiết thích hợp; nó không tự loại bỏ phụ thuộc hoặc sửa một mô hình đang ước lượng sai đại lượng mục tiêu.