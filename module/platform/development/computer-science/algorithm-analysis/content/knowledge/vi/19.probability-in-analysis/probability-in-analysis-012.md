# Vai trò của đối thủ và thứ tự chọn đầu vào, chọn ngẫu nhiên

Chi phí của một thuật toán không chỉ phụ thuộc kích thước đầu vào mà còn phụ thuộc cấu trúc và thứ tự dữ liệu. Với thuật toán xác định, ta thường tìm đầu vào làm thuật toán tốn nhiều công việc nhất. Trong phân tích thuật toán ngẫu nhiên, ta còn phải hỏi ai chọn đầu vào, người đó biết gì về các lựa chọn ngẫu nhiên của thuật toán và thứ tự dữ liệu được hình thành như thế nào.

Mô hình đối thủ (*adversary model*) làm rõ những giả định này. Đối thủ có thể chọn một đầu vào cố định trước khi thuật toán tung đồng xu, hoặc có thể quan sát một phần hành vi rồi thích nghi. Một giả định khác là tập dữ liệu được cố định nhưng thứ tự xuất hiện là một hoán vị ngẫu nhiên. Những mô hình này dẫn đến các bảo đảm khác nhau, vì vậy không thể dùng cụm từ “đầu vào ngẫu nhiên” hoặc “thuật toán ngẫu nhiên” mà không nói rõ nguồn ngẫu nhiên.

Bài học này phân biệt đầu vào xấu nhất, thứ tự đầu vào ngẫu nhiên, randomization nội bộ và các kiểu đối thủ; dùng Insertion Sort, Quicksort và thuật toán trực tuyến để minh họa; đồng thời giới thiệu nguyên lý Yao như một công cụ xây dựng cận dưới cho thuật toán ngẫu nhiên.

## 1. Vì sao cần mô hình đối thủ?

Giả sử một thuật toán nhận một dãy `A` gồm `n` phần tử. Có nhiều cách tạo dãy với cùng tập giá trị:

- Dãy đã tăng dần.
- Dãy giảm dần.
- Dãy có thứ tự gần ngẫu nhiên.
- Dãy được sắp theo một quy luật mà thuật toán xử lý kém.

Các dãy có thể chứa cùng phần tử nhưng khiến thuật toán thực hiện số phép so sánh, dịch chuyển hoặc đổi chỗ khác nhau. Nếu chỉ nói “đầu vào có `n` phần tử”, ta chưa xác định đủ mô hình chi phí.

Mô hình đối thủ trả lời ba câu hỏi:

1. **Đối thủ chọn gì?** Một đầu vào, một hoán vị, một chuỗi yêu cầu trực tuyến hay cả lịch sử tương tác?
2. **Đối thủ biết gì?** Có biết thuật toán, mã nguồn, trạng thái hiện tại hoặc các bit ngẫu nhiên đã được sinh ra không?
3. **Đối thủ chọn khi nào?** Trước khi thuật toán chạy, sau khi thấy các lựa chọn ngẫu nhiên trước đó, hay sau khi thấy cả lựa chọn hiện tại?

Khi các giả định này rõ ràng, ta mới có thể diễn giải đúng các kết luận worst-case, expected-case và high-probability.

## 2. Đầu vào xấu nhất của thuật toán xác định

Với thuật toán xác định `A`, chi phí trên đầu vào `x` là một hàm `T_A(x)`. Nếu `|x|=n`, thời gian worst-case là:

\[
T_A^{worst}(n)=\max_{x\in I_n}T_A(x),
\]

trong đó `I_n` là tập các đầu vào hợp lệ có kích thước `n`.

Ta có thể hình dung đối thủ chọn đầu vào hợp lệ làm chi phí lớn nhất. Đối thủ không cần thực sự tồn tại trong chương trình; đây là cách diễn đạt toán học cho phép tối ưu trên mọi đầu vào.

Ví dụ, tìm kiếm tuyến tính trong mảng chưa sắp xếp có thể phải kiểm tra toàn bộ `n` phần tử nếu khóa không tồn tại hoặc nằm ở cuối. Vì vậy:

\[
T_{linear-search}^{worst}(n)=\Theta(n).
\]

Nếu khóa nằm ở vị trí đầu tiên, chi phí là `Θ(1)`. Thứ tự phần tử và vị trí khóa quyết định chi phí của một lần chạy.

