# Dừng với xác suất một không tự bảo đảm kỳ vọng thời gian hữu hạn

Một thuật toán ngẫu nhiên có thể dừng với xác suất bằng 1 nhưng vẫn có thời gian chạy kỳ vọng vô hạn. Hai phát biểu này mô tả hai tính chất khác nhau:

- **Dừng gần chắc chắn** (*almost-sure termination*): xác suất thuật toán chạy mãi mãi bằng 0.
- **Kỳ vọng thời gian hữu hạn** (*finite expected running time*): trung bình theo các lựa chọn ngẫu nhiên, số bước thực hiện có một giá trị hữu hạn.

Dừng gần chắc chắn chỉ nói rằng các lần chạy vô hạn thuộc một tập có xác suất bằng 0. Nó không giới hạn tốc độ giảm của xác suất thuật toán vẫn chưa dừng sau t bước. Nếu xác suất chưa dừng giảm quá chậm, tổng thời gian kỳ vọng vẫn có thể vô hạn.

Bài học này chỉ ra sự khác biệt bằng công thức đuôi của biến ngẫu nhiên, xây dựng các phản ví dụ cụ thể và nêu điều kiện đủ để kỳ vọng thời gian hữu hạn. Đây là điểm quan trọng khi đánh giá thuật toán ngẫu nhiên, thuật toán Las Vegas, các vòng lặp thử lại và những quá trình tìm kiếm có thể tiếp tục trong thời gian không bị chặn.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài học thuộc chương **Thuật toán ngẫu nhiên** và tập trung vào quan hệ giữa xác suất dừng, đuôi phân phối thời gian chạy và kỳ vọng.

Sau bài học, bạn có thể:

- Định nghĩa thời gian chạy như một biến ngẫu nhiên có thể nhận giá trị vô hạn.
- Phân biệt dừng với xác suất một và có kỳ vọng thời gian hữu hạn.
- Dùng công thức tổng xác suất đuôi để tính kỳ vọng thời gian chạy.
- Chứng minh một thuật toán dừng gần chắc chắn nhưng có kỳ vọng thời gian vô hạn.
- Phân tích quá trình thử lại có xác suất thành công thay đổi theo vòng.
- Nhận biết điều kiện đủ như xác suất thành công có cận dưới dương đồng đều.
- Phân biệt cận kỳ vọng với cận xác suất cao và giới hạn thời gian từng lần chạy.
- Đánh giá đúng bảo đảm thời gian của thuật toán Las Vegas.
- Thiết kế phép đo không nhầm thời gian chạy bị cắt bởi timeout với thời gian chạy thực.
- Trình bày rõ các giả định xác suất và phạm vi của kết luận.

## 1. Thời gian chạy là một biến ngẫu nhiên

Với đầu vào cố định x, một thuật toán xác định có thời gian chạy \(T_A(x)\) cố định theo mô hình đếm thao tác. Với thuật toán ngẫu nhiên, thời gian chạy còn phụ thuộc vào chuỗi bit ngẫu nhiên R:

\[
T_A(x,R)
\]

Khi cố định x nhưng thay đổi R, thuật toán có thể đi qua các nhánh khác nhau, thử số lần khác nhau hoặc thực hiện số vòng lặp khác nhau. Vì vậy, thời gian chạy là một biến ngẫu nhiên.

Để mô tả thuật toán có thể không bao giờ dừng, ta cho phép thời gian chạy nhận giá trị trong:

\[
T\in\{0,1,2,\ldots\}\cup\{\infty\}
\]

Nếu thuật toán dừng sau đúng t thao tác thì \(T=t\). Nếu nó không bao giờ dừng thì \(T=\infty\).

### 1.1. Dừng với xác suất một

Thuật toán dừng gần chắc chắn nếu:

\[
\boxed{\Pr(T<\infty)=1}
\]

Tương đương:

\[
\Pr(T=\infty)=0
\]

Cách nói “với xác suất một” không có nghĩa mọi chuỗi bit ngẫu nhiên đều làm thuật toán dừng. Có thể vẫn tồn tại một số chuỗi ngẫu nhiên vô hạn khiến thuật toán không dừng, miễn là tập các chuỗi đó có xác suất bằng 0.

### 1.2. Kỳ vọng thời gian hữu hạn

Kỳ vọng thời gian chạy là:

\[
\mathbb{E}[T]
\]

Kỳ vọng hữu hạn nếu:

\[
\boxed{\mathbb{E}[T]<\infty}
\]

Đây là một bảo đảm mạnh hơn dừng gần chắc chắn. Nó kiểm soát tổng ảnh hưởng của cả những lần chạy rất dài, có thể xảy ra với xác suất nhỏ.

### 1.3. Hai mệnh đề không tương đương

Ta có chiều suy luận:

\[
\mathbb{E}[T]<\infty
\quad\Longrightarrow\quad
\Pr(T<\infty)=1
\]

Nhưng chiều ngược lại không đúng nói chung:

\[
\Pr(T<\infty)=1
\quad\centernot\Longrightarrow\quad
\mathbb{E}[T]<\infty
\]

