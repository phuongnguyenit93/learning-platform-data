# Vì sao biết kỳ vọng chưa đủ để chặn một lần chạy chậm

Biết thời gian chạy kỳ vọng của một thuật toán cho ta thông tin về mức chi phí trung bình theo một mô hình xác suất. Nhưng kỳ vọng không tự bảo đảm rằng một lần chạy cụ thể sẽ gần giá trị đó. Một thuật toán có thể chạy rất nhanh trong phần lớn trường hợp và đôi khi gặp một lần chạy cực kỳ chậm, trong khi kỳ vọng vẫn thấp.

Để trả lời câu hỏi “xác suất một lần chạy vượt ngưỡng `t` là bao nhiêu?”, ta cần phân tích **đuôi phân phối** (tail probability). Bất đẳng thức Markov cho một cận tổng quát chỉ dựa trên kỳ vọng; Chebyshev dùng thêm phương sai; Chernoff và Hoeffding cho cận mạnh hơn khi có cấu trúc như tính độc lập và giới hạn của các biến thành phần. Union bound giúp kết hợp rủi ro của nhiều sự kiện.

Bài học này giải thích vì sao kỳ vọng chưa đủ để kiểm soát một lần chạy chậm, cách chuyển một bảo đảm kỳ vọng thành cận xác suất, và điều kiện cần có để phát biểu một thuật toán chạy nhanh với xác suất cao.

## 1. Kỳ vọng là trung bình, không phải giới hạn của từng lần chạy

Gọi `T` là thời gian chạy ngẫu nhiên của thuật toán. Kỳ vọng:

\[
\mu=\mathbb E[T]
\]

được tính theo phân phối đầu vào, ngẫu nhiên nội bộ của thuật toán hoặc cả hai, tùy mô hình.

Kỳ vọng không có nghĩa:

- Mọi lần chạy đều tốn không quá `μ`.
- Phần lớn lần chạy chắc chắn nằm trong một khoảng nhỏ quanh `μ`.
- Xác suất vượt một ngưỡng thời gian cụ thể đã được xác định.
- Thuật toán có worst-case bằng kỳ vọng.

Ví dụ, một thuật toán có thể chạy trong `1 ms` với xác suất `0,99` và chạy trong `1001 ms` với xác suất `0,01`. Kỳ vọng là:

\[
\mathbb E[T]=1(0.99)+1001(0.01)=11\text{ ms}.
\]

Mặc dù kỳ vọng chỉ `11 ms`, vẫn có xác suất `1%` một lần chạy mất hơn một giây. Nếu ứng dụng có giới hạn thời gian nghiêm ngặt, chỉ báo cáo kỳ vọng là chưa đủ.

## 2. Đuôi phân phối và xác suất vượt ngưỡng

Với biến ngẫu nhiên thời gian chạy `T`, xác suất vượt ngưỡng `t` là:

\[
P(T\ge t).
\]

Hàm này thường được gọi là xác suất đuôi. Nó trả lời trực tiếp câu hỏi về những lần chạy chậm.

Một phát biểu về đuôi có dạng:

\[
P(T\ge t)\le\delta,
\]

nghĩa là xác suất thời gian chạy ít nhất `t` không vượt quá `δ`.

Nếu `δ=0.01`, ta có một cận rủi ro `1%` cho ngưỡng `t`. Đây là thông tin khác với kỳ vọng. Hai phân phối có thể có cùng kỳ vọng nhưng hàm đuôi rất khác nhau.

## 3. Một ví dụ cho thấy cùng kỳ vọng có thể che giấu đuôi dài

Xét hai thuật toán có thời gian chạy:

**Thuật toán A:** luôn chạy trong `10 ms`.

\[
P(T_A=10)=1,\qquad \mathbb E[T_A]=10.
\]

**Thuật toán B:** chạy trong `0 ms` với xác suất `0,99` và `1000 ms` với xác suất `0,01`.

\[
P(T_B=0)=0.99,\qquad P(T_B=1000)=0.01.
\]

Kỳ vọng của B:

\[
\mathbb E[T_B]=0(0.99)+1000(0.01)=10.
\]

