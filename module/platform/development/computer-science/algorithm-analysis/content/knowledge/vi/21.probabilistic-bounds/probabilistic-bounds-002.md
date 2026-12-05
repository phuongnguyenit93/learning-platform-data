# Bất đẳng thức Markov cho biến ngẫu nhiên không âm

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Nội dung còn bao gồm cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Cận xác suất**. Khi phân tích một thuật toán ngẫu nhiên, ta thường biết hoặc chứng minh được kỳ vọng của thời gian chạy, số phép so sánh, số lần va chạm hay lượng bộ nhớ sử dụng. Nhưng kỳ vọng không cho biết trực tiếp xác suất một lần chạy vượt quá một ngưỡng cụ thể.

Bất đẳng thức Markov chuyển một cận kỳ vọng thành một cận xác suất cho phần đuôi của biến ngẫu nhiên không âm:

\[
\boxed{P(X\geq a)\leq\frac{\mathbb E[X]}a,\qquad a>0}
\]

Công thức rất đơn giản, không yêu cầu các biến độc lập và chỉ cần kỳ vọng hữu hạn. Đổi lại, cận thường khá lỏng. Nó đặc biệt hữu ích khi ta chỉ biết kỳ vọng mà chưa có thông tin về phương sai, phân bố đầy đủ hoặc cấu trúc độc lập.

Trong phân tích thuật toán, Markov giúp trả lời các câu hỏi như: nếu thời gian chạy kỳ vọng không vượt quá g(n), xác suất một lần chạy tốn ít nhất k·g(n) là bao nhiêu? Nếu số lỗi kỳ vọng nhỏ, xác suất có nhiều lỗi cùng lúc bị chặn thế nào? Bài học trình bày điều kiện, chứng minh, cách chọn ngưỡng, ví dụ và giới hạn của bất đẳng thức.

## 1. Biến ngẫu nhiên không âm và kỳ vọng

Bất đẳng thức Markov áp dụng cho biến ngẫu nhiên X thỏa:

\[
X\geq0
\]

với xác suất 1, và có kỳ vọng hữu hạn:

\[
\mathbb E[X]<\infty
\]

Trong thuật toán, các đại lượng tự nhiên không âm thường gặp gồm:

- Thời gian chạy hoặc số bước thực hiện.
- Số phép so sánh, số lần đổi chỗ hoặc số lần va chạm.
- Số đỉnh, cạnh hoặc phần tử được thăm.
- Số lần cấp phát hoặc số thao tác I/O.
- Lượng bộ nhớ được sử dụng.
- Số tác vụ bị trễ hoặc số yêu cầu chưa hoàn thành.

Các đại lượng này không thể âm, nên thường phù hợp trực tiếp với Markov.

### 1.1. Kỳ vọng hữu hạn

Với biến ngẫu nhiên rời rạc không âm:

\[
\mathbb E[X]=\sum_x xP(X=x)
\]

Nếu tổng này hữu hạn, ta có thể dùng Markov. Nếu kỳ vọng vô hạn, công thức chỉ cho cận vô ích.

Ví dụ, nếu X là số phép so sánh của một thuật toán trên đầu vào cố định nhưng lựa chọn ngẫu nhiên, ta lấy kỳ vọng theo các lựa chọn ngẫu nhiên của thuật toán. Nếu X là thời gian chạy trên đầu vào ngẫu nhiên, ta lấy kỳ vọng theo phân bố đầu vào. Phải nêu rõ nguồn ngẫu nhiên đang được xét.

### 1.2. Ngưỡng phải dương

Ngưỡng a trong công thức phải thỏa \(a>0\). Nếu a = 0, phép chia không xác định và sự kiện \(X\geq0\) xảy ra với xác suất 1 nên không cần cận Markov.

Nếu \(a\) rất nhỏ so với kỳ vọng, tỉ số \(\mathbb E[X]/a\) có thể lớn hơn 1. Vì xác suất không vượt quá 1, ta có thể viết cận hữu ích hơn:

\[
P(X\geq a)\leq
\min\left(1,\frac{\mathbb E[X]}a\right)
\]

### 1.3. Đơn vị phải nhất quán

Nếu X đo bằng mili giây, a cũng phải là mili giây. Nếu X là số phép so sánh, a là ngưỡng số phép so sánh. Tỉ số trong Markov không có đơn vị.

Không thể chia kỳ vọng thời gian cho một ngưỡng đo bằng byte hoặc số đỉnh mà không có phép quy đổi có ý nghĩa.

