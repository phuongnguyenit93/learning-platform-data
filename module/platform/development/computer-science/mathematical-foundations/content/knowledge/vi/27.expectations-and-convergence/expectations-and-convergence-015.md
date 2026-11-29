# Ứng dụng kỳ vọng vào số lần thử và thời gian chờ

Một thuật toán có thể thử nhiều ứng viên trước khi tìm được kết quả hợp lệ. Một giao thức có thể truyền lại cho tới khi nhận xác nhận. Một bộ lấy mẫu có thể phải loại nhiều giá trị trước khi tạo được mẫu mong muốn.

Trong những tình huống này, **số lần thử** và **thời gian chờ** là các biến ngẫu nhiên. Kỳ vọng giúp đánh giá chi phí trung bình, so sánh phương án và nhận diện những giai đoạn tốn kém. Tuy nhiên, kỳ vọng không phải thời hạn chắc chắn, và một quá trình kết thúc với xác suất 1 vẫn có thể có thời gian chờ trung bình vô hạn.

Trong chương **Kỳ vọng và hội tụ**, bài học này phát triển các công cụ tính kỳ vọng qua xác suất đuôi, phân tích bước đầu và chia giai đoạn. Các ví dụ làm rõ giả thiết của mô hình thử lặp, tác động của giới hạn retry và sự khác biệt giữa số lượt với chi phí thực tế.

## 1. Định nghĩa chính xác điều đang đếm

Xét một quy trình thử đến khi thành công lần đầu. Có hai quy ước phổ biến:

\[
T=\text{số lần thử đến và gồm lần thành công đầu tiên},
\]

\[
K=\text{số lần thất bại trước thành công đầu tiên}.
\]

Nếu quy trình đạt thành công thì:

\[
\boxed{T=K+1.}
\]

\(T\) bắt đầu từ 1, còn \(K\) bắt đầu từ 0. Một công thức đúng cho quy ước này có thể lệch một đơn vị khi dùng cho quy ước kia.

Đối với thời gian thực, còn phải xác định:

- Một lần thử có mất thời gian cố định hay thay đổi?
- Có khoảng nghỉ giữa các lần thử không?
- Có thời gian khởi tạo hoặc đóng phiên không?
- Có dừng cưỡng bức khi quá số lượt hoặc quá thời gian không?
- Nếu không bao giờ thành công, biến thời gian được định nghĩa thế nào?

Không nên chỉ gọi chung mọi đại lượng là “thời gian chờ” rồi dùng một công thức đếm lượt cho tất cả.

## 2. Công thức tổng xác suất đuôi cho biến nguyên không âm

Với biến \(N\) nhận số nguyên không âm, có thể cho phép \(+\infty\), ta có:

\[
\boxed{\mathbb E[N]=\sum_{k=0}^{\infty}P(N>k)
=\sum_{j=1}^{\infty}P(N\ge j).}
\]

Đẳng thức đúng cả khi hai vế bằng \(+\infty\).

### 2.1. Vì sao công thức đúng?

Với một giá trị cụ thể \(N=m\):

\[
m=\mathbf1_{\{m\ge1\}}+\mathbf1_{\{m\ge2\}}+\cdots.
\]

Chỉ có đúng \(m\) chỉ báo đầu bằng 1. Vì vậy, ở mức biến ngẫu nhiên:

\[
N=\sum_{j=1}^{\infty}\mathbf1_{\{N\ge j\}}.
\]

Lấy kỳ vọng và đổi thứ tự tổng với kỳ vọng là hợp lệ vì mọi hạng không âm. Mỗi kỳ vọng chỉ báo bằng xác suất biến cố tương ứng, cho công thức trên.

### 2.2. Khi nào công thức đặc biệt hữu ích?

Nếu khó đếm xác suất kết thúc đúng ở lượt \(k\), nhưng dễ tính xác suất **vẫn chưa kết thúc sau \(k\) lượt**, tổng xác suất đuôi thường đơn giản hơn công thức trực tiếp:

\[
\mathbb E[N]=\sum_m mP(N=m).
\]

Trong phân tích thuật toán, “còn phải thực hiện lượt tiếp theo” thường chính là một biến cố dễ mô tả.

## 3. Thử độc lập với xác suất thành công cố định

Giả sử mỗi phép thử độc lập với những phép trước và thành công với cùng xác suất:

\[
0<p\le1,
\qquad q=1-p.
\]

