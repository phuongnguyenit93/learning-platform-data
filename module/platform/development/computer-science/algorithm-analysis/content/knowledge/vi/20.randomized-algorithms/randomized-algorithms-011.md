# Dừng với xác suất một không tự bảo đảm kỳ vọng thời gian hữu hạn

Một thuật toán ngẫu nhiên có thể dừng với xác suất 1 nhưng vẫn có thời gian chạy kỳ vọng vô hạn. Hai phát biểu này mô tả hai tính chất khác nhau: dừng gần như chắc chắn nói rằng xác suất thuật toán chạy mãi mãi bằng 0; kỳ vọng thời gian hữu hạn nói rằng trung bình có trọng số theo xác suất của số bước chạy là một số hữu hạn.

Khác biệt này quan trọng khi đánh giá thuật toán ngẫu nhiên. Nếu một thuật toán dừng sau mọi lần chạy, ngoại trừ một tập kết quả ngẫu nhiên có xác suất 0, ta có thể nói thuật toán dừng gần như chắc chắn (almost surely). Nhưng thời gian chạy vẫn có thể có đuôi xác suất rất nặng: các lần chạy cực dài rất hiếm, song đủ hiếm không có nghĩa tổng đóng góp của chúng vào kỳ vọng là hữu hạn.

Bài học này phân biệt xác suất dừng với kỳ vọng thời gian, dùng công thức tổng đuôi để phân tích, xây dựng ví dụ dừng gần như chắc chắn nhưng có kỳ vọng vô hạn, và nêu các điều kiện đủ để kỳ vọng hữu hạn. Các ví dụ gồm một thuật toán dựa trên đồng xu công bằng, một quy trình dừng có xác suất thay đổi theo thời gian và bước đi ngẫu nhiên đối xứng.

Sau bài học, người học có thể:

- Phân biệt dừng gần như chắc chắn với dừng trong thời gian kỳ vọng hữu hạn.
- Biểu diễn thời gian chạy bằng biến ngẫu nhiên nhận giá trị nguyên không âm hoặc vô hạn.
- Dùng công thức tổng đuôi để tính hoặc chặn kỳ vọng thời gian.
- Chứng minh một thuật toán dừng với xác suất 1 nhưng có kỳ vọng thời gian vô hạn.
- Nhận diện vai trò của đuôi phân phối và tốc độ suy giảm của xác suất chưa dừng.
- Phân biệt expected-time guarantee, worst-case bound và high-probability bound.
- Đánh giá đúng bảo đảm thời gian của thuật toán Las Vegas và Monte Carlo.

## 1. Hai loại bảo đảm khác nhau

Gọi \(T\) là số bước chạy của một thuật toán ngẫu nhiên. Ta cho phép \(T=\infty\) nếu thuật toán không bao giờ dừng.

**Dừng gần như chắc chắn** có nghĩa:

\[
P(T<\infty)=1
\]

hay tương đương:

\[
P(T=\infty)=0.
\]

Điều này không khẳng định có một giới hạn hữu hạn chung cho số bước của mọi lần chạy. Với mọi số nguyên \(t\), vẫn có thể có xác suất dương để thuật toán chạy lâu hơn \(t\) bước.

**Kỳ vọng thời gian hữu hạn** có nghĩa:

\[
E[T]<\infty.
\]

Kỳ vọng tính cả các lần chạy ngắn và dài, mỗi thời gian được nhân với xác suất xảy ra của nó. Một số lần chạy cực dài có xác suất rất nhỏ vẫn có thể làm tổng kỳ vọng phân kỳ.

Nếu \(E[T]<\infty\), thuật toán phải dừng gần như chắc chắn. Thật vậy, nếu \(P(T=\infty)>0\), riêng phần xác suất đó đã làm kỳ vọng bằng vô hạn. Chiều ngược lại không đúng:

\[
\boxed{P(T<\infty)=1\ \not\Rightarrow\ E[T]<\infty.}
\]

Đây là điểm cần kiểm tra khi đọc một phát biểu như “thuật toán luôn dừng với xác suất 1”. Phát biểu ấy chưa đủ để kết luận thuật toán có thời gian chạy kỳ vọng hữu hạn, càng chưa đủ để kết luận thời gian kỳ vọng là đa thức theo kích thước đầu vào.

## 2. Công thức tổng đuôi của kỳ vọng

Với \(T\) là biến ngẫu nhiên nguyên không âm, có thể dùng công thức:

\[
\boxed{
E[T]=\sum_{t=0}^{\infty}P(T>t).
}
\]

