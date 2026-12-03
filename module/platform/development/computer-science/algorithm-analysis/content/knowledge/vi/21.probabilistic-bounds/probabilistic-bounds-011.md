# Phân biệt cận đuôi lý thuyết với phân vị đo được từ số mẫu hữu hạn

Khi đánh giá hiệu năng thuật toán, ta thường quan tâm đến những lần chạy chậm: xác suất một truy vấn mất hơn một ngưỡng thời gian, độ trễ p95 hoặc p99, hay khả năng một phép chạy vượt ngân sách. Có hai cách tiếp cận dễ bị nhầm lẫn. **Cận đuôi lý thuyết** chứng minh xác suất vượt ngưỡng không lớn hơn một giá trị dưới các giả định đã nêu. **Phân vị thực nghiệm** được tính từ một tập mẫu đo được và mô tả dữ liệu trong mẫu đó.

Hai kết quả trả lời những câu hỏi khác nhau. Cận lý thuyết là bảo đảm xác suất cho mô hình đã chứng minh; phân vị thực nghiệm là ước lượng từ một số lần quan sát hữu hạn. Một mẫu đo có p99 thấp không chứng minh rằng các lần chạy tương lai luôn nhanh như vậy. Ngược lại, một cận Markov hoặc Chernoff rất lỏng không có nghĩa hiệu năng quan sát thường xuyên đạt gần ngưỡng của cận.

Bài học này định nghĩa hàm đuôi và phân vị, trình bày một số cận xác suất phổ biến, giải thích cách tính phân vị từ mẫu, định lượng bất định do số mẫu hữu hạn và đưa ra quy trình đối chiếu kết quả đo với bảo đảm lý thuyết.

## 1. Biến ngẫu nhiên thời gian chạy và hàm phân phối

Gọi \(T\) là biến ngẫu nhiên biểu diễn thời gian chạy của một thuật toán hoặc độ trễ của một yêu cầu. Thời gian không âm:

\[
T\geq0
\]

Phân phối tích lũy (CDF) của \(T\) là:

\[
F(t)=\Pr[T\leq t]
\]

Hàm đuôi (tail probability) là:

\[
\overline F(t)=\Pr[T>t]=1-F(t)
\]

Nếu dùng ngưỡng không nghiêm ngặt, ta cũng có thể xét \(\Pr[T\geq t]\). Với biến ngẫu nhiên rời rạc có xác suất tập trung tại đúng ngưỡng, hai biểu thức này có thể khác nhau; vì vậy phải giữ nhất quán dấu \(>\) hoặc \(\geq\) trong định lý và báo cáo.

Ví dụ, \(\Pr[T>100\text{ ms}]=0{,}02\) có nghĩa khoảng 2% yêu cầu trong mô hình có độ trễ lớn hơn 100 ms. Đây là phát biểu về xác suất vượt ngưỡng, không phải phát biểu trực tiếp về thời gian trung bình.

## 2. Phân vị của phân phối

Với \(0<p<1\), phân vị mức \(p\) (population quantile) được định nghĩa bằng nghịch đảo tổng quát của CDF:

\[
q_p=\inf\{t:F(t)\geq p\}
\]

Một số cách gọi thường gặp:

- p50 là trung vị.
- p90 là phân vị 90%.
- p95 là phân vị 95%.
- p99 là phân vị 99%.

Nếu \(q_{0.95}=40\) ms, thì ít nhất 95% xác suất nằm tại hoặc dưới 40 ms theo định nghĩa phân vị; xác suất vượt ngưỡng này không quá 5%:

\[
\Pr[T>q_{0.95}]\leq0{,}05
\]

Với phân phối liên tục, không có khối xác suất tại phân vị, thường có \(F(q_p)=p\). Với phân phối rời rạc hoặc có nhiều giá trị trùng, có thể \(F(q_p)>p\).

Phân vị mô tả vị trí trong phân phối. Nó không trực tiếp cho biết độ lớn của các giá trị vượt phân vị; hai hệ thống cùng p99 có thể có độ trễ cực đại hoặc phần đuôi sau p99 rất khác nhau.

## 3. Cận đuôi lý thuyết là gì?

Cận đuôi lý thuyết có dạng:

\[
\Pr[T\geq t]\leq g(t)
\]

