# Bất đẳng thức Chebyshev và giới hạn từ phương sai

Nếu chỉ biết một đại lượng có trung bình 100 và phương sai 400, ta chưa biết chính xác xác suất nó vượt 140. Tuy nhiên, phương sai đã đặt một giới hạn cho lượng xác suất có thể nằm xa trung bình.

**Bất đẳng thức Chebyshev** biến thông tin về phương sai thành một cận trên cho xác suất độ lệch lớn. Nó không yêu cầu phân phối chuẩn, tính đối xứng hoặc một công thức đầy đủ của phân phối.

Trong khoa học máy tính, cận này giúp kiểm soát sai số của trung bình lấy mẫu, phân tích chi phí ngẫu nhiên và chứng minh một số kết quả hội tụ. Giá trị của nó nằm ở tính tổng quát; đổi lại, cận có thể lỏng nếu ta biết ít thông tin về phân phối.

## 1. Giả thiết và phát biểu

Cho biến ngẫu nhiên thực \(X\) có kỳ vọng \(\mu\) và phương sai hữu hạn:

\[
\mu=\mathbb E[X],
\qquad
\sigma^2=\operatorname{Var}(X)<\infty.
\]

Với mọi \(a>0\):

\[
\boxed{
P(|X-\mu|\ge a)\le\frac{\sigma^2}{a^2}.
}
\]

Đây là dạng theo ngưỡng độ lệch tuyệt đối.

Vì mọi xác suất không vượt quá 1, có thể viết cận kết hợp:

\[
P(|X-\mu|\ge a)
\le\min\left(1,\frac{\sigma^2}{a^2}\right).
\]

Bất đẳng thức cũng đúng cho biến cố \(|X-\mu|>a\), vì biến cố đó nằm trong \(|X-\mu|\ge a\).

### 1.1. Giả thiết nào không cần?

Không cần:

- \(X\) có phân phối chuẩn.
- \(X\) nhận giá trị không âm.
- Phân phối đối xứng quanh kỳ vọng.
- \(X\) là biến rời rạc hay có mật độ.

Nếu \(X\) là tổng của nhiều biến, tính độc lập giữa các số hạng không phải giả thiết của chính Chebyshev. Nó có thể cần ở bước trước đó để tính phương sai của tổng.

### 1.2. Phương sai hữu hạn là điều kiện quan trọng

Khi mômen bậc hai không hữu hạn, không thể thay một giá trị phương sai hữu hạn vào công thức. Một biểu thức cận bằng vô hạn không cho thông tin xác suất hữu ích.

Nếu phương sai bằng 0, \(X=\mu\) với xác suất 1. Khi đó, với mọi \(a>0\), xác suất lệch ít nhất \(a\) bằng 0, đúng với công thức.

## 2. Chứng minh từ bất đẳng thức Markov

Bất đẳng thức Markov nói rằng với biến không âm \(Y\) có kỳ vọng hữu hạn và ngưỡng \(b>0\):

\[
P(Y\ge b)\le\frac{\mathbb E[Y]}b.
\]

Muốn đo độ lệch hai phía của \(X\), đặt:

\[
Y=(X-\mu)^2.
\]

Biến này không âm và:

\[
\mathbb E[Y]=\sigma^2.
\]

Vì \(a>0\):

\[
\{|X-\mu|\ge a\}
=\{(X-\mu)^2\ge a^2\}.
\]

Áp dụng Markov với ngưỡng \(a^2\):

\[
P(|X-\mu|\ge a)
\le\frac{\mathbb E[(X-\mu)^2]}{a^2}
=\frac{\sigma^2}{a^2}.
\]

### Một cách nhìn bằng chỉ báo

Trên từng kết quả, ta có:

\[
a^2\mathbf1_{\{|X-\mu|\ge a\}}
\le(X-\mu)^2.
\]

Khi biến cố lệch lớn xảy ra, bình phương độ lệch ít nhất bằng \(a^2\). Khi biến cố không xảy ra, vế trái bằng 0 còn vế phải không âm.

Lấy kỳ vọng hai vế:

\[
a^2P(|X-\mu|\ge a)\le\sigma^2.
\]

Chia cho \(a^2\) cho cùng kết luận. Lập luận cho thấy nếu có quá nhiều xác suất nằm xa trung bình, trung bình bình phương độ lệch sẽ buộc phải lớn.

## 3. Dạng theo số độ lệch chuẩn

Nếu \(\sigma>0\), đặt \(a=k\sigma\), với \(k>0\). Khi đó:

\[
\boxed{
P(|X-\mu|\ge k\sigma)\le\frac1{k^2}.
}
\]

Lấy biến cố đối:

\[
\boxed{
P(|X-\mu|<k\sigma)\ge1-\frac1{k^2}.
}
\]

Cận dưới chỉ hữu ích khi \(k>1\). Nếu \(k\le1\), vế phải không dương hoặc cận trên ban đầu không nhỏ hơn 1.

| Khoảng quanh kỳ vọng | Cận dưới cho xác suất nằm trong khoảng mở |
|---|---:|
| \(\mu\pm\sigma\) | 0 |
| \(\mu\pm2\sigma\) | \(3/4=75\%\) |
| \(\mu\pm3\sigma\) | \(8/9\approx88{,}89\%\) |
| \(\mu\pm5\sigma\) | \(24/25=96\%\) |
| \(\mu\pm10\sigma\) | \(99/100=99\%\) |

Khoảng đóng tương ứng cũng có xác suất ít nhất bằng cùng cận dưới, vì nó chứa khoảng mở. Cần giữ rõ dấu bất đẳng thức nếu bài toán có khối xác suất tại biên.

Các tỷ lệ này là bảo đảm tổng quát từ phương sai. Chúng không phải các tỷ lệ bao phủ quen thuộc của phân phối chuẩn, vốn cần giả thiết phân phối riêng.

## 4. Ví dụ độ lệch của thời gian xử lý

Giả sử thời gian xử lý \(T\), tính bằng mili giây, có:

\[
\mathbb E[T]=100,
\qquad\operatorname{Var}(T)=400.
\]

Độ lệch chuẩn bằng 20 ms. Muốn giới hạn xác suất thời gian cách trung bình ít nhất 60 ms:

\[
P(|T-100|\ge60)
\le\frac{400}{60^2}
=\frac19.
\]

Vì vậy:

\[
P(40<T<160)\ge\frac89.
\]

Không cần biết thời gian xử lý có dạng phân phối gì, miễn hai mômen đã cho thực sự đúng và hữu hạn.

### 4.1. Từ hai phía sang một phía

Biến cố \(T\ge160\) nằm trong biến cố \(|T-100|\ge60\), nên:

\[
P(T\ge160)\le\frac19.
\]

Đây là cận hợp lệ cho đuôi trên. Nhưng Chebyshev hai phía không cho phép tự chia đôi cận thành \(1/18\). Phân phối có thể không đối xứng và phần lớn xác suất lệch lớn có thể nằm ở một phía.

### 4.2. Cận không phải xác suất chính xác

Ta không kết luận \(P(T\ge160)=1/9\). Xác suất thật có thể nhỏ hơn nhiều, thậm chí bằng 0, tùy phân phối.

Thông tin trung bình và phương sai chỉ giới hạn những phân phối có thể có; chưa chọn ra duy nhất một phân phối.

## 5. Giải ngược để chọn một ngưỡng bảo đảm

Muốn xác suất độ lệch ít nhất \(a\) không vượt \(\delta\in(0,1)\), có thể yêu cầu:

\[
\frac{\sigma^2}{a^2}\le\delta.
\]

Suy ra điều kiện đủ:

\[
\boxed{a\ge\frac\sigma{\sqrt\delta}.}
\]

Ví dụ, nếu \(\sigma=4\) đơn vị và muốn xác suất lệch lớn không vượt \(0{,}05\), có thể chọn:

\[
a\ge\frac4{\sqrt{0{,}05}}\approx17{,}889.
\]

Đây là một ngưỡng bảo đảm theo Chebyshev, không khẳng định đó là ngưỡng nhỏ nhất cho phân phối thật.

