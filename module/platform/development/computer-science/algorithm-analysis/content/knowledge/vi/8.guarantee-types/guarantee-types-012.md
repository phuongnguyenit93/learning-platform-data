# Những kết luận không thể suy ra chỉ từ một giá trị trung bình

Một thuật toán có thời gian chạy trung bình 10 mili giây không có nghĩa mọi lần chạy đều hoàn tất trong 10 mili giây. Có thể phần lớn lần chạy chỉ mất vài mili giây nhưng một số ít lần chạy kéo dài hàng giây. Ngược lại, nhiều lần chạy có thời gian gần như nhau cũng có thể tạo ra cùng một giá trị trung bình. Chỉ biết trung bình, ta chưa biết phân phối chi phí, độ biến động, các trường hợp hiếm hoặc mức bảo đảm cho từng lần chạy.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, việc đánh giá tính đúng đắn và tài nguyên của thuật toán cần phân biệt cận xấu nhất, trung bình theo phân phối đầu vào, kỳ vọng theo lựa chọn ngẫu nhiên, bảo đảm xác suất cao và chi phí khấu hao. Bài học này tập trung vào những điều không thể kết luận chỉ từ một giá trị trung bình, cách dùng thêm thông tin về phương sai và đuôi phân phối, cùng cách phát biểu bảo đảm sao cho người đọc biết chính xác điều gì được bảo đảm và trong điều kiện nào.

## 1. Trung bình chỉ là một đặc trưng của phân phối

Gọi \(X\) là một biến ngẫu nhiên biểu diễn chi phí của một lần chạy. \(X\) có thể là thời gian, số phép so sánh, số byte cấp phát hoặc số lần truy cập đĩa. Giá trị trung bình (kỳ vọng) của \(X\) là:

\[
\mu=\mathbb E[X].
\]

Nếu \(X\) nhận các giá trị \(x_1,\ldots,x_m\) với xác suất tương ứng \(p_1,\ldots,p_m\), thì:

\[
\mathbb E[X]=\sum_{i=1}^{m}p_i x_i,
\qquad \sum_{i=1}^{m}p_i=1.
\]

Kỳ vọng là một giá trị tóm tắt có ích, nhưng nó không mô tả đầy đủ phân phối. Nhiều phân phối khác nhau có thể có cùng kỳ vọng. Chúng vẫn có thể khác nhau về:

- Mức độ tập trung quanh trung bình.
- Trung vị và các phân vị như p90, p95, p99.
- Giá trị lớn nhất có thể xảy ra.
- Xác suất vượt một ngưỡng thời gian hoặc bộ nhớ.
- Mức độ thường xuyên và độ nghiêm trọng của các trường hợp hiếm.

Vì vậy, câu “thời gian trung bình là 10 ms” chỉ cung cấp một thông tin về tổng thể hoặc mẫu đo. Nó chưa trả lời một yêu cầu vận hành như “99% yêu cầu phải hoàn thành trong 50 ms” hay “không lần chạy nào được dùng quá 1 GB RAM”.

## 2. Hai phân phối có cùng trung bình nhưng hành vi khác nhau

Xét ba hệ thống xử lý một yêu cầu. Thời gian được đo bằng mili giây.

| Hệ thống | Phân phối thời gian | Trung bình |
|---|---|---:|
| A | Mọi yêu cầu đều mất 10 ms | 10 ms |
| B | 90% yêu cầu mất 0 ms, 10% mất 100 ms | 10 ms |
| C | 99,5% yêu cầu mất 0 ms, 0,5% mất 2.000 ms | 10 ms |

Ba hệ thống có cùng trung bình, nhưng trải nghiệm rất khác:

- A có thời gian ổn định, ít biến động.
- B có một nhóm yêu cầu chậm rõ rệt.
- C phần lớn yêu cầu rất nhanh, nhưng đôi khi xuất hiện độ trễ rất lớn.

Nếu chỉ báo cáo trung bình 10 ms, người vận hành không thể phân biệt ba tình huống này. Đối với hệ thống tương tác, độ trễ p99 hoặc xác suất vượt ngưỡng có thể quan trọng hơn trung bình.

