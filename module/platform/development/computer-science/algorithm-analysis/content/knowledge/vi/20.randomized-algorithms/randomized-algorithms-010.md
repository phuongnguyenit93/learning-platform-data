# Khuếch đại xác suất thành công bằng lặp độc lập

Một thuật toán ngẫu nhiên có thể đúng với xác suất cao nhưng vẫn có khả năng trả về kết quả sai. Trong nhiều bài toán, ta không cần thiết kế lại thuật toán nền tảng để giảm xác suất sai; chỉ cần chạy nhiều lần với các lựa chọn ngẫu nhiên độc lập rồi kết hợp kết quả theo một quy tắc phù hợp. Kỹ thuật đó gọi là **khuếch đại xác suất** (probability amplification).

Ý tưởng cơ bản là biến một bảo đảm thành công vừa phải thành một bảo đảm mạnh hơn. Nếu mỗi lần chạy độc lập có xác suất đúng lớn hơn \(1/2\) một khoảng cố định, kết quả bỏ phiếu đa số sẽ sai với xác suất giảm theo hàm mũ theo số lần lặp. Nếu thuật toán có lỗi một phía và ta có thể kiểm tra một câu trả lời hoặc chứng nhận, phép lặp có thể làm xác suất bỏ lỡ giảm theo lũy thừa. Với thuật toán ước lượng số, trung vị của nhiều kết quả độc lập có thể khuếch đại xác suất nằm trong khoảng sai số cho phép.

Bài học này xây dựng các công thức khuếch đại, chứng minh cận xác suất bằng bất đẳng thức Hoeffding và Chernoff, phân biệt lỗi hai phía với lỗi một phía, và phân tích tác động đến thời gian, bộ nhớ cùng cách triển khai. Nội dung thuộc phạm vi **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**: ta đánh giá tính đúng đắn, chi phí và hành vi xác suất của thuật toán theo quy mô đầu vào. Trong chương **Thuật toán ngẫu nhiên**, trọng tâm là cách tăng độ tin cậy có kiểm soát mà vẫn nêu rõ giả định độc lập và chi phí bổ sung.

## 1. Mục tiêu của khuếch đại xác suất

Gọi \(A\) là một thuật toán ngẫu nhiên giải một bài toán. Với đầu vào cố định \(x\), xác suất thành công của thuật toán được tính theo các lựa chọn ngẫu nhiên nội bộ:

\[
P(A(x)\text{ trả lời đúng})\ge p.
\]

Ta gọi \(p\) là cận dưới xác suất thành công. Nếu \(p\) gần 1, thuật toán đã đáng tin cậy. Nếu \(p\) chỉ nhỉnh hơn \(1/2\), ta có thể lặp lại và kết hợp các kết quả để đạt xác suất đúng cao hơn.

Mục tiêu thường được phát biểu bằng một tham số lỗi \(\delta\), với \(0<\delta<1\):

\[
P(\text{kết quả cuối cùng sai})\le\delta.
\]

Khi \(\delta\) càng nhỏ, bảo đảm càng mạnh. Ta cần xác định số lần lặp \(k\) đủ để đạt cận đó, rồi tính chi phí thực thi tương ứng.

### 1.1. Xác suất thành công phải được hiểu theo từng đầu vào

Một bảo đảm thuật toán thường có dạng:

\[
\forall x,\quad P(A(x)\text{ đúng})\ge p.
\]

Nghĩa là với mỗi đầu vào hợp lệ \(x\), xác suất được lấy trên ngẫu nhiên nội bộ của thuật toán và luôn có cận dưới \(p\). Đây là bảo đảm mạnh hơn phát biểu rằng xác suất đúng trung bình trên một phân phối đầu vào là \(p\).

Nếu chỉ có bảo đảm trung bình theo phân phối đầu vào, kết luận khuếch đại cũng chỉ áp dụng theo phân phối đó, trừ khi chứng minh thêm được cận cho từng đầu vào.

### 1.2. Thành công độc lập là điều kiện then chốt

Mỗi lần lặp phải sử dụng lựa chọn ngẫu nhiên mới sao cho các sự kiện thành công của các lần chạy độc lập, khi đã cố định đầu vào. Chạy lại cùng một chương trình với cùng seed, cùng luồng bit ngẫu nhiên hoặc cùng quyết định ngẫu nhiên đã được lưu không tạo ra các lần thử độc lập.

Nếu các lần chạy tương quan mạnh, lặp nhiều lần có thể không cải thiện xác suất. Chẳng hạn, nếu mọi lần chạy dùng chung một lựa chọn pivot sai, tất cả có thể cùng thất bại. Vì vậy, phải mô tả rõ nguồn ngẫu nhiên và cách khởi tạo nó.

## 2. Lặp độc lập và bỏ phiếu đa số

Giả sử một lần chạy trả lời đúng với xác suất ít nhất:

\[
p=\frac12+\varepsilon,
\qquad \varepsilon>0.
\]

Chạy thuật toán độc lập \(k\) lần trên cùng đầu vào:

\[
A_1(x),A_2(x),\ldots,A_k(x).
\]

Nếu mỗi lần trả lời một giá trị trong cùng miền đáp án và quá nửa số lần trả lời đúng, kết quả đa số sẽ đúng. Khi \(k\) lẻ, không có trường hợp hòa phiếu.

Đặt biến chỉ báo:

\[
I_i=
\begin{cases}
1,&\text{nếu lần chạy }i\text{ trả lời đúng},\\
0,&\text{nếu lần chạy }i\text{ trả lời sai}.
\end{cases}
\]

Tổng số lần chạy đúng là:

\[
X=\sum_{i=1}^{k}I_i.
\]

Vì các lần chạy độc lập và mỗi lần có xác suất đúng ít nhất \(p\), ta có:

\[
\mathbb{E}[X]\ge kp.
\]

