# Đổi mức bảo đảm bằng số lần lặp hoặc tham số nội tại

Nhiều thuật toán ngẫu nhiên chỉ đạt một mức bảo đảm xác suất nhất định trong một lần chạy. Chẳng hạn, một lần chạy có thể trả lời sai với xác suất không quá \(1/3\), bỏ sót một đối tượng với xác suất \(e^{-\alpha s}\), hoặc tạo ra một kết quả không đạt yêu cầu với xác suất giảm theo số mẫu.

Ta có thể tăng độ tin cậy bằng hai cách thường gặp:

- **Lặp độc lập:** chạy lại thuật toán với các lựa chọn ngẫu nhiên độc lập rồi kết hợp kết quả.
- **Điều chỉnh tham số nội tại:** tăng số mẫu, số vòng, số hàm băm, kích thước mẫu hoặc một tham số khác làm giảm xác suất thất bại.

Nếu xác suất lỗi giảm theo hàm mũ, thường chỉ cần số lần lặp hoặc tham số tăng theo \(\log(1/\delta)\) để đưa lỗi xuống mức mục tiêu \(\delta\). Đổi lại, thời gian, số phép truy vấn hoặc bộ nhớ có thể tăng. Phân tích cần chỉ rõ xác suất lỗi ban đầu, giả định độc lập, quy tắc kết hợp kết quả và chi phí của mức bảo đảm mới.

## 1. Mức bảo đảm xác suất

Một thuật toán ngẫu nhiên có thể được mô tả bằng xác suất thành công hoặc xác suất thất bại.

Với một đầu vào cố định \(x\), gọi \(R\) là các lựa chọn ngẫu nhiên của thuật toán. Nếu thuật toán trả lời đúng với xác suất ít nhất \(1-\delta\), ta viết:

\[
P_R(A(x,R)\text{ đúng})\geq1-\delta
\]

Tương đương, xác suất thất bại thỏa:

\[
P_R(A(x,R)\text{ sai})\leq\delta
\]

Trong đó \(\delta\) là mức lỗi (*error probability*). Giá trị \(\delta\) càng nhỏ thì bảo đảm càng mạnh.

Cần nêu rõ xác suất đang xét theo nguồn ngẫu nhiên nào:

- Ngẫu nhiên nội tại của thuật toán trên một đầu vào cố định.
- Phân phối đầu vào nếu đầu vào cũng được lấy ngẫu nhiên.
- Cả đầu vào và lựa chọn ngẫu nhiên của thuật toán.

Trong phần lớn phân tích khuếch đại bảo đảm, ta cố định đầu vào hợp lệ rồi chỉ lấy xác suất theo các bit ngẫu nhiên của thuật toán. Khi đó, cận phải đúng với từng đầu vào cố định trong phạm vi bài toán.

### Mục tiêu khuếch đại

Giả sử một lần chạy có xác suất lỗi không quá \(p\), với \(p<1\). Ta muốn giảm xác suất lỗi xuống một ngưỡng \(\delta\), thường rất nhỏ:

\[
P(\text{lỗi sau khuếch đại})\leq\delta
\]

Câu hỏi là cần chạy bao nhiêu lần hoặc tăng tham số nội tại đến mức nào để đạt ngưỡng đó, và chi phí tăng ra sao?

## 2. Lặp độc lập và xác suất tất cả lần đều thất bại

Giả sử mỗi lần chạy có xác suất thất bại không quá \(p\), với \(0<p<1\), và các lần chạy dùng nguồn ngẫu nhiên độc lập. Nếu kết quả kết hợp chỉ thất bại khi **tất cả** \(k\) lần đều thất bại, thì:

\[
P(\text{tất cả }k\text{ lần thất bại})
\leq p^k
\]

Muốn xác suất này không vượt quá \(\delta\), ta yêu cầu:

\[
p^k\leq\delta
\]

Lấy logarit:

\[
k\ln p\leq\ln\delta
\]

Vì \(\ln p<0\), đổi chiều bất đẳng thức khi chia:

\[
\boxed{
k\geq\frac{\ln(1/\delta)}{\ln(1/p)}
}
\]

Do số lần chạy là số nguyên, ta lấy trần của vế phải.