## 2. Phát biểu bất đẳng thức Markov

**Bất đẳng thức Markov.** Cho X là biến ngẫu nhiên không âm có kỳ vọng hữu hạn. Với mọi \(a>0\):

\[
\boxed{
P(X\geq a)\leq\frac{\mathbb E[X]}a
}
\]

Ý nghĩa: xác suất X đạt hoặc vượt ngưỡng a không thể lớn hơn kỳ vọng của X chia cho ngưỡng đó.

Nếu kỳ vọng bằng μ, chọn ngưỡng \(a=k\mu\) với k > 0:

\[
P(X\geq k\mu)\leq\frac1k
\]

Khi ngưỡng lớn gấp 10 lần kỳ vọng, xác suất vượt ngưỡng không quá 1/10. Khi ngưỡng lớn gấp 100 lần kỳ vọng, xác suất đó không quá 1/100.

### 2.1. Dạng dùng kỳ vọng bị chặn trên

Trong phân tích thuật toán, ta thường chỉ chứng minh được:

\[
\mathbb E[X]\leq g(n)
\]

Khi đó:

\[
P(X\geq a)\leq\frac{g(n)}a
\]

Với \(0<\delta<1\), chọn:

\[
a=\frac{g(n)}{\delta}
\]

ta được:

\[
\boxed{
P\left(X\geq\frac{g(n)}{\delta}\right)\leq\delta
}
\]

Tương đương, với xác suất ít nhất \(1-\delta\), X nhỏ hơn \(g(n)/\delta\).

Đây là cách biến cận kỳ vọng thành bảo đảm xác suất. Hệ số \(1/\delta\) là giá phải trả khi muốn xác suất thất bại nhỏ hơn.

### 2.2. Dạng cho biến nguyên không âm

Nếu X là số bước hoặc số lỗi nguyên không âm, ngưỡng a có thể không nguyên. Vì X nhận giá trị nguyên:

\[
P(X\geq a)=P(X\geq\lceil a\rceil)
\]

Ta có thể áp dụng Markov với ngưỡng nguyên k > 0:

\[
P(X\geq k)\leq\frac{\mathbb E[X]}k
\]

Không cần làm tròn trong công thức nếu a đã là một ngưỡng thực có ý nghĩa.

### 2.3. Markov không yêu cầu độc lập

Markov áp dụng cho một biến ngẫu nhiên X. X có thể được tạo từ nhiều thành phần phụ thuộc nhau. Chỉ cần X không âm và kỳ vọng hữu hạn.

Ví dụ, số lần va chạm tổng cộng trong bảng băm có thể là tổng các chỉ báo va chạm phụ thuộc nhau. Ta vẫn có thể áp dụng Markov lên tổng đó sau khi đã tính hoặc chặn kỳ vọng của nó.

## 3. Chứng minh bằng biến chỉ báo

Đặt biến chỉ báo của sự kiện \(X\geq a\):

\[
I=
\begin{cases}
1,&X\geq a\\
0,&X<a
\end{cases}
\]

Vì X không âm, trên mọi kết quả:

\[
X\geq aI
\]

Thật vậy:

- Nếu X ≥ a, I = 1 nên \(aI=a\leq X\).
- Nếu X < a, I = 0 nên \(aI=0\leq X\).

Lấy kỳ vọng hai vế:

\[
\mathbb E[X]\geq a\mathbb E[I]
\]

Kỳ vọng của biến chỉ báo bằng xác suất sự kiện:

\[
\mathbb E[I]=P(X\geq a)
\]

Do đó:

\[
\mathbb E[X]\geq aP(X\geq a)
\]

Chia hai vế cho a > 0:

\[
\boxed{
P(X\geq a)\leq\frac{\mathbb E[X]}a
}
\]

Đó là chứng minh Markov.

### 3.1. Chứng minh bằng phân tách tổng kỳ vọng

Với X rời rạc không âm, ta cũng có thể tách kỳ vọng thành hai miền:

\[
\mathbb E[X]
=\sum_{x<a}xP(X=x)+
\sum_{x\geq a}xP(X=x)
\]

Hạng thứ nhất không âm. Trong hạng thứ hai, mọi x đều ít nhất a, nên:

\[
\mathbb E[X]\geq
a\sum_{x\geq a}P(X=x)
\]

Tổng xác suất ở vế phải chính là \(P(X\geq a)\). Suy ra cùng công thức.

### 3.2. Trực giác hình học