Với \(T\) đếm cả lần thành công đầu:

\[
P(T=t)=q^{t-1}p,
\qquad t=1,2,\ldots.
\]

Đây là phân phối hình học theo quy ước tổng số lượt.

Để \(T>k\), cả \(k\) lượt đầu phải thất bại. Do độc lập:

\[
P(T>k)=q^k.
\]

Dùng tổng xác suất đuôi:

\[
\mathbb E[T]=\sum_{k=0}^{\infty}q^k=\frac1{1-q}.
\]

Vì vậy:

\[
\boxed{\mathbb E[T]=\frac1p.}
\]

Với số thất bại \(K=T-1\):

\[
\boxed{\mathbb E[K]=\frac{1-p}{p}.}
\]

### 3.1. Ví dụ truyền lại giả định

Mỗi lần truyền thành công độc lập với xác suất 0,8. Khi thử cho đến lần thành công đầu:

\[
\mathbb E[T]=1{,}25,
\qquad
\mathbb E[K]=0{,}25.
\]

Không có lần chạy nào thực hiện đúng 1,25 lượt. Đây là trung bình theo phân bố qua nhiều lần thực hiện toàn bộ quy trình.

### 3.2. Các trường hợp biên

- Nếu \(p=1\), thành công ngay lần đầu: \(T=1,K=0\).
- Nếu \(p=0\), không có thành công: \(T=+\infty\) trong mô hình chờ không giới hạn.

Công thức \(1/p\) không phải phép chia số thực hợp lệ khi \(p=0\). Cần diễn giải trực tiếp rằng thời gian chờ hữu hạn không tồn tại trong trường hợp đó.

## 4. Một cách khác: phân tích ngay lần thử đầu

Giả sử sau mỗi thất bại, quy trình quay về đúng trạng thái xác suất ban đầu. Gọi \(m=\mathbb E[T]\).

Lần đầu luôn tốn một lượt. Với xác suất \(q\), nó thất bại và cần thêm một bản sao của thời gian chờ ban đầu. Do đó:

\[
m=1+qm.
\]

Giải ra:

\[
m=\frac1p.
\]

Đây là **phân tích bước đầu**: chia theo kết quả của bước đầu tiên rồi mô tả phần còn lại.

### 4.1. Giả thiết ẩn trong phương trình

Phương trình trên cần trạng thái sau thất bại có cùng cơ chế với trạng thái xuất phát. Nó có thể sai nếu:

- Xác suất thành công giảm vì tài nguyên cạn dần.
- Sau thất bại, thuật toán loại bỏ một ứng viên và thay đổi tập lựa chọn.
- Các lần cùng chịu một trạng thái lỗi chưa được làm mới.
- Chính sách chờ hoặc cấu hình thay đổi.

Ngoài ra, thao tác giải phương trình giữa những kỳ vọng hữu hạn cần được biện minh. Trong mô hình hình học với \(p>0\), tổng xác suất đuôi đã chứng minh tính hữu hạn. Không dùng việc viết một phương trình kỳ vọng như một bảo đảm tự động rằng nghiệm hữu hạn thật sự tồn tại.

### 4.2. Mở rộng sang nhiều trạng thái

Nếu có nhiều trạng thái \(s\), ta có thể đặt \(m_s\) là thời gian chờ kỳ vọng từ trạng thái đó. Một quan hệ bước đầu có dạng:

\[
m_s=c_s+\sum_u P(s\to u)m_u,
\]

trong đó \(c_s\) là chi phí bước hiện tại và tổng đi qua các trạng thái tiếp tục. Trạng thái hoàn thành có chi phí tương lai bằng 0.

Phương pháp biến một bài toán thời gian chờ thành một hệ phương trình, nhưng vẫn cần kiểm tra xác suất kết thúc và tính hữu hạn của lời giải.

## 5. Kỳ vọng không phải thời hạn có xác suất cao

Giả sử xác suất thành công mỗi lần là \(p=0{,}1\). Kỳ vọng số lượt là:

\[
\mathbb E[T]=10.
\]

Nhưng:

\[
P(T>10)=0{,}9^{10}\approx0{,}3487.
\]

Khoảng 34,87% khả năng vẫn chưa thành công sau mười lượt trong mô hình này. Mức trung bình không phải một ngưỡng bao phủ gần như mọi lần chạy.

Muốn hoàn thành trong \(N\) lượt với xác suất ít nhất \(1-\alpha\), cần:

\[
q^N\le\alpha.
\]

Với \(0<p<1\), \(0<\alpha<1\):

\[
\boxed{N\ge\frac{\log\alpha}{\log(1-p)}.}
\]

Chọn số nguyên làm tròn lên. Với \(p=0{,}1\), muốn ít nhất 95% khả năng thành công trước hoặc tại lượt giới hạn thì \(N=29\) là đủ.

Nếu chỉ biết kỳ vọng hữu hạn của một biến không âm, Markov có thể cho một cận thô. Nhưng khi biết phân bố hình học, công thức đuôi chính xác \(q^N\) chứa nhiều thông tin hơn.

## 6. Giới hạn số lượt thử làm thay đổi đại lượng quan sát

Nhiều chương trình chỉ thử tối đa \(N\ge1\) lượt. Đặt:

\[
T_N=\min(T,N).
\]

Đây là số lượt **thực sự được thực hiện**, kể cả khi kết thúc do hết ngân sách mà chưa thành công.

### 6.1. Kỳ vọng số lượt thực hiện

Dùng tổng xác suất đuôi hữu hạn:

\[
\begin{aligned}
\mathbb E[T_N]
&=\sum_{k=0}^{N-1}P(T>k)\\
&=\sum_{k=0}^{N-1}q^k\\
&=\frac{1-q^N}{p}.
\end{aligned}
\]

Vậy:

\[
\boxed{\mathbb E[T_N]=\frac{1-(1-p)^N}{p},\qquad p>0.}
\]

Xác suất thành công trong ngân sách là:

\[
\boxed{P(T\le N)=1-(1-p)^N.}
\]

Nếu \(p=0\), chương trình luôn dùng hết \(N\) lượt và vẫn thất bại; khi đó \(\mathbb E[T_N]=N\).

### 6.2. Chỉ giữ những lần thành công là một phân bố khác

Nếu chỉ thống kê các lần hoàn thành trong ngân sách, ta đang tính:

\[
\mathbb E[T\mid T\le N]
=\frac{\sum_{t=1}^{N}tq^{t-1}p}{1-q^N}.
\]

Đây không phải \(\mathbb E[T_N]\). Một công thức tính chi phí trên mọi lần chạy phải tính cả những lần dùng hết ngân sách rồi thất bại.

Ví dụ, \(p=1/2,N=3\):

\[
P(T\le3)=\frac78,
\]

\[
\mathbb E[T_N]=\frac74=1{,}75,
\]

nhưng:

\[
\mathbb E[T\mid T\le3]=\frac{11}{7}\approx1{,}5714.
\]

Bỏ các lần thất bại khỏi báo cáo làm thời gian trung bình được ghi nhận thấp hơn chi phí thực trên toàn bộ những lần khởi chạy.

## 7. Từ số lượt sang chi phí thực hiện

### 7.1. Mỗi lượt có chi phí cố định

Nếu chi phí khởi tạo là \(b\) và mỗi lượt tốn đúng \(c\), thì:

\[
C=b+cT.
\]

Với mô hình hình học:

\[
\boxed{\mathbb E[C]=b+\frac cp.}
\]

Nếu chỉ thử tối đa \(N\) lượt:

\[
\mathbb E[C_N]=b+c\frac{1-q^N}{p}.
\]

Cần nêu đơn vị rõ ràng: lượt, phép so sánh hoặc mili giây. Một mô hình đếm lượt không tự mô tả thời gian vật lý nếu chi phí mỗi lượt không ổn định.

### 7.2. Thành công và thất bại có chi phí khác nhau

Giả sử lượt thành công tốn \(c_s\), mỗi lượt thất bại tốn \(c_f\), và quy trình không giới hạn, với \(p>0\). Khi dừng có đúng một thành công và \(K\) thất bại:

\[
C=b+c_s+c_fK.
\]

Do đó:

\[
\boxed{\mathbb E[C]=b+c_s+c_f\frac{1-p}{p}.}
\]

Không lấy chi phí của lượt thành công nhân thẳng với \(\mathbb E[T]\) nếu các lượt thất bại có giá khác.

### 7.3. Chi phí thay đổi theo số thứ tự lượt

Nếu lượt thứ \(i\) có chi phí không âm cố định \(c_i\), tổng chi phí là:

\[
C=\sum_{i=1}^{\infty}c_i\mathbf1_{\{T\ge i\}}.
\]

