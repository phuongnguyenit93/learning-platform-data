# Cận Chernoff và hiện tượng tập trung xác suất

Một phép thử riêng lẻ có thể rất khó dự đoán, nhưng tổng của nhiều phép thử độc lập thường ít lệch xa trung bình so với quy mô của tổng. Đây là một dạng **tập trung xác suất**: khối xác suất ngày càng dồn vào một vùng hẹp theo thang tương đối hoặc theo thang trung bình mẫu.

**Cận Chernoff** định lượng hiện tượng này bằng các bất đẳng thức đuôi dạng mũ. Với số lần thành công của nhiều phép thử độc lập, chúng cho bảo đảm hữu hạn về xác suất vượt tải, thiếu mẫu hoặc sai lệch tỷ lệ, thay vì chỉ nói rằng một giới hạn sẽ đúng khi số phép thử tiến tới vô hạn.

Trong chương **Kỳ vọng và hội tụ**, bài học này suy ra các cận hai phía từ phương pháp hàm mũ, giải thích vai trò của số thành công kỳ vọng và áp dụng vào lấy mẫu, phân tải và nhiều điều kiện đồng thời.

## 1. Tập trung quanh đại lượng nào?

Cho các biến Bernoulli độc lập tương hỗ:

\[
X_i\in\{0,1\},\qquad P(X_i=1)=p_i,
\qquad i=1,\ldots,n.
\]

Đặt:

\[
S=\sum_{i=1}^{n}X_i,
\qquad
\mu=\mathbb E[S]=\sum_{i=1}^{n}p_i.
\]

Các xác suất \(p_i\) có thể khác nhau. Ta không cần giả thiết cùng phân bố để có các cận Chernoff trong phần chính.

Nếu mọi \(p_i=p\), thì \(S\sim\operatorname{Bin}(n,p)\) và \(\mu=np\). Nếu chúng khác nhau, tổng thường không có phân phối nhị thức với một tham số cố định, nhưng vẫn có thể được đánh giá bởi cùng kiểu cận.

Ta quan tâm các biến cố:

\[
S\ge(1+\delta)\mu
\]

hoặc:

\[
S\le(1-\delta)\mu.
\]

Ở đây \(\delta\) đo **độ lệch tương đối so với trung bình**. Với \(\mu=1000,\delta=0{,}2\), hai ngưỡng là 1200 và 800.

Trong phần cận tương đối, giả sử \(\mu>0\). Nếu \(\mu=0\), mọi \(p_i=0\), nên \(S=0\) với xác suất 1 và nên xử lý trực tiếp.

## 2. Nguyên lý Chernoff: nâng hàm mũ rồi dùng Markov

Với \(t>0\), hàm \(e^{tx}\) tăng. Do đó:

\[
P(S\ge a)=P(e^{tS}\ge e^{ta}).
\]

Áp dụng bất đẳng thức Markov cho biến không âm \(e^{tS}\):

\[
\boxed{P(S\ge a)\le e^{-ta}\mathbb E[e^{tS}].}
\]

Bất đẳng thức đúng với mọi tham số dương có kỳ vọng hữu hạn. Với tổng Bernoulli hữu hạn, kỳ vọng này hữu hạn với mọi \(t\in\mathbb R\).

Có thể chọn hoặc tối ưu \(t\) để giảm cận. Phương pháp này được gọi là phương pháp Chernoff. Các công thức thường mang tên “cận Chernoff” là những kết quả cụ thể sau khi khống chế kỳ vọng hàm mũ và chọn tham số.

### 2.1. Chỗ cần dùng độc lập

Vì các \(X_i\) độc lập tương hỗ:

\[
\mathbb E[e^{tS}]
=\mathbb E\left[\prod_i e^{tX_i}\right]
=\prod_i\mathbb E[e^{tX_i}].
\]

Mỗi \(X_i\) là Bernoulli nên:

\[
\mathbb E[e^{tX_i}]=1-p_i+p_ie^t
=1+p_i(e^t-1).
\]

Dùng bất đẳng thức \(1+u\le e^u\):

\[
\begin{aligned}
\mathbb E[e^{tS}]
&=\prod_i\bigl(1+p_i(e^t-1)\bigr)\\
&\le\prod_i\exp\bigl(p_i(e^t-1)\bigr)\\
&=\exp\bigl(\mu(e^t-1)\bigr).
\end{aligned}
\]

