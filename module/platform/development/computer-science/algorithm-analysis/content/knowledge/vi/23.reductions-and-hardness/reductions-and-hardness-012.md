# Giả thuyết độ khó và cách ghi rõ tính có điều kiện của một cận dưới

Một cận dưới có thể được chứng minh trực tiếp từ mô hình tính toán, chẳng hạn cận `Ω(n log n)` cho sắp xếp bằng so sánh. Nhưng với nhiều bài toán quan trọng, ta chưa biết cách chứng minh một cận dưới mạnh như mong muốn nếu không dựa vào một giả thuyết về độ khó của bài toán khác.

Khi đó, ta dùng **cận dưới có điều kiện** (conditional lower bound). Lập luận thường có dạng: nếu một giả thuyết độ khó được chấp nhận, và nếu có một quy dẫn đủ hiệu quả từ bài toán khó sang bài toán đang xét, thì thuật toán cho bài toán đích không thể chạy nhanh hơn một mức nhất định. Cận này có giá trị trong phạm vi giả thuyết, mô hình tính toán và các điều kiện của quy dẫn.

Điều quan trọng là ghi rõ giả thuyết nào đang được dùng, quy dẫn đi theo hướng nào, kích thước đầu vào thay đổi ra sao và chi phí quy dẫn có làm mất cận hay không. Không nên trình bày một kết quả có điều kiện như thể đó là định lý vô điều kiện đã được chứng minh.

## 1. Cận dưới vô điều kiện và cận dưới có điều kiện

**Cận dưới vô điều kiện** được chứng minh từ định nghĩa bài toán và mô hình tính toán mà không cần giả định một bài toán khác là khó. Ví dụ, trong mô hình so sánh, cây quyết định của sắp xếp `n` khóa phân biệt phải có ít nhất `n!` lá. Do đó, độ sâu worst-case ít nhất là `log₂(n!)=Ω(n log n)`.

**Cận dưới có điều kiện** dựa trên một giả thuyết chưa được chứng minh, thường là giả thuyết rằng một bài toán chuẩn không có thuật toán nhanh hơn một mức đã nêu. Ta kết hợp giả thuyết đó với một quy dẫn để suy ra giới hạn cho bài toán khác.

| Loại cận | Cơ sở | Cách phát biểu |
| --- | --- | --- |
| Vô điều kiện | Chứng minh trực tiếp trong mô hình | Mọi thuật toán trong mô hình cần ít nhất `f(n)` chi phí |
| Có điều kiện | Giả thuyết độ khó + quy dẫn | Nếu giả thuyết `H` đúng, không có thuật toán đích nhanh hơn `f(n)` trong mô hình đã nêu |

Cận có điều kiện không phải kết quả vô nghĩa. Nó cho biết một thuật toán nhanh hơn sẽ kéo theo hệ quả rất mạnh: giải được một bài toán vốn được giả thuyết là khó. Tuy nhiên, tính đúng của kết luận phụ thuộc vào giả thuyết và quy dẫn.

## 2. Phát biểu giả thuyết độ khó một cách chính xác

Một giả thuyết độ khó cần xác định ít nhất:

- **Bài toán chuẩn:** ví dụ SAT, 3SUM hoặc All-Pairs Shortest Paths (APSP).
- **Thước đo đầu vào:** số biến, số phần tử, số đỉnh, số cạnh hoặc tổng số bit.
- **Mô hình tính toán:** comparison model, word-RAM, real-RAM, bit model hoặc mô hình khác.
- **Loại thuật toán:** tất định hay ngẫu nhiên; nếu ngẫu nhiên thì cần nêu yêu cầu xác suất thành công.
- **Mức thời gian bị loại trừ:** đa thức, dưới hàm mũ, dưới bậc ba hoặc một tốc độ cụ thể.

Ví dụ về một phát biểu đủ cụ thể:

> Giả sử 3SUM Conjecture đúng trong mô hình real-RAM đang xét: không tồn tại thuật toán giải 3SUM trên `n` số trong thời gian `O(n^{2-ε})` với bất kỳ hằng số `ε>0`.

Phát biểu này có nội dung rõ hơn câu “3SUM là khó”. Nó chỉ ra dạng cải thiện thời gian nào bị giả thuyết loại trừ và mô hình nào được dùng.