Trong mô hình có phân phối đầy đủ, có thể tính phân vị chính xác hoặc dùng một cận mạnh hơn. Chebyshev hữu ích khi ta chỉ muốn dựa vào phương sai mà không thêm giả thiết hình dạng.

## 6. Khi nào Chebyshev tốt hơn Markov trực tiếp?

Giả sử chi phí \(C\ge0\) có:

\[
\mathbb E[C]=100,
\qquad\operatorname{Var}(C)=400.
\]

Muốn đánh giá \(P(C\ge140)\).

Markov trực tiếp cho:

\[
P(C\ge140)\le\frac{100}{140}=\frac57\approx0{,}7143.
\]

Chebyshev cho:

\[
P(C\ge140)
\le P(|C-100|\ge40)
\le\frac{400}{40^2}=0{,}25.
\]

Ở đây Chebyshev dùng thêm thông tin phương sai nên cho cận chặt hơn.

Tuy nhiên, không có quy tắc rằng Chebyshev luôn thắng mọi cách áp dụng Markov. Chebyshev chính là Markov trên bình phương độ lệch. Nếu ngưỡng gần kỳ vọng hoặc phương sai lớn, cận Chebyshev có thể bằng hoặc vượt 1, trong khi một cận khác vẫn hữu ích.

Khi có nhiều cận hợp lệ, có thể lấy giá trị nhỏ nhất của chúng. Mỗi cận phải được xây từ giả thiết đúng với biến và biến cố đang xét.

## 7. Cận một phía mạnh hơn: bất đẳng thức Cantelli

Nếu câu hỏi chỉ quan tâm đuôi trên, có thể dùng một biến thể từ phương sai:

\[
\boxed{
P(X-\mu\ge a)
\le\frac{\sigma^2}{\sigma^2+a^2},
\qquad a>0.
}
\]

Đây là bất đẳng thức Cantelli. Cận đối xứng cho đuôi dưới:

\[
P(X-\mu\le-a)
\le\frac{\sigma^2}{\sigma^2+a^2}.
\]

### 7.1. Ý tưởng chứng minh

Đặt \(Y=X-\mu\), nên \(\mathbb E[Y]=0\), \(\mathbb E[Y^2]=\sigma^2\). Với \(b\ge0\), nếu \(Y\ge a\), thì:

\[
(Y+b)^2\ge(a+b)^2.
\]

Do đó, dùng Markov:

\[
P(Y\ge a)
\le\frac{\mathbb E[(Y+b)^2]}{(a+b)^2}
=\frac{\sigma^2+b^2}{(a+b)^2}.
\]

Chọn \(b=\sigma^2/a\) cho:

\[
P(Y\ge a)\le\frac{\sigma^2}{\sigma^2+a^2}.
\]

Với chi phí ở phần trước, \(a=40\), phương sai 400, Cantelli cho:

\[
P(C\ge140)\le\frac{400}{400+1600}=0{,}2.
\]

Không được dùng cận một phía này cho hợp hai đuôi mà không tính thêm. Nó trả lời câu hỏi khác với \(P(|X-\mu|\ge a)\).

## 8. Trung bình mẫu: từ phương sai tổng đến xác suất sai số

Cho \(X_1,\ldots,X_n\) độc lập, cùng kỳ vọng \(\mu\) và cùng phương sai hữu hạn \(\sigma^2\). Đặt:

\[
\overline X_n=\frac1n\sum_{i=1}^{n}X_i.
\]

Tuyến tính của kỳ vọng cho:

\[
\mathbb E[\overline X_n]=\mu.
\]

Nhờ độc lập:

\[
\operatorname{Var}(\overline X_n)
=\frac1{n^2}\sum_{i=1}^{n}\operatorname{Var}(X_i)
=\frac{\sigma^2}{n}.
\]

Áp dụng Chebyshev cho chính biến \(\overline X_n\):

\[
\boxed{
P(|\overline X_n-\mu|\ge\varepsilon)
\le\frac{\sigma^2}{n\varepsilon^2},
\qquad\varepsilon>0.
}
\]