Vì vậy:

\[
\boxed{\mathbb E[e^{tS}]\le\exp(\mu(e^t-1)).}
\]

Cận MGF này đúng cả khi \(t<0\). Nó chỉ giữ lại \(\mu\), nên thuận tiện dù các \(p_i\) không giống nhau, nhưng có thể bỏ bớt thông tin giúp tạo cận chặt hơn.

## 3. Cận đuôi phải dạng nhân

Với \(\delta>0\), đặt \(a=(1+\delta)\mu\). Từ hai bất đẳng thức trên:

\[
P(S\ge(1+\delta)\mu)
\le\exp\bigl(\mu(e^t-1)-t(1+\delta)\mu\bigr).
\]

Tối ưu số mũ theo \(t>0\). Đạo hàm bằng 0 khi:

\[
e^t=1+\delta,
\qquad t=\log(1+\delta).
\]

Thay vào cho:

\[
\boxed{
P(S\ge(1+\delta)\mu)
\le
\left(\frac{e^{\delta}}{(1+\delta)^{1+\delta}}\right)^{\mu}.
}
\]

Viết theo hàm:

\[
h_+(\delta)=(1+\delta)\log(1+\delta)-\delta,
\]

ta có:

\[
\boxed{P(S\ge(1+\delta)\mu)\le e^{-\mu h_+(\delta)}.}
\]

Với \(\delta>0\), \(h_+(\delta)>0\), nên cận giảm theo hàm mũ khi \(\mu\) tăng và độ lệch tương đối được giữ cố định.

### 3.1. Dạng đơn giản dễ dùng

Một đánh giá tiện lợi là:

\[
h_+(\delta)\ge\frac{\delta^2}{2+\delta},\qquad \delta>0.
\]

Do đó:

\[
\boxed{
P(S\ge(1+\delta)\mu)
\le\exp\left(-\frac{\mu\delta^2}{2+\delta}\right).
}
\]

Riêng với \(0<\delta\le1\), vì \(2+\delta\le3\):

\[
\boxed{
P(S\ge(1+\delta)\mu)
\le e^{-\mu\delta^2/3}.
}
\]

Đây là một cận đơn giản hóa. Nó thường kém chặt hơn biểu thức có \(h_+\), nhưng dễ giải ngược để chọn số mẫu hoặc ngân sách hệ thống.

Nếu ngưỡng vượt \(n\), xác suất thật bằng 0 vì \(S\le n\). Khi đó nên dùng ngay thông tin miền giá trị; không cần giữ một cận dương yếu hơn.

## 4. Cận đuôi trái

Với \(0<\delta<1\), ta muốn đánh giá:

\[
P(S\le(1-\delta)\mu).
\]

Dùng tham số \(t>0\) cho biến \(e^{-tS}\). Hàm này giảm theo \(S\), nên:

\[
\{S\le(1-\delta)\mu\}
=\{e^{-tS}\ge e^{-t(1-\delta)\mu}\}.
\]

Markov và cận MGF ở tham số âm cho:

\[
P(S\le(1-\delta)\mu)
\le\exp\bigl(t(1-\delta)\mu+\mu(e^{-t}-1)\bigr).
\]

Tối ưu tại:

\[
e^{-t}=1-\delta,
\qquad t=-\log(1-\delta).
\]

Suy ra:

\[
\boxed{
P(S\le(1-\delta)\mu)
\le
\left(\frac{e^{-\delta}}{(1-\delta)^{1-\delta}}\right)^{\mu}.
}
\]

Với:

\[
h_-(\delta)=\delta+(1-\delta)\log(1-\delta),
\]

cận là \(e^{-\mu h_-(\delta)}\). Dùng:

\[
h_-(\delta)\ge\frac{\delta^2}{2}
\]

cho dạng thường dùng:

\[
\boxed{
P(S\le(1-\delta)\mu)
\le e^{-\mu\delta^2/2},\qquad 0<\delta<1.
}
\]

Ở \(\delta=1\), sự kiện là \(S=0\). Có thể xử lý trực tiếp:

\[
P(S=0)=\prod_i(1-p_i)\le e^{-\mu}.
\]