Ví dụ cũng cho thấy không thể suy ra giá trị lớn nhất từ trung bình. Với một trung bình cố định \(\mu>0\), ta có thể đặt một xác suất rất nhỏ \(p\) cho một chi phí lớn \(\mu/p\), còn phần lớn trường hợp có chi phí bằng 0. Trung bình vẫn là \(\mu\), trong khi giá trị lớn nhất tăng tùy ý khi \(p\) giảm.

## 3. Những kết luận không thể suy ra chỉ từ trung bình

Nếu chỉ biết \(\mathbb E[X]=\mu\), nói chung ta không thể kết luận:

1. **Mọi lần chạy đều có chi phí không quá \(\mu\).** Trung bình không phải giới hạn trên cho từng quan sát.
2. **Trung vị bằng \(\mu\).** Phân phối có thể lệch mạnh; trung vị có thể nhỏ hơn hoặc lớn hơn trung bình.
3. **Phần lớn lần chạy nằm gần \(\mu\).** Muốn nói “gần” cần định nghĩa khoảng và có thông tin về độ phân tán.
4. **Phân vị p95 hoặc p99 có giá trị cụ thể.** Các phân vị phụ thuộc hình dạng của đuôi phân phối.
5. **Giá trị xấu nhất bị chặn bởi một hằng số đã biết.** Một phân phối có kỳ vọng hữu hạn vẫn có thể có hỗ trợ rất lớn hoặc không bị chặn.
6. **Xác suất vượt thời hạn là nhỏ.** Trung bình đơn lẻ không đủ để chứng minh một mức SLA cụ thể, dù có thể suy ra một cận tổng quát bằng bất đẳng thức Markov.
7. **Phương sai hoặc độ lệch chuẩn có giá trị cụ thể.** Nhiều phân phối cùng trung bình có độ biến động khác nhau.
8. **Thuật toán có độ phức tạp \(O(f(n))\) trong mọi trường hợp.** Kỳ vọng theo một phân phối không tự tạo ra cận cho mọi đầu vào hoặc mọi lựa chọn ngẫu nhiên.
9. **Hành vi ở kích thước khác có cùng quy luật.** Một giá trị trung bình tại một kích thước \(n\) không xác định cách chi phí tăng khi \(n\) thay đổi.

Các kết luận trên cần thêm giả định, dữ liệu hoặc chứng minh. Khi thiếu chúng, phải giữ nguyên mức độ không chắc chắn thay vì biến trung bình thành một bảo đảm mạnh hơn.

## 4. Phân biệt các loại trung bình và kỳ vọng

Trong phân tích thuật toán, từ “trung bình” có thể chỉ những phép lấy trung bình khác nhau. Cần xác định nguồn ngẫu nhiên trước khi diễn giải kết quả.

### 4.1. Trung bình theo phân phối đầu vào

Với một thuật toán xác định \(A\), cùng một đầu vào luôn tạo ra cùng một đường thực thi. Gọi \(D_n\) là phân phối trên các đầu vào hợp lệ có kích thước \(n\). Thời gian trung bình theo đầu vào là:

\[
T_{\mathrm{avg}}(n)
=\mathbb E_{X\sim D_n}[T_A(X)].
\]

Giá trị này phụ thuộc vào \(D_n\). Nếu giả sử mọi hoán vị đều đồng xác suất, kết quả có thể khác với trường hợp dữ liệu gần như đã sắp xếp hoặc dữ liệu có nhiều khóa trùng.

Do đó, phát biểu “thời gian trung bình là \(\Theta(n\log n)\)” phải đi kèm phân phối hoặc mô hình đầu vào đủ rõ để người khác hiểu kỳ vọng được tính trên tập nào.

### 4.2. Kỳ vọng theo ngẫu nhiên nội bộ của thuật toán

