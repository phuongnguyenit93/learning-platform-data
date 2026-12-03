# Bất đẳng thức Chebyshev khi biết phương sai hữu hạn

Bất đẳng thức Chebyshev cho biết xác suất một biến ngẫu nhiên lệch xa kỳ vọng bị chặn bởi phương sai chia cho bình phương khoảng lệch. Nếu `X` có kỳ vọng `μ` và phương sai hữu hạn `σ²`, thì với mọi `a>0`:

\[
\boxed{P(|X-\mu|\ge a)\le\frac{\sigma^2}{a^2}}
\]

Kết quả không yêu cầu phân phối chuẩn, không yêu cầu biến ngẫu nhiên rời rạc và không cần giả định độc lập với biến nào khác. Chỉ cần kỳ vọng và phương sai tồn tại hữu hạn. Vì vậy, Chebyshev là công cụ tổng quát để biến thông tin về phương sai thành một cận xác suất cho sai lệch.

Trong phân tích thuật toán, ta có thể dùng bất đẳng thức này để đánh giá xác suất số phép so sánh, thời gian chạy hoặc một đại lượng ngẫu nhiên vượt xa giá trị trung bình. Bài học này xây dựng bất đẳng thức từ Markov, giải thích ý nghĩa của phương sai hữu hạn, áp dụng cho trung bình mẫu và tổng các biến ngẫu nhiên, rồi chỉ ra giới hạn của cận khi muốn đưa ra bảo đảm xác suất cao.

## 1. Kỳ vọng, phương sai và độ lệch

Cho biến ngẫu nhiên `X` có kỳ vọng hữu hạn:

\[
\mu=\mathbb{E}[X].
\]

Phương sai đo mức độ phân tán quanh kỳ vọng:

\[
\sigma^2=\operatorname{Var}(X)
=\mathbb{E}[(X-\mu)^2].
\]

Độ lệch chuẩn là căn bậc hai của phương sai:

\[
\sigma=\sqrt{\operatorname{Var}(X)}.
\]

Vì bình phương luôn không âm, phương sai không âm. Điều kiện phương sai hữu hạn có nghĩa:

\[
\mathbb{E}[(X-\mu)^2]<\infty.
\]

Nếu phương sai bằng `0`, thì `X=μ` gần như chắc chắn (*almost surely*). Khi đó xác suất lệch khỏi kỳ vọng một khoảng dương bằng `0`.

Chebyshev xét xác suất biến ngẫu nhiên cách kỳ vọng ít nhất `a` đơn vị, ở cả hai phía:

\[
|X-\mu|\ge a.
\]

Sự kiện này bao gồm cả `X≤μ-a` và `X≥μ+a`.

## 2. Phát biểu bất đẳng thức Chebyshev

Nếu `X` có kỳ vọng `μ` và phương sai hữu hạn `σ²`, thì với mọi `a>0`:

\[
P(|X-\mu|\ge a)\le\frac{\sigma^2}{a^2}.
\]

Một cách viết theo số lần độ lệch chuẩn là đặt `a=kσ`, với `k>0` và `σ>0`:

\[
\boxed{P(|X-\mu|\ge k\sigma)\le\frac1{k^2}}.
\]

Tương đương:

\[
P(|X-\mu|<k\sigma)\ge1-\frac1{k^2}.
\]

Ví dụ:

| Khoảng quanh kỳ vọng | Cận xác suất nằm ngoài khoảng |
|---|---:|
| Ít nhất `2σ` | `≤ 1/4` |
| Ít nhất `3σ` | `≤ 1/9` |
| Ít nhất `4σ` | `≤ 1/16` |
| Ít nhất `5σ` | `≤ 1/25` |

Các cận này đúng cho mọi phân phối có phương sai hữu hạn. Chúng có thể khá lỏng, nhưng không cần biết hình dạng phân phối.

## 3. Chứng minh từ bất đẳng thức Markov

Bất đẳng thức Markov phát biểu: nếu `Y` là biến ngẫu nhiên không âm và `t>0`, thì:

\[
P(Y\ge t)\le\frac{\mathbb{E}[Y]}{t}.
\]

Ta áp dụng Markov cho biến ngẫu nhiên không âm:

\[
Y=(X-\mu)^2.
\]

Với `a>0`, hai sự kiện sau tương đương:

\[
|X-\mu|\ge a
\quad\Longleftrightarrow\quad
(X-\mu)^2\ge a^2.
\]

Do đó:

\[
\begin{aligned}
P(|X-\mu|\ge a)
&=P((X-\mu)^2\ge a^2)\\
&\le\frac{\mathbb{E}[(X-\mu)^2]}{a^2}\\
&=\frac{\operatorname{Var}(X)}{a^2}\\
&=\boxed{\frac{\sigma^2}{a^2}}.
\end{aligned}
\]

Đó là bất đẳng thức Chebyshev.

### 3.1. Điều kiện nào đã được sử dụng?

Chứng minh chỉ dùng:

- `Y=(X-μ)²` không âm.
- Kỳ vọng của `Y` tồn tại hữu hạn và bằng phương sai `σ²`.
- Ngưỡng `a²` dương.

Không có bước nào giả định `X` có phân phối chuẩn hoặc các biến ngẫu nhiên độc lập. Đây là lý do Chebyshev áp dụng được cho nhiều mô hình xác suất khác nhau.

## 4. Viết theo độ lệch chuẩn và mức tin cậy

Nếu biết độ lệch chuẩn `σ`, ta muốn tìm một khoảng chứa `X` với xác suất ít nhất `1-δ`. Từ Chebyshev, chọn `a` sao cho:

\[
\frac{\sigma^2}{a^2}\le\delta.
\]

Giải bất đẳng thức:

\[
a\ge\frac{\sigma}{\sqrt{\delta}}.
\]

Vì vậy:

\[
\boxed{P\left(|X-\mu|<\frac{\sigma}{\sqrt{\delta}}\right)
\ge1-\delta}
\]

với `0<δ<1`.

Ví dụ, muốn xác suất nằm trong khoảng ít nhất `95%`, đặt `δ=0.05`. Chebyshev cho:

\[
a=\frac{\sigma}{\sqrt{0.05}}\approx4.472\sigma.
\]

Do đó:

\[
P(|X-\mu|<4.472\sigma)\ge0.95.
\]

Đây là một bảo đảm phân phối-tự-do. Nếu biết thêm phân phối hoặc các điều kiện mạnh hơn, có thể thu được khoảng hẹp hơn.

## 5. Ví dụ: số lần xuất hiện mặt ngửa

Tung `n` đồng xu cân bằng độc lập. Gọi `X` là tổng số mặt ngửa. Khi đó `X` có phân phối nhị thức với:

\[
\mu=\mathbb{E}[X]=\frac n2,
\qquad
\sigma^2=\operatorname{Var}(X)=\frac n4.
\]

Chebyshev cho mọi `a>0`:

\[
P\left(\left|X-\frac n2\right|\ge a\right)
\le\frac{n/4}{a^2}
=\frac{n}{4a^2}.
\]

Nếu muốn đánh giá sai lệch tương đối ít nhất `εn`, với `ε>0`:

\[
P\left(\left|X-\frac n2\right|\ge\epsilon n\right)
\le\frac{n/4}{\epsilon^2n^2}
=\frac{1}{4\epsilon^2n}.
\]

Với `ε` cố định, xác suất lệch tương đối lớn giảm theo `O(1/n)`. Đây là một cách chứng minh rằng tỷ lệ mặt ngửa tập trung quanh `1/2` khi số lần tung tăng.

Ví dụ với `n=100` và `ε=0.1`:

\[
P(|X-50|\ge10)\le\frac{1}{4\cdot0.01\cdot100}=\frac14.
\]

Cận nói xác suất sai lệch ít nhất 10 không vượt quá `25%`. Cận thực tế của phân phối nhị thức có thể nhỏ hơn đáng kể; Chebyshev chỉ dùng phương sai nên không khai thác toàn bộ cấu trúc phân phối.

## 6. Áp dụng cho trung bình mẫu

Giả sử `X₁,...,Xₙ` là các biến ngẫu nhiên độc lập, cùng phân phối, có:

\[
\mathbb{E}[X_i]=\mu,
\qquad
\operatorname{Var}(X_i)=\sigma^2<\infty.
\]

Trung bình mẫu:

\[
\overline X=\frac1n\sum_{i=1}^{n}X_i.
\]

Kỳ vọng:

\[
\mathbb{E}[\overline X]
=\frac1n\sum_{i=1}^{n}\mathbb{E}[X_i]
=\mu.
\]

Do độc lập, phương sai của tổng bằng tổng phương sai:

\[
\begin{aligned}
\operatorname{Var}(\overline X)
&=\frac1{n^2}\operatorname{Var}\left(\sum_{i=1}^{n}X_i\right)\\
&=\frac1{n^2}\sum_{i=1}^{n}\operatorname{Var}(X_i)\\
&=\frac{n\sigma^2}{n^2}\\
&=\frac{\sigma^2}{n}.
\end{aligned}
\]