Lấy kỳ vọng:

\[
\boxed{\mathbb E[C]=\sum_{i=1}^{\infty}c_iP(T\ge i).}
\]

Với chờ hình học, \(P(T\ge i)=q^{i-1}\), nên:

\[
\mathbb E[C]=\sum_{i=1}^{\infty}c_iq^{i-1}.
\]

Ví dụ, chi phí lượt thứ \(i\) là \(c_i=cr^{i-1}\), với \(c>0,r>0\):

\[
\mathbb E[C]=c\sum_{i=1}^{\infty}(rq)^{i-1}.
\]

Vì vậy:

\[
\boxed{
\mathbb E[C]=\frac{c}{1-rq}\quad\text{nếu }rq<1,
}
\]

còn nếu \(rq\ge1\), kỳ vọng chi phí vô hạn.

Đặc biệt, với \(p=1/2\) và chi phí tăng gấp đôi mỗi lượt, \(\mathbb E[T]=2\) vẫn hữu hạn nhưng \(\mathbb E[C]=+\infty\). Chờ ít lượt trung bình không tự bảo đảm chi phí trung bình nhỏ nếu những lượt muộn đắt quá nhanh.

Nếu chi phí từng lượt cũng ngẫu nhiên và liên hệ với việc có tiếp tục hay không, cần tính kỳ vọng của tích tương ứng. Không tách thành tích các kỳ vọng khi chưa có điều kiện phù hợp.

## 8. Chờ đủ nhiều thành công

Với các phép thử Bernoulli độc lập cùng \(p>0\), cần thu được \(r\) thành công. Gọi \(W_i\) là số lượt từ sau thành công thứ \(i-1\) đến và gồm thành công thứ \(i\).

Tổng lượt là:

\[
T_r=W_1+\cdots+W_r.
\]

Mỗi khoảng chờ có kỳ vọng \(1/p\). Tính tuyến tính cho:

\[
\boxed{\mathbb E[T_r]=\frac rp.}
\]

Số thất bại trước lúc dừng là \(K_r=T_r-r\), nên:

\[
\boxed{\mathbb E[K_r]=\frac{r(1-p)}p.}
\]

Đây là hai quy ước của phân phối nhị thức âm. Với \(r=1\), chúng trở về trường hợp hình học.

Tính tuyến tính của kỳ vọng tổng không cần các khoảng chờ độc lập. Trong mô hình này, độc lập của các phép thử được dùng để xác định mỗi khoảng có cơ chế hình học cùng \(p\); không nên lẫn hai vai trò đó.

Nếu xác suất thành công thay đổi theo số kết quả đã có, có thể vẫn chia thành các giai đoạn nhưng kỳ vọng từng giai đoạn sẽ khác nhau.

## 9. Bài toán thu thập đủ các loại

Có \(m\ge1\) loại mẫu. Mỗi lần sinh một loại độc lập và đều trong \(m\) loại. Ta muốn biết số lượt kỳ vọng đến khi đã thấy đủ mọi loại.

Một cách sai là lấy kỳ vọng chờ một loại cố định, bằng \(m\), rồi kết luận toàn bộ cũng chỉ cần \(m\) lượt. Các lượt có thể bị trùng, và những loại cuối khó được bổ sung hơn.

### 9.1. Chia theo số loại đã thu được

Sau khi đã thấy \(i\) loại khác nhau, còn \(m-i\) loại mới. Xác suất lượt tiếp theo bổ sung một loại là:

\[
p_i=\frac{m-i}{m}.
\]

Trong khi chưa có loại mới, tập những loại đã thấy không đổi. Các lượt mới độc lập, nên thời gian chờ để chuyển từ \(i\) sang \(i+1\) loại có kỳ vọng:

\[
\mathbb E[W_i]=\frac1{p_i}=\frac{m}{m-i}.
\]

Tổng số lượt \(T_{\text{đủ}}\) thỏa:

\[
\begin{aligned}
\mathbb E[T_{\text{đủ}}]
&=\sum_{i=0}^{m-1}\frac{m}{m-i}\\
&=m\sum_{j=1}^{m}\frac1j.
\end{aligned}
\]

Đặt số điều hòa \(H_m=\sum_{j=1}^{m}1/j\):

\[
\boxed{\mathbb E[T_{\text{đủ}}]=mH_m.}
\]

Ví dụ, với ba loại, kỳ vọng là:

\[
1+\frac32+3=\frac{11}{2}=5{,}5.
\]

### 9.2. Vì sao tăng trưởng có thang \(m\log m\)?

Các cận quen thuộc của tổng điều hòa cho:

\[
\log m\le H_m\le1+\log m.
\]

Do đó kỳ vọng có độ lớn \(\Theta(m\log m)\), khi \(m\) tăng.

Giai đoạn đầu thu được loại mới nhanh. Khi chỉ còn thiếu một loại, xác suất tìm đúng loại đó là \(1/m\), nên riêng giai đoạn cuối đã cần trung bình \(m\) lượt.

Mô hình có ích khi đánh giá thời gian phủ các nhóm kiểm thử hoặc nhận đủ các nhãn được lấy mẫu đều. Nếu các loại không đồng khả năng, công thức \(mH_m\) không còn áp dụng trực tiếp; một loại rất hiếm có thể chi phối thời gian chờ.

## 10. Lấy mẫu bằng cách thử rồi loại bỏ

Giả sử mỗi ứng viên được sinh độc lập, và có xác suất \(p>0\) thỏa điều kiện chấp nhận. Thử cho đến ứng viên được chấp nhận đầu tiên cho:

\[
\mathbb E[T]=\frac1p.
\]

Ví dụ, chọn đều một số từ 0 đến 9, chỉ nhận các số từ 0 đến 7. Xác suất chấp nhận là \(8/10\), nên số lượt sinh trung bình là:

\[
\frac{10}{8}=1{,}25.
\]

Nếu sau đó lấy phần dư khi chia số được nhận cho 4, mỗi phần dư có đúng hai tiền ảnh trong tập 0 đến 7. Đầu ra đều trên bốn chỉ số.

Ví dụ tách hai yêu cầu:

- **Tính đúng của phân bố đầu ra:** cần chứng minh luật của mẫu khi đã chấp nhận.
- **Hiệu quả của cơ chế:** xác suất chấp nhận cho kỳ vọng số lượt thử.

Xác suất chấp nhận cao chưa chứng minh phân bố đầu ra đúng. Ngược lại, một cơ chế sinh đúng nhưng chấp nhận rất hiếm có thể tốn nhiều thời gian.

Nếu cần \(r\) mẫu chấp nhận và mỗi lần thử vẫn độc lập cùng xác suất, số lượt kỳ vọng là \(r/p\).

## 11. Thời gian chờ liên tục và tốc độ sự kiện

Với biến thời gian không âm \(T\), công thức đuôi liên tục tương ứng là:

\[
\boxed{\mathbb E[T]=\int_0^{\infty}P(T>t)\,dt.}
\]

Nó xuất phát từ:

\[
T=\int_0^{\infty}\mathbf1_{\{T>t\}}\,dt,
\]

rồi đổi thứ tự tích phân với kỳ vọng cho hàm không âm.

Nếu sự kiện đến theo quá trình Poisson thuần nhất với tốc độ \(\lambda>0\), thời gian đến sự kiện đầu có đuôi:

\[
P(T>t)=e^{-\lambda t},\qquad t\ge0.
\]

Vì thế:

\[
\boxed{\mathbb E[T]=\int_0^{\infty}e^{-\lambda t}\,dt=\frac1\lambda.}
\]

Nếu tốc độ là 4 sự kiện mỗi phút, thời gian chờ trung bình là \(1/4\) phút, tức 15 giây.

Cần giữ đơn vị: \(p\) là xác suất mỗi lượt, còn \(\lambda\) là tốc độ trên một đơn vị thời gian. Hai công thức \(1/p\) và \(1/\lambda\) có hình thức giống nhau nhưng kết quả có đơn vị khác nhau.

Thời gian đến sự kiện tiếp theo cũng không tự bằng thời gian phục vụ hoặc thời gian xếp hàng của một tác vụ. Những đại lượng đó cần mô hình riêng.

## 12. Xác suất thành công thay đổi theo từng lượt

Nếu các phép thử độc lập nhưng lượt thứ \(i\) có xác suất thành công \(p_i\), đặt \(q_i=1-p_i\). Khi đó:

\[
P(T>k)=\prod_{i=1}^{k}q_i.
\]

Tích rỗng tại \(k=0\) bằng 1. Công thức kỳ vọng là:

\[
\boxed{
\mathbb E[T]=\sum_{k=0}^{\infty}\prod_{i=1}^{k}(1-p_i).
}
\]