Công thức này áp dụng khi cách kết hợp thực sự chỉ sai nếu mọi lần đều thất bại, ví dụ thuật toán có thể kiểm tra một chứng cứ và chấp nhận ngay khi tìm được chứng cứ hợp lệ. Nó không tự động áp dụng cho mọi cách lặp.

### Ví dụ

Một thuật toán tìm một chứng cứ hợp lệ có xác suất tìm được ít nhất \(2/3\) trong mỗi lần chạy. Nếu các lần chạy độc lập và chứng cứ được kiểm tra chính xác, xác suất không tìm thấy chứng cứ sau \(k\) lần không vượt quá:

\[
\left(\frac13\right)^k
\]

Muốn xác suất bỏ sót nhỏ hơn \(10^{-6}\), cần:

\[
\left(\frac13\right)^k\leq10^{-6}
\]

Suy ra:

\[
k\geq\frac{\ln(10^6)}{\ln3}\approx12.58
\]

Chạy 13 lần độc lập là đủ theo cận này. Nếu mỗi lần tốn \(T(n)\), tổng công việc tối đa theo số lần chạy là \(13T(n)\).

## 3. Khuếch đại thuật toán có lỗi một phía

Thuật toán Monte Carlo có lỗi một phía (*one-sided error*) chỉ có thể sai theo một hướng. Cách kết hợp kết quả phụ thuộc hướng lỗi.

Giả sử bài toán quyết định có hai câu trả lời YES và NO.

### Chỉ có thể báo YES sai

Thuật toán có tính chất:

- Nếu đáp án thật là YES, thuật toán luôn trả YES.
- Nếu đáp án thật là NO, thuật toán có thể trả YES nhầm với xác suất không quá \(p\).

Để giảm lỗi, chạy \(k\) lần độc lập và trả YES chỉ khi **tất cả** lần đều trả YES.

- Với đầu vào YES, mọi lần đều trả YES, nên kết quả kết hợp luôn đúng.
- Với đầu vào NO, muốn trả YES nhầm thì cả \(k\) lần đều phải sai.

Do đó:

\[
P(\text{false positive sau }k\text{ lần})\leq p^k
\]

### Chỉ có thể báo NO sai

Thuật toán có tính chất:

- Nếu đáp án thật là NO, thuật toán luôn trả NO.
- Nếu đáp án thật là YES, thuật toán có thể trả NO nhầm với xác suất không quá \(p\).

Lần này, trả YES nếu **ít nhất một** lần chạy trả YES.

- Với đầu vào NO, mọi lần đều trả NO, nên kết quả kết hợp luôn đúng.
- Với đầu vào YES, muốn trả NO nhầm thì cả \(k\) lần đều phải bỏ sót.

Vì vậy:

\[
P(\text{false negative sau }k\text{ lần})\leq p^k
\]

### Bảng chọn phép kết hợp

| Hướng lỗi của một lần chạy | Quy tắc kết hợp | Xác suất lỗi còn lại |
|---|---|---:|
| Có thể báo YES sai, không bao giờ bỏ sót YES | Chỉ trả YES nếu mọi lần đều YES | \(\leq p^k\) |
| Có thể báo NO sai, không bao giờ báo YES nhầm | Trả YES nếu có ít nhất một lần YES | \(\leq p^k\) |

Không nên dùng OR hoặc AND tùy ý. Cần kiểm tra quy tắc kết hợp có giữ nguyên phía trả lời luôn đúng hay không.

## 4. Lặp đa số cho thuật toán có lỗi hai phía

Với thuật toán có thể trả lời sai theo cả hai hướng, ta thường chạy độc lập \(k\) lần rồi lấy **đa số**.

Giả sử mỗi lần chạy độc lập và xác suất đúng ít nhất:

\[
p_{\text{correct}}=\frac12+\gamma
\]

với \(\gamma>0\). Gọi \(X_i=1\) nếu lần chạy thứ \(i\) đúng và \(X_i=0\) nếu sai. Khi đó:

\[
\mathbb{E}[X_i]\geq\frac12+\gamma
\]

Tổng số lần trả lời đúng là:

\[
S=\sum_{i=1}^{k}X_i
\]

Đa số sai khi \(S\leq k/2\). Đây là sự kiện tổng số câu trả lời đúng lệch xuống dưới kỳ vọng ít nhất \(k\gamma\).

Theo bất đẳng thức Hoeffding:

