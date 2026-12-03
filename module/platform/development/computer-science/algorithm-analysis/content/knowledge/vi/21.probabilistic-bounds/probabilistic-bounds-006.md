# Quy ước xác suất cao và hằng số trong cận lỗi

Trong phân tích thuật toán ngẫu nhiên, một kết luận thường không đúng với mọi lần chạy mà đúng với xác suất rất lớn. Ta có thể nói số phép toán là O(n) với xác suất cao, chiều cao cây là O(log n) với xác suất cao hoặc số va chạm thấp hơn một ngưỡng với xác suất cao.

Cụm từ “với xác suất cao” chỉ có ý nghĩa chính xác khi nêu rõ xác suất lỗi giảm nhanh đến mức nào và các hằng số trong cận được chọn ra sao. Cận tiệm cận ẩn hằng số nhân, còn cận xác suất ẩn cả số mũ suy giảm và ngưỡng kích thước từ đó phát biểu bắt đầu đúng. Nếu bỏ qua các hằng số này, ta có thể áp dụng sai phép hợp, so sánh sai hai kết quả hoặc nhầm một bảo đảm trung bình với một bảo đảm xác suất cao.

## 1. “Với xác suất cao” nghĩa là gì?

Một quy ước phổ biến trong phân tích thuật toán là nói một biến cố xảy ra **với xác suất cao** (with high probability, viết tắt w.h.p.) nếu tồn tại một hằng số \(c>0\) sao cho:

\[
P(E_n)\geq 1-\frac{1}{n^c}
\]

với mọi n đủ lớn.

Tương đương, xác suất biến cố thất bại bị chặn bởi:

\[
P(E_n^c)\leq n^{-c}
\]

Ở đây:

- n là tham số kích thước đầu vào.
- c là số mũ suy giảm xác suất lỗi.
- Ngưỡng “n đủ lớn” có thể phụ thuộc vào c và các tham số cố định khác.
- c phải là hằng số dương, không được thay đổi tùy ý theo n trong cùng một phát biểu.

Khi n tăng, \(n^{-c}\) tiến về 0, nên xác suất biến cố E_n tiến về 1. Ví dụ, nếu c = 2 thì xác suất lỗi không vượt quá \(1/n^2\) khi n đủ lớn.

Một số tài liệu dùng các quy ước khác nhau về mức độ mạnh của “xác suất cao”. Vì vậy, khi đọc một định lý, hãy tìm định nghĩa chính xác mà tài liệu đó sử dụng thay vì chỉ dựa vào cụm từ w.h.p.

## 2. Phân biệt xác suất cao với xác suất tiến tới 1

Một phát biểu yếu hơn là:

\[
P(E_n)=1-o(1)
\]

Nó chỉ nói xác suất E_n tiến tới 1 khi n tăng. Tốc độ hội tụ có thể rất chậm.

Ví dụ:

\[
P(E_n)=1-\frac{1}{\log n}
\]

vẫn tiến tới 1, nhưng xác suất lỗi \(1/\log n\) lớn hơn nhiều so với \(1/n^c\) với mọi hằng số c dương khi n đủ lớn.

Ngược lại, nếu:

\[
P(E_n)\geq 1-\frac{1}{n^2}
\]

thì xác suất lỗi giảm theo lũy thừa của n, đây là một bảo đảm w.h.p. theo quy ước phổ biến.

Một số mức thường gặp:

| Cách viết | Ý nghĩa |
|---|---|
| \(P(E_n)\to 1\) | Xác suất tiến tới 1, chưa nêu tốc độ |
| \(P(E_n)\geq 1-n^{-c}\) | Xác suất cao với một hằng số c dương |
| \(P(E_n)\geq 1-n^{-\omega(1)}\) | Xác suất lỗi giảm nhanh hơn mọi lũy thừa cố định của 1/n |
| \(P(E_n)\geq 1-e^{-\Omega(n^\delta)}\) | Xác suất lỗi giảm theo hàm mũ của một lũy thừa dương của n |

Các cách viết này không thể thay thế tùy ý cho nhau. Nếu một ứng dụng cần xác suất lỗi nhỏ theo một tốc độ cụ thể, chỉ ghi \(1-o(1)\) có thể chưa đủ.

## 3. Hằng số trong cận xác suất cao

Có hai loại hằng số thường xuất hiện và cần phân biệt.

**Hằng số nhân C** điều khiển kích thước của đại lượng được chặn. Ví dụ, \(X_n\leq C f(n)\) nói giá trị X_n không vượt quá C lần f(n).