Nói chung không có một \(p\) trung bình nào cho phép thay công thức này bằng \(1/p\) một cách chính xác.

### 12.1. Kết thúc với xác suất 1 nhưng kỳ vọng vô hạn

Xét:

\[
p_i=\frac1{i+1},\qquad i=1,2,\ldots,
\]

và các phép thử độc lập. Khi đó:

\[
P(T>k)=\prod_{i=1}^{k}\frac{i}{i+1}=\frac1{k+1}.
\]

Vì \(P(T>k)\to0\), quy trình kết thúc với xác suất 1. Nhưng:

\[
\mathbb E[T]=\sum_{k=0}^{\infty}\frac1{k+1}=+\infty.
\]

Đuôi giảm về 0 chưa đủ nhanh để tổng xác suất đuôi hữu hạn. Đây là khác biệt quan trọng giữa “gần như chắc chắn kết thúc” và “có thời gian trung bình hữu hạn”.

### 12.2. Một cận thành công có điều kiện có thể đủ

Không phải lúc nào cũng cần độc lập hoàn toàn để có cận kỳ vọng. Giả sử tại mỗi lịch sử mà quy trình còn tiếp tục, xác suất thành công của lượt tiếp theo ít nhất là \(p_0>0\).

Khi đó xác suất thất bại tiếp theo có điều kiện không quá \(1-p_0\), nên bằng quy tắc nhân tuần tự:

\[
P(T>k)\le(1-p_0)^k.
\]

Do đó:

\[
\boxed{\mathbb E[T]\le\frac1{p_0}.}
\]

Đây là một điều kiện đủ thay thế để có **cận trên**. Nó không khẳng định \(T\) có phân phối hình học chính xác. Điều kiện phải đúng trong mọi trạng thái còn tiếp tục cần xét, không chỉ đúng trung bình ở trạng thái ban đầu.

## 13. Quy trình phân tích một bài toán thời gian chờ

Có thể làm theo các bước:

1. Định nghĩa số lượt hoặc thời gian, nêu rõ có tính lượt thành công cuối không.
2. Ghi quy tắc dừng và mọi giới hạn ngân sách.
3. Xác định cơ chế xác suất sau một thất bại: giữ nguyên, thay đổi hay chuyển trạng thái.
4. Tìm xác suất chưa hoàn thành sau \(k\) lượt hoặc thời gian \(t\).
5. Dùng tổng hoặc tích phân xác suất đuôi, hay chia quá trình thành các giai đoạn có kỳ vọng dễ tính.
6. Chuyển từ lượt sang chi phí bằng mô hình chi phí thực sự, không bằng một hệ số tùy ý.
7. Nếu cần thời hạn có xác suất cao, tính đuôi riêng thay vì dùng kỳ vọng như thời hạn.

Các phép kiểm tra hữu ích:

- Xác suất thành công bằng 1 phải cho kết thúc sớm nhất có thể.
- Nếu thành công không thể xảy ra và không có giới hạn, thời gian chờ không hữu hạn.
- Một biến số lượt thực hiện có giới hạn \(N\) phải có kỳ vọng không vượt \(N\).
- Thay đổi quy ước từ tổng lượt sang thất bại phải dịch đúng số lần thành công đã cố định.
- Một kết luận hữu hạn phải đi kèm tổng hoặc điều kiện hội tụ phù hợp.

## 14. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Có xác suất thành công \(p\) là luôn có kỳ vọng \(1/p\) | Cần cơ chế hình học hoặc một điều kiện đủ được chứng minh. |
| Quên tính lượt thành công cuối | Tổng lượt và số thất bại khác nhau một đơn vị cho thành công đầu. |
| Kỳ vọng là thời hạn gần như chắc chắn | Cần xác suất đuôi hoặc phân vị để đánh giá thời hạn. |
| Quá trình kết thúc với xác suất 1 thì kỳ vọng hữu hạn | Đuôi có thể giảm chậm đến mức tổng kỳ vọng phân kỳ. |
| Lấy số lượt trung bình nhân một chi phí không đúng cho mọi lượt | Cần mô hình chi phí từng lượt, từng kết quả hoặc từng trạng thái. |
| Chỉ báo cáo thời gian những lần thành công | Đó là một kỳ vọng có điều kiện, có thể bỏ chi phí các lần thất bại. |
| Cộng kỳ vọng chỉ khi các giai đoạn độc lập | Tính tuyến tính không cần độc lập; giả thiết có thể cần để tính từng giai đoạn. |
| Chờ đủ mọi loại bằng thời gian chờ một loại bất kỳ | Những loại cuối có thể cần nhiều lượt trùng trước khi xuất hiện. |
| Dùng \(p\) như tốc độ theo giây | Xác suất theo lượt và tốc độ theo thời gian có đơn vị khác nhau. |