Nếu \(\delta>1\), ngưỡng \((1-\delta)\mu\) âm và sự kiện không thể xảy ra. Không dùng máy móc biểu thức chứa \(\log(1-\delta)\) ngoài miền xác định.

## 5. Cận hai phía và cách đọc mức tập trung

Cận hợp cho:

\[
\begin{aligned}
P(|S-\mu|\ge\delta\mu)
&\le P(S\ge(1+\delta)\mu)\\
&\quad+P(S\le(1-\delta)\mu).
\end{aligned}
\]

Với \(0<\delta<1\), dùng hai dạng đơn giản và lấy hằng số chung:

\[
\boxed{
P(|S-\mu|\ge\delta\mu)
\le\min\left(1,2e^{-\mu\delta^2/3}\right).
}
\]

Hệ số 2 đến từ cộng hai đuôi. Không cần giả định hai đuôi độc lập, và hai xác suất đuôi không nhất thiết bằng nhau.

### 5.1. Ví dụ số

Có 10.000 phép thử độc lập, mỗi phép thành công với xác suất 0,1. Khi đó:

\[
\mu=1000.
\]

Với \(\delta=0{,}2\):

\[
P(|S-1000|\ge200)
\le2e^{-1000\cdot0{,}2^2/3}
\approx3{,}24\cdot10^{-6}.
\]

Trong mô hình này, xác suất số thành công lệch trung bình ít nhất 200 không vượt cận đã cho.

Đây không phải xác suất chính xác của một khối hoặc một khoảng nhị thức. Dùng biểu thức \(h_+\), \(h_-\) hoặc công thức nhị thức có thể cho đánh giá chặt hơn.

### 5.2. “Tập trung” không có nghĩa tổng trở thành hằng

Nếu \(S\sim\operatorname{Bin}(n,p)\), độ lệch chuẩn là \(\sqrt{np(1-p)}\), thường tăng theo \(\sqrt n\). Tổng vẫn có thể dao động nhiều đơn vị hơn khi \(n\) lớn.

Điều giảm là độ dao động **tương đối** so với trung bình \(np\), hoặc độ dao động của tỷ lệ \(S/n\). Không được hiểu tập trung là mọi lần chạy cuối cùng cho cùng một số nguyên.

## 6. Vai trò của số thành công kỳ vọng

Trong cận tương đối, đại lượng quyết định số mũ là \(\mu\delta^2\), không chỉ là số phép thử \(n\).

Giữ cùng dung sai tương đối \(\delta\), muốn cận hai phía không quá \(\alpha\in(0,1)\), một điều kiện đủ là:

\[
2e^{-\mu\delta^2/3}\le\alpha.
\]

Tương đương:

\[
\boxed{\mu\ge\frac3{\delta^2}\log\frac2\alpha.}
\]

Với xác suất chung \(p>0\), \(\mu=np\), nên:

\[
\boxed{n\ge\frac3{p\delta^2}\log\frac2\alpha.}
\]

Để ước lượng tương đối một sự kiện hiếm, cần đủ nhiều **lần xuất hiện kỳ vọng**, không chỉ một số lượng mẫu trông có vẻ lớn.

Nếu \(p=10^{-6}\) và \(n=10^6\), ta có một triệu phép thử nhưng chỉ \(\mu=1\). Không nên kỳ vọng tỷ lệ quan sát có độ chính xác tương đối cao chỉ vì \(n\) lớn.

### Khi chưa biết \(p\)

Công thức chọn \(n\) dựa trên \(p\) không trực tiếp dùng được nếu tham số chưa biết. Nếu có cận dưới đã được xác lập \(p\ge p_{\min}>0\), dùng \(p_{\min}\) cho một số mẫu đủ bảo đảm cận tương đối trong phạm vi đó.

Không thay \(p\) bằng một ước lượng từ chính dữ liệu rồi coi mọi bảo đảm thiết kế mẫu vẫn giữ nguyên mà chưa có phân tích bổ sung.

## 7. Độ lệch cộng và liên hệ với Hoeffding

Không phải câu hỏi nào cũng dùng độ lệch theo tỷ lệ của trung bình. Đôi khi ta muốn:

\[
P(S-\mu\ge u)
\]

với \(u>0\) cố định theo đơn vị số đếm.

Từ cận đuôi phải với \(\delta=u/\mu\):