## 3. Thứ tự đầu vào có thể thay đổi chi phí

Một thuật toán có thể xử lý cùng tập phần tử với chi phí rất khác nhau tùy thứ tự ban đầu.

### 3.1. Insertion Sort

Insertion Sort duy trì tiền tố đã sắp xếp và chèn phần tử kế tiếp vào đúng vị trí. Số lần dịch chuyển phần tử liên hệ trực tiếp với số nghịch thế của dãy.

- Nếu đầu vào đã tăng dần, mỗi phần tử chỉ cần một số phép kiểm tra hằng số; thời gian là `Θ(n)`.
- Nếu đầu vào giảm dần và các khóa phân biệt, phần tử thứ `i` phải đi qua `i-1` phần tử trước đó; tổng số dịch chuyển là:

\[
\sum_{i=1}^{n-1}i=\frac{n(n-1)}2=\Theta(n^2).
\]

- Nếu đầu vào là hoán vị ngẫu nhiên đều của `n` khóa phân biệt, số nghịch thế kỳ vọng là `n(n-1)/4`, nên thời gian kỳ vọng là `Θ(n²)`.

Ví dụ với tập `{1,2,3,4,5}`:

| Thứ tự đầu vào | Đặc điểm | Chi phí Insertion Sort |
|---|---|---|
| `[1,2,3,4,5]` | Đã tăng dần | `Θ(n)` |
| `[5,4,3,2,1]` | Đảo ngược | `Θ(n²)` |
| Một hoán vị đều ngẫu nhiên | Thứ tự không ưu tiên | `Θ(n²)` kỳ vọng |

“Thứ tự ngẫu nhiên” không đồng nghĩa với “chi phí tuyến tính”. Phân phối ngẫu nhiên có thể vẫn tạo ra số thao tác kỳ vọng bậc hai.

### 3.2. Quicksort với pivot xác định

Giả sử Quicksort luôn chọn phần tử đầu tiên làm pivot. Nếu đầu vào đã tăng dần và các khóa phân biệt, pivot luôn là phần tử nhỏ nhất của đoạn đang xét. Một nhánh có `n-1` phần tử, nhánh còn lại rỗng. Truy hồi:

\[
T(n)=T(n-1)+\Theta(n),
\]

nên:

\[
T(n)=\Theta(n^2).
\]

Đối thủ biết quy tắc chọn pivot có thể sắp xếp đầu vào theo thứ tự làm phân hoạch lệch liên tục. Thứ tự đã tăng dần là một ví dụ trực tiếp cho chiến lược pivot đầu tiên; với quy tắc chọn pivot xác định khác, đối thủ có thể cần xây dựng một hoán vị bất lợi khác.

### 3.3. Thuật toán ít nhạy với thứ tự

Merge Sort chuẩn chia mảng theo vị trí, sau đó trộn hai nửa đã sắp xếp. Với cách cài đặt chuẩn, thời gian worst-case vẫn là `Θ(n log n)` bất kể đầu vào tăng, giảm hay ngẫu nhiên. Thứ tự có thể ảnh hưởng số phép so sánh trong từng lần trộn hoặc các biến thể thích nghi, nhưng không làm thay đổi bậc worst-case của Merge Sort chuẩn.

Đây là lý do mô hình đối thủ hữu ích: ta phải phân tích đúng thuật toán cụ thể, không suy rộng rằng mọi thuật toán sắp xếp đều nhạy với thứ tự đầu vào như nhau.

## 4. Ba nguồn ngẫu nhiên cần phân biệt

Khi nói đến một thuật toán ngẫu nhiên, có thể có hai nguồn ngẫu nhiên độc lập hoặc đồng thời:

- **Ngẫu nhiên của đầu vào:** dữ liệu hoặc thứ tự phần tử được lấy theo một phân phối.
- **Ngẫu nhiên nội bộ của thuật toán:** thuật toán tự sinh bit ngẫu nhiên để chọn pivot, lấy mẫu hoặc quyết định nhánh.

Ta nên viết rõ đại lượng chi phí phụ thuộc vào yếu tố nào.

### 4.1. Thuật toán xác định trên đầu vào ngẫu nhiên

Thuật toán không dùng bit ngẫu nhiên. Ta giả định đầu vào `X` được lấy từ phân phối `D`:

\[
\mathbb{E}_{X\sim D}[T_A(X)].
\]

