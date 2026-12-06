# Phân biệt cận đuôi lý thuyết với phân vị đo được từ số mẫu hữu hạn

Một cận đuôi lý thuyết và một phân vị đo được từ benchmark có thể cùng nói về khả năng thuật toán chạy chậm, nhưng chúng là hai loại kết quả khác nhau. Cận đuôi là phát biểu toán học về xác suất của một biến ngẫu nhiên dưới những giả định đã nêu. Phân vị thực nghiệm được tính từ một tập hữu hạn lần chạy và chỉ ước lượng phân vị của phân bố đã sinh ra các mẫu đó. Một nghìn lần chạy không thể chứng minh rằng không tồn tại lần chạy chậm hơn; nó chỉ cung cấp bằng chứng có giới hạn về tần suất và độ lớn của các lần chạy đã quan sát.

Để đọc đúng kết quả hiệu năng, cần tách ba câu hỏi: thuật toán có bảo đảm lý thuyết nào, các lần đo đang lấy mẫu từ phân bố nào, và số mẫu hữu hạn cho phép kết luận chính xác đến đâu. Cận lý thuyết có thể bảo đảm cho mọi đầu vào hoặc một đầu vào cố định theo ngẫu nhiên nội bộ. Phân vị đo được thường chỉ mô tả workload, phần cứng, cấu hình, dữ liệu và bộ sinh số đã dùng trong thí nghiệm.

Bài học thuộc chương **Cận xác suất** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần kết hợp ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất, đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Sau bài học, người học có thể:

- Phân biệt cận đuôi lý thuyết với phân vị của một phân bố và phân vị mẫu.
- Xác định rõ phân bố đang được xét: random bits trên đầu vào cố định hay cả đầu vào lẫn random bits.
- Diễn giải đúng p50, p95, p99 và phân vị cực cao.
- Ước lượng sai số của hàm phân phối thực nghiệm bằng bất đẳng thức Dvoretzky–Kiefer–Wolfowitz (DKW).
- Dùng thống kê thứ tự và phân bố nhị thức để lập khoảng tin cậy cho phân vị.
- Hiểu vì sao không quan sát thấy sự kiện hiếm không chứng minh xác suất của nó bằng 0.
- Thiết kế benchmark với mẫu độc lập, điều kiện đo rõ ràng và cách xử lý timeout.

## 1. Biến thời gian chạy và phân bố cần đo

Gọi \(T\) là thời gian chạy của một thuật toán. Để nói về xác suất, phải xác định điều gì tạo ra tính ngẫu nhiên:

- Thuật toán ngẫu nhiên chạy trên một đầu vào \(x\) cố định: phân bố chỉ đến từ random bits, seed hoặc các lựa chọn ngẫu nhiên bên trong thuật toán.
- Thuật toán chạy trên các đầu vào được lấy từ một workload: phân bố đến từ cả đầu vào \(X\) và lựa chọn ngẫu nhiên \(R\).
- Hệ thống chạy trong môi trường thay đổi: tải máy, cache, lịch CPU, mạng, I/O và trạng thái hệ điều hành cũng có thể làm thời gian biến thiên.

Có thể viết:

\[
T=T(X,R,E)
\]

Trong đó \(X\) là đầu vào, \(R\) là ngẫu nhiên của thuật toán và \(E\) là trạng thái môi trường. Một benchmark thường chỉ lấy mẫu một phân bố cụ thể của bộ ba này. Nếu không mô tả cách lấy mẫu, con số p99 không có ý nghĩa đầy đủ.

### 1.1. Cố định đầu vào hay lấy mẫu workload?

Nếu cố định \(x\) và chạy nhiều seed, ta ước lượng phân bố:

\[
T(x,R)
\]

Đây là cách phù hợp để khảo sát biến thiên do thuật toán ngẫu nhiên trên cùng một trường hợp dữ liệu.

Nếu mỗi lần chạy dùng một đầu vào mới \(X\), ta ước lượng:

\[
T(X,R)
\]

Kết quả phụ thuộc phân bố workload. Một workload thiên về đầu vào nhỏ có thể cho p99 thấp hơn nhiều so với workload có nhiều đầu vào lớn, dù mã thuật toán không thay đổi.

Hai phép đo trả lời hai câu hỏi khác nhau. Không nên gộp chúng rồi gọi chung là “phân vị của thuật toán” nếu không nêu phân bố đầu vào.

## 2. Hàm phân phối và phân vị tổng thể

Với biến thời gian không âm \(T\), hàm phân phối tích lũy (CDF) là:

\[
F(t)=\Pr(T\leq t)
\]

Xác suất vượt ngưỡng \(t\) là:

\[
\Pr(T>t)=1-F(t)
\]

Với \(0<p<1\), định nghĩa phân vị tổng thể:

\[
Q_p=\inf\{t:F(t)\geq p\}
\]

Ví dụ:

- \(Q_{0.50}\) là trung vị.
- \(Q_{0.95}\) là p95.
- \(Q_{0.99}\) là p99.
- \(Q_{0.999}\) là p99.9.

Phân vị là thuộc tính của một phân bố. Nó không phải là giá trị lớn nhất có thể xảy ra. Một phân bố có p99 bằng 10 ms vẫn có thể có xác suất nhỏ để thời gian chạy là 100 ms hoặc lớn hơn.

Với định nghĩa trên, nếu một cận lý thuyết chứng minh:

\[
\Pr(T>g(n))\leq\delta
\]

thì:

\[
F(g(n))\geq1-\delta
\]

và do đó:

\[
\boxed{Q_{1-\delta}\leq g(n)}
\]

Đây là cách chuyển một cận đuôi thành cận cho phân vị tổng thể. Kết luận chỉ đúng dưới đúng phân bố và giả định mà cận đuôi sử dụng.

## 3. Cận đuôi lý thuyết là gì?

Một cận đuôi lý thuyết có dạng:

\[
\Pr(T>g(n))\leq\delta(n)
\]

Đây là mệnh đề về xác suất của biến cố vượt ngưỡng. Nó được chứng minh từ mô hình thuật toán và các giả định như tính độc lập, phân bố của lựa chọn ngẫu nhiên, miền giá trị hoặc cấu trúc đầu vào.

Ví dụ, nếu:

\[
\Pr(T(n)>c n\log n)\leq n^{-3}
\]

thì với phân bố đang xét, xác suất thời gian vượt \(c n\log n\) không quá \(n^{-3}\). Cận có thể đúng cho mọi đầu vào kích thước \(n\), hoặc chỉ cho một đầu vào cố định; phải đọc chính xác lượng từ trong định lý.

### 3.1. Cận đồng đều theo đầu vào

Một bảo đảm mạnh có dạng:

\[
\forall x\in\mathcal I_n:\quad
\Pr_R(T(x,R)>g(n))\leq\delta(n)
\]

Nghĩa là từng đầu vào \(x\) kích thước \(n\) đều có xác suất vượt ngưỡng không quá \(\delta(n)\), lấy xác suất theo random bits.

Nếu chỉ chứng minh:

\[
\mathbb E_{X,R}[T(X,R)]\leq\mu
\]

với \(X\) theo một workload cụ thể, thì kết quả là trung bình theo workload đó. Không thể tự suy ra cận đồng đều cho mọi đầu vào.

### 3.2. Cận lý thuyết có thể bảo thủ

Bất đẳng thức xác suất thường dùng các bước chặn trên để đơn giản hóa phép tính. Cận cuối có thể lớn hơn xác suất thực tế nhiều lần. Điều này không làm cận sai; nó chỉ có nghĩa cận không chặt.

Ngược lại, benchmark quan sát được p99 thấp không chứng minh rằng cận lý thuyết có thể giảm xuống cùng mức. Mẫu hữu hạn có thể chưa gặp các trường hợp hiếm hoặc workload bất lợi.

## 4. Phân vị thực nghiệm từ mẫu hữu hạn

Giả sử thực hiện \(m\) lần chạy và thu được:

\[
T_1,T_2,\ldots,T_m
\]

Sắp xếp các giá trị tăng dần:

\[
T_{(1)}\leq T_{(2)}\leq\cdots\leq T_{(m)}
\]

Các giá trị \(T_{(i)}\) được gọi là thống kê thứ tự (order statistics).

Một định nghĩa phân vị mẫu thường dùng là:

\[
\widehat Q_p=T_{(\lceil mp\rceil)}
\]

Các thư viện thống kê có thể dùng quy ước nội suy khác, nhất là khi \(mp\) không nguyên. Vì vậy, khi báo cáo phân vị thực nghiệm, nên ghi phương pháp tính.

### 4.1. Ví dụ p95 với 100 mẫu

Với \(m=100\), theo quy ước nearest-rank:

\[
\widehat Q_{0.95}=T_{(95)}
\]

Giá trị này là phần tử thứ 95 sau khi sắp xếp 100 lần đo. Nó không khẳng định rằng đúng 95% mọi lần chạy trong tương lai sẽ không vượt giá trị đó. Nó là ước lượng từ 100 quan sát của phân bố đang lấy mẫu.