\[
\boxed{
P(S-\mu\ge u)
\le\exp\left(-\frac{u^2}{2\mu+u}\right).
}
\]

Đây là một dạng cộng suy ra trực tiếp từ cận Chernoff tương đối.

### 7.1. Một cận khác cho biến bị chặn

Với các biến độc lập \(X_i\in[0,1]\), bất đẳng thức Hoeffding cho:

\[
P(S-\mu\ge u)\le e^{-2u^2/n},
\]

và:

\[
\boxed{
P(|S-\mu|\ge u)
\le\min(1,2e^{-2u^2/n}).
}
\]

Có thể chứng minh bằng cùng phương pháp hàm mũ, dùng bổ đề khống chế MGF đã trừ trung bình:

\[
\mathbb E[e^{t(X_i-\mathbb E[X_i])}]\le e^{t^2/8}.
\]

Nhân các cận rồi tối ưu \(t\) sẽ thu được số mũ trên.

Hai cận dùng thông tin khác nhau. Cận dựa vào \(\mu\) có thể hữu ích khi tổng kỳ vọng nhỏ so với \(n\); Hoeffding dùng miền bị chặn và cho một bảo đảm cộng không cần biết từng \(p_i\).

### 7.2. Ước lượng xác suất với dung sai tuyệt đối

Với \(X_i\) Bernoulli độc lập cùng \(p\), đặt:

\[
\widehat p=\frac Sn.
\]

Chọn \(u=n\varepsilon\):

\[
\boxed{
P(|\widehat p-p|\ge\varepsilon)
\le2e^{-2n\varepsilon^2}.
}
\]

Muốn cận không vượt \(\alpha\), chỉ cần:

\[
\boxed{n\ge\frac1{2\varepsilon^2}\log\frac2\alpha.}
\]

Khác với bảo đảm tương đối, số mẫu đủ ở đây không chứa \(1/p\). Nhưng dung sai tuyệt đối nhỏ có thể vẫn rất lớn so với một xác suất hiếm. Chẳng hạn, sai số tuyệt đối 0,01 không phải một đánh giá tương đối chính xác cho \(p=10^{-6}\).

## 8. Mở rộng từ chỉ báo sang các biến trong \([0,1]\)

Các dạng Chernoff nhân ở trên còn đúng cho tổng các biến độc lập nhận giá trị trong \([0,1]\), với \(\mu\) là tổng kỳ vọng.

Lý do là với \(x\in[0,1]\), tính lồi của hàm mũ cho:

\[
e^{tx}\le(1-x)e^0+xe^t=1+x(e^t-1).
\]

Lấy kỳ vọng:

\[
\mathbb E[e^{tX_i}]
\le1+\mathbb E[X_i](e^t-1)
\le\exp(\mathbb E[X_i](e^t-1)).
\]

Sau đó các bước nhân MGF, áp dụng Markov và tối ưu vẫn giống nhau.

Điều này không nói tổng của các biến trong \([0,1]\) có phân phối nhị thức. Nó nói một **cận** có thể áp dụng cho một lớp rộng hơn phân phối được dùng để suy ra đầu tiên.

Nếu các biến nằm trong khoảng khác, cần đổi thang hoặc dùng phiên bản khống chế MGF phù hợp. Không áp nguyên công thức \([0,1]\) cho chi phí không bị chặn mà chưa chứng minh điều kiện cần thiết.

## 9. Ứng dụng phân tải và cận cho tải lớn nhất

Giả sử \(n\) tác vụ được gán độc lập và đều vào \(m\) máy. Gọi \(L_j\) là số tác vụ vào máy thứ \(j\).

Với một máy cố định, chỉ báo mỗi tác vụ vào máy đó là Bernoulli với xác suất \(1/m\), độc lập theo tác vụ. Do đó:

\[
L_j\sim\operatorname{Bin}\left(n,\frac1m\right),
\qquad
\mu=\frac nm.
\]

Với \(0<\delta\le1\):

\[
P(L_j\ge(1+\delta)\mu)\le e^{-\mu\delta^2/3}.
\]

Muốn kiểm soát **bất kỳ máy nào** vượt ngưỡng, dùng cận hợp:

\[
\boxed{
P\left(\max_{1\le j\le m}L_j\ge(1+\delta)\mu\right)
\le\min(1,me^{-\mu\delta^2/3}).
}
\]