Nội dung chính của bài học là hiểu vì sao chiều ngược lại thất bại và cần thêm điều kiện nào để chứng minh kỳ vọng hữu hạn.

## 2. Công thức tổng xác suất đuôi

Với T là số thao tác không âm, nguyên và có thể bằng vô hạn, ta có công thức:

\[
\boxed{
\mathbb{E}[T]=
\sum_{t=0}^{\infty}\Pr(T>t)
}
\]

Công thức này còn gọi là công thức tổng đuôi (*tail-sum formula*).

Nó cho biết kỳ vọng không chỉ phụ thuộc xác suất thuật toán có dừng hay không. Kỳ vọng phụ thuộc vào tổng xác suất thuật toán còn chạy sau từng mốc thời gian.

### 2.1. Vì sao công thức đúng?

Với mỗi kết quả chạy có thời gian T hữu hạn, ta có thể viết:

\[
T=\sum_{t=0}^{\infty}\mathbf{1}_{\{T>t\}}
\]

Trong đó \(\mathbf{1}_{\{T>t\}}\) bằng 1 nếu T lớn hơn t và bằng 0 nếu không.

Ví dụ, nếu T=3 thì:

\[
T=1+1+1+0+0+\cdots=3
\]

Nếu T bằng vô hạn, tổng các biến chỉ báo cũng bằng vô hạn.

Lấy kỳ vọng hai vế và dùng tính tuyến tính của kỳ vọng cho tổng các biến không âm:

\[
\begin{aligned}
\mathbb{E}[T]
&=\mathbb{E}\left[
\sum_{t=0}^{\infty}\mathbf{1}_{\{T>t\}}
\right]\\
&=\sum_{t=0}^{\infty}
\mathbb{E}[\mathbf{1}_{\{T>t\}}]\\
&=\sum_{t=0}^{\infty}\Pr(T>t)
\end{aligned}
\]

Công thức vẫn có ý nghĩa khi tổng phân kỳ; khi đó kỳ vọng bằng vô hạn.

### 2.2. Điều kiện dừng gần chắc chắn qua xác suất đuôi

Sự kiện \(T>t\) có nghĩa thuật toán chưa dừng sau t thao tác. Khi t tăng, các sự kiện này lồng nhau:

\[
\{T>t+1\}\subseteq\{T>t\}
\]

Do đó, xác suất chưa dừng không tăng theo t.

Xác suất thuật toán chạy vô hạn là giới hạn:

\[
\Pr(T=\infty)=
\lim_{t\to\infty}\Pr(T>t)
\]

Vì vậy, dừng gần chắc chắn tương đương với:

\[
\boxed{
\lim_{t\to\infty}\Pr(T>t)=0
}
\]

Trong khi đó, kỳ vọng hữu hạn đòi hỏi điều kiện mạnh hơn:

\[
\boxed{
\sum_{t=0}^{\infty}\Pr(T>t)<\infty
}
\]

Một dãy số không âm có thể tiến về 0 nhưng tổng của nó vẫn phân kỳ. Đây chính là khoảng cách giữa hai khái niệm.

### 2.3. Ví dụ về hai dạng đuôi

Nếu:

\[
\Pr(T>t)\leq c\rho^t
\quad\text{với }0<\rho<1
\]

thì tổng đuôi bị chặn bởi một cấp số nhân hội tụ. Kỳ vọng hữu hạn.

Ngược lại, nếu:

\[
\Pr(T>t)\approx\frac{c}{t+1}
\]

thì xác suất chưa dừng tiến về 0, nhưng tổng đuôi có dạng chuỗi điều hòa và phân kỳ. Thuật toán dừng gần chắc chắn nhưng kỳ vọng thời gian là vô hạn.

## 3. Kỳ vọng hữu hạn kéo theo dừng gần chắc chắn

Ta chứng minh chiều đúng bằng phản chứng.

Giả sử:

\[
\Pr(T=\infty)=p>0
\]

Với mọi số nguyên dương m, trên sự kiện \(T=\infty\), ta chắc chắn có \(T\geq m\). Do đó:

\[
\mathbb{E}[T]\geq m\Pr(T=\infty)=mp
\]

Vì p dương và m có thể lớn tùy ý, kỳ vọng không thể bị chặn bởi một số hữu hạn:

\[
\mathbb{E}[T]=\infty
\]

Lấy phản đảo, nếu kỳ vọng hữu hạn thì xác suất T vô hạn phải bằng 0:

\[
\boxed{
\mathbb{E}[T]<\infty
\Rightarrow
\Pr(T=\infty)=0
}
\]

Chứng minh này không cần giả định các bước ngẫu nhiên độc lập. Nó chỉ cần T là biến ngẫu nhiên không âm.

### 3.1. Kỳ vọng vô hạn có thể xuất hiện theo hai cách

Nếu \(\mathbb{E}[T]=\infty\), có thể xảy ra:

- Thuật toán không dừng với xác suất dương.
- Thuật toán dừng với xác suất một, nhưng xác suất của các lần chạy rất dài giảm quá chậm.

Trường hợp thứ hai tinh tế hơn. Không thể kết luận thuật toán không dừng chỉ từ việc kỳ vọng vô hạn.

## 4. Phản ví dụ bằng đồng xu công bằng