hoặc:

\[
\Pr[T>t]\leq g(t)
\]

Trong đó \(g(t)\) là một hàm giảm theo ngưỡng \(t\), được suy ra từ mô hình xác suất và các giả định của bài toán.

Ví dụ, nếu đã chứng minh:

\[
\Pr[T>100\text{ ms}]\leq0{,}01
\]

thì mô hình bảo đảm xác suất một lần chạy vượt 100 ms không quá 1%. Đây là bảo đảm cho phân phối được mô tả trong chứng minh, không phải kết quả rút ra từ việc đo vài nghìn lần chạy.

Một cận có thể đúng nhưng lỏng. Nếu xác suất thật chỉ là \(10^{-5}\), cận \(10^{-2}\) vẫn đúng nhưng không mô tả sát hành vi. Cận lý thuyết ưu tiên tính đúng trong mọi trường hợp thỏa giả định; độ chặt là một thuộc tính khác.

## 4. Cận Markov: chỉ cần kỳ vọng hữu hạn

Với biến ngẫu nhiên không âm \(T\) có kỳ vọng hữu hạn, bất đẳng thức Markov cho:

\[
\boxed{\Pr[T\geq t]\leq\frac{\mathbb{E}[T]}{t}}
\qquad(t>0)
\]

Giả sử thời gian chạy kỳ vọng là 10 ms. Với ngưỡng 100 ms:

\[
\Pr[T\geq100]\leq\frac{10}{100}=0{,}1
\]

Cận nói xác suất vượt hoặc chạm 100 ms không quá 10%. Nó không khẳng định xác suất thực tế bằng 10%.

Markov dùng rất ít thông tin về phân phối nên thường khá lỏng. Bất đẳng thức không cần các lần chạy độc lập; điều kiện cốt lõi là \(T\) không âm và có kỳ vọng hữu hạn.

## 5. Cận Chebyshev: dùng thêm phương sai

Nếu \(T\) có kỳ vọng \(\mu\) và phương sai hữu hạn \(\sigma^2\), Chebyshev cho:

\[
\boxed{\Pr[|T-\mu|\geq a]\leq\frac{\sigma^2}{a^2}}
\qquad(a>0)
\]

Cận này kiểm soát xác suất lệch khỏi trung bình theo cả hai phía. Với thời gian chạy, nếu quan tâm phần đuôi phía trên:

\[
\Pr[T\geq\mu+a]
\leq\Pr[|T-\mu|\geq a]
\leq\frac{\sigma^2}{a^2}
\]

Ví dụ, nếu \(\mu=10\) ms và \(\sigma=4\) ms, xác suất thời gian lệch khỏi trung bình ít nhất 20 ms bị chặn:

\[
\Pr[|T-10|\geq20]\leq\frac{16}{400}=0{,}04
\]

Do đó xác suất \(T\geq30\) ms cũng không vượt 4%. Cận Chebyshev thường cải thiện Markov khi phương sai nhỏ, nhưng vẫn có thể lỏng vì chỉ dùng hai moment đầu.

## 6. Cận Chernoff: cần cấu trúc độc lập

Cận Chernoff thường áp dụng cho tổng các biến ngẫu nhiên độc lập, chẳng hạn:

\[
X=X_1+\cdots+X_n
\]

trong đó \(X_i\) là biến Bernoulli độc lập. Đặt \(\mu=\mathbb{E}[X]\). Với \(\delta>0\), một dạng cận Chernoff là:

\[
\boxed{
\Pr[X\geq(1+\delta)\mu]
\leq
\left(\frac{e^\delta}{(1+\delta)^{1+\delta}}\right)^\mu
}
\]

Một dạng đơn giản hơn, thường dễ dùng để ước lượng, là:

\[
\Pr[X\geq(1+\delta)\mu]
\leq
\exp\left(-\frac{\mu\delta^2}{2+\delta}\right)
\]

Điều kiện độc lập là quan trọng. Không thể dùng công thức Chernoff cho một tập biến chỉ vì từng biến có kỳ vọng đã biết; cần chứng minh mức độc lập phù hợp hoặc dùng một định lý khác có giả định tương ứng.

