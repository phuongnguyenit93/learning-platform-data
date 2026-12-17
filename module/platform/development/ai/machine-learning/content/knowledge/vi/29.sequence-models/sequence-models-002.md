# Markov chain và giả định về trạng thái trước đó

## 1. Mô hình hóa chuỗi bằng trạng thái hiện tại

Nhiều bài toán học máy có dữ liệu được ghi nhận theo thứ tự thời gian hoặc thứ tự sự kiện. Ví dụ:

- Trạng thái thời tiết thay đổi theo ngày.
- Người dùng chuyển qua các trang trong một phiên truy cập.
- Máy công nghiệp chuyển giữa các chế độ hoạt động.
- Đơn hàng đi qua các trạng thái chờ xác nhận, đóng gói, vận chuyển và giao thành công.
- Một hệ thống nhận các ký hiệu hoặc sự kiện liên tiếp.

Trong những bài toán này, thứ tự xuất hiện của dữ liệu mang thông tin. Nếu xáo trộn các quan sát, ta có thể làm mất quan hệ giữa trạng thái trước và trạng thái sau.

**Markov chain** là một mô hình xác suất mô tả quá trình chuyển giữa các trạng thái. Ý tưởng cốt lõi của chuỗi Markov bậc một là: khi đã biết trạng thái hiện tại, trạng thái kế tiếp không cần phụ thuộc trực tiếp vào toàn bộ lịch sử trước đó.

Giả định này được gọi là **Markov property** hay tính chất Markov. Nó giúp biểu diễn một chuỗi dài bằng phân phối trạng thái ban đầu và ma trận xác suất chuyển trạng thái.

Tuy nhiên, giả định Markov không có nghĩa dữ liệu không có lịch sử. Nó nói rằng trạng thái hiện tại phải chứa đủ thông tin cần thiết từ lịch sử để mô tả xác suất chuyển tiếp. Nếu trạng thái được định nghĩa quá đơn giản, giả định bậc một có thể không phù hợp.

Trong mô-đun **AI_MACHINE_LEARNING**, mô hình chuỗi giúp chuyển dữ liệu tuần tự thành bài toán xác suất có thể ước lượng, dự báo và đánh giá. Việc xây dựng trạng thái, xác định khoảng thời gian, ước lượng xác suất chuyển và kiểm tra giả định là những bước quan trọng trước khi sử dụng mô hình.

Sau bài học, bạn có thể:

- Giải thích Markov property và giả định chỉ phụ thuộc trạng thái trước đó.
- Biểu diễn một chuỗi Markov hữu hạn bằng vector phân phối ban đầu và ma trận chuyển trạng thái.
- Ước lượng xác suất chuyển từ dữ liệu quan sát.
- Dự báo phân phối trạng thái sau một hoặc nhiều bước.
- Phân biệt tính chất Markov với giả định chuyển trạng thái đồng nhất theo thời gian.
- Hiểu trạng thái hấp thụ, phân phối dừng và điều kiện hội tụ.
- Nhận diện khi nào cần mô hình bậc cao, Hidden Markov Model hoặc mô hình thời lượng.
- Đánh giá mô hình bằng dữ liệu theo đúng thứ tự thời gian.

## 2. Chuỗi trạng thái và tính chất Markov

### 2.1. Chuỗi trạng thái

Gọi:

\[
X_0,X_1,X_2,\ldots,X_t,\ldots
\]

là các biến ngẫu nhiên biểu diễn trạng thái của hệ thống tại từng thời điểm rời rạc.

Ví dụ, nếu theo dõi thời tiết mỗi ngày, tập trạng thái có thể là:

\[
\mathcal{S}=\{\text{Nắng},\text{Nhiều mây},\text{Mưa}\}.
\]

Một chuỗi quan sát cụ thể có thể là:

\[
\text{Nắng}\rightarrow
\text{Nắng}\rightarrow
\text{Nhiều mây}\rightarrow
\text{Mưa}\rightarrow
\text{Nhiều mây}.
\]

Mỗi phần tử là trạng thái tại một thời điểm. Mô hình không chỉ quan tâm từng trạng thái xuất hiện bao nhiêu lần, mà còn quan tâm một trạng thái thường chuyển sang trạng thái nào.

### 2.2. Markov property bậc một

Một chuỗi có tính chất Markov bậc một nếu:

\[
\boxed{
P(X_{t+1}=j\mid X_t=i,X_{t-1},\ldots,X_0)
=
P(X_{t+1}=j\mid X_t=i)
}
\]

Với mọi trạng thái \(j\), xác suất trạng thái kế tiếp chỉ cần biết trạng thái hiện tại \(X_t\), không cần điều kiện thêm trên các trạng thái xa hơn trong lịch sử.

Có thể viết gọn:

\[
P(X_{t+1}\mid X_t,X_{t-1},\ldots,X_0)
=
P(X_{t+1}\mid X_t).
\]

Đây là một phát biểu về phân phối có điều kiện, không phải khẳng định rằng trạng thái kế tiếp luôn được xác định duy nhất bởi trạng thái hiện tại.

Ví dụ, nếu hôm nay trời Nắng, ngày mai có thể Nắng, Nhiều mây hoặc Mưa với các xác suất khác nhau. Markov chain mô tả các xác suất đó.

### 2.3. "Chỉ phụ thuộc trạng thái trước đó" có nghĩa gì?

Trong chuỗi bậc một, trạng thái hiện tại được xem là bản tóm tắt đủ của lịch sử cho việc dự báo bước tiếp theo.

Ví dụ, nếu trạng thái hiện tại là Mưa, mô hình dùng phân phối:

\[
P(X_{t+1}\mid X_t=\text{Mưa}).
\]

Mô hình không cần biết hai ngày trước trời Nắng hay Mưa, miễn là thông tin cần thiết từ quá khứ đã được phản ánh trong trạng thái hiện tại.