**Số mũ c** điều khiển tốc độ giảm của xác suất lỗi. Ví dụ, \(P(X_n>Cf(n))\leq n^{-c}\) nói sự kiện vượt cận có xác suất nhỏ theo lũy thừa n.

Một phát biểu đầy đủ có thể viết:

\[
\exists C>0,\ \exists c>0,\ \exists n_0:
\quad
\forall n\geq n_0,\quad
P(X_n\leq C f(n))\geq 1-n^{-c}
\]

C, c và n₀ là các hằng số của định lý. Chúng không phụ thuộc vào n, nhưng có thể phụ thuộc vào các tham số cố định đã được nêu, chẳng hạn mức sai lệch \(\delta\), xác suất lỗi mục tiêu hoặc tham số của thuật toán.

Không nên bỏ qua n₀. Một kết quả tiệm cận chỉ bảo đảm phát biểu từ một kích thước đủ lớn; nó không nhất thiết đúng cho mọi n nhỏ. Nếu cần bảo đảm thực tế cho kích thước nhỏ, phải kiểm tra riêng hoặc điều chỉnh hằng số.

## 4. Cận O(f(n)) với xác suất cao

Giả sử X_n là một biến ngẫu nhiên không âm, chẳng hạn số phép so sánh, số lần va chạm hoặc thời gian chạy của thuật toán trên đầu vào kích thước n.

Ta nói:

\[
X_n=O(f(n))\quad\text{w.h.p.}
\]

nếu tồn tại các hằng số C, c dương và ngưỡng n₀ sao cho:

\[
P(X_n\leq C f(n))\geq 1-n^{-c}
\]

với mọi n ≥ n₀.

Ký hiệu O(f(n)) vẫn mô tả tốc độ tăng của đại lượng; cụm w.h.p. bổ sung xác suất mà cận đó đúng.

Tương tự, có thể định nghĩa:

\[
X_n=\Omega(f(n))\quad\text{w.h.p.}
\]

nếu tồn tại cận dưới \(C_1 f(n)\) được thỏa mãn với xác suất ít nhất \(1-n^{-c}\).

Để có:

\[
X_n=\Theta(f(n))\quad\text{w.h.p.}
\]

ta cần cả cận trên và cận dưới cùng đúng trên một sự kiện có xác suất cao. Nếu hai cận có xác suất thất bại lần lượt là \(\delta_1(n)\) và \(\delta_2(n)\), phép hợp cho xác suất ít nhất \(1-\delta_1(n)-\delta_2(n)\) để cả hai cùng đúng.

## 5. Ví dụ: số mặt ngửa trong n lần tung đồng xu

Tung một đồng xu công bằng n lần, độc lập. Gọi X là số lần xuất hiện mặt ngửa. Khi đó:

\[
X\sim Binomial(n,1/2)
\]

và:

\[
\mathbb{E}[X]=\frac n2
\]

Kỳ vọng cho biết số mặt ngửa trung bình là n/2. Ta còn muốn biết X có nằm gần n/2 với xác suất cao hay không.

Bất đẳng thức Hoeffding cho các biến độc lập nằm trong đoạn [0,1] cho biết:

\[
P\left(\left|X-\frac n2\right|\geq t\right)
\leq 2e^{-2t^2/n}
\]

Chọn \(t=\delta n\), với \(\delta>0\) cố định:

\[
P\left(\left|X-\frac n2\right|\geq\delta n\right)
\leq 2e^{-2\delta^2 n}
\]

Do đó:

\[
P\left(
\left(\frac12-\delta\right)n
\leq X\leq
\left(\frac12+\delta\right)n
\right)
\geq 1-2e^{-2\delta^2 n}
\]

Với mọi \(\delta\) cố định trong khoảng phù hợp, xác suất sai giảm theo hàm mũ của n. Đây là bảo đảm mạnh hơn dạng \(1-n^{-c}\) với c cố định.

Ví dụ này minh họa cách chuyển một phát biểu về tập trung quanh kỳ vọng thành cận xác suất cao. Kỳ vọng n/2 tự nó chưa cho biết độ lệch; bất đẳng thức tập trung cung cấp thông tin về xác suất lệch lớn.

## 6. Từ cận hàm mũ sang cận đa thức

Một cận dạng:

\[
P(E_n^c)\leq e^{-a n^\delta}
\]

với a, \(\delta>0\) cố định thường mạnh hơn mọi cận đa thức \(n^{-c}\) với c cố định khi n đủ lớn.

Lý do là:

\[
e^{-a n^\delta}\leq n^{-c}
\]