Hai thuật toán có cùng kỳ vọng, nhưng:

\[
P(T_A\ge100)=0,\qquad P(T_B\ge100)=0.01.
\]

Thuật toán B có một đuôi chậm mà kỳ vọng đơn lẻ không thể hiện đầy đủ. Với hệ thống cần giới hạn độ trễ, xác suất vượt ngưỡng và phân vị cao có thể quan trọng ngang hoặc hơn trung bình.

## 4. Bất đẳng thức Markov

Markov là công cụ cơ bản nhất để biến kỳ vọng thành cận xác suất. Nếu `X` là biến ngẫu nhiên không âm và `a>0`, thì:

\[
\boxed{P(X\ge a)\le\frac{\mathbb E[X]}{a}.}
\]

Thời gian chạy và số phép toán là các đại lượng không âm, nên có thể áp dụng Markov.

### Chứng minh

Trên sự kiện `X≥a`, biến `X` ít nhất bằng `a`. Vì vậy:

\[
X\ge a\,\mathbf 1_{\{X\ge a\}},
\]

trong đó `1` là hàm chỉ thị của sự kiện. Lấy kỳ vọng hai vế:

\[
\mathbb E[X]
\ge a\,\mathbb E[\mathbf 1_{\{X\ge a\}}]
=aP(X\ge a).
\]

Chia cho `a`:

\[
P(X\ge a)\le\frac{\mathbb E[X]}{a}.
\]

### Ví dụ về thời gian chạy

Giả sử một thuật toán có thời gian chạy kỳ vọng không quá `100 ms`:

\[
\mathbb E[T]\le100.
\]

Markov cho:

\[
P(T\ge1000)\le\frac{100}{1000}=0.1.
\]

Ta kết luận xác suất một lần chạy mất ít nhất `1000 ms` không vượt `10%`. Đây là cận trên, không phải khẳng định xác suất thực tế bằng `10%`.

## 5. Đọc đúng cận Markov

Từ `E[T]≤μ`, với mọi `c>0`:

\[
P(T\ge c\mu)\le\frac1c
\]

khi `μ>0`.

| Ngưỡng | Cận Markov cho xác suất vượt ngưỡng |
| --- | ---: |
| `2μ` | `1/2` |
| `5μ` | `1/5` |
| `10μ` | `1/10` |
| `100μ` | `1/100` |

Muốn cận xác suất nhỏ hơn, phải đặt ngưỡng cao hơn nhiều lần kỳ vọng. Chẳng hạn, để có cận xác suất không quá `1/n`, Markov chỉ cho:

\[
P(T\ge n\mu)\le\frac1n.
\]

Đây là một bảo đảm hợp lệ nhưng có thể quá lỏng nếu mục tiêu là chứng minh `T=O(μ)` với xác suất `1-n^{-c}` ở cùng một hằng số nhân.

Markov chỉ dùng kỳ vọng và không cần biết phân phối chi tiết. Đổi lại, cận thường không chặt.

## 6. Vì sao Markov không thể luôn cho cận tốt hơn?

Chỉ biết kỳ vọng không thể loại trừ một lượng xác suất nhỏ nằm ở giá trị rất lớn.

Với một số nguyên `M>1`, xét biến ngẫu nhiên:

\[
X=\begin{cases}
0,&\text{với xác suất }1-1/M,\\
M\mu,&\text{với xác suất }1/M.
\end{cases}
\]

Kỳ vọng:

\[
\mathbb E[X]=0\left(1-\frac1M\right)+M\mu\frac1M=\mu.
\]

Nhưng:

\[
P(X\ge M\mu)=\frac1M.
\]

Khi `M` tăng, lần chạy cực lớn trở nên hiếm hơn, nhưng độ lớn của nó cũng tăng tương ứng. Chỉ biết kỳ vọng `μ` không thể cho một cận xác suất mạnh hơn mà không có thêm giả định về phân phối hoặc moment.

Đây là lý do các bảo đảm thời gian kỳ vọng và bảo đảm chạy nhanh với xác suất cao phải được trình bày riêng.

## 7. Bất đẳng thức Chebyshev: dùng thêm phương sai