Điều này không có nghĩa mọi quá trình thực tế đều có tính chất Markov bậc một. Nếu xác suất ngày mai Mưa phụ thuộc mạnh vào việc hai ngày liên tiếp trước đó đều Mưa, chỉ biết trạng thái hôm nay có thể chưa đủ.

### 2.4. Markov property không đồng nghĩa các trạng thái độc lập

Các trạng thái liên tiếp thường phụ thuộc nhau:

\[
P(X_{t+1}\mid X_t)\neq P(X_{t+1}).
\]

Markov property chỉ nói rằng sau khi biết trạng thái hiện tại, việc biết thêm lịch sử xa hơn không cung cấp thêm thông tin cho phân phối trạng thái kế tiếp theo mô hình.

Vì vậy, Markov chain vẫn là mô hình chuỗi có phụ thuộc thời gian. Nó không phải mô hình giả định các quan sát độc lập và đồng phân phối.

## 3. Ma trận xác suất chuyển trạng thái

### 3.1. Xác suất chuyển một bước

Với tập trạng thái hữu hạn:

\[
\mathcal{S}=\{s_1,s_2,\ldots,s_K\},
\]

định nghĩa xác suất chuyển từ trạng thái \(s_i\) sang \(s_j\):

\[
p_{ij}=P(X_{t+1}=s_j\mid X_t=s_i).
\]

Tập các xác suất này được lưu trong ma trận chuyển trạng thái:

\[
\boxed{
P=
\begin{bmatrix}
p_{11}&p_{12}&\cdots&p_{1K}\\
p_{21}&p_{22}&\cdots&p_{2K}\\
\vdots&\vdots&\ddots&\vdots\\
p_{K1}&p_{K2}&\cdots&p_{KK}
\end{bmatrix}
}
\]

Trong bài học này, mỗi hàng biểu diễn trạng thái hiện tại và mỗi cột biểu diễn trạng thái kế tiếp. Vì vậy, tổng xác suất trên mỗi hàng bằng 1:

\[
\sum_{j=1}^{K}p_{ij}=1,\qquad p_{ij}\geq 0.
\]

Một số tài liệu dùng quy ước vector cột và ma trận chuyển có tổng cột bằng 1. Cần xác định quy ước trước khi nhân ma trận. Các ví dụ trong bài này dùng vector phân phối hàng và ma trận có tổng hàng bằng 1.

### 3.2. Ví dụ thời tiết

Giả sử có ba trạng thái:

- N: Nắng.
- C: Nhiều mây.
- R: Mưa.

Ma trận chuyển được ước lượng như sau:

\[
P=
\begin{bmatrix}
0.7&0.2&0.1\\
0.3&0.4&0.3\\
0.2&0.3&0.5
\end{bmatrix}.
\]

Diễn giải hàng đầu tiên:

- Nếu hôm nay Nắng, xác suất ngày mai Nắng là 0,7.
- Nếu hôm nay Nắng, xác suất ngày mai Nhiều mây là 0,2.
- Nếu hôm nay Nắng, xác suất ngày mai Mưa là 0,1.

Mỗi hàng có tổng bằng 1. Ví dụ:

\[
0.7+0.2+0.1=1.
\]

Ma trận không nhất thiết đối xứng. Xác suất chuyển từ Nắng sang Mưa có thể khác xác suất chuyển từ Mưa sang Nắng.

### 3.3. Xác suất ở đường chéo

Các phần tử:

\[
p_{ii}=P(X_{t+1}=s_i\mid X_t=s_i)
\]

là xác suất hệ thống giữ nguyên trạng thái qua một bước.

Trong ví dụ, xác suất Nắng tiếp tục Nắng là 0,7; xác suất Mưa tiếp tục Mưa là 0,5.

Đường chéo lớn thường biểu thị trạng thái có xu hướng kéo dài qua các bước quan sát. Tuy nhiên, nếu khoảng cách thời gian giữa hai lần đo thay đổi, xác suất giữ nguyên trạng thái cũng có thể thay đổi theo khoảng thời gian đó.

## 4. Phân phối trạng thái ban đầu và dự báo

### 4.1. Vector phân phối ban đầu

Ma trận chuyển trạng thái chưa mô tả hệ thống bắt đầu ở đâu. Ta cần phân phối trạng thái ban đầu:

\[
\pi_0=
\begin{bmatrix}
P(X_0=s_1)&
P(X_0=s_2)&
\cdots&
P(X_0=s_K)
\end{bmatrix}.
\]

Các phần tử không âm và có tổng bằng 1.

Ví dụ:

\[
\pi_0=
\begin{bmatrix}
0.5&0.3&0.2
\end{bmatrix}
\]

có nghĩa xác suất ban đầu hệ thống ở trạng thái Nắng là 0,5, Nhiều mây là 0,3 và Mưa là 0,2.

### 4.2. Dự báo một bước

Với quy ước vector hàng, phân phối sau một bước là:

\[
\boxed{\pi_1=\pi_0P}
\]

Dùng ví dụ:

\[
\pi_0=
\begin{bmatrix}
0.5&0.3&0.2
\end{bmatrix}
\]

và ma trận \(P\) ở trên:

\[
\pi_1=
\begin{bmatrix}
0.48&0.28&0.24
\end{bmatrix}.
\]

Ví dụ, xác suất ngày kế tiếp Nắng:

\[
P(X_1=\text{Nắng})
=0.5(0.7)+0.3(0.3)+0.2(0.2)
=0.48.
\]

Phân phối mới vẫn có tổng bằng 1.

### 4.3. Dự báo nhiều bước

Với chuỗi Markov đồng nhất theo thời gian:

\[
\boxed{\pi_n=\pi_0P^n}
\]

Trong đó \(P^n\) là ma trận chuyển sau \(n\) bước.

Ví dụ:

\[
\pi_2=\pi_1P
=
\begin{bmatrix}
0.468&0.280&0.252
\end{bmatrix}.
\]

Điều này cho biết phân phối xác suất của trạng thái sau hai ngày, dựa trên phân phối ban đầu và ma trận chuyển giả định không đổi.

Cần phân biệt:

- \(P\): xác suất chuyển đúng một bước.
- \(P^2\): xác suất chuyển sau hai bước.
- \(P^n\): xác suất chuyển sau \(n\) bước.

### 4.4. Phương trình Chapman-Kolmogorov

Xác suất chuyển nhiều bước có thể được tính bằng cách cộng qua các trạng thái trung gian:

\[
p_{ij}^{(m+n)}
=
\sum_{k=1}^{K}
p_{ik}^{(m)}p_{kj}^{(n)}.
\]

Đây là phương trình Chapman-Kolmogorov. Với ma trận đồng nhất theo thời gian, nó tương ứng với phép nhân ma trận:

\[
P^{(m+n)}=P^{(m)}P^{(n)}.
\]

Trực giác: để chuyển từ trạng thái \(i\) sang \(j\) sau \(m+n\) bước, hệ thống có thể đi qua bất kỳ trạng thái trung gian \(k\) sau \(m\) bước rồi tiếp tục từ \(k\) đến \(j\) trong \(n\) bước.

## 5. Ước lượng ma trận chuyển từ dữ liệu

### 5.1. Đếm số lần chuyển

Giả sử quan sát một chuỗi trạng thái:

\[
X_0,X_1,\ldots,X_T.
\]

Định nghĩa số lần chuyển từ \(i\) sang \(j\):

\[
N_{ij}
=
\sum_{t=0}^{T-1}
\mathbb{1}(X_t=i,X_{t+1}=j),
\]

trong đó \(\mathbb{1}\) bằng 1 nếu điều kiện đúng và bằng 0 nếu sai.

Tổng số lần rời trạng thái \(i\) là:

\[
N_i=\sum_{j=1}^{K}N_{ij}.
\]

### 5.2. Ước lượng hợp lý cực đại

Ước lượng maximum likelihood cho xác suất chuyển là:

\[
\boxed{
\hat p_{ij}=\frac{N_{ij}}{N_i}
}
\]

nếu \(N_i>0\).

Ví dụ, từ trạng thái Nắng quan sát được:

- Nắng → Nắng: 70 lần.
- Nắng → Nhiều mây: 20 lần.
- Nắng → Mưa: 10 lần.

Tổng số lần rời trạng thái Nắng là 100, do đó:

\[
\hat P(\text{Nắng}\rightarrow\text{Nắng})=0.7,
\]

\[
\hat P(\text{Nắng}\rightarrow\text{Nhiều mây})=0.2,
\]

\[
\hat P(\text{Nắng}\rightarrow\text{Mưa})=0.1.
\]

Đây là cách ước lượng trực tiếp từ tần suất chuyển quan sát được.

### 5.3. Trạng thái chưa có lần chuyển quan sát

Nếu trong dữ liệu huấn luyện không có lần nào rời trạng thái \(i\), ta có:

\[
N_i=0.
\]

Khi đó không thể chia \(N_{ij}/N_i\). Cần một chính sách rõ ràng:

- Thu thập thêm dữ liệu cho trạng thái đó.
- Dùng prior hoặc smoothing.
- Gộp trạng thái nếu có cơ sở nghiệp vụ.
- Đánh dấu hàng chuyển chưa được ước lượng và không dự báo từ hàng đó.

Không nên âm thầm thay hàng toàn số 0 bằng một phân phối tùy tiện mà không ghi nhận giả định.

### 5.4. Làm trơn Laplace/Dirichlet

Với dữ liệu ít, một số chuyển tiếp có thể chưa xuất hiện dù thực tế vẫn có thể xảy ra. Làm trơn cộng \(\alpha\) giúp tránh xác suất bằng 0:

\[
\boxed{
\hat p_{ij}
=
\frac{N_{ij}+\alpha}
{N_i+K\alpha}
}
\]

với \(\alpha>0\).

Đây là dạng làm trơn đối xứng tương ứng với prior Dirichlet đối xứng cho mỗi hàng chuyển.

- \(\alpha=0\): trở về ước lượng tần suất thông thường.
- \(\alpha\) nhỏ: điều chỉnh nhẹ các xác suất.
- \(\alpha\) lớn: phân phối mỗi hàng tiến gần phân phối đều hơn.

Làm trơn hữu ích khi dữ liệu thưa, nhưng chọn \(\alpha\) quá lớn có thể làm mất khác biệt thực giữa các chuyển tiếp.

### 5.5. Ước lượng phân phối ban đầu

Nếu có nhiều chuỗi độc lập, có thể ước lượng \(\pi_0\) bằng tỷ lệ trạng thái bắt đầu của từng chuỗi:

\[
\hat\pi_0(j)=
\frac{\text{số chuỗi bắt đầu ở trạng thái }j}
{\text{tổng số chuỗi}}.
\]

Không nên lấy tỷ lệ tất cả trạng thái xuất hiện trong mọi vị trí để thay cho phân phối ban đầu. Hai đại lượng mô tả hai câu hỏi khác nhau.

Nếu hệ thống được khởi tạo theo một trạng thái cố định đã biết, có thể dùng phân phối one-hot cho trạng thái đó.

## 6. Giả định đồng nhất theo thời gian

### 6.1. Markov property và time-homogeneity là hai giả định khác nhau

Markov property nói rằng trạng thái kế tiếp chỉ phụ thuộc trạng thái hiện tại sau khi điều kiện hóa trên trạng thái đó.

Giả định đồng nhất theo thời gian (*time-homogeneity*) nói rằng xác suất chuyển không thay đổi theo thời điểm:

\[
P(X_{t+1}=j\mid X_t=i)=p_{ij}
\]

