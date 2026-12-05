# Các loại bảo đảm

## Cận kỳ vọng khác với cận có xác suất cao

Khi phân tích một thuật toán ngẫu nhiên, thời gian chạy có thể thay đổi giữa các lần thực thi dù đầu vào không đổi. Một lần chạy có thể rất nhanh, một lần khác có thể tốn nhiều bước hơn. Vì vậy, chỉ ghi một con số thời gian mà không nói rõ cách đo sẽ làm thiếu thông tin về hiệu năng.

Hai cách mô tả phổ biến là **cận kỳ vọng** và **cận có xác suất cao**:

- Cận kỳ vọng giới hạn giá trị trung bình của tài nguyên trên không gian xác suất đang xét.
- Cận có xác suất cao giới hạn tài nguyên với xác suất ít nhất \(1-\delta(n)\), trong đó xác suất thất bại \(\delta(n)\) giảm khi kích thước đầu vào tăng.

Hai loại bảo đảm trả lời hai câu hỏi khác nhau. Kỳ vọng kiểm soát trung bình qua nhiều lần chạy; cận xác suất cao kiểm soát phần lớn các lần chạy và cho biết mức độ hiếm của những lần chạy vượt ngưỡng. Một cận kỳ vọng không tự động cho cận xác suất cao cùng bậc, và một cận xác suất cao cũng không tự động kiểm soát được kỳ vọng nếu những trường hợp hiếm có chi phí cực lớn.

Bài học thuộc chương **Các loại bảo đảm** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Sau bài học, người học có thể:

- Phân biệt cận kỳ vọng với cận có xác suất cao.
- Xác định không gian xác suất: ngẫu nhiên của thuật toán, của đầu vào hoặc của cả hai.
- Phát biểu chính xác một bảo đảm có xác suất thất bại \(\delta(n)\).
- Dùng bất đẳng thức Markov để suy ra cận xác suất từ kỳ vọng.
- Giải thích vì sao Markov thường không cho cận cùng bậc với kỳ vọng.
- Dùng ví dụ phân phối đuôi dài để phân biệt hai loại bảo đảm.
- Nhận diện vai trò của Chernoff, Chebyshev và hợp xác suất.
- Phân biệt bảo đảm thời gian chạy với xác suất thuật toán trả lời đúng.

## 1. Thời gian chạy ngẫu nhiên là một biến ngẫu nhiên

Với thuật toán tất định và một đầu vào cố định, số bước chạy thường được xác định. Với thuật toán ngẫu nhiên, thuật toán còn sử dụng các lựa chọn ngẫu nhiên như chọn pivot, lấy mẫu, băm hoặc tung đồng xu. Khi giữ nguyên đầu vào nhưng thay đổi các lựa chọn ngẫu nhiên, số bước có thể khác nhau.

Ta ký hiệu:

\[
T(x;R)
\]

là thời gian chạy trên đầu vào x khi thuật toán sử dụng kết quả ngẫu nhiên R. Nếu kích thước đầu vào là n, có thể viết gọn \(T(n)\) khi ngữ cảnh đã xác định đầu vào và không gian xác suất.

Với một đầu vào cố định x, T là biến ngẫu nhiên theo R. Ta có thể nghiên cứu:

- Giá trị kỳ vọng \(\mathbb{E}_R[T(x;R)]\).
- Xác suất thời gian vượt ngưỡng \(\Pr_R(T(x;R)>t)\).
- Phân vị, chẳng hạn ngưỡng mà 99% lần chạy không vượt qua.
- Cận xấu nhất trên mọi lựa chọn ngẫu nhiên có thể xảy ra.

Cần xác định rõ biến nào được xem là ngẫu nhiên. Nếu đầu vào cũng được lấy từ một phân phối, ký hiệu kỳ vọng có thể bao gồm cả ngẫu nhiên của đầu vào X và của thuật toán R:

\[
\mathbb{E}_{X,R}[T(X;R)]
\]

Đại lượng này khác với bảo đảm cho mọi đầu vào cố định:

\[
\forall x,\quad
\mathbb{E}_R[T(x;R)]\le f(|x|)
\]

Bảo đảm thứ hai mạnh hơn về phạm vi đầu vào: nó yêu cầu cận kỳ vọng đúng cho từng đầu vào hợp lệ, không chỉ trung bình trên một phân phối dữ liệu cụ thể.

## 2. Cận kỳ vọng

Một cận kỳ vọng của thời gian chạy có dạng:

\[
\mathbb{E}[T(n)] = O(f(n))
\]

Nghĩa là tồn tại hằng số C và ngưỡng \(n_0\) sao cho:

\[
\mathbb{E}[T(n)]\le C f(n)
\]

với mọi n đủ lớn.

Kỳ vọng được tính bằng cách lấy mỗi giá trị có thể có của T nhân với xác suất tương ứng rồi cộng lại. Với biến ngẫu nhiên rời rạc:

\[
\mathbb{E}[T]
=
\sum_t t\Pr(T=t)
\]

Với biến ngẫu nhiên không âm liên tục, có thể dùng tích phân mật độ hoặc công thức đuôi:

\[
\mathbb{E}[T]
=
\int_0^\infty \Pr(T>t)\,dt
\]

Công thức đuôi cũng cho thấy kỳ vọng phụ thuộc vào toàn bộ phân phối, kể cả phần đuôi có xác suất nhỏ nhưng giá trị rất lớn.