Nếu \(T\) có thể bằng vô hạn, công thức vẫn đúng theo nghĩa kỳ vọng mở rộng; tổng có thể phân kỳ.

Có thể hiểu công thức bằng cách viết:

\[
T=\sum_{t=0}^{\infty}\mathbf{1}_{\{T>t\}},
\]

trong đó \(\mathbf{1}_{\{T>t\}}\) bằng 1 khi thuật toán chạy quá \(t\) bước và bằng 0 nếu không. Lấy kỳ vọng hai vế và dùng tính tuyến tính của kỳ vọng cho tổng các biến chỉ báo không âm, ta được công thức tổng đuôi.

Công thức cho thấy hai điều kiện cần phân biệt:

- Dừng gần như chắc chắn tương đương \(P(T>t)\to0\) khi \(t\to\infty\).
- Kỳ vọng hữu hạn yêu cầu tổng \(\sum_{t\ge0}P(T>t)\) hội tụ.

Một dãy số có thể tiến về 0 nhưng tổng của nó vẫn vô hạn. Ví dụ:

\[
P(T>t)=\frac1{t+1}.
\]

Xác suất chưa dừng tiến về 0, nhưng:

\[
E[T]=\sum_{t=0}^{\infty}\frac1{t+1}
=\infty
\]

do chuỗi điều hòa phân kỳ.

Đây là cách nhìn trực tiếp nhất về vấn đề: xác suất không dừng phải giảm đủ nhanh để tổng diện tích dưới đường đuôi hữu hạn.

## 3. Ví dụ bằng đồng xu: dừng gần như chắc chắn nhưng kỳ vọng vô hạn

Xét thuật toán sau:

1. Tung một đồng xu công bằng cho đến khi xuất hiện mặt ngửa.
2. Gọi \(G\) là số lần tung cần thiết.
3. Sau đó thực hiện đúng \(2^G\) bước công việc đơn vị rồi dừng.

Mã giả:

    function run():
        G = 0

        repeat:
            G = G + 1
            coin = fair_coin()
        until coin == HEADS

        for i from 1 to 2^G:
            constant_work()

        return

Vì đồng xu công bằng, để \(G=t\), cần có \(t-1\) lần sấp rồi một lần ngửa. Do đó:

\[
P(G=t)=\left(\frac12\right)^t,\qquad t\ge1.
\]

Xác suất thuật toán chưa thấy mặt ngửa sau \(t\) lần tung là:

\[
P(G>t)=2^{-t}\to0.
\]

Vì vậy \(G\) hữu hạn với xác suất 1. Mỗi giá trị hữu hạn của \(G\) chỉ tạo ra \(2^G\) bước, cũng là một số hữu hạn. Thuật toán dừng gần như chắc chắn.

Kỳ vọng số lần tung là hữu hạn:

\[
E[G]=\sum_{t=1}^{\infty}t\,2^{-t}=2.
\]

Nhưng số bước công việc sau khi tung xu có kỳ vọng:

\[
\begin{aligned}
E[2^G]
&=\sum_{t=1}^{\infty}2^tP(G=t)\\
&=\sum_{t=1}^{\infty}2^t\cdot2^{-t}\\
&=\sum_{t=1}^{\infty}1\\
&=\infty.
\end{aligned}
\]

Tổng thời gian chạy ít nhất là \(2^G\), nên:

\[
\boxed{P(T<\infty)=1,\qquad E[T]=\infty.}
\]

Không có mâu thuẫn ở đây. Với mỗi lần chạy cụ thể, đồng xu gần như chắc chắn sẽ xuất hiện mặt ngửa sau một số lần hữu hạn, rồi vòng lặp công việc cũng hữu hạn. Tuy nhiên, những lần có rất nhiều lần tung xu tạo ra khối lượng công việc tăng theo hàm mũ. Xác suất của chúng giảm đúng theo \(2^{-t}\), nên mỗi mức \(t\) đóng góp một lượng bằng 1 vào kỳ vọng.

Ví dụ này cho thấy chỉ biết quá trình ngẫu nhiên cuối cùng dừng là chưa đủ. Cần tính cả lượng công việc được thực hiện sau khi điều kiện dừng được thỏa mãn.

## 4. Ví dụ dừng có xác suất thay đổi theo từng vòng

Có thể tạo một quy trình mà chính số vòng cho đến khi dừng đã có kỳ vọng vô hạn.