với cùng một \(p_{ij}\) cho mọi \(t\).

Một quá trình có thể thỏa Markov property nhưng xác suất chuyển thay đổi theo thời gian:

\[
P_t(X_{t+1}=j\mid X_t=i)=p_{ij}^{(t)}.
\]

Khi đó ta cần ma trận chuyển riêng cho từng thời điểm hoặc từng giai đoạn.

### 6.2. Ví dụ mùa vụ

Xác suất mưa ngày mai có thể phụ thuộc trạng thái hôm nay, nhưng cũng thay đổi theo mùa:

- Mùa khô: xác suất chuyển Nắng → Mưa thấp.
- Mùa mưa: xác suất chuyển Nắng → Mưa cao hơn.

Nếu bỏ qua mùa vụ và dùng một ma trận chung, mô hình có thể dự báo kém ở từng giai đoạn dù trung bình cả năm có vẻ hợp lý.

Một cách xử lý là:

- Xây dựng ma trận chuyển theo mùa.
- Đưa mùa hoặc thời điểm vào trạng thái mở rộng.
- Dùng mô hình Markov có tham số phụ thuộc covariate.
- Dùng mô hình chuỗi khác nếu sự thay đổi phức tạp.

### 6.3. Khoảng thời gian quan sát phải nhất quán

Ma trận chuyển được ước lượng từ bước thời gian cụ thể. Nếu dữ liệu huấn luyện ghi trạng thái mỗi ngày nhưng lúc dự đoán cần trạng thái sau một giờ, xác suất chuyển không thể dùng nguyên trạng.

Với thời gian không đều, số lần chuyển trong một khoảng dài có thể khác một khoảng ngắn. Có thể cần:

- Chuẩn hóa dữ liệu về lưới thời gian cố định nếu hợp lý.
- Đưa độ dài khoảng thời gian vào mô hình.
- Dùng continuous-time Markov chain nếu phù hợp.
- Dùng semi-Markov model khi thời lượng ở trạng thái có phân phối riêng quan trọng.

## 7. Phân phối dừng và trạng thái hấp thụ

### 7.1. Phân phối dừng

Một phân phối \(\pi\) là phân phối dừng nếu:

\[
\boxed{\pi=\pi P}
\]

Khi hệ thống đang có phân phối \(\pi\), sau một bước chuyển nó vẫn giữ nguyên phân phối đó.

Phân phối dừng mô tả hành vi dài hạn của chuỗi dưới ma trận chuyển đã cho. Nó không nhất thiết bằng phân phối ban đầu \(\pi_0\).

Với một chuỗi hữu hạn, bất khả quy (*irreducible*) và không tuần hoàn (*aperiodic*), phân phối dừng là duy nhất và phân phối trạng thái thường hội tụ về nó khi số bước tăng.

Nếu chuỗi không bất khả quy hoặc có tính tuần hoàn, phân phối dừng có thể không duy nhất hoặc phân phối theo thời gian không hội tụ theo cách đơn giản.

### 7.2. Trạng thái hấp thụ

Trạng thái \(i\) là hấp thụ nếu:

\[
p_{ii}=1.
\]

Khi đã vào trạng thái đó, chuỗi không rời khỏi nó.

Ví dụ trong quy trình đơn hàng, trạng thái "Đã hủy vĩnh viễn" có thể được mô hình hóa là hấp thụ nếu không có chuyển tiếp trở lại.

Ma trận có hàng tương ứng:

\[
[0,\ 0,\ 1,\ 0]
\]

nếu trạng thái thứ ba là trạng thái hấp thụ.

### 7.3. Trạng thái chuyển tiếp và xác suất hấp thụ

Trong chuỗi có trạng thái hấp thụ, các trạng thái khác có thể là trạng thái chuyển tiếp. Một câu hỏi thực tế là xác suất cuối cùng hệ thống đi vào từng trạng thái hấp thụ.

Ví dụ:

- Một hồ sơ có cuối cùng được duyệt hay bị từ chối?
- Một thiết bị đang hoạt động có cuối cùng chuyển sang trạng thái hỏng hay không?
- Một người dùng có cuối cùng rời khỏi quy trình hay hoàn thành đăng ký?

Đây là một ứng dụng của phân tích chuỗi Markov hấp thụ.

## 8. Markov chain bậc cao và cách mở rộng trạng thái

### 8.1. Khi bậc một chưa đủ

Giả sử xác suất ngày mai Mưa phụ thuộc vào hai ngày trước đó:

\[
P(X_{t+1}\mid X_t,X_{t-1})
\neq
P(X_{t+1}\mid X_t).
\]

Khi đó, mô hình bậc một có thể bỏ sót thông tin hữu ích.

Markov chain bậc hai mô tả:

\[
P(X_{t+1}\mid X_t,X_{t-1}).
\]

Tổng quát, chuỗi bậc \(r\) có dạng:

\[
P(X_{t+1}\mid X_t,X_{t-1},\ldots,X_{t-r+1}).
\]

### 8.2. Biến chuỗi bậc cao thành bậc một

Một cách biểu diễn là tạo trạng thái mới chứa \(r\) trạng thái gần nhất.

Ví dụ với chuỗi bậc hai, trạng thái mở rộng có thể là cặp:

\[
Z_t=(X_{t-1},X_t).
\]

Khi đó, \(Z_{t+1}=(X_t,X_{t+1})\) chỉ phụ thuộc vào \(Z_t\) theo cách xây dựng. Ta có thể xem chuỗi trên không gian trạng thái mở rộng là Markov bậc một.

Đổi lại, nếu có \(K\) trạng thái ban đầu thì không gian cặp có thể có tới \(K^2\) trạng thái. Với bậc \(r\), số tổ hợp lý thuyết có thể tăng tới \(K^r\). Dữ liệu cần lớn hơn để ước lượng các chuyển tiếp.