\[
P\left(S\leq\frac{k}{2}\right)
\leq e^{-2k\gamma^2}
\]

Vì vậy:

\[
\boxed{
P(\text{đa số sai})\leq e^{-2k\gamma^2}
}
\]

Muốn lỗi không vượt quá \(\delta\), chỉ cần chọn:

\[
e^{-2k\gamma^2}\leq\delta
\]

hay:

\[
\boxed{
k\geq\frac{\ln(1/\delta)}{2\gamma^2}
}
\]

Nếu dùng đa số và muốn tránh hòa, thường chọn \(k\) là số lẻ gần nhất không nhỏ hơn cận tính được.

### Ví dụ với xác suất đúng 2/3

Mỗi lần chạy đúng với xác suất ít nhất \(2/3\), nên:

\[
\gamma=\frac23-\frac12=\frac16
\]

Cận Hoeffding cho:

\[
P(\text{đa số sai})
\leq e^{-2k(1/6)^2}
=e^{-k/18}
\]

Muốn lỗi không quá \(10^{-6}\):

\[
k\geq18\ln(10^6)\approx248.68
\]

Chọn \(k=249\) lần độc lập là đủ theo cận này. Đây là một cận bảo đảm; xác suất lỗi thực tế có thể nhỏ hơn.

Nếu mỗi lần chạy tốn \(T(n)\), tổng công việc là \(O(kT(n))\). Với \(\gamma\) là hằng số, số lần lặp cần thiết tăng theo:

\[
k=O(\log(1/\delta))
\]

## 5. Vì sao cần độc lập giữa các lần chạy?

Các công thức \(p^k\) và cận Hoeffding dựa trên giả định các lần chạy độc lập, hoặc ít nhất có điều kiện xác suất đủ mạnh để suy ra cùng cận.

Nếu dùng lại cùng một seed, cùng chuỗi bit ngẫu nhiên hoặc các lựa chọn ngẫu nhiên có tương quan hoàn toàn, lặp lại có thể chỉ tái tạo cùng một lỗi. Khi đó, xác suất lỗi không giảm theo \(p^k\).

Ví dụ, nếu mọi lần chạy đều nhận cùng một bit ngẫu nhiên và cùng trả lời sai trên một đầu vào, chạy 100 lần vẫn có thể sai với xác suất \(p\), chứ không phải \(p^{100}\).

Một điều kiện tổng quát hữu ích là: với mỗi lần thử, bất kể lịch sử trước đó, xác suất thất bại có điều kiện không vượt quá \(p\). Khi đó:

\[
P(F_1\cap\cdots\cap F_k)
=\prod_{i=1}^{k}P(F_i\mid F_1,\ldots,F_{i-1})
\leq p^k
\]

Điều kiện này cho phép dùng lập luận nhân xác suất ngay cả khi trạng thái thuật toán thay đổi theo lịch sử, miễn cận có điều kiện vẫn được bảo đảm.

## 6. Khuếch đại bằng tham số nội tại

Không phải lúc nào cũng cần chạy lại toàn bộ thuật toán. Nhiều thuật toán có tham số nội tại \(s\) điều khiển độ tin cậy:

- Số mẫu được lấy.
- Số vòng kiểm tra.
- Số hàm băm độc lập.
- Kích thước mẫu con.
- Số phép thử ngẫu nhiên.
- Số lần lặp trong một quy trình nội bộ.

Gọi \(\delta(s)\) là xác suất thất bại khi chọn tham số \(s\). Nếu có cận:

\[
\delta(s)\leq A e^{-cs}
\]

với các hằng số \(A,c>0\), muốn đạt \(\delta(s)\leq\delta\) ta chọn:

\[
A e^{-cs}\leq\delta
\]

Suy ra:

\[
\boxed{
s\geq\frac1c\ln\frac{A}{\delta}
}
\]

Do đó, khi lỗi giảm theo hàm mũ, tham số cần tăng chỉ theo \(\log(1/\delta)\).

Nếu chỉ có cận đa thức:

\[
\delta(s)\leq\frac{A}{s^q}
\]

thì cần:

\[
\boxed{
s\geq\left(\frac{A}{\delta}\right)^{1/q}
}
\]

Mức tăng tham số lúc này có thể lớn hơn nhiều so với khuếch đại hàm mũ. Vì thế, cần biết dạng hàm giảm lỗi trước khi kết luận chi phí để đạt độ tin cậy cao.

