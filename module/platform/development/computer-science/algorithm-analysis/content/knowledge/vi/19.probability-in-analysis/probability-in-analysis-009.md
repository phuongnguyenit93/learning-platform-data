# Phân bố hình học và thời gian chờ đến thành công

Trong nhiều thuật toán ngẫu nhiên, một vòng lặp tạo ra một ứng viên, kiểm tra ứng viên đó rồi tiếp tục nếu chưa đạt yêu cầu. Nếu mỗi lần thử có xác suất thành công ổn định và các lần thử độc lập, số lần cần thực hiện cho đến thành công đầu tiên tuân theo **phân bố hình học**. Mô hình này giúp tính thời gian chạy kỳ vọng, xác suất phải chờ lâu và số lần thử đủ để đạt một mức tin cậy.

## 1. Mô hình thử Bernoulli

Một phép thử Bernoulli chỉ có hai kết quả: thành công hoặc thất bại. Gọi:

- \(p\) là xác suất thành công trong một lần thử, với \(0 < p \leq 1\).
- \(q = 1-p\) là xác suất thất bại.

Xét một chuỗi các phép thử độc lập, trong đó mỗi lần đều có cùng xác suất thành công \(p\). Ta dừng ngay khi lần thành công đầu tiên xuất hiện. Gọi \(X\) là số lần thử đã thực hiện, tính cả lần thành công.

Ví dụ, một thuật toán chọn ngẫu nhiên một phần tử rồi kiểm tra xem phần tử đó có thuộc tập mục tiêu hay không. Nếu xác suất chọn trúng ở mỗi lần là \(p\), thuật toán lấy mẫu lại sau mỗi lần thất bại và dừng khi tìm thấy phần tử phù hợp.

Điều kiện độc lập và xác suất thành công không đổi là nền tảng của phân bố hình học. Chỉ biết mỗi lần thử có xác suất thành công biên bằng \(p\) là chưa đủ để kết luận số lần chờ có phân bố này.

## 2. Định nghĩa và hai quy ước đếm

Với \(X\) là số lần thử cho đến thành công đầu tiên, ta có \(X \in \{1,2,3,\ldots\}\). Để \(X=k\), cần có \(k-1\) lần thất bại liên tiếp, sau đó là một lần thành công. Do các lần thử độc lập:

\[
P(X=k)=q^{k-1}p=(1-p)^{k-1}p,\qquad k=1,2,3,\ldots
\]

Đây là quy ước phổ biến khi phân tích số vòng lặp của thuật toán: lần thử đầu tiên được tính là một bước.

Một số tài liệu dùng biến \(G\) để đếm **số lần thất bại trước thành công đầu tiên**. Khi đó \(G=X-1\), miền giá trị là \(\{0,1,2,\ldots\}\), và:

\[
P(G=j)=q^jp,\qquad j=0,1,2,\ldots
\]

Hai biến mô tả cùng một quá trình, chỉ khác điểm bắt đầu của cách đếm. Vì vậy cần kiểm tra quy ước trước khi dùng công thức kỳ vọng; nếu đếm số lần thử thì kỳ vọng là \(1/p\), còn nếu đếm số lần thất bại thì kỳ vọng là \((1-p)/p\).

**Ví dụ.** Nếu mỗi lần thử thành công với xác suất \(p=0.2\), thì xác suất thành công ngay lần đầu là \(0.2\). Xác suất cần đúng ba lần thử là:

\[
P(X=3)=(0.8)^2(0.2)=0.128.
\]

## 3. Hàm phân phối và xác suất phải chờ lâu

Với số nguyên \(k\geq 0\), sự kiện \(X>k\) có nghĩa là cả \(k\) lần thử đầu đều thất bại. Do đó:

\[
P(X>k)=q^k=(1-p)^k.
\]

Đây là **xác suất đuôi** của thời gian chờ. Từ đó, với \(k\geq 1\), hàm phân phối tích lũy là:

\[
P(X\leq k)=1-P(X>k)=1-(1-p)^k.
\]

Với \(k\geq 1\), ta cũng có \(P(X\geq k)=q^{k-1}\), vì để cần ít nhất \(k\) lần thử thì \(k-1\) lần đầu phải thất bại.

Các công thức này trả lời hai câu hỏi khác nhau:

- \(P(X\leq k)\): xác suất thuật toán đã thành công sau không quá \(k\) lần thử.
- \(P(X>k)\): xác suất thuật toán vẫn chưa thành công sau \(k\) lần thử.

Ví dụ với \(p=0.2\), xác suất chưa thành công sau 10 lần thử là \(0.8^{10}\approx 0.1074\). Vì vậy xác suất thành công trong tối đa 10 lần thử xấp xỉ \(0.8926\).

## 4. Số lần thử kỳ vọng và phương sai

Kỳ vọng của biến hình học theo quy ước đếm số lần thử là:

\[
\begin{aligned}
E[X]
&=\sum_{k=0}^{\infty}P(X>k)\\
&=\sum_{k=0}^{\infty}q^k\\
&=\frac{1}{1-q}=\frac{1}{p}.
\end{aligned}
\]