Ví dụ, khi đếm số lần một sự kiện hiếm xảy ra trong các phép thử độc lập, Chernoff có thể cho cận đuôi giảm nhanh theo số phép thử. Trong phân tích cấu trúc dữ liệu, các biến va chạm có thể phụ thuộc; cần kiểm tra họ hàm băm cung cấp mức độc lập nào trước khi áp dụng.

## 7. Từ cận đuôi đến cận phân vị lý thuyết

Giả sử ta chứng minh được:

\[
\Pr[T>t]\leq\delta
\]

Khi đó:

\[
F(t)=\Pr[T\leq t]\geq1-\delta
\]

Theo định nghĩa phân vị:

\[
\boxed{q_{1-\delta}\leq t}
\]

Vì vậy, cận đuôi lý thuyết có thể tạo ra một cận trên cho phân vị của phân phối. Chẳng hạn, nếu xác suất vượt 100 ms không quá 1%, thì p99 không vượt 100 ms theo mô hình.

Đây là cận trên của phân vị quần thể, không phải phân vị tính từ một tập đo. Nó chỉ đúng khi biến ngẫu nhiên và các giả định trong chứng minh mô tả đúng đối tượng đang đánh giá.

## 8. Phân vị thực nghiệm từ mẫu hữu hạn

Giả sử ta đo \(N\) lần chạy và thu được:

\[
T_1,T_2,\ldots,T_N
\]

Sắp xếp tăng dần:

\[
T_{(1)}\leq T_{(2)}\leq\cdots\leq T_{(N)}
\]

Các giá trị \(T_{(i)}\) được gọi là thống kê thứ tự (order statistics).

Một quy tắc phân vị thực nghiệm phổ biến là nearest-rank:

\[
\boxed{\widehat q_p=T_{(\lceil pN\rceil)}}
\]

Ví dụ, với \(N=1000\), p95 theo nearest-rank lấy phần tử có hạng:

\[
\lceil0{,}95\cdot1000\rceil=950
\]

Giá trị ở hạng 950 là phân vị p95 thực nghiệm theo quy ước này.

Các thư viện thống kê có thể dùng cách nội suy khác nhau giữa hai hạng lân cận. Vì vậy, khi báo cáo percentile, cần ghi rõ quy tắc tính hoặc công cụ đã dùng. Với mẫu có nhiều giá trị trùng, quy tắc nội suy cũng có thể làm kết quả khác nhau.

## 9. Vì sao phân vị mẫu không phải bảo đảm lý thuyết?

Phân vị thực nghiệm phụ thuộc vào:

- Số mẫu \(N\).
- Cách chọn mẫu và mức độ đại diện cho tải thực tế.
- Tính độc lập hoặc phụ thuộc giữa các lần đo.
- Trạng thái hệ thống khi đo: cache nóng/lạnh, tải nền, tần số CPU, mạng và I/O.
- Cách xử lý timeout, lỗi và các phép đo bị loại.
- Quy tắc tính phân vị.

Nếu p99 được tính từ 100 lần chạy, hạng nearest-rank là phần tử thứ 99. Chỉ có khoảng một quan sát nằm phía trên nó. Một vài mẫu bổ sung có thể làm kết quả thay đổi đáng kể.

Nếu p99 được tính từ một triệu yêu cầu đại diện, có nhiều quan sát hơn ở phần đuôi, nhưng vẫn cần xét phụ thuộc thời gian và thay đổi tải. Một triệu phép đo liên tiếp trong cùng một trạng thái hệ thống không nhất thiết tương đương một triệu mẫu độc lập từ mọi điều kiện vận hành.

Phân vị mẫu là thống kê mô tả mẫu. Muốn suy luận về phân phối tổng thể, cần một mô hình lấy mẫu và khoảng bất định phù hợp.

## 10. Bất đẳng thức Dvoretzky–Kiefer–Wolfowitz cho CDF thực nghiệm

Gọi \(F_N(t)\) là CDF thực nghiệm:

\[
F_N(t)=\frac1N\sum_{i=1}^{N}\mathbf{1}[T_i\leq t]
\]

Nếu \(T_1,\ldots,T_N\) là các mẫu độc lập cùng phân phối từ CDF \(F\), bất đẳng thức Dvoretzky–Kiefer–Wolfowitz (DKW) cho:

\[
\boxed{
\Pr\left[\sup_t|F_N(t)-F(t)|>\varepsilon\right]
\leq2e^{-2N\varepsilon^2}
}
\]

Với xác suất tin cậy ít nhất \(1-\delta\), chọn:

\[
\boxed{
\varepsilon=
\sqrt{\frac{\ln(2/\delta)}{2N}}
}
\]

Khi đó, đồng thời với mọi ngưỡng \(t\):

\[
|F_N(t)-F(t)|\leq\varepsilon
\]

với xác suất ít nhất \(1-\delta\). Đây là một bảo đảm hữu hạn mẫu cho toàn bộ CDF, không chỉ tại một ngưỡng đã chọn trước.

DKW không yêu cầu phân phối liên tục, nhưng yêu cầu các mẫu độc lập và cùng phân phối. Nếu các lần chạy có tương quan mạnh hoặc tải thay đổi theo thời gian, không thể áp dụng trực tiếp công thức này mà không xử lý sự phụ thuộc.

## 11. Dùng DKW để tạo khoảng cho phân vị

Định nghĩa phân vị thực nghiệm theo nghịch đảo tổng quát:

\[
\widehat q_u=\inf\{t:F_N(t)\geq u\}
\]

Khi DKW bảo đảm \(\sup_t|F_N(t)-F(t)|\leq\varepsilon\), phân vị quần thể \(q_p\) nằm trong khoảng:

\[
\boxed{
\widehat q_{p-\varepsilon}
\leq q_p\leq
\widehat q_{p+\varepsilon}
}
\]

Biểu thức này áp dụng trực tiếp khi \(0<p-\varepsilon\) và \(p+\varepsilon<1\). Nếu một đầu mút ra ngoài đoạn \((0,1)\), chỉ có thể dùng cận một phía tương ứng; muốn có đầu mút hữu hạn còn lại cần thêm cận dưới hoặc cận trên đã biết của miền giá trị. Đây là một khoảng tin cậy phân phối tự do, có thể khá rộng khi \(N\) nhỏ hoặc khi \(p\) ở rất gần 1.

### Ví dụ với 10.000 mẫu

Giả sử có \(N=10.000\) phép đo độc lập cùng phân phối và muốn mức tin cậy 95%, tức \(\delta=0{,}05\). Khi đó:

\[
\begin{aligned}
\varepsilon
&=\sqrt{\frac{\ln(2/0{,}05)}{2\cdot10.000}}\\
&\approx0{,}0136
\end{aligned}
\]

Với p95, khoảng phân vị theo DKW dùng các phân vị thực nghiệm gần:

\[
\widehat q_{0{,}9364}
\quad\text{và}\quad
\widehat q_{0{,}9636}
\]

Do đó, chỉ báo cáo một giá trị p95 duy nhất sẽ che mất bất định do số mẫu hữu hạn. Khoảng DKW cho thấy mức độ không chắc chắn có thể có ngay cả khi phép đo được lấy mẫu độc lập, cùng phân phối.

## 12. Ước lượng xác suất vượt ngưỡng

Thay vì tính phân vị, có thể chọn trước ngưỡng \(t\) và đếm số lần vượt ngưỡng:

\[
K=\sum_{i=1}^{N}\mathbf{1}[T_i>t]
\]

Nếu các mẫu độc lập cùng phân phối và xác suất vượt ngưỡng là \(r=\Pr[T>t]\), thì:

\[
K\sim\operatorname{Binomial}(N,r)
\]

Ước lượng thực nghiệm tự nhiên là:

\[
\widehat r=\frac KN
\]

Ví dụ, trong 10.000 yêu cầu có 80 yêu cầu vượt 100 ms:

\[
\widehat r=\frac{80}{10.000}=0{,}008=0{,}8\%
\]

Đây là tỷ lệ vượt quan sát trong mẫu. Để suy luận về \(r\), cần thêm khoảng tin cậy nhị thức, chẳng hạn Wilson hoặc Clopper–Pearson. Chỉ nêu \(\widehat r\) mà không có số mẫu và khoảng bất định sẽ làm kết quả dễ bị diễn giải quá mức.

## 13. Không quan sát lần vượt nào không có nghĩa xác suất bằng 0