Ở vòng \(t\), với \(t=1,2,\ldots\), thuật toán dừng với xác suất \(1/(t+1)\). Nếu chưa dừng, nó chuyển sang vòng kế tiếp. Giả sử mỗi lần chọn ngẫu nhiên ở một vòng được tính là một thao tác đơn vị.

Mã giả ở mô hình có phép chọn số nguyên đều:

    function stop_with_varying_probability():
        t = 1

        while true:
            r = uniform_integer(0, t)

            if r == 0:
                return

            t = t + 1

Ở vòng \(t\), có \(t+1\) kết quả đồng khả năng và chỉ một kết quả làm thuật toán dừng. Xác suất tiếp tục qua vòng đó là \(t/(t+1)\).

Mã giả này dùng mô hình trong đó phép chọn số nguyên đều là một thao tác ngẫu nhiên cơ bản. Nếu một bộ sinh cụ thể cần thời gian thay đổi theo \(t\), chi phí tạo số ngẫu nhiên phải được cộng thêm; số vòng đã có kỳ vọng vô hạn nên kết luận về cận dưới thời gian vẫn giữ nguyên.

Để chạy quá \(n\) vòng, thuật toán phải tiếp tục ở các vòng 1 đến \(n\). Do đó:

\[
\begin{aligned}
P(T>n)
&=\prod_{t=1}^{n}\frac{t}{t+1}\\
&=\frac12\cdot\frac23\cdots\frac n{n+1}\\
&=\frac1{n+1}.
\end{aligned}
\]

Vì:

\[
P(T=\infty)=\lim_{n\to\infty}P(T>n)=0,
\]

thuật toán dừng gần như chắc chắn. Nhưng theo công thức tổng đuôi:

\[
E[T]
=\sum_{n=0}^{\infty}P(T>n)
=\sum_{n=0}^{\infty}\frac1{n+1}
=\infty.
\]

Điểm đáng chú ý là xác suất dừng ở mỗi vòng luôn dương, nhưng giảm dần. Tích các xác suất tiếp tục tiến về 0 đủ để bảo đảm dừng gần như chắc chắn; tốc độ giảm chỉ theo \(1/n\), quá chậm để tổng đuôi hội tụ.

## 5. Ví dụ bước đi ngẫu nhiên đối xứng

Một ví dụ kinh điển trong quá trình ngẫu nhiên là bước đi ngẫu nhiên đối xứng trên trục số nguyên.

- Bắt đầu tại vị trí 1.
- Mỗi bước đi sang trái một đơn vị hoặc sang phải một đơn vị, mỗi hướng có xác suất \(1/2\).
- Dừng khi lần đầu tiên chạm vị trí 0.

Gọi \(\tau\) là thời gian chạm 0 đầu tiên.

Trong một chiều, bước đi ngẫu nhiên đối xứng sẽ chạm 0 với xác suất 1. Có thể thấy điều này bằng cách xét đoạn hữu hạn \(\{0,1,\ldots,L\}\): từ vị trí 1, xác suất chạm \(L\) trước khi chạm 0 là \(1/L\). Trong đoạn hữu hạn, bước đi chạm một trong hai đầu mút với xác suất 1. Vì vậy xác suất không bao giờ chạm 0 không vượt quá \(1/L\) với mọi \(L\), và phải bằng 0 khi \(L\to\infty\). Tuy nhiên, thời gian chạm kỳ vọng là vô hạn.

Có thể thấy đuôi phân phối giảm rất chậm. Với mọi \(n\ge0\):

\[
P(\tau>2n)=\frac{\binom{2n}{n}}{2^{2n}}.
\]

Đẳng thức này có thể đếm bằng nguyên lý phản xạ: sau khi dịch điểm bắt đầu về 0, số đường đi dài \(2n\) không xuống dưới 0 bằng \(\binom{2n}{n}\), trên tổng số \(2^{2n}\) chuỗi bước.

Theo xấp xỉ Stirling:

\[
\frac{\binom{2n}{n}}{4^n}
\sim\frac1{\sqrt{\pi n}}.
\]

Vì vậy:

\[
E[\tau]
=\sum_{t=0}^{\infty}P(\tau>t)
\ge
\sum_{n=0}^{\infty}P(\tau>2n)
=\infty,
\]

do chuỗi \(\sum 1/\sqrt n\) phân kỳ.

Ví dụ này thường xuất hiện khi phân tích thời gian hấp thụ của chuỗi Markov. Trạng thái dừng được đạt tới gần như chắc chắn, nhưng thời gian chờ có phân phối đuôi nặng và kỳ vọng vô hạn.

