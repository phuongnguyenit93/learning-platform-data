# Đánh đổi thời gian và chất lượng theo tham số ε

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Nội dung còn bao gồm cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Sai số và xấp xỉ**. Nhiều bài toán tối ưu có thể rất tốn thời gian nếu yêu cầu nghiệm chính xác. Trong một số trường hợp, ta có thể chấp nhận một nghiệm gần tối ưu với sai số được kiểm soát để đổi lấy thời gian chạy hoặc bộ nhớ thấp hơn. Tham số ε (epsilon) biểu diễn mức sai lệch cho phép; khi ε nhỏ hơn, yêu cầu chất lượng nghiêm ngặt hơn và thuật toán thường cần nhiều công việc hơn.

Sự đánh đổi này phải được mô tả bằng bảo đảm toán học. Một thuật toán chạy nhanh nhưng không có cận sai số rõ ràng chưa phải là thuật toán xấp xỉ có bảo đảm. Ngược lại, một bảo đảm chất lượng tốt không có nhiều ý nghĩa vận hành nếu thời gian hoặc bộ nhớ tăng quá nhanh khi ε giảm.

Bài học xây dựng mô hình sai số cộng và sai số tương đối, định nghĩa tỷ lệ xấp xỉ cho bài toán tối thiểu hóa và tối đa hóa, phân biệt PTAS với FPTAS, và trình bày ví dụ quy hoạch động xấp xỉ cho bài toán ba lô. Ta cũng xem cách chọn ε theo ngân sách thời gian, kiểm soát sai số tích lũy và thiết kế benchmark để đánh giá đường cong chất lượng–thời gian.

## 1. Bài toán tối ưu và nghiệm tham chiếu

Một bài toán tối ưu có:
- Tập nghiệm khả thi \(\mathcal F(I)\) cho đầu vào I.
- Hàm mục tiêu \(g(x)\) đánh giá một nghiệm x.
- Mục tiêu tìm nghiệm khả thi tốt nhất theo hàm mục tiêu.

Với bài toán tối thiểu hóa:

\[
OPT(I)=\min_{x\in\mathcal F(I)}g(x)
\]

Với bài toán tối đa hóa:

\[
OPT(I)=\max_{x\in\mathcal F(I)}g(x)
\]

OPT là giá trị tối ưu. Thuật toán xấp xỉ trả về một nghiệm khả thi \(\hat x\) và giá trị \(ALG(I)=g(\hat x)\).

Điều kiện khả thi là thiết yếu. Một lời giải có giá trị mục tiêu rất tốt nhưng vi phạm ràng buộc không phải là nghiệm xấp xỉ hợp lệ, trừ khi bài toán định nghĩa rõ cả mức vi phạm ràng buộc.

### 1.1. Nghiệm chính xác và nghiệm xấp xỉ

Thuật toán chính xác bảo đảm:

\[
ALG(I)=OPT(I)
\]

Thuật toán xấp xỉ có thể trả về giá trị khác OPT nhưng phải thỏa một bảo đảm được công bố, ví dụ:

\[
ALG(I)\leq(1+\varepsilon)OPT(I)
\]

cho bài toán tối thiểu hóa, hoặc:

\[
ALG(I)\geq(1-\varepsilon)OPT(I)
\]

cho bài toán tối đa hóa.

Trong cả hai trường hợp, ε càng gần 0 thì nghiệm được yêu cầu càng gần tối ưu. Khi ε = 0, các bảo đảm trở thành yêu cầu tối ưu chính xác; một scheme xấp xỉ không nhất thiết có thuật toán hữu hạn hiệu quả tại ε = 0.

### 1.2. Vì sao cần nghiệm tham chiếu?

Để nói nghiệm lệch bao nhiêu, ta cần một chuẩn so sánh:
- OPT chính xác nếu có thể tính hoặc chứng minh.
- Cận dưới và cận trên đã được chứng minh.
- Một nghiệm tốt nhất đã biết, nếu chỉ dùng để đánh giá thực nghiệm.
- Một bộ dữ liệu nhỏ có thể giải chính xác để kiểm tra thuật toán.

Cần phân biệt bảo đảm lý thuyết với khoảng cách đo được so với nghiệm tốt nhất đã biết. Nếu chỉ so với một nghiệm tham chiếu chưa chắc tối ưu, ta chưa thể kết luận đó là sai số so với OPT.

## 2. Sai số cộng và sai số tương đối

Có hai cách phổ biến để mô tả chất lượng.

### 2.1. Sai số cộng

Sai số cộng của nghiệm là:

\[
E_{\mathrm{add}}=|ALG-OPT|
\]

Một thuật toán có bảo đảm sai số cộng δ nếu:

\[
|ALG-OPT|\leq\delta
\]

Trong bài toán tối thiểu hóa, vì nghiệm khả thi có giá trị không nhỏ hơn OPT, điều kiện thường viết:

\[
ALG\leq OPT+\delta
\]

Sai số cộng phù hợp khi đơn vị đo có ý nghĩa cố định, chẳng hạn:
- Sai lệch tọa độ không quá 1 mm.
- Sai số thời gian không quá 5 ms.
- Sai số tổng chi phí không quá 100 đơn vị tiền.
- Sai số số học tuyệt đối không vượt \(10^{-8}\).

Nhược điểm là cùng một δ có thể rất nghiêm ngặt với giá trị nhỏ nhưng lại quá lỏng với giá trị lớn.

### 2.2. Sai số tương đối

Với \(OPT>0\), sai số tương đối là:

\[
E_{\mathrm{rel}}=\frac{|ALG-OPT|}{OPT}
\]

Một bảo đảm sai số tương đối ε tương ứng với:

\[
|ALG-OPT|\leq\varepsilon OPT
\]

Đối với bài toán tối thiểu hóa:

\[
ALG\leq(1+\varepsilon)OPT
\]

Đối với bài toán tối đa hóa, nghiệm khả thi không vượt OPT, nên có thể yêu cầu:

\[
ALG\geq(1-\varepsilon)OPT
\]

Sai số tương đối hữu ích khi chất lượng cần được đánh giá theo quy mô giá trị tối ưu. Ví dụ, sai lệch 10 đơn vị có thể rất lớn nếu OPT = 20 nhưng nhỏ nếu OPT = 1.000.000.

### 2.3. Quy ước tỷ lệ xấp xỉ

Một số tài liệu dùng quy ước tỷ lệ cho cả hai loại bài toán:

- Tối thiểu hóa: \(ALG/OPT\leq\rho\).
- Tối đa hóa: \(OPT/ALG\leq\rho\).

Khi đó thuật toán là ρ-approximation. Với ρ = 1+ε, điều kiện tối đa hóa này cho \(ALG\geq OPT/(1+\varepsilon)\). Ta có:

\[
\frac{1}{1+\varepsilon}\geq1-\varepsilon
\quad\text{với }\varepsilon\geq0
\]

Vì vậy, bảo đảm \(ALG\geq(1-\varepsilon)OPT\) yếu hơn một chút so với \(ALG\geq OPT/(1+\varepsilon)\). Khi đọc hoặc công bố kết quả, cần nêu chính xác quy ước thay vì chỉ viết “tỷ lệ 1+ε”.

### 2.4. Trường hợp OPT bằng 0

Sai số tương đối không xác định khi OPT = 0. Một bảo đảm nhân với OPT cũng có thể trở nên quá yếu hoặc không phân biệt được nghiệm có giá trị 0 với nghiệm có giá trị dương.

Các cách xử lý:
- Dùng sai số cộng.
- Chuẩn hóa theo một cận trên hoặc thang đo dương khác của đầu vào.
- Tách riêng trường hợp OPT = 0 và chứng minh thuật toán xử lý chính xác trường hợp đó.

Không được chia cho OPT khi chưa chứng minh OPT dương.

## 3. Tham số ε điều khiển điều gì?

ε là tham số chất lượng được cung cấp cho thuật toán. Nó không phải kích thước đầu vào và cũng không mặc nhiên là xác suất.

Giả sử thời gian chạy có dạng:

\[
T(n,\varepsilon)
\]

trong đó n là kích thước mã hóa đầu vào. Một thiết kế xấp xỉ thường có các đặc điểm:
- ε nhỏ hơn cho phép sai số ít hơn.
- ε nhỏ hơn có thể làm tăng số trạng thái, số vòng lặp hoặc số lần tinh chỉnh.
- ε lớn hơn thường cho kết quả nhanh hơn nhưng bảo đảm chất lượng lỏng hơn.
- Thời gian và bộ nhớ có thể phụ thuộc vào \(1/\varepsilon\), \(\log(1/\varepsilon)\), hoặc một hàm khác của ε.

Không có quy luật chung rằng mọi thuật toán đều có thời gian tỷ lệ \(1/\varepsilon\). Phải suy ra phụ thuộc ε từ cấu trúc thuật toán.

### 3.1. Ví dụ về quan hệ thời gian–chất lượng

Giả sử một phương pháp có:

\[
T(n,\varepsilon)=O\left(\frac{n^2}{\varepsilon}\right)
\]

Khi giữ n cố định:
- Giảm ε từ 0,1 xuống 0,01 làm hệ số \(1/\varepsilon\) tăng 10 lần.
- Giảm ε từ 0,01 xuống 0,001 lại tăng thêm 10 lần.

Đây chỉ là ví dụ về một dạng phụ thuộc. Một thuật toán khác có thể có thời gian \(O(n\log(1/\varepsilon))\), còn thuật toán khác nữa có thể có số mũ của n phụ thuộc ε.

### 3.2. ε phải được biểu diễn như một đầu vào

Trong phân tích độ phức tạp, ε thường là số hữu tỷ dương được truyền vào thuật toán. Nếu ε = a/b, kích thước mã hóa của a và b cũng có thể ảnh hưởng đến mô hình tính toán.

Đối với FPTAS, định nghĩa chuẩn yêu cầu thời gian đa thức theo n và \(1/\varepsilon\). Điều này mạnh hơn việc chỉ nói thời gian đa thức theo độ dài bit của biểu diễn ε.

Khi ε được nhập dưới dạng số thực dấu phẩy động, cài đặt phải xử lý sai số biểu diễn và làm tròn. Bảo đảm lý thuyết thường giả định các phép so sánh hoặc số học tham số được thực hiện đủ chính xác theo mô hình đã nêu.

### 3.3. Chọn ε theo ngân sách

Nếu có ngân sách thời gian D, ta muốn chọn ε nhỏ nhất sao cho:

\[
T(n,\varepsilon)\leq D
\]

Nếu thời gian tăng khi ε giảm, có thể tìm ε bằng thử nghiệm, phân tích công thức hoặc tìm kiếm nhị phân trên các giá trị ε khả thi. Cần chừa dự phòng cho cấp phát, I/O và biến động phần cứng.

Không nên chọn ε chỉ theo cảm giác. Cần liên hệ nó với đơn vị sai số, yêu cầu nghiệp vụ hoặc mức chất lượng có thể kiểm chứng.

## 4. Approximation scheme: PTAS và FPTAS

Một thuật toán xấp xỉ có tham số ε có thể cung cấp một nghiệm gần tối ưu cho mọi mức sai số được yêu cầu. Một lớp quan trọng là approximation scheme.

### 4.1. Polynomial-Time Approximation Scheme (PTAS)

Một PTAS là một họ thuật toán có tham số ε > 0 sao cho:
- Với mỗi ε cố định, thuật toán trả về nghiệm có bảo đảm xấp xỉ mong muốn.
- Thời gian chạy là đa thức theo kích thước đầu vào n khi ε được giữ cố định.

Số mũ của đa thức có thể phụ thuộc ε. Ví dụ, thời gian có thể có dạng:

\[
T(n,\varepsilon)=n^{O(1/\varepsilon)}
\]

Đây là một dạng minh họa thường gặp, không phải công thức bắt buộc của mọi PTAS.

Nếu ε = 0,1 là hằng số, thuật toán vẫn là đa thức theo n. Nhưng nếu ε giảm theo n, chẳng hạn ε = 1/n, số mũ có thể tăng theo n và thời gian không còn là đa thức theo n.

### 4.2. Fully Polynomial-Time Approximation Scheme (FPTAS)

Một FPTAS là PTAS có thời gian chạy đa thức đồng thời theo:
- Kích thước đầu vào n.
- \(1/\varepsilon\).

Nói cách khác, tồn tại đa thức p sao cho:

\[
T(n,\varepsilon)\leq p(n,1/\varepsilon)
\]

Ví dụ dạng:

\[
T(n,\varepsilon)=O\left(\frac{n^3}{\varepsilon}\right)
\]

là đa thức theo n và \(1/\varepsilon\).

FPTAS cho phép giảm ε theo một mức được kiểm soát mà vẫn duy trì bảo đảm đa thức theo độ chính xác yêu cầu. Tuy nhiên, nếu ε cực nhỏ, giá trị \(1/\varepsilon\) vẫn có thể rất lớn và thuật toán vẫn tốn kém trên thực tế.

### 4.3. PTAS và FPTAS khác nhau ở đâu?