Nếu mẫu không độc lập hoặc không đại diện cho workload, ngay cả cách diễn giải thống kê trên cũng không còn đáng tin cậy.

## 5. Sai số của hàm phân phối thực nghiệm: bất đẳng thức DKW

Đặt hàm phân phối thực nghiệm:

\[
F_m(t)=\frac1m\sum_{i=1}^{m}\mathbf 1_{\{T_i\leq t\}}
\]

Trong đó mỗi \(T_i\) là một mẫu độc lập cùng phân bố với \(T\). Bất đẳng thức Dvoretzky–Kiefer–Wolfowitz cho:

\[
\boxed{
\Pr\left(\sup_t|F_m(t)-F(t)|>\varepsilon\right)
\leq2e^{-2m\varepsilon^2}
}
\]

Với xác suất ít nhất \(1-\delta\):

\[
\sup_t|F_m(t)-F(t)|\leq
\sqrt{\frac{\ln(2/\delta)}{2m}}
\]

Đây là cận đồng thời cho mọi ngưỡng \(t\), không chỉ một ngưỡng được chọn sau khi xem dữ liệu. Nó không cần biết dạng phân bố \(F\), nhưng cần các mẫu độc lập và cùng phân bố.

### 5.1. Ví dụ sai số CDF

Giả sử có \(m=1\,000\) lần chạy độc lập và muốn mức tin cậy 95%, tức \(\delta=0,05\). DKW cho:

\[
\varepsilon=
\sqrt{\frac{\ln(40)}{2\,000}}
\approx0,043
\]

Với xác suất ít nhất 95%, sai khác tuyệt đối giữa CDF thực nghiệm và CDF tổng thể không vượt khoảng 4,3 điểm phần trăm tại mọi ngưỡng.

Điều này cho thấy 1.000 mẫu có thể hữu ích để mô tả phần giữa của phân bố, nhưng sai số 4,3 điểm phần trăm còn quá lớn nếu mục tiêu là đánh giá xác suất đuôi ở mức 0,1% hoặc 0,01%.

### 5.2. DKW và phân vị

Nếu trên một sự kiện có xác suất ít nhất \(1-\delta\):

\[
\sup_t|F_m(t)-F(t)|\leq\varepsilon
\]

thì, với \(p-\varepsilon\) và \(p+\varepsilon\) nằm trong \([0,1]\), các phân vị tổng thể thỏa quan hệ:

\[
Q_{p-\varepsilon}
\leq \widehat Q_p
\leq Q_{p+\varepsilon}
\]

theo quy ước phân vị đã nêu và xử lý thích hợp tại các điểm nhảy của CDF.

Đây là khoảng tin cậy theo xác suất tích lũy. Nó không trực tiếp cho một sai số tính bằng mili giây. Nếu mật độ xác suất quanh phân vị rất thấp, một thay đổi nhỏ về xác suất có thể tương ứng với thay đổi lớn về thời gian.

## 6. Độ bất định của phân vị và thống kê thứ tự

Một cách xây dựng khoảng tin cậy cho phân vị \(Q_p\) dùng phân bố nhị thức.

Giả sử \(T_1,\ldots,T_m\) độc lập, cùng phân bố liên tục với CDF \(F\). Tại phân vị tổng thể \(Q_p\), xác suất một mẫu không vượt \(Q_p\) bằng \(p\). Gọi:

\[
B=\#\{i:T_i\leq Q_p\}
\]

Khi đó:

\[
B\sim\operatorname{Binomial}(m,p)
\]

Ta có:

\[
\Pr(T_{(r)}\leq Q_p\leq T_{(s)})
=\Pr(r\leq B\leq s-1)
\]

Vì vậy, có thể chọn hai hạng \(r,s\) sao cho:

\[
\Pr(r\leq B\leq s-1)\geq1-\delta
\]

Khi đó:

\[
[T_{(r)},T_{(s)}]
\]

là một khoảng tin cậy ít nhất \(1-\delta\) cho phân vị \(Q_p\), với giả định liên tục và độc lập nêu trên. Các hạng có thể được tìm bằng phân vị của phân bố nhị thức.

Nếu dữ liệu có nhiều giá trị bằng nhau, cần dùng quy ước phân vị tổng thể phù hợp và cách lập khoảng tin cậy có xét khối xác suất tại điểm. Không nên áp dụng máy móc công thức liên tục khi có nhiều ties.

### 6.1. Vì sao p99 cần nhiều mẫu?