Với thuật toán ngẫu nhiên, một đầu vào cố định có thể dẫn đến nhiều đường thực thi khác nhau. Gọi \(R\) là các lựa chọn ngẫu nhiên nội bộ. Với đầu vào \(x\), thời gian kỳ vọng là:

\[
\mathbb E_R[T_A(x,R)].
\]

Ví dụ, Quick Sort ngẫu nhiên chọn pivot ngẫu nhiên. Với một đầu vào cố định gồm các khóa phân biệt, kỳ vọng theo các lựa chọn pivot có thể là \(\Theta(n\log n)\), nhưng vẫn có lựa chọn pivot tạo ra thời gian \(\Theta(n^2)\).

Kỳ vọng này không phải trung bình trên các đầu vào. Nó giữ nguyên đầu vào và lấy trung bình trên các lựa chọn ngẫu nhiên của thuật toán.

### 4.3. Kỳ vọng đồng thời trên đầu vào và thuật toán

Nếu cả dữ liệu đầu vào và thuật toán đều ngẫu nhiên, ta có:

\[
\mathbb E_{X\sim D_n,R}[T_A(X,R)].
\]

Để diễn giải đúng, phải nêu cả phân phối \(D_n\) và cách thuật toán tạo ra \(R\). Nếu chỉ ghi “expected \(O(n\log n)\)” mà không xác định nguồn ngẫu nhiên, người đọc có thể hiểu nhầm phạm vi bảo đảm.

## 5. Trung bình mẫu không phải kỳ vọng đã biết

Trong thực nghiệm, ta thường chạy chương trình \(m\) lần và tính trung bình mẫu:

\[
\overline X=\frac1m\sum_{i=1}^{m}X_i.
\]

Đây là thống kê tính từ các lần đo đã thu thập. Nó là một ước lượng cho kỳ vọng của tổng thể nếu mẫu được lấy theo một quy trình phù hợp. Nó không tự động bằng kỳ vọng thật.

Ví dụ, đo 100 yêu cầu và thấy trung bình 10 ms không chứng minh rằng các yêu cầu trong tương lai cũng có kỳ vọng đúng 10 ms. Mẫu có thể chưa gặp một sự kiện hiếm, chẳng hạn truy vấn phải đọc dữ liệu từ đĩa hoặc yêu cầu kích hoạt một nhánh xử lý rất tốn kém.

Độ tin cậy của ước lượng phụ thuộc vào:

- Cách chọn mẫu và mức độ đại diện của dữ liệu.
- Số lần chạy.
- Tính độc lập hoặc phụ thuộc giữa các phép đo.
- Mức ổn định của hệ thống trong quá trình đo.
- Phân phối có đuôi dài hoặc sự kiện hiếm hay không.

Một phép đo trung bình nên đi kèm số mẫu, cách tạo đầu vào, thời gian thu thập, cách xử lý warm-up, và độ biến động. Nếu các lần đo bị phụ thuộc do cache, kết nối dùng chung hoặc tải nền, không thể mặc nhiên xem chúng là các mẫu độc lập.

## 6. Phương sai và độ lệch chuẩn bổ sung thông tin gì?

Phương sai đo mức độ phân tán quanh kỳ vọng:

\[
\operatorname{Var}(X)
=\mathbb E[(X-\mu)^2],
\qquad \mu=\mathbb E[X].
\]

Độ lệch chuẩn là căn bậc hai của phương sai:

\[
\sigma=\sqrt{\operatorname{Var}(X)}.
\]

Nếu phương sai nhỏ, các giá trị thường tập trung hơn quanh trung bình theo thước đo bình phương. Nếu phương sai lớn, chi phí có thể biến động mạnh hơn.

Tuy nhiên, phương sai cũng không mô tả toàn bộ phân phối. Hai phân phối có thể cùng trung bình và phương sai nhưng khác nhau về hình dạng đuôi. Khi yêu cầu vận hành quan tâm đến những sự kiện cực hiếm, có thể cần phân tích đuôi hoặc dùng một cận xác suất phù hợp.

### 6.1. Bất đẳng thức Chebyshev