### 8.3. Tăng bậc không phải lúc nào cũng tốt

Mô hình bậc cao có thể mô tả phụ thuộc dài hơn, nhưng:

- Số tham số tăng nhanh.
- Nhiều chuỗi trạng thái hiếm hoặc chưa xuất hiện.
- Xác suất chuyển dễ bị ước lượng không ổn định.
- Nguy cơ overfit tăng.

Cần so sánh bậc một với bậc cao hơn trên dữ liệu validation theo thời gian. Chỉ tăng bậc nếu cải thiện dự báo đủ rõ và ổn định.

## 9. Markov chain, Hidden Markov Model và mô hình thời lượng

### 9.1. Markov chain với trạng thái quan sát được

Trong Markov chain cơ bản, trạng thái \(X_t\) được quan sát trực tiếp. Ví dụ, hệ thống ghi nhận rõ máy đang ở trạng thái chạy, chờ hay dừng.

Mô hình học xác suất chuyển giữa các trạng thái quan sát đó.

### 9.2. Hidden Markov Model

Trong Hidden Markov Model (HMM), trạng thái Markov là trạng thái ẩn \(Z_t\), còn dữ liệu quan sát \(Y_t\) được sinh ra theo phân phối phát xạ có điều kiện trên trạng thái ẩn:

\[
P(Z_t\mid Z_{t-1},\ldots)=P(Z_t\mid Z_{t-1}),
\]

\[
P(Y_t\mid Z_0,\ldots,Z_t,Y_0,\ldots)
=P(Y_t\mid Z_t)
\]

theo cấu trúc HMM cơ bản.

Ví dụ, trạng thái sức khỏe thật của máy có thể không quan sát trực tiếp; ta chỉ thấy nhiệt độ, độ rung và âm thanh. HMM dùng trạng thái ẩn để mô tả chế độ hoạt động và mô hình phát xạ để mô tả cảm biến.

### 9.3. Semi-Markov model

Markov chain rời rạc cơ bản thường mô tả xác suất chuyển ở mỗi bước. Thời gian ở một trạng thái phụ thuộc vào xác suất tự chuyển và khoảng cách giữa các bước.

Nếu thời lượng lưu lại trong trạng thái có phân phối riêng, không phù hợp với giả định thời lượng hình học của chuỗi Markov rời rạc, có thể cân nhắc semi-Markov model.

Ví dụ, một đơn hàng thường ở trạng thái "Chờ thanh toán" trong vài giờ. Thời gian chờ có thể có phân phối riêng, không chỉ phụ thuộc vào xác suất chuyển tại mỗi bước quan sát.

## 10. Chuẩn bị dữ liệu chuỗi

### 10.1. Xác định đơn vị chuỗi

Trước khi đếm chuyển tiếp, cần xác định mỗi chuỗi đại diện cho điều gì:

- Một người dùng.
- Một thiết bị.
- Một đơn hàng.
- Một cửa hàng theo ngày.
- Một phiên truy cập.

Không được nối cuối chuỗi của người này với đầu chuỗi của người khác. Làm vậy sẽ tạo ra chuyển tiếp giả.

### 10.2. Sắp xếp theo thời gian

Mỗi chuỗi phải được sắp xếp theo timestamp. Nếu thứ tự sự kiện sai, ma trận chuyển sẽ phản ánh thứ tự sai.

Cần xử lý:

- Sự kiện trùng timestamp.
- Sự kiện đến muộn.
- Bản ghi thiếu.
- Thời điểm quan sát không đều.
- Nhiều sự kiện trong cùng một khoảng thời gian.

### 10.3. Xây dựng tập trạng thái

Trạng thái nên đủ rõ để có thể giải thích và ước lượng. Ví dụ:

- Với thời tiết: Nắng, Nhiều mây, Mưa.
- Với đơn hàng: Mới tạo, Đã thanh toán, Đang giao, Hoàn tất, Đã hủy.
- Với máy: Bình thường, Cảnh báo, Bảo trì, Dừng.

Nếu trạng thái quá chi tiết, số chuyển tiếp sẽ thưa. Nếu trạng thái quá tổng quát, mô hình có thể mất thông tin cần thiết và Markov property bậc một không còn phù hợp.

### 10.4. Rời rạc hóa dữ liệu liên tục

Nếu dữ liệu gốc là nhiệt độ hoặc tốc độ liên tục, có thể cần rời rạc hóa thành trạng thái. Ví dụ:

- Nhiệt độ thấp.
- Nhiệt độ bình thường.
- Nhiệt độ cao.

Ranh giới phân nhóm phải dựa trên ý nghĩa đo lường hoặc quy trình học trên training data. Không nên chọn ngưỡng bằng cách nhìn vào toàn bộ test.

Rời rạc hóa quá thô làm mất biến thiên; quá mịn làm tăng số trạng thái và tạo nhiều chuyển tiếp hiếm.

### 10.5. Chuỗi bị kiểm duyệt hoặc thiếu quan sát

Nếu một chuỗi kết thúc vì hệ thống ngừng ghi nhận, không nên tự động xem đó là trạng thái kết thúc thực tế. Cần phân biệt:

- Trạng thái cuối cùng được quan sát.
- Trạng thái hấp thụ thực sự.
- Chuỗi bị mất theo dõi.
- Chuỗi kết thúc do cửa sổ dữ liệu đóng lại.

Nhầm lẫn các trường hợp này có thể làm sai xác suất chuyển và xác suất hấp thụ.

## 11. Ước lượng và đánh giá mô hình

### 11.1. Ước lượng trên tập huấn luyện

Một quy trình cơ bản:

1. Chia dữ liệu theo cá thể hoặc theo thời gian.
2. Dùng training sequences để đếm chuyển tiếp.
3. Chuẩn hóa từng hàng thành xác suất.
4. Ước lượng phân phối ban đầu từ trạng thái đầu chuỗi.
5. Áp dụng smoothing nếu dữ liệu thưa.
6. Lưu thứ tự trạng thái cùng ma trận.