### 9.1. Phân biệt hai mức độc lập

Các tải \(L_1,\ldots,L_m\) phụ thuộc vì tổng bằng \(n\). Điều đó không cản trở cận hợp giữa các máy.

Độc lập cần dùng ở đây là độc lập giữa những lựa chọn gán của các tác vụ, để có cận cho tải **mỗi máy**. Không cần các tải của máy độc lập để cộng các xác suất đuôi.

### 9.2. Ví dụ số

Gán 100.000 tác vụ vào 100 máy, độc lập và đều. Tải trung bình mỗi máy là 1000. Với ngưỡng 1200, \(\delta=0{,}2\):

\[
P(\text{có máy nhận ít nhất 1200 tác vụ})
\le100e^{-1000\cdot0{,}2^2/3}
\approx1{,}62\cdot10^{-4}.
\]

Bảo đảm thuộc mô hình gán đều độc lập. Nếu các tác vụ theo nhóm luôn được gán cùng máy, hoặc bộ gán thiên lệch, phải phân tích lại chỉ báo tải trước khi dùng công thức.

## 10. Nhiều ước lượng cần đồng thời chính xác

Giả sử có \(m\) tỷ lệ \(p_1,\ldots,p_m\) cần ước lượng. Với mỗi tỷ lệ, có một ước lượng từ \(n\) chỉ báo độc lập cùng xác suất tương ứng, và:

\[
P(|\widehat p_j-p_j|\ge\varepsilon)
\le2e^{-2n\varepsilon^2}.
\]

Các ước lượng khác nhau có thể phụ thuộc, chẳng hạn được tính trên những kết quả có liên quan. Cận hợp vẫn cho:

\[
P\left(\exists j:|\widehat p_j-p_j|\ge\varepsilon\right)
\le2me^{-2n\varepsilon^2}.
\]

Để toàn bộ \(m\) ước lượng đồng thời đạt dung sai với xác suất ít nhất \(1-\alpha\), một điều kiện đủ là:

\[
\boxed{n\ge\frac1{2\varepsilon^2}\log\frac{2m}{\alpha}.}
\]

Số điều kiện xuất hiện trong logarit sau khi dùng cận đuôi mũ. Đây là một lý do hiện tượng tập trung hữu ích khi phải kiểm soát nhiều phần của thuật toán cùng lúc.

Phải kiểm tra rằng cận cho từng ước lượng đúng trong cơ chế thực. Nếu chọn các câu hỏi sau khi đã xem chính dữ liệu dùng để trả lời, không mặc nhiên xem đó là \(m\) câu hỏi cố định với các bảo đảm cũ.

## 11. Vì sao độc lập là giả thiết quyết định?

Cho một bit \(B\) cân bằng, và đặt:

\[
X_1=\cdots=X_n=B.
\]

Mỗi biến riêng lẻ có xác suất thành công \(1/2\), nhưng chúng phụ thuộc hoàn toàn. Tổng là:

\[
S=nB,
\qquad
\mu=\frac n2.
\]

Với \(\delta=1/2\):

\[
P\left(S\ge\frac{3n}{4}\right)=\frac12.
\]

Nếu dùng sai cận Chernoff như thể các biến độc lập, cận sẽ giảm theo hàm mũ của \(n\), cuối cùng nhỏ hơn \(1/2\), mâu thuẫn với xác suất thật.

Ví dụ cho thấy cùng các xác suất biên không đủ. Thêm nhiều bản sao của cùng một nguồn ngẫu nhiên không tạo ra hiện tượng tập trung như thêm nhiều phép thử độc lập.

Một số mô hình phụ thuộc có các cận tập trung riêng, chẳng hạn dựa trên cấu trúc phụ thuộc âm hoặc martingale. Muốn dùng chúng phải nêu và chứng minh điều kiện tương ứng; không mở rộng tự động các công thức độc lập.

## 12. Cận hữu hạn, hội tụ và xấp xỉ là những phát biểu khác nhau

### 12.1. So với Chebyshev

Với tổng Bernoulli độc lập có cùng \(p\), Chebyshev cho:

\[
P(|S-np|\ge\delta np)
\le\frac{np(1-p)}{\delta^2n^2p^2}
=\frac{1-p}{\delta^2np}.
\]