Kết luận chỉ áp dụng theo phân phối `D` đã chọn. Nếu đối thủ được phép chọn đầu vào tùy ý, bảo đảm kỳ vọng theo `D` không thay thế được worst-case.

### 4.2. Thuật toán ngẫu nhiên trên đầu vào cố định

Đầu vào `x` được cố định trước. Thuật toán dùng các bit ngẫu nhiên `R`:

\[
\mathbb{E}_{R}[T_A(x,R)].
\]

Ta có thể yêu cầu cận này đúng với mọi đầu vào cố định `x`. Đây là kiểu bảo đảm thường dùng cho Randomized Quicksort: với mọi hoán vị đầu vào cố định có `n` khóa phân biệt, số phép so sánh kỳ vọng theo lựa chọn pivot là `O(n log n)`.

### 4.3. Cả đầu vào và thuật toán đều ngẫu nhiên

Nếu `X` được lấy từ phân phối `D` và thuật toán còn dùng bit ngẫu nhiên `R`, thời gian kỳ vọng là:

\[
\mathbb{E}_{X\sim D,R}[T_A(X,R)].
\]

Ta cần xác định quan hệ giữa `X` và `R`. Trong mô hình thông thường, đầu vào được chọn trước và độc lập với bit ngẫu nhiên của thuật toán. Nếu đối thủ được phép quan sát bit ngẫu nhiên rồi mới chọn đầu vào, mô hình thay đổi và kết luận có thể không còn đúng.

## 5. Đối thủ oblivious và đối thủ adaptive

Trong phân tích thuật toán ngẫu nhiên, hai mô hình đối thủ quan trọng là đối thủ không thích nghi (*oblivious*) và đối thủ thích nghi (*adaptive*).

### 5.1. Đối thủ oblivious

Đối thủ oblivious chọn toàn bộ đầu vào hoặc chuỗi yêu cầu trước khi biết các lựa chọn ngẫu nhiên của thuật toán. Đối thủ có thể biết mã nguồn và chiến lược tổng quát, nhưng không được điều chỉnh đầu vào theo các bit ngẫu nhiên cụ thể của lần chạy.

Đối với Randomized Quicksort, một hoán vị đầu vào cố định có thể được chọn bởi đối thủ. Sau đó, thuật toán chọn pivot ngẫu nhiên. Với mọi hoán vị cố định, kỳ vọng số phép so sánh vẫn là `O(n log n)`.

### 5.2. Đối thủ adaptive

Đối thủ adaptive có thể quan sát một phần lịch sử thực thi, chẳng hạn các quyết định ngẫu nhiên trước đó hoặc trạng thái của thuật toán, rồi chọn yêu cầu tiếp theo dựa trên thông tin đã thấy.

Mô hình này thường gặp trong thuật toán trực tuyến (*online algorithms*), nơi thuật toán phải xử lý yêu cầu khi chúng đến và không biết toàn bộ tương lai. Đối thủ có thể chọn yêu cầu tiếp theo dựa trên trạng thái mà thuật toán đã bộc lộ.

Phải nêu rõ đối thủ adaptive được quan sát những gì:

- Chỉ thấy các hành động trước đó của thuật toán.
- Thấy trạng thái hiện tại nhưng không thấy bit ngẫu nhiên chưa được sinh.
- Thấy cả lựa chọn ngẫu nhiên hiện tại trước khi quyết định yêu cầu tiếp theo.

Các mức thông tin này không tương đương. Một bảo đảm chống đối thủ adaptive yếu không tự động chống được đối thủ mạnh hơn.

### 5.3. Đối thủ nhìn thấy toàn bộ ngẫu nhiên

Nếu đối thủ biết trước toàn bộ bit ngẫu nhiên mà thuật toán sẽ dùng, họ có thể chọn đầu vào bất lợi riêng cho chuỗi bit đó. Đây là mô hình rất mạnh và thường làm mất lợi ích của randomization.

Trong thiết kế bảo đảm cho thuật toán ngẫu nhiên, ta thường không cho đối thủ biết các bit ngẫu nhiên tương lai. Tuy nhiên, phải mô tả chính xác giới hạn thông tin thay vì chỉ ghi “đối thủ adaptive”.

## 6. Randomized Quicksort trước đối thủ oblivious