Dòng đầu sử dụng công thức tổng đuôi cho biến nguyên không âm. Kết quả cho biết số lần thử trung bình trước khi thấy thành công đầu tiên là nghịch đảo của xác suất thành công mỗi lần.

Phương sai và độ lệch chuẩn là:

\[
\operatorname{Var}(X)=\frac{1-p}{p^2},\qquad
\sigma_X=\frac{\sqrt{1-p}}{p}.
\]

Nếu đếm số lần thất bại \(G=X-1\), thì:

\[
E[G]=\frac{1-p}{p},\qquad
\operatorname{Var}(G)=\frac{1-p}{p^2}.
\]

Khi \(p=1\), thành công xảy ra ngay lần đầu, nên \(X=1\) chắc chắn và phương sai bằng 0. Khi \(p\) tiến gần 0, số lần thử kỳ vọng và độ phân tán đều tăng mạnh. Nếu \(p=0\), quá trình không thể thành công và thời gian chờ là vô hạn.

## 5. Tính không nhớ

Phân bố hình học có tính chất **không nhớ** (memoryless): nếu đã thất bại trong \(s\) lần đầu, xác suất phải chờ thêm hơn \(t\) lần nữa vẫn bằng xác suất ban đầu phải chờ hơn \(t\) lần.

Với \(0<p<1\) và các số nguyên không âm \(s,t\):

\[
\begin{aligned}
P(X>s+t\mid X>s)
&=\frac{P(X>s+t)}{P(X>s)}\\
&=\frac{q^{s+t}}{q^s}\\
&=q^t\\
&=P(X>t).
\end{aligned}
\]

Nói cách khác, sau mỗi lần thất bại, quá trình thử độc lập bắt đầu lại với cùng xác suất thành công \(p\). Số lần đã chờ không làm thay đổi phân phối của thời gian chờ còn lại. Vì vậy, ngay cả khi thuật toán đã thất bại nhiều vòng, số lần thử bổ sung kỳ vọng vẫn là \(1/p\).

Tính chất này phù hợp với các thuật toán có vòng lặp thử lại, chẳng hạn lấy mẫu ngẫu nhiên đến khi tìm được ứng viên hợp lệ. Nó không có nghĩa mọi hệ thống có thời gian chờ đều không nhớ; nếu xác suất thành công thay đổi theo số lần đã chờ, tính chất này thường không còn đúng.

## 6. Cận xác suất và số lần thử để đạt độ tin cậy

Kỳ vọng mô tả mức trung bình, nhưng không bảo đảm thuật toán sẽ kết thúc sau đúng \(1/p\) lần thử. Để kiểm soát khả năng chờ lâu, ta dùng xác suất đuôi:

\[
P(X>k)=(1-p)^k\leq e^{-pk}.
\]

Bất đẳng thức xuất phát từ \(\ln(1-p)\leq -p\) với \(0\leq p<1\). Do đó, với \(0<\delta<1\), để xác suất chưa thành công không vượt quá \(\delta\), một điều kiện đủ là:

\[
k\geq \frac{\ln(1/\delta)}{p}.
\]

Với \(0<p<1\) và \(0<\delta<1\), số nguyên lần thử nhỏ nhất để đạt xác suất thành công ít nhất \(1-\delta\) được tính chính xác bằng:

\[
k_{\min}=\left\lceil\frac{\ln\delta}{\ln(1-p)}\right\rceil.
\]

**Ví dụ.** Với \(p=0.2\), số lần thử kỳ vọng là 5. Tuy nhiên, để xác suất thành công đạt ít nhất 95%, cần:

\[
k_{\min}=\left\lceil\frac{\ln(0.05)}{\ln(0.8)}\right\rceil=14.
\]

Sau 14 lần thử, xác suất thành công ít nhất một lần xấp xỉ \(1-0.8^{14}=0.956\). Ví dụ này cho thấy mức trung bình và số bước cần để đạt một độ tin cậy cao là hai đại lượng khác nhau.

## 7. Ứng dụng trong phân tích thuật toán

Giả sử mỗi vòng lặp của một thuật toán ngẫu nhiên thành công độc lập với xác suất \(p(n)\), trong đó \(n\) là kích thước đầu vào. Nếu \(X\) là số vòng lặp đến thành công đầu tiên thì:

\[
E[X]=\frac{1}{p(n)}.
\]

Nếu mỗi vòng lặp có chi phí \(\Theta(f(n))\), không phụ thuộc vào kết quả thành công hay thất bại, thì thời gian chạy kỳ vọng là:

\[
E[T(n)]=\Theta\left(\frac{f(n)}{p(n)}\right).
\]

Nếu chỉ biết chi phí mỗi vòng lặp không vượt quá \(O(f(n))\), ta có cận trên \(E[T(n)]=O(f(n)/p(n))\). Cần nêu rõ giả thiết về chi phí mỗi lần thử khi chuyển từ số lần thử sang thời gian chạy.

### Ví dụ: lấy mẫu một phần tử thuộc tập mục tiêu