Kết quả đa số sai chỉ có thể xảy ra nếu:

\[
X\le\frac{k}{2}.
\]

Khoảng cách giữa kỳ vọng số lần đúng và ngưỡng đa số ít nhất là:

\[
kp-\frac{k}{2}=k\left(p-\frac12\right)=k\varepsilon.
\]

Do đó, ta cần chặn xác suất tổng \(X\) lệch xuống dưới ngưỡng đa số.

## 3. Cận Hoeffding cho bỏ phiếu đa số

Với các biến độc lập \(I_i\) nhận giá trị trong đoạn \([0,1]\), bất đẳng thức Hoeffding cho biết:

\[
P\left(X-\mathbb{E}[X]\le-t\right)
\le\exp\left(-\frac{2t^2}{k}\right).
\]

Thay \(t=k\varepsilon\):

\[
\begin{aligned}
P(\text{đa số sai})
&\le P\left(X\le\frac{k}{2}\right)\\
&\le\exp\left(-\frac{2(k\varepsilon)^2}{k}\right)\\
&=\boxed{\exp(-2k\varepsilon^2)}.
\end{aligned}
\]

Vì vậy:

\[
\boxed{
P(\text{đa số sai})\le e^{-2k\varepsilon^2}.
}
\]

Cận này giảm theo hàm mũ khi \(k\) tăng. Ta không cần mọi lần chạy có cùng xác suất thành công; chỉ cần chúng độc lập và mỗi lần có xác suất đúng ít nhất \(1/2+\varepsilon\).

### 3.1. Chọn số lần lặp để đạt xác suất lỗi \(\delta\)

Muốn xác suất sai không vượt quá \(\delta\), ta yêu cầu:

\[
e^{-2k\varepsilon^2}\le\delta.
\]

Lấy logarit tự nhiên:

\[
-2k\varepsilon^2\le\ln\delta.
\]

Do \(\ln\delta<0\), suy ra:

\[
\boxed{
k\ge\frac{\ln(1/\delta)}{2\varepsilon^2}.
}
\]

Nếu cần bỏ phiếu đa số không hòa, chọn số nguyên lẻ nhỏ nhất thỏa cận:

\[
k=
\text{số lẻ nhỏ nhất không nhỏ hơn }
\frac{\ln(1/\delta)}{2\varepsilon^2}.
\]

Hệ quả:

- Nếu \(\varepsilon\) là hằng số, số lần lặp chỉ tăng theo \(O(\log(1/\delta))\).
- Nếu lợi thế \(\varepsilon\) nhỏ, số lần lặp tăng theo \(O(1/\varepsilon^2)\).
- Muốn giảm xác suất lỗi theo cấp số nhân, chỉ cần tăng số lần lặp tuyến tính theo \(\log(1/\delta)\).

## 4. Ví dụ: thuật toán cơ sở đúng với xác suất \(2/3\)

Giả sử một thuật toán Monte Carlo có xác suất đúng ít nhất:

\[
p=\frac23.
\]

Khi đó:

\[
\varepsilon=\frac23-\frac12=\frac16.
\]

Cận Hoeffding cho bỏ phiếu đa số:

\[
P(\text{sai})\le
\exp\left(-2k\left(\frac16\right)^2\right)
=e^{-k/18}.
\]

Nếu muốn xác suất sai không quá \(10^{-6}\), cần:

\[
k\ge18\ln(10^6)\approx248.68.
\]

Ta chọn \(k=249\), là số lẻ và thỏa cận. Khi đó:

\[
P(\text{sai})\le e^{-249/18}<10^{-6}.
\]

Con số 249 là số lần lặp đủ theo cận Hoeffding, không nhất thiết là số nhỏ nhất có thể đạt trong mọi thuật toán. Một phân tích đuôi nhị thức chính xác hơn có thể cho số lần lặp nhỏ hơn.

## 5. Cận nhị thức chính xác và Chernoff

Nếu mỗi lần chạy độc lập và có cùng xác suất đúng \(p\), thì:

\[
X\sim\operatorname{Binomial}(k,p).
\]

Với \(k\) lẻ, xác suất đa số sai chính xác là:

\[
P(X\le(k-1)/2)
=\sum_{j=0}^{(k-1)/2}
\binom{k}{j}p^j(1-p)^{k-j}.
\]

Đây là tổng đuôi của phân phối nhị thức. Ta có thể tính trực tiếp cho \(k\) vừa phải hoặc dùng các cận Chernoff để tránh phải cộng nhiều số hạng.

Một dạng cận Chernoff cho \(p>1/2\) là:

\[
P(X\le k/2)
\le \exp\left(-kD\left(\frac12\middle\|p\right)\right),
\]

trong đó:

\[
D(a\|p)
=a\ln\frac{a}{p}
+(1-a)\ln\frac{1-a}{1-p}
\]

là độ phân kỳ nhị phân. Với \(a=1/2\):

\[
D\left(\frac12\middle\|p\right)
=-\frac12\ln(4p(1-p)).
\]

Do đó:

\[
P(\text{đa số sai})
\le\left(2\sqrt{p(1-p)}\right)^k.
\]

Khi \(p>1/2\), ta có \(2\sqrt{p(1-p)}<1\), nên cận vẫn giảm theo hàm mũ.

Hoeffding có biểu thức đơn giản và chỉ cần cận dưới \(p\ge1/2+\varepsilon\). Chernoff có thể cho cận sắc hơn khi biết xác suất thành công cụ thể. Khi trình bày một chứng minh, phải nêu đúng phiên bản bất đẳng thức và giả định được dùng.

## 6. Lợi thế thành công nhỏ hơn \(1/6\)

Không phải thuật toán nào cũng đúng với xác suất \(2/3\). Có thuật toán chỉ nhỉnh hơn đoán ngẫu nhiên:

\[
p=\frac12+\varepsilon
\]

với \(\varepsilon\) rất nhỏ.

Ví dụ, nếu \(\varepsilon=0.01\) và muốn xác suất lỗi không quá \(0.01\), cận Hoeffding yêu cầu:

\[
k\ge\frac{\ln100}{2(0.01)^2}
\approx23025.9.
\]

Ta phải chọn số lẻ ít nhất là 23027 theo cận này. Điều đó cho thấy khuếch đại vẫn có thể thực hiện được, nhưng trở nên tốn kém khi lợi thế ban đầu quá nhỏ.

Nếu có thể cải thiện thuật toán nền tảng để tăng \(\varepsilon\), tổng chi phí có thể giảm đáng kể vì số lần lặp phụ thuộc bình phương nghịch đảo của lợi thế:

\[
k=O\left(\frac{\log(1/\delta)}{\varepsilon^2}\right).
\]

## 7. Khi xác suất thành công của các lần chạy không giống nhau

Giả sử lần chạy thứ \(i\) có xác suất đúng \(p_i\), với:

\[
p_i\ge\frac12+\varepsilon
\]

cho mọi \(i\), và các lần chạy độc lập. Khi đó:

\[
\mathbb{E}[X]=\sum_{i=1}^{k}p_i
\ge k\left(\frac12+\varepsilon\right).
\]

Hoeffding vẫn áp dụng cho tổng các biến độc lập bị chặn trong \([0,1]\), nên:

\[
P(X\le k/2)\le e^{-2k\varepsilon^2}.
\]

Như vậy, không cần các lần chạy có cùng phân phối. Cận dưới thành công phải được bảo đảm cho từng lần chạy, và sự độc lập vẫn phải được giữ.

Nếu chỉ một số lần chạy có lợi thế dương còn các lần khác có xác suất đúng thấp hơn \(1/2\), không thể dùng trực tiếp cận trên. Cần tính cận dưới cho tổng kỳ vọng và kiểm tra lại độ lệch so với ngưỡng đa số.

## 8. Lặp số lần chẵn và xử lý hòa phiếu

Khi \(k\) chẵn, đa số nghiêm ngặt có thể không xuất hiện nếu số phiếu đúng bằng số phiếu sai. Có một số cách xử lý:

- Chọn \(k\) lẻ ngay từ đầu.
- Nếu hòa, chạy thêm một lần độc lập rồi quyết định theo quy tắc đã định.
- Dùng một quy tắc phá hòa ngẫu nhiên, nhưng phải đưa xác suất hòa vào phân tích.

Chọn \(k\) lẻ thường đơn giản nhất. Không nên mặc định rằng hòa phiếu luôn được tính là thành công hoặc thất bại mà không nói rõ quy tắc kết hợp.

Nếu dùng quy tắc chạy thêm cho đến khi hết hòa, phải phân tích số lần chạy bổ sung và bảo đảm thuật toán dừng. Trong thiết kế có giới hạn thời gian, một số lần lặp lẻ cố định giúp kiểm soát chi phí dễ hơn.

## 9. Khuếch đại thuật toán có lỗi một phía

Một số thuật toán chỉ có thể sai theo một hướng. Đây là trường hợp thuận lợi vì ta có thể kết hợp kết quả bằng phép OR hoặc AND thay vì bỏ phiếu đa số.

### 9.1. Lỗi một phía kiểu RP

Với một bài toán quyết định có câu trả lời YES hoặc NO, thuật toán kiểu RP có tính chất:

- Nếu đầu vào là NO, thuật toán luôn trả lời NO.
- Nếu đầu vào là YES, thuật toán trả lời YES với xác suất ít nhất \(p\), thường lấy \(p=1/2\) làm cận chuẩn.

Chạy độc lập \(k\) lần và trả lời YES nếu có ít nhất một lần trả lời YES. Khi đầu vào là NO, không lần nào có thể trả lời YES sai, nên xác suất dương tính giả vẫn bằng 0.

Khi đầu vào là YES, thuật toán chỉ bỏ lỡ nếu cả \(k\) lần đều trả lời NO:

\[
P(\text{bỏ lỡ})
\le(1-p)^k.
\]

Nếu \(p\ge1/2\):

\[
\boxed{P(\text{bỏ lỡ})\le2^{-k}.}
\]

Muốn xác suất bỏ lỡ không quá \(\delta\), chọn:

\[
\boxed{k\ge\log_2(1/\delta).}
\]

### 9.2. Lỗi một phía kiểu coRP

Thuật toán kiểu coRP có tính chất đối xứng:

- Nếu đầu vào là YES, thuật toán luôn trả lời YES.
- Nếu đầu vào là NO, thuật toán trả lời NO với xác suất ít nhất \(p\).

Chạy độc lập \(k\) lần và trả lời NO nếu có ít nhất một lần trả lời NO. Trên đầu vào YES, kết quả NO không thể xuất hiện. Trên đầu vào NO, thuật toán chỉ trả lời sai YES nếu cả \(k\) lần đều bỏ lỡ:

\[
P(\text{sai})\le(1-p)^k.
\]

Với \(p\ge1/2\), xác suất sai không quá \(2^{-k}\).

### 9.3. Vì sao không dùng OR cho mọi thuật toán?

Nếu thuật toán có thể trả lời sai theo cả hai hướng, chỉ cần một lần chạy sai là phép OR có thể tạo ra kết quả sai. Quy tắc OR chỉ bảo toàn bảo đảm một phía khi có một loại câu trả lời không bao giờ xuất hiện sai.

Tương tự, phép AND phù hợp với hướng lỗi đối xứng của coRP. Với lỗi hai phía, bỏ phiếu đa số là quy tắc chuẩn khi mỗi lần chạy có xác suất đúng lớn hơn \(1/2\).

