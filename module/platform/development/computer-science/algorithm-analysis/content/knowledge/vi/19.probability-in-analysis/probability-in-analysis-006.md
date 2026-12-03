# Độc lập, độc lập từng đôi và phụ thuộc giữa các lựa chọn

Trong phân tích thuật toán ngẫu nhiên, ta thường mô hình hóa các lần tung đồng xu, chọn pivot, lấy mẫu hoặc chọn hàm băm bằng những biến ngẫu nhiên. Muốn tính xác suất một chuỗi sự kiện xảy ra, ta cần biết các lựa chọn có độc lập với nhau hay không. Nếu các lựa chọn độc lập, xác suất đồng thời của chúng có thể được tính bằng tích các xác suất riêng. Nếu chỉ độc lập từng đôi, quy tắc nhân cho hai sự kiện vẫn đúng, nhưng không thể tự động mở rộng cho ba hay nhiều sự kiện. Nếu các lựa chọn phụ thuộc, kết quả của một bước có thể làm thay đổi xác suất hoặc miền lựa chọn ở bước sau.

Ba khái niệm này ảnh hưởng trực tiếp đến cách chứng minh thời gian kỳ vọng, số va chạm, xác suất lỗi và các cận tập trung. Một điểm cần nhớ là tính tuyến tính của kỳ vọng vẫn đúng ngay cả khi các biến phụ thuộc; vì vậy, một số phân tích chỉ cần biết xác suất từng sự kiện. Ngược lại, các bất đẳng thức Chernoff thường cần giả định độc lập mạnh hơn để chứng minh xác suất lệch lớn giảm theo hàm mũ.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học dùng xác suất để phân tích thời gian, số phép toán và độ tin cậy của thuật toán. Bài học này định nghĩa độc lập toàn phần, độc lập từng đôi và phụ thuộc, minh họa bằng biến XOR và các lựa chọn trong thuật toán, rồi chỉ ra mức độc lập nào đủ cho từng kiểu lập luận.

## 1. Độc lập giữa hai sự kiện

Hai sự kiện `A` và `B` độc lập nếu việc biết một sự kiện xảy ra không làm thay đổi xác suất xảy ra của sự kiện kia. Với `P(A)>0`, điều này tương đương:

\[
P(B\mid A)=P(B)
\]

Định nghĩa đối xứng thường dùng là:

\[
\boxed{P(A\cap B)=P(A)P(B)}
\]

Nếu hai sự kiện không thỏa đẳng thức trên, chúng phụ thuộc. Khi `P(A)>0`, ta có thể biểu diễn mức phụ thuộc qua xác suất có điều kiện:

\[
P(B\mid A)=\frac{P(A\cap B)}{P(A)}
\]

Ví dụ, tung một đồng xu công bằng hai lần. Gọi `A` là “lần đầu ra ngửa” và `B` là “lần thứ hai ra ngửa”. Hai lần tung độc lập nên:

\[
P(A\cap B)=\frac12\cdot\frac12=\frac14
\]

Ngược lại, nếu rút hai lá bài liên tiếp từ bộ bài không hoàn lại, kết quả lần rút thứ hai phụ thuộc lá đã rút ở lần đầu vì thành phần bộ bài còn lại đã thay đổi.

## 2. Độc lập toàn phần của nhiều sự kiện

Với ba sự kiện `A`, `B`, `C`, độc lập toàn phần đòi hỏi không chỉ từng cặp độc lập mà cả xác suất giao của cả ba phải bằng tích xác suất riêng:

\[
P(A\cap B)=P(A)P(B)
\]

\[
P(A\cap C)=P(A)P(C),\qquad
P(B\cap C)=P(B)P(C)
\]

và:

\[
P(A\cap B\cap C)=P(A)P(B)P(C)
\]

Tổng quát, một họ sự kiện `A₁,...,Aₙ` độc lập toàn phần nếu với mọi tập chỉ số con không rỗng `I`:

\[
P\left(\bigcap_{i\in I}A_i\right)
 =\prod_{i\in I}P(A_i)
\]

Điều kiện phải đúng với mọi nhóm con, không chỉ các cặp. Vì vậy, độc lập toàn phần là yêu cầu mạnh hơn độc lập từng đôi.