Nếu một phần đáng kể xác suất nằm ở các giá trị rất lớn, các giá trị đó đóng góp nhiều vào kỳ vọng. Vì kỳ vọng đã bị chặn, xác suất của vùng vượt ngưỡng không thể quá lớn.

Markov không cần biết phần xác suất còn lại phân bố thế nào. Nó chỉ dùng một thông tin tổng hợp là diện tích trung bình của X, nên thường không tận dụng được hình dạng chi tiết của phân bố.

## 4. Khi nào cận Markov chặt?

Markov có thể đạt dấu bằng. Xét biến ngẫu nhiên:

\[
X=
\begin{cases}
a,&\text{với xác suất }p\\
0,&\text{với xác suất }1-p
\end{cases}
\]

Khi đó:

\[
\mathbb E[X]=ap
\]

và:

\[
P(X\geq a)=p
\]

Do đó:

\[
P(X\geq a)=\frac{\mathbb E[X]}a
\]

Vậy không thể cải thiện cận Markov nếu chỉ biết X không âm và kỳ vọng của nó; cần thêm thông tin về phân bố hoặc mômen.

### 4.1. Ví dụ cận lỏng

Giả sử X bằng 1 với xác suất 0,99 và bằng 100 với xác suất 0,01. Khi đó:

\[
\mathbb E[X]=0.99+1=1.99
\]

Với ngưỡng a = 10, Markov cho:

\[
P(X\geq10)\leq\frac{1.99}{10}=0.199
\]

Xác suất thực tế là 0,01. Cận 0,199 đúng nhưng lỏng gần 20 lần.

Markov chỉ biết kỳ vọng 1,99. Nó không biết rằng phân bố cụ thể đặt 99% xác suất tại giá trị 1.

### 4.2. Cận xác suất không vượt quá 1

Nếu a nhỏ hơn kỳ vọng, \(\mathbb E[X]/a\) có thể lớn hơn 1. Ví dụ X luôn bằng 5 và a = 2, Markov cho cận 2, trong khi xác suất thực tế là 1.

Ta có thể viết:

\[
P(X\geq a)\leq
\min\left(1,\frac{\mathbb E[X]}a\right)
\]

Khi tỉ số lớn hơn 1, cận 1 chỉ phản ánh tính chất cơ bản của xác suất.

## 5. Chọn ngưỡng để có bảo đảm xác suất

Một cách dùng phổ biến là đặt ngưỡng bằng một bội của kỳ vọng. Nếu \(\mu=\mathbb E[X]\), thì:

\[
P(X\geq k\mu)\leq\frac1k
\]

Bảng sau minh họa các ngưỡng:

| Ngưỡng | Xác suất vượt ngưỡng theo Markov |
|---:|---:|
| \(2\mu\) | ≤ 1/2 |
| \(5\mu\) | ≤ 1/5 |
| \(10\mu\) | ≤ 1/10 |
| \(100\mu\) | ≤ 1/100 |
| \(\mu/\delta\) | ≤ \(\delta\) |

Nếu μ = 0 và X không âm, X = 0 gần như chắc chắn; khi đó xác suất vượt mọi ngưỡng dương bằng 0.

### 5.1. Ví dụ số

Một thuật toán có số phép so sánh kỳ vọng không quá 120. Ta muốn chặn xác suất thực hiện ít nhất 600 phép so sánh:

\[
P(C\geq600)
\leq\frac{120}{600}
=0.2
\]

Theo Markov, xác suất này không vượt quá 20%.

Nếu cần xác suất không quá 5%, chọn ngưỡng:

\[
a=\frac{120}{0.05}=2400
\]

Khi đó:

\[
P(C\geq2400)\leq0.05
\]

Cận không nói rằng 2400 phép so sánh là mức thường gặp; nó chỉ đưa ra một bảo đảm dựa trên kỳ vọng.

### 5.2. Từ kỳ vọng O(f(n)) đến bảo đảm xác suất

Giả sử với mọi n đủ lớn:

\[
\mathbb E[T_n]\leq C f(n)
\]

trong đó C là hằng số và \(f(n)>0\). Với ngưỡng \(a(n)=k f(n)\):

\[
P(T_n\geq kf(n))
\leq\frac{C}{k}
\]

Nếu muốn xác suất thất bại không vượt quá δ, chọn k ≥ C/δ:

\[
P\left(T_n\geq\frac{C}{\delta}f(n)\right)
\leq\delta
\]

Vì vậy, kỳ vọng O(f(n)) suy ra \(T_n=O(f(n)/\delta)\) với xác suất ít nhất \(1-\delta\), theo cách diễn đạt có hằng số phù hợp.