Phải lưu thứ tự trạng thái vì ma trận chỉ có ý nghĩa khi biết hàng và cột ứng với trạng thái nào.

### 11.2. Đánh giá dự báo bước tiếp theo

Với mỗi thời điểm trong validation:

1. Dùng trạng thái hiện tại để tạo phân phối dự báo.
2. So sánh với trạng thái thực tế kế tiếp.
3. Tính log loss hoặc negative log-likelihood.
4. So sánh với baseline như phân phối trạng thái phổ biến nhất hoặc mô hình không dùng lịch sử.

Log loss cho trạng thái thật \(y_t\) là:

\[
L_t=-\log P(X_{t+1}=y_t\mid X_t).
\]

Nếu mô hình gán xác suất rất thấp cho trạng thái thực tế, loss sẽ lớn. Cần xử lý xác suất bằng 0 một cách nhất quán, chẳng hạn dùng smoothing.

### 11.3. Chia dữ liệu theo đúng thứ tự

Không nên xáo trộn các chuyển tiếp của cùng một chuỗi rồi chia ngẫu nhiên nếu mục tiêu là dự báo tương lai. Cách này có thể làm thông tin từ tương lai lọt vào tập huấn luyện.

Có thể dùng:

- Chia theo thời gian: train ở giai đoạn trước, validation/test ở giai đoạn sau.
- Chia theo cá thể: kiểm tra khả năng áp dụng cho cá thể chưa từng xuất hiện.
- Rolling-origin evaluation: mở rộng cửa sổ huấn luyện theo thời gian và đánh giá ở bước tiếp theo.

Nếu có nhiều chuỗi độc lập, có thể kết hợp chia theo cá thể và thời gian tùy mục tiêu triển khai.

### 11.4. Kiểm tra giả định Markov

Một số dấu hiệu giả định bậc một có thể chưa phù hợp:

- Sau khi biết trạng thái hiện tại, trạng thái trước đó vẫn giúp dự báo trạng thái kế tiếp.
- Tỷ lệ chuyển thay đổi mạnh theo thời gian hoặc mùa vụ.
- Phân phối thời lượng ở một trạng thái không phù hợp với mô hình hình học.
- Một số chuyển tiếp phụ thuộc vào thuộc tính cá thể chưa đưa vào trạng thái.
- Sai số dự báo tập trung ở các chuỗi có lịch sử dài đặc biệt.

Có thể so sánh mô hình bậc một với bậc hai, mô hình theo mùa hoặc mô hình có covariate. Mục tiêu là kiểm tra xem thông tin lịch sử bổ sung có cải thiện dự báo ngoài mẫu hay không.

## 12. Ví dụ Python với NumPy

Ví dụ dưới đây ước lượng ma trận chuyển từ nhiều chuỗi thời tiết. Mỗi chuỗi là một lần quan sát độc lập. Ta dùng smoothing cộng để tránh xác suất bằng 0 cho những chuyển tiếp chưa xuất hiện trong mẫu.

~~~python
import numpy as np

states = ["Sunny", "Cloudy", "Rainy"]
state_to_index = {
    state: index
    for index, state in enumerate(states)
}

sequences = [
    ["Sunny", "Sunny", "Cloudy", "Rainy", "Cloudy", "Sunny"],
    ["Cloudy", "Rainy", "Rainy", "Sunny", "Sunny"],
    ["Rainy", "Cloudy", "Sunny", "Cloudy", "Rainy"],
    ["Sunny", "Cloudy", "Cloudy", "Rainy", "Sunny"],
]

n_states = len(states)
transition_counts = np.zeros(
    (n_states, n_states),
    dtype=float,
)
initial_counts = np.zeros(n_states, dtype=float)

for sequence in sequences:
    if not sequence:
        continue

    initial_counts[state_to_index[sequence[0]]] += 1

    for current, next_state in zip(sequence[:-1], sequence[1:]):
        i = state_to_index[current]
        j = state_to_index[next_state]
        transition_counts[i, j] += 1

# Laplace/Dirichlet smoothing.
alpha = 0.5
row_totals = transition_counts.sum(axis=1, keepdims=True)

transition_matrix = (
    transition_counts + alpha
) / (
    row_totals + alpha * n_states
)

initial_distribution = initial_counts / initial_counts.sum()

print("Transition counts:")
print(transition_counts)

print("Transition matrix:")
print(transition_matrix)

print("Initial distribution:")
print(initial_distribution)

# Dự báo phân phối sau một bước và hai bước.
distribution_after_one_step = (
    initial_distribution @ transition_matrix
)

distribution_after_two_steps = (
    initial_distribution
    @ np.linalg.matrix_power(transition_matrix, 2)
)

print("After one step:", distribution_after_one_step)
print("After two steps:", distribution_after_two_steps)

# Dự báo trạng thái kế tiếp khi trạng thái hiện tại là Cloudy.
current_state = "Cloudy"
current_index = state_to_index[current_state]

next_state_probabilities = transition_matrix[current_index]
predicted_index = int(np.argmax(next_state_probabilities))
predicted_state = states[predicted_index]

print("Next-state probabilities:", next_state_probabilities)
print("Most likely next state:", predicted_state)
~~~

### 12.1. Đọc kết quả

- **transition_counts:** số lần quan sát từng chuyển tiếp.
- **transition_matrix:** xác suất chuyển sau khi chuẩn hóa từng hàng và làm trơn.
- **initial_distribution:** tỷ lệ trạng thái xuất hiện ở đầu mỗi chuỗi.
- **distribution_after_one_step:** phân phối trạng thái sau một bước.
- **distribution_after_two_steps:** phân phối sau hai bước.
- **next_state_probabilities:** phân phối trạng thái kế tiếp khi biết trạng thái hiện tại là Cloudy.
- **predicted_state:** trạng thái có xác suất cao nhất, không phải trạng thái chắc chắn xảy ra.