## 7. Ví dụ: tăng số mẫu để không bỏ sót một tập con

Giả sử một tập dữ liệu có \(N\) phần tử, trong đó ít nhất tỷ lệ \(\alpha\) là phần tử cần tìm. Ta lấy \(s\) mẫu độc lập, đều và có hoàn lại.

Xác suất một mẫu không rơi vào tập con cần tìm không vượt quá:

\[
1-\alpha
\]

Xác suất cả \(s\) mẫu đều bỏ sót tập con là:

\[
P(\text{bỏ sót})\leq(1-\alpha)^s
\]

Dùng bất đẳng thức \(1-x\leq e^{-x}\):

\[
(1-\alpha)^s\leq e^{-\alpha s}
\]

Muốn xác suất bỏ sót không vượt quá \(\delta\), chọn:

\[
e^{-\alpha s}\leq\delta
\]

Suy ra:

\[
\boxed{
s\geq\frac{\ln(1/\delta)}{\alpha}
}
\]

### Ví dụ số

Nếu ít nhất 10% phần tử thuộc tập cần tìm, \(\alpha=0.1\), và muốn xác suất bỏ sót không quá \(0.01\), ta cần:

\[
s\geq\frac{\ln100}{0.1}\approx46.06
\]

Lấy 47 mẫu độc lập là đủ theo cận trên.

Tăng số mẫu từ 47 lên 94 làm giảm cận xác suất bỏ sót theo hàm mũ. Nhưng chi phí lấy mẫu cũng tăng gần gấp đôi. Đây là sự đánh đổi trực tiếp giữa độ tin cậy và công việc.

## 8. Ví dụ: tập trung của trung bình mẫu

Giả sử \(X_1,\ldots,X_s\) là các biến Bernoulli độc lập, nhận giá trị 0 hoặc 1, có cùng kỳ vọng \(\mu\). Trung bình mẫu là:

\[
\overline X=\frac1s\sum_{i=1}^{s}X_i
\]

Theo bất đẳng thức Hoeffding:

\[
P(|\overline X-\mu|\geq\varepsilon)
\leq2e^{-2s\varepsilon^2}
\]

Muốn sai lệch tuyệt đối không vượt quá \(\varepsilon\) với xác suất ít nhất \(1-\delta\), chọn:

\[
2e^{-2s\varepsilon^2}\leq\delta
\]

Suy ra:

\[
\boxed{
s\geq\frac{\ln(2/\delta)}{2\varepsilon^2}
}
\]

Công thức cho thấy:

- Muốn giảm \(\delta\) theo hàm mũ, số mẫu chỉ cần tăng theo \(\log(1/\delta)\).
- Muốn sai số \(\varepsilon\) giảm một nửa, số mẫu tăng khoảng bốn lần.
- Độ chính xác và độ tin cậy đều làm tăng chi phí lấy mẫu.

Với tổng Bernoulli có kỳ vọng \(\mu\), cận Chernoff cho sai lệch tương đối \(0<\varepsilon\leq1\) thường được viết:

\[
P(|S-\mu|\geq\varepsilon\mu)
\leq2e^{-\varepsilon^2\mu/3}
\]

Cận này hữu ích khi quan tâm sai số tương đối và số lần xuất hiện kỳ vọng, thay vì sai số tuyệt đối của trung bình mẫu.

## 9. Kết hợp nhiều bảo đảm bằng union bound

Một thuật toán lớn có thể thực hiện nhiều phép thử ngẫu nhiên hoặc nhiều lời gọi thành phần. Dù từng phần có xác suất lỗi nhỏ, tổng thể vẫn có thể lỗi nếu bất kỳ phần nào lỗi.

Gọi \(F_i\) là sự kiện thành phần thứ \(i\) thất bại. Theo union bound:

\[
P\left(\bigcup_{i=1}^{m}F_i\right)
\leq\sum_{i=1}^{m}P(F_i)
\]

Nếu mỗi thành phần có xác suất lỗi không quá \(\delta_0\), thì:

\[
P(\text{có ít nhất một lỗi})\leq m\delta_0
\]

Muốn toàn bộ thuật toán có xác suất lỗi không quá \(\delta\), có thể phân bổ ngân sách lỗi đều:

\[
\boxed{\delta_0=\frac{\delta}{m}}
\]

Khi mỗi thành phần được khuếch đại bằng lặp độc lập với xác suất lỗi ban đầu \(p\), số lần lặp cần thiết là:

\[
k\geq\frac{\ln(m/\delta)}{\ln(1/p)}
\]

Đối với đa số hai phía, nếu mỗi lần đúng ít nhất \(1/2+\gamma\), cận Hoeffding cho:

\[
k\geq\frac{\ln(m/\delta)}{2\gamma^2}
\]

Đây là lý do một thành phần có thể cần độ tin cậy cao hơn mức lỗi tổng thể, vì thuật toán gọi thành phần đó nhiều lần.

### Không cần độc lập để dùng union bound

Union bound đúng bất kể các sự kiện \(F_i\) có độc lập hay không. Độc lập cần cho các công thức nhân xác suất của lặp lại; union bound chỉ cần các xác suất riêng.

## 10. Lặp đến khi thành công: chuyển Monte Carlo thành Las Vegas

Một số thuật toán tạo ra ứng viên rồi có thể kiểm tra ứng viên đó có hợp lệ hay không. Nếu mỗi lần tạo ứng viên thành công với xác suất ít nhất \(s>0\), ta có thể lặp đến khi tìm được ứng viên hợp lệ.

Giả sử các lần thử độc lập. Số lần thử \(N\) có phân phối hình học với xác suất thành công ít nhất \(s\). Khi đó:

\[
P(N>k)\leq(1-s)^k
\]

và:

\[
\boxed{\mathbb{E}[N]\leq\frac1s}
\]

Nếu mỗi lần thử tốn tối đa \(T(n)\), thời gian kỳ vọng không vượt quá:

\[
\boxed{\mathbb{E}[T_{\text{total}}]\leq\frac{T(n)}s}
\]

Khi thuật toán chỉ trả kết quả sau khi bộ kiểm tra xác nhận ứng viên, kết quả cuối cùng luôn đúng; ngẫu nhiên ảnh hưởng đến thời gian chờ. Đây là cách chuyển một quy trình có thể thất bại thành thuật toán Las Vegas.

Cần bảo đảm bộ kiểm tra là chính xác. Nếu bộ kiểm tra cũng có xác suất sai, xác suất lỗi của toàn bộ quy trình phải được phân tích thêm.

## 11. Chi phí thời gian và bộ nhớ sau khuếch đại

Khuếch đại xác suất không miễn phí. Cần tính cả chi phí của các lần chạy bổ sung hoặc tham số nội tại.

### Chạy tuần tự

Nếu một lần chạy tốn \(T(n)\), chạy \(k\) lần tuần tự thường tốn:

\[
T_{\text{total}}(n)=O(kT(n))
\]

Nếu \(k=O(\log(1/\delta))\), thời gian tăng theo logarit của nghịch đảo mức lỗi.

### Chạy song song

Nếu các lần chạy độc lập có thể chạy song song trên \(k\) bộ xử lý, thời gian tường có thể gần thời gian một lần chạy, nhưng tổng công việc vẫn là \(kT(n)\). Còn phải tính chi phí khởi tạo, trao đổi và kết hợp kết quả.

### Bộ nhớ

- Chạy tuần tự và chỉ giữ kết quả hiện tại có thể dùng bộ nhớ phụ gần bằng một lần chạy.
- Chạy song song tất cả lần có thể cần bộ nhớ gần \(k\) lần.
- Tăng kích thước mẫu có thể tăng bộ nhớ lưu mẫu, tùy cách xử lý trực tuyến hay lưu toàn bộ.

Không nên chỉ báo cáo xác suất lỗi sau khuếch đại mà bỏ qua chi phí thời gian và bộ nhớ để đạt được nó.

## 12. Phân bổ ngân sách lỗi cho nhiều thành phần

Nếu thuật toán gồm các thành phần có chi phí khác nhau, không nhất thiết phải phân bổ lỗi đều. Có thể chọn \(\delta_i\) cho từng thành phần sao cho:

\[
\sum_{i=1}^{m}\delta_i\leq\delta
\]

và tối ưu tổng chi phí:

\[
\min_{\delta_1,\ldots,\delta_m}
\sum_{i=1}^{m}C_i(\delta_i)
\]