Nếu δ là hằng số, đây là cận O(f(n)) với xác suất ít nhất một hằng số. Nếu δ giảm theo n, hệ số \(1/\delta\) có thể tăng theo n và làm cận xác suất yếu hơn.

### 5.3. High-probability và cái giá của Markov

Một phát biểu “với xác suất cao” thường yêu cầu xác suất thất bại nhỏ, chẳng hạn \(\delta=n^{-c}\) với c > 0. Markov khi đó chỉ cho ngưỡng:

\[
a(n)=C n^c f(n)
\]

để có xác suất thất bại không quá \(n^{-c}\).

Nói cách khác, chỉ từ kỳ vọng O(f(n)), Markov không tự suy ra cận O(f(n)) với xác suất \(1-n^{-c}\). Nó thường cần ngưỡng lớn hơn một hệ số \(n^c\). Muốn cận đuôi mạnh hơn, ta cần thêm thông tin như phương sai, mômen cao hơn, độc lập hoặc cấu trúc phụ thuộc thích hợp.

## 6. Ứng dụng: thời gian chạy của thuật toán ngẫu nhiên

Gọi T_n là số bước chạy của thuật toán trên đầu vào kích thước n. Nếu T_n không âm và:

\[
\mathbb E[T_n]\leq C f(n)
\]

thì với mọi a > 0:

\[
P(T_n\geq a)\leq\frac{C f(n)}a
\]

Đây là cách chuyển kết quả phân tích kỳ vọng thành một bảo đảm xác suất cho thời gian chạy.

### 6.1. Ví dụ: thời gian kỳ vọng tuyến tính

Giả sử một thuật toán ngẫu nhiên có:

\[
\mathbb E[T_n]\leq 8n
\]

Muốn chặn xác suất thời gian chạy ít nhất 80n:

\[
P(T_n\geq80n)
\leq\frac{8n}{80n}
=0.1
\]

Vậy với xác suất ít nhất 90%, thời gian chạy nhỏ hơn 80n theo đơn vị chi phí đã chọn.

Cận này không cho biết worst-case. Một số lần chạy vẫn có thể vượt 80n, nhưng xác suất của chúng không vượt 10%.

### 6.2. Ví dụ: randomized Quicksort

Với n khóa phân biệt, số phép so sánh kỳ vọng của randomized Quicksort là Θ(n log n). Giả sử:

\[
\mathbb E[C_n]\leq c n\log n
\]

với một hằng số c phù hợp. Áp dụng Markov tại ngưỡng n²:

\[
P(C_n\geq n^2)
\leq\frac{c n\log n}{n^2}
=O\left(\frac{\log n}{n}\right)
\]

Vì vậy, xác suất số phép so sánh đạt mức bậc hai giảm về 0 khi n tăng.

Kết luận này hữu ích nhưng không chứng minh rằng thời gian luôn O(n log n) với xác suất \(1-n^{-c}\). Nó chỉ loại trừ ngưỡng n² với một xác suất lỗi O(log n/n).

### 6.3. Phân biệt đầu vào cố định và đầu vào ngẫu nhiên

Nếu đầu vào cố định và thuật toán chọn pivot ngẫu nhiên, kỳ vọng và xác suất được lấy theo lựa chọn ngẫu nhiên của thuật toán.

Nếu thuật toán xác định nhưng đầu vào được lấy ngẫu nhiên, kỳ vọng được lấy theo phân bố đầu vào.

Markov áp dụng cho cả hai mô hình miễn biến chi phí không âm và kỳ vọng hữu hạn. Nhưng phát biểu phải nêu rõ xác suất được tính theo nguồn ngẫu nhiên nào.

## 7. Ứng dụng: số lỗi, va chạm và tài nguyên

Markov không chỉ dùng cho thời gian chạy. Bất kỳ đại lượng không âm nào có kỳ vọng hữu hạn đều có thể được đưa vào bất đẳng thức.

### 7.1. Số lỗi trong một lần chạy

Gọi X là số lỗi hoặc số tác vụ thất bại trong một lần chạy. Nếu:

\[
\mathbb E[X]\leq 0.2
\]

thì xác suất có ít nhất một lỗi:

\[
P(X\geq1)\leq0.2
\]

Do đó xác suất không có lỗi ít nhất là 0,8. Cận này có thể lỏng, nhưng không cần biết các lỗi độc lập hay không.

### 7.2. Số cặp va chạm trong bảng băm