Nếu \(X\) có kỳ vọng \(\mu\) và phương sai hữu hạn \(\sigma^2\), thì với mọi \(t>0\):

\[
\Pr(|X-\mu|\ge t)\le\frac{\sigma^2}{t^2}.
\]

Đây là cận tổng quát: xác suất lệch khỏi trung bình ít nhất \(t\) không vượt quá phương sai chia cho \(t^2\). Cận có thể lỏng, nhưng không đòi hỏi phân phối phải chuẩn.

Ví dụ, nếu độ lệch chuẩn thời gian chạy là 2 ms, thì với \(t=10\) ms:

\[
\Pr(|X-\mu|\ge10)\le\frac{2^2}{10^2}=0.04.
\]

Ta chỉ có thể kết luận xác suất lệch ít nhất 10 ms không quá 4% theo điều kiện áp dụng. Không thể khẳng định xác suất đúng bằng 4%, và cũng không thể suy ra từ phương sai rằng phân phối có dạng hình chuông.

## 7. Bất đẳng thức Markov: điều có thể suy ra từ trung bình

Chi phí thuật toán thường là biến ngẫu nhiên không âm. Với \(X\ge0\) và \(a>0\), bất đẳng thức Markov cho:

\[
\Pr(X\ge a)\le\frac{\mathbb E[X]}{a}.
\]

Đây là một trong số ít kết luận về xác suất vượt ngưỡng có thể suy ra chỉ từ trung bình và tính không âm.

Ví dụ, giả sử thời gian chạy không âm và:

\[
\mathbb E[X]\le10\text{ ms}.
\]

Khi chọn ngưỡng \(a=100\) ms:

\[
\Pr(X\ge100\text{ ms})\le\frac{10}{100}=0.1.
\]

Vì vậy, xác suất một lần chạy mất ít nhất 100 ms không quá 10%. Cận này không nói xác suất là 10%; xác suất thực tế có thể thấp hơn nhiều.

### 7.1. Đổi từ cận kỳ vọng sang cận xác suất yếu

Nếu:

\[
\mathbb E[X]\le c f(n),
\]

thì với mọi \(\delta>0\), Markov cho:

\[
\Pr\left(X\ge\frac{c f(n)}{\delta}\right)\le\delta.
\]

Do đó, với xác suất ít nhất \(1-\delta\), chi phí nhỏ hơn ngưỡng \(c f(n)/\delta\). Đây là một bảo đảm xác suất suy ra từ kỳ vọng, nhưng ngưỡng tăng lên theo \(1/\delta\). Muốn xác suất lỗi rất nhỏ, ta phải chấp nhận ngưỡng lớn hơn.

Điều này cho thấy:

- Kỳ vọng \(O(f(n))\) không tự động có nghĩa chi phí là \(O(f(n))\) với xác suất 99%.
- Nó có thể cho một cận xác suất ở ngưỡng \(O(f(n)/\delta)\), nếu kỳ vọng được chặn đồng đều như giả thiết.
- Cận Markov có thể khá lỏng; muốn có đuôi tốt hơn cần thêm cấu trúc phân phối hoặc giả định độc lập.

## 8. Bất đẳng thức Chernoff và giả định về độc lập

Trong một số thuật toán, đại lượng cần phân tích là tổng của nhiều biến ngẫu nhiên độc lập, chẳng hạn tổng các biến Bernoulli:

\[
X=X_1+\cdots+X_m,
\]

trong đó mỗi \(X_i\in\{0,1\}\), các biến độc lập và \(\mu=\mathbb E[X]\). Khi có các điều kiện này, bất đẳng thức Chernoff cho cận đuôi mạnh hơn Markov.

Với \(\delta>0\), một dạng cận trên thường dùng là:

\[
\Pr(X\ge(1+\delta)\mu)
\le
\left(\frac{e^\delta}{(1+\delta)^{1+\delta}}\right)^\mu.
\]

Với \(0<\delta<1\), một dạng cận dưới là:

\[
\Pr(X\le(1-\delta)\mu)
\le e^{-\delta^2\mu/2}.
\]