Randomized Quicksort chọn pivot ngẫu nhiên đều trong đoạn đang sắp xếp. Với `n` khóa phân biệt, gọi `z_i` và `z_j` là hai khóa có hạng `i<j`. Hai khóa được so sánh khi phần tử đầu tiên được chọn làm pivot trong đoạn hạng `[i,j]` là một trong hai đầu mút.

Do đó:

\[
P(z_i\text{ được so sánh với }z_j)
=\frac{2}{j-i+1}.
\]

Đặt `X_ij` là biến chỉ báo hai khóa được so sánh. Tổng số phép so sánh:

\[
C=\sum_{i<j}X_{ij}.
\]

Theo tính tuyến tính của kỳ vọng:

\[
\begin{aligned}
\mathbb{E}[C]
&=\sum_{i<j}\mathbb{E}[X_{ij}]\\
&=2\sum_{i<j}\frac{1}{j-i+1}\\
&=2((n+1)H_n-2n)\\
&=\Theta(n\log n).
\end{aligned}
\]

Kết luận này đúng với mọi đầu vào cố định có `n` khóa phân biệt. Đối thủ oblivious có thể chọn dãy tăng, dãy giảm hoặc một hoán vị bất kỳ trước khi pivot được sinh; kỳ vọng theo pivot vẫn có cùng bậc.

Tuy nhiên, với một chuỗi lựa chọn pivot bất lợi, Quicksort vẫn có thể phân hoạch lệch và tốn `Θ(n²)`. Bảo đảm expected-time không phải bảo đảm worst-case cho mọi hạt giống ngẫu nhiên (*random seed*).

## 7. Vì sao randomization chống được một số đầu vào đối kháng?

Với Quicksort chọn phần tử đầu tiên làm pivot, đối thủ biết quy tắc có thể chọn thứ tự đầu vào khiến pivot luôn là phần tử cực trị. Cách chọn pivot là xác định, nên đối thủ có thể dự đoán chính xác phân hoạch.

Nếu pivot được chọn ngẫu nhiên sau khi đầu vào đã cố định, đối thủ không thể biết trước lựa chọn cụ thể để đặt dữ liệu phù hợp với nó. Với mỗi cặp khóa, xác suất bị so sánh có thể được tính độc lập với thứ tự ban đầu. Đây là lý do Randomized Quicksort có expected `O(n log n)` trên mọi đầu vào cố định.

Randomization không loại bỏ mọi đầu vào xấu trong mọi mô hình. Nó thay đổi thứ mà đối thủ có thể dự đoán và thường chuyển một bảo đảm worst-case xác định thành bảo đảm kỳ vọng theo bit ngẫu nhiên.

## 8. Thứ tự ngẫu nhiên của một tập dữ liệu

Một mô hình phổ biến là đối thủ chọn tập hoặc đa tập phần tử, sau đó thứ tự xuất hiện là một hoán vị ngẫu nhiên đều. Mô hình này được gọi là *random-order model*.

Ví dụ, đối thủ chọn tập khóa `{1,2,...,n}`. Sau đó thuật toán nhận một hoán vị được chọn đều trong `n!` hoán vị.

Mô hình này khác với giả định mỗi giá trị được lấy độc lập từ một phân phối liên tục:

- Random-order giữ nguyên tập phần tử; chỉ thứ tự thay đổi.
- I.i.d. input có thể thay đổi cả giá trị, số lần lặp và tập phần tử xuất hiện.
- Randomized algorithm giữ đầu vào cố định nhưng thuật toán tự tạo ngẫu nhiên.

Với Insertion Sort trên random-order của `n` khóa phân biệt, số nghịch thế kỳ vọng là:

\[
\mathbb{E}[I]=\binom n2\frac12
=\frac{n(n-1)}4.
\]

Vì mỗi nghịch thế tạo ra một lần dịch phần tử, thời gian kỳ vọng vẫn là `Θ(n²)`. Một hoán vị ngẫu nhiên không đảm bảo mọi thuật toán có thời gian tuyến tính.

## 9. Đối thủ trong thuật toán trực tuyến

Thuật toán trực tuyến nhận yêu cầu theo thời gian và phải quyết định trước khi biết các yêu cầu tương lai. Đối thủ có thể khai thác việc thuật toán thiếu thông tin đó.

Ví dụ, một bộ nhớ đệm (*cache*) có dung lượng `k` phải giữ một số trang để phục vụ các yêu cầu đọc. Khi một trang không có trong cache, xảy ra cache miss và thuật toán phải nạp trang, có thể loại bỏ một trang khác.