Giả sử trong \(N\) phép đo độc lập, không có lần nào vượt ngưỡng \(t\), tức \(K=0\). Xác suất quan sát không lần vượt nếu xác suất thật là \(r\):

\[
\Pr[K=0]=(1-r)^N
\]

Để tạo cận trên một phía với mức tin cậy \(1-\delta\), giải:

\[
(1-r)^N=\delta
\]

Suy ra cận trên:

\[
\boxed{r\leq1-\delta^{1/N}}
\]

Với \(\delta=0{,}05\), khi \(N\) đủ lớn:

\[
1-0{,}05^{1/N}\approx\frac{3}{N}
\]

Đây là quy tắc gần đúng thường gọi là *rule of three*. Nếu đo 1.000 lần và không thấy lần vượt nào, cận trên 95% gần đúng cho xác suất vượt vẫn là 0,3%, chứ không phải 0%.

Ví dụ này cho thấy việc không quan sát được sự kiện hiếm không chứng minh sự kiện đó không thể xảy ra. Muốn kiểm tra xác suất đuôi rất nhỏ, cần số mẫu đủ lớn hoặc một chứng minh lý thuyết.

## 14. Cần bao nhiêu mẫu để quan sát phần đuôi?

Ở phân vị \(p\), tỷ lệ mẫu kỳ vọng nằm phía trên phân vị là \(1-p\). Số mẫu đuôi kỳ vọng:

\[
N_{\mathrm{tail}}=N(1-p)
\]

Ví dụ:

| Phân vị | Tỷ lệ đuôi | Mẫu cần để có khoảng 100 quan sát đuôi kỳ vọng |
|---|---:|---:|
| p95 | 5% | 2.000 |
| p99 | 1% | 10.000 |
| p99,9 | 0,1% | 100.000 |
| p99,99 | 0,01% | 1.000.000 |

Đây chỉ là quy tắc lập kế hoạch thô. Có 100 mẫu đuôi kỳ vọng không tự động bảo đảm khoảng tin cậy hẹp; mức chính xác cần thiết phụ thuộc phân phối, độ biến động, mức tin cậy và phương pháp suy luận.

Nếu muốn ước lượng xác suất vượt ngưỡng cực nhỏ, phải dự trù số mẫu lớn hơn nhiều so với số mẫu cần cho p95. Cũng cần bảo đảm tải thử nghiệm tái tạo được các trạng thái hiếm có liên quan.

## 15. Đối chiếu cận lý thuyết và phân vị thực nghiệm

Giả sử phân tích lý thuyết chứng minh:

\[
\Pr[T>100\text{ ms}]\leq0{,}01
\]

Điều này suy ra \(q_{0.99}\leq100\) ms cho phân phối trong mô hình.

Một phép đo có thể cho p99 thực nghiệm là 35 ms. Hai kết quả không mâu thuẫn: cận 100 ms là bảo đảm trên, còn 35 ms là thống kê từ mẫu và có thể phản ánh phân phối thực tế tập trung hơn.

Nếu p99 thực nghiệm lớn hơn 100 ms, cần kiểm tra:

- Mẫu có thực sự độc lập và cùng phân phối không?
- Tải hoặc đầu vào đo có đúng giả định của chứng minh không?
- Thời gian đo có bao gồm các chi phí mà mô hình bỏ qua không?
- Có lỗi triển khai hoặc phép đo không?
- Khoảng bất định của phân vị mẫu có còn chứa giá trị phù hợp với cận lý thuyết không?

Một vi phạm quan sát không tự động bác bỏ định lý; nó có thể cho thấy giả định mô hình không phù hợp hoặc mẫu có biến động thống kê. Ngược lại, một mẫu đẹp cũng không chứng minh cận lý thuyết đúng.

## 16. Ví dụ tổng hợp: Markov và p95 đo được

Giả sử thời gian chạy \(T\) không âm và có kỳ vọng 10 ms. Markov cho:

\[
\Pr[T\geq100\text{ ms}]\leq0{,}1
\]

Do đó p90 không vượt 100 ms theo mô hình. Cận này không cho một cận p95 hữu ích vì nó chỉ kiểm soát tối đa 10% xác suất tại ngưỡng đó.