Một mảng có \(n\) phần tử, trong đó có \(r\) phần tử thỏa mãn điều kiện. Thuật toán chọn độc lập một vị trí đồng xác suất ở mỗi lần thử, kiểm tra phần tử tại vị trí đó và dừng khi tìm được phần tử phù hợp.

Xác suất thành công mỗi lần là:

\[
p=\frac{r}{n}.
\]

Số lần chọn kỳ vọng là:

\[
E[X]=\frac{1}{p}=\frac{n}{r}.
\]

Nếu mỗi lần chọn và kiểm tra mất thời gian hằng số, thời gian chạy kỳ vọng là \(\Theta(n/r)\). Khi chỉ có một phần tử phù hợp, thuật toán cần trung bình \(n\) lần chọn. Khi có nhiều phần tử phù hợp hơn, xác suất thành công tăng và thời gian chờ kỳ vọng giảm.

### Ví dụ: vòng lặp tạo ứng viên ngẫu nhiên

Một thuật toán có thể lặp lại quy trình sau:

~~~text
repeat
    candidate = generate_random_candidate()
    valid = check(candidate)
until valid
return candidate
~~~

Nếu mỗi ứng viên được tạo độc lập và xác suất hợp lệ của mỗi ứng viên ít nhất \(p\), xác suất chưa có ứng viên hợp lệ sau \(k\) vòng không vượt quá \((1-p)^k\). Vì vậy số vòng lặp kỳ vọng không vượt quá \(1/p\). Khi chi phí tạo và kiểm tra một ứng viên bị chặn trên bởi \(c(n)\), thời gian chạy kỳ vọng không vượt quá \(c(n)/p\). Cận này cần một bảo đảm xác suất đúng cho mọi trạng thái đầu vào đang xét; không thể chỉ lấy xác suất quan sát được trong một vài lần chạy thử.

## 8. Khi xác suất thành công thay đổi hoặc các lần thử phụ thuộc nhau

Không phải mọi thuật toán thử lại đều có xác suất thành công cố định. Nếu lần thử thứ \(i\) có xác suất thành công \(p_i\) và các lần thử độc lập, thì xác suất thất bại trong \(k\) lần đầu là:

\[
P(X>k)=\prod_{i=1}^{k}(1-p_i).
\]

Khi đó, kỳ vọng có thể được tính từ tổng đuôi:

\[
E[X]=\sum_{k=0}^{\infty}\prod_{i=1}^{k}(1-p_i),
\]

trong đó tích với \(k=0\) được quy ước bằng 1. Công thức \(E[X]=1/p\) chỉ áp dụng trực tiếp khi mọi \(p_i\) bằng cùng một giá trị \(p\).

Trong một số phân tích, các lần thử không độc lập nhưng ta vẫn có thể dùng một cận. Nếu với mọi lần thử, xác suất thành công có điều kiện sau tất cả thất bại trước đó luôn ít nhất là \(p_{\min}>0\), thì:

\[
P(X>k)\leq (1-p_{\min})^k,
\qquad E[X]\leq \frac{1}{p_{\min}}.
\]

Điều kiện xác suất có điều kiện này mạnh hơn việc mỗi lần thử riêng lẻ có xác suất thành công biên ít nhất \(p_{\min}\). Chẳng hạn, nếu thuật toán dùng lại cùng một số ngẫu nhiên và kết quả các lần thử hoàn toàn phụ thuộc nhau, một lần thất bại có thể khiến mọi lần sau cũng thất bại. Khi đó, xác suất thành công biên của từng lần không đủ để suy ra cận hình học.

## 9. Cách dùng mô hình khi phân tích

Khi gặp một thuật toán lặp đến khi thành công, có thể tiến hành theo trình tự sau:

1. Xác định chính xác một lần thử và điều kiện được xem là thành công.
2. Tìm xác suất thành công \(p\), đồng thời kiểm tra tính độc lập và việc xác suất có giữ nguyên qua các lần thử hay không.
3. Chọn biến đếm rõ ràng: số lần thử \(X\) bắt đầu từ 1, hay số lần thất bại \(G\) bắt đầu từ 0.
4. Dùng \(E[X]=1/p\) để tính số lần thử trung bình; dùng \(P(X>k)=(1-p)^k\) hoặc cận mũ để đánh giá thời gian chờ dài.
5. Nhân với chi phí mỗi lần thử khi chuyển sang thời gian chạy, và nêu rõ giả thiết về chi phí đó.
6. Nếu xác suất thay đổi hoặc các lần thử phụ thuộc, xây dựng xác suất thất bại có điều kiện thay vì áp dụng máy móc công thức hình học.

Phân bố hình học nối một xác suất thành công ở mỗi vòng với cả thời gian chờ trung bình lẫn xác suất chưa kết thúc sau một số vòng nhất định. Trong phân tích thuật toán, nó đặc biệt hữu ích để đánh giá vòng lặp thử lại, lấy mẫu ngẫu nhiên và các thủ tục luôn kiểm tra kết quả trước khi dừng.