Trong suy luận này:

- Độc lập được dùng để cộng phương sai.
- Chebyshev được dùng sau khi đã có phương sai của trung bình.

Chỉ cần các cặp không tương quan cùng các mômen phù hợp để có công thức phương sai trên; độc lập là một điều kiện đủ quen thuộc và dễ phát biểu.

### 8.1. Sai số giảm theo cỡ mẫu như thế nào?

Muốn cận xác suất không vượt \(\delta\), cần:

\[
\boxed{n\ge\frac{\sigma^2}{\delta\varepsilon^2}.}
\]

Lấy số nguyên đủ lớn bằng cách làm tròn lên.

Giảm ngưỡng sai số \(\varepsilon\) một nửa làm cỡ mẫu đủ theo cận này tăng bốn lần. Giảm mức xác suất thất bại \(\delta\) một nửa làm cỡ mẫu đủ tăng hai lần.

Đây là điều kiện đủ từ Chebyshev, không phải một khẳng định tối ưu về số mẫu cần thiết.

## 9. Ví dụ chọn cỡ mẫu cho một trung bình

Giả sử các phép đo độc lập có cùng kỳ vọng \(\mu\), và biết một cận phương sai:

\[
\operatorname{Var}(X_i)\le144\text{ ms}^2.
\]

Muốn bảo đảm:

\[
P(|\overline X_n-\mu|\ge3\text{ ms})\le0{,}05.
\]

Ta có:

\[
P(|\overline X_n-\mu|\ge3)
\le\frac{144}{9n}.
\]

Chỉ cần:

\[
\frac{144}{9n}\le0{,}05
\quad\Longleftrightarrow\quad
n\ge320.
\]

Với 320 phép đo theo đúng mô hình, xác suất trung bình mẫu lệch ít nhất 3 ms không vượt 5%.

Không nên diễn giải rằng mọi bộ 320 phép đo đều cho sai số nhỏ hơn 3 ms. Bảo đảm có xác suất thất bại cho phép; nó không phải cận chắc chắn trên từng bộ mẫu.

Nếu cận phương sai 144 chỉ là một con số suy đoán từ một ít dữ liệu mà chưa được bảo đảm, kết luận xác suất trên cũng chưa được chứng minh bởi Chebyshev. Cần phân biệt tham số hoặc cận đã biết với một thống kê ước lượng.

## 10. Ước lượng xác suất bằng chỉ báo Bernoulli

Giả sử \(I_1,\ldots,I_n\) độc lập cùng phân phối Bernoulli\((p)\). Trung bình:

\[
\widehat p=\frac1n\sum_{i=1}^{n}I_i
\]

là tỷ lệ quan sát biến cố. Khi đó:

\[
\mathbb E[\widehat p]=p,
\qquad\operatorname{Var}(\widehat p)=\frac{p(1-p)}n.
\]

Chebyshev cho:

\[
P(|\widehat p-p|\ge\varepsilon)
\le\frac{p(1-p)}{n\varepsilon^2}.
\]

Vì với mọi \(p\in[0,1]\):

\[
p(1-p)\le\frac14,
\]

ta có cận không cần biết trước \(p\):

\[
\boxed{
P(|\widehat p-p|\ge\varepsilon)
\le\frac1{4n\varepsilon^2}.
}
\]

Ví dụ, muốn sai số tuyệt đối nhỏ hơn \(0{,}05\) với xác suất ít nhất \(0{,}95\), điều kiện đủ là:

\[
n\ge\frac1{4\times0{,}05\times0{,}05^2}=2000.
\]

Ngưỡng \(0{,}05\) ở đây là 5 điểm phần trăm, không phải sai số tương đối 5% của \(p\).

Đối với các biến bị chặn như Bernoulli và có giả thiết độc lập thích hợp, có những cận mạnh hơn Chebyshev. Cận trên vẫn hữu ích như một bảo đảm đơn giản chỉ dựa vào phương sai tối đa.

## 11. Từ Chebyshev đến luật số lớn yếu