### 2.1. Ví dụ tính kỳ vọng

Giả sử một thuật toán có thời gian chạy:

- 10 bước với xác suất 0,8.
- 50 bước với xác suất 0,2.

Kỳ vọng là:

\[
\mathbb{E}[T]
=10\cdot0.8+50\cdot0.2
=18
\]

Con số 18 mô tả trung bình qua nhiều lần chạy trong cùng mô hình xác suất. Nó không nói rằng một lần chạy cụ thể sẽ cần 18 bước, cũng không nói rằng mọi lần chạy đều hoàn tất trong 18 bước.

### 2.2. Kỳ vọng không phải trường hợp chạy điển hình

Một giá trị trung bình có thể bị kéo lên bởi một số ít trường hợp rất tốn kém. Ngược lại, trung bình nhỏ cũng không đảm bảo mọi lần chạy đều nhanh.

Ví dụ, nếu T bằng 1 với xác suất 0,99 và bằng 1.000 với xác suất 0,01, thì:

\[
\mathbb{E}[T]=1\cdot0.99+1000\cdot0.01=10.99
\]

Phần lớn lần chạy chỉ cần một bước, nhưng có một tỷ lệ nhỏ cần tới 1.000 bước. Kỳ vọng phản ánh cả hai nhóm.

### 2.3. Cận kỳ vọng theo đầu vào cố định

Trong phân tích thuật toán ngẫu nhiên, phát biểu có ý nghĩa thường là:

\[
\forall x,\quad
\mathbb{E}_R[T(x;R)] = O(f(|x|))
\]

Điều này nói rằng với mọi đầu vào x hợp lệ, nếu chạy thuật toán nhiều lần và thay đổi các lựa chọn ngẫu nhiên, thời gian trung bình được chặn theo f.

Nếu chỉ chứng minh:

\[
\mathbb{E}_{X,R}[T(X;R)]=O(f(n))
\]

thì kết luận phụ thuộc phân phối đầu vào X. Một số loại đầu vào có thể có thời gian kỳ vọng lớn hơn đáng kể, miễn là các loại đó đủ hiếm trong phân phối đã chọn.

## 3. Cận có xác suất cao

Một cận có xác suất cao (high-probability bound) giới hạn tài nguyên với xác suất ít nhất \(1-\delta(n)\).

Ta có thể viết:

\[
\Pr(T(n)\le C f(n))\ge1-\delta(n)
\]

trong đó C là hằng số dương và \(\delta(n)\) là xác suất thất bại của bảo đảm.

Một quy ước thường gặp là gọi một sự kiện xảy ra **với xác suất cao** nếu tồn tại hằng số c > 0 sao cho:

\[
\Pr(\text{sự kiện})\ge1-\frac{1}{n^c}
\]

Một số tài liệu dùng quy ước mạnh hơn hoặc chỉ rõ một hàm \(\delta(n)\) cụ thể. Vì vậy, khi phát biểu kết quả, tốt nhất là ghi chính xác xác suất thất bại thay vì chỉ dùng cụm từ “với xác suất cao”.

Ví dụ:

\[
\Pr(T(n)\le 10n\log n)
\ge1-\frac{1}{n^3}
\]

Nghĩa là với xác suất ít nhất \(1-n^{-3}\), thời gian chạy không vượt quá \(10n\log n\). Phát biểu này không cam kết gì về những lần chạy thuộc sự kiện thất bại, ngoài việc tổng xác suất của chúng không vượt quá \(n^{-3}\).

### 3.1. Xác suất thất bại cần gắn với một sự kiện rõ ràng

Có thể định nghĩa:

\[
E=\{T(n)>C f(n)\}
\]

Khi đó, cận có xác suất cao tương đương:

\[
\Pr(E)\le\delta(n)
\]

Sự kiện E phải được mô tả chính xác. Nếu đang xét thời gian chạy, E là sự kiện vượt ngưỡng thời gian. Nếu đang xét tính đúng đắn, E có thể là sự kiện thuật toán trả lời sai. Hai loại xác suất thất bại này không giống nhau.

### 3.2. Bảo đảm cho mọi đầu vào hay theo phân phối?

Một bảo đảm mạnh thường có dạng:

\[
\forall x,\quad
\Pr_R(T(x;R)\le C f(|x|))
\ge1-\delta(|x|)
\]

Xác suất chỉ lấy theo các lựa chọn ngẫu nhiên của thuật toán, còn đầu vào x được giữ cố định.

Một phát biểu khác có thể là:

\[
\Pr_{X,R}(T(X;R)\le C f(n))
\ge1-\delta(n)
\]

Phát biểu này lấy xác suất cả trên phân phối đầu vào. Nó có thể đúng ngay cả khi tồn tại một số đầu vào cụ thể khiến thuật toán thường xuyên chạy chậm.

Khi đọc một định lý hoặc báo cáo hiệu năng, hãy kiểm tra xem xác suất được lấy trên:

- Các bit ngẫu nhiên của thuật toán.
- Phân phối đầu vào.
- Cả hai nguồn ngẫu nhiên.
- Một tập sự kiện đồng thời, chẳng hạn tất cả truy vấn trong một phiên chạy.

Không nêu không gian xác suất có thể khiến một bảo đảm bị hiểu mạnh hơn thực tế.

## 4. Cận kỳ vọng không tự động cho cận xác suất cao cùng bậc