| Tiêu chí | PTAS | FPTAS |
|---|---|---|
| Bảo đảm xấp xỉ | Có, theo ε | Có, theo ε |
| Thời gian với ε cố định | Đa thức theo n | Đa thức theo n |
| Phụ thuộc \(1/\varepsilon\) | Có thể không đa thức | Bắt buộc đa thức |
| Số mũ của n | Có thể phụ thuộc ε | Không cần tăng theo ε trong một đa thức chung theo n và 1/ε |
| Khi ε rất nhỏ | Có thể trở nên rất chậm | Có cận đa thức theo 1/ε, nhưng vẫn có thể lớn |

Mọi FPTAS đều là PTAS, nhưng không phải mọi PTAS đều là FPTAS.

### 4.4. Phân biệt với thuật toán xấp xỉ có tỷ lệ cố định

Một thuật toán 2-approximation luôn bảo đảm tỷ lệ không quá 2, nhưng không nhận ε để điều khiển chất lượng. Nó không tự động là PTAS.

Một PTAS có thể đạt tỷ lệ \(1+\varepsilon\) cho bài toán tối thiểu hóa với mọi ε dương cố định. Khi ε được đặt nhỏ tùy ý, chất lượng tiến gần tối ưu nhưng thời gian có thể tăng theo cách phụ thuộc ε.

### 4.5. Phân biệt với thuật toán tham số hóa

Trong phân tích tham số hóa, một tham số k có thể mô tả độ khó cấu trúc của đầu vào, và thời gian thường được xét dạng \(f(k)n^{O(1)}\). Trong FPTAS, \(1/\varepsilon\) điều khiển độ chính xác và thời gian đa thức theo tham số này.

Hai khái niệm có thể cùng xuất hiện trong một thuật toán nhưng không đồng nghĩa. Một thuật toán FPT theo \(1/\varepsilon\) chưa chắc là FPTAS nếu thời gian không phải đa thức theo \(1/\varepsilon\).

## 5. Ví dụ FPTAS: bài toán ba lô 0–1

Bài toán ba lô 0–1 có n vật phẩm. Vật phẩm i có trọng lượng w_i và lợi nhuận p_i. Ba lô có sức chứa W. Mỗi vật phẩm được chọn tối đa một lần.

Mục tiêu:

\[
\max\sum_{i=1}^{n}p_ix_i
\]

với:

\[
\sum_{i=1}^{n}w_ix_i\leq W,\qquad x_i\in\{0,1\}
\]

Quy hoạch động chính xác theo tổng lợi nhuận có thể tốn thời gian phụ thuộc vào độ lớn các p_i. Nếu lợi nhuận được mã hóa nhị phân và có giá trị rất lớn, số trạng thái theo tổng lợi nhuận có thể rất lớn so với số bit của đầu vào.

FPTAS giải quyết vấn đề bằng cách làm tròn lợi nhuận xuống một đơn vị tỷ lệ K. Số trạng thái được kiểm soát theo n và 1/ε thay vì theo giá trị lợi nhuận gốc.

### 5.1. Chuẩn bị đầu vào

Loại các vật phẩm có trọng lượng lớn hơn W vì chúng không thể được chọn. Gọi:

\[
P_{\max}=\max_i p_i
\]

trên các vật phẩm còn lại có trọng lượng không vượt W.

Nếu không có vật phẩm khả thi có lợi nhuận dương, OPT = 0 và tập rỗng là nghiệm tối ưu. Ta xét trường hợp P_max > 0.

Chọn tham số:

\[
0<\varepsilon<1
\]

và hệ số làm tròn:

\[
\boxed{K=\frac{\varepsilon P_{\max}}{n}}
\]

Lợi nhuận đã co giãn của vật phẩm i:

\[
p'_i=\left\lfloor\frac{p_i}{K}\right\rfloor
\]