Giả sử ta đo 20.000 yêu cầu độc lập cùng phân phối và thu được p95 thực nghiệm 18 ms. Giá trị 18 ms mô tả mẫu và có thể là ước lượng tốt hơn về hành vi thường gặp. Nhưng nó không thay thế chứng minh Markov, cũng không tự chứng minh xác suất vượt 18 ms trong tổng thể không quá 5% nếu chưa xét bất định lấy mẫu.

Hai con số nên được báo cáo riêng:

- Cận lý thuyết: một bảo đảm xác suất dựa trên kỳ vọng và giả định \(T\geq0\).
- p95 thực nghiệm: một phân vị tính từ 20.000 lần đo theo quy tắc đã chọn.

Nếu cần kết luận p95 của tổng thể, bổ sung khoảng tin cậy cho phân vị, ví dụ bằng DKW khi điều kiện độc lập cùng phân phối phù hợp.

## 17. Chọn đúng công cụ cho câu hỏi

| Câu hỏi | Công cụ phù hợp | Điều kiện chính |
|---|---|---|
| Xác suất thời gian vượt \(t\) có thể lớn đến đâu nếu chỉ biết kỳ vọng? | Markov | Biến không âm, kỳ vọng hữu hạn |
| Xác suất lệch xa trung bình được chặn thế nào? | Chebyshev | Phương sai hữu hạn |
| Tổng nhiều biến độc lập có đuôi giảm nhanh không? | Chernoff | Độc lập và dạng biến phù hợp |
| p95/p99 trong mẫu đo là bao nhiêu? | Thống kê thứ tự, empirical quantile | Có dữ liệu mẫu và quy tắc tính rõ |
| CDF hoặc phân vị tổng thể bất định bao nhiêu từ mẫu iid? | DKW và khoảng phân vị | Mẫu độc lập, cùng phân phối |
| Xác suất vượt ngưỡng là bao nhiêu? | Tỷ lệ vượt và khoảng tin cậy nhị thức | Mẫu Bernoulli độc lập cùng xác suất |
| Không thấy lần vượt nào thì xác suất thật có thể lớn đến đâu? | Cận nhị thức một phía, rule of three | Mẫu độc lập cùng phân phối |

Không có một công cụ duy nhất thay thế tất cả công cụ khác. Hãy bắt đầu từ câu hỏi cần trả lời, rồi kiểm tra xem dữ liệu hoặc giả định lý thuyết có đáp ứng điều kiện của phương pháp hay không.

## 18. Những lỗi thường gặp

**Gọi p99 thực nghiệm là bảo đảm p99.** Nó là phân vị của mẫu; suy luận về tổng thể cần mô hình lấy mẫu và khoảng bất định.

**Xem cận đuôi là xác suất chính xác.** Bất đẳng thức cho một giới hạn trên, có thể lỏng.

**Dùng Markov mà quên điều kiện không âm.** Markov ở dạng nêu trong bài cần \(T\geq0\) và kỳ vọng hữu hạn.

**Dùng Chernoff cho các biến phụ thuộc.** Cần độc lập hoặc điều kiện thay thế được nêu trong định lý.

**Nói không có outlier nên xác suất đuôi bằng 0.** Với mẫu hữu hạn, rule of three cho thấy xác suất thật vẫn có thể dương.

**Báo p99 từ quá ít mẫu.** Với \(N=100\), chỉ có khoảng một quan sát phía trên p99; ước lượng rất không ổn định.

**Bỏ qua phụ thuộc giữa các lần đo.** Các yêu cầu trong cùng một đợt tải có thể chia sẻ cache, hàng đợi và trạng thái hệ thống.

**Trộn dữ liệu từ các chế độ tải khác nhau.** Phân vị chung có thể che khuất một nhóm nhỏ nhưng chậm hơn nhiều; cần báo cáo theo lớp tải khi phù hợp.

**Không nêu quy tắc tính percentile.** Nearest-rank và nội suy có thể cho kết quả khác nhau.

**So sánh cận lý thuyết với mẫu khác điều kiện.** Cận và dữ liệu phải nói về cùng biến ngẫu nhiên, cùng đơn vị, cùng phạm vi đầu vào và cùng chế độ hệ thống.

## 19. Quy trình báo cáo cận đuôi và phân vị