Ta xây dựng một thuật toán rất đơn giản:

1. Tung đồng xu công bằng cho đến khi xuất hiện mặt ngửa đầu tiên.
2. Gọi K là số lần tung đã thực hiện.
3. Sau đó chạy một vòng lặp hữu hạn gồm đúng \(2^K\) thao tác.
4. Kết thúc.

Mã giả:

    k = 0

    repeat:
        flip = fair_coin()
        k = k + 1
    until flip == HEAD

    for i = 1 to 2^k:
        do_one_constant_time_operation()

    halt

Đây là một thuật toán ngẫu nhiên có thể thực hiện được trong mô hình dùng các bit ngẫu nhiên công bằng.

### 4.1. Phân phối của K

Để K bằng k, cần k-1 lần đầu là mặt sấp và lần thứ k là mặt ngửa.

Vì đồng xu công bằng và các lần tung độc lập:

\[
\Pr(K=k)=\left(\frac12\right)^k
\quad(k=1,2,\ldots)
\]

Tổng xác suất:

\[
\sum_{k=1}^{\infty}\Pr(K=k)
=
\sum_{k=1}^{\infty}2^{-k}=1
\]

Do đó K hữu hạn với xác suất một.

Một cách nhìn khác: xác suất sau m lần tung vẫn chưa thấy mặt ngửa là:

\[
\Pr(K>m)=2^{-m}
\]

Khi m tiến đến vô hạn:

\[
\lim_{m\to\infty}2^{-m}=0
\]

Vì vậy, vòng tung đồng xu kết thúc gần chắc chắn.

### 4.2. Toàn thuật toán dừng gần chắc chắn

Với xác suất một, ta có K là một số nguyên hữu hạn.

Với mỗi giá trị K hữu hạn, số thao tác của vòng lặp thứ hai là \(2^K\), cũng là một số hữu hạn.

Vì thế, toàn thuật toán dừng với xác suất một:

\[
\boxed{\Pr(T<\infty)=1}
\]

Có một chuỗi bit đặc biệt gồm toàn mặt sấp khiến thuật toán tiếp tục tung mãi. Nhưng xác suất của chuỗi vô hạn toàn mặt sấp là:

\[
\lim_{m\to\infty}2^{-m}=0
\]

Tập chạy không dừng này có xác suất bằng 0.

### 4.3. Kỳ vọng thời gian lại vô hạn

Chỉ riêng vòng lặp thứ hai đã thực hiện \(2^K\) thao tác. Vì vậy:

\[
T\geq 2^K
\]

Kỳ vọng của số thao tác này là:

\[
\begin{aligned}
\mathbb{E}[2^K]
&=\sum_{k=1}^{\infty}
2^k\Pr(K=k)\\
&=\sum_{k=1}^{\infty}2^k2^{-k}\\
&=\sum_{k=1}^{\infty}1\\
&=\infty
\end{aligned}
\]

Suy ra:

\[
\boxed{\mathbb{E}[T]=\infty}
\]

Vậy thuật toán dừng với xác suất một nhưng không có kỳ vọng thời gian hữu hạn.

### 4.4. Trực giác của ví dụ

Giá trị K lớn rất hiếm. Xác suất K=k giảm theo \(2^{-k}\). Tuy nhiên, khi K=k, thuật toán phải chạy \(2^k\) thao tác.

Xác suất giảm một nửa mỗi khi k tăng một, nhưng chi phí tăng gấp đôi. Tích xác suất với chi phí ở mỗi mức luôn bằng 1. Có vô hạn mức k, nên tổng kỳ vọng phân kỳ.

Điểm quan trọng không phải một lần chạy có xác suất lớn trở nên vô hạn. Mỗi lần chạy gần như chắc chắn có K hữu hạn. Vấn đề là những lần chạy cực dài, dù hiếm, vẫn đóng góp tổng kỳ vọng không bị chặn.

## 5. Phản ví dụ bằng xác suất thành công giảm dần

Có thể xây dựng một quá trình thử lại trực tiếp mà không cần vòng lặp \(2^K\).

Ở vòng thứ i, thuật toán thành công và dừng với xác suất có điều kiện:

\[
p_i=\frac{1}{i+1}
\]

Nếu thất bại, thuật toán chuyển sang vòng i+1.

Gọi T là số vòng cho đến khi thành công.

### 5.1. Xác suất chưa dừng sau n vòng

Để T lớn hơn n, thuật toán phải thất bại ở cả n vòng đầu:

\[
\begin{aligned}
\Pr(T>n)
&=\prod_{i=1}^{n}(1-p_i)\\
&=\prod_{i=1}^{n}
\left(1-\frac{1}{i+1}\right)\\
&=\prod_{i=1}^{n}\frac{i}{i+1}
\end{aligned}
\]

Tích này rút gọn dạng dây chuyền:

\[
\Pr(T>n)=
\frac12\cdot\frac23\cdot\frac34
\cdots\frac{n}{n+1}
=
\frac{1}{n+1}
\]

### 5.2. Xác suất không bao giờ dừng

Lấy giới hạn:

\[
\Pr(T=\infty)
=
\lim_{n\to\infty}\Pr(T>n)
=
\lim_{n\to\infty}\frac{1}{n+1}
=0
\]

Thuật toán dừng gần chắc chắn.

### 5.3. Kỳ vọng số vòng

Dùng công thức tổng đuôi:

\[
\begin{aligned}
\mathbb{E}[T]
&=\sum_{n=0}^{\infty}\Pr(T>n)\\
&=\sum_{n=0}^{\infty}\frac{1}{n+1}\\
&=1+\frac12+\frac13+\cdots\\
&=\infty
\end{aligned}
\]

Một lần nữa, dừng gần chắc chắn không bảo đảm kỳ vọng hữu hạn.

### 5.4. Ý nghĩa của xác suất thành công giảm dần

Ở các vòng đầu, xác suất thành công tương đối lớn. Nhưng càng về sau, thuật toán càng khó dừng trong vòng tiếp theo.

Xác suất sống sót sau n vòng giảm theo \(1/(n+1)\), đủ để tiến về 0 nhưng không đủ nhanh để tổng các xác suất sống sót hội tụ.

Đây là mô hình hữu ích để phân tích các thuật toán thử lại, tìm kiếm ngẫu nhiên hoặc quy trình có cơ hội thành công phụ thuộc trạng thái.

## 6. So sánh với thử lại có xác suất thành công cố định

Bây giờ xét một thuật toán thử lại độc lập. Mỗi vòng thành công với xác suất cố định p, trong đó \(0<p\leq1\). Nếu thất bại, thuật toán thử lại với cùng xác suất thành công.

Gọi T là số vòng đến khi thành công.

### 6.1. Phân phối hình học

Xác suất cần đúng k vòng là:

\[
\Pr(T=k)=(1-p)^{k-1}p
\]

Xác suất sau n vòng vẫn chưa thành công:

\[
\Pr(T>n)=(1-p)^n
\]

Vì \(0\leq1-p<1\):

\[
\lim_{n\to\infty}(1-p)^n=0
\]

Thuật toán dừng gần chắc chắn.

### 6.2. Kỳ vọng hữu hạn

Dùng tổng đuôi:

\[
\begin{aligned}
\mathbb{E}[T]
&=\sum_{n=0}^{\infty}(1-p)^n\\
&=\frac{1}{1-(1-p)}\\
&=\boxed{\frac1p}
\end{aligned}
\]

Với xác suất thành công cố định dương, kỳ vọng số vòng là hữu hạn.

### 6.3. Điều kiện cận dưới đồng đều

Không nhất thiết xác suất thành công phải bằng p chính xác ở mọi vòng. Một điều kiện đủ tổng quát hơn là: với mọi lịch sử đã thất bại trước đó, xác suất thành công ở vòng kế tiếp luôn ít nhất p, với p là một hằng số dương không phụ thuộc số vòng.

Khi đó:

\[
\Pr(T>n)\leq(1-p)^n
\]

và:

\[
\mathbb{E}[T]\leq
\sum_{n=0}^{\infty}(1-p)^n
=\frac1p
\]

Điều kiện này tạo một cận đuôi hình học và bảo đảm kỳ vọng hữu hạn.

### 6.4. So sánh hai quá trình

| Quá trình | Xác suất chưa dừng sau n vòng | Dừng gần chắc chắn? | Kỳ vọng |
|---|---:|---|---:|
| Thành công cố định p | \((1-p)^n\) | Có | \(1/p\) |
| Thành công vòng i là \(1/(i+1)\) | \(1/(n+1)\) | Có | Vô hạn |

Cả hai đều dừng gần chắc chắn. Khác biệt nằm ở tốc độ giảm của xác suất chưa dừng.

## 7. Đuôi phân phối quyết định kỳ vọng

Công thức tổng đuôi cho phép đọc trực tiếp điều gì xảy ra với kỳ vọng.

### 7.1. Đuôi hình học

Nếu xác suất chưa dừng giảm như:

\[
\Pr(T>t)\leq C\rho^t
\quad\text{với }0<\rho<1
\]

thì:

\[
\mathbb{E}[T]
\leq
\sum_{t=0}^{\infty}C\rho^t
=
\frac{C}{1-\rho}
\]

Kỳ vọng hữu hạn.

### 7.2. Đuôi đa thức

Giả sử với t đủ lớn:

\[
\Pr(T>t)\leq\frac{C}{t^\alpha}
\]

Tổng đuôi có cùng tính hội tụ với chuỗi:

\[
\sum_{t=1}^{\infty}\frac1{t^\alpha}
\]

Vì vậy:

- Nếu \(\alpha>1\), cận này đủ để chứng minh kỳ vọng hữu hạn.
- Nếu \(\alpha=1\), cận dạng \(C/t\) không đủ để chứng minh kỳ vọng hữu hạn; nếu đuôi thực sự có bậc \(\Theta(1/t)\), kỳ vọng vô hạn.
- Nếu \(0<\alpha<1\), đuôi \(\Theta(1/t^\alpha)\) cho kỳ vọng vô hạn.