Một cận kỳ vọng kiểm soát trung bình nhưng không giới hạn trực tiếp xác suất vượt một ngưỡng gần giá trị trung bình. Phần đuôi của phân phối có thể chứa những lần chạy rất tốn kém.

Xét biến ngẫu nhiên T phụ thuộc vào n:

\[
T(n)=
\begin{cases}
\lceil n\ln n\rceil,
& \text{với xác suất }1/\ln n\\
0,
& \text{với xác suất }1-1/\ln n
\end{cases}
\]

với n đủ lớn để \(\ln n>1\).

Kỳ vọng là:

\[
\begin{aligned}
\mathbb{E}[T(n)]
&=\frac{\lceil n\ln n\rceil}{\ln n}\\
&=O(n)
\end{aligned}
\]

Như vậy, T có cận kỳ vọng O(n).

Tuy nhiên, với bất kỳ hằng số C cố định nào, khi n đủ lớn thì:

\[
\lceil n\ln n\rceil>Cn
\]

Do đó:

\[
\Pr(T(n)>Cn)=\frac{1}{\ln n}
\]

Xác suất này giảm rất chậm. Với mọi hằng số c > 0, \(1/\ln n\) lớn hơn \(1/n^c\) khi n đủ lớn. Vì vậy, không thể kết luận T = O(n) với xác suất cao theo quy ước xác suất thất bại đa thức nhỏ.

Ví dụ này chứng minh:

\[
\mathbb{E}[T(n)]=O(n)
\]

không đủ để suy ra:

\[
\Pr(T(n)=O(n))\ge1-\frac{1}{n^c}
\]

cho một hằng số c dương.

### 4.1. Có thể đổi cận kỳ vọng thành cận xác suất bằng cách tăng ngưỡng

Dù không giữ được cùng bậc, ta vẫn có thể suy ra một cận xác suất yếu hơn bằng bất đẳng thức Markov. Nếu:

\[
\mathbb{E}[T(n)]\le C f(n)
\]

thì với một ngưỡng \(a>0\):

\[
\Pr(T(n)\ge a)
\le\frac{\mathbb{E}[T(n)]}{a}
\]

Chọn:

\[
a=\frac{C f(n)}{\delta}
\]

ta nhận được:

\[
\Pr\left(T(n)\ge\frac{C f(n)}{\delta}\right)
\le\delta
\]

Tương đương, với xác suất ít nhất \(1-\delta\):

\[
T(n)<\frac{C f(n)}{\delta}
\]

Nếu muốn xác suất thất bại không quá \(n^{-c}\), có thể chọn \(\delta=n^{-c}\), khi đó:

\[
T(n)=O(n^c f(n))
\]

với xác suất ít nhất \(1-n^{-c}\), theo cận Markov và các hằng số phù hợp.

Ngưỡng này có thể lớn hơn cận kỳ vọng một hệ số đa thức. Để giữ cận cùng bậc hoặc chỉ tăng thêm một hệ số logarit, thường cần thông tin mạnh hơn về phân phối.

## 5. Bất đẳng thức Markov

Bất đẳng thức Markov là công cụ cơ bản để chuyển cận kỳ vọng thành cận xác suất cho biến ngẫu nhiên không âm.

Nếu X >= 0 và a > 0, thì:

\[
\boxed{
\Pr(X\ge a)\le\frac{\mathbb{E}[X]}{a}
}
\]

Ý tưởng chứng minh rất đơn giản. Trên sự kiện X >= a, giá trị X ít nhất bằng a. Vì vậy:

\[
X\ge a\cdot\mathbf{1}_{\{X\ge a\}}
\]

Lấy kỳ vọng hai vế:

\[
\mathbb{E}[X]
\ge
a\Pr(X\ge a)
\]

Suy ra bất đẳng thức Markov.

### 5.1. Ví dụ áp dụng

Giả sử:

\[
\mathbb{E}[T(n)]\le 20n
\]

Ta muốn giới hạn xác suất thời gian vượt 200n:

\[
\Pr(T(n)\ge200n)
\le
\frac{20n}{200n}
=0.1
\]

Vậy xác suất thời gian đạt ít nhất 200n không quá 10%. Tương đương, xác suất T(n) nhỏ hơn 200n ít nhất là 90%.

Nếu dùng ngưỡng 2.000n:

\[
\Pr(T(n)\ge2000n)
\le\frac{20n}{2000n}=0.01
\]

Ta có xác suất vượt ngưỡng không quá 1%, nhưng phải chấp nhận ngưỡng lớn gấp 100 lần cận kỳ vọng đã cho.

### 5.2. Markov không cần giả định độc lập

Markov chỉ yêu cầu X không âm và có kỳ vọng hữu hạn. Không cần các phép thử độc lập, không cần biết phân phối đầy đủ và không cần giả định phương sai hữu hạn.

Đổi lại, cận Markov có thể lỏng. Nó chỉ sử dụng giá trị kỳ vọng nên không khai thác được cấu trúc tập trung của phân phối.

### 5.3. Khi nào Markov hữu ích?

Markov phù hợp khi:

- Chỉ biết kỳ vọng và chưa có thông tin về phương sai hoặc cấu trúc phân phối.
- Muốn có một bảo đảm xác suất đơn giản, tổng quát.
- Cần chuyển cận trung bình thành một cận ngưỡng thô.
- Muốn chứng minh một xác suất đuôi không vượt quá một giá trị cho trước.

Nếu biết thêm phương sai, tính độc lập hoặc giới hạn của từng biến thành phần, có thể dùng các bất đẳng thức chặt hơn.