Cận này giảm theo nghịch đảo \(n\) khi \(p,\delta\) cố định. Chernoff cho cận dạng mũ theo \(np\), có thể nhỏ hơn nhiều ở chế độ phù hợp.

Sự cải thiện dựa vào thông tin mạnh hơn: biến bị chặn và cấu trúc độc lập cho phép kiểm soát MGF. Chebyshev áp dụng trong lớp rộng hơn chỉ cần phương sai hữu hạn.

### 12.2. So với luật số lớn

Nếu cận \(P(|\widehat p-p|\ge\varepsilon)\) tiến về 0, ta có một dạng hội tụ theo xác suất. Chernoff hoặc Hoeffding còn cung cấp tốc độ cụ thể theo số mẫu, giúp chọn một \(n\) hữu hạn cho mục tiêu \(\varepsilon,\alpha\).

Hội tụ không đồng nghĩa sai số giảm sau mỗi lần thêm mẫu trên từng đường chạy. Một ước lượng cụ thể có thể tạm xa tham số hơn khi nhận thêm quan sát.

### 12.3. So với xấp xỉ chuẩn

Xấp xỉ chuẩn cho một cách ước lượng xác suất dựa trên phân bố giới hạn trong những điều kiện phù hợp. Cận Chernoff cho một bảo đảm một phía hữu hạn trực tiếp dưới giả thiết của nó.

Một xấp xỉ có thể gần giá trị thật hơn một cận đơn giản, nhưng nếu cần một bảo đảm cực nhỏ, phải kiểm soát sai số xấp xỉ. Không coi một con số đuôi từ xấp xỉ là một cận đã được chứng minh nếu chưa có lập luận đó.

## 13. Chọn công thức và đọc kết quả đúng

Một quy trình thực hành gồm:

1. Viết tổng \(S=\sum_iX_i\), nêu miền của từng biến và quan hệ độc lập.
2. Tính \(\mu\); phân biệt độ lệch cộng \(u\) với độ lệch tương đối \(\delta=u/\mu\).
3. Chọn đuôi phải, đuôi trái hay hai phía, kiểm tra miền của \(\delta\).
4. Dùng cận đủ cho mục tiêu; giữ biểu thức tối ưu nếu dạng đơn giản quá lỏng.
5. Nếu cần nhiều điều kiện, áp dụng cận hợp và tính lại ngân sách xác suất toàn bộ.
6. Chặn cận trên bởi 1 và kiểm tra ngưỡng theo miền giá trị của tổng.
7. Diễn giải là một bảo đảm theo mô hình, không phải xác suất chính xác hoặc một kết quả chắc chắn của lần chạy cụ thể.

Nếu một cận lớn hơn mức mục tiêu, điều đó chỉ có nghĩa phép phân tích hiện tại chưa chứng minh được bảo đảm. Xác suất thật vẫn có thể nhỏ hơn nhiều. Có thể dùng cận chặt hơn, công thức chính xác hoặc thêm thông tin hợp lệ về cơ chế.

## 14. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Chỉ cần mỗi phép thử có cùng xác suất là dùng Chernoff | Cần độc lập phù hợp hoặc một định lý riêng cho cấu trúc phụ thuộc. |
| Dùng \(n\) thay \(\mu\) trong cận tương đối | Số mũ chuẩn ở đây dựa vào tổng kỳ vọng \(\mu\). |
| Cận \(e^{-\mu\delta^2/3}\) đúng cho mọi \(\delta>0\) | Dạng đơn giản này được nêu cho \(0<\delta\le1\); ngoài miền dùng dạng tổng quát. |
| Dùng biểu thức đuôi trái với \(\delta>1\) | Ngưỡng âm làm sự kiện bất khả thi; logarit trong công thức không còn phù hợp. |
| Tập trung nghĩa tổng không còn dao động | Tổng có thể dao động nhiều đơn vị, trong khi sai lệch tương đối giảm. |
| Cận hai phía đòi hỏi hai đuôi độc lập | Chỉ cần cận hợp. |
| Tải các máy phụ thuộc thì không dùng được cận hợp | Cận hợp không yêu cầu độc lập giữa các sự kiện vượt tải. |
| Chuẩn hóa bằng một ước lượng thay tham số thật vẫn giữ nguyên mọi bảo đảm | Cần phân tích sự ngẫu nhiên của ước lượng đó. |
| Thấy cận lớn thì xác suất thật cũng lớn | Cận trên lỏng không cho cận dưới tương ứng. |