## 10. Thuật toán có chứng nhận kiểm tra được

Một trường hợp khác là thuật toán tạo ra một ứng viên kèm theo chứng nhận có thể kiểm tra bằng thuật toán xác định. Ví dụ:

- Một đường đi trong đồ thị có thể được kiểm tra bằng cách xác nhận hai đầu mút và từng cạnh.
- Một nhân chứng cho tính hợp lệ của cấu trúc có thể được kiểm tra bằng các điều kiện cục bộ.
- Một phép phân tích có thể tạo ra kết quả cùng chứng minh ngắn mà bộ kiểm tra xác định xác minh được.

Giả sử mỗi lần chạy tạo ứng viên đúng với xác suất ít nhất \(p\), và bộ kiểm tra:

- Chấp nhận mọi ứng viên đúng.
- Không bao giờ chấp nhận ứng viên sai.

Ta có thể chạy thuật toán, kiểm tra ứng viên và lặp lại nếu chứng nhận không hợp lệ. Xác suất cả \(k\) lần đều không tạo được ứng viên hợp lệ không vượt quá:

\[
(1-p)^k.
\]

Khi đó, xác suất thất bại sau tối đa \(k\) lần lặp giảm theo hàm mũ.

Điều kiện bộ kiểm tra không bao giờ chấp nhận ứng viên sai là thiết yếu. Nếu bộ kiểm tra cũng có lỗi, cần kết hợp xác suất lỗi của bộ kiểm tra vào chứng minh.

## 11. Khuếch đại cho thuật toán ước lượng số

Không phải đầu ra nào cũng là một nhãn YES/NO. Một thuật toán có thể ước lượng một đại lượng số \(\theta\), chẳng hạn:

- Số phần tử phân biệt trong luồng dữ liệu.
- Giá trị của một tổng hoặc xác suất.
- Kích thước một tập con hoặc một đại lượng đồ thị.
- Giá trị gần đúng của một hàm tối ưu.

Giả sử một lần chạy trả về ước lượng \(Y_i\) thỏa:

\[
P(|Y_i-\theta|\le\alpha)\ge p
\]

với \(p>1/2\). Ta chạy độc lập \(k\) lần rồi lấy trung vị:

\[
\widetilde{Y}=\operatorname{median}(Y_1,\ldots,Y_k).
\]

Nếu hơn một nửa các ước lượng nằm trong đoạn:

\[
[\theta-\alpha,\theta+\alpha],
\]

thì trung vị cũng nằm trong đoạn đó. Vì vậy, trung vị sai quá \(\alpha\) chỉ có thể xảy ra nếu ít nhất một nửa số lần chạy là ước lượng xấu.

Áp dụng cận Hoeffding:

\[
\boxed{
P(|\widetilde{Y}-\theta|>\alpha)
\le e^{-2k(p-1/2)^2}.
}
\]

Kỹ thuật trung vị khuếch đại xác suất thành công mà không cần trung bình các giá trị số. Trung bình có thể bị kéo lệch bởi một số kết quả ngoại lệ rất lớn; trung vị có tính bền vững hơn trong điều kiện hơn nửa số mẫu nằm trong khoảng tốt.

### 11.1. Điều kiện để trung vị có bảo đảm

Phải định nghĩa rõ thế nào là một ước lượng tốt. Trong ví dụ trên, ước lượng tốt là nằm trong khoảng sai số tuyệt đối \(\alpha\). Nếu dùng sai số tương đối, chẳng hạn:

\[
|Y_i-\theta|\le\alpha|\theta|,
\]

thì cần \(\theta\) và miền giá trị bảo đảm điều kiện có ý nghĩa; trường hợp \(\theta=0\) cần xử lý riêng.

Ngoài ra, các lần ước lượng phải độc lập hoặc thỏa một điều kiện phụ thuộc đủ mạnh để dùng cận xác suất tương ứng. Trung vị không tự động sửa được một nguồn sai lệch chung khiến mọi lần chạy cùng lệch về một phía.

## 12. Chọn số lần lặp cho ước lượng bằng trung vị

Nếu mỗi lần ước lượng tốt với xác suất ít nhất \(p=1/2+\varepsilon\), muốn xác suất trung vị nằm ngoài khoảng sai số không quá \(\delta\), dùng:

\[
e^{-2k\varepsilon^2}\le\delta.
\]

Do đó:

\[
\boxed{
k\ge\frac{\ln(1/\delta)}{2\varepsilon^2}.
}
\]

Ta thường chọn \(k\) lẻ để trung vị là một phần tử quan sát duy nhất, tránh phải định nghĩa trung bình của hai giá trị giữa. Với \(k\) chẵn, vẫn có thể định nghĩa trung vị là trung bình của hai phần tử giữa; nếu hơn một nửa mẫu nằm trong đoạn tốt, trung vị theo định nghĩa đó cũng nằm trong đoạn.

## 13. So sánh các quy tắc kết hợp

| Loại đầu ra và bảo đảm cơ sở | Quy tắc kết hợp | Xác suất lỗi sau \(k\) lần |
|---|---|---|
| Câu trả lời có lỗi hai phía, mỗi lần đúng ít nhất \(1/2+\varepsilon\) | Bỏ phiếu đa số | Không quá \(e^{-2k\varepsilon^2}\) |
| RP: YES có thể bị bỏ lỡ, NO không bao giờ bị nhận nhầm | OR các câu trả lời YES | Không quá \((1-p)^k\) trên đầu vào YES |
| coRP: NO có thể bị bỏ lỡ, YES không bao giờ bị nhận nhầm | Chấp nhận NO nếu có một lần trả lời NO | Không quá \((1-p)^k\) trên đầu vào NO |
| Ước lượng số, mỗi lần nằm trong khoảng sai số với xác suất trên \(1/2\) | Trung vị | Không quá \(e^{-2k(p-1/2)^2}\) |
| Ứng viên có bộ kiểm tra chính xác | Lặp đến khi có chứng nhận hợp lệ hoặc hết giới hạn | Không quá \((1-p)^k\) cho sự kiện chưa tìm được ứng viên hợp lệ |