với \(C_i(\delta_i)\) là chi phí để thành phần \(i\) đạt lỗi không quá \(\delta_i\).

Nếu các thành phần đều có cùng chi phí và cùng dạng khuếch đại, phân bổ đều là lựa chọn đơn giản. Nếu một thành phần rất đắt để tăng độ tin cậy, có thể cấp cho nó ngân sách lỗi lớn hơn và siết chặt các thành phần rẻ hơn, miễn tổng lỗi vẫn không vượt \(\delta\).

### Ví dụ

Một quy trình có hai phép kiểm tra. Ta không cần giả định hai sự kiện lỗi độc lập về xác suất. Nếu muốn lỗi tổng không quá \(10^{-4}\), ta có thể cấp:

\[
\delta_1=4\cdot10^{-5},\qquad
\delta_2=6\cdot10^{-5}
\]

Theo union bound:

\[
P(F_1\cup F_2)
\leq\delta_1+\delta_2=10^{-4}
\]

Nếu chi phí giảm lỗi của hai phép kiểm tra khác nhau, việc chia ngân sách theo chi phí có thể tiết kiệm tổng thời gian.

## 13. Chọn giữa lặp độc lập và tăng tham số nội tại

Hai cách khuếch đại có thể cho cùng một cận xác suất nhưng khác chi phí thực tế.

| Tiêu chí | Lặp độc lập | Tăng tham số nội tại |
|---|---|---|
| Cách thực hiện | Chạy nhiều bản độc lập rồi kết hợp | Tăng số mẫu/vòng/kích thước nội bộ |
| Điều kiện chính | Có thể tạo các lần chạy độc lập và quy tắc kết hợp hợp lệ | Có cận lỗi theo tham số |
| Chi phí | Thường nhân với số lần chạy | Phụ thuộc hàm chi phí theo tham số |
| Bộ nhớ | Có thể giữ nguyên nếu chạy tuần tự | Có thể tăng theo số mẫu hoặc trạng thái |
| Phù hợp khi | Một lần chạy có lỗi nhưng dễ lặp lại | Thuật toán đã có tham số điều khiển xác suất lỗi |

Trong một số thuật toán, tăng tham số nội tại chính là lặp lại các phép thử bên trong. Khi đó, hai cách chỉ khác nhau ở nơi ta đặt vòng lặp và cách kết hợp kết quả.

## 14. Quy trình thiết kế mức bảo đảm

Khi muốn chuyển từ mức lỗi ban đầu \(p\) sang mục tiêu \(\delta\), có thể làm theo các bước:

1. Xác định đầu vào cố định hay phân phối đầu vào; nêu rõ nguồn ngẫu nhiên.
2. Xác định xác suất lỗi một lần chạy và đó là lỗi một phía hay hai phía.
3. Kiểm tra các lần chạy có độc lập hay có cận xác suất có điều kiện phù hợp.
4. Chọn quy tắc kết hợp: AND, OR, đa số, kiểm tra chứng cứ hoặc lặp đến thành công.
5. Dùng \(p^k\), cận Hoeffding/Chernoff hoặc cận theo tham số nội tại để tìm \(k\) hay \(s\).
6. Nếu có nhiều thành phần, phân bổ ngân sách lỗi bằng union bound.
7. Tính lại thời gian, số truy vấn, bộ nhớ và chi phí kết hợp.
8. Kiểm tra xác suất lỗi có đúng với mọi đầu vào trong phạm vi bảo đảm hay chỉ đúng theo phân phối.
9. Phân biệt lỗi xác suất với lỗi do cài đặt, tràn số, dữ liệu không hợp lệ hoặc mô hình giả định sai.
10. Ghi rõ mức bảo đảm cuối cùng và các giả định cần để cận đó đúng.

Một báo cáo tốt nên có cả hai dòng:

\[
P(\text{lỗi})\leq\delta
\]

và:

\[
T_{\text{total}}(n,\delta),\quad
S_{\text{total}}(n,\delta)
\]

để thể hiện mối liên hệ giữa độ tin cậy và tài nguyên.

## 15. Những lỗi thường gặp

**Cho rằng chạy lại nhiều lần luôn giảm lỗi theo \(p^k\).** Điều này chỉ đúng khi quy tắc kết hợp yêu cầu tất cả lần đều thất bại và các lần chạy độc lập hoặc thỏa cận xác suất có điều kiện.