## 15. Bài tập tự kiểm tra

### Bài 1: Hai quy ước đếm

Mỗi lượt thành công độc lập với xác suất 0,25. Tính số lượt và số thất bại kỳ vọng đến thành công đầu.

**Gợi ý đối chiếu:** Tổng lượt kỳ vọng bằng 4, số thất bại kỳ vọng bằng 3.

### Bài 2: Không quá bốn lượt

Với mô hình ở Bài 1, chỉ thử tối đa bốn lượt. Viết xác suất thành công và kỳ vọng số lượt thực hiện.

**Gợi ý đối chiếu:** Xác suất thành công \(1-0{,}75^4\); kỳ vọng số lượt là \((1-0{,}75^4)/0{,}25\).

### Bài 3: Chờ đủ thành công

Cần năm mẫu hợp lệ, mỗi ứng viên được chấp nhận độc lập với xác suất 0,2. Tính số ứng viên kỳ vọng cần sinh.

**Gợi ý đối chiếu:** \(5/0{,}2=25\) ứng viên. Đây là trung bình, không phải một giới hạn chắc chắn.

### Bài 4: Thu thập đủ loại

Có hai loại đồng khả năng, mỗi lượt sinh độc lập một loại. Tính số lượt kỳ vọng để thấy đủ cả hai.

**Gợi ý đối chiếu:** Lượt đầu luôn cho một loại. Chờ loại còn lại có xác suất thành công \(1/2\) mỗi lượt, cần thêm trung bình 2 lượt. Tổng bằng 3, cũng là \(2H_2\).

### Bài 5: Chi phí tăng

Mỗi lượt thành công độc lập với xác suất 0,6. Chi phí lượt thứ \(i\) bằng \(2^{i-1}\). Kỳ vọng chi phí hữu hạn không, và bằng bao nhiêu?

**Gợi ý đối chiếu:** \(q=0{,}4\), nên \(2q=0{,}8<1\). Kỳ vọng chi phí \(1/(1-0{,}8)=5\).

### Bài 6: Chờ theo thời gian

Sự kiện đến theo quá trình Poisson thuần nhất với tốc độ 6 mỗi giờ. Thời gian đến sự kiện đầu có kỳ vọng bao nhiêu phút?

**Gợi ý đối chiếu:** Trung bình \(1/6\) giờ, bằng 10 phút.

### Bài 7: Cận theo mọi lịch sử

Một thuật toán có xác suất thành công của lượt tiếp theo ít nhất 0,1 trong mọi trạng thái còn tiếp tục. Không biết các lượt độc lập hay không. Có thể suy ra cận trên nào cho số lượt kỳ vọng?

**Gợi ý đối chiếu:** Từ cận đuôi \(P(T>k)\le0{,}9^k\), suy ra \(\mathbb E[T]\le10\). Đây là cận, không phải khẳng định phân phối hình học chính xác.

## 16. Những điều cần nắm vững

Kỳ vọng số lượt hoặc thời gian chờ có thể được tính bằng cách cộng hoặc tích phân xác suất chưa hoàn thành. Với các phép thử độc lập cùng xác suất thành công \(p>0\), số lượt đến thành công đầu có kỳ vọng \(1/p\); số thất bại có kỳ vọng \((1-p)/p\).

Quy tắc dừng, giới hạn retry và mô hình chi phí quyết định đại lượng thực sự cần phân tích. Chia giai đoạn cùng tính tuyến tính của kỳ vọng giúp giải các bài như chờ nhiều thành công hoặc thu thập đủ loại mà không cần tính toàn bộ phân bố của tổng.

Một quá trình có thể kết thúc gần như chắc chắn nhưng vẫn có kỳ vọng vô hạn. Một số lượt trung bình hữu hạn cũng không tự cho thời hạn xác suất cao hoặc chi phí trung bình hữu hạn khi chi phí tăng nhanh. Giữ những phân biệt này giúp đưa kết quả kỳ vọng vào phân tích thuật toán và hệ thống một cách chính xác.