Với các biến ngẫu nhiên `X₁,...,Xₙ`, định nghĩa tương đương dùng phân phối đồng thời: các biến độc lập nếu với mọi tập giá trị hoặc miền đo được tương ứng, xác suất đồng thời phân tích thành tích các xác suất biên. Trong trường hợp biến rời rạc:

\[
P(X_1=x_1,\ldots,X_n=x_n)
 =\prod_{i=1}^{n}P(X_i=x_i)
\]

cho mọi bộ giá trị có thể có.

## 3. Độc lập từng đôi yếu hơn độc lập toàn phần

Một họ sự kiện hoặc biến ngẫu nhiên **độc lập từng đôi** nếu mọi cặp thành phần đều độc lập. Với ba sự kiện, ta kiểm tra ba đẳng thức theo từng cặp. Nhưng điều đó chưa bảo đảm xác suất giao của cả ba bằng tích ba xác suất riêng.

Quan hệ giữa hai khái niệm:

- Độc lập toàn phần luôn kéo theo độc lập từng đôi.
- Độc lập từng đôi không nhất thiết kéo theo độc lập toàn phần.

Sự khác biệt này quan trọng trong phân tích thuật toán. Nếu chỉ cần tính kỳ vọng của tổng các biến chỉ báo, ta thường không cần độc lập. Nếu cần tính xác suất tất cả sự kiện đồng thời xảy ra, hoặc cần một cận đuôi mạnh, mức độc lập được giả định có thể quyết định chứng minh có hợp lệ hay không.

## 4. Ví dụ kinh điển: ba biến độc lập từng đôi nhưng phụ thuộc toàn phần

Lấy hai bit ngẫu nhiên độc lập và công bằng `X` và `Y`, rồi định nghĩa:

\[
Z=X\oplus Y
\]

Trong đó `⊕` là phép XOR: kết quả bằng `1` khi hai bit khác nhau và bằng `0` khi chúng giống nhau.

Bốn kết quả `(X,Y)` có xác suất bằng nhau:

| `X` | `Y` | `Z=X⊕Y` | Xác suất |
|---:|---:|---:|---:|
| 0 | 0 | 0 | `1/4` |
| 0 | 1 | 1 | `1/4` |
| 1 | 0 | 1 | `1/4` |
| 1 | 1 | 0 | `1/4` |

Mỗi biến `X`, `Y`, `Z` đều là bit công bằng, nên xác suất nhận `0` hoặc `1` đều bằng `1/2`.

Xét cặp `(X,Z)`: bốn tổ hợp `(0,0)`, `(0,1)`, `(1,0)`, `(1,1)` đều xuất hiện đúng một lần trong bảng, mỗi tổ hợp có xác suất `1/4`. Vì vậy `X` và `Z` độc lập. Tương tự, `Y` và `Z` độc lập; `X` và `Y` độc lập theo cách chọn ban đầu.

Như vậy, ba biến độc lập từng đôi. Nhưng chúng không độc lập toàn phần vì `Z` được xác định hoàn toàn khi biết `X` và `Y`. Cụ thể:

\[
P(X=0,Y=0,Z=0)=\frac14
\]

Trong khi nếu ba biến độc lập toàn phần thì xác suất này phải là:

\[
P(X=0)P(Y=0)P(Z=0)
 =\frac12\cdot\frac12\cdot\frac12
 =\frac18
\]

Hai giá trị khác nhau, nên bộ ba phụ thuộc toàn phần.

Ví dụ XOR chứng minh rằng kiểm tra tất cả các cặp vẫn chưa đủ để kết luận một nhóm nhiều biến độc lập toàn phần.

## 5. Phụ thuộc giữa các lựa chọn ngẫu nhiên

Các lựa chọn phụ thuộc khi kết quả của một bước làm thay đổi phân phối hoặc tập lựa chọn ở bước sau. Một số tình huống phổ biến:

- **Lấy mẫu không hoàn lại:** phần tử đã chọn bị loại khỏi tập, nên xác suất ở lần sau thay đổi.
- **Lựa chọn thích nghi:** thuật toán quyết định bước tiếp theo dựa trên kết quả các bước trước.
- **Dùng chung nguồn ngẫu nhiên:** nhiều quyết định cùng phụ thuộc vào một biến ngẫu nhiên hoặc một trạng thái ngẫu nhiên chung.
- **Ràng buộc tổng thể:** các kết quả phải thỏa một điều kiện chung, chẳng hạn tổng số lần xuất hiện của mỗi nhãn được cố định.