Với phân vị p99, chỉ khoảng 1% tổng thể nằm phía trên phân vị đó. Nếu lấy 100 mẫu, số mẫu kỳ vọng vượt p99 chỉ là:

\[
100\cdot0,01=1
\]

Vì vậy, ước lượng p99 từ 100 lần chạy phụ thuộc mạnh vào một vài quan sát lớn nhất. Mẫu p99 có thể gần như là mẫu cực đại, nên độ bất định lớn.

Nếu lấy 10.000 mẫu, số quan sát kỳ vọng phía trên p99 là 100. Phần đuôi được quan sát bằng nhiều điểm hơn, dù vẫn cần khoảng tin cậy để đánh giá độ chính xác.

Không có một số mẫu tối thiểu đúng cho mọi bài toán. Số mẫu cần thiết phụ thuộc mức phân vị, độ chính xác mong muốn, hình dạng phân bố và mức tin cậy.

## 7. Không thấy sự kiện hiếm không có nghĩa xác suất bằng 0

Giả sử một lần chạy có xác suất \(q\) vượt ngưỡng thời gian \(t\):

\[
q=\Pr(T>t)
\]

Thực hiện \(m\) lần chạy độc lập. Xác suất không quan sát lần vượt ngưỡng nào là:

\[
\Pr(K=0)=(1-q)^m
\]

Nếu không có lần vượt ngưỡng trong mẫu, ta chưa thể kết luận \(q=0\). Ta chỉ có thể lập cận trên cho \(q\).

### 7.1. Cận trên khi quan sát không có lần vượt ngưỡng

Muốn có mức tin cậy \(1-\delta\), chọn \(q_U\) sao cho:

\[
(1-q_U)^m=\delta
\]

Suy ra:

\[
\boxed{q_U=1-\delta^{1/m}}
\]

Nếu quan sát 0 lần vượt ngưỡng, cận trên một phía mức tin cậy \(1-\delta\) cho xác suất vượt ngưỡng là \(q_U\), theo mô hình các lần chạy độc lập cùng phân bố.

Với \(\delta=0,05\), xấp xỉ:

\[
q_U\approx\frac{3}{m}
\]

Đây là quy tắc gần đúng “3 trên m” cho trường hợp không quan sát sự kiện.

### 7.2. Ví dụ với 1.000 lần chạy

Nếu chạy 1.000 lần mà không lần nào vượt ngưỡng, cận trên 95% là:

\[
q_U=1-0,05^{1/1000}
\approx0,00299
\]

Tức dữ liệu vẫn tương thích với xác suất vượt ngưỡng gần 0,3%. Nó không đủ để khẳng định xác suất nhỏ hơn 0,01%.

Muốn cận trên 95% nhỏ hơn khoảng \(10^{-5}\), cần cỡ mẫu xấp xỉ:

\[
m\approx\frac{3}{10^{-5}}=300\,000
\]

ngay cả khi không quan sát sự kiện nào. Cận này minh họa vì sao đo một đuôi rất hiếm cần số lần chạy lớn.

## 8. Bao nhiêu mẫu để nhìn thấy phân vị cao?

Gọi \(Q_p\) là phân vị tổng thể mức \(p\), giả sử CDF liên tục tại đó. Xác suất một mẫu không vượt \(Q_p\) bằng \(p\). Xác suất tất cả \(m\) mẫu đều không vượt \(Q_p\) là:

\[
\Pr(T_{(m)}\leq Q_p)=p^m
\]

Do đó, xác suất mẫu cực đại vượt phân vị \(Q_p\) là:

\[
\Pr(T_{(m)}>Q_p)=1-p^m
\]

Muốn mẫu cực đại vượt phân vị \(p\) với xác suất ít nhất \(1-\delta\), cần:

\[
1-p^m\geq1-\delta
\]

hay:

\[
\boxed{
m\geq\frac{\ln\delta}{\ln p}
}
\]

### 8.1. Ví dụ p99 và p99.9

Với \(p=0,99\), muốn có 95% cơ hội quan sát ít nhất một mẫu vượt phân vị p99:

\[
m\geq\frac{\ln0,05}{\ln0,99}
\approx298,1
\]

Do đó cần ít nhất 299 mẫu.

Với \(p=0,999\):

\[
m\geq\frac{\ln0,05}{\ln0,999}
\approx2994,2
\]

Do đó cần ít nhất 2.995 mẫu.

Điều này chỉ bảo đảm xác suất nhìn thấy ít nhất một giá trị phía trên phân vị đó. Nó không bảo đảm ước lượng chính xác giá trị của phân vị. Muốn ước lượng ổn định, thường cần nhiều mẫu hơn đáng kể.

