# Giả thuyết độ khó và cách ghi rõ tính có điều kiện của một cận dưới

Một thuật toán có thể đã được chứng minh cần ít nhất \(\Omega(n\log n)\) phép so sánh trong một mô hình cụ thể. Nhưng với nhiều bài toán thực tế, ta chưa biết một cận dưới vô điều kiện đủ mạnh để loại trừ mọi thuật toán nhanh hơn đáng kể. Khi đó, nhà nghiên cứu thường dựa vào một **giả thuyết độ khó** (hardness assumption) và một phép quy dẫn (reduction) để chứng minh rằng: nếu bài toán đang xét có thuật toán nhanh hơn một ngưỡng, thì một bài toán được tin là khó cũng sẽ có thuật toán nhanh tương ứng.

Kết quả thu được là **cận dưới có điều kiện** (conditional lower bound). Nó là một phát biểu toán học có dạng “nếu giả thuyết \(H\) đúng và phép quy dẫn thỏa các điều kiện đã nêu, thì bài toán \(Q\) không thể có thuật toán thuộc lớp thời gian \(X\)”. Cận này có thể rất hữu ích để đánh giá thuật toán, nhưng không được trình bày như một định lý vô điều kiện.

Bài học này giải thích vai trò của giả thuyết \(P\ne NP\), ETH, SETH và các giả thuyết fine-grained như 3SUM, Orthogonal Vectors và APSP; làm rõ hướng quy dẫn; phân tích mức tăng kích thước đầu vào và chi phí chuyển đổi; rồi đưa ra cách viết một kết luận có điều kiện chính xác. Các ví dụ tập trung vào việc phân biệt điều đã được chứng minh, điều được giả định và điều chỉ là hệ quả nếu giả định đúng.

Bài học thuộc chương **Quy dẫn và độ khó** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Khi phân tích độ khó, mọi cận cần gắn với mô hình tính toán, kích thước đầu vào, loại thuật toán và bảo đảm đang xét. Không có ghi chú bổ sung cho bài học này.

## 1. Cận dưới vô điều kiện và cận dưới có điều kiện

Một cận dưới thời gian có dạng:

\[
T_Q(n)=\Omega(f(n)).
\]

Ý nghĩa chính xác phụ thuộc vào bài toán \(Q\), mô hình tính toán và loại bảo đảm. Chẳng hạn, một phát biểu có thể nói mọi thuật toán tất định trong mô hình so sánh cần ít nhất \(\Omega(n\log n)\) phép so sánh ở trường hợp xấu nhất.

### 1.1. Cận dưới vô điều kiện

Cận dưới vô điều kiện được chứng minh trực tiếp từ mô hình và định nghĩa bài toán, không cần giả định một bài toán khác là khó.

Ví dụ, trong mô hình comparison-based, sắp xếp \(n\) khóa phân biệt cần ít nhất:

\[
\log_2(n!)=\Omega(n\log n)
\]

phép so sánh ở trường hợp xấu nhất. Chứng minh dựa trên số thứ tự đầu vào cần phân biệt và chiều cao cây quyết định.

Một cận như vậy vẫn phải ghi mô hình. “Vô điều kiện” không có nghĩa là đúng trong mọi mô hình tính toán.

### 1.2. Cận dưới có điều kiện

Một cận dưới có điều kiện dựa vào hai thành phần:

1. Một giả thuyết nói rằng bài toán nguồn \(A\) không có thuật toán nhanh hơn một ngưỡng nhất định.
2. Một phép quy dẫn hiệu quả từ \(A\) sang bài toán đích \(Q\), bảo toàn đủ kích thước và cấu trúc để chuyển thuật toán nhanh cho \(Q\) thành thuật toán nhanh cho \(A\).

Nếu cả hai thành phần được chứng minh hoặc chấp nhận đúng theo phát biểu, ta suy ra cận cho \(Q\).

Ví dụ về dạng phát biểu:

> Giả sử giả thuyết 3SUM đúng trong mô hình word-RAM đã nêu. Khi đó, do có phép quy dẫn fine-grained từ 3SUM sang \(Q\) với kích thước và chi phí chuyển đổi được kiểm soát, không tồn tại thuật toán cho \(Q\) có thời gian \(O(N^{2-\varepsilon})\) với bất kỳ hằng số \(\varepsilon>0\) cố định nào.

Câu này có ba phần riêng biệt: giả thuyết, phép quy dẫn và kết luận. Nếu một phần không đúng, kết luận không còn được bảo đảm.

### 1.3. Vì sao cần phân biệt?

Cận dưới có điều kiện thường là cách tốt nhất hiện có để mô tả độ khó của một bài toán. Nó có thể chỉ ra rằng một thuật toán \(O(n^2)\) đã tối ưu theo bậc trong một mô hình rộng, trừ khi một giả thuyết độ khó quan trọng bị bác bỏ.

Tuy nhiên, cận đó không phải bằng chứng rằng không có thuật toán nhanh hơn trong mọi khả năng. Một thuật toán nhanh hơn, nếu được tìm ra, có thể:

- Bác bỏ giả thuyết nguồn.
- Cho thấy phép quy dẫn có một giả định bị bỏ sót.
- Dùng một mô hình tính toán mạnh hơn.
- Nằm ngoài lớp thuật toán mà giả thuyết đã loại trừ.

Vì vậy, cần ghi rõ điều kiện thay vì lược bỏ nó trong phần kết luận.

## 2. Bài toán quyết định và phép quy dẫn

Phép quy dẫn chuyển một bài toán thành bài toán khác. Hướng chuyển là yếu tố quyết định khi suy ra độ khó.

### 2.1. Quy dẫn many-one

Với hai bài toán quyết định \(A\) và \(B\), một phép quy dẫn many-one trong thời gian đa thức từ \(A\) sang \(B\), ký hiệu:

\[
A\le_m^p B,
\]

là một phép biến đổi \(f\) tính được trong thời gian đa thức sao cho:

\[
x\in A
\iff
f(x)\in B.
\]

Nghĩa là câu trả lời cho đầu vào \(x\) của \(A\) giống câu trả lời cho đầu vào đã biến đổi \(f(x)\) của \(B\).

Nếu có thuật toán đa thức cho \(B\), ta có thể:

1. Tính \(f(x)\).
2. Chạy thuật toán của \(B\) trên \(f(x)\).
3. Dùng câu trả lời đó để trả lời \(A\).

Do đó:

\[
A\le_m^p B
\quad\text{và}\quad
B\in P
\quad\Longrightarrow\quad
A\in P.
\]

### 2.2. Hướng quy dẫn và độ khó

Nếu \(A\) đã biết là NP-hard và:

\[
A\le_m^p B,
\]

thì \(B\) cũng NP-hard. Lý do: mọi bài toán trong NP quy dẫn được về \(A\), rồi từ \(A\) quy dẫn tiếp về \(B\).

Chiều ngược lại không tự động đúng. Nếu chỉ biết:

\[
B\le_m^p A,
\]

thì việc \(A\) khó không chứng minh \(B\) khó; \(B\) có thể dễ hơn.

Một cách nhớ:

- Muốn chứng minh \(B\) ít nhất khó như \(A\), hãy quy dẫn \(A\) sang \(B\).
- Nếu giải được \(B\) nhanh thì phép quy dẫn cho phép giải \(A\) nhanh.

### 2.3. Quy dẫn Turing

Quy dẫn Turing cho phép thuật toán giải \(A\) gọi một thuật toán hoặc oracle giải \(B\) nhiều lần, có thể thích nghi theo các câu trả lời trước.

Ký hiệu thường gặp là:

\[
A\le_T^p B.
\]

Quy dẫn Turing linh hoạt hơn many-one, nhưng khi phân tích thời gian phải tính:

- Số lần gọi oracle.
- Kích thước từng truy vấn.
- Chi phí tạo truy vấn.
- Chi phí xử lý câu trả lời.
- Việc truy vấn có phụ thuộc kết quả trước hay không.

Không thể chỉ nói “có quy dẫn đa thức” rồi bỏ qua số lần gọi khi cần chứng minh cận thời gian chính xác.

### 2.4. Quy dẫn cho bài toán tối ưu

Với bài toán tối ưu, phép quy dẫn cần bảo toàn giá trị nghiệm hoặc quan hệ giữa nghiệm. Một phép biến đổi chỉ bảo toàn câu trả lời có/không chưa chắc đủ để chuyển một thuật toán xấp xỉ.

Ví dụ, nếu cần chứng minh một bài toán khó xấp xỉ trong hệ số \(c\), ta thường cần một phép quy dẫn xấp xỉ (approximation-preserving reduction) có thể chuyển nghiệm gần tối ưu của bài toán đích thành nghiệm gần tối ưu của bài toán nguồn.

## 3. NP-hardness không tự động là cận thời gian cụ thể

NP-hardness là khái niệm độ khó theo quy dẫn, không phải một con số thời gian.

### 3.1. NP và NP-complete

- \(P\): các bài toán quyết định giải được trong thời gian đa thức bởi thuật toán tất định.
- \(NP\): các bài toán mà một lời giải “có” có thể được kiểm chứng trong thời gian đa thức với chứng cứ phù hợp.
- NP-hard: mọi bài toán trong NP quy dẫn được về bài toán đó theo loại quy dẫn đang xét.
- NP-complete: vừa thuộc NP vừa NP-hard.

Nếu một bài toán NP-complete có thuật toán tất định đa thức, thì:

\[
P=NP.
\]

Vì vậy, dưới giả thuyết \(P\ne NP\), không có thuật toán tất định thời gian đa thức cho bài toán NP-complete.

### 3.2. Điều \(P\ne NP\) không nói

Giả thuyết \(P\ne NP\) không trực tiếp chứng minh một cận như:

\[
T(n)=\Omega(2^n),
\]

hoặc:

\[
T(n)=\Omega(n^3).
\]

Nó chỉ loại trừ thời gian đa thức cho các bài toán NP-complete theo cách hiểu chuẩn. Một thuật toán có thời gian \(2^{\sqrt n}\), \(2^{n/\log n}\) hoặc \(n^{\log n}\) vẫn là siêu đa thức, nhưng không bị \(P\ne NP\) phân biệt giữa các mức đó.

Muốn có cận mũ theo số biến, cần một giả thuyết mạnh hơn như ETH.

### 3.3. Giả định về thuật toán ngẫu nhiên

\(P\ne NP\) là giả thuyết về lớp \(P\) và thuật toán tất định. Nó không tự động loại trừ mọi thuật toán ngẫu nhiên có sai số bị chặn.

Nếu kết luận liên quan thuật toán ngẫu nhiên, cần ghi rõ:

- Thuật toán tất định hay ngẫu nhiên.
- Sai số một phía hay hai phía.
- Thuật toán có zero-error hay bounded-error.
- Giả thuyết nguồn có loại trừ thuật toán ngẫu nhiên không.

Một giả thuyết chỉ nói không có thuật toán tất định nhanh không đủ để suy ra cận tương ứng cho mọi thuật toán ngẫu nhiên.

## 4. ETH: giả thuyết thời gian mũ

Giả thuyết thời gian mũ (Exponential Time Hypothesis, ETH) được dùng để phát biểu rằng SAT không thể được giải trong thời gian dưới mũ theo số biến.

Một cách phát biểu phổ biến:

> ETH: 3-SAT với \(n\) biến không có thuật toán thời gian \(2^{o(n)}\) trong mô hình tất định chuẩn.

Ký hiệu \(2^{o(n)}\) mô tả thời gian tăng chậm hơn mọi hàm \(2^{cn}\) với hằng số \(c>0\) đủ cố định theo nghĩa tiệm cận. ETH nói không tồn tại thuật toán 3-SAT có thời gian dưới mũ theo số biến trong mô hình đã nêu.

### 4.1. ETH khác \(P\ne NP\) như thế nào?

Nếu ETH đúng thì \(P\ne NP\), vì thời gian đa thức là nhỏ hơn \(2^{o(n)}\) đối với số biến \(n\) trong mô hình chuẩn.

Chiều ngược lại chưa được biết: \(P\ne NP\) không kéo theo ETH. Một bài toán NP-complete có thể, về mặt logic, có thuật toán siêu đa thức nhưng dưới mũ mà vẫn không thuộc \(P\).

### 4.2. Phải ghi rõ tham số đầu vào

Với SAT, kích thước đầu vào có thể được đo bằng:

- Số biến \(n\).
- Số mệnh đề \(m\).
- Tổng số lần xuất hiện literal.
- Độ dài mã hóa toàn bộ công thức.

ETH thường được phát biểu theo số biến. Nếu một phép quy dẫn tạo ra số biến mới \(N\), cần ghi quan hệ giữa \(N\) và \(n\). Không được thay \(n\) bằng độ dài công thức mà không chứng minh quan hệ kích thước.