## 3. P khác NP: giả thuyết nền tảng về thời gian đa thức

Lớp `P` gồm các bài toán quyết định có thể giải trong thời gian đa thức bởi thuật toán tất định. Lớp `NP` gồm các bài toán quyết định mà một lời giải chứng nhận có thể được kiểm tra trong thời gian đa thức.

Giả thuyết:

\[
\boxed{P\ne NP}
\]

nói rằng có những bài toán trong `NP` không thể giải trong thời gian đa thức.

Nếu một bài toán là NP-complete và có thuật toán tất định chạy đa thức, mọi bài toán trong `NP` đều có thể quy dẫn đa thức về nó rồi được giải đa thức. Khi đó `P=NP`. Vì vậy, dưới giả thuyết `P≠NP`, không có thuật toán đa thức cho bài toán NP-complete.

### Điều giả thuyết này không nói

`P≠NP` không tự xác định một cận dưới dạng `Ω(n²)`, `Ω(n³)` hay `2^{Ω(n)}` cho mọi bài toán NP-complete. Nó chỉ loại trừ thời gian đa thức trong mô hình và cách định nghĩa lớp đang xét.

Giả thuyết này cũng không tự động loại trừ thuật toán xấp xỉ, thuật toán ngẫu nhiên với một loại bảo đảm khác, hoặc thuật toán hiệu quả trên những trường hợp đầu vào đặc biệt. Những kết luận đó cần giả thuyết và quy dẫn riêng.

## 4. ETH: Exponential Time Hypothesis

**ETH** là giả thuyết rằng 3-SAT không có thuật toán thời gian dưới hàm mũ theo số biến. Một cách phát biểu thường dùng là:

\[
\boxed{\text{3-SAT không có thuật toán }2^{o(n)}\text{ theo số biến }n,}
\]

với thừa số đa thức theo kích thước công thức được hiểu theo phiên bản phát biểu chuẩn.

Ở đây `2^{o(n)}` là thời gian tăng chậm hơn `2^{cn}` với mọi hằng số `c>0`. ETH mạnh hơn phát biểu đơn thuần “3-SAT không thuộc P”: nó loại trừ các thuật toán subexponential theo số biến, dù chúng có thể vẫn là siêu đa thức.

### Ý nghĩa khi dùng ETH

Giả sử ta có quy dẫn từ 3-SAT với `n` biến sang bài toán `Q`, tạo đầu vào có kích thước `N=O(n)` và chạy trong thời gian đa thức. Nếu `Q` có thuật toán `2^{o(N)}`, ta có thể giải 3-SAT trong:

\[
2^{o(N)}+poly(n)=2^{o(n)},
\]

trái với ETH. Vì vậy, dưới ETH và các điều kiện quy dẫn này, `Q` không có thuật toán subexponential theo kích thước tham số tương ứng.

Điều kiện `N=O(n)` là quan trọng. Nếu quy dẫn làm kích thước tham số tăng quá nhanh, một thuật toán subexponential theo `N` chưa chắc tạo ra thuật toán subexponential theo `n`.

## 5. SETH: Strong Exponential Time Hypothesis

**SETH** là một giả thuyết tinh hơn ETH, xét tốc độ cơ sở của thuật toán giải `k-SAT`.

Một dạng phát biểu chuẩn:

\[
\boxed{\forall\varepsilon>0,\ \exists k\text{ sao cho }k\text{-SAT không có thời gian }O((2-\varepsilon)^n).}
\]

Ở đây `k` là một hằng số có thể phụ thuộc vào `ε`, còn `n` là số biến. SETH nói rằng không thể giảm cơ sở mũ xuống thấp hơn `2` một cách đồng đều cho mọi `k` cố định.

ETH chỉ loại trừ thời gian `2^{o(n)}`; SETH loại trừ các cải thiện cơ sở mũ cụ thể. Vì vậy, SETH thường được dùng để chứng minh các cận dưới tinh hơn cho những bài toán có thuật toán hiện tại chạy trong `c^n` hoặc `n^{k-o(1)}`.

Không nên thay ETH bằng SETH trong một phát biểu nếu quy dẫn chỉ cần ETH. Cũng không nên suy ra SETH từ ETH: SETH là giả thuyết mạnh hơn.