Áp dụng Chebyshev:

\[
\boxed{P(|\overline X-\mu|\ge\epsilon)
\le\frac{\sigma^2}{n\epsilon^2}}
\]

với `ε>0`.

Khi `n` tăng, cận xác suất sai lệch ít nhất `ε` giảm theo `1/n`. Đây là một cách chứng minh dạng cơ bản của luật số lớn yếu (*weak law of large numbers*) trong trường hợp các biến độc lập cùng phân phối có phương sai hữu hạn.

### 6.1. Nếu các quan sát không độc lập

Độc lập không phải điều kiện của Chebyshev. Điều cần có là phương sai của đại lượng đang xét hữu hạn và được biết hoặc được chặn.

Với trung bình mẫu nói chung:

\[
\operatorname{Var}(\overline X)
=\frac1{n^2}\left(
\sum_{i=1}^{n}\operatorname{Var}(X_i)
+2\sum_{i<j}\operatorname{Cov}(X_i,X_j)
\right).
\]

Nếu các biến phụ thuộc, không thể bỏ các hiệp phương sai. Sau khi tính hoặc chặn được phương sai của `X̄`, ta vẫn áp dụng:

\[
P(|\overline X-\mathbb{E}[\overline X]|\ge\epsilon)
\le\frac{\operatorname{Var}(\overline X)}{\epsilon^2}.
\]

## 7. Ứng dụng cho thời gian chạy thuật toán

Giả sử `T` là số phép so sánh của một thuật toán ngẫu nhiên trên đầu vào cố định. Ta biết:

\[
\mathbb{E}[T]=\mu,
\qquad
\operatorname{Var}(T)=\sigma^2<\infty.
\]

Chebyshev cho:

\[
P(|T-\mu|\ge a)\le\frac{\sigma^2}{a^2}.
\]

Nếu quan tâm thời gian chạy vượt một ngưỡng `b>μ`, ta có:

\[
P(T\ge b)
\le P(|T-\mu|\ge b-\mu)
\le\frac{\sigma^2}{(b-\mu)^2}.
\]

Đây là cận trên cho xác suất thời gian chạy lớn hơn hoặc bằng `b`. Cận có thể lỏng vì Chebyshev kiểm soát cả hai phía quanh kỳ vọng, trong khi sự kiện vượt ngưỡng chỉ nằm ở phía trên.

### 7.1. Ví dụ số phép so sánh

Giả sử một thuật toán có số phép so sánh `T` với:

\[
\mathbb{E}[T]=1000,
\qquad
\operatorname{Var}(T)=40000.
\]

Độ lệch chuẩn là `200`. Xác suất số phép so sánh lệch khỏi trung bình ít nhất `400` bị chặn bởi:

\[
P(|T-1000|\ge400)
\le\frac{40000}{400^2}
=\frac14.
\]

Do đó:

\[
P(600<T<1400)\ge0.75.
\]

Ta có một bảo đảm xác suất mà không cần biết phân phối chính xác của `T`.

### 7.2. Vì sao expected-time không đủ?

Hai thuật toán có thể có cùng kỳ vọng thời gian nhưng mức độ biến động rất khác. Một thuật toán có thể chạy gần như ổn định quanh trung bình; thuật toán khác có thể rất nhanh trong hầu hết lần chạy nhưng thỉnh thoảng cực kỳ chậm.

Kỳ vọng chỉ mô tả trung bình. Phương sai và Chebyshev bổ sung thông tin về xác suất lệch xa. Khi đánh giá độ tin cậy hoặc thời hạn hoàn thành, cần xem cả kỳ vọng lẫn xác suất vượt ngưỡng.

## 8. Kết hợp Chebyshev với tổng các biến ngẫu nhiên

Giả sử tổng chi phí:

\[
S_n=\sum_{i=1}^{n}X_i.
\]

Để áp dụng Chebyshev, ta cần kỳ vọng và phương sai của `S_n`:

\[
\mathbb{E}[S_n]=\sum_i\mathbb{E}[X_i],
\]

\[
\operatorname{Var}(S_n)
=\sum_i\operatorname{Var}(X_i)
+2\sum_{i<j}\operatorname{Cov}(X_i,X_j).
\]

Nếu các biến độc lập hoặc ít nhất không tương quan từng đôi, các hiệp phương sai bằng `0` và:

\[
\operatorname{Var}(S_n)=\sum_i\operatorname{Var}(X_i).
\]

Khi đó:

\[
P(|S_n-\mathbb{E}[S_n]|\ge a)
\le\frac{\sum_i\operatorname{Var}(X_i)}{a^2}.
\]

Nếu các biến phụ thuộc, vẫn dùng được Chebyshev nhưng phải tính hoặc chặn cả hiệp phương sai. Không được cộng phương sai như thể các biến độc lập khi chưa có điều kiện phù hợp.

## 9. Chebyshev và Markov: khác nhau ở đâu?

Markov áp dụng cho biến ngẫu nhiên không âm `Y`:

\[
P(Y\ge a)\le\frac{\mathbb{E}[Y]}a.
\]

Chebyshev áp dụng cho độ lệch bình phương quanh kỳ vọng:

\[
P(|X-\mu|\ge a)\le\frac{\operatorname{Var}(X)}{a^2}.
\]

Chebyshev thực chất là Markov áp dụng cho `(X-μ)²`. Vì thế:

- Markov cần kỳ vọng của biến không âm.
- Chebyshev cần phương sai hữu hạn của biến bất kỳ.
- Markov thường cho cận một phía đối với biến không âm.
- Chebyshev cho cận hai phía quanh kỳ vọng.

Nếu `X` không âm, có thể áp dụng cả Markov trực tiếp cho `X` và Chebyshev cho độ lệch của `X`. Hai cận trả lời các câu hỏi khác nhau.

## 10. Chebyshev không yêu cầu phân phối chuẩn

Nếu `X` có phân phối chuẩn, ta có thể dùng bảng chuẩn để tính xác suất trong một khoảng. Nhưng Chebyshev vẫn đúng khi phân phối:

- Rời rạc hoặc liên tục.
- Đối xứng hoặc lệch.
- Có một đỉnh hoặc nhiều đỉnh.
- Bị chặn hoặc không bị chặn, miễn phương sai hữu hạn.

Ví dụ, biến Bernoulli, biến nhị thức, thời gian chạy của thuật toán ngẫu nhiên và số lần va chạm trong bảng băm đều có thể được xét bằng Chebyshev nếu phương sai hữu hạn.

Điểm mạnh là tính tổng quát. Điểm yếu là cận chỉ dùng hai mômen đầu tiên, nên thường không chặt bằng các cận tập trung khai thác thêm độc lập, giới hạn từng biến hoặc hàm sinh moment.

## 11. Một ví dụ phân phối cho thấy cận có thể lỏng

Giả sử `X` là biến chuẩn tắc có trung bình `0` và phương sai `1`. Chebyshev cho:

\[
P(|X|\ge2)\le\frac14.
\]

Phân phối chuẩn thực tế có xác suất đuôi nhỏ hơn nhiều so với `1/4`. Tuy nhiên, nếu chỉ biết `μ=0` và `σ²=1` mà không biết phân phối, ta không được sử dụng xác suất đuôi riêng của phân phối chuẩn.

Chebyshev đưa ra cận đúng cho mọi phân phối thỏa điều kiện, chứ không cố mô tả chính xác một phân phối cụ thể.

## 12. Cận một phía và bất đẳng thức Cantelli

Chebyshev kiểm soát sự kiện lệch theo cả hai phía. Nếu chỉ quan tâm đuôi trên `X-μ≥a`, có thể dùng bất đẳng thức Cantelli (còn gọi là Chebyshev một phía):

\[
P(X-\mu\ge a)
\le\frac{\sigma^2}{\sigma^2+a^2}.
\]

Cận này thường tốt hơn Chebyshev cho một phía, nhưng cần một chứng minh riêng và không nên nhầm với công thức hai phía:

\[
P(|X-\mu|\ge a)\le\frac{\sigma^2}{a^2}.
\]

Trong bài này, kết quả trọng tâm là Chebyshev hai phía; Cantelli được nhắc đến để người học nhận ra khi câu hỏi chỉ quan tâm xác suất vượt ngưỡng.

## 13. Khi nào nên dùng cận tập trung mạnh hơn?

Chebyshev thường cho xác suất đuôi giảm theo `1/a²`. Trong một số bài toán, ta biết thêm các điều kiện như:

- Các biến độc lập.
- Mỗi biến bị chặn trong một khoảng hữu hạn.
- Các biến có phân phối Bernoulli hoặc nhị thức.
- Tổng có cấu trúc hàm sinh moment phù hợp.