Nếu biến ngẫu nhiên `X` có kỳ vọng `μ` và phương sai hữu hạn `σ²`, Chebyshev cho:

\[
\boxed{P(|X-\mu|\ge t)\le\frac{\sigma^2}{t^2},\qquad t>0.}
\]

Viết theo số độ lệch chuẩn `k>0`:

\[
P(|X-\mu|\ge k\sigma)\le\frac1{k^2}.
\]

Chebyshev chặn xác suất lệch khỏi kỳ vọng theo cả hai phía. Với thời gian chạy, ta thường quan tâm đuôi phải `P(T≥t)`. Nếu `t>μ`, sự kiện `T≥t` kéo theo `|T-μ|≥t-μ`, nên:

\[
P(T\ge t)
\le\frac{\sigma^2}{(t-\mu)^2}.
\]

Cận này có thể tốt hơn Markov khi phương sai nhỏ so với bình phương khoảng cách từ ngưỡng đến kỳ vọng.

Chebyshev không yêu cầu phân phối chuẩn hoặc tính độc lập giữa các bước. Nó chỉ cần phương sai hữu hạn.

## 8. Ví dụ so sánh Markov và Chebyshev

Giả sử thời gian chạy `T` có:

\[
\mathbb E[T]=100\text{ ms},\qquad SD(T)=20\text{ ms}.
\]

Ta muốn chặn xác suất chạy ít nhất `200 ms`.

Markov:

\[
P(T\ge200)\le\frac{100}{200}=0.5.
\]

Chebyshev, vì `200-100=100`:

\[
P(T\ge200)
\le\frac{20^2}{100^2}=0.04.
\]

Chebyshev cho cận `4%`, tốt hơn cận `50%` của Markov. Cả hai đều là cận trên; xác suất thực tế có thể thấp hơn.

Nếu không biết phương sai hoặc phương sai rất lớn, Chebyshev có thể không cải thiện được Markov. Không có một bất đẳng thức luôn tốt nhất trong mọi tình huống; phải xem thông tin đang có.

## 9. Bất đẳng thức union bound

Trong một thuật toán gồm nhiều thành phần, sự kiện chậm có thể xảy ra ở bất kỳ thành phần nào. Với các sự kiện `A₁,...,Aₙ`, union bound cho:

\[
\boxed{P\left(\bigcup_{i=1}^{n}A_i\right)
\le\sum_{i=1}^{n}P(A_i).}
\]

Không cần các sự kiện độc lập.

Nếu `Aᵢ` là sự kiện tác vụ thứ `i` vượt thời hạn riêng, xác suất có ít nhất một tác vụ vi phạm được chặn bởi tổng xác suất vi phạm từng tác vụ.

### Ví dụ

Một hệ thống chạy `n=100` tác vụ. Nếu mỗi tác vụ có xác suất lỗi không quá `10⁻⁴`, union bound cho:

\[
P(\text{ít nhất một lỗi})
\le100\cdot10^{-4}=0.01.
\]

Vậy xác suất có ít nhất một lỗi không vượt `1%`. Đây là cận bảo thủ; nếu các lỗi độc lập, có thể tính xác suất chính xác hơn, nhưng union bound vẫn đúng khi có phụ thuộc.

## 10. Chernoff bound cho tổng biến độc lập

Markov và Chebyshev chỉ dùng một vài moment. Khi đại lượng cần phân tích là tổng của nhiều biến độc lập, ta có thể khai thác cấu trúc phân phối để có cận đuôi mạnh hơn.

Giả sử:

\[
X=\sum_{i=1}^{n}X_i,
\]

trong đó `Xᵢ` là các biến Bernoulli độc lập và:

\[
\mu=\mathbb E[X]=\sum_i\mathbb E[X_i].
\]

Với `δ>0`, một dạng Chernoff bound cho đuôi trên là:

\[
\boxed{P(X\ge(1+\delta)\mu)
\le\left(\frac{e^\delta}{(1+\delta)^{1+\delta}}\right)^\mu.}
\]

Một cận đơn giản hơn thường dùng là:

\[
P(X\ge(1+\delta)\mu)
\le\exp\left(-\frac{\mu\delta^2}{2+\delta}\right).
\]