## 6. Một số giả thuyết fine-grained thường gặp

Trong phân tích thuật toán, nhiều giả thuyết không chỉ nói “không có thời gian đa thức”, mà nói một bài toán chuẩn không thể được giải nhanh hơn một số mũ cụ thể.

| Giả thuyết | Phát biểu khái quát | Mức cải thiện bị loại trừ |
| --- | --- | --- |
| 3SUM Conjecture | Không có thuật toán `O(n^{2-ε})` cho 3SUM với mọi `ε>0` trong mô hình đã nêu | Truly subquadratic |
| APSP Conjecture | Không có thuật toán `O(n^{3-ε})` cho APSP với mọi `ε>0` trong mô hình đã nêu | Truly subcubic |
| ETH | 3-SAT không có thời gian `2^{o(n)}` theo số biến | Subexponential |
| SETH | Với mọi `ε>0`, tồn tại `k` sao cho `k-SAT` không có thời gian `O((2-ε)^n)` | Cải thiện cơ sở mũ đồng đều |

Đây là các phát biểu khái quát. Một định lý cụ thể phải ghi đúng phiên bản bài toán, miền trọng số, mô hình máy, loại thuật toán và tham số được giả thuyết sử dụng. Các biến thể 3SUM/APSP khác nhau có thể có giả thuyết hoặc cận đã biết khác nhau.

## 7. Quy dẫn để truyền độ khó: hướng đi rất quan trọng

Giả sử `H` là bài toán nguồn được giả thuyết là khó, còn `Q` là bài toán đích ta muốn chứng minh có cận dưới.

Ta cần quy dẫn:

\[
\boxed{H\ \leq\ Q}
\]

theo nghĩa: một thuật toán giải `Q` hiệu quả có thể được dùng để giải `H` hiệu quả thông qua phép biến đổi đầu vào.

Nếu có thuật toán nhanh cho `Q`, quy dẫn sẽ tạo ra thuật toán nhanh cho `H`. Nếu điều đó trái với giả thuyết về `H`, ta kết luận thuật toán nhanh cho `Q` không thể tồn tại trong phạm vi điều kiện đã nêu.

**Quy tắc nhớ:** quy dẫn đi từ bài toán khó sang bài toán đang muốn chứng minh khó. Nếu quy dẫn đi theo hướng ngược lại, kết luận hardness không tự động truyền theo chiều mong muốn.

### Sơ đồ suy luận

```mermaid
flowchart LR
    A[Giả thuyết: H khó] --> B[Quy dẫn H sang Q]
    B --> C[Giả sử có thuật toán nhanh cho Q]
    C --> D[Dùng quy dẫn để giải H nhanh]
    D --> E[Mâu thuẫn với giả thuyết H]
    E --> F[Q có cận dưới có điều kiện]
```

## 8. Mô hình hóa chi phí của quy dẫn

Không chỉ hướng quy dẫn quan trọng; chi phí tạo đầu vào đích và kích thước đầu vào mới cũng phải được tính.

Giả sử đầu vào bài toán nguồn `H` có kích thước `n`. Quy dẫn `R` tạo đầu vào `y=R(x)` cho `Q`, có kích thước `N(n)`, và tốn thời gian `r(n)`. Nếu `Q` có thuật toán thời gian `T_Q(N)`, ta có thuật toán cho `H` với thời gian:

\[
\boxed{T_H(n)\le r(n)+T_Q(N(n))+s(n),}
\]

trong đó `s(n)` là chi phí hậu xử lý nếu có.

Để tạo mâu thuẫn, tổng thời gian này phải vi phạm giả thuyết độ khó của `H`. Nếu quy dẫn tốn quá nhiều thời gian hoặc làm tham số tăng quá mạnh, thuật toán cho `Q` có thể không tạo ra thuật toán nhanh bị cấm cho `H`.

### Ví dụ với ETH

Nếu:

- 3-SAT có `n` biến.
- Quy dẫn tạo đầu vào `Q` với `N=O(n)`.
- Quy dẫn và hậu xử lý chạy trong `poly(n)`.
- Thuật toán `Q` chạy trong `2^{o(N)}`.