1. **Định nghĩa biến đo:** thời gian một thao tác, thời gian toàn chương trình, số phép toán hay độ trễ đầu cuối.
2. **Xác định đối tượng xác suất:** đầu vào ngẫu nhiên, lựa chọn ngẫu nhiên của thuật toán hay tải yêu cầu.
3. **Ghi giả định lý thuyết:** không âm, kỳ vọng, phương sai, độc lập, giới hạn giá trị và các điều kiện khác.
4. **Chọn cận phù hợp:** Markov, Chebyshev, Chernoff hoặc một định lý đuôi khác đã chứng minh.
5. **Thiết kế phép đo:** xác định số mẫu, chế độ tải, warm-up, trạng thái cache và cách xử lý timeout.
6. **Kiểm tra tính đại diện:** xem các mẫu có độc lập, cùng phân phối và phản ánh tải cần đánh giá không.
7. **Tính phân vị:** sắp xếp mẫu, nêu p và quy tắc nearest-rank hoặc nội suy.
8. **Định lượng bất định:** dùng DKW cho CDF/phân vị hoặc khoảng tin cậy nhị thức cho tỷ lệ vượt ngưỡng khi giả định phù hợp.
9. **Báo cáo cận và số đo riêng:** ghi ngưỡng, xác suất, số mẫu, mức tin cậy và giả định.
10. **Điều tra sai khác:** nếu số đo không phù hợp cận, kiểm tra mô hình, tải, phụ thuộc, cách đo và triển khai.

## 20. Bài tập tự kiểm tra

**Bài 1.** Một biến thời gian chạy không âm có kỳ vọng 12 ms. Dùng Markov để chặn xác suất thời gian chạy ít nhất 120 ms.

Đáp án:

\[
\Pr[T\geq120]\leq\frac{12}{120}=0{,}1
\]

**Bài 2.** Có 500 phép đo độc lập và không quan sát lần nào vượt ngưỡng. Cận trên một phía 95% gần đúng theo rule of three là bao nhiêu?

Đáp án:

\[
r\lesssim\frac3{500}=0{,}006=0{,}6\%
\]

**Bài 3.** Một mẫu có 2.000 lần đo. Số quan sát phía trên p99 kỳ vọng là bao nhiêu?

Đáp án:

\[
2000(1-0{,}99)=20
\]

**Bài 4.** DKW với \(N=10.000\) và mức tin cậy 95% cho \(\varepsilon\) xấp xỉ bao nhiêu?

Đáp án:

\[
\varepsilon=\sqrt{\frac{\ln40}{20.000}}\approx0{,}0136
\]

**Bài 5.** Nếu một chứng minh cho \(\Pr[T>t]\leq0{,}05\), có thể kết luận gì về phân vị?

Đáp án: Theo định nghĩa phân vị, \(q_{0.95}\leq t\) cho phân phối thỏa các giả định của chứng minh.

**Bài 6.** Một triệu mẫu không có lần vượt ngưỡng. Có thể kết luận xác suất vượt bằng 0 không?

Đáp án: Không. Với mẫu độc lập, cùng phân phối, rule of three cho cận trên 95% xấp xỉ \(3/1.000.000\), vẫn lớn hơn 0.

## 21. Kết luận

Cận đuôi lý thuyết và phân vị thực nghiệm có vai trò khác nhau. Cận đuôi như Markov, Chebyshev hoặc Chernoff chứng minh giới hạn xác suất dưới những giả định cụ thể. Phân vị thực nghiệm như p95 và p99 là thống kê tính từ mẫu hữu hạn, nên chịu ảnh hưởng của số mẫu, cách lấy mẫu và biến động ngẫu nhiên.

Với mẫu độc lập cùng phân phối, DKW định lượng sai số giữa CDF thực nghiệm và CDF tổng thể; khoảng tin cậy nhị thức và rule of three giúp diễn giải tỷ lệ vượt ngưỡng, kể cả khi không quan sát lần vượt nào. Một báo cáo hiệu năng tốt cần ghi riêng cận lý thuyết, phân vị đo được, số mẫu, khoảng bất định và giả định lấy mẫu. Không được biến một thống kê mẫu thành bảo đảm cho mọi lần chạy, cũng không nên xem một cận trên lỏng là dự đoán chính xác về hiệu năng thực tế.