Các cận này giảm nhanh theo \(\mu\) trong những điều kiện phù hợp. Nhưng không được dùng chúng chỉ vì đã biết trung bình. Tính độc lập và miền giá trị của các biến thành phần là những giả định quan trọng.

Ví dụ, nếu các lần thử phụ thuộc mạnh vào nhau, tổng có thể dao động khác xa trường hợp độc lập. Khi không chứng minh được giả định, cần dùng một công cụ khác hoặc nêu rõ giới hạn của kết luận.

## 9. Phân vị và độ trễ đuôi

Phân vị p là một ngưỡng mà ít nhất tỷ lệ \(p\) quan sát không vượt qua ngưỡng đó theo quy ước tính phân vị được sử dụng. Trong vận hành hệ thống, người ta thường báo:

- **p50:** trung vị; một nửa quan sát nằm ở hoặc dưới ngưỡng này.
- **p90:** 90% quan sát nằm ở hoặc dưới ngưỡng này.
- **p95:** 95% quan sát nằm ở hoặc dưới ngưỡng này.
- **p99:** 99% quan sát nằm ở hoặc dưới ngưỡng này.

Nếu p99 là 200 ms, điều đó có nghĩa khoảng 99% quan sát không vượt 200 ms trong tập dữ liệu và theo cách tính phân vị đã chọn; khoảng 1% còn lại có thể chậm hơn. Đây là mô tả phân phối quan sát, không phải cận tuyệt đối cho mọi yêu cầu trong tương lai.

### 9.1. Trung bình và p99 có thể kể hai câu chuyện khác nhau

Hệ thống C ở ví dụ trước có trung bình 10 ms nhưng 0,5% yêu cầu mất 2.000 ms. Trung bình nhỏ không cho thấy độ trễ đuôi lớn này. Một báo cáo vận hành nên kết hợp:

- Trung bình để theo dõi tổng chi phí kỳ vọng.
- p50 để hiểu trường hợp điển hình.
- p95 hoặc p99 để hiểu phần đuôi.
- Tỷ lệ vượt ngưỡng SLA để đánh giá mục tiêu dịch vụ.
- Số lượng mẫu và khoảng thời gian đo để đánh giá độ tin cậy.

Khi số mẫu quá ít, p99 có thể không ổn định vì chỉ dựa vào một vài quan sát ở cuối phân phối. Cần đủ dữ liệu và quy trình lấy mẫu phù hợp.

### 9.2. Phân vị không phải giá trị lớn nhất

Ngay cả khi p99 được xác định chính xác, vẫn còn khoảng 1% quan sát có thể lớn hơn. Nếu yêu cầu là “không có lần chạy nào vượt 1 giây”, p99 không đủ để chứng minh yêu cầu đó. Cần cận xấu nhất hoặc một cơ chế giới hạn tài nguyên có bảo đảm.

## 10. Ví dụ trong phân tích thuật toán

### 10.1. Bảng băm

Với hệ số tải được kiểm soát và giả định hàm băm phân phối tốt, tra cứu trong bảng băm thường có thời gian kỳ vọng \(O(1)\). Điều đó không có nghĩa mọi lần tra cứu đều thực hiện số phép so sánh hằng số.

Nếu nhiều khóa va chạm vào cùng một vị trí, một lần tra cứu có thể phải kiểm tra một chuỗi dài gồm \(n\) khóa. Vì vậy, thời gian xấu nhất có thể là \(\Theta(n)\), trong khi kỳ vọng theo mô hình băm phù hợp vẫn là \(O(1)\).

Từ kỳ vọng \(O(1)\), ta không thể suy ra cận xấu nhất \(O(1)\), cũng không thể khẳng định p99 luôn là một số phép so sánh cố định nếu chưa có cận xác suất và giả định cụ thể về hàm băm.

### 10.2. Quick Sort ngẫu nhiên

Quick Sort ngẫu nhiên có kỳ vọng số phép so sánh \(\Theta(n\log n)\) trên một đầu vào cố định gồm các khóa phân biệt, khi pivot được chọn ngẫu nhiên theo mô hình thích hợp. Tuy nhiên, một chuỗi lựa chọn pivot bất lợi có thể tạo ra thời gian \(\Theta(n^2)\).