## 6. Vì sao cận xác suất cao không tự động cho cận kỳ vọng?

Chiều ngược lại cũng không đúng nếu không kiểm soát các trường hợp hiếm có chi phí rất lớn.

Xét biến ngẫu nhiên:

\[
X(n)=
\begin{cases}
1,& \text{với xác suất }1-1/n\\
n^3,& \text{với xác suất }1/n
\end{cases}
\]

Ta có:

\[
\Pr(X(n)\le1)=1-\frac1n
\]

Vì vậy, X <= 1 với xác suất cao theo quy ước \(1-n^{-c}\) với c = 1.

Nhưng kỳ vọng là:

\[
\begin{aligned}
\mathbb{E}[X(n)]
&=1\left(1-\frac1n\right)+n^3\frac1n\\
&=1-\frac1n+n^2\\
&=\Theta(n^2)
\end{aligned}
\]

Như vậy, X có cận O(1) với xác suất cao nhưng kỳ vọng lại là Θ(n²).

Phần xác suất chỉ bằng 1/n có vẻ nhỏ, nhưng chi phí ở phần đó lớn tới n³. Tích giữa xác suất và chi phí tạo ra đóng góp n² vào kỳ vọng.

### 6.1. Khi nào có thể suy ra kỳ vọng từ cận xác suất?

Giả sử X không âm, X <= a với xác suất ít nhất 1 - δ, và luôn có X <= M. Khi đó:

\[
\mathbb{E}[X]
\le a(1-\delta)+M\delta
\le a+\delta M
\]

Nếu M không được kiểm soát, thành phần \(\delta M\) có thể rất lớn. Vì vậy, cận xác suất cao cần được kết hợp với một cận trên cho trường hợp thất bại hoặc một mô tả đuôi đầy đủ để suy ra kỳ vọng hữu ích.

Một cách khác là tích phân hàm đuôi:

\[
\mathbb{E}[X]=\int_0^\infty\Pr(X>t)\,dt
\]

Nếu chỉ biết xác suất vượt một ngưỡng a, ta mới biết một điểm trên đường cong đuôi. Muốn tính kỳ vọng, phải kiểm soát diện tích dưới toàn bộ đường cong đó.

## 7. Cận tập trung: mạnh hơn Markov khi có thêm giả định

Một cận xác suất cao thường được chứng minh bằng các bất đẳng thức tập trung. Chúng cho biết tổng hoặc hàm của nhiều biến ngẫu nhiên khó lệch xa kỳ vọng đến mức nào.

Không có một bất đẳng thức dùng được cho mọi phân phối. Mỗi công cụ đi kèm giả định riêng.

### 7.1. Bất đẳng thức Chebyshev

Nếu X có kỳ vọng \(\mu\) và phương sai hữu hạn \(\sigma^2\), thì với mọi t > 0:

\[
\boxed{
\Pr(|X-\mu|\ge t)
\le\frac{\sigma^2}{t^2}
}
\]

Chebyshev kiểm soát độ lệch khỏi kỳ vọng bằng phương sai. Nó không yêu cầu các biến thành phần độc lập, vì phát biểu chỉ xét một biến X đã có phương sai.

Nếu \(\sigma^2=O(n)\), chọn \(t=n^{2/3}\), ta có:

\[
\Pr(|X-\mu|\ge n^{2/3})=O(n^{-1/3})
\]

Cận này cho xác suất sai lệch lớn giảm theo một lũy thừa của n, nhưng độ rộng sai lệch \(n^{2/3}\) có thể chưa tối ưu.

### 7.2. Bất đẳng thức Chernoff

Chernoff thường áp dụng cho tổng các biến Bernoulli độc lập hoặc những biến có điều kiện phụ thuộc phù hợp.

Cho:

\[
X=X_1+\cdots+X_n
\]

trong đó các \(X_i\) độc lập, nhận giá trị 0 hoặc 1. Đặt \(\mu=\mathbb{E}[X]\). Với \(0<\varepsilon\le1\), một dạng cận Chernoff là:

\[
\Pr(|X-\mu|\ge\varepsilon\mu)
\le
2\exp\left(-\frac{\varepsilon^2\mu}{3}\right)
\]

Khi \(\mu=\Theta(n)\) và \(\varepsilon\) là hằng số dương, xác suất lệch tương đối ít nhất \(\varepsilon\) giảm theo hàm mũ của n.

Cụ thể, nếu X là số lần thành công trong n phép thử độc lập, mỗi phép thử thành công với xác suất 1/2, thì:

\[
\mu=n/2
\]

Với một \(\varepsilon\) cố định trong (0,1], Chernoff cho:

\[
\Pr(|X-n/2|\ge\varepsilon n/2)
\le2\exp(-\varepsilon^2 n/6)
\]

Đây là cận mạnh hơn nhiều so với một cận chỉ giảm theo 1/n. Với n đủ lớn, xác suất thất bại nhỏ hơn mọi đa thức nghịch đảo cố định.

### 7.3. Bất đẳng thức Azuma và McDiarmid

Một số thuật toán tạo ra các đại lượng phụ thuộc theo từng bước, không phải tổng các biến độc lập. Khi có một quá trình martingale với các bước thay đổi bị chặn, bất đẳng thức Azuma có thể kiểm soát xác suất lệch khỏi kỳ vọng.