Gọi C là số cặp khóa cùng rơi vào một bucket. Nếu đã chứng minh:

\[
\mathbb E[C]\leq\frac{n(n-1)}{2m}
\]

thì:

\[
P(C\geq a)
\leq\frac{n(n-1)}{2ma}
\]

Với ngưỡng a, đây là cận xác suất có nhiều cặp va chạm. Không cần các chỉ báo va chạm từng cặp độc lập để áp dụng Markov lên tổng C.

### 7.3. Bộ nhớ ngẫu nhiên

Gọi M là lượng bộ nhớ phụ mà thuật toán sử dụng trong một lần chạy. Nếu:

\[
\mathbb E[M]\leq g(n)
\]

thì:

\[
P(M\geq a)\leq\frac{g(n)}a
\]

Ví dụ, nếu bộ nhớ phụ kỳ vọng không quá 50 MB, xác suất dùng ít nhất 500 MB không vượt quá 10% theo Markov.

Cần bảo đảm M là đại lượng không âm và đơn vị đo thống nhất. Nếu bộ nhớ đỉnh khác bộ nhớ trung bình theo thời gian, hãy định nghĩa đúng đại lượng đang đo.

### 7.4. Tải công việc của worker

Giả sử L là số tác vụ được gán cho một worker ngẫu nhiên và kỳ vọng không quá μ. Khi đó:

\[
P(L\geq k\mu)\leq\frac1k
\]

Đây là cận đơn giản cho một worker. Nếu cần xác suất có ít nhất một worker quá tải trong số p worker, có thể áp dụng union bound:

\[
P(\text{có worker quá tải})
\leq\sum_{j=1}^{p}P(L_j\geq a)
\]

Nếu mỗi worker có cùng kỳ vọng không quá μ, ta được cận không vượt \(p\mu/a\). Không cần các tải L_j độc lập để dùng union bound.

## 8. Markov có điều kiện và tổng hợp nhiều sự kiện

Có thể áp dụng Markov sau khi điều kiện hóa theo một sự kiện hoặc trạng thái.

Giả sử A là sự kiện có xác suất dương và X không âm. Khi đó, dưới phân bố có điều kiện theo A:

\[
P(X\geq a\mid A)
\leq\frac{\mathbb E[X\mid A]}a
\]

Điều kiện là kỳ vọng có điều kiện hữu hạn. Cách này hữu ích khi chi phí của thuật toán phụ thuộc một trạng thái đã quan sát, ví dụ kích thước thành phần liên thông hoặc kết quả của bước lấy mẫu.

### 8.1. Áp dụng union bound

Nếu có các biến không âm \(X_1,\ldots,X_p\) và các ngưỡng dương \(a_1,\ldots,a_p\), ta có:

\[
P\left(\bigcup_{j=1}^{p}\{X_j\geq a_j\}\right)
\leq\sum_{j=1}^{p}P(X_j\geq a_j)
\]

Áp dụng Markov từng biến:

\[
\boxed{
P\left(\exists j:X_j\geq a_j\right)
\leq\sum_{j=1}^{p}\frac{\mathbb E[X_j]}{a_j}
}
\]

Nếu mọi kỳ vọng không vượt μ và mọi ngưỡng bằng a:

\[
P\left(\max_jX_j\geq a\right)
\leq\frac{p\mu}{a}
\]

Cận này có thể lỏng khi p lớn. Để chứng minh tải lớn nhất của nhiều worker gần mức trung bình, thường cần thêm giả định độc lập hoặc cận tập trung mạnh hơn.

### 8.2. Một lưu ý về xác suất có điều kiện

Không được thay \(\mathbb E[X\mid A]\) bằng \(\mathbb E[X]\) nếu chưa có căn cứ. Khi điều kiện hóa theo A, phân bố của X có thể thay đổi.

Markov có điều kiện vẫn đúng vì nó được áp dụng cho phân bố của X dưới điều kiện A; kỳ vọng phải là kỳ vọng trong cùng phân bố đó.

## 9. Mở rộng Markov bằng mômen cao hơn

Nếu biết không chỉ kỳ vọng của X mà còn kỳ vọng của lũy thừa X, ta có thể áp dụng Markov cho \(X^r\).

Với X không âm, r > 0 và a > 0:

\[
P(X\geq a)
=P(X^r\geq a^r)
\leq\frac{\mathbb E[X^r]}{a^r}
\]

Đây là dạng Markov theo mômen bậc r.

### 9.1. Ví dụ với mômen bậc hai