Ví dụ rút hai lá từ bộ bài có một nửa đỏ và một nửa đen, không hoàn lại. Gọi `A` là sự kiện lá đầu đỏ, `B` là sự kiện lá thứ hai đỏ. Với bộ bài có `N` lá và `N/2` lá đỏ:

\[
P(A)=\frac12,\qquad P(B)=\frac12
\]

nhưng:

\[
P(B\mid A)=\frac{N/2-1}{N-1}<\frac12
\]

Do đó `A` và `B` phụ thuộc. Nếu rút có hoàn lại và xáo lại độc lập giữa hai lần, hai kết quả mới độc lập.

## 6. Lựa chọn độc lập và kết quả đầu ra phụ thuộc

Trong thuật toán, cần phân biệt các bit ngẫu nhiên được sinh ra với kết quả được tính từ những bit đó. Các bit nguồn có thể độc lập, nhưng những đại lượng đầu ra vẫn có thể phụ thuộc vì chúng dùng chung trạng thái hoặc cùng bị ràng buộc.

Ví dụ thuật toán Fisher-Yates tạo một hoán vị ngẫu nhiên bằng cách ở bước `i` chọn chỉ số `j_i` đều trong đoạn chưa xử lý rồi hoán đổi hai vị trí. Nếu mỗi `j_i` được lấy bằng một lần rút ngẫu nhiên mới độc lập, các lựa chọn chỉ số theo từng bước là độc lập theo mô hình lý tưởng. Tuy nhiên, các vị trí cuối cùng của mảng không độc lập: mỗi phần tử xuất hiện đúng một lần, nên biết phần tử ở vị trí này sẽ giới hạn phần tử có thể nằm ở vị trí khác.

Đây là khác biệt giữa:

- **Lựa chọn nguồn:** các số ngẫu nhiên hoặc chỉ số được lấy ở từng bước.
- **Trạng thái thuật toán:** mảng hoặc cấu trúc dữ liệu sau mỗi bước.
- **Kết quả đầu ra:** hoán vị cuối cùng, đường đi, pivot hoặc cấu hình được tạo ra.

Không thể kết luận các thành phần của đầu ra độc lập chỉ vì thuật toán sử dụng các bit ngẫu nhiên độc lập.

## 7. Lựa chọn thích nghi và độc lập có điều kiện

Nhiều thuật toán thực hiện lựa chọn tiếp theo dựa trên trạng thái hiện tại. Khi đó, phân phối của lựa chọn tiếp theo có thể phụ thuộc lịch sử, dù thuật toán vẫn dùng nguồn bit ngẫu nhiên mới.

Một cách mô tả phù hợp là xác suất có điều kiện theo lịch sử `H_t`:

\[
P(R_{t+1}=r\mid H_t)
\]

Nếu thuật toán lấy một mẫu mới đều từ miền hiện tại, phân phối có điều kiện có thể là đều trên miền đó. Nhưng vì miền hiện tại được quyết định bởi các bước trước, biến lựa chọn tuyệt đối `R_{t+1}` có thể phụ thuộc vào lịch sử.

**Độc lập có điều kiện** giữa `A` và `B` khi biết `C` nghĩa là:

\[
P(A\cap B\mid C)
 =P(A\mid C)P(B\mid C)
\]

với điều kiện các xác suất có nghĩa. Độc lập có điều kiện không đồng nghĩa độc lập vô điều kiện; biết hoặc bỏ qua biến điều kiện có thể làm thay đổi quan hệ phụ thuộc.

Trong phân tích thuật toán thích nghi, thường an toàn hơn khi tính xác suất của bước kế tiếp có điều kiện theo toàn bộ lịch sử đã biết, thay vì giả định mọi quyết định phát sinh trong quá trình chạy đều độc lập vô điều kiện.

## 8. Độc lập ảnh hưởng thế nào đến xác suất của một chuỗi sự kiện?

Nếu `A₁,...,Aₖ` độc lập toàn phần, xác suất tất cả cùng xảy ra là:

\[
P(A_1\cap\cdots\cap A_k)=\prod_{i=1}^{k}P(A_i)
\]

Nếu chỉ biết độc lập từng đôi, ta chỉ được dùng quy tắc nhân cho từng cặp. Không được tự viết tích của `k` xác suất cho giao của cả `k` sự kiện.

Nếu các sự kiện phụ thuộc, có thể dùng quy tắc dây chuyền:

\[
P(A_1\cap\cdots\cap A_k)
 =P(A_1)P(A_2\mid A_1)
   P(A_3\mid A_1,A_2)\cdots
   P(A_k\mid A_1,\ldots,A_{k-1})
\]

Quy tắc này luôn đúng khi các xác suất có điều kiện được xác định. Độc lập là trường hợp đặc biệt khi mỗi xác suất có điều kiện bằng xác suất biên tương ứng.

Ví dụ, nếu một thuật toán thử `k` lần với xác suất thất bại mỗi lần là `p` và các lần thử độc lập, xác suất tất cả đều thất bại là `p^k`. Nếu các lần thử phụ thuộc, phải tính xác suất có điều kiện theo lịch sử; không thể chỉ lấy `p` lũy thừa `k`.

## 9. Tính tuyến tính của kỳ vọng không cần độc lập

Đây là một trong những điểm quan trọng nhất khi phân tích xác suất trong thuật toán. Với bất kỳ biến ngẫu nhiên có kỳ vọng hữu hạn `X₁,...,Xₙ`:

\[
\boxed{\mathbb{E}\left[\sum_{i=1}^{n}X_i\right]
 =\sum_{i=1}^{n}\mathbb{E}[X_i]}
\]

Đẳng thức đúng dù các biến độc lập, độc lập từng đôi hay phụ thuộc hoàn toàn.

Ví dụ, gọi `X_{ij}` là biến chỉ báo bằng `1` nếu cặp khóa `(i,j)` bị băm vào cùng một ô, bằng `0` nếu không. Tổng số va chạm theo cặp là:

\[
C=\sum_{i<j}X_{ij}
\]

Khi đó:

\[
\mathbb{E}[C]=\sum_{i<j}\mathbb{E}[X_{ij}]
             =\sum_{i<j}P(X_{ij}=1)
\]

Để tính kỳ vọng số va chạm, ta chỉ cần xác suất va chạm của từng cặp khóa. Không cần giả định mọi biến chỉ báo va chạm độc lập với nhau.

Đây là lý do phân tích bằng biến chỉ báo rất hữu ích: nó cho phép cộng kỳ vọng của các sự kiện thành phần mà không cần mô hình hóa đầy đủ quan hệ phụ thuộc giữa chúng.

## 10. Phương sai cần mức độc lập mạnh hơn

Khác với kỳ vọng, phương sai của tổng có thêm các hạng hiệp phương sai:

\[
\operatorname{Var}\left(\sum_{i=1}^{n}X_i\right)
 =\sum_{i=1}^{n}\operatorname{Var}(X_i)
  +2\sum_{i<j}\operatorname{Cov}(X_i,X_j)
\]

Trong đó:

\[
\operatorname{Cov}(X_i,X_j)
 =\mathbb{E}[X_iX_j]
  -\mathbb{E}[X_i]\mathbb{E}[X_j]
\]

Nếu `X_i` và `X_j` độc lập, hiệp phương sai bằng `0`. Độc lập từng đôi vì thế đủ để mọi hạng hiệp phương sai giữa các cặp biến khác nhau bằng `0`, và ta có:

\[
\operatorname{Var}\left(\sum_iX_i\right)
 =\sum_i\operatorname{Var}(X_i)
\]

Với các biến có phương sai hữu hạn, độc lập toàn phần cũng kéo theo kết quả này. Nhưng độc lập từng đôi không cho phép ta tự động dùng mọi định lý cần độc lập toàn phần.

Đối với ba bit XOR ở trên, mỗi bit có kỳ vọng `1/2` và phương sai `1/4`. Chúng độc lập từng đôi nên phương sai tổng là `3/4`, dù cả ba không độc lập toàn phần. Ví dụ này cho thấy một số phép tính phương sai chỉ cần độc lập từng đôi.