Khi đó, các bất đẳng thức như Chernoff hoặc Hoeffding có thể cho cận giảm theo hàm mũ thay vì đa thức. Chẳng hạn, với tổng các biến Bernoulli độc lập, cận Chernoff có thể cho xác suất lệch tương đối giảm theo `exp(-c n)` với một hằng số `c>0` phụ thuộc mức lệch.

Không nên dùng cận mạnh hơn nếu chưa chứng minh các giả định của nó. Chebyshev thường là lựa chọn an toàn khi chỉ biết phương sai hữu hạn.

## 14. Những lỗi thường gặp

- **Quên điều kiện phương sai hữu hạn:** Nếu phương sai vô hạn, công thức Chebyshev không cho cận hữu ích.
- **Dùng `a=0`:** Bất đẳng thức yêu cầu `a>0`.
- **Nhầm phương sai với độ lệch chuẩn:** Tử số là `σ²`, không phải `σ`.
- **Quên bình phương khoảng lệch:** Mẫu số là `a²`.
- **Dùng Chebyshev như thể `X` phải có phân phối chuẩn:** Không cần giả định chuẩn.
- **Cho rằng cần các biến độc lập để áp dụng Chebyshev cho một biến:** Chebyshev chỉ cần phương sai của biến đang xét hữu hạn.
- **Cộng phương sai của các biến phụ thuộc mà bỏ hiệp phương sai:** Phải kiểm tra độc lập hoặc không tương quan.
- **Đồng nhất expected-time với high-probability:** Kỳ vọng không tự cung cấp xác suất vượt ngưỡng; cần thêm phương sai hoặc một cận đuôi.
- **Dùng cận hai phía cho câu hỏi một phía mà không giải thích:** Có thể dùng Cantelli nếu cần cận một phía chặt hơn.
- **Diễn giải cận trên như xác suất chính xác:** Chebyshev chỉ đảm bảo xác suất không vượt quá cận, không khẳng định đạt bằng cận.
- **So sánh cận từ các mô hình khác nhau:** Chernoff/Hoeffding thường cần giả định mạnh hơn Chebyshev.

## 15. Quy trình áp dụng Chebyshev

Khi muốn chặn xác suất một đại lượng lệch khỏi kỳ vọng, hãy thực hiện:

1. Xác định biến ngẫu nhiên `X` và sự kiện cần chặn.
2. Tính hoặc chặn kỳ vọng `μ=E[X]`.
3. Tính hoặc chặn phương sai `σ²=Var(X)`; kiểm tra phương sai hữu hạn.
4. Xác định ngưỡng sai lệch `a>0`.
5. Áp dụng `P(|X-μ|≥a)≤σ²/a²`.
6. Nếu yêu cầu mức tin cậy `1-δ`, chọn `a=σ/√δ`.
7. Nếu `X` là tổng hoặc trung bình, tính phương sai đúng và giữ các hiệp phương sai khi có phụ thuộc.
8. Diễn giải cận là bảo đảm trên xác suất, không phải giá trị chính xác.
9. Nếu cận quá lỏng và có thêm giả định, cân nhắc Markov, Cantelli, Chernoff hoặc Hoeffding phù hợp.
10. Nêu rõ nguồn ngẫu nhiên và mô hình đầu vào khi áp dụng cho thời gian chạy thuật toán.

## 16. Kết luận

Bất đẳng thức Chebyshev biến phương sai hữu hạn thành cận xác suất cho độ lệch khỏi kỳ vọng:

\[
P(|X-\mu|\ge a)\le\frac{\operatorname{Var}(X)}{a^2}.
\]

Chứng minh xuất phát từ Markov bằng cách xét biến không âm `(X-μ)²`. Vì không yêu cầu phân phối chuẩn hoặc tính độc lập, Chebyshev áp dụng rộng rãi cho tổng, trung bình mẫu và các đại lượng ngẫu nhiên trong phân tích thuật toán. Với các biến độc lập cùng phân phối có phương sai hữu hạn, phương sai trung bình mẫu giảm theo `1/n`, tạo ra cận xác suất sai lệch giảm theo `1/n`.

Chebyshev thường không phải cận đuôi mạnh nhất, nhưng là lựa chọn tổng quát khi chỉ biết kỳ vọng và phương sai. Để sử dụng đúng, cần tính phương sai của đại lượng đang xét, giữ các hiệp phương sai khi có phụ thuộc, chọn ngưỡng dương và diễn giải kết quả như một cận trên xác suất thay vì xác suất chính xác.