## 6. Điều gì quyết định kỳ vọng có hữu hạn?

Đối với thời gian chạy nguyên không âm, câu trả lời nằm ở tốc độ giảm của:

\[
P(T>t).
\]

Một vài dạng đuôi thường gặp:

| Cận hoặc dạng đuôi | Kết luận về kỳ vọng |
|---|---|
| \(P(T>t)\le C\rho^t\), với \(0<\rho<1\) | Hữu hạn |
| \(P(T>t)\le C/(t+1)^{1+\varepsilon}\), với \(\varepsilon>0\) | Hữu hạn |
| \(P(T>t)=\Theta(1/(t+1))\) | Vô hạn |
| \(P(T>t)=\Theta(1/(t+1)^\alpha)\), \(0<\alpha<1\) | Vô hạn |

Đuôi giảm theo hàm mũ là điều kiện đủ mạnh để kỳ vọng hữu hạn. Đuôi đa thức \(t^{-\alpha}\) có kỳ vọng hữu hạn khi \(\alpha>1\), còn \(\alpha\le1\) làm tổng đuôi phân kỳ.

Đây là các điều kiện dựa trên cận hoặc dạng tiệm cận của đuôi. Khi chỉ biết \(P(T>t)\to0\), ta mới kết luận được thuật toán dừng gần như chắc chắn; chưa thể kết luận tổng đuôi hội tụ.

## 7. Dừng gần như chắc chắn, kỳ vọng hữu hạn và dừng có giới hạn

Ba mức bảo đảm nên được tách riêng:

**Dừng gần như chắc chắn**

\[
P(T<\infty)=1.
\]

Không có xác suất dương cho một lần chạy vô hạn. Thời gian chạy vẫn có thể có kỳ vọng vô hạn.

**Kỳ vọng thời gian hữu hạn**

\[
E[T]<\infty.
\]

Thuật toán vừa dừng gần như chắc chắn, vừa có trung bình số bước hữu hạn. Kỳ vọng vẫn có thể lớn và không nhất thiết là đa thức theo kích thước đầu vào.

**Giới hạn worst-case hữu hạn**

\[
T\le B(n)
\]

với mọi chuỗi kết quả ngẫu nhiên và một cận \(B(n)\) đã chỉ rõ. Đây là bảo đảm mạnh hơn về thời gian: không có lần chạy nào vượt quá cận đó.

Một thuật toán có thể không có worst-case bound hữu hạn nhưng vẫn có kỳ vọng hữu hạn. Ví dụ, số lần tung đồng xu đến khi gặp mặt ngửa có phân phối hình học: có thể dài tùy ý, nhưng kỳ vọng bằng 2.

Ngược lại, thuật toán trong ví dụ đồng xu ở phần 3 dừng gần như chắc chắn nhưng có kỳ vọng thời gian vô hạn.

## 8. Cận kỳ vọng và cận xác suất cao

Trong phân tích thuật toán, một kết quả thường gặp là:

\[
E[T(n)]\le p(n)
\]

với \(p(n)\) là đa thức. Đây là bảo đảm thời gian kỳ vọng đa thức. Nó không đồng nghĩa mọi lần chạy đều có thời gian đa thức.

Nếu \(E[T]\) hữu hạn, bất đẳng thức Markov cho:

\[
P(T\ge aE[T])\le\frac1a
\qquad(a>0).
\]

Do đó, cận kỳ vọng tạo ra một cận xác suất cho các lần chạy rất dài. Tuy nhiên, cận Markov thường khá lỏng. Muốn chứng minh thuật toán chạy trong thời gian đa thức với xác suất rất cao, ta cần một cận đuôi mạnh hơn, chẳng hạn:

\[
P(T(n)>q(n))\le n^{-c}
\]

với \(c>0\) và \(q(n)\) là đa thức thích hợp.

Cần phân biệt:

- **Expected polynomial time:** kỳ vọng thời gian bị chặn bởi một đa thức.
- **Polynomial time with high probability:** xác suất vượt một cận đa thức nhỏ hơn \(n^{-c}\) với hằng số \(c\) mong muốn.
- **Worst-case polynomial time:** mọi lần chạy đều bị chặn bởi một đa thức.

Không thể suy ra cận worst-case từ một cận kỳ vọng.

## 9. Liên hệ với Las Vegas và Monte Carlo

Hai kiểu thuật toán ngẫu nhiên thường được phân biệt theo tính đúng đắn và thời gian chạy.