Cần phân biệt cận trên với mô tả tiệm cận hai phía. Nếu chỉ biết \(\Pr(T>t)=O(1/t)\), chưa thể kết luận kỳ vọng vô hạn; xác suất có thể giảm nhanh hơn. Muốn kết luận phân kỳ, cần một cận dưới đủ mạnh, chẳng hạn \(\Pr(T>t)\geq c/t\) cho t đủ lớn.

### 7.3. Đuôi giảm về 0 nhưng tổng phân kỳ

Hai yêu cầu là:

\[
\Pr(T>t)\longrightarrow0
\]

và:

\[
\sum_{t=0}^{\infty}\Pr(T>t)<\infty
\]

Yêu cầu thứ nhất chỉ nói xác suất chạy mãi mãi bằng 0. Yêu cầu thứ hai mới kiểm soát kỳ vọng.

Không được thay điều kiện tổng hội tụ bằng điều kiện giới hạn bằng 0.

## 8. Kỳ vọng thời gian và xác suất hoàn thành trước hạn

Một ứng dụng có thể không cần biết kỳ vọng chính xác mà cần xác suất hoàn thành trước thời hạn B:

\[
\Pr(T\leq B)
\]

Tương đương, ta có thể xem xác suất chưa hoàn thành tại thời điểm B:

\[
\Pr(T>B)
\]

Dừng gần chắc chắn chỉ bảo đảm xác suất này tiến về 0 khi B tăng vô hạn. Nó không cho biết xác suất ở một hạn cụ thể nhỏ đến mức nào.

### 8.1. Cận thời hạn và cận kỳ vọng là khác nhau

Một thuật toán có thể có xác suất hoàn thành trước B rất cao nhưng vẫn có một đuôi cực dài làm kỳ vọng vô hạn.

Ngược lại, một biến thời gian có kỳ vọng hữu hạn vẫn có thể có xác suất nhỏ chạy vượt một ngưỡng lớn. Kỳ vọng hữu hạn không tạo ra một giới hạn cứng cho mọi lần chạy.

### 8.2. Markov khi kỳ vọng hữu hạn

Nếu T không âm và \(\mathbb{E}[T]<\infty\), bất đẳng thức Markov cho:

\[
\Pr(T\geq a)\leq\frac{\mathbb{E}[T]}{a}
\]

Cận này cần kỳ vọng hữu hạn. Không thể dùng một giá trị kỳ vọng hữu hạn giả định để áp dụng Markov cho phản ví dụ có kỳ vọng vô hạn.

### 8.3. Xác suất cao cần cận đuôi

Muốn chứng minh thuật toán hoàn thành trong thời gian f(n) với xác suất ít nhất \(1-\delta(n)\), cần chứng minh:

\[
\Pr(T>f(n))\leq\delta(n)
\]

Đây là một phát biểu xác suất cao tại ngưỡng f(n). Để chứng minh kỳ vọng hữu hạn, ta vẫn cần kiểm soát toàn bộ tổng đuôi, không chỉ một điểm.

Nếu có cận đuôi theo mọi t đủ mạnh, ta có thể cộng các xác suất để suy ra kỳ vọng. Nếu chỉ có một cận tại một thời hạn duy nhất, chưa đủ.

## 9. Quan hệ với thuật toán Las Vegas

Thuật toán Las Vegas là thuật toán ngẫu nhiên luôn trả về kết quả đúng khi kết thúc; thời gian chạy phụ thuộc vào lựa chọn ngẫu nhiên.

Trong nhiều tài liệu về độ phức tạp, bảo đảm hiệu năng của thuật toán Las Vegas được phát biểu bằng thời gian kỳ vọng hữu hạn, thường là một cận O(f(n)) theo đầu vào. Vì vậy, cần tách ba thuộc tính:

1. **Tính đúng của kết quả:** mọi kết quả được trả về đều đúng.
2. **Dừng gần chắc chắn:** xác suất không bao giờ trả kết quả bằng 0.
3. **Thời gian kỳ vọng hữu hạn:** trung bình số thao tác là hữu hạn và có thể có cận theo kích thước đầu vào.

Hai thuộc tính đầu không tự động kéo theo thuộc tính thứ ba.

### 9.1. Ví dụ một thuật toán đúng nhưng kỳ vọng vô hạn

Giả sử một thuật toán tạo một chứng cứ ứng viên bằng quy trình đồng xu ở mục 4. Sau khi tạo ứng viên, nó kiểm tra chứng cứ bằng một bộ xác minh xác định và chỉ trả về kết quả nếu chứng cứ hợp lệ.

Nếu quy trình tạo ứng viên luôn kết thúc gần chắc chắn và mọi ứng viên được chấp nhận đều đúng, kết quả có thể đúng mỗi khi được trả về. Nhưng nếu phần tạo ứng viên có kỳ vọng thời gian vô hạn, thuật toán vẫn không có bảo đảm thời gian kỳ vọng hữu hạn.

### 9.2. Điều cần chứng minh khi gọi một thuật toán là hiệu quả

Không nên chỉ viết “thuật toán Las Vegas dừng với xác suất một” rồi kết luận thời gian kỳ vọng O(f(n)).

Cần chứng minh trực tiếp một trong các dạng phù hợp:

\[
\mathbb{E}_R[T_A(x,R)]\leq c f(|x|)
\]

