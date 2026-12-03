# Phân biệt độ phức tạp tính toán với sai số số học và tính ổn định

Khi phân tích một thuật toán số, cần trả lời hai câu hỏi khác nhau: thuật toán thực hiện bao nhiêu công việc và kết quả tính được gần với giá trị toán học chính xác đến mức nào? Câu hỏi thứ nhất thuộc phân tích độ phức tạp; câu hỏi thứ hai thuộc phân tích sai số số học. Một chương trình có thể chạy rất nhanh nhưng cho kết quả thiếu chính xác, hoặc cho kết quả chính xác nhưng cần nhiều thời gian và bộ nhớ hơn vì phải dùng số nguyên lớn hay độ chính xác cao.

Trong số học dấu phẩy động, mỗi phép toán thường làm tròn kết quả về một số biểu diễn được. Sai số có thể tích lũy qua nhiều bước. **Tính ổn định số** mô tả cách thuật toán kiểm soát ảnh hưởng của những sai số làm tròn đó; nó khác với độ phức tạp thời gian và cũng khác với tính ổn định của thuật toán sắp xếp. Ngoài ra, cần phân biệt tính ổn định của thuật toán với điều kiện của bài toán: một thuật toán ổn định vẫn có thể cho sai số đầu ra lớn nếu bài toán vốn rất nhạy với nhiễu đầu vào.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học đánh giá thời gian và bộ nhớ theo kích thước biểu diễn dữ liệu, đồng thời xem xét độ tin cậy của phép tính. Bài học này phân biệt số phép toán với độ phức tạp bit, định nghĩa sai số tuyệt đối và tương đối, giới thiệu mô hình làm tròn dấu phẩy động, rồi giải thích điều kiện bài toán cùng tính ổn định tiến/lùi qua các ví dụ triệt tiêu số và cộng dồn sai số.

## 1. Hai trục đánh giá: chi phí và độ chính xác

Giả sử thuật toán nhận đầu vào `x` và trả về kết quả gần đúng `\hat y` cho giá trị toán học chính xác `y=f(x)`. Ta cần đánh giá ít nhất hai nhóm đại lượng:

- **Chi phí tính toán:** số phép toán, thời gian chạy, bộ nhớ, số bit cần lưu và số lần truy cập dữ liệu.
- **Chất lượng số:** sai số giữa `\hat y` và `y`, độ nhạy của kết quả với nhiễu đầu vào, và mức độ thuật toán khuếch đại sai số làm tròn.

Hai nhóm này có liên hệ nhưng không thay thế nhau. Chẳng hạn, tăng độ chính xác từ `p` bit lên `2p` bit có thể giảm sai số, nhưng cũng làm các phép toán trên số nhiều bit tốn thời gian và bộ nhớ hơn. Ngược lại, giảm số phép toán bằng một công thức đại số khác chưa chắc cải thiện độ chính xác; một công thức có ít phép toán hơn có thể gây triệt tiêu số nghiêm trọng.

| Câu hỏi | Công cụ phân tích |
|---|---|
| Chương trình cần bao nhiêu thao tác? | Đếm phép toán, truy hồi, ký pháp tiệm cận |
| Kích thước số ảnh hưởng chi phí ra sao? | Độ phức tạp bit và mô hình số học |
| Kết quả lệch giá trị chính xác bao nhiêu? | Sai số tuyệt đối/tương đối |
| Bài toán có nhạy với nhiễu đầu vào không? | Số điều kiện (condition number) |
| Thuật toán có khuếch đại sai số làm tròn không? | Phân tích ổn định số |

## 2. Độ phức tạp theo số phép toán và độ phức tạp bit

Trong mô hình RAM với từ máy có độ dài cố định, một phép cộng hoặc nhân hai số vừa một từ thường được tính là `O(1)`. Cách đếm này hữu ích khi các giá trị luôn nằm trong phạm vi từ máy. Nhưng nếu số nguyên có thể dài tùy ý, chi phí một phép toán phụ thuộc số bit của toán hạng.

Gọi `b` là số bit cần để biểu diễn một số nguyên không âm. Với thuật toán số học cơ bản:

- Cộng hoặc trừ hai số `b` bit cần `O(b)` thao tác bit.
- So sánh hai số `b` bit cần tối đa `O(b)` thao tác bit.
- Nhân kiểu phổ thông cần `O(b²)` thao tác bit; các thuật toán nhân nhanh có thể tốt hơn.
- Chia số nguyên nhiều bit cũng có chi phí phụ thuộc độ dài bit, không phải hằng số.