## 9. Ước lượng xác suất vượt một ngưỡng cố định

Nếu ngưỡng thời gian \(t\) được chọn trước, ta có thể định nghĩa:

\[
Y_i=\mathbf 1_{\{T_i>t\}}
\]

Với các lần chạy độc lập cùng phân bố:

\[
Y_i\sim\operatorname{Bernoulli}(q)
\]

Trong đó \(q=\Pr(T>t)\). Số lần vượt ngưỡng:

\[
K=\sum_{i=1}^{m}Y_i
\sim\operatorname{Binomial}(m,q)
\]

Ước lượng tự nhiên:

\[
\widehat q=\frac Km
\]

Với số mẫu lớn, có thể dùng khoảng tin cậy nhị thức như Wilson hoặc khoảng chính xác Clopper–Pearson. Với sự kiện hiếm hoặc \(K=0\), khoảng tin cậy chính xác một phía thường phù hợp hơn xấp xỉ chuẩn.

Một cận đơn giản từ Hoeffding cho biến Bernoulli là:

\[
\Pr(|\widehat q-q|\geq\varepsilon)
\leq2e^{-2m\varepsilon^2}
\]

Cận này kiểm soát sai số tuyệt đối. Nếu \(q\) rất nhỏ, sai số tuyệt đối có thể lớn hơn nhiều so với chính \(q\), nên không đủ để ước lượng tương đối chính xác xác suất hiếm.

## 10. Cận lý thuyết và phân vị thực nghiệm có thể khác nhau thế nào?

Giả sử một định lý chứng minh:

\[
\Pr(T>100\text{ ms})\leq10^{-4}
\]

Trong 1.000 lần benchmark, không lần nào vượt 100 ms. Hai kết quả không mâu thuẫn:

- Định lý nói xác suất vượt ngưỡng không quá \(10^{-4}\) theo mô hình.
- Benchmark không quan sát sự kiện vượt ngưỡng trong 1.000 mẫu.
- Với 1.000 mẫu và không có sự kiện, cận trên 95% từ dữ liệu vẫn khoảng \(0,003\), lớn hơn \(10^{-4}\).

Benchmark chưa đủ lớn để kiểm chứng trực tiếp mức đuôi \(10^{-4}\), dù dữ liệu phù hợp với định lý. Muốn kiểm tra tần suất hiếm ở mức đó bằng quan sát trực tiếp, cần hàng chục nghìn đến hàng trăm nghìn lần chạy tùy mức tin cậy và số sự kiện thực tế.

Ngược lại, nếu benchmark quan sát nhiều lần vượt ngưỡng trong một workload cụ thể, cần kiểm tra xem workload có đúng với giả định của định lý không. Có thể định lý áp dụng cho đầu vào cố định, còn benchmark thay đổi đầu vào; hoặc bộ sinh số, cài đặt, phép đo và điều kiện môi trường khác mô hình.

## 11. Cận lý thuyết thường là bảo đảm, mẫu đo là bằng chứng

| Khía cạnh | Cận đuôi lý thuyết | Phân vị thực nghiệm |
|---|---|---|
| Nguồn | Chứng minh toán học | Các lần chạy được đo |
| Đối tượng | Phân bố xác định bởi mô hình | Phân bố lấy mẫu trong benchmark |
| Phạm vi | Có thể đồng đều trên mọi đầu vào nếu định lý bảo đảm | Chỉ workload và điều kiện đã lấy mẫu |
| Sai số | Không có sai số lấy mẫu nếu chứng minh đúng giả định | Có sai số do số mẫu hữu hạn |
| Kết quả | Xác suất vượt ngưỡng không quá \(\delta\) | Ước lượng phân vị hoặc tần suất vượt |
| Giới hạn | Có thể bảo thủ, phụ thuộc giả định | Không bao quát trường hợp chưa quan sát |

Một định lý không tự bảo đảm rằng cài đặt đo được tuân theo mô hình chi phí của chứng minh. Một benchmark tốt cũng không thay thế chứng minh cho mọi đầu vào hoặc mọi seed.

## 12. Mẫu độc lập và cùng phân bố

Các công thức nhị thức, DKW và nhiều khoảng tin cậy chuẩn giả định các mẫu độc lập và cùng phân bố (i.i.d.). Trong benchmark thuật toán, giả định này có thể bị vi phạm:

- Nhiều lần chạy dùng cùng một trạng thái cache hoặc cùng dữ liệu đã được làm nóng.
- Các phép đo liên tiếp chịu cùng một đợt tải CPU hoặc I/O.
- Một lần chạy thay đổi trạng thái dùng chung ảnh hưởng lần chạy sau.
- Các seed được sinh theo cách có tương quan.
- Nhiều thao tác bên trong một lần chạy được coi nhầm là nhiều mẫu độc lập.

Nếu mục tiêu là phân vị thời gian toàn lần chạy, đơn vị mẫu nên là một lần chạy độc lập theo quy trình đã xác định. Không nên lấy hàng triệu thời gian thao tác nhỏ bên trong một lần chạy rồi xem chúng như hàng triệu lần chạy độc lập nếu chúng có phụ thuộc.

### 12.1. Khởi động nóng và thứ tự chạy

JIT, cache, bộ cấp phát, kết nối mạng và hệ thống tệp có thể làm thời gian các lần đầu khác các lần sau. Cần xác định rõ:

- Có loại bỏ các lần warm-up khỏi mẫu không?
- Hệ thống có được khởi động lại giữa các lần đo không?
- Thứ tự chạy các phiên bản có được xáo trộn không?
- Tải nền và phần cứng có ổn định không?
- Một mẫu là một lần chạy hoàn chỉnh hay một batch?

Các lựa chọn này không chỉ là chi tiết kỹ thuật; chúng xác định phân bố mà phân vị thực nghiệm đang mô tả.

## 13. Timeout và dữ liệu bị kiểm duyệt

Nếu một lần chạy bị dừng sau \(L\) giây vì timeout, ta biết:

\[
T>L
\]

Ta không biết thời gian hoàn tất thật sự. Đây là quan sát bị kiểm duyệt phải (right-censored).

Ghi timeout thành một giá trị thời gian đúng bằng \(L\) sẽ làm thấp phân vị đuôi, vì thời gian thật có thể lớn hơn nhiều. Cách báo cáo đúng là:

- Ghi trạng thái timeout riêng.
- Ghi thời điểm dừng \(L\).
- Xem quan sát là \(T>L\), không phải \(T=L\).
- Nếu cần ước lượng phân bố có kiểm duyệt, dùng phương pháp thống kê phù hợp thay vì tính phân vị thông thường trên các giá trị đã bị cắt.

Nếu nhiều lần chạy timeout, dữ liệu có thể chỉ cho biết phân vị đã vượt ngưỡng timeout. Không thể suy ra giá trị p99 chính xác từ những quan sát bị cắt mà không thêm giả định.

## 14. Chọn số mẫu theo mục tiêu

Số mẫu cần thiết phụ thuộc câu hỏi:

| Mục tiêu | Cách tiếp cận | Điều cần chú ý |
|---|---|---|
| Ước lượng trung vị | Lấy mẫu độc lập và lập khoảng tin cậy cho phân vị 0,5 | Thường cần ít mẫu hơn đuôi cực cao |
| Ước lượng p95 | Dùng thống kê thứ tự hoặc DKW | Cần đủ mẫu phía trên và dưới phân vị |
| Ước lượng p99.9 | Dùng nhiều mẫu và khoảng tin cậy theo thứ hạng | Mẫu cực đại thường chưa đủ để định lượng chính xác |
| Chặn xác suất vượt ngưỡng | Đếm số lần vượt và dùng khoảng tin cậy nhị thức | Với sự kiện hiếm, cần rất nhiều mẫu |
| Kiểm tra một cận đuôi lý thuyết | Chọn ngưỡng theo định lý rồi đo tần suất vượt | Không quan sát sự kiện không chứng minh xác suất bằng 0 |
| So sánh hai phiên bản | Dùng workload và thiết kế đo ghép cặp phù hợp | Cần xét phụ thuộc giữa các cặp đo |

Nếu muốn sai số CDF không vượt \(\varepsilon\) với xác suất ít nhất \(1-\delta\), DKW yêu cầu:

\[
2e^{-2m\varepsilon^2}\leq\delta
\]

Suy ra:

\[
\boxed{
m\geq\frac{\ln(2/\delta)}{2\varepsilon^2}
}
\]

Ví dụ, để sai số CDF không quá 0,01 với mức tin cậy 95%:

\[
m\geq\frac{\ln40}{2(0,01)^2}
\approx18\,445
\]

Đây là cận đủ phân phối-tự-do cho toàn bộ CDF và có thể bảo thủ. Nếu chỉ quan tâm một ngưỡng cố định, có thể dùng khoảng tin cậy nhị thức chuyên biệt.

## 15. So sánh hai phiên bản bằng phân vị