**Dùng đa số cho lỗi một phía mà không kiểm tra hướng lỗi.** AND hoặc OR có thể giữ nguyên phía đúng tuyệt đối; đa số không nhất thiết là cách tốt nhất.

**Không đổi seed hoặc tái sử dụng cùng chuỗi ngẫu nhiên.** Các lần chạy tương quan mạnh có thể lặp lại cùng một lỗi.

**Quên xác suất hòa khi lấy đa số.** Có thể chọn \(k\) lẻ để tránh hòa; nếu \(k\) chẵn, phải định nghĩa quy tắc phá hòa và tính xác suất tương ứng.

**Dùng cận Hoeffding khi các lần chạy không độc lập.** Cần giả định độc lập hoặc một định lý tập trung phù hợp với cấu trúc phụ thuộc.

**Nhầm xác suất lỗi một lần với lỗi toàn bộ hệ thống.** Nhiều lời gọi cần ngân sách lỗi tổng; union bound cho một cách phân bổ an toàn.

**Chỉ tăng tham số mà không tính chi phí.** Số mẫu lớn hơn có thể tăng thời gian, bộ nhớ và I/O.

**Không nêu \(\delta\) theo đầu vào nào.** Một bảo đảm trung bình theo phân phối đầu vào không tự động là bảo đảm cho mọi đầu vào cố định.

**Nhầm Monte Carlo với Las Vegas.** Monte Carlo có thời gian giới hạn nhưng có thể sai; Las Vegas luôn đúng nhưng thời gian có thể ngẫu nhiên.

**Xem cận xác suất là xác suất thực tế chính xác.** Hoeffding, Chernoff và union bound thường là cận trên, có thể lỏng.

## 16. Tự kiểm tra

**Câu 1.** Một lần chạy có xác suất thất bại không quá \(p\). Nếu chỉ thất bại khi cả \(k\) lần độc lập đều thất bại, xác suất lỗi còn lại không vượt quá bao nhiêu?

**Gợi ý:** \(p^k\).

**Câu 2.** Muốn \(p^k\leq\delta\), cần chọn \(k\) tối thiểu như thế nào?

**Gợi ý:** \(k\geq\ln(1/\delta)/\ln(1/p)\).

**Câu 3.** Với thuật toán chỉ có thể báo YES sai, vì sao quy tắc kết hợp phù hợp là chỉ chấp nhận YES khi mọi lần đều YES?

**Gợi ý:** Cách này giữ nguyên tính không bao giờ bỏ sót YES, đồng thời xác suất false positive giảm thành \(p^k\).

**Câu 4.** Nếu mỗi lần chạy đúng với xác suất ít nhất \(1/2+\gamma\), cận lỗi đa số theo Hoeffding là bao nhiêu?

**Gợi ý:** Không vượt quá \(e^{-2k\gamma^2}\).

**Câu 5.** Vì sao phải dùng các bit ngẫu nhiên độc lập giữa các lần lặp?

**Gợi ý:** Nếu các lần chạy dùng lại cùng lựa chọn ngẫu nhiên, chúng có thể lặp lại cùng lỗi và xác suất không giảm theo lũy thừa.

**Câu 6.** Nếu xác suất bỏ sót sau \(s\) mẫu bị chặn bởi \(e^{-\alpha s}\), cần bao nhiêu mẫu để lỗi không vượt quá \(\delta\)?

**Gợi ý:** \(s\geq\ln(1/\delta)/\alpha\).

**Câu 7.** Nếu có \(m\) thành phần, mỗi thành phần lỗi không quá \(\delta_0\), union bound cho lỗi tổng tối đa bao nhiêu?

**Gợi ý:** Không vượt quá \(m\delta_0\); có thể chọn \(\delta_0=\delta/m\) để đạt ngân sách lỗi tổng \(\delta\).

**Câu 8.** Lặp đến khi có chứng cứ được kiểm tra chính xác, với xác suất thành công mỗi lần ít nhất \(s\), có số lần thử kỳ vọng tối đa bao nhiêu?

**Gợi ý:** Không vượt quá \(1/s\); nếu chứng cứ luôn được xác minh chính xác, thuật toán trả kết quả đúng và chỉ thời gian chạy là ngẫu nhiên.