Một đối thủ có thể tạo chuỗi yêu cầu luân phiên giữa `k+1` trang. Vì cache chỉ chứa được `k` trang, một số yêu cầu sẽ luôn thiếu. Nếu đối thủ adaptive, họ có thể chọn trang tiếp theo dựa trên trang mà thuật toán vừa loại bỏ hoặc trạng thái cache đã quan sát.

Khi so sánh thuật toán trực tuyến, thường dùng tỷ số cạnh tranh (*competitive ratio*):

\[
CR=\sup_{\sigma}\frac{Cost_A(\sigma)}{Cost_{OPT}(\sigma)},
\]

trong đó `A` là thuật toán trực tuyến, `OPT` là thuật toán tối ưu biết trước toàn bộ chuỗi, và `σ` là chuỗi yêu cầu hợp lệ. Với thuật toán ngẫu nhiên, phải chỉ rõ đối thủ oblivious hay adaptive và kỳ vọng lấy theo lựa chọn ngẫu nhiên nào.

Một cận competitive ratio trong mô hình oblivious không tự động áp dụng cho mô hình adaptive. Đối thủ mạnh hơn có thể tạo chuỗi phản ứng theo hành động của thuật toán, nên bài toán so sánh phải dùng đúng mô hình đã chứng minh.

## 10. Một bảng phân biệt các mô hình

| Mô hình | Ai chọn dữ liệu? | Thời điểm chọn | Đại lượng thường phân tích |
|---|---|---|---|
| Worst-case xác định | Đối thủ chọn đầu vào hợp lệ bất lợi | Trước khi chạy | `max_x T_A(x)` |
| Đầu vào ngẫu nhiên | Phân phối `D` sinh đầu vào | Trước khi chạy | `E_{X~D}[T_A(X)]` |
| Randomized algorithm, đầu vào cố định | Đầu vào cố định; thuật toán chọn ngẫu nhiên | Đầu vào trước, bit ngẫu nhiên trong lúc chạy | `E_R[T_A(x,R)]` |
| Random-order | Đối thủ chọn tập; thứ tự là hoán vị đều | Tập trước, thứ tự sau | Kỳ vọng theo hoán vị |
| Oblivious adversary | Đối thủ chọn toàn bộ chuỗi/đầu vào | Trước khi thấy random choices | Worst-case trên đầu vào, kỳ vọng theo random choices |
| Adaptive adversary | Đối thủ phản ứng với lịch sử quan sát được | Trong quá trình chạy | Cận theo chiến lược phản ứng và random choices |

Các mô hình có thể kết hợp. Ví dụ, thuật toán ngẫu nhiên có thể được phân tích trước đối thủ oblivious, hoặc một thuật toán trực tuyến ngẫu nhiên có thể được phân tích trước đối thủ adaptive bị giới hạn thông tin.

## 11. Nguyên lý Yao: dùng phân phối đầu vào để chứng minh cận dưới