**Thuật toán Las Vegas** luôn trả về kết quả đúng khi dừng; thời gian chạy phụ thuộc vào các lựa chọn ngẫu nhiên. Khi đánh giá hiệu năng, cần nêu rõ cận thời gian kỳ vọng hoặc cận xác suất cao. Chỉ chứng minh dừng gần như chắc chắn chưa đủ để khẳng định thuật toán hiệu quả theo kỳ vọng.

**Thuật toán Monte Carlo** có giới hạn thời gian chạy đã quy định hoặc được kiểm soát, nhưng có thể trả lời sai với xác suất nhỏ. Phân tích thường tập trung vào xác suất sai và thời gian chạy.

| Thuộc tính | Las Vegas | Monte Carlo |
|---|---|---|
| Kết quả khi dừng | Luôn đúng | Có thể sai với xác suất bị chặn |
| Thời gian chạy | Ngẫu nhiên | Thường có cận thời gian quy định |
| Bảo đảm cần nêu | Kỳ vọng hoặc cận đuôi thời gian | Xác suất sai và thời gian |
| Vấn đề đang xét | Dừng a.s. chưa đủ; cần kiểm tra kỳ vọng | Cần kiểm tra xác suất sai và giới hạn chạy |

Một thuật toán Las Vegas có thể dừng gần như chắc chắn nhưng có kỳ vọng thời gian vô hạn. Khi đó, thuật toán không đáp ứng bảo đảm expected-time hữu hạn dù kết quả đúng mỗi khi nó trả về.

## 10. Cách chứng minh một thuật toán dừng gần như chắc chắn

Một cách thường dùng là xét xác suất thuật toán chưa dừng sau \(t\) bước:

\[
S(t)=P(T>t).
\]

Nếu chứng minh được:

\[
\lim_{t\to\infty}S(t)=0,
\]

thì:

\[
P(T=\infty)=0.
\]

Trong thuật toán có nhiều vòng thử độc lập, nếu mỗi vòng có xác suất thành công cố định \(p>0\), xác suất thất bại sau \(t\) vòng là:

\[
S(t)=(1-p)^t\to0.
\]

Khi đó số vòng đến thành công có phân phối hình học và:

\[
E[T]=\frac1p<\infty.
\]

Nhưng nếu xác suất thành công ở vòng \(t\) là \(p_t\), ta cần xét:

\[
S(n)=\prod_{t=1}^{n}(1-p_t).
\]

Điều kiện \(S(n)\to0\) bảo đảm dừng gần như chắc chắn. Để có kỳ vọng hữu hạn, còn phải chứng minh:

\[
\sum_{n=0}^{\infty}S(n)<\infty.
\]

Ví dụ \(p_t=1/(t+1)\) cho \(S(n)=1/(n+1)\), nên dừng gần như chắc chắn nhưng kỳ vọng vô hạn.

## 11. Những lỗi thường gặp

**Đồng nhất xác suất dừng bằng 1 với kỳ vọng hữu hạn.** Hai đại lượng trả lời hai câu hỏi khác nhau. Phải kiểm tra tổng đuôi hoặc tính trực tiếp kỳ vọng.

**Chỉ chứng minh xác suất chưa dừng tiến về 0.** Điều đó đủ cho dừng gần như chắc chắn, nhưng chưa đủ cho kỳ vọng hữu hạn.

**Bỏ qua các lần chạy cực dài vì chúng hiếm.** Một sự kiện có xác suất rất nhỏ vẫn có thể đóng góp đáng kể nếu chi phí khi xảy ra đủ lớn.

**Chỉ tính thời gian tạo số ngẫu nhiên.** Cần tính toàn bộ công việc sau các lựa chọn ngẫu nhiên, như ví dụ tung xu rồi chạy \(2^G\) bước.

**Dùng xác suất thành công ở một vòng thay cho xác suất thành công có điều kiện.** Nếu quy tắc thay đổi theo trạng thái hoặc số vòng, cần nhân các xác suất tiếp tục có điều kiện một cách đúng đắn.

**Nhầm kỳ vọng hữu hạn với worst-case hữu hạn.** Phân phối hình học có kỳ vọng hữu hạn nhưng không có cận hữu hạn chung cho số lần thử.

**Dùng cận Markov như cận đuôi sắc.** Markov chỉ cho một cận tổng quát dựa trên kỳ vọng; muốn cận xác suất cao mạnh hơn cần thêm cấu trúc phân phối hoặc chứng minh tập trung.