Với `0<δ<1`, cận đuôi dưới:

\[
P(X\le(1-\delta)\mu)
\le\exp\left(-\frac{\mu\delta^2}{2}\right).
\]

Các cận này giảm theo hàm mũ của `μ` khi độ lệch tương đối `δ` cố định. Chúng mạnh hơn cận đa thức của Markov trong nhiều tình huống, nhưng cần giả định độc lập và dạng biến phù hợp.

## 11. Ví dụ: số lần va chạm hoặc số tác vụ chậm

Giả sử có `n` phép thử độc lập, mỗi phép thử tạo một sự kiện với xác suất `p`. Gọi `X` là số sự kiện:

\[
X=\sum_{i=1}^{n}X_i,\qquad X_i\sim Bernoulli(p).
\]

Kỳ vọng là `μ=np`. Chernoff cho xác suất số sự kiện vượt `1+δ` lần kỳ vọng:

\[
P(X\ge(1+\delta)np)
\le\exp\left(-\frac{np\delta^2}{2+\delta}\right).
\]

Ví dụ, nếu số va chạm độc lập hoặc được mô hình hóa bằng các biến chỉ thị độc lập, cận này có thể chặn xác suất số va chạm vượt xa mức trung bình. Trong một bảng băm thực tế, các sự kiện va chạm có thể phụ thuộc vì cùng dùng hàm băm và cùng tập khóa; không được áp dụng Chernoff nếu chưa chứng minh mô hình độc lập hoặc một điều kiện tổng quát phù hợp.

## 12. Hoeffding bound cho các biến bị chặn

Chernoff thường được trình bày cho tổng biến Bernoulli. Hoeffding mở rộng sang các biến độc lập bị chặn.

Giả sử `X₁,...,Xₙ` độc lập và:

\[
a_i\le X_i\le b_i.
\]

Đặt `S=ΣXᵢ`. Với `t>0`, Hoeffding cho:

\[
\boxed{P(S-\mathbb E[S]\ge t)
\le\exp\left(-\frac{2t^2}{\sum_{i=1}^{n}(b_i-a_i)^2}\right).}
\]

Cận hai phía:

\[
P(|S-\mathbb E[S]|\ge t)
\le2\exp\left(-\frac{2t^2}{\sum_i(b_i-a_i)^2}\right).
\]

Hoeffding hữu ích khi chi phí của từng bước độc lập và có giới hạn rõ. Nếu một bước có thể tốn thời gian không giới hạn hoặc các bước phụ thuộc mà không có điều kiện kiểm soát, không thể áp dụng trực tiếp công thức này.

## 13. Expected time khác high-probability time

Một thuật toán có thời gian kỳ vọng `O(f(n))` nghĩa là:

\[
\mathbb E[T(n)]=O(f(n)).
\]

Một bảo đảm với xác suất cao thường có dạng: tồn tại hằng số `c>0` sao cho:

\[
P(T(n)>C f(n))\le n^{-c}
\]

với một hằng số `C` phù hợp và `n` đủ lớn.

Đây là hai phát biểu khác nhau. Từ Markov, nếu `E[T]≤a f(n)`, ta có:

\[
P(T\ge C f(n))\le\frac aC.
\]

Để làm cận này thành `n^{-c}`, phải chọn `C=a n^c`, dẫn đến ngưỡng `a n^c f(n)`, không còn là cùng bậc `f(n)` với hằng số cố định. Vì vậy, kỳ vọng đa thức không tự suy ra thời gian đa thức với xác suất `1-n^{-c}` ở cùng ngưỡng.

Muốn chứng minh high probability ở ngưỡng mong muốn, thường cần thêm thông tin về phương sai, tính độc lập, moment sinh hoặc cấu trúc đặc biệt của thuật toán.

## 14. Ví dụ: thuật toán có expected O(n) nhưng cận đuôi yếu

Giả sử một thuật toán ngẫu nhiên có:

\[
\mathbb E[T(n)]\le10n.
\]

Markov cho:

\[
P(T(n)\ge100n)\le0.1.
\]