Không thể chọn quy tắc chỉ dựa trên số lần lặp. Phải xét ý nghĩa của đầu ra, loại lỗi mà thuật toán cơ sở mắc phải và thông tin kiểm tra được.

## 14. Khuếch đại có biến thuật toán Monte Carlo thành Las Vegas không?

Không. Khuếch đại xác suất làm giảm xác suất trả lời sai hoặc bỏ lỡ, nhưng nếu thuật toán vẫn có thể trả về một đáp án sai thì nó vẫn là thuật toán Monte Carlo.

Thuật toán Las Vegas luôn trả lời đúng khi kết thúc, nhưng thời gian chạy có thể ngẫu nhiên. Một thuật toán tạo ứng viên rồi dùng bộ kiểm tra chính xác có thể trở thành Las Vegas nếu nó lặp cho đến khi tìm được ứng viên được kiểm tra hợp lệ và xác suất cuối cùng tìm được ứng viên là 1.

Nếu ta chỉ cho phép tối đa \(k\) lần chạy rồi trả về trạng thái thất bại khi chưa tìm được chứng nhận, thuật toán bị giới hạn số lần thử có xác suất không hoàn thành. Nó không tương đương với một thuật toán Las Vegas luôn kết thúc với đáp án đúng.

## 15. Tác động đến thời gian chạy

Giả sử mỗi lần chạy thuật toán cơ sở có thời gian tối đa \(T(n)\), với đầu vào kích thước \(n\). Chạy tuần tự \(k\) lần có thời gian:

\[
T_{\text{total}}(n)=O(kT(n)).
\]

Với bỏ phiếu đa số và lợi thế \(\varepsilon\):

\[
T_{\text{total}}(n,\delta)
=O\left(
T(n)\frac{\log(1/\delta)}{\varepsilon^2}
\right).
\]

Nếu \(\varepsilon\) là hằng số, chi phí tăng theo \(O(T(n)\log(1/\delta))\).

Nếu thuật toán cơ sở có thời gian kỳ vọng \(E[T(n)]\), tổng thời gian kỳ vọng của \(k\) lần chạy độc lập tuần tự là:

\[
\mathbb{E}[T_{\text{total}}]
=k\mathbb{E}[T(n)]
\]

khi mỗi lần chạy có cùng kỳ vọng và việc chạy đủ \(k\) lần luôn được thực hiện. Nếu có dừng sớm, phải tính kỳ vọng theo quy tắc dừng cụ thể.

## 16. Tác động đến bộ nhớ và khả năng chạy song song

Lặp độc lập có thể thực hiện theo hai cách:

**Chạy tuần tự:** chạy một lần, lưu kết quả, rồi chạy lần tiếp theo. Nếu có thể tái sử dụng vùng nhớ, bộ nhớ làm việc thường là \(O(S(n))\), cộng bộ nhớ nhỏ để lưu kết quả hoặc bộ đếm phiếu.

**Chạy song song:** chạy nhiều bản sao cùng lúc. Nếu mỗi bản sao cần \(S(n)\) bộ nhớ, tổng bộ nhớ có thể là \(O(kS(n))\). Thời gian tường có thể giảm nếu có đủ bộ xử lý và tài nguyên, nhưng việc đồng bộ và kết hợp kết quả vẫn tốn chi phí.

| Cách thực hiện | Thời gian lý tưởng | Bộ nhớ làm việc |
|---|---|---|
| Tuần tự | \(O(kT(n))\) | Thường \(O(S(n))\) nếu tái sử dụng |
| Song song hoàn toàn | Gần \(O(T(n))\) khi đủ tài nguyên | Có thể \(O(kS(n))\) |
| Theo lô \(b\) lần song song | Khoảng \(O(\lceil k/b\rceil T(n))\), bỏ qua chi phí điều phối | Khoảng \(O(bS(n))\) |

Đây là mô hình lý tưởng. Thời gian thực tế còn phụ thuộc số lõi, tranh chấp bộ nhớ, băng thông, chi phí khởi chạy tác vụ và việc bộ sinh số ngẫu nhiên có thể được dùng độc lập hay không.

## 17. Dùng seed ngẫu nhiên đúng cách

Để các lần chạy độc lập, cần bảo đảm các lựa chọn ngẫu nhiên không bị tái sử dụng ngoài ý muốn:

- Mỗi lần chạy nhận một luồng ngẫu nhiên riêng hoặc một trạng thái bộ sinh được tách độc lập theo cơ chế phù hợp.
- Không khởi tạo lại bộ sinh với cùng seed cố định ở đầu mỗi lần lặp.
- Nếu chạy song song, tránh cấp cùng một trạng thái bộ sinh cho nhiều worker.
- Khi cần tái lập thí nghiệm, lưu seed gốc và cách sinh seed con để có thể tái hiện từng lần chạy.

Việc dùng các seed khác nhau là cần thiết trong nhiều triển khai, nhưng chỉ khác seed không tự động chứng minh độc lập toán học. Phân tích lý thuyết thường giả định các bit ngẫu nhiên độc lập; triển khai thực tế dùng bộ sinh giả ngẫu nhiên và cần nêu mô hình hoặc chất lượng bộ sinh phù hợp.

## 18. Khuếch đại và giới hạn thời gian

Khi thuật toán cơ sở có thời gian chạy biến thiên, lặp đúng \(k\) lần có thể làm tổng thời gian khó dự đoán hơn. Cần phân biệt:

- Cận thời gian tối đa cho mỗi lần chạy.
- Thời gian kỳ vọng của mỗi lần chạy.
- Xác suất một lần chạy vượt ngưỡng thời gian.
- Xác suất kết quả cuối cùng sai.

Khuếch đại độ chính xác không tự động khuếch đại bảo đảm thời gian. Nếu một lần chạy có xác suất nhỏ bị treo hoặc mất quá nhiều thời gian, lặp nhiều lần có thể làm tăng rủi ro gặp ít nhất một lần chạy dài.

Trong hệ thống có deadline, có thể đặt giới hạn thời gian cho mỗi lần chạy và phân tích xác suất bị cắt ngắn. Tuy nhiên, nếu cắt ngắn làm thay đổi xác suất thành công của lần chạy cơ sở, phải dùng xác suất thành công mới trong công thức khuếch đại.

## 19. Khuếch đại cho thuật toán có xác suất lỗi \(\epsilon\) nhỏ

Nếu thuật toán cơ sở đã có xác suất lỗi không quá \(\epsilon\), tức xác suất đúng ít nhất \(1-\epsilon\), với \(0\le\epsilon<1/2\), ta vẫn có thể dùng bỏ phiếu đa số.

Lợi thế so với \(1/2\) là:

\[
\varepsilon'=(1-\epsilon)-\frac12
=\frac12-\epsilon.
\]

Do đó:

\[
P(\text{đa số sai})
\le\exp\left(-2k\left(\frac12-\epsilon\right)^2\right).
\]

Nếu \(\epsilon\) rất nhỏ, cận giảm nhanh. Nhưng nếu thuật toán cơ sở đã có xác suất lỗi cực thấp, số lần lặp bổ sung có thể không đáng chi phí. Cần so sánh chi phí tăng thêm với yêu cầu tin cậy của ứng dụng.

## 20. Khuếch đại khi xác suất đúng nhỏ hơn một nửa

Nếu mỗi lần chạy đúng với xác suất \(p<1/2\), bỏ phiếu đa số sẽ làm kết quả sai thường xuyên hơn nếu giữ nguyên cách diễn giải đầu ra.

Nếu biết thuật toán có xác suất đúng \(p<1/2\) trên mọi đầu vào, và việc đảo câu trả lời biến câu trả lời sai thành đúng, ta có thể đảo kết quả mỗi lần. Xác suất đúng sau đảo là:

\[
1-p>\frac12.
\]

Sau đó áp dụng khuếch đại đa số.

Không được đảo câu trả lời nếu không biết hướng thiên lệch hoặc nếu đầu ra không có phép biến đổi đơn giản biến sai thành đúng. Trước khi khuếch đại, phải xác định thuật toán có lợi thế dương theo cách kết hợp đã chọn.

## 21. Khuếch đại nhiều cấp

Đôi khi ta xây dựng một bộ khuếch đại theo nhiều vòng:

1. Chạy một nhóm nhỏ các lần độc lập và lấy đa số.
2. Xem kết quả của nhóm là một lần thử mới với xác suất đúng cao hơn.
3. Lặp nhiều nhóm độc lập rồi lấy đa số lần nữa.

Nếu mỗi nhóm có xác suất sai \(\delta_1\), và các nhóm độc lập, bỏ phiếu đa số trên \(r\) nhóm với \(\delta_1<1/2\) tiếp tục làm giảm xác suất sai.

Tuy nhiên, chia thành nhiều cấp không tự động giảm tổng số lần chạy so với một lần bỏ phiếu trên tất cả mẫu. Nó có thể hữu ích khi cần xử lý theo lô, giới hạn bộ nhớ, hoặc tạo kết quả trung gian có thể kiểm tra. Mọi cấp phải giữ được tính độc lập giữa các nhóm và cận xác suất của đầu ra nhóm.

## 22. Kết hợp kết quả nhiều hơn hai nhãn

Với bài toán có nhiều đáp án có thể, bỏ phiếu đa số vẫn có thể dùng nếu mỗi lần chạy trả về đúng cùng một đáp án với xác suất đủ lớn và tổng xác suất các đáp án sai nhỏ hơn một nửa. Nếu không, phân tích phải xét cách phiếu sai được phân bố.

Một điều kiện đủ đơn giản là:

\[
P(\text{mỗi lần trả lời đúng})\ge\frac12+\varepsilon.
\]

Khi đó, số phiếu đúng vượt một nửa với xác suất cao; nếu số phiếu đúng vượt một nửa, đáp án đúng là nhãn duy nhất có thể chiếm đa số nghiêm ngặt.

Nếu chỉ biết mỗi nhãn sai riêng lẻ có xác suất nhỏ nhưng có rất nhiều nhãn sai, phải tính tổng xác suất sai và kiểm tra quy tắc chọn đáp án. Không thể lấy cận cho từng nhãn rồi bỏ qua số lượng nhãn.

## 23. Ví dụ giả mã: bỏ phiếu đa số

Giả sử hàm cơ sở trả về một trong hai giá trị YES hoặc NO. Hàm kết hợp chạy số lần lẻ \(k\), dùng nguồn ngẫu nhiên độc lập:

~~~text
AMPLIFY-MAJORITY(x, k):
    yes_count = 0
    no_count = 0

    repeat k times:
        answer = BASE-ALGORITHM(x, fresh_randomness)
        if answer == YES:
            yes_count = yes_count + 1
        else:
            no_count = no_count + 1

    if yes_count > no_count:
        return YES
    else:
        return NO
~~~

Với \(k\) lẻ, không có hòa phiếu. Nếu thuật toán cơ sở đúng với xác suất ít nhất \(1/2+\varepsilon\) trên mọi đầu vào và các lần chạy độc lập, xác suất sai của thủ tục trên không quá \(e^{-2k\varepsilon^2}\).