**Không nêu mô hình chi phí.** Một bước chọn ngẫu nhiên, một lần truy cập bộ nhớ hoặc một vòng lặp có thể có chi phí khác nhau trong các mô hình máy. Cần chỉ rõ đơn vị đang đếm.

## 12. Quy trình phân tích thời gian dừng ngẫu nhiên

Khi thuật toán có vòng lặp dừng theo kết quả ngẫu nhiên, hãy làm theo các bước:

1. **Định nghĩa biến thời gian.** Gọi \(T\) là số vòng, số phép thử hoặc số bước máy cho đến khi dừng.
2. **Xác định sự kiện chưa dừng.** Viết \(P(T>t)\) theo các kết quả ngẫu nhiên.
3. **Chứng minh dừng gần như chắc chắn.** Kiểm tra giới hạn \(P(T>t)\to0\).
4. **Kiểm tra kỳ vọng.** Dùng \(E[T]=\sum_{t\ge0}P(T>t)\) hoặc tổng \(\sum_t tP(T=t)\).
5. **Tách các thành phần công việc.** Nếu thuật toán làm thêm công việc sau khi dừng thử ngẫu nhiên, cộng chi phí đó vào biến thời gian.
6. **Tìm cận đuôi.** Xác định xác suất chưa dừng giảm theo hàm mũ, đa thức hay dạng khác.
7. **Nêu loại bảo đảm.** Phân biệt almost-sure termination, finite expected time, expected polynomial time, high probability và worst-case.
8. **Kiểm tra trường hợp biên.** Xác suất dừng bằng 0, bằng 1, thay đổi theo vòng hoặc phụ thuộc trạng thái.

## 13. Tự kiểm tra cách hiểu

**Tình huống 1.** \(P(T<\infty)=1\) nói lên điều gì? Thuật toán dừng với xác suất 1; tập các lần chạy vô hạn có xác suất 0.

**Tình huống 2.** Vì sao điều đó chưa bảo đảm \(E[T]<\infty\)? Vì xác suất chưa dừng có thể tiến về 0 quá chậm, khiến tổng \(\sum_{t\ge0}P(T>t)\) phân kỳ.

**Tình huống 3.** Công thức tổng đuôi của kỳ vọng thời gian nguyên không âm là gì? \(E[T]=\sum_{t=0}^{\infty}P(T>t)\).

**Tình huống 4.** Với đồng xu công bằng, số lần tung đến mặt ngửa có kỳ vọng bao nhiêu? Bằng 2, dù không có cận worst-case hữu hạn cho số lần tung.

**Tình huống 5.** Nếu sau \(G\) lần tung ta làm \(2^G\) bước, vì sao kỳ vọng công việc vô hạn? Vì \(P(G=t)=2^{-t}\), nên \(E[2^G]=\sum_{t\ge1}1=\infty\).

**Tình huống 6.** Nếu \(P(T>t)=1/(t+1)\), thuật toán có dừng gần như chắc chắn không? Có, vì xác suất chưa dừng tiến về 0; nhưng kỳ vọng vô hạn do chuỗi điều hòa phân kỳ.

**Tình huống 7.** Một đuôi giảm theo hàm mũ có bảo đảm kỳ vọng hữu hạn không? Có. Tổng các xác suất chưa dừng bị chặn bởi một chuỗi hình học hội tụ.

**Tình huống 8.** Expected polynomial time có đồng nghĩa worst-case polynomial time không? Không. Một số lần chạy có thể rất dài, miễn đóng góp xác suất của chúng vẫn giữ kỳ vọng trong cận đa thức.

## Kết luận

Dừng gần như chắc chắn chỉ yêu cầu xác suất thuật toán chạy vô hạn bằng 0, tương đương xác suất chưa dừng tiến về 0. Kỳ vọng thời gian hữu hạn đòi hỏi điều kiện mạnh hơn: tổng các xác suất chưa dừng phải hội tụ. Ví dụ tung đồng xu đến mặt ngửa rồi làm \(2^G\) bước cho thấy mọi lần chạy đều hữu hạn với xác suất 1 nhưng kỳ vọng công việc là vô hạn; bước đi ngẫu nhiên đối xứng cũng có thời gian chạm đích gần như chắc chắn nhưng kỳ vọng vô hạn. Khi đánh giá thuật toán ngẫu nhiên, hãy chứng minh riêng xác suất dừng, kỳ vọng thời gian và cận đuôi xác suất thay vì suy ra một bảo đảm từ bảo đảm còn lại.