Giữ \(\varepsilon>0\) cố định. Nếu trung bình mẫu có phương sai \(\sigma^2/n\), thì:

\[
P(|\overline X_n-\mu|\ge\varepsilon)
\le\frac{\sigma^2}{n\varepsilon^2}
\longrightarrow0.
\]

Vậy:

\[
\boxed{\overline X_n\xrightarrow{P}\mu.}
\]

Đây là hội tụ theo xác suất: với mỗi ngưỡng sai số dương cố định, xác suất sai số vượt ngưỡng tiến về 0.

Chứng minh trên cho một phiên bản luật số lớn yếu dưới giả thiết phương sai hữu hạn và khả năng kiểm soát phương sai của trung bình.

Nó không nói:

- Trung bình mẫu bằng đúng \(\mu\) sau một số lượt cố định.
- Sai số giảm đều ở từng bước của mỗi dãy quan sát.
- Mọi biến ngẫu nhiên đều có luật số lớn mà không cần giả thiết.
- Đây đã là một chứng minh hội tụ gần chắc chắn.

Những kiểu hội tụ khác nhau có định nghĩa và điều kiện riêng. Một cận xác suất cho mỗi \(n\) phải được sử dụng đúng theo loại kết luận cần chứng minh.

## 12. Dữ liệu phụ thuộc có thể không giảm sai số như mong đợi

Nếu các biến không độc lập, phương sai của trung bình là:

\[
\operatorname{Var}(\overline X_n)
=\frac1{n^2}\left(
\sum_i\operatorname{Var}(X_i)
+2\sum_{i<j}\operatorname{Cov}(X_i,X_j)
\right).
\]

Chebyshev vẫn dùng được nếu phương sai này hữu hạn. Nhưng không được tự thay nó bằng \(\sigma^2/n\).

### 12.1. Quan sát lặp lại cùng một biến

Nếu \(X_i=Z\) với mọi \(i\), thì:

\[
\overline X_n=Z.
\]

Phương sai không giảm theo \(n\). Ghi lại cùng một thông tin nhiều lần không tạo ra nhiều quan sát độc lập.

### 12.2. Thành phần chung trong một lô

Nếu:

\[
X_i=Z+\varepsilon_i,
\]

với \(Z\) độc lập với các nhiễu \(\varepsilon_i\), các nhiễu độc lập với nhau, và:

\[
\operatorname{Var}(Z)=\tau^2,
\qquad\operatorname{Var}(\varepsilon_i)=\sigma^2,
\]

thì:

\[
\operatorname{Var}(\overline X_n)=\tau^2+\frac{\sigma^2}{n}.
\]

Chebyshev cho:

\[
P(|\overline X_n-\mathbb E[\overline X_n]|\ge\varepsilon)
\le\frac{\tau^2+\sigma^2/n}{\varepsilon^2}.
\]

Tăng số quan sát trong cùng lô không loại bỏ độ biến động chung. Trong đo hiệu năng, đó có thể là trạng thái tải hoặc điều kiện tài nguyên chung mà mọi yêu cầu của lô đều gặp.

## 13. Cận có thể đạt được: vì sao không thể luôn cải thiện chỉ bằng phương sai?

Cho \(\sigma>0\), \(k\ge1\), xây biến \(X\) có ba giá trị:

\[
P(X=\mu+k\sigma)=\frac1{2k^2},
\]

\[
P(X=\mu-k\sigma)=\frac1{2k^2},
\]

\[
P(X=\mu)=1-\frac1{k^2}.
\]

Các xác suất không âm và tổng bằng 1. Tính đối xứng cho kỳ vọng \(\mu\). Phương sai:

\[
\operatorname{Var}(X)
=2\times\frac1{2k^2}\times(k\sigma)^2
=\sigma^2.
\]

Đồng thời:

\[
P(|X-\mu|\ge k\sigma)=\frac1{k^2}.
\]

Cận Chebyshev đạt đúng bằng dấu bằng cho biến cố có dấu \(\ge\). Vì vậy, nếu chỉ biết trung bình và phương sai, không thể thay \(1/k^2\) bằng một cận nhỏ hơn áp dụng cho mọi phân phối trong lớp này.