Do đó:

- Kỳ vọng mô tả trung bình trên các lựa chọn ngẫu nhiên.
- Cận xấu nhất mô tả đường thực thi bất lợi nhất.
- Một bảo đảm xác suất cao cần nêu xác suất thất bại và ngưỡng thời gian tương ứng.

Không thể thay câu “kỳ vọng là \(\Theta(n\log n)\)” bằng câu “mọi lần chạy đều là \(O(n\log n)\)”.

### 10.3. Mảng động và chi phí khấu hao

Khi mảng động đầy, việc cấp phát mảng mới và sao chép phần tử có thể làm một thao tác thêm tốn \(O(n)\). Nhưng nếu dung lượng tăng gấp đôi mỗi lần đầy, tổng số phần tử được sao chép qua \(m\) thao tác thêm bị chặn bởi một cấp số nhân có tổng \(O(m)\). Vì vậy, chi phí khấu hao mỗi thao tác là \(O(1)\).

Chi phí khấu hao không phải kỳ vọng xác suất. Nó là một bảo đảm về tổng chi phí trên mọi chuỗi thao tác hợp lệ theo mô hình phân tích. Một thao tác riêng lẻ vẫn có thể đắt. Nếu chỉ biết chi phí khấu hao trung bình mà không hiểu định nghĩa và phạm vi chuỗi thao tác, không thể kết luận từng thao tác đều có cận hằng số.

## 11. Cận xác suất cao cần phát biểu thế nào?

Một phát biểu xác suất cao phải nêu rõ:

1. Biến ngẫu nhiên nào đang được xét.
2. Nguồn ngẫu nhiên là đầu vào, thuật toán hay cả hai.
3. Ngưỡng chi phí cần bảo đảm.
4. Xác suất bảo đảm hoặc xác suất thất bại.
5. Bảo đảm đúng với một đầu vào cố định, mọi đầu vào hay theo một phân phối đầu vào.

Ví dụ, một phát biểu rõ ràng có dạng:

\[
\forall x\in\mathcal I_n,\quad
\Pr_R\left(T_A(x,R)\le c f(n)\right)
\ge1-\delta(n).
\]

Đọc theo lời: với mọi đầu vào hợp lệ \(x\) có kích thước \(n\), xác suất theo lựa chọn ngẫu nhiên nội bộ \(R\) để thời gian không vượt \(c f(n)\) ít nhất là \(1-\delta(n)\).

Phát biểu này mạnh hơn kỳ vọng \(O(f(n))\) ở chỗ nó trực tiếp giới hạn xác suất vượt một ngưỡng cụ thể. Nhưng nó vẫn cho phép một xác suất nhỏ \(\delta(n)\) xảy ra thời gian lớn hơn ngưỡng. Nếu cần bảo đảm tuyệt đối, phải dùng một cận đúng cho mọi đường thực thi hoặc cơ chế giới hạn cứng.

## 12. Dữ liệu thực nghiệm không tự chứng minh bảo đảm lý thuyết

Giả sử ta chạy một thuật toán một triệu lần và không lần nào vượt 100 ms. Điều đó là bằng chứng thực nghiệm hữu ích cho workload đã thử, nhưng không chứng minh xác suất vượt 100 ms bằng 0. Có thể sự kiện hiếm chưa xuất hiện trong mẫu.

Nếu các quan sát độc lập và cùng phân phối, có thể dùng thống kê để ước lượng xác suất hoặc khoảng tin cậy. Tuy nhiên, phải nêu giả định và phương pháp. Một quy tắc thực dụng là không báo p99 từ vài chục mẫu rồi xem nó như bảo đảm chắc chắn; phân vị đuôi cần số mẫu đủ lớn.

Với các quan sát độc lập, bị chặn trong đoạn \([a,b]\), bất đẳng thức Hoeffding cho trung bình mẫu:

\[
\Pr(|\overline X-\mu|\ge\varepsilon)
\le
2\exp\left(-\frac{2m\varepsilon^2}{(b-a)^2}\right).
\]

Ở đây \(m\) là số mẫu, \(\mu\) là kỳ vọng thật và \(\overline X\) là trung bình mẫu. Công thức cho thấy số mẫu lớn hơn giúp giảm xác suất sai lệch quá \(\varepsilon\), nhưng cần dữ liệu độc lập và có giới hạn đã biết. Nếu thời gian chạy có đuôi không bị chặn, không thể áp dụng trực tiếp dạng Hoeffding này.

Thực nghiệm nên được dùng để kiểm tra mô hình, ước lượng hằng số và quan sát phân phối. Chứng minh lý thuyết vẫn cần thiết nếu yêu cầu là bảo đảm cho mọi đầu vào hoặc mọi lần chạy.

## 13. Chọn loại bảo đảm phù hợp với yêu cầu

Không có một loại bảo đảm duy nhất phù hợp với mọi bài toán. Hãy bắt đầu từ điều người dùng hoặc hệ thống cần:

| Yêu cầu | Loại phân tích phù hợp | Điều cần ghi rõ |
|---|---|---|
| Không đầu vào hợp lệ nào vượt giới hạn | Cận xấu nhất | Miền đầu vào, mô hình chi phí và cận cho mọi trường hợp |
| Muốn biết chi phí điển hình theo workload | Trung bình theo đầu vào | Phân phối đầu vào |
| Thuật toán có lựa chọn ngẫu nhiên | Kỳ vọng theo thuật toán | Đầu vào cố định và phân phối lựa chọn ngẫu nhiên |
| Muốn giới hạn xác suất vượt ngưỡng | Bảo đảm xác suất cao | Ngưỡng, xác suất thất bại và phạm vi đầu vào |
| Muốn bảo đảm chi phí trên chuỗi thao tác | Phân tích khấu hao | Mọi chuỗi thao tác nào được xét và tổng chi phí |
| Muốn biết hành vi trên hệ thống đang chạy | Đo thực nghiệm | Workload, số mẫu, phân vị và điều kiện đo |

Ví dụ, hệ thống thanh toán có thời hạn phản hồi và yêu cầu độ tin cậy cao có thể cần cả cận xấu nhất cho một số bước quan trọng lẫn thống kê p99 cho vận hành. Một thuật toán tìm kiếm ngoại tuyến có thể ưu tiên thời gian trung bình nếu phân phối truy vấn đã được hiểu rõ. Một cấu trúc dữ liệu có thao tác đắt theo từng thời điểm có thể được đánh giá bằng khấu hao nếu ứng dụng thực hiện một chuỗi thao tác.

## 14. Mẫu báo cáo một kết quả trung bình có trách nhiệm

Thay vì viết:

> Thời gian trung bình của thuật toán là 10 ms, vì vậy thuật toán đáp ứng giới hạn 50 ms.

Hãy ghi:

> Trên workload được mô tả, đo \(m\) lần cho trung bình mẫu 10 ms, p50 là ... ms, p95 là ... ms và p99 là ... ms. Các phép đo được thực hiện trong điều kiện ... . Kết quả này mô tả mẫu workload đã thử; nó chưa chứng minh cận xấu nhất 50 ms cho mọi đầu vào. Để đưa ra bảo đảm xác suất hoặc bảo đảm tuyệt đối, cần thêm phân tích về phân phối hoặc cận chi phí.

Một báo cáo hoàn chỉnh nên nêu:

- Đại lượng đo và đơn vị.
- Kích thước đầu vào và workload.
- Loại trung bình hoặc kỳ vọng.
- Số mẫu và cách chọn mẫu.
- Phương sai hoặc độ lệch chuẩn nếu phù hợp.
- Các phân vị và tỷ lệ vượt ngưỡng.
- Giả định độc lập, giới hạn giá trị hoặc phân phối nếu dùng bất đẳng thức xác suất.
- Cận xấu nhất hoặc điều kiện thất bại nếu yêu cầu bảo đảm mạnh.