Vì \(p_i\leq P_{\max}\), mỗi \(p'_i\) không vượt n/ε. Tổng lợi nhuận đã co giãn của mọi vật phẩm không vượt:

\[
\sum_i p'_i\leq\frac{n^2}{\varepsilon}
\]

Đây là giới hạn kích thước trục trạng thái của quy hoạch động.

### 5.2. Quy hoạch động theo lợi nhuận đã co giãn

Đặt:

\[
DP[i,v]
\]

là trọng lượng nhỏ nhất có thể đạt được khi chọn trong i vật phẩm đầu tiên với tổng lợi nhuận đã co giãn đúng bằng v. Nếu không thể đạt v, đặt trạng thái là vô cùng.

Khởi tạo:

\[
DP[0,0]=0
\]

và:

\[
DP[0,v]=+\infty\quad(v>0)
\]

Với vật phẩm i:

\[
DP[i,v]=
\min\left(
DP[i-1,v],
DP[i-1,v-p'_i]+w_i
\right)
\]

nếu \(v\geq p'_i\); nếu không, chỉ có lựa chọn không lấy vật phẩm i.

Sau khi xử lý hết n vật phẩm, chọn v lớn nhất sao cho:

\[
DP[n,v]\leq W
\]

và truy vết các quyết định để thu được tập vật phẩm.

Mã giả:

~~~text
KNAPSACK-FPTAS(items, W, epsilon):
    remove items with weight > W
    if no feasible item has positive profit:
        return empty set

    Pmax = maximum feasible profit
    K = epsilon * Pmax / n

    for each item i:
        scaled_profit[i] = floor(profit[i] / K)

    Vmax = sum(scaled_profit)

    dp[0..Vmax] = infinity
    dp[0] = 0
    parent = structure for reconstruction

    for each item i:
        update dp in descending profit order
        record choices needed for reconstruction

    v = largest index with dp[v] <= W
    return reconstructed feasible set
~~~

Khi dùng mảng một chiều, cập nhật v theo thứ tự giảm dần để một vật phẩm không bị sử dụng nhiều lần trong cùng một lượt. Nếu cần truy vết, phải lưu quyết định hoặc dùng kỹ thuật phục hồi phù hợp; chỉ giữ mảng DP một chiều có thể không đủ thông tin để dựng nghiệm.

### 5.3. Phân tích thời gian và bộ nhớ

Tổng lợi nhuận đã co giãn tối đa là O(n²/ε). Quy hoạch động xử lý n vật phẩm và tối đa O(n²/ε) trạng thái mỗi vật phẩm:

\[
\boxed{T(n,\varepsilon)=O\left(\frac{n^3}{\varepsilon}\right)}
\]

Nếu lưu toàn bộ bảng để truy vết, số trạng thái là O(n³/ε) ô. Nếu dùng một mảng DP một chiều, bộ nhớ giá trị là O(n²/ε) ô, cộng thêm cấu trúc phục hồi nghiệm nếu cần.

Các cận trên đếm phép toán số học trên trọng lượng và lợi nhuận đã co giãn. Trong mô hình bit, phép cộng và so sánh các trọng lượng nhị phân còn có chi phí theo số bit của chúng; hệ số đa thức theo độ dài mã hóa đầu vào vẫn được giữ.

Thời gian đa thức theo n và 1/ε, nên đây là một FPTAS.

### 5.4. Chứng minh bảo đảm chất lượng

Với mỗi vật phẩm:

\[
Kp'_i\leq p_i<K(p'_i+1)
\]

Do đó, lợi nhuận thật bị giảm khi làm tròn xuống ít hơn K cho mỗi vật phẩm.

Gọi S* là tập tối ưu và S là tập mà quy hoạch động chọn. Thuật toán tối đa hóa tổng lợi nhuận đã co giãn, nên:

\[
\sum_{i\in S}p'_i
\geq
\sum_{i\in S^*}p'_i
\]

Nhân hai vế với K và dùng \(Kp'_i\leq p_i\):

\[
\sum_{i\in S}p_i
\geq K\sum_{i\in S}p'_i
\geq K\sum_{i\in S^*}p'_i
\]

Mặt khác, vì mỗi vật phẩm bị làm tròn xuống ít hơn K và S* có không quá n vật phẩm:

\[
K\sum_{i\in S^*}p'_i
>
OPT-nK
\]

Thay \(K=\varepsilon P_{\max}/n\):

\[
\sum_{i\in S}p_i
>
OPT-\varepsilon P_{\max}
\]

Mỗi vật phẩm còn lại đều khả thi riêng lẻ, vì vậy lợi nhuận lớn nhất P_max không vượt OPT:

\[
P_{\max}\leq OPT
\]

Suy ra:

\[
\boxed{
\sum_{i\in S}p_i
\geq(1-\varepsilon)OPT
}
\]

Tập S vẫn thỏa sức chứa W vì DP chỉ chọn trạng thái có trọng lượng không vượt W. Như vậy thuật toán vừa khả thi vừa có bảo đảm lợi nhuận ít nhất (1−ε)OPT.

### 5.5. Ý nghĩa của phép co giãn

Thuật toán không làm tròn trọng lượng để bỏ qua ràng buộc sức chứa; nó làm tròn lợi nhuận để giảm số mức giá trị cần xét. Mỗi vật phẩm chỉ mất ít hơn K lợi nhuận trong mô hình làm tròn. Tổng mất mát tối đa được chặn bởi nK = εP_max ≤ εOPT.

Đây là khuôn mẫu phổ biến của FPTAS:
1. Chọn một đơn vị làm tròn tỷ lệ với ε.
2. Chứng minh sai số của mỗi thành phần bị chặn.
3. Cộng sai số qua tối đa n thành phần.
4. Chọn tham số sao cho tổng sai số không vượt εOPT.
5. Chứng minh miền trạng thái sau co giãn có kích thước đa thức theo n và 1/ε.

## 6. Các cách tạo đánh đổi thời gian–chất lượng

Không phải mọi thuật toán xấp xỉ đều dùng quy hoạch động hoặc làm tròn giá trị. Có nhiều cơ chế để điều khiển ε.

### 6.1. Làm tròn hoặc lượng tử hóa

Ta thay các giá trị liên tục hoặc số nguyên lớn bằng các mức rời rạc. Bước lượng tử càng nhỏ thì sai số biểu diễn càng thấp nhưng số mức cần xử lý càng nhiều.

Ví dụ, nếu một giá trị trong đoạn [0,R] được làm tròn xuống theo bước Δ, sai số của một giá trị nhỏ hơn Δ. Nếu tổng hợp n giá trị, sai số tổng có thể nhỏ hơn nΔ. Để bảo đảm sai số cộng không vượt δ, có thể chọn:

\[
\Delta\leq\frac{\delta}{n}
\]

Nếu muốn sai số tương đối không vượt ε so với OPT dương, cần liên hệ Δ với một cận dưới hoặc cận trên phù hợp của OPT. Không thể tự động đặt Δ = ε khi chưa xét đơn vị và số lượng thành phần.

### 6.2. Giới hạn số vòng lặp

Một thuật toán lặp có thể dừng khi sai số ước lượng nhỏ hơn ε. Nếu sai số giảm theo cấp số nhân:

\[
E_k\leq Cq^k,\qquad0<q<1
\]

muốn \(E_k\leq\varepsilon\) cần:

\[
k\geq
\frac{\ln(C/\varepsilon)}{\ln(1/q)}
\]

Do đó số vòng lặp là O(log(1/ε)) khi C và q là hằng số phù hợp.

Nếu sai số chỉ giảm theo 1/k, cần k = O(1/ε) vòng. Nếu giảm theo 1/√k, cần k = O(1/ε²). Phụ thuộc thời gian vào ε được quyết định bởi tốc độ hội tụ, không phải chỉ bởi việc thuật toán có tham số ε.

### 6.3. Rút gọn không gian tìm kiếm

Một thuật toán có thể chia miền nghiệm thành các ô, chỉ giữ đại diện của mỗi vùng hoặc bỏ qua những vùng không thể chứa nghiệm tốt hơn ngưỡng hiện tại. ε điều khiển độ mịn của phân hoạch.

Ô càng nhỏ thì xấp xỉ càng chính xác nhưng số ô tăng. Nếu chia mỗi chiều thành O(1/ε) phần và có d chiều, số ô có thể tăng thành O((1/ε)^d). Khi d lớn, phương pháp có thể mắc lời nguyền số chiều.

### 6.4. Lấy mẫu

Một thuật toán thống kê có thể lấy mẫu ít hơn để giảm thời gian, đổi lại khoảng tin cậy rộng hơn. Tuy nhiên, tham số ε khi đó thường đi cùng xác suất thất bại δ.

Cần phân biệt:
- ε: độ chính xác hoặc sai số được cho phép.
- δ: xác suất kết quả vi phạm bảo đảm.

Ví dụ, một thuật toán có thể bảo đảm sai số tương đối không quá ε với xác suất ít nhất 1−δ. Độ phức tạp thường phụ thuộc cả \(1/\varepsilon\) và \(\log(1/\delta)\), nhưng công thức cụ thể phụ thuộc phương pháp lấy mẫu và giả định phân bố.

### 6.5. Tiền xử lý và cấu trúc dữ liệu

Một chỉ mục hoặc cấu trúc dữ liệu gần đúng có thể được xây nhanh hơn cấu trúc chính xác, hoặc dùng ít bộ nhớ hơn. ε có thể điều khiển:
- Số bucket hoặc mức phân giải.
- Kích thước bảng.
- Sai số của bộ lọc xác suất.
- Số điểm đại diện.
- Độ chính xác của truy vấn gần đúng.

Phải xác định riêng sai số truy vấn, xác suất false positive/false negative và chi phí xây dựng. Một bộ lọc có false positive không nhất thiết là nghiệm xấp xỉ của hàm mục tiêu.

## 7. Sai số tích lũy qua nhiều bước

Một thuật toán có thể thực hiện nhiều phép xấp xỉ liên tiếp. Khi đó, sai số cuối cùng không nhất thiết bằng sai số của một bước.

### 7.1. Cộng sai số tuyệt đối

Giả sử một chuỗi phép tính tạo ra các sai số cộng có độ lớn lần lượt không vượt δ₁, δ₂, ..., δ_k. Theo bất đẳng thức tam giác, sai số cuối cùng không vượt:

\[
E_{\mathrm{total}}\leq\sum_{i=1}^{k}\delta_i
\]

Nếu muốn tổng sai số không vượt δ, có thể phân bổ ngân sách sao cho:

\[
\sum_{i=1}^{k}\delta_i\leq\delta
\]

Cách đơn giản là chọn δ_i = δ/k cho mọi bước. Nếu các bước có mức nhạy khác nhau, có thể phân bổ ngân sách không đều để giảm tổng thời gian.

### 7.2. Nhân sai số tương đối

Nếu mỗi bước có thể làm giá trị tăng tối đa một hệ số \(1+\varepsilon_i\), thì sau k bước:

\[
\frac{ALG}{OPT}
\leq\prod_{i=1}^{k}(1+\varepsilon_i)
\]

Không thể chỉ cộng các ε_i mà không kiểm tra tích. Để bảo đảm sai số tổng không vượt ε, có thể chọn:

\[
\varepsilon_i=(1+\varepsilon)^{1/k}-1
\]

Khi đó tích các hệ số đúng bằng 1+ε.

Với ε nhỏ, giá trị gần đúng \(\varepsilon_i\approx\varepsilon/k\) có thể hữu ích, nhưng bảo đảm chính xác nên dựa trên tích hoặc một bất đẳng thức đã chứng minh.

### 7.3. Sai số giảm theo phép co và khuếch đại

Một phép biến đổi có thể giảm sai số trước đó hoặc khuếch đại nó. Nếu hàm F có tính Lipschitz với hằng số L:

\[
|F(x)-F(y)|\leq L|x-y|
\]

thì sai số đầu vào δ được biến đổi thành sai số không vượt Lδ ở đầu ra. Nếu L < 1, sai số giảm; nếu L > 1, sai số có thể tăng.

Khi thiết kế chuỗi thuật toán xấp xỉ, cần phân tích độ nhạy của từng bước thay vì giả định mọi sai số giữ nguyên kích thước.

### 7.4. Ví dụ ngân sách sai số

Một pipeline có 4 bước, mỗi bước tạo sai số cộng tối đa 0,002. Sai số tổng theo cận tam giác không vượt:

\[
4\cdot0,002=0,008
\]

Nếu yêu cầu cuối cùng là 0,01, ngân sách này đáp ứng yêu cầu và còn dự phòng 0,002 cho sai số đo hoặc làm tròn khác.

Nếu mỗi bước thay vào đó có sai số nhân 1,002, hệ số tổng là:

\[
(1,002)^4\approx1,008024
\]

Sai số tương đối tổng khoảng 0,8024%, không phải đúng 0,8%. Sự khác biệt nhỏ ở đây nhưng có thể đáng kể khi có rất nhiều bước.

## 8. Dừng sớm bằng cận trên và cận dưới

Một cách thực tế để kiểm soát thời gian là duy trì cận trên và cận dưới của giá trị tối ưu. Khi khoảng cách giữa chúng đủ nhỏ, thuật toán có thể dừng với một chứng nhận chất lượng.

### 8.1. Bài toán tối thiểu hóa

Giả sử:
- L là cận dưới đã chứng minh: \(L\leq OPT\).
- U là giá trị của một nghiệm khả thi: \(OPT\leq U\).

Nếu:

\[
U\leq(1+\varepsilon)L
\]

thì:

\[
U\leq(1+\varepsilon)OPT
\]

Vì OPT ≥ L, nghiệm có giá trị U đạt bảo đảm xấp xỉ 1+ε.

Đây là tiêu chí dừng có chứng nhận. Nó không cần biết OPT chính xác.

### 8.2. Bài toán tối đa hóa

Giả sử:
- L là giá trị của một nghiệm khả thi: \(L\leq OPT\).
- U là cận trên đã chứng minh: \(OPT\leq U\).

Nếu:

\[
L\geq(1-\varepsilon)U
\]

thì vì U ≥ OPT:

\[
L\geq(1-\varepsilon)OPT
\]

Do đó nghiệm hiện tại đạt bảo đảm tối thiểu hóa sai số tương đối theo quy ước maximization đã nêu.

### 8.3. Khoảng cách cộng

Nếu yêu cầu sai số cộng δ, với bài toán tối thiểu hóa chỉ cần:

\[
U-L\leq\delta
\]

Với bài toán tối đa hóa, cũng dùng khoảng cách giữa cận trên U và nghiệm khả thi L:

\[
U-L\leq\delta
\]

Khi đó giá trị tối ưu nằm trong đoạn [L,U], nên nghiệm hiện tại cách OPT không quá δ.

### 8.4. Ứng dụng trong branch-and-bound và tìm kiếm lặp

Branch-and-bound duy trì nghiệm tốt nhất đã tìm được và cận cho các nhánh chưa xét. Nếu khoảng cách giữa cận và nghiệm hiện tại nhỏ hơn ngưỡng ε, thuật toán có thể dừng sớm với bảo đảm chất lượng.

Một thuật toán lặp cũng có thể duy trì:
- U_k: cận trên tại vòng lặp k.
- L_k: cận dưới tại vòng lặp k.
- Gap_k: khoảng cách hoặc tỷ lệ giữa hai cận.

Khi Gap_k đạt yêu cầu, thuật toán dừng. Nếu không có cận đúng, một tiêu chí như “hai lần lặp liên tiếp thay đổi rất ít” chỉ là heuristic và không chứng minh sai số toàn cục.

### 8.5. ε và giới hạn thời gian

Nếu thuật toán có thể dừng tại bất kỳ thời điểm nào và luôn duy trì một nghiệm khả thi cùng cận hợp lệ, nó có thể trả về kết quả tốt nhất hiện tại khi hết ngân sách thời gian. Đây là tính chất hữu ích của anytime algorithm.

Cần ghi chất lượng được chứng nhận tại thời điểm dừng, không chỉ số vòng lặp đã chạy.

## 9. Sai số thuật toán và sai số số học dấu phẩy động

Hai loại sai số thường xuất hiện cùng lúc nhưng có nguyên nhân khác nhau.

### 9.1. Sai số xấp xỉ của thuật toán

Đây là sai lệch có chủ ý do thuật toán bỏ qua một phần không gian nghiệm, làm tròn giá trị, lấy mẫu hoặc dừng sớm. Tham số ε thường điều khiển loại sai số này.

Ví dụ, FPTAS cho ba lô làm tròn lợi nhuận xuống để giảm số trạng thái, sau đó chứng minh lợi nhuận thu được ít nhất (1−ε)OPT.

### 9.2. Sai số số học

Máy tính thường biểu diễn số thực bằng một số bit hữu hạn. Nhiều số thập phân không có biểu diễn nhị phân hữu hạn; phép cộng, nhân và chia có thể làm tròn.

Sai số số học phụ thuộc:
- Độ chính xác của kiểu số.
- Thứ tự phép tính.
- Điều kiện kém của bài toán.
- Số lượng phép toán.
- Tràn, underflow và cancellation.

Một thuật toán chính xác về mặt toán học nhưng cài đặt bằng số thực có thể tạo sai số số học. Ngược lại, một thuật toán xấp xỉ có bảo đảm lý thuyết vẫn có thể bị phá vỡ nếu cài đặt số học không đủ chính xác để duy trì các bất đẳng thức trong chứng minh.

### 9.3. Ngân sách sai số tổng

Có thể tách sai số tổng thành các thành phần:

\[
E_{\mathrm{total}}
\leq E_{\mathrm{algorithm}}
+E_{\mathrm{rounding}}
+E_{\mathrm{measurement}}
\]

Đây là một cận cộng đơn giản khi các thành phần cùng được đo trên một thang sai số và có thể áp dụng bất đẳng thức tam giác. Với sai số tương đối hoặc phép biến đổi phi tuyến, cần dùng phép phân tích lan truyền phù hợp.

Nếu yêu cầu tổng sai số không vượt ε, phải phân bổ ngân sách cho thuật toán, số học và đo lường. Không thể dùng toàn bộ ε cho thuật toán rồi bỏ qua sai số làm tròn.

### 9.4. Số học khoảng và tính chứng nhận

Số học khoảng biểu diễn một giá trị bằng đoạn [L,U] được bảo đảm chứa giá trị thật. Nếu mọi phép toán được làm tròn hướng ra ngoài, đoạn đầu ra vẫn chứa kết quả toán học.

Có thể dùng khoảng để tạo cận trên và dưới cho nghiệm, kiểm tra tiêu chí dừng và chứng minh sai số. Đổi lại, phép toán khoảng có thể rộng dần sau nhiều bước; cần thiết kế để hạn chế sự phình rộng của khoảng.

### 9.5. Kiểm tra điều kiện biên

Khi ε rất nhỏ, các biểu thức như 1/ε hoặc εP_max/n có thể gặp vấn đề biểu diễn:
- ε bị làm tròn thành 0.
- K quá nhỏ hoặc quá lớn.
- Tổng trạng thái vượt giới hạn kiểu số.
- Phép so sánh gần ngưỡng cho kết quả không ổn định.

Cài đặt nên kiểm tra miền ε, dùng số học đủ rộng và tránh chuyển đổi kiểu làm mất bảo đảm.

## 10. Thiết kế benchmark cho đường cong chất lượng–thời gian

Một benchmark xấp xỉ không nên chỉ báo cáo thời gian chạy. Cần đo đồng thời thời gian, bộ nhớ và chất lượng nghiệm.

### 10.1. Thử nhiều mức ε

Chọn một dãy giá trị, chẳng hạn:

\[
\varepsilon\in\{0,5;\ 0,2;\ 0,1;\ 0,05;\ 0,02\}
\]

Với mỗi ε:
- Chạy trên cùng một tập đầu vào.
- Ghi thời gian và bộ nhớ.
- Kiểm tra nghiệm có khả thi không.
- Đo sai số so với OPT hoặc cận tham chiếu đáng tin cậy.
- Kiểm tra bảo đảm lý thuyết có được đáp ứng.

Không cần chọn các giá trị cách đều. Có thể dùng thang logarit để quan sát hành vi khi ε rất nhỏ.

### 10.2. Chọn bộ dữ liệu

Bộ dữ liệu cần bao gồm:
- Kích thước n nhỏ, vừa và lớn.
- Trường hợp cấu trúc dễ và khó đối với thuật toán.
- Giá trị mục tiêu gần 0 nếu bài toán cho phép.
- Trường hợp nhiều nghiệm tối ưu hoặc nghiệm gần tối ưu.
- Trường hợp cận lý thuyết có thể lỏng.
- Đầu vào tổng hợp và đầu vào gần workload thực tế.

Nếu có thể giải chính xác các đầu vào nhỏ, dùng chúng để đo sai số thực. Với đầu vào lớn, có thể dùng cận trên/dưới hoặc nghiệm tốt nhất đã biết, nhưng phải ghi rõ đó không nhất thiết là OPT.

### 10.3. Đo thời gian và chất lượng

Mỗi lần chạy nên ghi:
- n và kích thước mã hóa đầu vào.
- ε được yêu cầu.
- Thời gian tổng và thời gian từng pha.
- Bộ nhớ đỉnh và số trạng thái.
- Giá trị mục tiêu ALG.
- OPT hoặc cận tham chiếu.
- Sai số cộng, sai số tương đối hoặc tỷ lệ xấp xỉ.
- Seed nếu thuật toán có ngẫu nhiên.
- Trạng thái khả thi và có chứng nhận hay không.

Chạy lặp nhiều lần nếu có tính ngẫu nhiên hoặc biến động hệ thống. Báo cáo trung vị, phân vị và khoảng biến thiên thay vì chỉ chọn lần chạy nhanh nhất.

### 10.4. Vẽ đường cong Pareto

Mỗi cấu hình ε tạo ra một điểm:

\[
(\text{thời gian},\text{sai số})
\]

Một cấu hình bị trội nếu tồn tại cấu hình khác vừa chạy nhanh hơn vừa có sai số không lớn hơn. Các điểm không bị trội tạo thành đường biên Pareto.

Đường cong này giúp người dùng chọn một cấu hình theo ngân sách thực tế. Nếu có thêm bộ nhớ hoặc năng lượng, có thể mở rộng thành nhiều chiều đánh giá.

### 10.5. Không dùng một ε để kết luận toàn bộ thuật toán

Một thuật toán có thể có hiệu năng tốt ở ε = 0,1 nhưng tăng thời gian rất mạnh ở ε = 0,001. Cần đo nhiều mức để xác nhận phụ thuộc ε, đặc biệt nếu mục tiêu là sử dụng FPTAS ở mức chính xác cao.

Benchmark không chứng minh bảo đảm xấp xỉ cho mọi đầu vào. Bảo đảm đó phải đến từ chứng minh; benchmark chỉ kiểm tra hành vi thực tế và chất lượng trên workload đã chọn.

## 11. Cách chọn ε theo yêu cầu ứng dụng

### 11.1. Bắt đầu từ đơn vị chất lượng

Hãy hỏi sai số nào có ý nghĩa đối với người dùng:
- Chi phí tối đa được phép vượt OPT bao nhiêu phần trăm?
- Lợi nhuận tối thiểu cần đạt bao nhiêu phần trăm OPT?
- Sai số khoảng cách tuyệt đối có thể chấp nhận là bao nhiêu?
- Sai số xác suất hoặc mức tin cậy cần đạt là bao nhiêu?

Nếu yêu cầu là sai số tương đối 2%, có thể đặt ε = 0,02 theo quy ước đã chọn. Nếu yêu cầu là sai số tuyệt đối 0,5 đơn vị, cần dùng δ = 0,5 hoặc chuyển đổi sang ε bằng một cận tham chiếu hợp lệ.

### 11.2. Tính chi phí trước khi chạy

Nếu thời gian được chặn bởi:

\[
T(n,\varepsilon)=O(n^3/\varepsilon)
\]

thì giảm ε 10 lần làm phần phụ thuộc ε tăng 10 lần. Nếu thời gian là \(O(n^{1/\varepsilon})\), giảm ε có thể làm số mũ tăng rất mạnh.

Phải đọc đúng biểu thức thời gian thay vì cho rằng mọi PTAS/FPTAS có cùng độ nhạy.

### 11.3. Chọn ε thích nghi

Một hệ thống có thể bắt đầu với ε lớn để có kết quả nhanh, sau đó giảm dần ε nếu còn ngân sách. Mỗi lần cải thiện cần giữ lại nghiệm khả thi tốt nhất trước đó.

Quy trình này hữu ích với anytime algorithm:
1. Tạo một nghiệm khả thi nhanh.
2. Cải thiện chất lượng theo từng vòng.
3. Cập nhật cận trên/dưới.
4. Dừng khi đạt ε hoặc hết ngân sách.
5. Trả về nghiệm tốt nhất cùng chứng nhận hiện có.

Nếu mỗi vòng không bảo đảm cải thiện đơn điệu, cần lưu nghiệm tốt nhất đã thấy và không ghi nhận một vòng kém hơn là kết quả cuối.

### 11.4. Chọn ε khác nhau cho các thành phần

Một pipeline có thể dành sai số khác nhau cho từng bước. Bước nhạy với sai số được cấp ngân sách nhỏ hơn; bước ít nhạy có thể dùng ε lớn hơn để tiết kiệm thời gian.

Việc phân bổ cần dựa trên phân tích lan truyền sai số. Chọn ε_i giống nhau cho mọi bước chỉ là phương án đơn giản, không phải lúc nào cũng tối ưu.

### 11.5. Bảo đảm và yêu cầu nghiệp vụ

Một bảo đảm lý thuyết có thể chưa đủ cho ứng dụng. Ví dụ, một lời giải có lợi nhuận ít nhất 99% OPT vẫn có thể vi phạm ràng buộc an toàn hoặc deadline. Tính khả thi, giới hạn tài nguyên và điều kiện vận hành phải được kiểm tra độc lập với tỷ lệ xấp xỉ.

## 12. Những lỗi thường gặp

**Nhầm sai số cộng với sai số tương đối.** Một ngưỡng δ cố định và một tỷ lệ ε theo OPT có ý nghĩa khác nhau.

**Không định nghĩa chiều tối ưu.** Với minimization, nghiệm khả thi có giá trị không nhỏ hơn OPT; với maximization, nó không lớn hơn OPT. Công thức bảo đảm phải đúng chiều.

**Chia cho OPT khi OPT có thể bằng 0.** Cần dùng sai số cộng hoặc tách riêng trường hợp OPT = 0.

**Cho rằng ε là xác suất.** ε thường biểu diễn mức sai số; xác suất thất bại thường dùng một tham số khác như δ.

**Nói PTAS có thời gian đa thức đồng thời theo n và 1/ε.** Đó là điều kiện mạnh hơn của FPTAS. Với PTAS, số mũ đa thức theo n có thể phụ thuộc ε.

**Cho rằng mọi FPTAS đều nhanh khi ε rất nhỏ.** Thời gian đa thức theo 1/ε vẫn có thể lớn nếu 1/ε có giá trị rất cao.

**Không chứng minh nghiệm vẫn khả thi.** Một nghiệm gần giá trị tối ưu nhưng vi phạm ràng buộc không phải nghiệm xấp xỉ hợp lệ.

**Bỏ qua số lượng thành phần khi làm tròn.** Sai số nhỏ hơn K trên mỗi vật phẩm có thể cộng thành nK trên toàn nghiệm.

**Cộng sai số tương đối như sai số tuyệt đối.** Sai số nhân qua nhiều bước phải được phân tích bằng tích các hệ số hoặc cận phù hợp.

**Dùng tiêu chí dừng không có chứng nhận.** Hai vòng lặp gần nhau không tự chứng minh nghiệm gần tối ưu.

**Bỏ qua sai số dấu phẩy động.** Bảo đảm thuật toán và sai số số học là hai thành phần riêng cần được kiểm soát.

**Đánh giá chất lượng chỉ bằng một nghiệm tham chiếu chưa tối ưu.** Kết quả đo không chứng minh sai số so với OPT nếu tham chiếu không phải nghiệm tối ưu hoặc không có cận.

**Chỉ benchmark thời gian.** Cần ghi chất lượng, bộ nhớ, tính khả thi và mức bảo đảm cùng thời gian.

**Chọn ε mà không gắn với ứng dụng.** Tham số phải xuất phát từ yêu cầu chất lượng hoặc ngân sách vận hành.

## 13. Quy trình phân tích một thuật toán xấp xỉ

Khi đánh giá một thuật toán có tham số ε:

1. **Xác định bài toán:** minimization hay maximization; mô tả tập nghiệm khả thi và hàm mục tiêu.
2. **Định nghĩa OPT:** chỉ rõ giá trị tối ưu và điều kiện OPT dương nếu dùng sai số tương đối.
3. **Chọn thước đo:** sai số cộng, sai số tương đối hay tỷ lệ xấp xỉ.
4. **Nêu chiều bảo đảm:** ví dụ \(ALG\leq(1+\varepsilon)OPT\) hoặc \(ALG\geq(1-\varepsilon)OPT\).
5. **Kiểm tra tính khả thi:** chứng minh nghiệm đầu ra thỏa tất cả ràng buộc.
6. **Xác định miền ε:** chẳng hạn \(0<\varepsilon<1\), và quy tắc xử lý giá trị biên.
7. **Phân tích thời gian:** viết T(n,ε), nêu phụ thuộc vào 1/ε.
8. **Phân tích bộ nhớ:** số trạng thái, độ dài biểu diễn và cấu trúc phục hồi nghiệm.
9. **Chứng minh sai số:** phân tích làm tròn, lấy mẫu, dừng sớm hoặc tích lũy qua nhiều bước.
10. **Phân loại scheme:** PTAS, FPTAS hay thuật toán xấp xỉ có tỷ lệ cố định.
11. **Kiểm tra số học:** sai số làm tròn, overflow, underflow và độ chính xác.
12. **Thiết kế benchmark:** nhiều n, nhiều ε, nhiều cấu trúc dữ liệu và nhiều lần chạy.
13. **Báo cáo đường cong Pareto:** thời gian, chất lượng, bộ nhớ và trạng thái chứng nhận.
14. **Nêu giới hạn:** giả định đầu vào, mô hình đối thủ, mô hình số học và phạm vi bảo đảm.

### 13.1. Mẫu báo cáo

Một báo cáo có thể dùng mẫu:

- Bài toán: ...
- Loại tối ưu: minimization / maximization.
- Kích thước đầu vào: n = ...
- Tham số: ε = ...
- Bảo đảm: ...
- Điều kiện khả thi: ...
- Thời gian: T(n,ε) = ...
- Bộ nhớ: ...
- Sai số cộng hoặc tương đối: ...
- OPT hoặc cận tham chiếu: ...
- Mô hình số học: ...
- Dữ liệu benchmark: ...
- Giới hạn và giả định: ...

## 14. Bài tập tự kiểm tra

**Bài 1.** Phân biệt sai số cộng δ và sai số tương đối ε.

**Bài 2.** Với bài toán tối thiểu hóa, viết bảo đảm xấp xỉ theo ε.

**Bài 3.** Với bài toán tối đa hóa, viết bảo đảm xấp xỉ theo ε.

**Bài 4.** Vì sao cần xử lý riêng trường hợp OPT = 0 khi dùng sai số tương đối?

**Bài 5.** Phân biệt PTAS và FPTAS qua phụ thuộc thời gian vào ε.

**Bài 6.** Một thuật toán có thời gian O(n³/ε). Khi ε giảm từ 0,1 xuống 0,01, phần phụ thuộc ε thay đổi bao nhiêu lần?

**Bài 7.** Trong FPTAS ba lô, vì sao chọn K = εP_max/n?

**Bài 8.** Nếu có n vật phẩm và mỗi lần làm tròn xuống gây mất ít hơn K lợi nhuận, tổng mất mát tối đa được chặn bởi đại lượng nào?

**Bài 9.** Vì sao quy hoạch động theo lợi nhuận đã co giãn có thời gian đa thức theo n và 1/ε?

**Bài 10.** Một chuỗi k bước có hệ số sai số tương đối lần lượt 1+ε_i. Hệ số tổng là gì?

**Bài 11.** Với bài toán tối thiểu hóa, ta có cận dưới L và nghiệm khả thi U. Điều kiện nào chứng nhận tỷ lệ 1+ε?

**Bài 12.** Phân biệt sai số thuật toán và sai số dấu phẩy động.

**Bài 13.** Vì sao benchmark một giá trị ε không đủ để đánh giá một approximation scheme?

**Bài 14.** Nêu hai chỉ số ngoài thời gian cần ghi khi đo thuật toán xấp xỉ.

### Gợi ý đáp án

1. δ đo chênh lệch tuyệt đối theo đơn vị gốc; ε đo chênh lệch tương đối so với OPT hoặc một thang chuẩn.
2. \(ALG\leq(1+\varepsilon)OPT\).
3. \(ALG\geq(1-\varepsilon)OPT\), theo quy ước bảo đảm của bài.
4. Vì phép chia cho OPT không xác định khi OPT = 0; cần dùng sai số cộng hoặc xử lý riêng.
5. PTAS đa thức theo n với từng ε cố định, nhưng số mũ có thể phụ thuộc ε; FPTAS đa thức đồng thời theo n và 1/ε.
6. Hệ số 1/ε tăng 10 lần, nên phần thời gian phụ thuộc ε tăng 10 lần.
7. Để tổng sai số làm tròn qua tối đa n vật phẩm không vượt εP_max ≤ εOPT.
8. Ít hơn nK.
9. Tổng lợi nhuận đã co giãn không vượt O(n²/ε); có n lượt xử lý, mỗi lượt cập nhật số trạng thái đa thức theo n và 1/ε.
10. \(\prod_{i=1}^{k}(1+\varepsilon_i)\).
11. \(U\leq(1+\varepsilon)L\), vì \(L\leq OPT\leq U\).
12. Sai số thuật toán là sai lệch có chủ ý do xấp xỉ; sai số dấu phẩy động đến từ biểu diễn và phép toán số hữu hạn.
13. Vì thời gian và chất lượng có thể thay đổi mạnh theo ε; cần quan sát đường cong tradeoff qua nhiều mức.
14. Chất lượng nghiệm/sai số và bộ nhớ; cũng nên ghi tính khả thi, số trạng thái và số lần lặp.

## Kết luận

Tham số ε biểu diễn mức sai lệch cho phép và tạo ra sự đánh đổi giữa thời gian, bộ nhớ và chất lượng nghiệm. Với bài toán tối thiểu hóa, một bảo đảm thường dùng là \(ALG\leq(1+\varepsilon)OPT\); với bài toán tối đa hóa, có thể yêu cầu \(ALG\geq(1-\varepsilon)OPT\). Sai số cộng phù hợp với ngưỡng tuyệt đối, còn sai số tương đối phù hợp khi chất lượng cần được đo theo quy mô OPT dương.

PTAS bảo đảm thời gian đa thức theo kích thước đầu vào với từng ε cố định; FPTAS còn yêu cầu đa thức theo \(1/\varepsilon\). Ví dụ ba lô cho thấy làm tròn lợi nhuận theo K = εP_max/n có thể giảm miền trạng thái mà vẫn giữ lợi nhuận ít nhất (1−ε)OPT. Khi áp dụng, cần chứng minh nghiệm khả thi, kiểm soát sai số tích lũy và sai số số học, dùng cận trên/dưới để dừng có chứng nhận, rồi benchmark nhiều giá trị ε để chọn điểm cân bằng phù hợp.