Điều đó không có nghĩa cận luôn gần xác suất thật của một bài cụ thể. Nó nói có những phân phối cực trị làm cận chặt; muốn cải thiện đồng loạt cần thêm thông tin như phân phối, miền bị chặn hoặc cấu trúc khác.

Ví dụ với \(k=2\), khối xác suất tại mỗi điểm \(\mu\pm2\sigma\) bằng \(1/8\), còn tại \(\mu\) bằng \(3/4\). Xác suất nằm ngoài hoặc đúng biên hai độ lệch chuẩn bằng \(1/4\).

## 14. Khi nào nên dùng và khi nào cần thêm công cụ?

| Tình huống | Vai trò của Chebyshev |
|---|---|
| Biết trung bình và cận phương sai, chưa biết phân phối | Cho một bảo đảm tổng quát trực tiếp |
| Muốn chứng minh trung bình hội tụ theo xác suất | Kết hợp với phương sai trung bình tiến về 0 |
| Biến số là tổng các thành phần phụ thuộc | Dùng sau khi tính hoặc chặn đúng phương sai tổng |
| Chỉ quan tâm một đuôi | Có thể dùng Chebyshev, hoặc Cantelli để tận dụng hướng lệch |
| Có PMF hoặc CDF chính xác dễ tính | Tính trực tiếp có thể cho kết quả mạnh hơn |
| Cần xác suất đuôi rất nhỏ | Cận có thể lỏng; xem thêm cấu trúc mô hình và cận phù hợp |
| Phương sai chưa biết, chỉ có phương sai mẫu | Chưa thể coi cận dựa trên tham số là đã được chứng nhận |
| Phương sai vô hạn hoặc không xác định | Không dùng dạng hữu hạn của bài |

Không nên dùng xấp xỉ chuẩn chỉ để thay một cận tổng quát nếu chưa có giả thiết phân phối hoặc định lý xấp xỉ phù hợp. Ngược lại, khi có thêm cấu trúc mạnh, không cần giới hạn mình vào Chebyshev nếu câu hỏi đòi hỏi độ chính xác tốt hơn.

## 15. Quy trình áp dụng có thể kiểm tra

1. Xác định biến cần chặn: một lần đo, tổng hay trung bình mẫu.
2. Viết kỳ vọng của chính biến đó, không dùng nhầm kỳ vọng của số hạng thành phần.
3. Tính phương sai hoặc một cận trên đã được bảo đảm cho phương sai.
4. Nếu có tổng, kiểm tra độc lập, không tương quan hoặc các số hạng hiệp phương sai cần giữ.
5. Chuyển câu hỏi thành độ lệch khỏi kỳ vọng; nếu dùng cận hai phía cho một đuôi, viết rõ quan hệ bao hàm.
6. Thế vào \(\sigma^2/a^2\), giữ đơn vị nhất quán và lấy cận nhỏ hơn với 1.
7. Nếu giải ngược tìm cỡ mẫu hoặc ngưỡng, nói rõ đó là điều kiện đủ theo cận.
8. Kết luận bằng bất đẳng thức và xác suất bảo đảm; không biến cận thành một giá trị chính xác.