Bất đẳng thức McDiarmid áp dụng cho hàm của nhiều biến độc lập khi thay đổi một biến đầu vào chỉ làm giá trị hàm thay đổi một lượng bị chặn.

Các công cụ này hữu ích khi phân tích:

- Số lần va chạm của một cấu trúc băm.
- Số phần tử được lấy mẫu hoặc chọn.
- Kích thước một lát cắt ngẫu nhiên.
- Chi phí của thuật toán có các bước phụ thuộc nhưng mức ảnh hưởng mỗi bước bị giới hạn.

Không nên áp dụng một cận tập trung chỉ vì biến đang xét có vẻ ngẫu nhiên. Phải kiểm tra chính xác giả định độc lập, giới hạn, phương sai hoặc điều kiện martingale của định lý.

## 8. Hợp xác suất và bảo đảm đồng thời

Một thuật toán hoặc hệ thống có thể cần nhiều sự kiện cùng đúng. Ví dụ, n truy vấn đều phải hoàn thành dưới một ngưỡng thời gian. Nếu mỗi truy vấn có xác suất thất bại nhỏ, ta cần kiểm soát xác suất có ít nhất một truy vấn thất bại.

**Bất đẳng thức hợp** (union bound) phát biểu:

\[
\Pr\left(\bigcup_{i=1}^{k}E_i\right)
\le
\sum_{i=1}^{k}\Pr(E_i)
\]

Định lý này không cần các sự kiện độc lập.

Nếu mỗi sự kiện \(E_i\) có xác suất không quá \(\delta/k\), thì:

\[
\Pr(\text{có ít nhất một sự kiện thất bại})
\le\delta
\]

Vì vậy, xác suất tất cả k sự kiện đều thành công ít nhất là \(1-\delta\).

### 8.1. Ví dụ với nhiều truy vấn

Giả sử hệ thống xử lý k truy vấn. Với mỗi truy vấn i:

\[
\Pr(E_i)\le n^{-4}
\]

Trong đó E_i là sự kiện truy vấn i vượt giới hạn thời gian. Theo hợp xác suất:

\[
\Pr\left(\bigcup_{i=1}^{k}E_i\right)
\le kn^{-4}
\]

Nếu k <= n, xác suất có ít nhất một truy vấn vượt ngưỡng không quá:

\[
n^{-3}
\]

Do đó, với xác suất ít nhất \(1-n^{-3}\), mọi truy vấn đều nằm trong giới hạn đã nêu.

### 8.2. Vì sao cần chia ngân sách xác suất?

Nếu cần bảo đảm đồng thời k sự kiện với tổng xác suất thất bại không quá δ, có thể phân bổ ngân sách:

\[
\delta_1+\cdots+\delta_k\le\delta
\]

và chứng minh:

\[
\Pr(E_i)\le\delta_i
\]

Cách chia đều \(\delta_i=\delta/k\) là lựa chọn đơn giản. Trong một số hệ thống, các sự kiện có mức độ quan trọng hoặc chi phí chứng minh khác nhau, nên có thể phân bổ ngân sách không đều.

Hợp xác suất cho một cận tổng quát. Nếu các sự kiện độc lập hoặc có cấu trúc đặc biệt, có thể chứng minh cận tốt hơn.

## 9. Kết hợp kỳ vọng và xác suất cao

Trong nhiều phân tích, ta có thể chứng minh cả cận kỳ vọng và cận xác suất cao. Mỗi cận cung cấp một góc nhìn khác nhau về hiệu năng.

Một báo cáo có thể nêu:

\[
\mathbb{E}[T(n)]=O(n\log n)
\]

và đồng thời:

\[
\Pr(T(n)\le Cn\log n)
\ge1-n^{-3}
\]

Phát biểu đầu giới hạn trung bình. Phát biểu sau nói phần lớn các lần chạy nằm trong ngưỡng đã cho, với xác suất thất bại đa thức nhỏ.

Nếu cận xác suất cao có ngưỡng lớn hơn, ví dụ \(O(n\log^2 n)\), điều đó vẫn có thể hữu ích khi muốn một bảo đảm ổn định cho từng lần chạy.

### 9.1. Cận kỳ vọng cùng Markov

Từ kỳ vọng O(n log n), Markov có thể cho:

\[
\Pr(T(n)\ge n^{1+c}\log n)\le O(n^{-c})
\]

với c > 0 cố định và các hằng số phù hợp.

Đây là cận có xác suất thất bại nhỏ, nhưng ngưỡng lớn hơn nhiều so với n log n. Nếu cần ngưỡng gần kỳ vọng, phải tìm hiểu thêm phân phối của T.

### 9.2. Cận tập trung có thể giữ ngưỡng gần kỳ vọng

Nếu T là tổng của nhiều biến độc lập và có điều kiện phù hợp cho Chernoff, ta có thể chứng minh:

\[
\Pr(T>(1+\varepsilon)\mathbb{E}[T])
\le e^{-\Omega(\mathbb{E}[T])}
\]

trong những điều kiện áp dụng tương ứng.

Khi kỳ vọng tăng ít nhất theo logarit của n, xác suất thất bại có thể giảm theo một đa thức nghịch đảo hoặc nhanh hơn. Trong các trường hợp kỳ vọng tăng tuyến tính, xác suất thất bại thường giảm theo hàm mũ.

Cận tập trung không tự động đúng cho mọi thời gian chạy ngẫu nhiên. Cần chứng minh biến thời gian có cấu trúc phù hợp với định lý được dùng.