Nếu thuật toán thực hiện `A(n)` phép toán số học và mỗi phép toán có kích thước toán hạng không vượt `b(n)` bit, cận đơn giản là:

\[
T_{bit}(n)=O(A(n)\cdot C_{op}(b(n)))
\]

Trong đó `C_op` là chi phí bit của loại phép toán đang xét. Đây là cận tổng quát; nếu các toán hạng có kích thước khác nhau, nên cộng chi phí từng phép toán thay vì dùng một cận lớn nhất cho tất cả.

### Ví dụ: cộng nhiều số nguyên lớn

Giả sử cộng `n` số nguyên, mỗi số có tối đa `b` bit. Nếu dùng phép cộng tuyến tính theo số bit, chi phí tổng có cận:

\[
T_{bit}=O(nb)
\]

Nếu chỉ đếm một phép cộng cho mỗi phần tử, ta có thể ghi `O(n)` phép toán số học. Hai biểu thức không mâu thuẫn: `O(n)` là số phép cộng, còn `O(nb)` là chi phí bit khi mỗi số có thể dài `b` bit.

## 3. Vì sao số phép toán không mô tả đầy đủ chi phí số học?

Xét thuật toán Euclid tính ước chung lớn nhất. Số vòng lặp của thuật toán tăng theo kích thước đầu vào, nhưng chi phí mỗi phép chia phụ thuộc độ dài bit của các số hiện tại. Một phân tích chính xác cần kết hợp số bước với chi phí của phép chia nhiều bit.

Tương tự, thuật toán nhân ma trận kích thước `n×n` có thể thực hiện `Θ(n³)` phép nhân/cộng số học theo cách cổ điển. Nếu mỗi phần tử là số nguyên `b` bit, chi phí bit của mỗi phép nhân có thể là `O(b²)` theo thuật toán phổ thông và độ dài kết quả có thể tăng sau các phép cộng. Khi đó, `Θ(n³)` phép toán số học không tự động đồng nghĩa `Θ(n³)` thao tác bit.

Đối với số hữu tỉ, tử số và mẫu số có thể tăng số bit sau nhiều phép nhân hoặc cộng. Vì vậy, phân tích bit cần theo dõi cả:

- Số lượng phép toán.
- Độ dài bit của các toán hạng trung gian.
- Độ dài bit của kết quả cuối.
- Chi phí rút gọn phân số hoặc chuẩn hóa biểu diễn nếu thuật toán thực hiện các bước đó.

Đây là lý do các thuật toán số học chính xác thường được phân tích theo kích thước mã hóa của số, thay vì chỉ theo giá trị số học của chúng.

## 4. Số dấu phẩy động và mô hình làm tròn

Máy tính thường lưu số thực gần đúng bằng biểu diễn dấu phẩy động. Một số dấu phẩy động hữu hạn có dạng khái quát:

\[
x=(-1)^s\times m\times 2^e
\]

Trong đó `s` là bit dấu, `m` là phần định trị và `e` là số mũ. Vì số bit lưu trữ hữu hạn, không phải mọi số thực đều biểu diễn chính xác được. Khi thực hiện phép toán, kết quả chính xác thường được làm tròn về số dấu phẩy động gần nhất theo quy tắc của hệ thống.

Một mô hình thường dùng cho phép toán cơ bản là:

\[
fl(a\;op\;b)=(a\;op\;b)(1+\delta),
\qquad |\delta|\leq u
\]

Trong đó `fl` là kết quả được làm tròn, `op` là phép toán, `u` là đơn vị làm tròn (unit roundoff), và `δ` biểu diễn sai số tương đối của một phép toán. Mô hình này giả định kết quả không rơi vào trường hợp tràn hoặc dưới chuẩn đặc biệt và phép toán được làm tròn theo quy tắc phù hợp.

Với số dấu phẩy động nhị phân có `p` bit chính xác trong phần định trị và làm tròn gần nhất, `u` thường có bậc `2^{-p}`. Giá trị cụ thể phụ thuộc định dạng và quy ước định nghĩa machine epsilon.

### Machine epsilon và unit roundoff

Hai khái niệm thường bị dùng lẫn:

- **Machine epsilon** thường là khoảng cách giữa `1` và số dấu phẩy động kế tiếp lớn hơn `1` trong một định dạng.
- **Unit roundoff** là cận sai số tương đối của một phép làm tròn theo mô hình đã chọn.