với mọi c cố định khi n đủ lớn, vì \(n^\delta\) tăng nhanh hơn \(\log n\).

Ngược lại, cận đa thức \(n^{-c}\) không nhất thiết suy ra cận hàm mũ. Vì vậy khi định lý cho một xác suất lỗi dạng hàm mũ, ta có thể suy ra w.h.p. theo quy ước đa thức; chiều ngược lại không đúng nói chung.

Một cách ghi thường gặp là:

\[
P(E_n)\geq 1-e^{-\Omega(n^\delta)}
\]

Ký hiệu \(\Omega\) trong số mũ có nghĩa tồn tại một hằng số dương a sao cho phần giảm trong số mũ ít nhất bằng \(a n^\delta\) khi n đủ lớn.

## 7. Dùng hợp các biến cố: vì sao số mũ c phải đủ lớn?

Trong một chứng minh, ta thường cần nhiều tính chất cùng đúng. Giả sử có m(n) biến cố \(E_1,E_2,\ldots,E_m\), và mỗi biến cố có xác suất thất bại:

\[
P(E_i^c)\leq n^{-c}
\]

Theo bất đẳng thức hợp (union bound):

\[
P\left(\bigcup_{i=1}^{m}E_i^c\right)
\leq \sum_{i=1}^{m}P(E_i^c)
\leq m n^{-c}
\]

Vì vậy xác suất tất cả biến cố cùng đúng ít nhất là:

\[
1-m n^{-c}
\]

Nếu \(m(n)=O(n^a)\), ta thu được:

\[
P(\text{có ít nhất một lỗi})=O(n^{a-c})
\]

Muốn xác suất lỗi tổng vẫn giảm theo một lũy thừa âm của n, cần c > a. Cận w.h.p. của từng biến cố riêng lẻ chưa chắc đủ mạnh để bảo đảm đồng thời cho một số lượng lớn biến cố.

Ví dụ, nếu cần bảo đảm một tính chất cho n phần tử và mỗi phần tử có xác suất lỗi không quá \(1/n^3\), union bound cho xác suất có ít nhất một lỗi không quá \(1/n^2\). Nếu mỗi phần tử chỉ có cận lỗi \(1/n\), tổng cận có thể không còn tiến về 0.

Không cần giả định các biến cố độc lập để dùng union bound. Đây là công cụ đặc biệt hữu ích khi các tính chất phụ thuộc nhau nhưng ta đã có cận lỗi riêng cho từng tính chất.

## 8. Hằng số trong Chernoff và số mũ lỗi

Bất đẳng thức Chernoff thường được dùng để giới hạn độ lệch của tổng các biến Bernoulli độc lập. Nếu X là tổng các biến Bernoulli độc lập và \(\mu=\mathbb{E}[X]\), với \(0<\delta\leq1\), một dạng cận là:

\[
P(X\geq(1+\delta)\mu)
\leq e^{-\delta^2\mu/3}
\]

Cận này cho thấy xác suất vượt quá kỳ vọng một tỷ lệ cố định giảm theo \(\mu\).

Nếu \(\mu=\Theta(n)\), xác suất lỗi có dạng \(e^{-\Omega(n)}\), rất nhỏ khi n lớn.

Nếu \(\mu=\Theta(\log n)\), ta chỉ thu được:

\[
e^{-\Omega(\log n)}=n^{-\Omega(1)}
\]

Đây vẫn là xác suất cao theo nghĩa đa thức, nhưng số mũ c phụ thuộc vào hằng số ẩn trong \(\mu\) và mức sai lệch \(\delta\).

Khi chuyển từ ký hiệu \(\Omega(\log n)\) sang \(n^{-c}\), cần giữ lại hằng số. Nếu \(\mu\geq a\log n\), thì:

\[
e^{-\delta^2\mu/3}
\leq
e^{-(a\delta^2/3)\log n}
=
n^{-a\delta^2/3}
\]

Do đó số mũ xác suất là \(c=a\delta^2/3\). Nếu a hoặc \(\delta\) nhỏ, c cũng nhỏ. Không thể bỏ các hằng số này rồi tự chọn một số mũ lớn hơn.

## 9. Một ví dụ về bảo đảm đồng thời cho nhiều phần tử

Giả sử một cấu trúc dữ liệu có n phần tử. Với từng phần tử i, biến cố E_i là “phần tử i được xử lý trong không quá C log n bước”. Giả sử ta đã chứng minh:

\[
P(E_i^c)\leq n^{-4}
\]

cho mọi i và n đủ lớn.

Ta muốn tất cả n phần tử cùng thỏa giới hạn. Theo union bound:

\[
P\left(\bigcup_{i=1}^{n}E_i^c\right)
\leq n\cdot n^{-4}
=n^{-3}
\]

Vì vậy:

\[
P(\text{mọi phần tử đều thỏa cận})
\geq1-n^{-3}
\]

Kết luận đồng thời là w.h.p. với số mũ 3.

Nếu cận riêng chỉ là \(n^{-1}\), union bound cho tổng cận bằng 1, không chứng minh được xác suất thành công tiến về 1. Điều đó không chứng minh tính chất đồng thời sai; nó chỉ cho biết cận riêng chưa đủ mạnh để kết luận bằng công cụ này.

## 10. Kỳ vọng, xác suất cao và trường hợp xấu nhất

Ba loại bảo đảm trả lời ba câu hỏi khác nhau:

| Loại bảo đảm | Phát biểu điển hình | Ý nghĩa |
|---|---|---|
| Trường hợp xấu nhất | \(X_n\leq C f(n)\) với mọi kết quả | Không có lần chạy hợp lệ nào vượt cận |
| Kỳ vọng | \(\mathbb{E}[X_n]=O(f(n))\) | Chi phí trung bình theo mô hình xác suất có cận |
| Xác suất cao | \(P(X_n\leq C f(n))\geq1-n^{-c}\) | Cận đúng với xác suất tiến tới 1 theo tốc độ đa thức |

Kỳ vọng O(f(n)) không tự động kéo theo cận O(f(n)) w.h.p. Ví dụ, đặt X_n = n log n với xác suất \(1/\log n\), và X_n = 0 trong các trường hợp còn lại. Khi đó:

\[
\mathbb{E}[X_n]=n
\]

nhưng xác suất X_n vượt quá Cn có thể là \(1/\log n\), không bị chặn bởi \(n^{-c}\) với một c cố định khi n đủ lớn.

Ngược lại, cận w.h.p. cũng không tự động suy ra kỳ vọng O(f(n)) nếu giá trị của X_n trong sự kiện hiếm có thể rất lớn. Chẳng hạn, X_n = n^5 với xác suất \(n^{-2}\), và X_n = n trong các trường hợp còn lại. Khi đó X_n = O(n) w.h.p. theo một cận lỗi đa thức, nhưng kỳ vọng có thành phần \(n^3\), lớn hơn O(n).

Muốn suy ra kỳ vọng từ cận xác suất cao, cần kiểm soát thêm phần đuôi của phân phối, chẳng hạn có một cận trên toàn cục hoặc một dãy cận xác suất đủ mạnh.

## 11. Hằng số phụ thuộc tham số nào?

Trong một định lý xác suất cao, hằng số có thể phụ thuộc vào các tham số được giữ cố định. Ví dụ:

\[
P(X_{n,\delta}\leq C_\delta f(n))
\geq1-n^{-c_\delta}
\]

Ở đây C_\delta và c_\delta có thể phụ thuộc vào \(\delta\), nhưng không phụ thuộc vào n.

Nếu \(\delta\) cũng thay đổi theo n, không thể xem C_\delta và c_\delta là hằng số độc lập với n. Khi đó phải thay chúng bằng biểu thức thể hiện sự phụ thuộc để biết cận còn đúng ở mức nào.

Một số lỗi thường gặp:

- Chọn c rất lớn dù chứng minh chỉ cho một c nhỏ.
- Bỏ qua việc C phụ thuộc vào độ chính xác hoặc tham số cấu hình.
- Dùng cận đúng khi n đủ lớn cho một miền n nhỏ mà chưa kiểm tra.
- Giữ nguyên cận xác suất sau khi số lượng biến cố cần hợp tăng theo n.
- Che giấu hệ số trong \(\Omega(\log n)\), rồi suy ra số mũ lỗi quá mạnh.

Khi đọc một kết quả, hãy ghi rõ hằng số nào là tuyệt đối, hằng số nào phụ thuộc tham số và ngưỡng n₀ phụ thuộc những gì.

## 12. Chọn số mũ lỗi theo mục tiêu ứng dụng

Nếu xác suất lỗi tối đa cần đạt là \(\varepsilon\), một cận \(n^{-c}\) chỉ đảm bảo:

\[
n^{-c}\leq\varepsilon
\]

khi:

\[
n\geq\varepsilon^{-1/c}
\]

Do đó, một định lý w.h.p. tiệm cận không nhất thiết cho mức lỗi đủ nhỏ ở kích thước n hiện tại. Cần thay n thực tế vào cận và giữ các hằng số đã chứng minh.