Với smoothing, các chuyển tiếp chưa quan sát có xác suất dương. Điều này tránh log loss vô hạn trong một số trường hợp nhưng cũng đưa vào prior; cần ghi lại giá trị alpha đã dùng.

### 12.2. Lưu ý về dữ liệu thực

Ví dụ giả định:

- Các trạng thái đã được chuẩn hóa và thuộc danh sách states.
- Các chuỗi đã được sắp xếp theo thời gian.
- Mỗi phần tử liên tiếp cách nhau cùng một khoảng thời gian.
- Các chuỗi độc lập về đơn vị quan sát.
- Ma trận chuyển có thể xem là đồng nhất trong giai đoạn dữ liệu.

Nếu dữ liệu thực không đáp ứng các giả định này, cần điều chỉnh cách tạo chuỗi hoặc dùng mô hình khác.

## 13. Những lỗi thường gặp

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Nghĩ Markov chain không có phụ thuộc lịch sử | Trạng thái hiện tại vẫn phụ thuộc trạng thái trước; chỉ không cần lịch sử xa hơn khi đã biết hiện tại | Diễn giải đúng Markov property có điều kiện |
| Nghĩ mọi chuỗi đều Markov bậc một | Quá trình có thể phụ thuộc nhiều bước trước | Kiểm tra phần dư và so sánh bậc một với bậc cao |
| Nhầm Markov property với time-homogeneity | Một giả định nói về lịch sử, giả định kia nói về thời gian | Kiểm tra riêng cấu trúc phụ thuộc và sự thay đổi theo thời điểm |
| Dùng ma trận sai quy ước hàng/cột | Nhân vector có thể cho phân phối sai | Ghi rõ hàng là trạng thái hiện tại, cột là trạng thái kế tiếp |
| Hàng ma trận không có tổng bằng 1 | Không phải phân phối xác suất hợp lệ | Chuẩn hóa theo tổng số lần rời từng trạng thái |
| Bỏ qua trạng thái không có chuyển tiếp trong train | Không thể ước lượng hàng xác suất bằng MLE | Thu thập thêm dữ liệu, smoothing hoặc đánh dấu chưa ước lượng |
| Nối các chuỗi độc lập | Tạo chuyển tiếp giả giữa hai cá thể | Đếm chuyển trong từng chuỗi riêng |
| Xáo trộn dữ liệu trước khi chia | Có thể rò rỉ thông tin tương lai | Chia theo thời gian hoặc cá thể phù hợp |
| Dùng một ma trận cho nhiều mùa khác nhau | Xác suất chuyển có thể thay đổi theo mùa | Dùng ma trận theo giai đoạn hoặc thêm trạng thái/covariate |
| Xem trạng thái dự báo có xác suất cao là chắc chắn | Markov chain trả về phân phối xác suất | Báo cáo cả phân phối và mức bất định |
| Dùng bậc cao mà không đủ dữ liệu | Số trạng thái tổ hợp tăng nhanh, chuyển tiếp thưa | Dùng smoothing và chỉ tăng bậc khi validation hỗ trợ |
| Nhầm Markov chain với HMM | HMM có trạng thái ẩn và mô hình phát xạ | Xác định trạng thái có quan sát trực tiếp hay không |

## 14. Quy trình thực hành đề xuất

1. **Xác định bài toán:** mô tả điều gì đang chuyển trạng thái và mục tiêu là dự báo, mô phỏng hay phân tích dài hạn.
2. **Xác định đơn vị chuỗi:** người dùng, thiết bị, đơn hàng hoặc đối tượng khác.
3. **Định nghĩa trạng thái:** bảo đảm các trạng thái có ý nghĩa, không chồng lấn và có thể quan sát hoặc suy ra nhất quán.
4. **Xác định bước thời gian:** giờ, ngày, tuần hoặc sự kiện; giữ quy tắc nhất quán.
5. **Chuẩn bị chuỗi:** sắp xếp timestamp, xử lý sự kiện trùng và giữ ranh giới từng cá thể.
6. **Chia dữ liệu:** tách train, validation và test theo thời gian hoặc đơn vị độc lập.
7. **Đếm chuyển tiếp:** xây dựng ma trận số lần chuyển và số lần bắt đầu.
8. **Ước lượng xác suất:** chuẩn hóa từng hàng, áp dụng smoothing nếu cần.
9. **Dự báo:** dùng ma trận chuyển để tính phân phối một bước hoặc nhiều bước.
10. **Đánh giá:** log loss, accuracy bước tiếp theo, calibration và so sánh baseline.
11. **Kiểm tra giả định:** Markov bậc một, đồng nhất theo thời gian, thời lượng và mức độ quan sát trạng thái.
12. **Mở rộng khi cần:** thử bậc cao, trạng thái mở rộng, HMM hoặc semi-Markov.
13. **Giám sát:** theo dõi tần suất trạng thái, chuyển tiếp hiếm và thay đổi phân phối theo thời gian.

## 15. Bài tập tự luyện

### Bài 1 — Kiểm tra Markov property

Một hệ thống có trạng thái hôm nay là "Đang xử lý". Nhóm phân tích thấy xác suất hoàn tất ngày mai khác nhau rõ rệt tùy đơn hàng đã ở trạng thái này bao lâu.

1. Chỉ biết trạng thái hiện tại có đủ để dự báo không?
2. Giả định bậc một có thể bị vi phạm theo cách nào?
3. Nêu hai cách mở rộng biểu diễn trạng thái hoặc mô hình.

### Bài 2 — Đọc ma trận chuyển

Một chuỗi có hai trạng thái A và B:

\[
P=
\begin{bmatrix}
0.8&0.2\\
0.3&0.7
\end{bmatrix}.
\]