thì thuật toán kết hợp giải 3-SAT trong `2^{o(n)}`, trái ETH. Do đó, dưới ETH, `Q` không thể có thuật toán subexponential theo `N`.

Nếu chỉ biết `N=O(n²)`, kết luận trên không còn tự động đúng: `2^{o(N)}` có thể vẫn lớn hơn hoặc bằng `2^{Θ(n)}`. Cần phân tích chính xác phép biến đổi tham số.

## 9. Quy dẫn đa thức và quy dẫn fine-grained

### Quy dẫn đa thức

Quy dẫn đa thức thường chỉ cần biến đổi một đầu vào trong thời gian đa thức và bảo toàn câu trả lời yes/no. Nó đủ để truyền NP-hardness hoặc NP-completeness trong các chứng minh chuẩn.

Tuy nhiên, nếu mục tiêu là phân biệt `O(n²)` với `O(n^{2-ε})`, một quy dẫn có thể làm tăng kích thước đầu vào từ `n` lên `n^3` sẽ không bảo toàn số mũ theo cách mong muốn.

### Quy dẫn fine-grained

Quy dẫn fine-grained được thiết kế để giữ đủ chặt quan hệ giữa kích thước tham số và thời gian. Nó thường cần:

- Kích thước đầu vào đích `N` được biểu diễn chính xác theo `n`.
- Chi phí quy dẫn nhỏ hơn mức thời gian mà giả thuyết nguồn loại trừ.
- Một thuật toán đích nhanh hơn phải tạo ra thuật toán nguồn nhanh hơn tương ứng.
- Các tham số như số biến, số phần tử, số đỉnh hoặc độ dài chuỗi không bị phóng đại quá mức.

Một quy dẫn đa thức không mặc nhiên là quy dẫn fine-grained đủ mạnh. Khi tuyên bố cận dưới như `n^{2-o(1)}` hoặc “không có truly subquadratic algorithm”, cần chỉ rõ phép quy dẫn bảo toàn số mũ nào.

## 10. Truly subquadratic và truly subcubic

Các thuật ngữ này dùng để mô tả cải thiện số mũ một lượng cố định.

- **Truly subquadratic:** tồn tại `ε>0` sao cho thời gian là `O(n^{2-ε})`.
- **Truly subcubic:** tồn tại `ε>0` sao cho thời gian là `O(n^{3-ε})`.

Chúng khác với các cải thiện chỉ bằng hệ số logarit. Ví dụ:

\[
O\left(\frac{n^2}{\log n}\right)
\]

nhỏ hơn `O(n²)` nhưng không phải `O(n^{2-ε})` với một `ε>0` cố định. Tương tự, `O(n³/log n)` không phải truly subcubic.

Vì vậy, phát biểu “không có truly subquadratic algorithm” không loại trừ mọi cải thiện thực tế so với `n²`; nó loại trừ cải thiện số mũ cố định trong phạm vi mô hình và giả thuyết.

## 11. Mẫu phát biểu cận dưới có điều kiện

Một kết quả có điều kiện nên được viết theo mẫu:

> **Giả sử** giả thuyết `H` đúng trong mô hình `M_H`. Nếu tồn tại thuật toán cho bài toán `Q` chạy trong thời gian `T_Q(N)` và thỏa các điều kiện về xác suất thành công đã nêu, thì thông qua quy dẫn `R` ta thu được thuật toán cho `H` chạy trong thời gian `r(n)+T_Q(N(n))+s(n)`. Vì thời gian này vi phạm giả thuyết `H`, nên **dưới giả thuyết đó**, bài toán `Q` không có thuật toán với cận thời gian `T_Q` trong mô hình `M_Q` đã nêu.

Một phát biểu ngắn vẫn phải giữ các thành phần thiết yếu:

1. Từ “giả sử” hoặc “dưới giả thuyết”.
2. Tên và phiên bản của giả thuyết.
3. Bài toán đích và mô hình tính toán.
4. Loại thuật toán được xét: tất định/ngẫu nhiên, chính xác/xấp xỉ.
5. Cận thời gian bị loại trừ.
6. Điều kiện quy dẫn và quan hệ kích thước tham số.

## 12. Ví dụ minh họa một quy dẫn giả định