## 11. Cận tập trung thường cần độc lập toàn phần hoặc giả định bổ sung

Các bất đẳng thức tập trung như Chernoff hoặc Hoeffding thường cho thấy tổng nhiều biến ngẫu nhiên độc lập ít có khả năng lệch xa kỳ vọng. Một dạng Chernoff quen thuộc cho tổng `S` của các biến Bernoulli độc lập với kỳ vọng `μ` là:

\[
P(S\geq(1+\delta)\mu)
 \leq\left(\frac{e^\delta}
 {(1+\delta)^{1+\delta}}\right)^\mu
\qquad(\delta>0)
\]

Vế phải giảm nhanh theo `μ` với một mức lệch cố định. Tuy nhiên, dạng chuẩn này dựa trên giả định độc lập thích hợp của các biến.

Nếu chỉ có độc lập từng đôi, phương sai tổng vẫn có thể cộng được, nên bất đẳng thức Chebyshev có thể cho một cận xác suất dựa trên phương sai:

\[
P(|S-\mathbb{E}S|\geq t)
 \leq\frac{\operatorname{Var}(S)}{t^2}
\]

Nhưng cận này thường chỉ giảm theo lũy thừa của `t`, không mạnh như cận hàm mũ từ Chernoff. Không thể thay giả định độc lập toàn phần trong một chứng minh Chernoff bằng độc lập từng đôi mà không có định lý bổ sung.

Độc lập từng đôi đôi khi vẫn đủ cho một cận tập trung yếu hơn hoặc cho các họ biến đặc biệt. Khi đó phải nêu rõ định lý đang dùng và điều kiện của nó.

## 12. Ứng dụng trong băm ngẫu nhiên

Trong hashing, ta ánh xạ khóa vào một trong `M` ô. Một họ hàm băm phổ quát thường bảo đảm với hai khóa phân biệt `x` và `y`:

\[
P(h(x)=h(y))\leq\frac{1}{M}
\]

Xác suất được lấy theo việc chọn ngẫu nhiên hàm `h` từ họ đã định nghĩa. Bảo đảm này là một điều kiện về từng cặp khóa; nó không nhất thiết nói rằng toàn bộ giá trị băm của mọi khóa là độc lập toàn phần.

Nếu có `n` khóa, đặt biến chỉ báo `X_{ij}` cho sự kiện cặp `(i,j)` va chạm. Kỳ vọng số cặp va chạm thỏa:

\[
\mathbb{E}[C]
 =\sum_{i<j}P(h(x_i)=h(x_j))
 \leq\binom{n}{2}\frac{1}{M}
\]

Kết quả này dùng tính tuyến tính của kỳ vọng và bảo đảm xác suất cho từng cặp. Nó không cần mọi sự kiện va chạm độc lập.

Nếu muốn chứng minh xác suất tải của một bucket vượt xa kỳ vọng là rất nhỏ, hoặc số va chạm tập trung quanh kỳ vọng với cận hàm mũ, ta cần xem họ hàm băm có mức độc lập nào và dùng một định lý tập trung phù hợp. Bảo đảm phổ quát từng đôi không tự động cung cấp mọi kết quả tập trung như khi các giá trị băm độc lập toàn phần.

## 13. Ứng dụng trong thuật toán ngẫu nhiên và khuếch đại xác suất

Một thuật toán Monte Carlo có thể có xác suất trả lời sai không quá `ε` cho một đầu vào cố định. Nếu chạy lại thuật toán `k` lần với các nguồn ngẫu nhiên độc lập và kết hợp kết quả theo một quy tắc phù hợp, xác suất tất cả các lần đều mắc cùng lỗi có thể giảm theo lũy thừa.

Ví dụ, nếu mỗi lần chạy có xác suất thất bại không quá `1/3`, và các lần chạy độc lập trên cùng đầu vào, xác suất cả `k` lần đều thất bại không vượt:

\[
\left(\frac13\right)^k
\]

Đây là cơ sở của kỹ thuật lặp để khuếch đại độ tin cậy. Điều kiện độc lập giữa các lần chạy rất quan trọng. Nếu tất cả lần chạy dùng cùng seed, cùng mẫu ngẫu nhiên hoặc trạng thái ngẫu nhiên bị tái sử dụng theo cách tạo phụ thuộc, không thể tự động nhân các xác suất thất bại.