## 10. Phân biệt bảo đảm thời gian và bảo đảm tính đúng

Một thuật toán ngẫu nhiên có thể dùng ngẫu nhiên theo hai mục đích:

1. Chọn cách thực hiện để cải thiện thời gian chạy.
2. Tạo ra kết quả có xác suất sai khác 0.

Hai mục đích này dẫn đến các loại bảo đảm khác nhau.

### 10.1. Thuật toán Las Vegas

Thuật toán Las Vegas luôn trả về kết quả đúng, nhưng thời gian chạy là biến ngẫu nhiên.

Ta có thể chứng minh:

\[
\Pr(\text{đầu ra sai})=0
\]

đồng thời:

\[
\mathbb{E}[T(n)]=O(f(n))
\]

Một phân tích mạnh hơn có thể bổ sung cận xác suất cao cho T(n). Bảo đảm đúng đắn không thay thế cho phân tích thời gian; cả hai đều cần được phát biểu.

### 10.2. Thuật toán Monte Carlo

Thuật toán Monte Carlo có thời gian chạy được giới hạn hoặc kiểm soát, nhưng có thể trả lời sai với xác suất nhỏ.

Ví dụ, một thuật toán kiểm tra tính chất có thể chạy trong O(f(n)) bước và có xác suất trả lời sai không quá \(n^{-3}\). Đây là cận xác suất cho **độ chính xác của đầu ra**, không nhất thiết là cận xác suất cho thời gian chạy.

Một phát biểu đầy đủ có thể cần cả hai:

\[
\Pr(\text{đầu ra đúng})\ge1-\delta_1(n)
\]

và:

\[
\Pr(T(n)\le C f(n))\ge1-\delta_2(n)
\]

Nếu muốn cả hai thuộc tính cùng đúng, dùng hợp xác suất:

\[
\Pr(\text{đầu ra đúng và thời gian trong ngưỡng})
\ge1-\delta_1(n)-\delta_2(n)
\]

Không nên gọi xác suất trả lời đúng là xác suất chạy nhanh; đó là hai sự kiện riêng.

## 11. Ví dụ trong thuật toán ngẫu nhiên

### 11.1. Chọn pivot ngẫu nhiên trong QuickSort

QuickSort chọn một pivot rồi phân hoạch mảng thành các phần nhỏ hơn và lớn hơn pivot. Nếu pivot được chọn ngẫu nhiên, kích thước hai phần có thể thay đổi giữa các lần chạy.

Với mọi đầu vào cố định, kỳ vọng số phép so sánh của một biến thể QuickSort ngẫu nhiên chuẩn là O(n log n). Kết luận này lấy kỳ vọng theo lựa chọn pivot ngẫu nhiên.

Để có cận xác suất cao, ta cần chứng minh thêm rằng số phép so sánh vượt một ngưỡng như Cn log n là hiếm. Chỉ biết kỳ vọng O(n log n) chưa đủ để kết luận ngay xác suất vượt ngưỡng đó là đa thức nghịch đảo nhỏ. Một phân tích đuôi hoặc cận tập trung thích hợp sẽ cung cấp bảo đảm mạnh hơn.

### 11.2. Băm ngẫu nhiên

Giả sử một hàm băm được chọn ngẫu nhiên từ một họ hàm băm. Số va chạm hoặc độ dài chuỗi trong một bảng băm trở thành đại lượng ngẫu nhiên.

Kỳ vọng số phần tử trong một bucket có thể nhỏ, nhưng điều đó không tự động bảo đảm mọi bucket đều nhỏ với xác suất cao. Để bảo đảm đồng thời cho tất cả bucket, thường cần:

- Một cận đuôi cho số phần tử trong một bucket.
- Hợp xác suất trên số bucket.
- Các giả định chính xác về họ hàm băm và mức độ độc lập.

Cận kỳ vọng cho một bucket và cận xác suất cao cho bucket lớn nhất là hai mục tiêu khác nhau.

### 11.3. Lấy mẫu

Giả sử lấy mẫu độc lập để ước lượng tỷ lệ p của một thuộc tính. Trung bình số mẫu thành công là \(\mu=mp\), với m là số mẫu.

Kỳ vọng cho biết số thành công trung bình. Nếu cần đảm bảo ước lượng nằm gần p với xác suất cao, ta cần một cận tập trung cho tổng biến Bernoulli, chẳng hạn Chernoff hoặc Hoeffding.

Để đạt xác suất sai nhỏ hơn δ, kích thước mẫu m thường phải tăng theo log(1/δ) cùng các tham số độ chính xác. Chỉ biết kỳ vọng số thành công không đủ để khẳng định sai số của ước lượng nhỏ.

## 12. Chọn loại bảo đảm phù hợp

Không có một loại bảo đảm tốt nhất cho mọi mục tiêu. Cần chọn theo câu hỏi cần trả lời và mức rủi ro có thể chấp nhận.

| Mục tiêu | Bảo đảm nên quan tâm |
|---|---|
| Hiệu năng trung bình qua nhiều lần chạy | Cận kỳ vọng |
| Giới hạn phần lớn các lần chạy | Cận có xác suất cao |
| Không có lần chạy nào vượt ngưỡng | Cận xấu nhất tất định |
| Độ chính xác của kết quả ngẫu nhiên | Xác suất lỗi |
| Nhiều truy vấn đều đáp ứng SLA | Cận xác suất đồng thời và hợp xác suất |
| Phân tích dữ liệu từ một phân phối cụ thể | Kỳ vọng hoặc xác suất theo phân phối đó |