## 15. Những lỗi thường gặp

- **Xem trung bình là giới hạn cho mỗi lần chạy.** Một số lần chạy có thể vượt trung bình rất xa.
- **Suy ra trung vị từ kỳ vọng.** Phân phối lệch có thể khiến trung vị khác xa trung bình.
- **Bỏ qua đuôi phân phối.** Sự kiện hiếm có thể chi phối p99, SLA hoặc độ tin cậy.
- **Đồng nhất trung bình theo đầu vào với kỳ vọng theo thuật toán.** Cần xác định nguồn ngẫu nhiên.
- **Đồng nhất trung bình mẫu với kỳ vọng tổng thể.** Mẫu hữu hạn chỉ tạo ước lượng và có sai số.
- **Dùng Chernoff khi chưa chứng minh độc lập.** Cận Chernoff cần các giả định cụ thể về biến thành phần.
- **Dùng Markov như thể đó là xác suất chính xác.** Markov chỉ cho cận trên, thường có thể lỏng.
- **Xem p99 là cận tuyệt đối.** Một phần nhỏ quan sát vẫn có thể vượt p99.
- **Nhầm chi phí khấu hao với kỳ vọng xác suất.** Khấu hao phân tích tổng chi phí của chuỗi thao tác, không cần phân phối ngẫu nhiên.
- **Khẳng định độ phức tạp chỉ từ một giá trị trung bình.** Một điểm trung bình không xác định hàm tăng trưởng theo \(n\).

## 16. Tự kiểm tra

**Câu 1.** Hai thuật toán đều có thời gian trung bình 10 ms. Có thể kết luận p99 của chúng bằng nhau không?

**Đáp án:** Không. Cùng kỳ vọng có thể đi kèm các phân phối và đuôi khác nhau.

**Câu 2.** Nếu \(X\ge0\) và \(\mathbb E[X]\le10\) ms, Markov cho cận nào với ngưỡng 100 ms?

**Đáp án:** \(\Pr(X\ge100\text{ ms})\le10/100=0.1\), tức không quá 10%.

**Câu 3.** Biết kỳ vọng thời gian là \(O(n\log n)\) có chứng minh mọi lần chạy đều \(O(n\log n)\) không?

**Đáp án:** Không. Kỳ vọng lấy trung bình trên ngẫu nhiên; vẫn có thể tồn tại các lần chạy hiếm có chi phí lớn hơn.

**Câu 4.** Khi nào có thể dùng bất đẳng thức Chebyshev?

**Đáp án:** Khi biết kỳ vọng và phương sai hữu hạn của biến ngẫu nhiên; nó chặn xác suất lệch khỏi trung bình một khoảng cho trước.

**Câu 5.** Phân tích khấu hao có cần giả định đầu vào được chọn ngẫu nhiên không?

**Đáp án:** Không. Nó chứng minh cận tổng chi phí trên một chuỗi thao tác, thường áp dụng cho mọi chuỗi hợp lệ.

**Câu 6.** Một triệu lần đo không có lần nào vượt 100 ms có chứng minh mọi lần chạy tương lai dưới 100 ms không?

**Đáp án:** Không. Mẫu hữu hạn không loại trừ sự kiện hiếm; cần cận lý thuyết hoặc một bảo đảm xác suất với giả định và mức tin cậy được nêu rõ.

---

Giá trị trung bình hữu ích để tóm tắt chi phí kỳ vọng, nhưng không mô tả toàn bộ hành vi của thuật toán. Nó không tự xác định trường hợp xấu nhất, phân vị đuôi, phương sai, xác suất vượt hạn hoặc độ phức tạp theo kích thước đầu vào. Khi đưa ra kết luận, hãy nêu rõ nguồn ngẫu nhiên, phân phối, loại bảo đảm và giả định được dùng; nếu cần giới hạn đuôi, hãy bổ sung phương sai, bất đẳng thức xác suất, phân vị hoặc cận xấu nhất thích hợp.