Nếu thuật toán có hai phía sai và dùng đa số phiếu, cần thêm phân tích xác suất cho quy tắc đa số; một bảo đảm xác suất lỗi từng lần chưa đủ nếu không nêu cách kết hợp và quan hệ giữa các lần chạy.

## 14. Kiểm tra giả định độc lập trong một chứng minh

Khi đọc hoặc viết một chứng minh xác suất, hãy kiểm tra lần lượt:

1. **Đối tượng ngẫu nhiên là gì?** Bit ngẫu nhiên, sự kiện, biến chỉ báo, pivot, giá trị băm hay kết quả cuối?
2. **Độc lập ở mức nào?** Hai biến, từng đôi trong cả họ hay độc lập toàn phần?
3. **Có lấy mẫu không hoàn lại không?** Nếu có, các kết quả thường phụ thuộc.
4. **Lựa chọn có thích nghi không?** Miền chọn hoặc xác suất bước sau có phụ thuộc lịch sử không?
5. **Có biến trạng thái chung không?** Nhiều sự kiện có thể cùng phụ thuộc vào một trạng thái hoặc một nguồn ngẫu nhiên.
6. **Định lý đang dùng cần gì?** Tính tuyến tính kỳ vọng không cần độc lập; cộng phương sai cần hiệp phương sai bằng `0`; Chernoff chuẩn cần giả định độc lập mạnh hơn.
7. **Xác suất được lấy theo nguồn nào?** Đầu vào ngẫu nhiên, ngẫu nhiên nội tại của thuật toán hay cả hai?

Nếu không chứng minh được độc lập toàn phần, có thể tìm một cách phân tích chỉ cần độc lập từng đôi, chẳng hạn tính phương sai, hoặc dùng quy tắc xác suất có điều kiện để xử lý sự phụ thuộc.

## 15. Những lỗi thường gặp

- **Suy ra độc lập toàn phần từ độc lập từng đôi:** ví dụ XOR cho thấy kết luận này sai.
- **Nhân xác suất của nhiều sự kiện chỉ vì từng cặp độc lập:** quy tắc nhân cho toàn bộ nhóm cần độc lập toàn phần.
- **Cho rằng phụ thuộc làm mất tính tuyến tính của kỳ vọng:** kỳ vọng của tổng luôn bằng tổng kỳ vọng khi các kỳ vọng tồn tại.
- **Cộng phương sai mà bỏ qua hiệp phương sai:** chỉ được làm vậy khi các hạng hiệp phương sai bằng `0`, chẳng hạn với các biến độc lập từng đôi.
- **Áp dụng Chernoff chỉ với độc lập từng đôi:** dạng chuẩn thường cần độc lập toàn phần hoặc giả định khác được nêu rõ.
- **Nhầm bit ngẫu nhiên độc lập với kết quả thuật toán độc lập:** các kết quả có thể chia sẻ trạng thái hoặc bị ràng buộc.
- **Coi lấy mẫu không hoàn lại là độc lập:** tập lựa chọn thay đổi sau mỗi lần lấy.
- **Bỏ qua lịch sử trong thuật toán thích nghi:** dùng xác suất có điều kiện khi phân phối bước sau phụ thuộc các bước trước.
- **Khuếch đại xác suất bằng cách chạy lại nhưng tái sử dụng nguồn ngẫu nhiên phụ thuộc:** phép nhân xác suất lỗi cần độc lập giữa các lần chạy.

Khi phân tích một thuật toán ngẫu nhiên, hãy xác định chính xác các lựa chọn nào độc lập và mức độc lập được bảo đảm. Độc lập toàn phần cho phép nhân xác suất của mọi nhóm sự kiện; độc lập từng đôi đủ để loại bỏ các hiệp phương sai giữa từng cặp nhưng không bảo đảm mọi xác suất đồng thời hay cận Chernoff; phụ thuộc cần được xử lý bằng xác suất có điều kiện hoặc một lập luận phù hợp. Tính tuyến tính của kỳ vọng vẫn có hiệu lực trong cả ba trường hợp và thường là công cụ đầu tiên nên thử khi đếm tổng số sự kiện.