Nếu ngưỡng cần chặn không nằm về phía phù hợp của kỳ vọng, phải đọc lại biến cố. Ví dụ, với đuôi trên \(P(X\ge b)\), cách dùng \(a=b-\mu\) yêu cầu \(b>\mu\).

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách sửa |
|---|---|
| Chebyshev chỉ đúng cho phân phối chuẩn | Nó chỉ cần các mômen hữu hạn phù hợp, không cần hình dạng chuẩn |
| Phương sai 9 thì thay \(\sigma=9\) | Phương sai là \(\sigma^2\); độ lệch chuẩn là 3 |
| Cận lớn hơn 1 là một xác suất lớn hơn 1 | Đó là cận chưa hữu ích; kết hợp với cận 1 |
| Cận hai phía chia đôi để lấy một phía | Không có đối xứng thì không được chia; dùng bao hàm hoặc Cantelli |
| \(P\le c\) nghĩa là \(P=c\) | Giữ đúng ý nghĩa giới hạn trên |
| Mọi trung bình đều có phương sai \(\sigma^2/n\) | Phải kiểm tra quan hệ phụ thuộc và hiệp phương sai |
| Thay phương sai mẫu vào là có bảo đảm lý thuyết ngay | Phương sai ước lượng chưa phải cận được biết chắc của tham số |
| Sai số 0,05 nghĩa là sai số tương đối 5% | Xác định sai số tuyệt đối hay tương đối trước khi tính |
| Luật số lớn cho biết sau một số mẫu thì sai số luôn nhỏ | Hội tụ theo xác suất không phải bảo đảm đúng trên mọi mẫu hữu hạn |
| Cỡ mẫu Chebyshev là cỡ mẫu nhỏ nhất có thể | Nó là một điều kiện đủ từ cận, có thể bảo thủ |

## 17. Bài tập tự kiểm tra

### Bài 1: cận hai phía

Cho \(\mathbb E[X]=20\), \(\operatorname{Var}(X)=16\). Chặn \(P(|X-20|\ge8)\).

**Gợi ý lời giải:** Cận bằng \(16/64=1/4\). Suy ra xác suất \(12<X<28\) ít nhất bằng \(3/4\).

### Bài 2: phương sai và độ lệch chuẩn

Một biến có độ lệch chuẩn 5. Xác suất cách kỳ vọng ít nhất 20 có cận Chebyshev bằng bao nhiêu?

**Gợi ý lời giải:** Phương sai là 25, nên cận bằng \(25/400=1/16\). Ngưỡng tương ứng bốn độ lệch chuẩn.

### Bài 3: tìm cỡ mẫu

Các quan sát độc lập có cùng kỳ vọng và phương sai không vượt 9. Muốn trung bình mẫu lệch ít nhất 0,5 với xác suất không quá 0,1, cần cỡ mẫu đủ theo Chebyshev là bao nhiêu?

**Gợi ý lời giải:** \(n\ge9/(0{,}1\times0{,}5^2)=360\).

### Bài 4: hai phía và một phía

Cho \(\operatorname{Var}(X)=9\). Với ngưỡng \(\mu+6\), so sánh cận đuôi trên từ Chebyshev và Cantelli.

**Gợi ý lời giải:** Chebyshev cho \(9/36=1/4\); Cantelli cho \(9/(9+36)=1/5\). Không tự chia Chebyshev thành \(1/8\).

### Bài 5: quan sát phụ thuộc

Một biến \(Z\) có phương sai 4. Đặt \(X_i=Z\) với mọi \(i\). Khi lấy 100 quan sát, phương sai trung bình có bằng \(4/100\) không?

**Gợi ý lời giải:** Không. Trung bình vẫn bằng \(Z\), nên phương sai bằng 4. Các quan sát phụ thuộc hoàn toàn.

### Bài 6: kiểm tra tính chặt

Cho \(X\) nhận \(-2,0,2\) với xác suất \(1/8,3/4,1/8\). Tìm kỳ vọng, phương sai và xác suất \(|X|\ge2\).

**Gợi ý lời giải:** Kỳ vọng 0, phương sai 1, xác suất đuôi bằng \(1/4\), đúng bằng cận Chebyshev \(1/2^2\).

## 18. Những điều cần nắm vững

Chebyshev cho \(P(|X-\mu|\ge a)\le\sigma^2/a^2\), không yêu cầu phân phối chuẩn. Nó biến phương sai hữu hạn thành một giới hạn xác suất lệch lớn và tạo ra một cách chứng minh hội tụ của trung bình khi phương sai trung bình tiến về 0.

Muốn dùng cận đúng, phải tính phương sai của đúng biến đang xét, giữ các điều kiện phụ thuộc và phân biệt tham số đã biết với ước lượng mẫu. Kết quả là một bảo đảm theo bất đẳng thức, có thể lỏng và không thay thế toàn bộ thông tin phân phối.