### 4.3. ETH và các bài toán khác

Nếu một bài toán \(Q\) có phép quy dẫn từ 3-SAT mà:

- Công thức với \(n\) biến được biến đổi thành đầu vào \(Q\) có kích thước \(N=O(n)\).
- Chi phí biến đổi là đa thức nhỏ hơn thời gian mũ đang xét.
- Một thuật toán cho \(Q\) với thời gian \(2^{o(N)}\) sẽ cho thuật toán \(2^{o(n)}\) cho 3-SAT.

Thì ETH loại trừ thuật toán \(2^{o(N)}\) đó cho \(Q\).

Nếu kích thước đích tăng thành \(N=\Theta(n^2)\), một thuật toán \(2^{o(N)}\) không nhất thiết tạo ra thuật toán \(2^{o(n)}\) có ý nghĩa như mong muốn. Cần tính phép biến đổi cụ thể.

## 5. SETH: giả thuyết thời gian mũ mạnh

Strong Exponential Time Hypothesis (SETH) mạnh hơn ETH và thường được phát biểu qua các bài toán \(k\)-SAT.

Một dạng phát biểu phổ biến:

> Với mọi \(\varepsilon>0\), tồn tại một hằng số \(k\) sao cho \(k\)-SAT trên \(n\) biến không có thuật toán tất định thời gian \(O(2^{(1-\varepsilon)n})\), bỏ qua hoặc hấp thụ các thừa số đa thức theo phiên bản phát biểu.

Trực giác: khi \(k\) đủ lớn, không thể cải thiện số mũ của thuật toán vét cạn \(2^n\) xuống \(2^{(1-\varepsilon)n}\) với một mức cải thiện cố định cho mọi \(k\).

### 5.1. ETH và SETH

| Thuộc tính | ETH | SETH |
|---|---|---|
| Ý tưởng | Không có thuật toán dưới mũ cho 3-SAT | Không thể giảm số mũ của \(k\)-SAT xuống dưới \(1\) một lượng cố định khi \(k\) đủ lớn |
| Mức mạnh | Yếu hơn | Mạnh hơn |
| Tham số chính | Số biến | Số biến và hằng số \(k\) |
| Ứng dụng | Cận dưới dạng không có \(2^{o(n)}\) | Cận dưới chính xác hơn cho các thuật toán mũ và fine-grained |

SETH kéo theo ETH theo các phát biểu chuẩn, nhưng ETH không được biết là kéo theo SETH.

### 5.2. Phiên bản và quy ước

Trong tài liệu nghiên cứu có thể gặp các phiên bản SETH khác nhau về:

- Thuật toán tất định hay ngẫu nhiên.
- Thừa số đa thức có được ghi rõ không.
- Số biến hay độ dài mã hóa.
- Công thức \(k\)-CNF có điều kiện bổ sung hay không.

Khi viện dẫn SETH, phải nêu phiên bản cần dùng thay vì chỉ ghi một từ viết tắt.

### 5.3. Cách diễn đạt hệ quả

Một kết luận đúng dạng:

> Nếu SETH đúng theo phiên bản tất định đang dùng và phép quy dẫn từ \(k\)-SAT sang \(Q\) bảo toàn số mũ theo tham số đã phân tích, thì \(Q\) không có thuật toán thời gian \(O(N^{c-\varepsilon})\) trong mô hình tương ứng, với các hằng số và phạm vi \(\varepsilon\) do định lý quy dẫn quy định.

Không nên tự chọn số mũ \(c\) nếu chưa có phép quy dẫn chứng minh được quan hệ đó.

## 6. Giả thuyết fine-grained

Phân tích fine-grained nghiên cứu độ khó ở mức số mũ cụ thể, ví dụ phân biệt \(n^2\) với \(n^{2-\varepsilon}\), hoặc \(n^3\) với \(n^{3-\varepsilon}\).

Một giả thuyết fine-grained thường có dạng:

\[
\text{Không tồn tại thuật toán }O(n^{c-\varepsilon})
\]

cho mọi hằng số \(\varepsilon>0\), trong một mô hình đã xác định.

Khác với \(P\ne NP\), giả thuyết này có thể nói về một bài toán vốn đã có thuật toán đa thức. Mục tiêu là chứng minh thuật toán hiện tại gần tối ưu theo số mũ.

### 6.1. 3SUM conjecture

Bài toán 3SUM: cho \(n\) số, xác định có tồn tại ba phần tử thỏa:

\[
a_i+a_j+a_k=0
\]

với các chỉ số phân biệt hay theo quy ước của biến thể bài toán.

Một giả thuyết phổ biến nói rằng không tồn tại thuật toán:

\[
O(n^{2-\varepsilon})
\]

với bất kỳ hằng số \(\varepsilon>0\) cố định nào, trong mô hình word-RAM hoặc real-RAM được chỉ rõ.

Cần ghi mô hình vì các thao tác số học, so sánh và độ rộng từ máy có thể làm thay đổi tập thuật toán được phép.

### 6.2. Orthogonal Vectors conjecture

Bài toán Orthogonal Vectors (OV): cho hai tập gồm \(n\) vector nhị phân trong không gian \(d\) chiều, hỏi có cặp vector nào trực giao không:

\[
\sum_{j=1}^{d}x_jy_j=0.
\]

Một dạng giả thuyết thường dùng: với mọi \(\varepsilon>0\), tồn tại một hằng số \(c>0\) sao cho, khi chiều \(d=c\log n\), không có thuật toán \(O(n^{2-\varepsilon})\) trong mô hình chuẩn tương ứng.

OV liên hệ chặt với SETH qua các kết quả quy dẫn. Khi dùng OV làm giả thuyết nguồn, phải nêu chính xác miền chiều, biểu diễn vector và loại thời gian đang bị loại trừ.

### 6.3. APSP conjecture

APSP (All-Pairs Shortest Paths) yêu cầu tìm khoảng cách đường đi ngắn nhất giữa mọi cặp đỉnh trong đồ thị có trọng số.

Một giả thuyết fine-grained phổ biến nói rằng trong mô hình và miền trọng số phù hợp, không tồn tại thuật toán:

\[
O(n^{3-\varepsilon})
\]

với bất kỳ hằng số \(\varepsilon>0\) cố định nào.

Cần chú ý các biến thể APSP khác nhau về:

- Đồ thị có hướng hay vô hướng.
- Trọng số âm có được phép hay không.
- Trọng số có bị chặn không.
- Mô hình số học và phép toán được phép.