cho mọi đầu vào cố định x, hoặc một cận tổng đuôi đủ mạnh để suy ra bất đẳng thức này.

Nếu kỳ vọng là vô hạn, thuật toán có thể vẫn đúng và dừng gần chắc chắn, nhưng không đạt bảo đảm thời gian kỳ vọng hữu hạn.

## 10. Kích thước đầu vào và độ phức tạp kỳ vọng

Khi phân tích thuật toán theo kích thước n, thời gian chạy là một biến ngẫu nhiên \(T(n,R)\) hoặc \(T(x,R)\) với \(|x|=n\).

Một bảo đảm thời gian kỳ vọng cần có dạng:

\[
\mathbb{E}_R[T(x,R)]\leq f(n)
\quad\text{với mọi }x,\ |x|=n
\]

hoặc một phát biểu trung bình theo phân phối đầu vào đã nêu.

Nếu với một đầu vào hợp lệ x nào đó kỳ vọng bằng vô hạn, ta không thể kết luận có một cận kỳ vọng hữu hạn đồng đều trên mọi đầu vào kích thước n.

### 10.1. Kỳ vọng theo đầu vào và random bits

Nếu đầu vào X cũng ngẫu nhiên, cần xác định kỳ vọng đang lấy theo nguồn nào:

\[
\mathbb{E}_{X,R}[T(X,R)]
\]

Một kỳ vọng tổng thể hữu hạn theo phân phối đầu vào không nhất thiết chứng minh kỳ vọng hữu hạn trên từng đầu vào x. Một số đầu vào có thể có kỳ vọng vô hạn nhưng xác suất xuất hiện bằng 0 trong phân phối D; khi đó cần kiểm tra tính đo được và định nghĩa chính xác của mô hình.

Nếu yêu cầu bảo đảm cho mọi đầu vào, phải xét:

\[
\max_{|x|=n}\mathbb{E}_R[T(x,R)]
\]

Không được thay bảo đảm theo từng đầu vào bằng một trung bình theo phân phối mà không nêu rõ sự thay đổi giả định.

### 10.2. Độ phức tạp kỳ vọng không phải độ phức tạp xấu nhất

Một thuật toán có thể có:

- Thời gian xấu nhất vô hạn nếu có chuỗi ngẫu nhiên không dừng.
- Dừng gần chắc chắn.
- Thời gian kỳ vọng hữu hạn.
- Hoặc dừng gần chắc chắn nhưng thời gian kỳ vọng vô hạn.

Cần ghi rõ đang phân tích loại bảo đảm nào. Nếu thuật toán có thể chạy mãi trên một chuỗi bit xác suất 0, worst-case theo mọi random tape có thể là vô hạn dù dừng gần chắc chắn.

## 11. Điều kiện đủ để kỳ vọng hữu hạn

Dừng gần chắc chắn không đủ. Ta cần một điều kiện kiểm soát tổng xác suất chưa dừng.

Một số điều kiện đủ thường gặp:

### 11.1. Có cận dưới dương đồng đều cho xác suất dừng

Nếu ở mỗi vòng, bất kể lịch sử trước đó, xác suất dừng ở vòng tiếp theo ít nhất là p > 0, thì:

\[
\Pr(T>n)\leq(1-p)^n
\]

Tổng đuôi là một cấp số nhân hội tụ:

\[
\mathbb{E}[T]\leq\frac1p
\]

Đây là điều kiện đơn giản và mạnh để phân tích vòng lặp thử lại.

### 11.2. Xác suất đuôi giảm đủ nhanh

Nếu có các hằng số C > 0 và \(\epsilon>0\) sao cho:

\[
\Pr(T>t)\leq
\frac{C}{(t+1)^{1+\epsilon}}
\]

với mọi t đủ lớn, thì tổng đuôi hội tụ và kỳ vọng hữu hạn.

### 11.3. Có giới hạn số bước

Nếu mọi lần chạy đều dừng sau không quá B thao tác:

\[
T\leq B
\]

thì:

\[
\mathbb{E}[T]\leq B
\]

Đây là bảo đảm mạnh hơn dừng gần chắc chắn: nó giới hạn mọi lần chạy.

### 11.4. Phân rã thành các giai đoạn

Nếu thuật toán gồm các giai đoạn \(T_1,T_2,\ldots,T_m\) và:

\[
T\leq T_1+\cdots+T_m
\]

thì theo tính tuyến tính của kỳ vọng:

\[
\mathbb{E}[T]\leq
\sum_{i=1}^{m}\mathbb{E}[T_i]
\]

Nếu m hữu hạn và mỗi kỳ vọng ở vế phải hữu hạn, tổng kỳ vọng hữu hạn. Với vô hạn giai đoạn, phải kiểm tra tổng kỳ vọng có hội tụ hay không.

## 12. Quy trình chứng minh thời gian kỳ vọng hữu hạn

Khi phân tích một thuật toán ngẫu nhiên có vòng lặp hoặc thử lại, hãy làm theo các bước:

1. **Định nghĩa thời gian T.** Nêu rõ đếm số vòng, số phép toán hay số bước máy.
2. **Xác định sự kiện chưa dừng.** Viết \(\Pr(T>t)\) theo trạng thái sau t bước.
3. **Chứng minh dừng gần chắc chắn.** Kiểm tra giới hạn \(\Pr(T>t)\to0\).
4. **Tính kỳ vọng bằng tổng đuôi.** Xét \(\sum_{t\geq0}\Pr(T>t)\).
5. **Kiểm tra hội tụ.** Không dừng ở việc xác suất đuôi tiến về 0.
6. **Tìm cận đuôi.** Có thể dùng cấp số nhân, chuỗi p, biến chỉ báo, truy hồi xác suất hoặc bất đẳng thức phù hợp.
7. **Tách đầu vào cố định và đầu vào ngẫu nhiên.** Nêu rõ kỳ vọng theo random bits, theo phân phối đầu vào hay cả hai.
8. **Tính chi phí mỗi vòng.** Nếu vòng i có chi phí c_i, tổng thời gian không chỉ là số vòng; phải cộng chi phí theo từng vòng.
9. **Kiểm tra trường hợp hiếm nhưng rất đắt.** Một xác suất nhỏ có thể nhân với chi phí cực lớn và làm kỳ vọng phân kỳ.
10. **Phát biểu kết luận chính xác.** Nêu riêng dừng gần chắc chắn, kỳ vọng hữu hạn và cận xác suất cao nếu có.

## 13. Đo thực nghiệm và giới hạn timeout

Một chương trình thực tế thường được chạy với giới hạn thời gian. Nếu quá hạn, thí nghiệm dừng tiến trình và ghi nhận timeout.

Điều này tạo ra một biến thời gian bị cắt:

\[
T_B=\min(T,B)
\]

Trong đó B là thời hạn thí nghiệm.

Với mọi B hữu hạn:

\[
T_B\leq B
\]

nên:

\[
\mathbb{E}[T_B]\leq B
\]

Nhưng điều đó không chứng minh \(\mathbb{E}[T]\) hữu hạn. Khi tăng B, giá trị trung bình của thời gian bị cắt có thể tiếp tục tăng không giới hạn.

### 13.1. Không bỏ qua các lần timeout

Nếu thí nghiệm chỉ tính trung bình trên những lần chạy đã hoàn thành và loại bỏ các lần timeout, ta đang ước lượng thời gian có điều kiện:

\[
\mathbb{E}[T\mid T\leq B]
\]

Đại lượng này không phải kỳ vọng thời gian chạy ban đầu. Nếu các lần chạy bị loại chính là những lần dài nhất, kết quả báo cáo có thể lạc quan đáng kể.

Cần báo cáo riêng:

- Số lần hoàn thành.
- Số lần timeout.
- Thời hạn B.
- Trung bình trên các lần hoàn thành.
- Cách xử lý các lần chưa hoàn thành.
- Phân phối seed và đầu vào.

### 13.2. Tăng timeout không chứng minh hội tụ

Nếu thời gian trung bình bị cắt tăng khi B tăng, đó có thể là dấu hiệu của đuôi nặng. Nhưng một số thí nghiệm hữu hạn không thể tự chứng minh kỳ vọng là vô hạn.

Để kết luận lý thuyết, cần chứng minh phân phối hoặc cận đuôi. Thực nghiệm giúp phát hiện hành vi bất thường và kiểm tra mô hình.

### 13.3. Seed và tái lập

Ghi seed cho phép tái tạo các lần chạy rất dài hoặc timeout. Với mỗi lần chạy, nên lưu đầu vào, seed, số bước đã thực hiện, trạng thái cuối và giới hạn thời gian.

Nếu bộ sinh giả ngẫu nhiên có không gian seed hữu hạn, thí nghiệm chỉ khảo sát các chuỗi do bộ sinh tạo ra. Điều đó khác với mô hình lý thuyết dùng nguồn bit ngẫu nhiên lý tưởng; cần nói rõ mô hình đang đánh giá.

## 14. Những lỗi lập luận thường gặp

### 14.1. Thấy xác suất chưa dừng tiến về 0 rồi kết luận kỳ vọng hữu hạn

Giới hạn bằng 0 chỉ chứng minh dừng gần chắc chắn. Phải cộng toàn bộ xác suất đuôi và kiểm tra tổng có hội tụ hay không.

### 14.2. Chỉ xét xác suất của một lần thử

Một vòng có xác suất thất bại nhỏ không đủ để kết luận thời gian kỳ vọng của chuỗi thử lại. Cần xem xác suất sống sót sau nhiều vòng và chi phí của các vòng đó.

### 14.3. Giả định xác suất thành công không đổi

Nếu xác suất thành công phụ thuộc số vòng hoặc trạng thái, công thức hình học \(1/p\) không áp dụng trực tiếp. Cần dùng xác suất có điều kiện theo từng vòng.

### 14.4. Bỏ qua chi phí sau khi đã đạt điều kiện dừng

Một thuật toán có thể kết thúc giai đoạn lấy mẫu rồi thực hiện một lượng công việc phụ thuộc vào kết quả ngẫu nhiên. Kỳ vọng của phần công việc phụ này có thể vô hạn, dù giai đoạn lấy mẫu dừng gần chắc chắn.