Giả mã không tự chứng minh điều kiện độc lập. Việc cung cấp fresh_randomness là một phần của mô hình và phải được thực hiện đúng trong chương trình thật.

## 24. Ví dụ giả mã: khuếch đại ước lượng bằng trung vị

Giả sử hàm cơ sở trả về một ước lượng số. Một lần chạy được xem là tốt nếu sai số tuyệt đối không vượt quá \(\alpha\) với xác suất ít nhất \(p>1/2\):

~~~text
AMPLIFY-ESTIMATE(x, k):
    estimates = empty list

    repeat k times:
        y = BASE-ESTIMATOR(x, fresh_randomness)
        append y to estimates

    return MEDIAN(estimates)
~~~

Nếu hơn một nửa số ước lượng nằm trong đoạn sai số hợp lệ quanh giá trị thật, trung vị cũng nằm trong đoạn đó. Xác suất trung vị xấu được chặn bởi:

\[
e^{-2k(p-1/2)^2}.
\]

Để tránh lưu toàn bộ \(k\) ước lượng, có thể dùng thuật toán chọn phần tử giữa hoặc cấu trúc dữ liệu thích hợp. Nếu đầu ra có kích thước lớn, chi phí lưu trữ và so sánh cũng cần được tính vào bộ nhớ và thời gian.

## 25. Chọn số lần lặp trong thực tế

Một quy trình chọn \(k\) có thể gồm:

1. Xác định cận dưới xác suất thành công của một lần chạy.
2. Xác định loại lỗi: hai phía, một phía hay sai số ước lượng.
3. Chọn quy tắc kết hợp phù hợp: đa số, OR, AND, kiểm tra chứng nhận hoặc trung vị.
4. Xác định xác suất lỗi mục tiêu \(\delta\).
5. Dùng cận tương ứng để giải bất đẳng thức theo \(k\).
6. Làm tròn \(k\) theo yêu cầu, thường chọn số lẻ cho bỏ phiếu đa số.
7. Tính lại thời gian, bộ nhớ và chi phí tạo ngẫu nhiên.
8. Kiểm tra giả định độc lập và bảo đảm xác suất đúng theo từng đầu vào.

Không nên chọn \(k\) chỉ theo cảm giác như “chạy vài lần chắc đủ”. Số lần lặp phải gắn với xác suất thành công cơ sở và mục tiêu lỗi định lượng.

## 26. Bảo đảm xác suất và xác suất quan sát trong thử nghiệm

Nếu chạy thuật toán 100 lần và không quan sát thấy lỗi, điều đó không chứng minh xác suất lỗi bằng 0. Một lỗi hiếm có thể chưa xuất hiện trong mẫu.

Phân tích lý thuyết và đo thực nghiệm trả lời các câu hỏi khác nhau:

- Phân tích lý thuyết chứng minh xác suất lỗi không vượt một cận dưới giả định về thuật toán và nguồn ngẫu nhiên.
- Thử nghiệm cung cấp bằng chứng thực nghiệm trên các đầu vào và môi trường đã chạy.
- Một số lần chạy thành công không thay thế chứng minh độc lập hoặc cận xác suất.

Khi báo cáo, cần phân biệt xác suất lỗi được chứng minh, xác suất lỗi ước lượng từ dữ liệu, số lần chạy quan sát và phạm vi đầu vào đã thử.

## 27. Những giới hạn của khuếch đại

Khuếch đại là kỹ thuật mạnh nhưng không giải quyết mọi vấn đề:

- Nếu xác suất đúng cơ sở không vượt \(1/2\) và không có cách đảo hoặc kiểm tra kết quả, bỏ phiếu đa số không giúp.
- Nếu các lần chạy không độc lập, cận giảm theo hàm mũ có thể không còn đúng.
- Nếu mỗi lần chạy quá đắt, số lần lặp cần thiết có thể không khả thi.
- Nếu đầu ra không có quy tắc kết hợp có ý nghĩa, không thể tùy tiện dùng đa số.
- Nếu thuật toán có lỗi hệ thống chung, lặp lại cùng một lỗi không làm nó biến mất.
- Nếu xác suất thành công chỉ được bảo đảm trung bình theo phân phối đầu vào, không thể tự động khẳng định cận cho từng đầu vào.
- Nếu bộ kiểm tra chứng nhận có thể chấp nhận sai, phép lặp dựa trên kiểm tra không còn bảo đảm một phía như đã nêu.

Khuếch đại chỉ cải thiện xác suất theo mô hình đã xác định. Nó không thay thế việc chứng minh tính đúng đắn của thuật toán cơ sở hoặc kiểm tra điều kiện vận hành.

## 28. Các lỗi thường gặp khi phân tích khuếch đại

- **Lặp nhưng tái sử dụng cùng ngẫu nhiên.** Các lần chạy có thể không độc lập nên không áp dụng được cận nhị thức hoặc Hoeffding.
- **Dùng đa số khi xác suất đúng không vượt \(1/2\).** Cần lợi thế dương hoặc một phép đảo kết quả có cơ sở.
- **Dùng OR cho lỗi hai phía.** Một câu trả lời sai có thể khiến kết quả OR sai.
- **Nhầm xác suất có ít nhất một lần thành công với xác suất đa số đúng.** Đây là hai sự kiện khác nhau và cần quy tắc kết hợp riêng.
- **Bỏ qua trường hợp hòa.** Chọn số lẻ hoặc định nghĩa quy tắc phá hòa.
- **Không cố định đầu vào khi nói các lần chạy độc lập.** Bảo đảm phải được xét có điều kiện trên đầu vào đã cho.
- **Nhầm xác suất lỗi với thời gian chạy.** Giảm lỗi không bảo đảm giảm thời gian hoặc bộ nhớ.
- **Dùng cận Chernoff sai điều kiện.** Phải kiểm tra tính độc lập và dạng phân phối.
- **Lấy trung bình thay cho trung vị trong bài toán ước lượng có ngoại lệ lớn.** Trung bình không có cùng bảo đảm bền vững khi chỉ biết quá nửa mẫu tốt.
- **Coi thử nghiệm không gặp lỗi là chứng minh xác suất lỗi rất nhỏ.** Mẫu hữu hạn chỉ cung cấp bằng chứng thực nghiệm.
- **Không tính chi phí kết hợp.** Bỏ phiếu, sắp xếp hoặc lấy trung vị cũng tiêu tốn tài nguyên.
- **Tuyên bố xác suất lỗi bằng 0 sau hữu hạn lần lặp.** Với xác suất lỗi cơ sở dương, số lần lặp hữu hạn thường chỉ làm lỗi nhỏ đi, không triệt tiêu hoàn toàn.