Nguyên lý Yao (*Yao's minimax principle*) liên hệ thuật toán ngẫu nhiên với thuật toán xác định trên một phân phối đầu vào. Ý tưởng là: để chứng minh mọi thuật toán ngẫu nhiên đều có chi phí worst-case kỳ vọng ít nhất `L`, ta có thể tìm một phân phối `D` trên đầu vào sao cho mọi thuật toán xác định đều có chi phí kỳ vọng ít nhất `L` dưới `D`.

Một dạng phát biểu thường dùng cho bài toán tối thiểu hóa chi phí là:

\[
\min_{R\text{ randomized}}\max_{x\in I}
\mathbb{E}[Cost(R,x)]
\ge
\max_{D\text{ over }I}\min_{A\text{ deterministic}}
\mathbb{E}_{x\sim D}[Cost(A,x)].
\]

Trong đó `I` là tập đầu vào hợp lệ. Với một phân phối `D` cụ thể, nếu mọi thuật toán xác định có expected cost ít nhất `L`, thì worst-case expected cost của mọi thuật toán ngẫu nhiên cũng ít nhất `L`.

### 11.1. Cách dùng trong chứng minh

1. Chọn một phân phối trên tập đầu vào hợp lệ.
2. Xét một thuật toán xác định bất kỳ.
3. Tính hoặc chặn dưới chi phí kỳ vọng của thuật toán đó dưới phân phối đã chọn.
4. Chứng minh cận dưới đúng với mọi thuật toán xác định.
5. Áp dụng Yao để suy ra cận dưới cho thuật toán ngẫu nhiên trong mô hình worst-case expected cost.

Điểm quan trọng là phân phối được chọn bởi người chứng minh để tạo cận dưới; nó không phải giả định rằng đầu vào thực tế luôn được sinh từ phân phối đó. Worst-case của thuật toán ngẫu nhiên vẫn là cực đại trên các đầu vào cố định, sau đó lấy kỳ vọng theo random bits.

### 11.2. Vì sao Yao hữu ích?

Phân tích trực tiếp một thuật toán ngẫu nhiên có thể khó vì phải theo dõi nhiều nhánh random choices. Yao cho phép chuyển bài toán thành phân tích thuật toán xác định trên một phân phối được thiết kế có chủ đích. Nếu mọi thuật toán xác định đều gặp chi phí kỳ vọng lớn dưới phân phối đó, randomization không thể hạ worst-case expected cost xuống dưới cận này.

Yao là công cụ chứng minh cận dưới; nó không tự đưa ra một thuật toán tốt và cũng không nói rằng một phân phối bất kỳ sẽ cho cận chặt. Việc chọn phân phối phù hợp là phần khó của chứng minh.

## 12. Best-case, worst-case, expected-case và high-probability

Khi có ngẫu nhiên, một cận expected-time chưa mô tả toàn bộ phân phối thời gian chạy.

- **Best-case:** Chi phí nhỏ nhất trên các đầu vào hoặc lựa chọn ngẫu nhiên được xét.
- **Worst-case:** Chi phí lớn nhất trên các đầu vào; với thuật toán ngẫu nhiên cần nói rõ có cực đại cả random seed hay chỉ lấy kỳ vọng theo seed.
- **Expected-case:** Kỳ vọng theo một phân phối đầu vào hoặc theo random bits.
- **High-probability:** Một cận `T(n)≤f(n)` đúng với xác suất ít nhất `1-δ(n)` theo nguồn ngẫu nhiên được chỉ rõ.

Ví dụ, Randomized Quicksort có số phép so sánh kỳ vọng `O(n log n)` cho mọi đầu vào cố định, nhưng vẫn có các chuỗi pivot hiếm dẫn đến `Θ(n²)`. Muốn chứng minh cận high-probability, cần thêm phân tích xác suất chứ không thể suy ra trực tiếp chỉ từ kỳ vọng.

## 13. Cách phát biểu một bảo đảm đúng

Một phát biểu mơ hồ:

> Thuật toán chạy `O(n log n)` với đầu vào ngẫu nhiên.

Phát biểu này chưa cho biết ai tạo ngẫu nhiên, đối thủ biết gì và kỳ vọng lấy theo biến nào.

Các phát biểu rõ hơn:

- “Với mọi hoán vị đầu vào cố định gồm `n` khóa phân biệt, Randomized Quicksort có số phép so sánh kỳ vọng `O(n log n)` theo lựa chọn pivot ngẫu nhiên độc lập.”
- “Nếu đầu vào là một hoán vị đều của một tập `n` khóa phân biệt, Insertion Sort có số nghịch thế kỳ vọng `n(n-1)/4`.”
- “Với thuật toán trực tuyến này, competitive ratio được chứng minh trước đối thủ oblivious; đối thủ chọn toàn bộ chuỗi yêu cầu trước khi biết các quyết định ngẫu nhiên.”

Một kết quả tốt cần ghi rõ:

1. Đầu vào hợp lệ và kích thước.
2. Ai chọn tập dữ liệu hoặc thứ tự.
3. Nguồn ngẫu nhiên và thời điểm sinh.
4. Đối thủ được quan sát thông tin gì.
5. Chi phí đo lường là thời gian, phép so sánh, số lần truy cập hay competitive ratio.
6. Kết luận là worst-case, expected-case hay high-probability.

## 14. Những lỗi thường gặp

- **Đồng nhất đầu vào ngẫu nhiên với thuật toán ngẫu nhiên:** Một bên ngẫu nhiên hóa dữ liệu; bên kia ngẫu nhiên hóa quyết định của thuật toán.
- **Nói “thứ tự ngẫu nhiên” mà không nêu tập dữ liệu:** Random-order giữ nguyên tập hoặc đa tập, chỉ ngẫu nhiên hóa hoán vị.
- **Cho rằng randomization loại bỏ worst-case:** Một random seed bất lợi vẫn có thể dẫn đến chi phí lớn.
- **Bỏ qua đối thủ:** Bảo đảm chống oblivious adversary không tự động chống adaptive adversary.
- **Không nêu thông tin đối thủ quan sát:** Adaptive có nhiều mức sức mạnh; phải mô tả lịch sử và random bits nào bị lộ.
- **Dùng kỳ vọng để khẳng định mọi lần chạy nhanh:** Expected-time không phải worst-case hoặc high-probability.
- **Cho rằng hoán vị ngẫu nhiên làm mọi thuật toán có thời gian `O(n log n)`:** Insertion Sort vẫn có thời gian kỳ vọng `Θ(n²)` trên hoán vị đều.
- **Suy rộng ví dụ Quicksort pivot đầu tiên cho mọi quy tắc pivot:** Đầu vào bất lợi phụ thuộc chính sách chọn pivot.
- **Dùng Yao mà không chứng minh cho mọi thuật toán xác định:** Cần một phân phối mà cận dưới đúng đồng đều với mọi thuật toán xác định.
- **Bỏ qua điều kiện đầu vào cố định trong phân tích Randomized Quicksort:** Kết luận expected `O(n log n)` được xét cho từng đầu vào cố định trước khi random choices diễn ra.

## 15. Quy trình phân tích có đối thủ

Khi phân tích một thuật toán có thể bị ảnh hưởng bởi thứ tự đầu vào hoặc lựa chọn ngẫu nhiên, hãy làm theo:

1. Xác định tập đầu vào hợp lệ và tham số kích thước.
2. Chọn mô hình: worst-case, random-order, input distribution hay randomized algorithm.
3. Nếu có đối thủ, nêu rõ đối thủ chọn đầu vào/chuỗi khi nào và quan sát được gì.
4. Nếu thứ tự dữ liệu quan trọng, xác định tập phần tử cố định hay cả giá trị cũng ngẫu nhiên.
5. Xác định biến ngẫu nhiên biểu diễn chi phí và nguồn tạo ra biến đó.
6. Với thuật toán ngẫu nhiên, tính kỳ vọng trên random bits cho một đầu vào cố định trước khi lấy worst-case trên đầu vào.
7. Với random-order, tính kỳ vọng theo phân phối hoán vị và không suy rộng sang mọi đầu vào.
8. Nếu cần cận dưới cho thuật toán ngẫu nhiên, cân nhắc dùng nguyên lý Yao và một phân phối khó.
9. Tách riêng expected-time, worst-case và high-probability.
10. Viết kết luận kèm mọi giả định về đối thủ và phân phối.

## 16. Kết luận

Thứ tự đầu vào có thể làm thay đổi đáng kể chi phí của một thuật toán. Đối thủ giúp mô hình hóa cách chọn đầu vào bất lợi và lượng thông tin mà người chọn đầu vào có thể quan sát. Với thuật toán xác định, worst-case là chi phí lớn nhất trên mọi đầu vào hợp lệ. Với thuật toán ngẫu nhiên, phải xác định đầu vào được chọn trước hay sau các lựa chọn random, đối thủ oblivious hay adaptive, và kỳ vọng được lấy theo nguồn ngẫu nhiên nào.

Randomized Quicksort có số phép so sánh kỳ vọng `O(n log n)` trên mọi đầu vào cố định vì pivot được chọn ngẫu nhiên sau khi đầu vào đã được cố định. Insertion Sort trên một hoán vị ngẫu nhiên vẫn có thời gian kỳ vọng `Θ(n²)`, do số nghịch thế kỳ vọng bậc hai. Trong mô hình trực tuyến, đối thủ có thể khai thác việc thuật toán không biết tương lai; nguyên lý Yao giúp chứng minh cận dưới bằng một phân phối đầu vào phù hợp.

Một kết quả phân tích đáng tin cậy luôn nói rõ ai chọn dữ liệu, thứ tự được hình thành thế nào, thuật toán có dùng ngẫu nhiên nội bộ hay không, đối thủ quan sát được gì và loại bảo đảm đang được chứng minh. Những chi tiết đó xác định chính xác phạm vi của kết luận độ phức tạp.