Trong hệ thống thực tế, một cận kỳ vọng thấp có thể phù hợp với thông lượng dài hạn. Nhưng nếu yêu cầu phản hồi trong thời hạn nghiêm ngặt cho từng yêu cầu, phân vị cao hoặc cận có xác suất cao thường quan trọng hơn.

### 12.1. Phân vị và SLA

Phân vị 99% của thời gian phản hồi là ngưỡng mà ít nhất 99% yêu cầu hoàn thành không vượt quá. Nó cung cấp thông tin về phần lớn yêu cầu và gần với cách diễn đạt xác suất cao ở một mức xác suất cố định.

Tuy nhiên, “99%” là xác suất cố định, không nhất thiết tăng theo n. Nếu lý thuyết yêu cầu xác suất thành công ít nhất \(1-n^{-c}\), ta có một bảo đảm thay đổi theo kích thước đầu vào. Hai loại ngưỡng có thể phục vụ các mục tiêu khác nhau.

Một báo cáo vận hành tốt nên nêu:

- Trung bình hoặc kỳ vọng.
- Phân vị quan trọng như p95, p99.
- Tỷ lệ vượt ngưỡng.
- Phạm vi đầu vào và môi trường đo.
- Cách tạo mẫu và số lần lặp.

### 12.2. Bảo đảm xấu nhất vẫn có vai trò riêng

Cận xác suất cao cho phép một xác suất thất bại nhỏ. Trong một số hệ thống an toàn hoặc thời gian thực cứng, dù xác suất rất nhỏ vẫn có thể không được chấp nhận. Khi đó, cần cận xấu nhất hoặc cơ chế giới hạn tài nguyên chắc chắn.

Cận kỳ vọng cũng không thay thế cận xấu nhất. Một thuật toán có thể có kỳ vọng tốt nhưng vẫn có một số đầu vào hoặc chuỗi lựa chọn ngẫu nhiên gây thời gian rất lớn.

## 13. Quy trình chứng minh một cận có xác suất cao

Khi cần chứng minh thuật toán chạy dưới một ngưỡng với xác suất cao, hãy làm theo trình tự:

1. **Xác định đại lượng ngẫu nhiên:** thời gian, số phép so sánh, số va chạm, bộ nhớ hoặc sai số đầu ra.
2. **Xác định không gian xác suất:** ngẫu nhiên của thuật toán, đầu vào hay cả hai.
3. **Nêu sự kiện thành công:** ví dụ \(T(n)\le C f(n)\).
4. **Nêu xác suất thất bại mục tiêu:** \(\delta(n)\), chẳng hạn \(n^{-3}\) hoặc \(e^{-\alpha n}\).
5. **Tính kỳ vọng và các thông tin phụ:** phương sai, tính độc lập, giới hạn của từng biến hoặc điều kiện martingale.
6. **Chọn bất đẳng thức phù hợp:** Markov nếu chỉ biết kỳ vọng; Chebyshev nếu biết phương sai; Chernoff hoặc công cụ tập trung khác nếu có cấu trúc phù hợp.
7. **Nếu cần nhiều sự kiện cùng đúng, dùng hợp xác suất** và phân bổ ngân sách thất bại.
8. **Kiểm tra các giả định của định lý** trước khi áp dụng.
9. **Phát biểu kết quả với đầy đủ ngưỡng, hằng số và xác suất**, đồng thời nêu phạm vi đầu vào mà bảo đảm áp dụng.

Một chứng minh tốt không chỉ ghi “với xác suất cao”. Nó phải cho biết xác suất được lấy trên biến ngẫu nhiên nào, xác suất thất bại giảm ra sao và ngưỡng tài nguyên cụ thể là gì.

## 14. Những lỗi thường gặp

1. **Đồng nhất kỳ vọng với một lần chạy điển hình.** Trung bình có thể bị ảnh hưởng bởi các trường hợp hiếm nhưng rất tốn kém.
2. **Suy ra cận xác suất cao cùng bậc trực tiếp từ kỳ vọng.** Markov thường làm ngưỡng tăng theo \(1/\delta\).
3. **Bỏ qua phần đuôi phân phối.** Xác suất nhỏ nhân với chi phí rất lớn vẫn có thể đóng góp lớn vào kỳ vọng.
4. **Cho rằng cận xác suất cao luôn suy ra cận kỳ vọng.** Cần kiểm soát chi phí trong sự kiện thất bại.
5. **Không nêu không gian xác suất.** Kỳ vọng theo đầu vào và kỳ vọng theo lựa chọn ngẫu nhiên của thuật toán là hai phát biểu khác nhau.
6. **Nhầm xác suất đúng với xác suất chạy nhanh.** Thuật toán Monte Carlo có thể có xác suất lỗi nhỏ; điều đó không tự nói về thời gian chạy.
7. **Dùng Chernoff mà không kiểm tra tính độc lập hoặc giả định liên quan.** Mỗi bất đẳng thức tập trung có điều kiện áp dụng cụ thể.
8. **Quên hợp xác suất khi có nhiều sự kiện.** Bảo đảm riêng lẻ không tự động tạo thành bảo đảm đồng thời với cùng xác suất.
9. **Không định lượng xác suất thất bại.** “Rất hiếm” không thay thế được một hàm \(\delta(n)\).
10. **Đồng nhất cận xác suất cao với cận xấu nhất.** Một cận có xác suất thất bại dương vẫn cho phép các trường hợp vượt ngưỡng.