Giả sử bài toán nguồn `H` có đầu vào kích thước `n` và thỏa giả thuyết:

\[
H\text{ không có thuật toán }O(n^{2-\varepsilon})
\]

với một `ε>0` cụ thể trong mô hình đã chọn.

Giả sử ta chứng minh được quy dẫn từ `H` sang `Q` với:

\[
N=\Theta(n),\qquad r(n)=O(n\log n),
\]

và hậu xử lý cũng là `O(n log n)`. Nếu `Q` có thuật toán `O(N^{2-ε'})` với `ε'>0`, thuật toán nguồn sẽ chạy trong:

\[
O(n\log n+n^{2-\varepsilon'}).
\]

Với `ε'` cố định và nhỏ hơn `1`, hạng `n^{2-ε'}` trội hơn `n log n`, nên tổng là `O(n^{2-ε'})`. Nếu chọn `ε'` đủ để vi phạm đúng giả thuyết nguồn, ta có mâu thuẫn. Khi các điều kiện này được chứng minh, ta kết luận `Q` không có thuật toán truly subquadratic tương ứng.

Đây là một khuôn suy luận minh họa. Trong một định lý thực tế, phải chứng minh chính xác ánh xạ, tính tương đương câu trả lời, kích thước `N`, thời gian tạo và mọi điều kiện của giả thuyết; không thể chỉ dựa vào sơ đồ tổng quát.

## 13. Cận dưới có điều kiện cho thuật toán xấp xỉ

Một bài toán tối ưu có thể có thuật toán xấp xỉ nhanh hơn thuật toán chính xác. Vì vậy, phải ghi rõ cận dưới áp dụng cho loại thuật toán nào.

Các phát biểu khác nhau gồm:

- Không có thuật toán đa thức tìm nghiệm tối ưu chính xác.
- Không có thuật toán đa thức đạt hệ số xấp xỉ nhỏ hơn `α`.
- Không có thuật toán với sai số cộng hoặc nhân dưới một ngưỡng nhất định.
- Không có thuật toán ngẫu nhiên đạt bảo đảm xấp xỉ với xác suất thành công đã nêu.

Một quy dẫn bảo toàn đáp án quyết định có thể không đủ để chứng minh hardness of approximation. Để có cận xấp xỉ, phép quy dẫn phải bảo toàn khoảng cách giữa nghiệm tốt và nghiệm xấu, thường cần một loại quy dẫn mạnh hơn như gap-preserving reduction.

Do đó, không nên viết “bài toán không thể giải hiệu quả” nếu kết quả thực sự chỉ loại trừ thuật toán chính xác hoặc chỉ loại trừ một tỷ lệ xấp xỉ cụ thể.

## 14. Cận dưới có điều kiện cho thuật toán ngẫu nhiên

Nếu bài toán đích cho phép thuật toán ngẫu nhiên, cần nêu xác suất thành công và loại bảo đảm.

Ví dụ, một thuật toán có thể:

- Trả lời đúng với xác suất ít nhất `2/3` cho mọi đầu vào.
- Có thời gian kỳ vọng `O(f(n))`.
- Chạy trong `O(f(n))` với xác suất ít nhất `1-n^{-c}`.

Đây là ba thuộc tính khác nhau. Khi dùng quy dẫn để truyền hardness, cần kiểm tra quy dẫn có bảo toàn xác suất thành công hay không. Nếu thuật toán đích có xác suất lỗi, phép lặp khuếch đại xác suất có thể làm tăng thời gian và phải được tính vào tổng chi phí.

Một cận dưới cho thuật toán tất định không tự động áp dụng cho thuật toán ngẫu nhiên. Cần giả thuyết và kỹ thuật quy dẫn tương ứng, hoặc một định lý đã chứng minh bao gồm lớp thuật toán ngẫu nhiên.

## 15. Những cách diễn đạt quá mạnh cần tránh

| Cách nói thiếu điều kiện | Cách viết chính xác hơn |
| --- | --- |
| “Không thể giải nhanh hơn `n²`.” | “Dưới giả thuyết 3SUM và trong mô hình đã nêu, không có thuật toán `O(n^{2-ε})` cho bài toán đích.” |
| “Bài toán này là NP-hard nên cần thời gian mũ.” | “NP-hard cùng `P≠NP` loại trừ thuật toán đa thức; cận mũ cần giả thuyết mạnh hơn như ETH và quy dẫn phù hợp.” |
| “Quy dẫn đa thức chứng minh cận `n³`.” | “Quy dẫn đa thức truyền NP-hardness; để truyền cận số mũ cần kiểm tra kích thước và overhead fine-grained.” |
| “SETH chứng minh thuật toán nhanh là bất khả thi.” | “Dưới SETH và quy dẫn bảo toàn tham số cụ thể, thuật toán thuộc lớp thời gian đã nêu bị loại trừ.” |
| “Không có thuật toán tốt.” | “Không có thuật toán chính xác/ngẫu nhiên/xấp xỉ thuộc mô hình và mức thời gian đã nêu, nếu giả thuyết đúng.” |

Ngôn ngữ có điều kiện không làm yếu một kết quả đã chứng minh; nó xác định đúng phạm vi mà kết quả có hiệu lực.

## 16. Phân biệt cận dưới có điều kiện với bằng chứng thực nghiệm

Benchmark có thể cho thấy một thuật toán hiện tại chạy chậm khi kích thước đầu vào tăng. Nó không chứng minh rằng mọi thuật toán đều phải chậm như vậy.

Một cận dưới có điều kiện là lập luận toán học:

1. Chấp nhận một giả thuyết độ khó làm tiền đề.
2. Chứng minh quy dẫn từ bài toán nguồn sang bài toán đích.
3. Giả sử có thuật toán đích nhanh hơn mức cho phép.
4. Kết hợp quy dẫn và thuật toán đích để tạo thuật toán nguồn trái với giả thuyết.
5. Kết luận thuật toán đích đó không tồn tại nếu giả thuyết đúng.

Benchmark là dữ liệu quan sát trong môi trường cụ thể; conditional lower bound là hệ quả logic của giả thuyết và chứng minh quy dẫn. Hai loại bằng chứng trả lời những câu hỏi khác nhau.

## 17. Cách đánh giá chất lượng của một cận dưới có điều kiện

Khi đọc một định lý hoặc bài báo, hãy kiểm tra:

1. **Giả thuyết:** có được phát biểu chính xác hay chỉ gọi tên?
2. **Đầu vào:** tham số nào được dùng trong giả thuyết nguồn?
3. **Mô hình:** word-RAM, real-RAM, comparison, bit model hay mô hình khác?
4. **Hướng quy dẫn:** bài toán khó có được quy dẫn sang bài toán đích không?
5. **Tính đúng:** phép biến đổi có bảo toàn câu trả lời hoặc khoảng cách nghiệm không?
6. **Kích thước:** đầu vào đích có bao nhiêu phần tử, đỉnh, biến hoặc bit?
7. **Overhead:** thời gian tạo và hậu xử lý là bao nhiêu?
8. **Loại thuật toán:** tất định hay ngẫu nhiên; chính xác hay xấp xỉ?
9. **Cận bị loại trừ:** không có đa thức, subexponential, truly subquadratic hay một mức cụ thể?
10. **Kết luận:** có giữ từ “dưới giả thuyết” và mọi điều kiện liên quan không?

## 18. Quy trình viết một kết quả có điều kiện

Một quy trình thực tế:

1. Xác định bài toán đích `Q` và đại lượng chi phí cần chặn.
2. Chọn giả thuyết nguồn `H` phù hợp với mức cận mong muốn.
3. Viết giả thuyết thành công thức, chỉ rõ mô hình và tham số.
4. Xây dựng quy dẫn từ `H` sang `Q`.
5. Chứng minh ánh xạ bảo toàn đáp án hoặc tính chất cần thiết.
6. Tính kích thước đầu vào đích `N(n)`.
7. Tính thời gian quy dẫn và hậu xử lý.
8. Giả sử có thuật toán đích nhanh hơn cận muốn chứng minh.
9. Kết hợp các bước để suy ra thuật toán nguồn.
10. Chứng minh thời gian nguồn vi phạm giả thuyết.
11. Kết luận bằng ngôn ngữ có điều kiện và ghi rõ phạm vi mô hình.

```mermaid
flowchart TD
    A[Chọn bài toán đích Q] --> B[Chọn giả thuyết nguồn H]
    B --> C[Phát biểu H, mô hình và tham số]
    C --> D[Quy dẫn H sang Q]
    D --> E[Kiểm tra tính đúng và kích thước N(n)]
    E --> F[Tính thời gian quy dẫn và hậu xử lý]
    F --> G[Giả sử Q có thuật toán nhanh]
    G --> H[Kết hợp thành thuật toán nhanh cho H]
    H --> I{Có trái giả thuyết H?}
    I -->|Có| J[Kết luận cận dưới có điều kiện cho Q]
    I -->|Không| K[Quy dẫn chưa đủ mạnh hoặc cận chưa được suy ra]
```

## 19. Những lỗi thường gặp

- **Bỏ từ “dưới giả thuyết”:** khiến một kết quả có điều kiện bị hiểu thành cận vô điều kiện.
- **Quy dẫn sai chiều:** cần quy dẫn bài toán nguồn khó sang bài toán đích.
- **Chỉ nêu NP-hard rồi kết luận cận mũ:** NP-hard cùng `P≠NP` chỉ loại trừ thời gian đa thức, không tự cho cận `2^{Ω(n)}`.
- **Dùng quy dẫn đa thức cho cận fine-grained:** overhead và tăng kích thước có thể phá hỏng số mũ.
- **Không nêu tham số:** `n` có thể là số biến, số phần tử hoặc số đỉnh; chúng không thể thay thế tùy ý.
- **Không ghi mô hình:** cận trong real-RAM không tự động là cận trong bit model.
- **Nhầm ETH với SETH:** hai giả thuyết có sức mạnh và phát biểu khác nhau.
- **Nhầm truly subquadratic với mọi cải thiện dưới `n²`:** `n²/log n` không phải `n^{2-ε}` với `ε` cố định.
- **Bỏ qua xác suất thành công:** thuật toán ngẫu nhiên cần mô tả lỗi và chi phí khuếch đại nếu có.
- **Áp dụng gap hardness cho quy dẫn thường:** cận xấp xỉ cần quy dẫn bảo toàn khoảng cách nghiệm.
- **Coi benchmark là chứng minh hardness:** số đo không thay thế giả thuyết và quy dẫn.
- **Khẳng định bất khả thi tuyệt đối:** kết luận chỉ đúng trong phạm vi giả thuyết, mô hình và loại thuật toán đã ghi.

## 20. Danh sách kiểm tra

Trước khi công bố một cận dưới có điều kiện, hãy tự hỏi:

- Đã nêu rõ giả thuyết độ khó và công thức của nó chưa?
- Giả thuyết xét bài toán nguồn với tham số nào?
- Mô hình tính toán của giả thuyết và bài toán đích có được nêu không?
- Quy dẫn có đi từ bài toán nguồn khó sang bài toán đích không?
- Quy dẫn có bảo toàn câu trả lời hoặc khoảng cách nghiệm cần thiết không?
- Kích thước `N(n)` sau quy dẫn là bao nhiêu?
- Thời gian tạo đầu vào và hậu xử lý có được tính không?
- Thuật toán đích là tất định, ngẫu nhiên, chính xác hay xấp xỉ?
- Cận bị loại trừ là polynomial, subexponential hay truly subquadratic/subcubic?
- Kết luận có dùng ngôn ngữ “nếu giả thuyết đúng” và nêu đủ điều kiện không?
- Có phân biệt kết quả lý thuyết với quan sát benchmark không?

Một cận dưới có điều kiện là kết quả toán học có tiền đề rõ ràng. Giả thuyết độ khó xác định bài toán nguồn được xem là khó; quy dẫn chuyển một thuật toán nhanh cho bài toán đích thành thuật toán nhanh cho bài toán nguồn. Muốn kết luận hợp lệ, phải giữ đúng hướng quy dẫn, tính đầy đủ overhead và quan hệ kích thước tham số, đồng thời nêu mô hình và loại thuật toán. Cách viết minh bạch nhất luôn nói rõ: nếu giả thuyết cụ thể đúng và các điều kiện quy dẫn được thỏa mãn, thì cận dưới tương ứng đúng cho bài toán đích.