## 15. Bài tập tự kiểm tra

### Bài 1: Độ lệch tương đối

Một tổng có kỳ vọng 500. Ngưỡng đuôi phải là 600. Xác định \(\delta\) và viết cận đơn giản.

**Gợi ý đối chiếu:** \(\delta=(600-500)/500=0{,}2\). Cận là \(e^{-500\cdot0{,}2^2/3}=e^{-20/3}\), nếu tổng thỏa các giả thiết.

### Bài 2: Đuôi trái

Với cùng tổng ở Bài 1, đánh giá xác suất không vượt 400 bằng dạng đơn giản.

**Gợi ý đối chiếu:** \(\delta=0{,}2\), nên cận là \(e^{-500\cdot0{,}2^2/2}=e^{-10}\).

### Bài 3: Chọn số mẫu theo sai số tuyệt đối

Một tỷ lệ được ước lượng từ \(n\) chỉ báo độc lập cùng tham số. Muốn xác suất sai số ít nhất \(\varepsilon\) không quá \(\alpha\), dùng cận Hoeffding để viết điều kiện đủ cho \(n\).

**Gợi ý đối chiếu:** \(n\ge\log(2/\alpha)/(2\varepsilon^2)\), sau đó làm tròn lên số nguyên.

### Bài 4: Nhiều máy

Mỗi tải máy có cận vượt ngưỡng bằng \(10^{-8}\). Có 1000 máy. Không biết các tải độc lập hay không. Cận hợp cho xác suất có máy vượt ngưỡng là bao nhiêu?

**Gợi ý đối chiếu:** Không quá \(1000\cdot10^{-8}=10^{-5}\), miễn các cận từng máy đã đúng.

### Bài 5: Sự kiện hiếm

Có \(n=10^6\) phép thử độc lập với xác suất thành công \(p=10^{-6}\). Vì sao số mẫu lớn chưa đủ để bảo đảm sai số tương đối nhỏ của tỷ lệ?

**Gợi ý đối chiếu:** Tổng số thành công kỳ vọng chỉ bằng 1. Cận tương đối phụ thuộc \(np\), không chỉ số phép thử.

### Bài 6: Phụ thuộc chung

Có 100 kết quả đều được sao chép từ cùng một bit cân bằng. Có được dùng cận hai phía như một tổng 100 Bernoulli độc lập không?

**Gợi ý đối chiếu:** Không. Tổng chỉ nhận 0 hoặc 100, mỗi giá trị xác suất \(1/2\); các biến phụ thuộc hoàn toàn.

### Bài 7: Cận hay giá trị thật?

Một cận Chernoff cho xác suất lỗi bằng \(0{,}02\), trong khi mục tiêu là \(0{,}001\). Có thể kết luận xác suất thật vượt mục tiêu không?

**Gợi ý đối chiếu:** Không. Chỉ biết cận này chưa đủ chứng minh mục tiêu. Cần tính chính xác hoặc tìm một đánh giá tốt hơn để quyết định.

## 16. Những điều cần nắm vững

Cận Chernoff xuất phát từ Markov áp dụng cho hàm mũ, rồi dùng độc lập để phân tích MGF của tổng. Với tổng Bernoulli độc lập, các dạng nhân đánh giá độ lệch so với tổng kỳ vọng \(\mu\), kể cả khi xác suất thành công giữa các lần khác nhau.

Số mũ chứa \(\mu\delta^2\) trong những dạng đơn giản, cho thấy vai trò của số thành công kỳ vọng và dung sai tương đối. Với sai số tuyệt đối của tỷ lệ, cận Hoeffding cho một bảo đảm dựa vào số mẫu và miền bị chặn.

Hiện tượng tập trung giúp chứng minh nhiều điều kiện cùng đúng bằng cách kết hợp cận đuôi với cận hợp. Mọi kết luận đều cần giữ đúng giả thiết độc lập, miền tham số và cách đọc cận trên. Một bảo đảm hữu hạn được chứng minh khác với một giá trị xác suất chính xác, một xấp xỉ hoặc một khẳng định rằng mọi lần chạy đều gần trung bình.