Nếu biết:

\[
\mathbb E[X^2]\leq M_2
\]

thì:

\[
P(X\geq a)\leq\frac{M_2}{a^2}
\]

Khi \(M_2\) nhỏ hơn đáng kể so với a², cận có thể tốt hơn Markov dùng kỳ vọng bậc nhất.

Tuy nhiên, không phải cứ nâng lũy thừa là cận tự động tốt hơn. Cần có một cận hữu ích cho mômen cao hơn; \(\mathbb E[X^r]\) có thể tăng nhanh theo r.

### 9.2. Liên hệ với Chebyshev

Cho X có kỳ vọng μ và phương sai hữu hạn. Áp dụng Markov cho biến không âm \((X-\mu)^2\):

\[
P(|X-\mu|\geq t)
=P((X-\mu)^2\geq t^2)
\leq\frac{\mathbb E[(X-\mu)^2]}{t^2}
\]

Vì kỳ vọng bình phương độ lệch là phương sai:

\[
\boxed{
P(|X-\mu|\geq t)
\leq\frac{\operatorname{Var}(X)}{t^2}
}
\]

Đây là bất đẳng thức Chebyshev. Nó là một ứng dụng của Markov lên bình phương độ lệch, cho cận hai phía quanh kỳ vọng.

Chebyshev cần phương sai hữu hạn; Markov cơ bản chỉ cần kỳ vọng hữu hạn của biến không âm.

### 9.3. Khi có mômen cao hơn

Các bất đẳng thức mômen có thể dùng để chặn xác suất đuôi khi biết \(\mathbb E[X^r]\). Trong phân tích thuật toán, ta có thể tìm mômen từ cấu trúc độc lập, truy hồi hoặc hàm sinh mômen.

Không nên khẳng định một cận mômen mạnh hơn nếu chưa chứng minh được giới hạn tương ứng. Cận xác suất chỉ mạnh bằng thông tin đầu vào của nó.

## 10. Giới hạn của Markov và lựa chọn cận mạnh hơn

Markov rất tổng quát nhưng thường lỏng vì chỉ sử dụng kỳ vọng. Nếu biết thêm cấu trúc phân bố, ta có thể dùng công cụ phù hợp hơn.

| Công cụ | Thông tin cần thêm | Dạng kết luận điển hình |
|---|---|---|
| Markov | X không âm, kỳ vọng hữu hạn | \(P(X\geq a)\leq E[X]/a\) |
| Markov mômen bậc r | Cận \(E[X^r]\) | \(P(X\geq a)\leq E[X^r]/a^r\) |
| Chebyshev | Phương sai hữu hạn | \(P(|X-\mu|\geq t)\leq Var(X)/t^2\) |
| Chernoff | Thường là tổng biến Bernoulli độc lập hoặc điều kiện tương ứng | Cận đuôi giảm theo hàm mũ |
| Hoeffding | Các biến độc lập và bị chặn trong khoảng xác định | Cận tập trung quanh kỳ vọng |

### 10.1. Markov không cần độc lập

Nếu X là tổng của các chỉ báo phụ thuộc, ta vẫn có thể tính kỳ vọng bằng tính tuyến tính rồi áp dụng Markov. Không cần độc lập giữa các chỉ báo.

Ví dụ số cặp va chạm trong bảng băm: tính kỳ vọng tổng qua xác suất từng cặp, sau đó dùng Markov để chặn xác suất số cặp vượt ngưỡng.

### 10.2. Chernoff không thể thay thế chỉ bằng một câu “các biến gần độc lập”

Các dạng Chernoff chuẩn thường yêu cầu độc lập lẫn nhau hoặc giả định phụ thuộc đặc biệt được nêu rõ. Độc lập từng đôi nói chung không đủ để dùng mọi cận Chernoff.

Nếu chỉ biết kỳ vọng, Markov là lựa chọn an toàn. Nếu biết phương sai, Chebyshev có thể tốt hơn. Nếu có tổng các biến độc lập và bị chặn, Chernoff hoặc Hoeffding thường cho cận mạnh hơn.

### 10.3. Markov có thể là cận duy nhất có thể chứng minh

Trong một phân tích tổng quát, ta có thể chỉ biết kỳ vọng của chi phí mà không biết phương sai hoặc phân bố. Khi đó Markov cho một kết quả hợp lệ mà không đòi hỏi giả định bổ sung.

Một cận lỏng nhưng đúng có thể hữu ích hơn một cận mạnh được suy ra từ giả định không đúng với thuật toán.