## 29. Bảng tổng hợp công thức

| Tình huống | Xác suất lỗi sau \(k\) lần | Số lần lặp để lỗi không quá \(\delta\) |
|---|---|---|
| Bỏ phiếu đa số, mỗi lần đúng ít nhất \(1/2+\varepsilon\) | \(e^{-2k\varepsilon^2}\) | \(k\ge\ln(1/\delta)/(2\varepsilon^2)\) |
| RP hoặc coRP, mỗi lần phát hiện đúng phía có xác suất ít nhất \(p\) | \((1-p)^k\) | \(k\ge\ln(1/\delta)/[-\ln(1-p)]\) |
| Ước lượng, mỗi lần nằm trong khoảng sai số với xác suất ít nhất \(1/2+\varepsilon\), lấy trung vị | \(e^{-2k\varepsilon^2}\) | \(k\ge\ln(1/\delta)/(2\varepsilon^2)\) |
| Cùng xác suất đúng \(p>1/2\), \(k\) lẻ, bỏ phiếu đa số | \(\sum_{j=0}^{(k-1)/2}\binom{k}{j}p^j(1-p)^{k-j}\) | Chọn \(k\) sao cho tổng đuôi không quá \(\delta\) |

Các cận Hoeffding là cận đủ, không nhất thiết tối ưu. Khi cần số lần lặp nhỏ nhất, có thể tính tổng đuôi nhị thức chính xác nếu biết \(p\) và \(k\) phù hợp.

## 30. Bài tập tự kiểm tra

**Câu 1.** Điều kiện xác suất thành công nào cho phép dùng bỏ phiếu đa số để khuếch đại?

**Đáp án:** Mỗi lần chạy phải đúng với xác suất ít nhất \(1/2+\varepsilon\), với \(\varepsilon>0\), và các lần chạy phải độc lập khi cố định đầu vào.

**Câu 2.** Cận Hoeffding cho xác suất đa số sai là gì?

**Đáp án:** \(P(\text{sai})\le e^{-2k\varepsilon^2}\), với \(k\) lần chạy độc lập và lợi thế thành công ít nhất \(\varepsilon\) so với \(1/2\).

**Câu 3.** Muốn xác suất lỗi không quá \(\delta\), cần chọn \(k\) theo công thức nào?

**Đáp án:** \(k\ge\ln(1/\delta)/(2\varepsilon^2)\), rồi làm tròn lên và thường chọn số lẻ.

**Câu 4.** Vì sao thuật toán RP có thể dùng phép OR các kết quả?

**Đáp án:** Vì trên đầu vào NO, thuật toán không bao giờ trả lời YES sai. Trên đầu vào YES, chỉ thất bại nếu tất cả các lần chạy đều bỏ lỡ.

**Câu 5.** Vì sao trung vị khuếch đại một bộ ước lượng?

**Đáp án:** Nếu hơn một nửa các ước lượng nằm trong đoạn sai số đúng, trung vị cũng nằm trong đoạn đó. Xác suất có ít nhất một nửa mẫu xấu giảm theo cận Hoeffding.

**Câu 6.** Lặp độc lập có biến thuật toán Monte Carlo thành Las Vegas không?

**Đáp án:** Không. Nó chỉ giảm xác suất sai. Muốn có bảo đảm Las Vegas, thuật toán phải luôn trả lời đúng khi kết thúc; một bộ kiểm tra chính xác và quy tắc lặp đến khi chứng nhận hợp lệ có thể tạo bảo đảm đó nếu việc kết thúc được bảo đảm.

**Câu 7.** Nếu các lần chạy dùng cùng seed, có thể áp dụng cận khuếch đại như thông thường không?

**Đáp án:** Không thể mặc định như vậy. Dùng lại cùng seed có thể làm các lần chạy tương quan hoặc lặp lại chính xác cùng hành vi; cần ngẫu nhiên độc lập hoặc chứng minh một điều kiện phụ thuộc phù hợp.

---

Khuếch đại xác suất biến một thuật toán có lợi thế thành công ban đầu thành thuật toán đáng tin cậy hơn bằng cách lặp với ngẫu nhiên độc lập và kết hợp kết quả đúng quy tắc. Với lỗi hai phía, bỏ phiếu đa số cho cận lỗi \(e^{-2k\varepsilon^2}\); với lỗi một phía, phép OR hoặc AND phù hợp có thể làm xác suất bỏ lỡ giảm theo \((1-p)^k\); với ước lượng số, trung vị bảo toàn khoảng sai số nếu hơn một nửa mẫu là tốt. Số lần lặp cần thiết tăng theo logarit nghịch đảo của xác suất lỗi mục tiêu và bình phương nghịch đảo của lợi thế thành công. Khi áp dụng, phải kiểm tra độc lập, loại lỗi, quy tắc kết hợp, chi phí thời gian và bộ nhớ; khuếch đại là một bảo đảm xác suất theo mô hình, không phải lời hứa rằng mọi lần chạy đều đúng.