## 15. Bài tập tự kiểm tra

### Bài 1: Tính kỳ vọng

Một thuật toán cần 20 bước với xác suất 0,7 và 100 bước với xác suất 0,3. Tính kỳ vọng số bước.

**Đáp án:**

\[
\mathbb{E}[T]=20\cdot0.7+100\cdot0.3=44
\]

Kỳ vọng là 44 bước. Điều này không có nghĩa mỗi lần chạy cần đúng 44 bước.

### Bài 2: Áp dụng Markov

Biến ngẫu nhiên không âm T có kỳ vọng không quá 50. Dùng Markov để chặn xác suất T >= 500.

**Đáp án:**

\[
\Pr(T\ge500)
\le\frac{\mathbb{E}[T]}{500}
\le\frac{50}{500}=0.1
\]

Xác suất vượt hoặc bằng 500 không quá 10%.

### Bài 3: Đổi mức xác suất

Biết \(\mathbb{E}[T(n)]\le 8n\). Dùng Markov để tìm ngưỡng bảo đảm xác suất thất bại không quá \(1/n^2\).

**Đáp án:**

Chọn ngưỡng:

\[
a=\frac{8n}{1/n^2}=8n^3
\]

Khi đó:

\[
\Pr(T(n)\ge8n^3)\le\frac{1}{n^2}
\]

Vì vậy T(n) < 8n³ với xác suất ít nhất \(1-1/n^2\).

### Bài 4: Kỳ vọng O(n) nhưng không có cận O(n) với xác suất cao

Cho T(n) bằng \(\lceil n\ln n\rceil\) với xác suất \(1/\ln n\), và bằng 0 trong các trường hợp còn lại. Tính kỳ vọng và xác suất T(n) > Cn với C cố định.

**Đáp án:**

\[
\mathbb{E}[T(n)]
=
\frac{\lceil n\ln n\rceil}{\ln n}
=O(n)
\]

Khi n đủ lớn để \(\ln n>C\):

\[
\Pr(T(n)>Cn)=\frac1{\ln n}
\]

Xác suất thất bại giảm chậm hơn mọi \(n^{-c}\) với c > 0. Do đó cận kỳ vọng O(n) không bảo đảm cận O(n) với xác suất cao theo quy ước xác suất thất bại đa thức nhỏ.

### Bài 5: Cận xác suất cao nhưng kỳ vọng lớn

Cho X(n) bằng 1 với xác suất \(1-1/n\), và bằng n³ với xác suất 1/n. Xác định cận xác suất cao và kỳ vọng.

**Đáp án:**

\[
\Pr(X(n)\le1)=1-\frac1n
\]

Nhưng:

\[
\mathbb{E}[X(n)]
=1-\frac1n+n^2
=\Theta(n^2)
\]

Vì vậy X có cận O(1) với xác suất cao nhưng kỳ vọng không phải O(1).

### Bài 6: Dùng hợp xác suất

Có 100 sự kiện, mỗi sự kiện có xác suất thất bại không quá 0,0001. Dùng hợp xác suất để chặn xác suất có ít nhất một sự kiện thất bại.

**Đáp án:**

\[
\Pr(\text{ít nhất một thất bại})
\le100\cdot0.0001=0.01
\]

Xác suất có ít nhất một thất bại không quá 1%, nên xác suất tất cả sự kiện đều thành công ít nhất là 99%.

### Bài 7: Chọn công cụ phù hợp

Một đại lượng X là tổng của n biến Bernoulli độc lập. Cần chứng minh X gần kỳ vọng với xác suất rất cao. Nên cân nhắc công cụ nào?

**Đáp án:**

Có thể dùng bất đẳng thức Chernoff vì X là tổng các biến Bernoulli độc lập. Cần xác định kỳ vọng \(\mu\), sai lệch tương đối \(\varepsilon\) và kiểm tra điều kiện của dạng cận được áp dụng. Nếu chỉ biết kỳ vọng mà không có tính độc lập hay thông tin phân phối, Markov là lựa chọn tổng quát hơn nhưng thường lỏng hơn.

## 16. Kết luận về hai loại bảo đảm

Cận kỳ vọng mô tả trung bình của tài nguyên trên một không gian xác suất đã xác định. Cận có xác suất cao mô tả ngưỡng tài nguyên mà phần lớn các lần chạy không vượt qua, cùng với xác suất thất bại được định lượng.

Markov cho phép chuyển cận kỳ vọng thành cận xác suất, nhưng thường phải tăng ngưỡng theo nghịch đảo xác suất thất bại. Muốn giữ ngưỡng gần kỳ vọng, cần khai thác thêm cấu trúc phân phối bằng Chebyshev, Chernoff, Azuma, McDiarmid hoặc các công cụ phù hợp khác. Ở chiều ngược lại, cận xác suất cao không đủ để suy ra kỳ vọng nếu chi phí trong các trường hợp hiếm không bị giới hạn.

Khi đọc hoặc trình bày một bảo đảm thuật toán, hãy nêu rõ đại lượng được đo, không gian xác suất, phạm vi đầu vào, ngưỡng tài nguyên và xác suất thất bại. Việc phân biệt các yếu tố đó giúp đánh giá đúng mức độ tin cậy của thuật toán và chọn bảo đảm phù hợp với yêu cầu vận hành.