## 11. Những lỗi thường gặp

**Áp dụng Markov cho biến có thể âm.** Điều kiện cơ bản là X không âm gần như chắc chắn. Nếu X có thể âm, hãy cân nhắc \(|X|\) hoặc phần dương \(X_+=\max(X,0)\), tùy sự kiện cần chặn.

**Dùng ngưỡng a = 0.** Công thức cần a > 0.

**Quên điều kiện kỳ vọng hữu hạn.** Nếu kỳ vọng vô hạn, cận không cho thông tin hữu ích.

**Viết \(P(X\geq a)\leq E[X]/a\) nhưng không định nghĩa X.** Phải nêu X đo thời gian, số bước, số lỗi hay tài nguyên nào và xác suất lấy theo nguồn ngẫu nhiên nào.

**Dùng cận lớn hơn 1 mà không rút gọn.** Có thể dùng \(\min(1,E[X]/a)\).

**Suy ra worst-case từ kỳ vọng.** Markov chỉ chặn xác suất vượt ngưỡng, không loại bỏ hoàn toàn các lần chạy chậm.

**Suy ra high-probability cùng bậc với kỳ vọng.** Markov cần ngưỡng lớn hơn kỳ vọng theo hệ số 1/δ để có xác suất lỗi δ.

**Nhầm độc lập là điều kiện của Markov.** Markov không yêu cầu độc lập; chỉ cần biến tổng X không âm và có kỳ vọng hữu hạn.

**Dùng Markov để chặn xác suất đồng thời bằng cách nhân xác suất biên.** Muốn nhân xác suất phải có độc lập; nếu không, dùng union bound hoặc mô hình phụ thuộc phù hợp.

**Bỏ qua đơn vị.** Kỳ vọng và ngưỡng phải cùng đại lượng và cùng đơn vị.

**Dùng Chebyshev mà chưa có phương sai.** Chebyshev là Markov áp dụng cho bình phương độ lệch, nên cần phương sai hữu hạn.

**Dùng Chernoff chỉ vì các biến độc lập từng đôi.** Kiểm tra đúng giả định của phiên bản Chernoff đang áp dụng.

## 12. Quy trình áp dụng bất đẳng thức Markov

Khi cần chuyển một cận kỳ vọng thành cận xác suất, hãy thực hiện:

1. **Định nghĩa biến ngẫu nhiên X:** nói rõ đại lượng chi phí hoặc số lượng đang đo.
2. **Kiểm tra tính không âm:** xác nhận X ≥ 0 gần như chắc chắn.
3. **Kiểm tra kỳ vọng:** chứng minh hoặc sử dụng cận \(E[X]\leq\mu\) hữu hạn.
4. **Xác định nguồn ngẫu nhiên:** đầu vào, pivot, hash, lấy mẫu hay phép gán tác vụ.
5. **Chọn ngưỡng a > 0:** ngưỡng phải cùng đơn vị với X.
6. **Áp dụng Markov:** \(P(X\geq a)\leq\mu/a\).
7. **Giới hạn xác suất:** nếu cần, lấy min với 1.
8. **Chọn ngưỡng theo δ:** đặt \(a=\mu/\delta\) để có xác suất vượt ngưỡng không quá δ.
9. **Diễn giải đúng:** phát biểu xác suất, không biến nó thành worst-case.
10. **Đánh giá độ lỏng:** xem có phương sai, mômen cao hơn hoặc độc lập để dùng cận mạnh hơn không.
11. **Tính cả chi phí cần thiết:** nếu X là thời gian chạy, bảo đảm nó bao gồm các thao tác cần đo.
12. **Nêu giới hạn:** chỉ kết luận trong mô hình và giả định đã dùng.

### 12.1. Mẫu trình bày trong lời giải

Một lời giải ngắn gọn có thể viết:

- Gọi T là số bước chạy của thuật toán; T không âm.
- Đã chứng minh \(\mathbb E[T]\leq g(n)\).
- Với ngưỡng a > 0, áp dụng Markov:
  \[
  P(T\geq a)\leq\frac{\mathbb E[T]}a
  \leq\frac{g(n)}a
  \]
- Nếu chọn \(a=g(n)/\delta\), xác suất vượt ngưỡng không quá δ.
- Kết luận đây là bảo đảm xác suất theo nguồn ngẫu nhiên đã nêu, không phải cận worst-case.

## 13. Bài tập tự kiểm tra

**Bài 1.** Phát biểu bất đẳng thức Markov và nêu hai điều kiện chính của biến ngẫu nhiên X.