Với định dạng nhị phân và làm tròn gần nhất, unit roundoff thường bằng một nửa machine epsilon theo quy ước phổ biến. Khi dùng công thức sai số, cần kiểm tra định nghĩa mà tài liệu hoặc thư viện sử dụng.

## 5. Sai số tuyệt đối và sai số tương đối

Giả sử `y` là giá trị chính xác và `\hat y` là kết quả tính gần đúng.

**Sai số tuyệt đối**:

\[
E_{abs}=|\hat y-y|
\]

Đại lượng này đo khoảng cách tuyệt đối giữa hai giá trị. Nó phù hợp khi độ lớn tuyệt đối của sai lệch quan trọng, chẳng hạn sai số vị trí tính bằng mét.

**Sai số tương đối** khi `y\ne0`:

\[
E_{rel}=\frac{|\hat y-y|}{|y|}
\]

Đại lượng này so sánh sai lệch với độ lớn của kết quả chính xác. Nó phù hợp khi cần biết kết quả sai bao nhiêu phần trăm hoặc bao nhiêu tỷ lệ so với giá trị thật.

Ví dụ, nếu giá trị chính xác là `1000` và kết quả là `999`, sai số tuyệt đối là `1`, sai số tương đối là `0.001` (tức `0.1%`). Nếu giá trị chính xác là `0.001` và kết quả là `0.002`, sai số tuyệt đối vẫn là `0.001` nhưng sai số tương đối là `100%`.

Khi `y=0`, sai số tương đối theo công thức trên không xác định. Khi đó có thể dùng sai số tuyệt đối hoặc một thước đo chuẩn hóa khác phù hợp với bài toán.

## 6. Sai số đầu vào, sai số làm tròn và sai số thuật toán

Kết quả tính toán có thể sai vì nhiều nguồn:

1. **Sai số dữ liệu:** đầu vào đã được đo, làm tròn hoặc mã hóa gần đúng.
2. **Sai số biểu diễn:** giá trị thập phân hoặc số thực không thể biểu diễn chính xác trong định dạng nhị phân.
3. **Sai số làm tròn trong phép toán:** mỗi phép toán có thể tạo sai lệch nhỏ.
4. **Sai số thuật toán:** cách biến đổi công thức hoặc trình tự tính toán có thể khuếch đại sai lệch.
5. **Sai số mô hình:** mô hình toán học không phản ánh đầy đủ hệ thống thực tế.

Phân tích số cần xác định đang đo nguồn sai số nào. Tăng số bit chính xác có thể giảm sai số biểu diễn và làm tròn, nhưng không khắc phục sai số mô hình hoặc dữ liệu đầu vào không chính xác. Một thuật toán ổn định cũng không thể phục hồi thông tin đã mất trong dữ liệu gốc.

## 7. Điều kiện của bài toán và tính ổn định của thuật toán

**Điều kiện (conditioning)** mô tả độ nhạy vốn có của bài toán: nếu đầu vào thay đổi một lượng rất nhỏ, kết quả chính xác thay đổi bao nhiêu?

**Tính ổn định số (numerical stability)** mô tả cách thuật toán thực hiện bài toán: các sai số làm tròn phát sinh trong quá trình tính toán được kiểm soát tốt hay bị khuếch đại?

Đây là hai thuộc tính khác nhau:

- Bài toán có thể được điều kiện tốt nhưng một thuật toán cụ thể lại không ổn định.
- Bài toán có thể rất kém điều kiện; ngay cả thuật toán ổn định cũng không thể bảo đảm sai số tương đối đầu ra nhỏ khi đầu vào bị nhiễu.
- Một thuật toán ổn định cho bài toán kém điều kiện thường chỉ bảo đảm kết quả gần với nghiệm của một đầu vào gần đầu vào ban đầu; nghiệm đó vẫn có thể cách xa nghiệm mong muốn.

## 8. Số điều kiện của bài toán

Với một hàm số `f` khả vi tại `x`, số điều kiện tương đối cục bộ có thể được mô tả bằng:

\[
\kappa_f(x)=\left|\frac{x f'(x)}{f(x)}\right|
\]

khi `x` và `f(x)` khác `0`. Trực giác: với nhiễu tương đối nhỏ `Δx/x`, sai số tương đối của đầu ra xấp xỉ:

\[
\frac{|\Delta f|}{|f(x)|}
\approx\kappa_f(x)\frac{|\Delta x|}{|x|}
\]

Nếu `κ` gần `1`, sai số tương đối đầu vào không bị khuếch đại nhiều. Nếu `κ` rất lớn, bài toán nhạy với nhiễu. Nếu `κ` tiến tới vô hạn tại một điểm, bài toán có thể trở nên cực kỳ nhạy hoặc không còn xác định tốt theo thước đo đó.

Với bài toán tuyến tính `Ax=b`, số điều kiện của ma trận theo một chuẩn thường là:

\[
\kappa(A)=\|A\|\,\|A^{-1}\|
\]

với `A` khả nghịch. Số điều kiện lớn cho biết những nhiễu nhỏ trong dữ liệu có thể tạo ra thay đổi lớn trong nghiệm.

## 9. Ổn định tiến và ổn định lùi

Giả sử bài toán cần tính `y=f(x)` và thuật toán trả về `\hat y`.

**Sai số tiến (forward error)** đo trực tiếp khoảng cách giữa kết quả tính và đáp án chính xác:

\[
E_{forward}=\|\hat y-f(x)\|
\]

hoặc phiên bản tương đối khi chuẩn của nghiệm khác `0`.

**Sai số lùi (backward error)** hỏi: `\hat y` có phải là nghiệm chính xác của một bài toán hơi bị nhiễu hay không? Ta tìm nhiễu nhỏ nhất `Δx` sao cho:

\[
\hat y=f(x+\Delta x)
\]

Nếu có một `Δx` nhỏ theo thước đo phù hợp, thuật toán có sai số lùi nhỏ.

Một thuật toán được gọi là **ổn định lùi** nếu kết quả của nó là nghiệm chính xác của một đầu vào chỉ khác đầu vào ban đầu một lượng nhỏ, với cận nhiễu được kiểm soát theo kích thước bài toán và độ chính xác máy. Đây là một tiêu chuẩn mạnh và hữu ích trong số học số.

Trong nhiều bài toán, sai số tiến có thể được chặn gần đúng bởi tích của số điều kiện và sai số lùi:

\[
E_{forward,rel}\lesssim\kappa_f(x)\,E_{backward,rel}
\]

Do đó, thuật toán ổn định lùi thường cho kết quả tiến tốt khi bài toán được điều kiện tốt. Nếu bài toán kém điều kiện, sai số tiến vẫn có thể lớn dù sai số lùi rất nhỏ.

## 10. Ví dụ triệt tiêu số khi trừ hai giá trị gần nhau

Xét biểu thức:

\[
y=\sqrt{x+1}-\sqrt{x}
\]

Khi `x` rất lớn, hai căn bậc hai gần bằng nhau. Nếu tính trực tiếp rồi lấy hiệu, các chữ số có nghĩa đầu của hai số gần nhau bị triệt tiêu. Sai số tuyệt đối nhỏ trong từng giá trị trung gian có thể trở thành sai số tương đối lớn trong hiệu rất nhỏ.

Ta có thể biến đổi đại số:

\[
\begin{aligned}
y&=\sqrt{x+1}-\sqrt{x}\\
 &=\frac{(\sqrt{x+1}-\sqrt{x})(\sqrt{x+1}+\sqrt{x})}
         {\sqrt{x+1}+\sqrt{x}}\\
 &=\frac{1}{\sqrt{x+1}+\sqrt{x}}
\end{aligned}
\]

Công thức cuối tránh phép trừ hai số gần bằng nhau và thường tính ổn định hơn trong miền `x` lớn, `x≥0`.

Hai công thức tương đương trong số học chính xác, nhưng không nhất thiết tương đương về sai số dấu phẩy động. Đây là ví dụ cho thấy số phép toán hoặc biểu thức đại số đơn giản không đủ để đánh giá chất lượng số của thuật toán.

## 11. Ví dụ cộng dồn sai số khi tính tổng

Xét tổng:

\[
S=\sum_{i=1}^{n}x_i
\]

Phép cộng dấu phẩy động có thể làm tròn sau mỗi bước. Với cách cộng tuần tự, sai số của các bước trước đi vào toán hạng của các bước sau. Một cận thường gặp cho tổng `n` số trong mô hình làm tròn đơn vị là:

\[
|\hat S-S|\leq\gamma_{n-1}\sum_{i=1}^{n}|x_i|,
\qquad
\gamma_k=\frac{ku}{1-ku}
\]

với giả định `ku<1` và bỏ qua tràn/underflow. Khi `nu` nhỏ, `γ_k` xấp xỉ `ku`. Cận này cho thấy sai số có thể tăng theo số phép cộng và tổng độ lớn các số hạng.

Nếu các số hạng có dấu trái ngược và tổng chính xác rất nhỏ so với `Σ|x_i|`, sai số tương đối có thể lớn. Tỷ số:

\[
\frac{\sum_i|x_i|}{|\sum_i x_i|}
\]

phản ánh mức độ nhạy của phép cộng đối với triệt tiêu. Khi tổng gần `0`, sai số tương đối không phải thước đo ổn định hữu ích; cần xem sai số tuyệt đối hoặc thước đo theo quy mô dữ liệu.

### Cộng từ nhỏ đến lớn hoặc từ lớn đến nhỏ

Thứ tự cộng có thể làm kết quả khác nhau vì phép cộng dấu phẩy động không kết hợp chính xác:

\[
fl(fl(a+b)+c)\ne fl(a+fl(b+c))
\]

Ví dụ ở độ chính xác hữu hạn, cộng một số rất nhỏ vào số rất lớn có thể làm phần nhỏ bị mất khi làm tròn; nếu cộng các số nhỏ với nhau trước, chúng có cơ hội tích lũy thành giá trị đủ lớn để được giữ lại.

Các kỹ thuật như cộng bù Kahan hoặc pairwise summation có thể giảm sai số trong nhiều trường hợp. Chúng thêm trạng thái hoặc thay đổi cấu trúc phép cộng, nên cần phân tích cả chi phí thời gian và bộ nhớ.

## 12. Tính ổn định của thuật toán không phải tính ổn định của sắp xếp

Trong thuật toán sắp xếp, “ổn định” có nghĩa các phần tử có khóa bằng nhau giữ nguyên thứ tự tương đối ban đầu. Trong phân tích số, “ổn định số” nói về việc thuật toán kiểm soát sai số làm tròn và nhiễu dữ liệu.

Hai nghĩa này không liên quan trực tiếp:

- Merge sort có thể là thuật toán sắp xếp ổn định theo thứ tự phần tử bằng khóa.
- Một phương pháp giải hệ tuyến tính có thể ổn định lùi nếu nghiệm tính được là nghiệm chính xác của hệ gần với hệ đầu vào.

Khi chủ đề nói về số thực, sai số và độ chính xác, “tính ổn định” trong bài học này là numerical stability.

## 13. Ổn định số và chi phí tính toán

Một thuật toán ổn định hơn có thể cần thêm phép toán, bộ nhớ phụ hoặc độ chính xác. Nhưng không có quy tắc rằng ổn định hơn luôn chậm hơn đáng kể; đôi khi một biến đổi công thức vừa ổn định hơn vừa giảm công việc.

Ví dụ:

- Cộng bù Kahan dùng thêm một biến lưu phần hiệu chỉnh, vẫn có `Θ(n)` phép toán cho tổng `n` số nhưng tăng số thao tác hằng số mỗi bước.
- Pairwise summation tổ chức phép cộng thành cây cân bằng, có độ sâu `Θ(log n)` và thường giảm mức tích lũy sai số so với cộng tuần tự.
- Dùng số nguyên hoặc phân số chính xác có thể loại bỏ sai số làm tròn, nhưng số bit của tử số/mẫu số có thể tăng và làm chi phí bit lớn.
- Tăng độ chính xác dấu phẩy động làm giảm `u`, nhưng tăng chi phí xử lý mỗi số nếu định dạng không còn vừa một từ phần cứng.

Khi đánh giá, cần báo cáo cả độ phức tạp và sai số, thay vì dùng một đại lượng để thay thế đại lượng còn lại.

## 14. Độ chính xác yêu cầu có thể quyết định chi phí

Giả sử cần tính một giá trị với sai số tương đối không vượt `ε`. Nếu dùng `p` bit chính xác, unit roundoff có bậc `2^{-p}`. Một phân tích sai số có thể cho điều kiện đủ dạng:

\[
K(n)\,2^{-p}\leq\varepsilon
\]

trong đó `K(n)` mô tả mức khuếch đại sai số của thuật toán theo kích thước đầu vào. Khi đó cần chọn:

\[
p\geq\log_2\frac{K(n)}{\varepsilon}
\]

Đây chỉ là dạng minh họa; `K(n)` phải được suy ra từ phân tích sai số của bài toán cụ thể, và có thể có các hạng bậc cao hoặc điều kiện khác. Nhưng nó cho thấy độ chính xác mục tiêu `ε` có thể làm số bit cần dùng tăng theo `log(1/ε)`, từ đó ảnh hưởng chi phí thời gian và bộ nhớ.

Với thuật toán số học chính xác, độ dài biểu diễn trung gian cũng có thể tăng theo số bước. Vì vậy, chọn độ chính xác không phải một chi tiết triển khai tách rời phân tích độ phức tạp; nó có thể là một tham số đầu vào của chính thuật toán.

## 15. Quy trình đánh giá một thuật toán số

Khi phân tích thuật toán có phép toán số học, hãy kiểm tra:

1. **Mô hình số:** số nguyên máy, số nguyên tùy ý, số hữu tỉ hay dấu phẩy động? Độ chính xác có cố định không?
2. **Kích thước biểu diễn:** toán hạng có bao nhiêu bit và kích thước trung gian tăng ra sao?
3. **Số phép toán:** có bao nhiêu phép cộng, nhân, chia, so sánh hoặc phép toán ma trận?
4. **Chi phí bit:** một phép toán trên các toán hạng hiện tại cần bao nhiêu thao tác bit?
5. **Thước đo sai số:** cần sai số tuyệt đối, tương đối, chuẩn vector hay chuẩn ma trận?
6. **Điều kiện bài toán:** kết quả nhạy đến mức nào với nhiễu đầu vào?
7. **Ổn định thuật toán:** sai số làm tròn có được kiểm soát hay bị khuếch đại qua các bước?
8. **Yêu cầu độ chính xác:** sai số tối đa được chấp nhận là bao nhiêu và cần bao nhiêu bit để đạt nó?
9. **Chi phí phụ:** có cần lưu phần hiệu chỉnh, dùng số học chính xác hoặc thực hiện bước kiểm tra bổ sung không?
10. **Giới hạn mô hình:** có tràn, underflow, số không chuẩn, NaN hoặc điều kiện phần cứng đặc biệt nào ảnh hưởng kết quả không?

Một báo cáo đầy đủ có thể trình bày hai kết quả song song: thời gian/bộ nhớ theo kích thước đầu vào và cận sai số theo độ chính xác máy, điều kiện bài toán cùng số bước tính toán.

## 16. Những lỗi thường gặp

- **Coi mọi phép toán số học là `O(1)`:** điều này chỉ phù hợp khi toán hạng vừa mô hình từ máy; số nguyên tùy ý cần phân tích theo số bit.
- **Đồng nhất số phép toán với độ phức tạp bit:** `n` phép nhân số lớn có thể tốn nhiều hơn `O(n)` thao tác bit.
- **Dùng sai số tuyệt đối thay cho sai số tương đối trong mọi tình huống:** kết quả rất nhỏ có thể có sai số tương đối lớn dù sai số tuyệt đối nhỏ.
- **Dùng sai số tương đối khi nghiệm bằng 0:** công thức không xác định; cần thước đo khác.
- **Cho rằng tăng độ chính xác khắc phục mọi sai số:** nó không sửa được dữ liệu đầu vào sai hoặc mô hình toán học không phù hợp.
- **Nhầm điều kiện bài toán với ổn định thuật toán:** condition number thuộc bài toán; numerical stability thuộc cách tính.
- **Cho rằng thuật toán ổn định luôn cho sai số tiến nhỏ:** bài toán kém điều kiện vẫn có thể khuếch đại nhiễu.
- **Bỏ qua triệt tiêu số:** trừ hai giá trị gần nhau có thể làm mất nhiều chữ số có nghĩa.
- **Giả định phép cộng có tính kết hợp trong dấu phẩy động:** đổi thứ tự cộng có thể đổi kết quả.
- **Nhầm numerical stability với stable sorting:** hai thuật ngữ dùng trong hai ngữ cảnh khác nhau.
- **Chỉ báo cáo thời gian chạy:** một thuật toán nhanh nhưng không đạt yêu cầu sai số có thể không dùng được.

Độ phức tạp tính toán đo lượng tài nguyên thuật toán sử dụng; sai số số học đo độ lệch giữa kết quả tính và giá trị toán học mong muốn; tính ổn định số đánh giá thuật toán kiểm soát sai số làm tròn ra sao. Để đánh giá đúng một thuật toán số, cần đồng thời nêu mô hình biểu diễn, chi phí theo số bit, thước đo sai số, điều kiện bài toán và bảo đảm ổn định. Một thuật toán chỉ được xem là phù hợp khi vừa đáp ứng giới hạn tài nguyên vừa đạt mức chính xác cần thiết.