Đây là một cận hữu ích ở ngưỡng `100n`, nhưng không cho biết:

\[
P(T(n)\ge20n)
\]

có nhỏ theo `n` hay không. Markov chỉ cho cận `1/2` ở ngưỡng `20n`.

Nếu ta muốn xác suất vượt `20n` giảm như `n^{-2}`, cần một lập luận mạnh hơn. Có thể phân tích phương sai và dùng Chebyshev, hoặc khai thác cấu trúc độc lập để dùng Chernoff/Hoeffding hay một cận đuôi chuyên biệt.

## 15. Cận đuôi và phân vị

Với biến thời gian chạy `T`, phân vị `q` là ngưỡng `t_q` sao cho xác suất thời gian chạy không vượt ngưỡng đó đạt ít nhất tỷ lệ `q` theo quy ước phân vị.

Ví dụ:

- p50 là trung vị.
- p95 là ngưỡng mà khoảng `95%` lần chạy không vượt qua.
- p99 là ngưỡng mà khoảng `99%` lần chạy không vượt qua.

Phân vị cung cấp cách diễn giải trực tiếp cho độ trễ cao. Một cận đuôi:

\[
P(T\ge t)\le\delta
\]

cho biết phân vị `1-δ` không vượt quá `t` (cần chú ý quy ước dấu bằng và tính liên tục của phân phối). Ngược lại, biết p99 từ benchmark là một ước lượng thực nghiệm, không tự động là bảo đảm toán học cho mọi đầu vào.

## 16. Kết hợp rủi ro của nhiều thành phần

Giả sử thời gian hoặc độ trễ của hệ thống gồm `n` thành phần. Nếu muốn bảo đảm mọi thành phần đều không vượt ngưỡng tương ứng, ta có thể dùng union bound:

\[
P(\exists i:X_i\ge t_i)
\le\sum_{i=1}^{n}P(X_i\ge t_i).
\]

Nếu tổng xác suất lỗi được phân bổ sao cho:

\[
\sum_{i=1}^{n}\delta_i\le\delta,
\]

và mỗi thành phần thỏa `P(Xᵢ≥tᵢ)≤δᵢ`, thì xác suất có ít nhất một thành phần vượt ngưỡng không quá `δ`.

Đây là cách phân bổ ngân sách rủi ro. Nó hữu ích trong phân tích pipeline hoặc hệ thống gồm nhiều bước, nhưng cận có thể lỏng vì không xét sự phụ thuộc giữa các sự kiện.

## 17. Chọn bất đẳng thức theo thông tin có sẵn

| Thông tin đã biết | Công cụ phù hợp | Cận nhận được |
| --- | --- | --- |
| Chỉ biết `X≥0` và `E[X]` | Markov | `P(X≥a)≤E[X]/a` |
| Biết `E[X]` và `Var(X)` | Chebyshev | `P(|X-μ|≥t)≤Var(X)/t²` |
| Nhiều biến Bernoulli độc lập | Chernoff | Cận đuôi giảm theo hàm mũ |
| Nhiều biến độc lập và bị chặn | Hoeffding | Cận đuôi theo khoảng giá trị |
| Nhiều sự kiện có rủi ro riêng | Union bound | Cộng các xác suất sự kiện |

Không có cận nào tự động áp dụng cho mọi thuật toán. Trước tiên phải xác định biến ngẫu nhiên, miền giá trị, nguồn ngẫu nhiên và các giả định độc lập hoặc bị chặn.

## 18. Quy trình chứng minh một lần chạy chậm là hiếm

Khi cần chứng minh thời gian chạy vượt ngưỡng `t` với xác suất nhỏ, hãy làm theo các bước:

1. Định nghĩa biến ngẫu nhiên `T` và nguồn ngẫu nhiên đang xét.
2. Xác định ngưỡng chậm `t` và xác suất mục tiêu `δ`.
3. Kiểm tra `T` không âm để dùng Markov.
4. Tính hoặc chặn kỳ vọng `E[T]`.
5. Nếu có phương sai, thử dùng Chebyshev cho khoảng cách `t-E[T]`.
6. Nếu `T` là tổng các biến độc lập, kiểm tra điều kiện để dùng Chernoff hoặc Hoeffding.
7. Nếu có nhiều thành phần hoặc nhiều sự kiện lỗi, dùng union bound.
8. Giữ nguyên giả định trong kết luận: độc lập, bị chặn, phân phối hoặc moment hữu hạn.
9. Chuyển cận xác suất thành phát biểu high probability hoặc phân vị khi phù hợp.
10. Phân biệt cận toán học với ước lượng phân vị từ benchmark.