1. Xác suất chuyển từ A sang B là bao nhiêu?
2. Nếu hiện tại là B, xác suất ở lại B sau một bước là bao nhiêu?
3. Hai hàng có tổng bằng 1 không?
4. Ma trận có đối xứng không?

### Bài 3 — Ước lượng từ số đếm

Từ trạng thái A quan sát được:

- A → A: 40 lần.
- A → B: 10 lần.
- A → C: 50 lần.

Tính ba xác suất chuyển theo maximum likelihood. Sau đó giải thích điều gì xảy ra nếu không có lần chuyển nào rời trạng thái C.

### Bài 4 — Dự báo hai bước

Cho:

\[
\pi_0=
\begin{bmatrix}
1&0
\end{bmatrix},
\qquad
P=
\begin{bmatrix}
0.8&0.2\\
0.3&0.7
\end{bmatrix}.
\]

1. Tính phân phối sau một bước.
2. Tính ma trận \(P^2\).
3. Tính phân phối sau hai bước.
4. Vì sao không thể chỉ bình phương từng xác suất trong hàng đầu của P?

### Bài 5 — Phân biệt các giả định

Một hệ thống chuyển trạng thái theo Markov property, nhưng ma trận chuyển thay đổi theo mùa.

1. Quá trình có còn Markov không?
2. Nó có đồng nhất theo thời gian không?
3. Đề xuất một cách mô hình hóa yếu tố mùa vụ.

### Đáp án tự đối chiếu

**Bài 1:** Thời lượng ở trạng thái hiện tại đang mang thông tin dự báo; chỉ biết nhãn trạng thái có thể chưa đủ. Có thể vi phạm giả định bậc một nếu thời gian lưu lại phụ thuộc vào lịch sử trước đó. Có thể thêm thời lượng vào trạng thái, chia trạng thái thành các mức thời gian hoặc dùng semi-Markov model.

**Bài 2:** A → B bằng 0,2; B → B bằng 0,7. Hàng A có tổng 1 và hàng B có tổng 1. Ma trận không đối xứng vì 0,2 khác 0,3.

**Bài 3:** Tổng số lần rời A là 100, nên xác suất lần lượt là 0,4; 0,1; 0,5. Nếu không quan sát lần chuyển rời C, MLE không thể chuẩn hóa hàng C; cần thêm dữ liệu, smoothing hoặc đánh dấu hàng chưa được ước lượng.

**Bài 4:**

\[
\pi_1=\pi_0P=
\begin{bmatrix}
0.8&0.2
\end{bmatrix}.
\]

\[
P^2=
\begin{bmatrix}
0.70&0.30\\
0.45&0.55
\end{bmatrix}.
\]

\[
\pi_2=\pi_0P^2=
\begin{bmatrix}
0.70&0.30
\end{bmatrix}.
\]

Phải cộng xác suất qua các trạng thái trung gian. Bình phương riêng từng phần tử không tính các đường đi A → B → A hoặc A → B → B.

**Bài 5:** Quá trình vẫn có thể Markov vì trạng thái kế tiếp chỉ phụ thuộc trạng thái hiện tại khi đã điều kiện hóa trên mô hình phù hợp. Tuy nhiên, nó không đồng nhất theo thời gian nếu ma trận chuyển thay đổi theo mùa. Có thể dùng ma trận riêng cho từng mùa hoặc đưa mùa vào trạng thái/covariate.

## 16. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| **State** | Trạng thái của hệ thống tại một thời điểm. |
| **Markov property** | Trạng thái kế tiếp chỉ phụ thuộc trạng thái hiện tại khi đã biết trạng thái đó. |
| **First-order Markov chain** | Chuỗi Markov bậc một, dùng một trạng thái gần nhất để dự báo. |
| **Transition probability** | Xác suất chuyển từ trạng thái hiện tại sang trạng thái kế tiếp. |
| **Transition matrix** | Ma trận chứa xác suất chuyển giữa mọi cặp trạng thái. |
| **Initial distribution** | Phân phối xác suất trạng thái tại thời điểm bắt đầu. |
| **Time-homogeneity** | Xác suất chuyển không đổi theo thời gian. |
| **Chapman-Kolmogorov** | Quy tắc kết hợp xác suất chuyển qua trạng thái trung gian. |
| **Stationary distribution** | Phân phối thỏa mãn \(\pi=\pi P\). |
| **Absorbing state** | Trạng thái có xác suất tự chuyển bằng 1. |
| **Higher-order chain** | Mô hình cho phép phụ thuộc nhiều trạng thái trước đó. |
| **HMM** | Mô hình có trạng thái Markov ẩn và quan sát phát sinh từ trạng thái ẩn. |
| **Semi-Markov** | Mô hình biểu diễn riêng phân phối thời lượng ở trạng thái. |
| **Smoothing** | Điều chỉnh xác suất chuyển để xử lý chuyển tiếp hiếm hoặc chưa quan sát. |
| **Log loss** | Đánh giá xác suất mô hình gán cho trạng thái thực tế kế tiếp. |

**Kết luận:** Markov chain mô tả chuỗi trạng thái bằng xác suất chuyển tiếp. Giả định bậc một nói rằng khi đã biết trạng thái hiện tại, lịch sử xa hơn không làm thay đổi phân phối của trạng thái kế tiếp. Để mô hình hữu ích, cần định nghĩa trạng thái đủ thông tin, ước lượng ma trận chuyển từ các chuỗi được sắp xếp đúng, xử lý chuyển tiếp hiếm và kiểm tra riêng giả định đồng nhất theo thời gian. Nếu lịch sử dài hơn, thời lượng ở trạng thái hoặc trạng thái ẩn mang thông tin quan trọng, hãy cân nhắc trạng thái mở rộng, Markov chain bậc cao, HMM hoặc semi-Markov model.