**Bài 2.** Nếu \(E[X]=12\), hãy chặn \(P(X\geq60)\).

**Bài 3.** Một thuật toán có thời gian chạy kỳ vọng không quá 40 ms. Dùng Markov để chặn xác suất thời gian chạy ít nhất 400 ms.

**Bài 4.** Muốn xác suất X vượt ngưỡng không quá 0,02, hãy chọn ngưỡng theo kỳ vọng μ.

**Bài 5.** Cho X bằng a với xác suất p và bằng 0 với xác suất 1−p. Chứng minh Markov đạt dấu bằng tại ngưỡng a.

**Bài 6.** Vì sao không thể áp dụng trực tiếp Markov cho một biến ngẫu nhiên có thể âm?

**Bài 7.** Một thuật toán có \(E[T_n]\leq 5n\log n\). Chặn xác suất \(T_n\geq n^2\).

**Bài 8.** Một đại lượng lỗi không âm có kỳ vọng 0.1. Chặn xác suất có ít nhất một lỗi nếu X là số lỗi nguyên.

**Bài 9.** Vì sao Markov không cần các chỉ báo thành phần độc lập?

**Bài 10.** Nếu biết phương sai hữu hạn, bất đẳng thức nào có thể suy ra bằng cách áp dụng Markov cho bình phương độ lệch?

**Bài 11.** Một hệ thống có p worker, mỗi worker có tải không âm với kỳ vọng không quá μ. Dùng Markov và union bound để chặn xác suất có worker tải ít nhất a.

**Bài 12.** Vì sao kỳ vọng O(f(n)) không tự suy ra cận O(f(n)) với xác suất \(1-n^{-3}\) bằng Markov?

### Gợi ý đáp án

1. Với X ≥ 0 gần như chắc chắn, \(E[X]<\infty\), và a > 0: \(P(X\geq a)\leq E[X]/a\).
2. \(P(X\geq60)\leq12/60=0.2\).
3. \(P(T\geq400)\leq40/400=0.1\), không quá 10%.
4. Chọn \(a=\mu/0.02=50\mu\), khi đó xác suất vượt ngưỡng không quá 0,02.
5. \(E[X]=ap\) và \(P(X\geq a)=p=E[X]/a\).
6. Bước chứng minh dùng \(X\geq aI_{\{X\geq a\}}\). Nếu X có thể âm, bất đẳng thức này không còn đúng trên mọi kết quả.
7. \(P(T_n\geq n^2)\leq5n\log n/n^2=5\log n/n\).
8. \(P(X\geq1)\leq E[X]/1=0.1\).
9. Markov áp dụng lên tổng X không âm; nó chỉ cần kỳ vọng của tổng. Kỳ vọng tổng có thể tính bằng tính tuyến tính mà không cần độc lập.
10. Chebyshev: \(P(|X-\mu|\geq t)\leq Var(X)/t^2\).
11. \(P(\exists j:L_j\geq a)\leq\sum_jP(L_j\geq a)\leq p\mu/a\).
12. Đặt δ = n⁻³ thì Markov cần ngưỡng cỡ \(n^3 f(n)\), không chỉ f(n). Cần thêm thông tin phân bố để có cận đuôi mạnh hơn.

## Kết luận

Bất đẳng thức Markov cho biến ngẫu nhiên không âm có kỳ vọng hữu hạn:

\[
P(X\geq a)\leq\frac{\mathbb E[X]}a,\qquad a>0
\]

Chứng minh dựa trên việc biến chỉ báo của sự kiện vượt ngưỡng bị chặn bởi X/a. Bất đẳng thức không yêu cầu độc lập, có thể đạt dấu bằng và là công cụ tổng quát để chuyển cận kỳ vọng thành cận xác suất.

Trong phân tích thuật toán, Markov có thể chặn xác suất thời gian chạy, số phép so sánh, số lỗi, số va chạm hoặc bộ nhớ vượt ngưỡng. Tuy nhiên, cận thường lỏng: nếu chỉ biết kỳ vọng O(f(n)), để có xác suất thất bại δ, ngưỡng Markov thường phải tăng lên O(f(n)/δ). Muốn có bảo đảm high-probability gần kỳ vọng hơn, cần thêm thông tin như phương sai, mômen cao hơn, độc lập hoặc cấu trúc phụ thuộc phù hợp. Hãy luôn nêu biến, ngưỡng, nguồn ngẫu nhiên và điều kiện trước khi kết luận.