```mermaid
flowchart TD
    A[Định nghĩa thời gian chạy ngẫu nhiên T] --> B[Chọn ngưỡng chậm t và xác suất delta]
    B --> C{Chỉ biết kỳ vọng và T không âm?}
    C -->|Có| D[Markov]
    C -->|Biết phương sai| E[Chebyshev]
    C -->|T là tổng biến độc lập| F[Chernoff hoặc Hoeffding]
    D --> G[Nhận cận P(T >= t)]
    E --> G
    F --> G
    G --> H{Có nhiều sự kiện?}
    H -->|Có| I[Union bound]
    H -->|Không| J[Kiểm tra giả định và kết luận]
    I --> J
```

## 19. Những lỗi thường gặp

- **Coi kỳ vọng là giới hạn mỗi lần chạy:** một số ít lần chạy rất chậm vẫn có thể giữ kỳ vọng thấp.
- **Đọc cận Markov như xác suất chính xác:** Markov cho cận trên, không cho xác suất thực tế.
- **Dùng Markov cho biến có thể âm:** điều kiện cơ bản là biến không âm.
- **Quên phương sai trong Chebyshev:** cận phụ thuộc `Var(X)` và khoảng cách từ ngưỡng đến kỳ vọng.
- **Áp dụng Chernoff/Hoeffding khi thiếu độc lập hoặc giới hạn:** phải kiểm tra điều kiện của các biến thành phần.
- **Cộng xác suất mà quên union bound chỉ là cận:** kết quả có thể lỏng nhưng vẫn hợp lệ.
- **Nhầm expected polynomial với high probability polynomial:** kỳ vọng đa thức không tự bảo đảm đuôi nhỏ ở cùng ngưỡng.
- **Xem p99 benchmark là bảo đảm worst-case:** phân vị thực nghiệm không chứng minh mọi đầu vào.
- **Bỏ qua nguồn ngẫu nhiên:** cần nói rõ xác suất đến từ dữ liệu hay từ thuật toán.
- **Quên đơn vị và ngưỡng:** phát biểu xác suất vượt `t` phải gắn với một ngưỡng cụ thể.

## 20. Danh sách kiểm tra

Trước khi kết luận một lần chạy chậm là hiếm, hãy tự hỏi:

- Biến ngẫu nhiên đang đo là thời gian, số phép toán hay độ trễ?
- Kỳ vọng được lấy theo phân bố đầu vào, ngẫu nhiên nội bộ hay cả hai?
- Biết kỳ vọng thôi hay còn biết phương sai và cấu trúc phân phối?
- Biến có không âm để dùng Markov không?
- Ngưỡng `t` cách kỳ vọng bao xa?
- Các biến thành phần có độc lập hoặc bị chặn để dùng Chernoff/Hoeffding không?
- Có nhiều sự kiện cần kết hợp bằng union bound không?
- Cận thu được là xác suất thực tế hay chỉ là cận trên?
- Phát biểu high probability có đúng ngưỡng và đúng tốc độ giảm xác suất không?
- Kết quả đến từ chứng minh hay chỉ là ước lượng benchmark?

Kỳ vọng chỉ mô tả mức chi phí trung bình và không đủ để kiểm soát một lần chạy chậm. Markov chuyển kỳ vọng của biến không âm thành cận đuôi tổng quát; Chebyshev dùng thêm phương sai; Chernoff và Hoeffding khai thác tính độc lập hoặc giới hạn của các biến thành phần; union bound kết hợp nhiều rủi ro. Một phân tích hiệu năng đáng tin cậy cần nêu rõ ngưỡng thời gian, xác suất mục tiêu và mọi giả định đứng sau cận xác suất.