Giả sử cần so sánh phiên bản A và B. Không nên chỉ so sánh hai p99 mẫu rồi kết luận ngay rằng phiên bản nào tốt hơn. Cần xem:

- Hai phiên bản có chạy trên cùng workload không?
- Các lần đo có cùng phần cứng và điều kiện tải không?
- Mẫu có độc lập giữa các phiên bản không?
- Khoảng tin cậy của phân vị hoặc chênh lệch phân vị có chồng lấp đáng kể không?
- Có timeout hoặc dữ liệu bị loại bỏ không?
- Sự khác biệt có ổn định qua nhiều seed và nhiều tập đầu vào không?

Nếu cùng một tập đầu vào và có thể ghép cặp kết quả theo từng trường hợp, phân tích chênh lệch ghép cặp có thể giảm biến thiên do độ khó đầu vào. Tuy nhiên, khoảng tin cậy phải được xây dựng theo thiết kế ghép cặp; không được coi các phép đo có liên quan là mẫu độc lập.

Một báo cáo nên đưa ra số mẫu, phân vị, khoảng tin cậy, tỷ lệ timeout, workload và phương pháp đo. Chỉ nêu “p99 giảm 12%” mà không có thông tin bất định có thể gây ấn tượng chắc chắn quá mức.

## 16. Cận xác suất lý thuyết có thể kiểm chứng bằng đo đạc đến đâu?

Một cận đuôi lý thuyết thường được chứng minh cho mô hình trừu tượng:

- Mỗi phép so sánh hoặc phép cộng có chi phí quy ước.
- Random bits độc lập và có phân bố đã định.
- Đầu vào thuộc một lớp xác định.
- Không có nhiễu từ hệ điều hành, cache hoặc tải mạng.

Đo thời gian thực tế đưa thêm nhiều yếu tố. Vì vậy, để đối chiếu, nên đo đại lượng gần với đại lượng trong chứng minh, chẳng hạn số phép so sánh, số lần va chạm, số bước hoặc số lần thử. Sau đó mới đo thời gian tường để đánh giá chi phí triển khai.

Nếu định lý chặn số phép so sánh, một benchmark có thể đếm chính xác số phép so sánh và so với cận. Nếu định lý chỉ chặn kỳ vọng, cần thêm cận xác suất hoặc phân tích mẫu phù hợp để đưa ra phát biểu về đuôi.

Không nên dùng một số đo p99 để “xác nhận” một định lý cho mọi đầu vào. Đo đạc có thể phát hiện mâu thuẫn với mô hình hoặc lỗi cài đặt, nhưng không chứng minh một mệnh đề phổ quát.

## 17. Quy trình báo cáo phân vị và cận đuôi

Khi viết báo cáo hiệu năng, hãy thực hiện theo trình tự:

1. Định nghĩa biến \(T\): thời gian một thao tác, một truy vấn hay toàn lần chạy.
2. Nêu nguồn ngẫu nhiên: random bits, seed, workload hay môi trường.
3. Nêu đầu vào cố định hay phân bố workload.
4. Ghi cận lý thuyết dưới dạng \(\Pr(T>g(n))\leq\delta(n)\), nếu có.
5. Ghi số mẫu \(m\), cách tạo mẫu và điều kiện độc lập/cùng phân bố.
6. Ghi quy ước tính phân vị mẫu.
7. Đưa khoảng tin cậy hoặc cận sai số, không chỉ một điểm ước lượng.
8. Báo cáo số timeout và xử lý quan sát bị kiểm duyệt.
9. Phân biệt p99 mẫu với phân vị p99 tổng thể.
10. Nêu giới hạn suy rộng sang workload, phần cứng hoặc seed khác.

Một cách trình bày rõ:

> Trên workload W và cấu hình H, chúng tôi đo \(m\) lần chạy độc lập. Phân vị p99 mẫu là \(q\) ms theo quy ước nearest-rank. Khoảng tin cậy 95% cho phân vị được lập từ thống kê thứ tự. Kết quả mô tả phân bố thời gian trên workload và cấu hình đã nêu; nó không phải là cận xấu nhất cho mọi đầu vào.

Nếu có định lý, trình bày riêng:

> Với mọi đầu vào thuộc lớp \(\mathcal I_n\), theo random bits độc lập và đều của thuật toán, xác suất thời gian vượt \(g(n)\) không quá \(\delta(n)\).

Hai phát biểu có thể bổ trợ nhau nhưng không thay thế nhau.

## 18. Những lỗi thường gặp