Ví dụ, nếu c = 1 và n = 1000, cận \(1/n^c\) là 0,001. Nếu c = 3, cận là \(10^{-9}\). Hai kết quả đều là w.h.p. theo nghĩa tiệm cận, nhưng khác xa nhau về mức bảo đảm tại n = 1000.

Trong hệ thống thực tế, có thể cần chọn số vòng lặp hoặc tham số thuật toán để đạt một ngưỡng lỗi cụ thể. Việc này đòi hỏi biết cận có hằng số, không chỉ ký hiệu w.h.p.

## 13. Quy trình đọc và chứng minh một cận xác suất cao

Khi gặp phát biểu “với xác suất cao”, hãy kiểm tra lần lượt:

1. **Biến cố nào được bảo đảm?** Viết rõ đại lượng hoặc tính chất cần đúng.
2. **Không gian xác suất là gì?** Xác định ngẫu nhiên đến từ đầu vào, thuật toán hay cả hai.
3. **Đầu vào có được cố định không?** Phân biệt cận cho mọi đầu vào với cận trung bình theo phân phối.
4. **Cận lỗi chính xác là gì?** Ghi dạng \(n^{-c}\), \(e^{-\Omega(n^\delta)}\) hoặc một biểu thức cụ thể.
5. **Số mũ c đến từ đâu?** Theo dõi hằng số trong Chernoff, Hoeffding hoặc phép khuếch đại.
6. **Cận có cần áp dụng đồng thời không?** Nếu có nhiều biến cố, dùng union bound và tính số mũ còn lại.
7. **Hằng số C phụ thuộc vào gì?** Không được xem tham số thay đổi theo n là hằng số cố định.
8. **Ngưỡng n₀ là bao nhiêu hoặc phụ thuộc gì?** Xác định phạm vi kích thước mà phát biểu có hiệu lực.
9. **Kết luận là kỳ vọng, trường hợp xấu nhất hay xác suất cao?** Không thay thế các loại bảo đảm cho nhau.
10. **Cận có đủ mạnh cho ứng dụng không?** Đánh giá xác suất lỗi tại kích thước đầu vào thực tế.

Một cách trình bày rõ ràng là viết đầy đủ các lượng từ và hằng số trước khi rút gọn bằng ký hiệu tiệm cận.

## 14. Những lỗi thường gặp

- **Đồng nhất \(1-o(1)\) với w.h.p.:** xác suất tiến tới 1 không cho biết tốc độ giảm lỗi là đa thức.
- **Bỏ số mũ c:** không thể suy ra mức lỗi cụ thể nếu chưa biết c.
- **Dùng union bound mà quên số biến cố:** hợp n biến cố có thể làm số mũ lỗi giảm đi một đơn vị hoặc nhiều hơn.
- **Giả định độc lập khi dùng union bound:** union bound không cần độc lập; nếu dùng phép nhân xác suất thì phải chứng minh độc lập phù hợp.
- **Nhầm cận kỳ vọng với cận xác suất cao:** kỳ vọng O(f(n)) không tự bảo đảm đuôi đa thức.
- **Bỏ qua hằng số trong Chernoff:** hệ số trước log n quyết định số mũ lỗi sau khi đổi sang n^{-c}.
- **Coi c là hằng số khi tham số phụ thuộc n:** khi tham số thay đổi, số mũ hiệu dụng cũng có thể thay đổi.
- **Áp dụng kết luận tiệm cận cho n nhỏ:** phải kiểm tra ngưỡng n₀ và cận số cụ thể.
- **Cho rằng xác suất cao nghĩa là không thể sai:** vẫn còn xác suất thất bại, dù nó nhỏ theo cận đã chứng minh.

## 15. Ghi nhớ

Một phát biểu w.h.p. thường có nghĩa tồn tại hằng số c dương sao cho xác suất thất bại không vượt quá \(n^{-c}\) khi n đủ lớn. Khi kết hợp nhiều biến cố, phải cộng xác suất thất bại và bảo đảm số mũ đủ lớn so với số lượng biến cố. Hằng số nhân trong cận đại lượng, số mũ trong cận lỗi và ngưỡng kích thước đều ảnh hưởng đến kết luận.

Luôn phân biệt xác suất tiến tới 1 với xác suất cao theo nghĩa đa thức, phân biệt cận kỳ vọng với cận xác suất cao, và giữ lại các hằng số cần thiết khi áp dụng Chernoff hoặc union bound. Một cận chỉ hữu ích khi biết chính xác nó đúng với xác suất nào, từ kích thước nào và dưới những giả định nào.