Ví dụ đồng xu ở mục 4 có đúng cấu trúc này: K hữu hạn gần chắc chắn, nhưng chi phí tiếp theo là \(2^K\).

### 14.5. Nhầm kỳ vọng hữu hạn với giới hạn thời gian cứng

Kỳ vọng hữu hạn không có nghĩa mọi lần chạy đều bị chặn bởi cùng một số bước. Phân phối có thể có hỗ trợ không bị chặn nhưng tổng đuôi vẫn hội tụ.

### 14.6. Nhầm timeout với thuật toán tự dừng

Một tiến trình bị hệ thống dừng ở thời hạn B không có nghĩa thuật toán tự kết thúc. Cần phân biệt hoàn thành bình thường với bị hủy do timeout.

## 15. Ví dụ ứng dụng: tìm kiếm ngẫu nhiên và thử lại

Giả sử một thuật toán thử tạo ứng viên rồi kiểm tra. Nếu ứng viên đạt điều kiện, thuật toán trả về kết quả; nếu không, nó thử lại.

Gọi \(p_i\) là xác suất thành công có điều kiện ở lần i khi thuật toán đã thất bại ở mọi lần trước. Khi đó:

\[
\Pr(T>n)=\prod_{i=1}^{n}(1-p_i)
\]

nếu mỗi vòng tiếp tục đúng khi thất bại và các xác suất có điều kiện đã được mô tả theo lịch sử.

Dừng gần chắc chắn khi:

\[
\lim_{n\to\infty}
\prod_{i=1}^{n}(1-p_i)=0
\]

Nếu chi phí mỗi vòng là một đơn vị, kỳ vọng số vòng là:

\[
\mathbb{E}[T]=
\sum_{n=0}^{\infty}
\prod_{i=1}^{n}(1-p_i)
\]

Với quy ước tích rỗng khi n=0 bằng 1.

Nếu chi phí vòng i là \(c_i\), kỳ vọng tổng chi phí có thể được tính bằng:

\[
\mathbb{E}[C]
=
\sum_{i=1}^{\infty}
c_i\Pr(T\geq i)
\]

trong đó thuật toán chỉ trả chi phí vòng i nếu đã sống sót đến vòng đó. Công thức này cho thấy số vòng và chi phí mỗi vòng đều quan trọng.

### 15.1. Một cận đủ dễ dùng

Nếu \(p_i\geq p>0\) với mọi i và mọi lịch sử, xác suất sống sót giảm ít nhất theo cấp số nhân:

\[
\Pr(T>n)\leq(1-p)^n
\]

Nếu chi phí mỗi vòng không vượt quá một hằng số c, thì:

\[
\mathbb{E}[C]\leq
c\sum_{n=0}^{\infty}(1-p)^n
=\frac{c}{p}
\]

### 15.2. Khi xác suất giảm dần

Nếu \(p_i=1/(i+1)\), xác suất sống sót là \(1/(n+1)\), tổng số vòng kỳ vọng vô hạn.

Nếu chi phí mỗi vòng cũng tăng theo i, kỳ vọng có thể phân kỳ nhanh hơn nữa. Vì vậy, không chỉ kiểm tra thuật toán có xác suất cuối cùng thành công bằng 1; phải kiểm tra cả tốc độ giảm của xác suất sống sót và chi phí ở mỗi giai đoạn.

## 16. Ghi nhớ

Dừng gần chắc chắn có nghĩa:

\[
\Pr(T<\infty)=1
\]

Kỳ vọng thời gian hữu hạn có nghĩa:

\[
\mathbb{E}[T]<\infty
\]

Chiều suy luận từ kỳ vọng hữu hạn sang dừng gần chắc chắn là đúng, nhưng chiều ngược lại không đúng.

Với thời gian chạy nguyên không âm:

\[
\mathbb{E}[T]=
\sum_{t=0}^{\infty}\Pr(T>t)
\]

Dừng gần chắc chắn chỉ yêu cầu xác suất đuôi tiến về 0. Kỳ vọng hữu hạn yêu cầu tổng xác suất đuôi hội tụ. Một đuôi giảm như \(1/t\) có thể tiến về 0 nhưng vẫn tạo tổng phân kỳ.

Ví dụ tung đồng xu đến mặt ngửa đầu tiên rồi thực hiện \(2^K\) thao tác dừng gần chắc chắn vì K hữu hạn với xác suất một, nhưng:

\[
\mathbb{E}[2^K]
=\sum_{k=1}^{\infty}2^k2^{-k}
=\infty
\]

Ngược lại, nếu mỗi vòng có xác suất thành công có điều kiện ít nhất p dương đồng đều, xác suất chưa dừng giảm theo cấp số nhân và kỳ vọng số vòng không vượt \(1/p\).

Khi phân tích thuật toán ngẫu nhiên, hãy chứng minh riêng tính đúng đắn, dừng gần chắc chắn, kỳ vọng thời gian và xác suất hoàn thành trước hạn. Không dùng việc “cuối cùng sẽ dừng với xác suất một” để kết luận rằng thuật toán có thời gian kỳ vọng hữu hạn hoặc hiệu năng tiệm cận tốt.