- **Gọi p99 mẫu là cận lý thuyết.** p99 mẫu chỉ là thống kê từ số lần đo hữu hạn.
- **Coi mẫu cực đại là thời gian xấu nhất.** Mẫu cực đại chỉ là lần chạy lớn nhất đã quan sát.
- **Không nêu phân bố workload.** Phân vị thay đổi khi phân bố đầu vào thay đổi.
- **Dùng mẫu phụ thuộc như mẫu độc lập.** Điều này làm khoảng tin cậy quá hẹp và độ tin cậy bị phóng đại.
- **Không xét số mẫu ở đuôi cao.** Với p99.9, vài trăm mẫu gần như không đủ để mô tả phần đuôi.
- **Kết luận xác suất bằng 0 khi không quan sát sự kiện.** Với \(m\) mẫu, cận trên vẫn dương.
- **Dùng DKW mà quên điều kiện i.i.d.** DKW cần các mẫu độc lập và cùng phân bố.
- **Xem timeout là thời gian hoàn tất đúng bằng ngưỡng.** Timeout chỉ cho biết thời gian thật lớn hơn ngưỡng.
- **Đồng nhất cận lý thuyết với thời gian tường.** Mô hình phép toán và chi phí triển khai có thể khác nhau.
- **Báo phân vị mà không nêu phương pháp tính.** Các quy ước nội suy và nearest-rank có thể cho kết quả khác nhau.
- **Suy rộng từ một seed hoặc một máy.** Kết quả chỉ phản ánh điều kiện đã lấy mẫu.

## 19. Bài tập tự luyện

**Bài 1.** Một benchmark có 200 lần chạy độc lập. Theo quy ước nearest-rank, p99 mẫu lấy phần tử thứ mấy sau khi sắp xếp? Có thể xem nó là p99 tổng thể chính xác không?

**Gợi ý đáp án:** Hạng là \(\lceil200\cdot0,99\rceil=198\). Đây là p99 mẫu theo quy ước đã chọn, không phải giá trị p99 tổng thể chính xác. Cần xét độ bất định do mẫu hữu hạn và tính đại diện của workload.

**Bài 2.** Một thuật toán có 1.000 lần chạy độc lập và không quan sát lần nào vượt ngưỡng. Hãy tính cận trên 95% gần đúng cho xác suất vượt ngưỡng.

**Gợi ý đáp án:** Dùng \(q_U=1-0,05^{1/1000}\), xấp xỉ \(0,00299\), gần \(3/1000\). Không quan sát lần vượt ngưỡng không chứng minh xác suất bằng 0.

**Bài 3.** Muốn có 95% cơ hội quan sát ít nhất một mẫu vượt phân vị p99.9, cần tối thiểu khoảng bao nhiêu mẫu độc lập?

**Gợi ý đáp án:**

\[
m\geq\frac{\ln0,05}{\ln0,999}\approx2994,2
\]

Do đó cần ít nhất 2.995 mẫu. Đây chỉ là cơ hội nhìn thấy ít nhất một điểm phía trên p99.9, chưa bảo đảm ước lượng chính xác giá trị p99.9.

**Bài 4.** Một định lý cho \(\Pr(T>g(n))\leq10^{-4}\). Benchmark chạy 1.000 lần và không quan sát lần vượt ngưỡng. Hai kết quả có mâu thuẫn không?

**Gợi ý đáp án:** Không. Định lý cho cận xác suất theo mô hình. Với 1.000 mẫu và 0 sự kiện, cận trên 95% từ dữ liệu khoảng \(0,003\), lớn hơn \(10^{-4}\), nên benchmark chưa đủ lớn để kiểm tra trực tiếp mức đuôi đó. Dữ liệu không mâu thuẫn với định lý.

## Kết luận

Cận đuôi lý thuyết là phát biểu xác suất được chứng minh cho một mô hình và tập giả định xác định. Phân vị thực nghiệm là ước lượng từ mẫu hữu hạn của phân bố được tạo bởi workload, random bits và môi trường đo. DKW và khoảng tin cậy dựa trên thống kê thứ tự giúp định lượng sai số lấy mẫu; mô hình nhị thức cho thấy không quan sát sự kiện hiếm vẫn để lại một cận trên dương cho xác suất của nó. Muốn đánh giá p99 hoặc p99.9 đáng tin cậy, cần đủ mẫu ở phần đuôi, mẫu độc lập phù hợp, quy ước phân vị rõ ràng và xử lý timeout đúng cách. Báo cáo tốt luôn tách kết luận lý thuyết khỏi bằng chứng thực nghiệm và nêu chính xác phạm vi mà mỗi kết luận bao phủ.