Một cận có điều kiện từ APSP chỉ đúng cho biến thể mà phép quy dẫn và giả thuyết thực sự bao phủ.

### 6.4. Vì sao các giả thuyết này hữu ích?

Chúng tạo ra một thước đo tinh hơn cho thuật toán đa thức.

Ví dụ, nếu một bài toán đã có thuật toán \(O(n^2)\), \(P\ne NP\) không nói rằng \(O(n^{2-\varepsilon})\) là bất khả thi. Một giả thuyết 3SUM hoặc OV cùng phép quy dẫn phù hợp có thể loại trừ cải thiện dạng đó.

## 7. Fine-grained reduction: bảo toàn số mũ

Một phép quy dẫn đa thức thông thường chỉ quan tâm thời gian biến đổi có phải đa thức hay không. Fine-grained reduction phải kiểm soát chặt hơn:

- Kích thước đầu vào đích.
- Chi phí biến đổi.
- Số lần gọi thuật toán đích.
- Sự phụ thuộc giữa các tham số.
- Mức giảm số mũ có thể chuyển qua quy dẫn.

### 7.1. Mô hình tổng quát

Giả sử bài toán nguồn \(A\) có đầu vào kích thước \(n\). Phép quy dẫn tạo một hoặc nhiều đầu vào của \(Q\), mỗi đầu vào có kích thước tối đa:

\[
N=O(n^c),
\]

với chi phí chuyển đổi:

\[
O(n^r).
\]

Giả sử thuật toán cho \(Q\) chạy trong:

\[
O(N^d).
\]

Nếu chỉ cần một lời gọi, thuật toán nguồn có thời gian:

\[
O(n^r+n^{cd})
=
O(n^{\max(r,cd)})
\]

bỏ qua các hệ số và thừa số log khi không ảnh hưởng đến kết luận số mũ.

Nếu giả thuyết nguồn loại trừ mọi thuật toán \(O(n^{a-\varepsilon})\), thì một thuật toán cho \(Q\) tạo ra số mũ nhỏ hơn \(a\) sẽ mâu thuẫn với giả thuyết, miễn là:

\[
\max(r,cd)<a.
\]

Vì vậy, không thể bỏ qua cả \(c\) và \(r\) khi chuyển cận.

### 7.2. Trường hợp quy dẫn gần tuyến tính

Nếu:

\[
N=O(n)
\]

và chi phí chuyển đổi là \(O(n\log^k n)\), thì một thuật toán đích \(O(N^{a-\varepsilon})\) có thể tạo thuật toán nguồn:

\[
O(n\log^k n+n^{a-\varepsilon}).
\]

Với \(a>1\), thừa số log thường có thể được hấp thụ vào một số mũ nhỏ hơn nhưng vẫn dưới \(a\). Khi đó một thuật toán đích truly sub-\(a\) có thể mâu thuẫn với giả thuyết nguồn không có thuật toán truly sub-\(a\).

Đây là lý do các quy dẫn giữ kích thước gần tuyến tính rất quan trọng trong fine-grained complexity.

### 7.3. Nhiều lời gọi

Nếu phép quy dẫn gọi thuật toán đích \(q(n)\) lần, thời gian nguồn còn có thành phần:

\[
q(n)\cdot T_Q(N).
\]

Ví dụ, nếu \(q(n)=O(n^\gamma)\), kích thước mỗi truy vấn là \(O(n^c)\), và \(T_Q(N)=O(N^d)\), thì tổng thời gian là:

\[
O(n^r+n^{\gamma+cd}).
\]

Một quy dẫn dùng nhiều truy vấn có thể làm mất lợi thế về số mũ. Do đó, phải ghi số lời gọi và tổng kích thước truy vấn.

### 7.4. Thừa số logarit

Các phát biểu fine-grained thường phân biệt:

- \(O(n^2)\).
- \(O(n^2/\log n)\).
- \(O(n^{2-\varepsilon})\).

Một cận “không có \(O(n^{2-\varepsilon})\)” không nhất thiết loại trừ thuật toán \(O(n^2/\log n)\). Cải thiện logarit nhỏ hơn cải thiện số mũ cố định.

Không được diễn giải “không có truly subquadratic” thành “không có bất kỳ cải thiện nào so với \(n^2\)”.

## 8. Ví dụ chuyển cận từ giả thuyết 3SUM

Xét giả thuyết 3SUM trong một mô hình cụ thể:

> Không có thuật toán \(O(n^{2-\varepsilon})\) cho 3SUM với một hằng số \(\varepsilon>0\).

Giả sử có một phép quy dẫn từ 3SUM sang bài toán \(Q\) với các tính chất:

- Đầu vào 3SUM có \(n\) số.
- Phép biến đổi tạo một thể hiện của \(Q\) có kích thước \(N=\Theta(n)\).
- Chi phí biến đổi là \(O(n\log^k n)\) với hằng số \(k\).
- Một lời gọi thuật toán \(Q\) cho câu trả lời của 3SUM.
- Phép biến đổi bảo toàn câu trả lời có/không.

Giả sử ngược lại rằng \(Q\) có thuật toán:

\[
T_Q(N)=O(N^{2-\delta})
\]

với một hằng số \(\delta>0\).

Ta có thể giải 3SUM bằng cách biến đổi đầu vào rồi chạy thuật toán \(Q\). Tổng thời gian:

\[
\begin{aligned}
T_{\text{3SUM}}(n)
&=O(n\log^k n)+O(N^{2-\delta})\\
&=O(n\log^k n+n^{2-\delta})\\
&=O(n^{2-\delta'})
\end{aligned}
\]

với một hằng số \(\delta'>0\) thích hợp.

Điều này mâu thuẫn với giả thuyết 3SUM. Vì thế, dưới giả thuyết đó, \(Q\) không có thuật toán truly subquadratic trong mô hình được phép và theo các điều kiện của quy dẫn.

### 8.1. Điều gì đã được chứng minh?

Lập luận trên chứng minh mệnh đề có điều kiện:

Giả thuyết 3SUM kéo theo rằng không tồn tại thuật toán cho \(Q\) có thời gian \(O(N^{2-\delta})\) với bất kỳ \(\delta>0\) cố định nào, theo các giả định quy dẫn đã nêu.

Nó không chứng minh vô điều kiện rằng \(Q\) cần \(\Omega(N^2)\). Nếu giả thuyết 3SUM sai, kết luận có thể không còn đúng.

### 8.2. Nếu kích thước đích là bình phương?

Giả sử thay vào đó phép quy dẫn tạo:

\[
N=\Theta(n^2).
\]

Một thuật toán \(Q\) chạy \(O(N^{2-\delta})\) sẽ cho thuật toán 3SUM có thời gian:

\[
O(n^{4-2\delta})
\]

cộng chi phí chuyển đổi.

Muốn mâu thuẫn với giả thuyết 3SUM, ta cần:

\[
4-2\delta<2,
\]

tức \(\delta>1\). Một cải thiện số mũ nhỏ, chẳng hạn \(\delta=0.1\), không đủ.

Ví dụ này cho thấy quy dẫn đa thức chưa chắc bảo toàn cận fine-grained. Mức tăng kích thước phải được đưa vào phép tính.

## 9. Phân biệt độ khó NP với độ khó fine-grained

| Loại kết quả | Điều kiện | Kết luận điển hình |
|---|---|---|
| NP-hardness | Quy dẫn đa thức từ mọi bài toán NP hoặc một bài toán NP-hard | Bài toán đích ít nhất NP-hard theo loại quy dẫn |
| Dưới \(P\ne NP\) | Bài toán NP-complete và giả thuyết \(P\ne NP\) | Không có thuật toán tất định đa thức |
| Dưới ETH | Có quy dẫn phù hợp từ SAT | Không có thuật toán dưới mũ theo tham số được bảo toàn |
| Dưới SETH | Có quy dẫn bảo toàn số mũ đủ chặt từ \(k\)-SAT | Loại trừ một mức cải thiện số mũ cụ thể |
| Dưới 3SUM/OV/APSP | Có fine-grained reduction phù hợp | Loại trừ thuật toán \(n^{c-\varepsilon}\) |
| Cận vô điều kiện trong mô hình | Chứng minh trực tiếp theo mô hình | Cận đúng mà không cần giả thuyết độ khó nguồn |

Không nên xem các loại kết quả này là tương đương. NP-hardness không tự động cho cận \(n^{2-o(1)}\), và một giả thuyết fine-grained cho một bài toán không nhất thiết nói bài toán đó NP-hard.

## 10. Các loại bảo đảm phải được bảo toàn

Một phép quy dẫn chỉ chuyển được đúng loại kết luận mà nó bảo toàn.

### 10.1. Worst-case và average-case

Nếu giả thuyết nguồn nói về trường hợp xấu nhất, phép quy dẫn thường cho một cận worst-case. Nó không tự động chứng minh thuật toán đích chậm trên dữ liệu trung bình.

Muốn có cận average-case, cần một giả thuyết độ khó trung bình hoặc một phép quy dẫn phân phối (distributional reduction) bảo toàn phân phối đầu vào.

### 10.2. Tất định và ngẫu nhiên

Nếu giả thuyết nguồn chỉ loại trừ thuật toán tất định, không thể tự động kết luận thuật toán ngẫu nhiên cũng bị loại trừ.

Cần kiểm tra:

- Phép quy dẫn có ngẫu nhiên không?
- Thuật toán đích có được phép dùng randomness không?
- Sai số của thuật toán đích có chuyển thành sai số của thuật toán nguồn không?
- Giả thuyết nguồn có bao phủ thuật toán ngẫu nhiên cùng loại không?

### 10.3. Chính xác và xấp xỉ

Một phép quy dẫn many-one cho bài toán quyết định bảo toàn đáp án đúng/sai. Nó chưa chắc bảo toàn tỷ lệ xấp xỉ của một bài toán tối ưu.

Để suy ra cận dưới xấp xỉ, cần một phép quy dẫn có các thuộc tính như:

- Nghiệm khả thi của bài toán đích chuyển thành nghiệm khả thi của bài toán nguồn.
- Giá trị mục tiêu được liên hệ bằng một bất đẳng thức đã chứng minh.
- Hệ số xấp xỉ không bị suy giảm vượt mức cho phép.

### 10.4. Thời gian kỳ vọng và xác suất cao

Một cận worst-case tất định không tự động là cận cho thời gian kỳ vọng của thuật toán ngẫu nhiên. Cần ghi rõ:

\[
E[T(n)]
\]

hay:

\[
P(T(n)\le t)\ge1-\delta.
\]

Nếu phép quy dẫn dùng thuật toán đích nhiều lần, phải tính xác suất lỗi tổng hợp. Có thể cần lặp lại thuật toán hoặc dùng khuếch đại xác suất, nhưng chi phí lặp phải được tính vào thời gian.

## 11. Mô hình tính toán là một phần của giả thuyết

Cận dưới có điều kiện không chỉ phụ thuộc bài toán nguồn. Nó còn phụ thuộc mô hình thuật toán đích.

### 11.1. RAM và word-RAM

Trong mô hình RAM, cần nêu thao tác nào được tính một bước. Trong word-RAM, cần nêu độ rộng word và các phép toán được phép.

Ví dụ, một thao tác bit trên word \(w\) bit có thể được xem là \(O(1)\) trong word-RAM, nhưng trong mô hình bit-complexity chi phí có thể phụ thuộc \(w\).

### 11.2. Real-RAM

Real-RAM có thể cho phép thao tác số học hoặc so sánh trên số thực với chi phí đơn vị. Một cận chứng minh trong mô hình này có thể không chuyển nguyên vẹn sang mô hình máy tính hữu hạn bit.

Khi viện dẫn giả thuyết 3SUM, phải ghi rõ đang dùng real-RAM hay word-RAM, và các phép toán được phép.

### 11.3. Mô hình song song

Nếu thuật toán được phép dùng nhiều bộ xử lý, thời gian song song khác tổng work. Cận dưới cho thuật toán tuần tự không tự động là cận dưới thời gian song song.

Cần ghi:

- Số bộ xử lý \(P\).
- Tổng work \(W\).
- Span \(D\).
- Thời gian \(T_P\).
- Mô hình bộ nhớ chia sẻ hay phân tán.
- Chi phí truyền dữ liệu và đồng bộ.

### 11.4. Mô hình I/O

Một thuật toán có thể có ít phép tính CPU nhưng nhiều lần đọc ghi block. Cận I/O cần dựa trên mô hình có bộ nhớ trong \(M\), block \(B\), và quy tắc chuyển dữ liệu.

Không dùng một cận RAM để kết luận trực tiếp số lần I/O tối thiểu.

## 12. Giả thuyết độ khó và bài toán tham số

Với bài toán tham số, đầu vào thường có kích thước \(n\) và tham số \(k\). Thuật toán fixed-parameter tractable có thời gian:

\[
f(k)n^{O(1)}.
\]

Một thuật toán có thời gian \(n^{k}\) là XP, nhưng không nhất thiết là FPT vì số mũ của \(n\) phụ thuộc \(k\).

Các giả thuyết như ETH có thể được dùng để chứng minh rằng một số bài toán tham số không có thuật toán \(f(k)n^{o(k)}\), hoặc không có thuật toán \(f(k)n^{O(1)}\), tùy bài toán và phép quy dẫn.

### 12.1. Không nhầm tham số với kích thước đầu vào

Nếu cận có dạng:

\[
2^{\Omega(k)}
\]

thì nó là cận theo tham số \(k\), không nhất thiết là cận theo tổng số bit đầu vào.

Một bài toán có \(k\) nhỏ nhưng \(n\) lớn có thể vẫn giải được nhanh nếu phần phụ thuộc \(k\) được kiểm soát.

### 12.2. Điều kiện chuyển quy dẫn tham số

Một phép quy dẫn tham số thường cần:

- Tham số đích được chặn bởi hàm của tham số nguồn.
- Kích thước đầu vào đích không tăng quá mức cho phép.
- Chi phí chuyển đổi phù hợp.
- Cấu trúc nghiệm được bảo toàn.

Cần ghi rõ tham số nào đang được bảo toàn. Chỉ nói “có polynomial reduction” có thể không đủ cho kết luận tham số.

## 13. Cách viết một cận dưới có điều kiện

Một phát biểu tốt nên có đủ các thành phần sau.

### 13.1. Mẫu phát biểu

> **Giả thuyết:** Giả sử \(H\) đúng trong mô hình \(M_H\), theo phiên bản tất định/ngẫu nhiên và tham số đã nêu.
>
> **Quy dẫn:** Có phép quy dẫn từ \(H\) sang \(Q\), với đầu vào nguồn kích thước \(n\) được chuyển thành đầu vào đích kích thước \(N=O(g(n))\), chi phí chuyển đổi \(O(h(n))\), và số lần gọi thuật toán đích được giới hạn bởi \(q(n)\).
>
> **Kết luận:** Khi đó, trong mô hình \(M_Q\), không tồn tại thuật toán cho \(Q\) có thời gian \(T_Q(N)\) thuộc lớp đã nêu; nếu tồn tại, kết hợp với phép quy dẫn sẽ tạo thuật toán vi phạm giả thuyết \(H\).

### 13.2. Ví dụ cách ghi ngắn

> Dưới giả thuyết 3SUM trong mô hình word-RAM với word đủ rộng cho các khóa đầu vào, và dưới phép quy dẫn có kích thước \(N=\Theta(n)\), chi phí biến đổi \(O(n\log^k n)\) cùng một lời gọi, bài toán \(Q\) không có thuật toán truly subquadratic trong mô hình tương ứng.

Cách ghi này nói rõ điều kiện và phạm vi. Nếu bỏ giả thuyết hoặc quan hệ kích thước, câu kết luận sẽ dễ bị hiểu nhầm thành cận vô điều kiện.

### 13.3. Tách phần đã chứng minh và phần giả định

Nên trình bày theo ba dòng:

- **Đã chứng minh:** phép quy dẫn từ \(A\) sang \(Q\) và các giới hạn kích thước/chi phí.
- **Giả định:** \(A\) không có thuật toán nhanh hơn ngưỡng \(f(n)\).
- **Suy ra:** \(Q\) không có thuật toán trong lớp thời gian \(g(N)\) nếu các điều kiện mô hình được giữ nguyên.

Cách này giúp người đọc nhận biết phần nào có thể kiểm tra trực tiếp và phần nào phụ thuộc vào một giả thuyết chưa được chứng minh.

## 14. Cách kiểm tra một kết quả cận dưới trong tài liệu nghiên cứu

Khi đọc một bài báo hoặc định lý cận dưới, hãy lần lượt kiểm tra:

1. **Bài toán nguồn:** tên, biến thể và định nghĩa đầu vào.
2. **Giả thuyết:** ETH, SETH, 3SUM, OV, APSP hay giả thuyết khác.
3. **Phiên bản:** tất định, ngẫu nhiên, worst-case hay average-case.
4. **Mô hình:** RAM, word-RAM, real-RAM, streaming, song song hay I/O.
5. **Tham số:** số biến, số phần tử, số đỉnh, số chiều hoặc độ dài bit.
6. **Hướng quy dẫn:** có thật sự là \(A\to Q\) không?
7. **Kích thước:** \(n\) của nguồn biến thành \(N\) của đích như thế nào?
8. **Overhead:** thời gian tạo thể hiện và số lần gọi thuật toán đích.
9. **Tính đúng:** câu trả lời hoặc giá trị nghiệm có được bảo toàn không?
10. **Kết luận:** cận loại trừ \(O(N^{c-\varepsilon})\), \(2^{o(N)}\), hay một lớp khác?
11. **Ngoại lệ:** thuật toán ngẫu nhiên, xấp xỉ, tham số hoặc mô hình mạnh hơn có nằm ngoài phát biểu không?

Nếu bài báo chỉ nói “theo giả thuyết SETH” mà không cho biết phép quy dẫn và kích thước, hãy tìm định lý chính xác trước khi dùng cận đó trong một so sánh thuật toán.

## 15. Các lỗi thường gặp khi dùng giả thuyết độ khó

- **Bỏ từ “dưới giả thuyết”.** Làm cận có điều kiện trông như cận vô điều kiện.
- **Đảo chiều quy dẫn.** Muốn chứng minh \(Q\) khó như \(A\), phải chuyển \(A\) sang \(Q\) theo đúng loại quy dẫn.
- **Chỉ nêu quy dẫn đa thức.** Quy dẫn đa thức có thể làm kích thước tăng theo lũy thừa và phá hỏng cận số mũ.
- **Bỏ qua chi phí biến đổi.** Nếu overhead đã lớn bằng ngưỡng giả thuyết, thuật toán đích nhanh chưa chắc tạo thuật toán nguồn nhanh.
- **Quên số lần gọi.** Nhiều lời gọi oracle làm tăng tổng thời gian.
- **Nhầm NP-hard với cận mũ.** NP-hardness cộng \(P\ne NP\) chỉ loại trừ thuật toán tất định đa thức, không cho một số mũ cụ thể.
- **Nhầm ETH với SETH.** SETH mạnh hơn và cho kết luận chi tiết hơn về số mũ.
- **Dùng giả thuyết tất định để loại trừ thuật toán ngẫu nhiên.** Cần phiên bản giả thuyết tương ứng.
- **Chuyển worst-case thành average-case.** Cần giả thuyết phân phối và quy dẫn bảo toàn phân phối.
- **Chuyển bài toán quyết định sang xấp xỉ.** Cần phép quy dẫn bảo toàn chất lượng nghiệm.
- **Bỏ qua miền trọng số hoặc miền số.** Biến thể APSP/3SUM khác nhau có thể có độ khó khác nhau.
- **Nhầm \(n\) biến với độ dài mã hóa.** Quan hệ giữa hai đại lượng phải được tính.
- **Khẳng định không có bất kỳ cải thiện nào.** “Không có \(n^{2-\varepsilon}\)” vẫn có thể cho phép cải thiện logarit.
- **Quên mô hình word-RAM.** Độ rộng word và phép toán được phép ảnh hưởng kết luận.
- **Dùng cận tuần tự cho song song.** Work, span và thời gian trên \(P\) bộ xử lý là các đại lượng khác nhau.
- **Coi một giả thuyết là định lý đã chứng minh.** Phải giữ đúng trạng thái nhận thức của giả thuyết.

## 16. Quy trình xây dựng một chứng minh cận dưới có điều kiện

### Bước 1: Chọn bài toán nguồn

Chọn giả thuyết có phạm vi phù hợp với bài toán đích. Ví dụ, dùng ETH cho cận dưới dạng không dưới mũ; dùng 3SUM hoặc OV cho cận dưới truly subquadratic nếu có kết quả quy dẫn tương ứng.

### Bước 2: Viết chính xác giả thuyết

Nêu:

- Mô hình.
- Tham số kích thước.
- Loại thuật toán.
- Ngưỡng thời gian.
- Các hằng số và lượng từ \(\forall\varepsilon\), \(\exists k\) nếu có.

### Bước 3: Định nghĩa phép biến đổi

Cho đầu vào nguồn \(x\), mô tả cách tạo đầu vào đích \(f(x)\). Chứng minh tính tương đương hoặc quan hệ nghiệm cần thiết.

### Bước 4: Phân tích kích thước

Tính \(N=|f(x)|\) theo \(n=|x|\). Không thay \(N\) bằng \(n\) nếu chưa có quan hệ cụ thể.

### Bước 5: Phân tích overhead

Ghi thời gian biến đổi, số lần gọi thuật toán đích, tổng kích thước truy vấn và chi phí xử lý kết quả.

### Bước 6: Giả sử có thuật toán đích nhanh

Đặt giả sử phản chứng, chẳng hạn \(T_Q(N)=O(N^{c-\varepsilon})\).

### Bước 7: Tính thời gian thuật toán nguồn

Thay quan hệ kích thước và overhead vào:

\[
T_A(n)
=
T_{\text{reduction}}(n)
+
T_{\text{calls}}(n).
\]

Rút gọn số mũ và các thừa số logarit.

### Bước 8: Đối chiếu với giả thuyết

Nếu thuật toán nguồn nhanh hơn mức bị giả thuyết loại trừ, ta có mâu thuẫn. Khi đó kết luận cận dưới có điều kiện cho \(Q\).

### Bước 9: Ghi phạm vi

Nêu rõ kết luận chỉ áp dụng cho mô hình, loại thuật toán, bảo đảm và biến thể bài toán đã xét.

## 17. Ví dụ so sánh ba kết luận

Giả sử đang nghiên cứu một bài toán \(Q\).

**Kết luận A — vô điều kiện trong mô hình so sánh**

> Mọi thuật toán comparison-based giải \(Q\) cần ít nhất \(\Omega(n\log n)\) phép so sánh trong trường hợp xấu nhất.

Kết luận này cần một chứng minh trực tiếp trong mô hình so sánh.

**Kết luận B — dưới \(P\ne NP\)**

> Nếu \(Q\) là NP-complete và \(P\ne NP\), không có thuật toán tất định thời gian đa thức giải chính xác \(Q\).

Kết luận này không nói thuật toán cần \(2^n\) thời gian.

**Kết luận C — dưới giả thuyết fine-grained**

> Nếu giả thuyết 3SUM đúng trong word-RAM và phép quy dẫn từ 3SUM sang \(Q\) có kích thước tuyến tính, overhead dưới bậc hai và một lời gọi, thì \(Q\) không có thuật toán truly subquadratic trong mô hình đó.

Kết luận này loại trừ một mức cải thiện số mũ, nhưng phụ thuộc giả thuyết và phép quy dẫn.

Ba phát biểu có phạm vi khác nhau. Không được dùng một kết luận thay cho kết luận khác.

## 18. Ghi chú về thuật toán xấp xỉ và randomized

Một bài toán có thể khó giải chính xác nhưng dễ xấp xỉ. Vì vậy, cận dưới cho bài toán quyết định hoặc tối ưu chính xác không tự động áp dụng cho mọi thuật toán xấp xỉ.

Tương tự, một cận cho thuật toán tất định không tự động bao phủ thuật toán ngẫu nhiên. Khi viết kết quả, cần nói rõ:

- Đầu ra chính xác hay xấp xỉ.
- Nếu xấp xỉ, hệ số hoặc sai số cho phép.
- Thuật toán tất định hay ngẫu nhiên.
- Sai số xác suất có thể là bao nhiêu.
- Cận worst-case hay average-case.
- Thời gian worst-case hay kỳ vọng.

Nếu dùng phép quy dẫn ngẫu nhiên, phải kiểm soát xác suất thất bại của phép biến đổi và thuật toán đích. Nếu dùng nhiều lần gọi một thuật toán có lỗi, xác suất lỗi toàn bộ quy trình cần được chặn bằng một phép tính rõ ràng.

## 19. Bảng thuật ngữ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Hardness assumption | Giả thuyết rằng một bài toán không có thuật toán nhanh hơn một ngưỡng |
| Reduction | Phép biến đổi hoặc mô phỏng một bài toán bằng bài toán khác |
| Many-one reduction | Một thể hiện nguồn được chuyển thành một thể hiện đích |
| Turing reduction | Thuật toán nguồn có thể gọi thuật toán đích nhiều lần |
| NP-hard | Mọi bài toán trong NP quy dẫn về bài toán đó theo loại quy dẫn đang xét |
| NP-complete | Vừa thuộc NP vừa NP-hard |
| ETH | Giả thuyết SAT không có thuật toán dưới mũ theo số biến |
| SETH | Giả thuyết mạnh hơn về số mũ của \(k\)-SAT |
| Fine-grained complexity | Phân tích độ khó ở mức số mũ cụ thể |
| Truly subquadratic | Thời gian \(O(n^{2-\varepsilon})\) với một \(\varepsilon>0\) cố định |
| Size blow-up | Mức tăng kích thước khi quy dẫn |
| Reduction overhead | Chi phí tính toán của phép biến đổi |
| Conditional lower bound | Cận dưới suy ra khi một giả thuyết và các điều kiện quy dẫn đúng |
| Distributional reduction | Quy dẫn bảo toàn cấu trúc phân phối của đầu vào |
| Approximation-preserving reduction | Quy dẫn bảo toàn quan hệ chất lượng nghiệm xấp xỉ |

## 20. Bài tập tự kiểm tra

1. Phân biệt cận dưới vô điều kiện và cận dưới có điều kiện.
2. Nếu \(A\le_m^p B\) và \(B\in P\), ta suy ra điều gì về \(A\)?
3. Muốn chứng minh \(B\) NP-hard từ một bài toán NP-hard \(A\), cần hướng quy dẫn nào?
4. Vì sao đảo chiều quy dẫn có thể làm lập luận độ khó sai?
5. \(P\ne NP\) cho phép kết luận gì về bài toán NP-complete?
6. Vì sao \(P\ne NP\) không trực tiếp cho cận \(2^{\Omega(n)}\)?
7. ETH thường phát biểu theo tham số nào của công thức SAT?
8. SETH mạnh hơn ETH ở điểm nào?
9. 3SUM conjecture thường loại trừ loại thời gian nào?
10. Vì sao cần ghi word-RAM hay real-RAM khi phát biểu giả thuyết 3SUM?
11. Orthogonal Vectors hỏi điều gì về hai vector?
12. APSP là bài toán gì và giả thuyết fine-grained thường loại trừ mức thời gian nào?
13. Fine-grained reduction phải kiểm soát những chi phí nào?
14. Nếu kích thước đích là \(N=O(n^2)\), một thuật toán đích \(O(N^{2-\delta})\) tạo ra số mũ nào theo \(n\)?
15. Vì sao một overhead \(O(n^2)\) có thể phá hỏng lập luận muốn chứng minh cận dưới truly subquadratic?
16. Cận worst-case có tự động cho cận average-case không?
17. Cận cho thuật toán tất định có tự động loại trừ thuật toán ngẫu nhiên không?
18. Vì sao reduction cho bài toán quyết định chưa chắc bảo toàn tỷ lệ xấp xỉ?
19. Nêu một mẫu câu ghi rõ giả thuyết, phép quy dẫn và kết luận.
20. Khi đọc một bài báo về conditional lower bound, hãy nêu ít nhất năm điều kiện cần kiểm tra.

**Đáp án gợi ý**

1. Cận vô điều kiện được chứng minh trực tiếp trong mô hình; cận có điều kiện dựa vào giả thuyết độ khó và phép quy dẫn.
2. \(A\in P\).
3. \(A\le_m^p B\) hoặc một loại quy dẫn đủ mạnh được phát biểu rõ.
4. Quy dẫn \(B\to A\) không cho phép dùng thuật toán nhanh của \(B\) để giải \(A\).
5. Không có thuật toán tất định đa thức cho bài toán NP-complete.
6. \(P\ne NP\) chỉ loại trừ đa thức, không xác định một số mũ siêu đa thức cụ thể.
7. Số biến của công thức, theo dạng ETH phổ biến.
8. SETH yêu cầu không thể cải thiện số mũ của \(k\)-SAT xuống dưới \(1\) một lượng cố định khi \(k\) đủ lớn.
9. Không có \(O(n^{2-\varepsilon})\) cho một \(\varepsilon>0\) trong mô hình cụ thể.
10. Vì các phép toán được phép và chi phí của chúng khác nhau.
11. Có tồn tại một cặp vector mà tích vô hướng bằng 0 hay không.
12. Tìm khoảng cách ngắn nhất giữa mọi cặp đỉnh; giả thuyết phổ biến loại trừ \(O(n^{3-\varepsilon})\) trong mô hình phù hợp.
13. Kích thước đích, overhead, số lần gọi, tổng kích thước truy vấn và quan hệ tham số.
14. \(O(n^{4-2\delta})\), cộng overhead của phép quy dẫn.
15. Vì thuật toán nguồn không thể nhanh hơn overhead đã phải trả, dù thuật toán đích có nhanh.
16. Không. Cần giả thuyết và phép quy dẫn bảo toàn phân phối.
17. Không. Cần phiên bản giả thuyết bao phủ thuật toán ngẫu nhiên.
18. Vì cần bảo toàn giá trị nghiệm hoặc hệ số xấp xỉ, không chỉ đáp án có/không.
19. “Giả sử \(H\) đúng trong mô hình \(M\). Do phép quy dẫn \(A\to Q\) có kích thước \(N=...\), overhead \(=...\), nếu \(Q\) có thuật toán \(T_Q=...\) thì \(A\) có thuật toán vi phạm \(H\); do đó \(Q\) không có thuật toán thuộc lớp thời gian đó.”
20. Bài toán nguồn, phiên bản giả thuyết, mô hình, hướng quy dẫn, kích thước đích, overhead, số lần gọi, bảo đảm worst-case/average-case và tất định/ngẫu nhiên.

## 21. Ghi nhớ

Một cận dưới có điều kiện là hệ quả của giả thuyết độ khó và một phép quy dẫn đúng hướng, đủ hiệu quả. \(P\ne NP\) loại trừ thuật toán tất định đa thức cho bài toán NP-complete nếu giả thuyết đúng, nhưng không tự cung cấp một số mũ thời gian cụ thể. ETH và SETH cho các giả định mạnh hơn về thời gian mũ; 3SUM, OV và APSP thường được dùng để phân tích các cải thiện số mũ trong thuật toán đa thức.

Khi chuyển cận qua quy dẫn, phải tính kích thước đầu vào đích, overhead, số lần gọi và các bảo đảm được bảo toàn. Một phát biểu hoàn chỉnh luôn nêu giả thuyết, mô hình, loại thuật toán, tham số và kết luận có điều kiện. Không lược bỏ chữ “nếu” khi giả thuyết nguồn chưa được chứng minh.
