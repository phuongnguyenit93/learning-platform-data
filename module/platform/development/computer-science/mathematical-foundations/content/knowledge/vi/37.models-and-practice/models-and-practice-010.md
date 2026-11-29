# Chọn công cụ giải tích hoặc tối ưu hóa cho một mô hình

Một mô hình toán học chỉ trở thành công cụ giải quyết vấn đề khi ta biết phải hỏi nó điều gì. Có mô hình cần tính tốc độ thay đổi, có mô hình cần tìm trạng thái cân bằng, có mô hình cần phân bổ tài nguyên tốt nhất trong một miền ràng buộc. Đạo hàm, tích phân, quy hoạch tuyến tính, tối ưu lồi và thuật toán tổ hợp phục vụ các mục tiêu khác nhau.

Trong chương **Mô hình và thực hành**, kỹ năng quan trọng là đi từ ký hiệu đến lựa chọn phương pháp có căn cứ: xác định biến, miền xác định, mục tiêu, ràng buộc và giả thiết; sau đó chọn công cụ, giải bài toán và kiểm tra kết quả. Với nền tảng toán học cho khoa học máy tính, lựa chọn này cần gắn với cả lập luận tính đúng đắn lẫn chi phí của thuật toán thực hiện.

## 1. Đừng chọn thuật toán trước khi viết rõ bài toán

Một mô hình tối ưu cơ bản có dạng:

\[
\min_{x\in D} f(x)
\quad\text{với}\quad
 g_i(x)\le0\;(i=1,\ldots,m),
\qquad h_j(x)=0\;(j=1,\ldots,r).
\]

Trong đó:

- `x` là biến quyết định: những đại lượng ta có quyền lựa chọn.
- `D` là miền của biến: số thực, số nguyên, tập nhị phân, đường đi trên đồ thị hoặc một tập có cấu trúc khác.
- `f(x)` là hàm mục tiêu cần giảm nhỏ nhất.
- Các bất đẳng thức và đẳng thức biểu diễn ràng buộc.
- Các đại lượng đã biết là tham số, không phải biến quyết định.

Tập khả thi là:

\[
F=\{x\in D:g_i(x)\le0\;\forall i,\;h_j(x)=0\;\forall j\}.
\]

Một nghiệm tối ưu toàn cục \(x^*\) phải thỏa hai điều:

\[
x^*\in F,
\qquad
\forall x\in F:\;f(x^*)\le f(x).
\]

Viết định nghĩa bằng lượng từ giúp tránh một lỗi phổ biến: tìm được một điểm có chi phí thấp rồi gọi ngay đó là nghiệm tối ưu.

### Ví dụ: mô hình phân bổ tài nguyên

Nếu `x1`, `x2` là số tác vụ của hai loại được xử lý trong một khoảng thời gian, cần quyết định:

- Chúng có bắt buộc là số nguyên không?
- Tác vụ có thể bị chia nhỏ hoặc tạm dừng không?
- Mục tiêu là tổng số tác vụ, doanh thu, độ trễ hay mức công bằng?
- Ràng buộc là CPU, bộ nhớ, thời hạn hay đồng thời nhiều loại tài nguyên?

Một thay đổi ở miền `D` hoặc mục tiêu `f` có thể làm thay đổi hoàn toàn phương pháp phù hợp.

## 2. Phân biệt các câu hỏi mà mô hình phải trả lời

| Câu hỏi | Dạng toán học điển hình | Công cụ nên cân nhắc |
| --- | --- | --- |
| Đại lượng tiến đến đâu? | \(\lim_{t\to\infty}q(t)\) | Giới hạn, dãy, phân tích tiệm cận |
| Thay đổi nhanh đến mức nào? | \(f'(x)\), \(\nabla f(x)\) | Đạo hàm, vi phân, độ nhạy |
| Tổng lượng tích lũy là bao nhiêu? | \(\int_a^b r(t)\,dt\) | Tích phân, xấp xỉ tổng |
| Trạng thái cân bằng ở đâu? | \(g(x)=0\) | Biến đổi đại số, phương pháp tìm nghiệm |
| Có cấu hình nào hợp lệ không? | Tìm \(x\in F\) | Giải hệ ràng buộc, SAT, tìm kiếm |
| Cấu hình hợp lệ nào tốt nhất? | \(\min_{x\in F}f(x)\) | Tối ưu liên tục hoặc tổ hợp |
| Hệ thay đổi theo thời gian ra sao? | Phương trình sai phân hoặc vi phân | Truy hồi, hệ động lực, giải số |

Không phải bài toán nào có hàm số cũng là bài toán tối ưu. Chẳng hạn, tìm thời điểm tải hệ thống đạt một ngưỡng là bài toán tìm nghiệm; tìm thời điểm độ trễ nhỏ nhất mới là tối ưu theo thời gian.

Giải tích và tối ưu hóa cũng không đối lập nhau. Đạo hàm có thể tạo điều kiện tối ưu, còn một phương pháp tối ưu có thể dùng đạo hàm trong từng bước lặp.

## 3. Bốn kiểm tra cấu trúc quyết định lựa chọn công cụ

### 3.1. Biến liên tục hay rời rạc?

Nếu biến là nhiệt độ, tỷ lệ phân bổ hoặc thời gian, miền liên tục thường tự nhiên. Nếu biến là số máy chủ, số phần tử trong một lô, tập tính năng được bật hoặc thứ tự công việc, miền rời rạc cần được tôn trọng.

Đạo hàm không trực tiếp định nghĩa trên một miền chỉ gồm các số nguyên. Ta có thể mở rộng mô hình sang số thực để hiểu cấu trúc hoặc tạo một bài toán nới lỏng, nhưng phải quay lại miền gốc trước khi kết luận.

Một số phương pháp cho miền rời rạc:

- Duyệt đầy đủ khi miền nhỏ và hữu hạn.
- Quy hoạch động khi có trạng thái con và cấu trúc truy hồi phù hợp.
- Thuật toán đồ thị khi bài toán là đường đi, luồng hoặc ghép cặp.
- Quy hoạch nguyên khi có biến nguyên cùng mục tiêu và ràng buộc thích hợp.
- Thuật toán tham lam khi có chứng minh rằng lựa chọn cục bộ dẫn đến nghiệm tối ưu.

Không thể chọn tham lam chỉ vì mỗi bước của nó có vẻ hợp lý. Cấu trúc chứng minh là một phần của tiêu chí lựa chọn phương pháp.

### 3.2. Hàm có tuyến tính, trơn hoặc lồi không?

**Tuyến tính.** Mục tiêu và các ràng buộc có thể viết bằng tổ hợp tuyến tính của biến. Bài toán liên tục dạng này thuộc quy hoạch tuyến tính.

**Trơn.** Hàm có các đạo hàm cần dùng trên miền xét. Điều này hỗ trợ phương pháp gradient hoặc Newton, nhưng chưa bảo đảm nghiệm tìm được là tối ưu toàn cục.

**Lồi.** Tập khả thi `F` là lồi và hàm mục tiêu thỏa:

\[
f(\theta x+(1-\theta)y)
\le\theta f(x)+(1-\theta)f(y)
\]

với mọi \(x,y\in F\), \(0\le\theta\le1\). Trong một bài toán cực tiểu lồi, mọi cực tiểu địa phương đều là cực tiểu toàn cục.

Nếu hàm lồi nghiêm ngặt trên tập khả thi lồi, nghiệm tối ưu, khi tồn tại, là duy nhất. Tính lồi nghiêm ngặt không tự bảo đảm tồn tại nghiệm: còn phải xét miền và hành vi ở biên hoặc vô cực.

### 3.3. Ràng buộc có hình dạng gì?

Các ràng buộc tuyến tính tạo ra một đa diện. Ràng buộc lồi có thể giữ bài toán trong phạm vi tối ưu lồi khi được viết dưới dạng chuẩn thích hợp. Ràng buộc logic hoặc biến nguyên có thể tạo một tập không liên thông, khiến các phương pháp dựa vào bước đi liên tục không còn áp dụng trực tiếp.

Ví dụ, điều kiện “máy chủ A được bật thì B phải được bật” có thể viết với biến nhị phân:

\[
z_A\le z_B,\qquad z_A,z_B\in\{0,1\}.
\]

Thay miền nhị phân bằng `[0, 1]` tạo một mô hình khác. Giá trị `zA = 0.4` không phải quyết định bật hay tắt hợp lệ trong bài toán gốc.

### 3.4. Có thể tính giá trị và đạo hàm với chi phí nào?

Một hàm mục tiêu có thể là công thức ngắn, truy vấn dữ liệu lớn hoặc kết quả của một mô phỏng tốn hàng phút. Hai bài toán cùng số biến có thể đòi hỏi phương pháp rất khác nhau.

Nếu mỗi phép đánh giá đắt, giảm số lần đánh giá có thể quan trọng hơn giảm một ít phép tính bên trong thuật toán. Nếu kết quả đánh giá có nhiễu, dùng chênh lệch hữu hạn rất nhỏ để ước lượng đạo hàm có thể khuếch đại nhiễu thay vì cải thiện độ chính xác.

## 4. Dùng đạo hàm đúng cách trong bài toán một biến

Xét hàm khả vi \(f\) trên một khoảng. Nếu \(x^*\) là cực trị địa phương ở **bên trong** khoảng, thì:

\[
f'(x^*)=0.
\]

Đây là điều kiện cần trong các giả thiết trên, chưa phải điều kiện đủ. Ví dụ:

\[
f(x)=x^3,\qquad f'(0)=0,
\]

nhưng `0` không phải cực tiểu hay cực đại.

Nếu hàm khả vi hai lần gần một điểm dừng:

- \(f''(x^*)>0\) cho một cực tiểu địa phương.
- \(f''(x^*)<0\) cho một cực đại địa phương.
- \(f''(x^*)=0\) chưa kết luận được.

Trên đoạn đóng `[a, b]`, cần kiểm tra cả các điểm dừng bên trong, các điểm không khả vi và hai đầu mút. Ví dụ, hàm \(f(x)=x\) trên `[0, 1]` có cực tiểu tại `0` dù đạo hàm luôn bằng 1.

Một quy trình phù hợp là:

1. Xác định miền và các điểm không hợp lệ.
2. Tìm điểm dừng, điểm không khả vi và ứng viên biên.
3. Xét dấu đạo hàm, tính lồi hoặc so giá trị để phân loại.
4. Kết luận trong đúng miền, rồi diễn giải theo bài toán thực tế.

Nếu `f` liên tục trên một tập khả thi không rỗng và compact, định lý giá trị cực trị bảo đảm tồn tại cực tiểu. Nếu thiếu điều kiện phù hợp, có thể chỉ có cận dưới mà không có điểm đạt cận: \(e^{-x}\) trên \(\mathbb R\) có infimum bằng 0 nhưng không đạt 0 tại bất kỳ `x` hữu hạn nào.

## 5. Ví dụ xuyên suốt: chọn kích thước lô xử lý

Giả sử một hệ thống gom công việc thành lô có kích thước nguyên `b`. Mô hình chi phí trung bình được đề xuất là:

\[
C(b)=\frac{a}{b}+cb,
\qquad b\in\{1,2,\ldots,B\},
\qquad a>0,\;c>0.
\]

Trong mô hình này:

- `a/b` biểu diễn chi phí cố định của một lô được chia đều cho `b` công việc.
- `cb` là một thành phần phạt tăng theo kích thước lô, chẳng hạn một mô hình đơn giản cho ảnh hưởng của độ trễ hoặc bộ nhớ.
- `B` là kích thước lô lớn nhất được phép.

Hai số hạng cần được biểu diễn trên cùng một thang chi phí trước khi cộng. Nếu một hạng là tiền và hạng kia là mili giây, phải có trọng số chuyển đổi có ý nghĩa. Hàm tuyến tính `cb` là một giả thiết mô hình, cần được đối chiếu dữ liệu nếu dùng để ra quyết định thực tế.

### 5.1. Nới lỏng sang biến thực để tìm cấu trúc

Trước hết cho `b` nhận giá trị thực dương:

\[
C'(b)=-\frac{a}{b^2}+c,
\qquad
C''(b)=\frac{2a}{b^3}>0.
\]

Hàm lồi nghiêm ngặt trên `(0, +∞)`, nên điểm dừng duy nhất:

\[
b_0=\sqrt{\frac ac}
\]

là cực tiểu toàn cục của bài toán không có giới hạn trên.

Trên đoạn `[1, B]`, nghiệm liên tục là giá trị được chặn vào đoạn:

\[
b_{\mathrm{cont}}=\min\{B,\max\{1,b_0\}\}.
\]

Lý do: hàm giảm trước `b0` và tăng sau `b0`. Nếu `b0` nằm ngoài đoạn, đầu mút gần vùng cực tiểu nhất là lựa chọn tốt nhất trên đoạn.

### 5.2. Quay lại miền số nguyên

Không thể trả về một lô có `22.36` công việc. Với cấu trúc giảm rồi tăng của hàm này, chỉ cần so các giá trị nguyên khả thi ở hai phía của \(b_{\mathrm{cont}}\):

\[
\lfloor b_{\mathrm{cont}}\rfloor,
\qquad
\lceil b_{\mathrm{cont}}\rceil.
\]

Sau khi loại các giá trị không khả thi hoặc trùng nhau, chọn ứng viên có chi phí nhỏ nhất. Quy tắc này dựa vào tính đơn điệu hai phía của điểm cực tiểu trong bài toán một biến; không phải quy tắc làm tròn đúng cho mọi bài toán nguyên.

Với `a = 1000`, `c = 2`, `B = 64`:

\[
b_0=\sqrt{500}\approx22.3607.
\]

| `b` | \(C(b)=1000/b+2b\), xấp xỉ |
| --- | --- |
| 21 | 89.6190 |
| 22 | 89.4545 |
| 23 | 89.4783 |
| 24 | 89.6667 |

Nghiệm nguyên là `b = 22`. Nếu bộ nhớ chỉ cho phép `B = 16`, nghiệm là biên `b = 16`, với chi phí `94.5`. Điểm dừng không khả thi không thể được dùng làm đáp án.

### 5.3. Một chứng minh hoàn toàn rời rạc

Hiệu chi phí giữa hai kích thước liên tiếp là:

\[
\Delta C(b)=C(b+1)-C(b)
=c-\frac{a}{b(b+1)}.
\]

Khi `b` tăng, hiệu này tăng. Vì thế, dãy chi phí ban đầu giảm rồi tăng, có thể có hai giá trị liền nhau cùng tối ưu nếu hiệu bằng 0 tại điểm chuyển tiếp.

Với `a/c = 500`:

\[
21\cdot22=462<500,
\qquad22\cdot23=506>500.
\]

Do đó \(C(22)<C(21)\) và \(C(23)>C(22)\), xác nhận nghiệm `22`. Cách này minh họa việc dùng hiệu hữu hạn thay cho đạo hàm khi miền gốc là số nguyên.

### 5.4. Chọn cách tính tùy kích thước miền

Nếu `B = 64`, duyệt tất cả `b` là cách rất đơn giản và có chi phí nhỏ. Nếu `B` rất lớn, khai thác công thức hoặc tìm vị trí đổi dấu của \(\Delta C(b)\) giúp giảm công việc.

```text
bestB = 1
for b from 2 to B:
    if C(b) < C(bestB):
        bestB = b
return bestB
```

Đoạn giả mã duyệt có `O(B)` lần đánh giá và dùng `O(1)` bộ nhớ phụ. Phương pháp dùng công thức chỉ đánh giá một số hữu hạn ứng viên khi phép toán số học được coi là có chi phí hằng số. Nếu dùng số nguyên rất lớn để so phân số chính xác, cần tính cả độ dài bit của các phép toán.

Bài toán nhỏ không nhất thiết cần một thư viện tối ưu hóa tổng quát. Bài toán lớn không nên bỏ qua cấu trúc toán học đã có.

## 6. Khi nào chọn quy hoạch tuyến tính?

Xét mô hình liên tục:

\[
\max\;3x_1+2x_2
\]

với:

\[
x_1+x_2\le10,
\qquad2x_1+x_2\le14,
\qquad x_1,x_2\ge0.
\]

Mỗi biến có thể biểu diễn lượng công việc chia nhỏ được; hai ràng buộc mô tả hai ngân sách tài nguyên. Mục tiêu và ràng buộc đều tuyến tính, nên đây là bài toán quy hoạch tuyến tính, không cần tìm điểm có gradient bằng 0 trong miền trong.

Cộng hai ràng buộc đầu:

\[
3x_1+2x_2\le24.
\]

Điểm \((x_1,x_2)=(4,6)\) khả thi và đạt mục tiêu bằng 24. Ta đã có một **chứng nhận tối ưu**:

1. Không điểm khả thi nào đạt hơn 24.
2. Có một điểm khả thi đạt đúng 24.

Đây là một dạng lập luận đối ngẫu: tổ hợp các ràng buộc tạo ra cận cho hàm mục tiêu. Nó có giá trị hơn việc chỉ nhìn đầu ra của một bộ giải và thấy chữ “optimal”.

Nếu `x1`, `x2` bắt buộc nguyên, mô hình trở thành quy hoạch nguyên tuyến tính. Trong ví dụ này, nghiệm liên tục tình cờ đã nguyên nên cũng tối ưu cho bài toán nguyên. Không thể suy ra điều đó cho mọi mô hình tuyến tính có hệ số nguyên.

### Nới lỏng cung cấp cận, không luôn cung cấp nghiệm hợp lệ

Với bài toán cực tiểu, mở rộng miền từ số nguyên sang số thực cho phép nhiều lựa chọn hơn:

\[
\operatorname{OPT}_{\mathrm{relaxed}}
\le\operatorname{OPT}_{\mathrm{integer}}.
\]

Với bài toán cực đại, chiều cận đảo lại. Nghiệm nới lỏng có thể giúp chứng minh chất lượng một nghiệm nguyên, nhưng làm tròn tùy ý có thể vi phạm ràng buộc hoặc làm mục tiêu xấu đi nhiều.

Ví dụ, nếu cần ít nhất `2.2` đơn vị năng lực và mỗi máy cung cấp một đơn vị, lời giải liên tục `2.2` máy không thực hiện được. Làm tròn xuống thành hai máy vi phạm yêu cầu; bài toán số máy cần ít nhất ba máy.

## 7. Khi nào chọn tối ưu lồi, gradient hoặc Newton?

### 7.1. Gradient cho biết hướng thay đổi cục bộ

Với hàm khả vi nhiều biến:

\[
\nabla f(x)=\left(
\frac{\partial f}{\partial x_1},\ldots,
\frac{\partial f}{\partial x_d}
\right).
\]

Nếu gradient khác 0, hướng âm gradient là hướng giảm đối với các bước đủ nhỏ trong miền không bị ràng buộc:

\[
x_{k+1}=x_k-\alpha_k\nabla f(x_k).
\]

Kích thước bước \(\alpha_k\) quá lớn có thể làm hàm tăng hoặc dãy phân kỳ. Với ràng buộc, bước đi có thể ra ngoài miền khả thi; cần phương pháp như chiếu về tập khả thi hoặc một thuật toán xử lý ràng buộc phù hợp.

Đối với bài toán không lồi, gradient nhỏ có thể xuất hiện gần cực tiểu địa phương, cực đại hoặc điểm yên ngựa. Không có chứng minh cấu trúc thì không được diễn giải gradient nhỏ thành chứng nhận tối ưu toàn cục.

### 7.2. Tính lồi tạo cơ sở cho chứng nhận

Với hàm lồi khả vi:

\[
f(y)\ge f(x)+\nabla f(x)^\top(y-x).
\]

Nếu tìm được điểm khả thi `x` sao cho:

\[
\nabla f(x)^\top(y-x)\ge0
\quad\text{với mọi }y\in F,
\]

thì bất đẳng thức trên chứng minh `x` tối ưu toàn cục trên `F`. Trong bài toán không ràng buộc, điều kiện \(\nabla f(x)=0\) là đủ cho tối ưu toàn cục của hàm lồi khả vi.

Ví dụ, với bài toán bình phương tối thiểu:

\[
\min_x\|Ax-b\|_2^2,
\]

hàm mục tiêu lồi. Nếu các cột của `A` độc lập tuyến tính, nghiệm là duy nhất. Trong tính toán thực tế, có thể ưu tiên phân rã QR hoặc SVD thay vì trực tiếp nghịch đảo ma trận trong công thức phương trình chuẩn, đặc biệt khi cần chú ý độ ổn định số.

### 7.3. Newton dùng thêm thông tin độ cong

Một bước Newton trong bài toán không ràng buộc giải hệ:

\[
H_f(x_k)s_k=-\nabla f(x_k),
\qquad x_{k+1}=x_k+s_k,
\]

trong đó \(H_f\) là ma trận Hessian.

Phương pháp có thể hội tụ nhanh khi ở gần nghiệm và có các điều kiện phù hợp, nhưng việc tạo hoặc giải hệ Hessian có thể đắt. Hessian không xác định dương, suy biến hoặc điểm khởi tạo không phù hợp có thể làm bước Newton không phải hướng giảm. Tìm kiếm theo đường, điều chỉnh Hessian hoặc vùng tin cậy là những cơ chế thường dùng để kiểm soát bước.

Vì vậy, “dùng phương pháp bậc hai” không tự động tốt hơn gradient; cần cân nhắc số biến, chi phí đạo hàm, độ cong và yêu cầu chính xác.

## 8. Ràng buộc và điều kiện KKT: biết khi nào có thể dùng

Với bài toán khả vi dạng chuẩn:

\[
\min f(x),\qquad g_i(x)\le0,\qquad h_j(x)=0,
\]

hàm Lagrange là:

\[
L(x,\lambda,\nu)
=f(x)+\sum_i\lambda_i g_i(x)+\sum_j\nu_jh_j(x).
\]

Các điều kiện Karush–Kuhn–Tucker gồm:

1. Khả thi gốc: \(g_i(x)\le0\), \(h_j(x)=0\).
2. Khả thi đối ngẫu: \(\lambda_i\ge0\).
3. Dừng: \(\nabla_xL(x,\lambda,\nu)=0\).
4. Bù trừ bổ sung: \(\lambda_i g_i(x)=0\) cho mọi `i`.

Trong bài toán tổng quát, KKT là điều kiện cần cho cực tiểu địa phương khi có các điều kiện chính quy thích hợp; không được áp dụng mà bỏ qua các giả thiết đó.

Trong bài toán lồi với `f`, các `gi` lồi khả vi và các `hj` affine, một bộ nghiệm thỏa KKT là chứng nhận tối ưu toàn cục. Điều kiện như Slater thường giúp bảo đảm tồn tại bộ nhân tử và tính cần của KKT trong bối cảnh lồi thích hợp.

Ý nghĩa thực hành: nghiệm tối ưu ở biên có thể có gradient mục tiêu khác 0. Các nhân tử biểu diễn cách ràng buộc cân bằng xu hướng giảm mục tiêu. Khi diễn giải nhân tử thành độ nhạy của giá trị tối ưu theo ngân sách, vẫn cần các điều kiện để phép diễn giải vi phân có hiệu lực.

## 9. Một bảng chọn công cụ ban đầu

| Cấu trúc nhận diện được | Lựa chọn đầu tiên hợp lý | Điều cần kiểm tra |
| --- | --- | --- |
| Một biến, công thức đơn giản, miền liên tục | Đại số, đạo hàm, xét biên | Điểm dừng có phải cực tiểu? Có đạt được trên miền? |
| Một biến, lồi và đạo hàm liên tục đổi dấu | Chia đôi tìm nghiệm đạo hàm | Dấu ở hai đầu, điểm biên, tiêu chuẩn dừng |
| Miền hữu hạn rất nhỏ | Duyệt toàn bộ | Có duyệt đủ cấu hình hợp lệ không? |
| Mục tiêu và ràng buộc tuyến tính, biến thực | Quy hoạch tuyến tính | Khả thi, bị chặn, chứng nhận hoặc khoảng cách đối ngẫu |
| Biến nguyên hoặc nhị phân | Quy hoạch nguyên, tìm kiếm, thuật toán tổ hợp | Cận tối ưu, tính khả thi, khoảng cách với nghiệm tốt nhất |
| Mục tiêu lồi và ràng buộc giữ tính lồi | Phương pháp tối ưu lồi phù hợp | Điều kiện hội tụ, phần dư, chứng nhận dừng |
| Hàm trơn không lồi | Phương pháp cục bộ, nhiều điểm khởi tạo khi phù hợp | Chỉ bảo đảm địa phương nếu chưa có chứng minh khác |
| Hàm đánh giá bằng mô phỏng có nhiễu | Tối ưu ngẫu nhiên hoặc thiết kế thí nghiệm | Độ bất định, thiên lệch và chi phí lấy mẫu |
| Bài toán có cấu trúc đồ thị hoặc truy hồi rõ | Thuật toán chuyên biệt | Giả thiết của thuật toán và chứng minh tính đúng |

Bảng này là điểm bắt đầu, không thay cho phân tích cấu trúc. Chẳng hạn, một mô hình tuyến tính có hàng triệu biến nhưng ma trận rất thưa có thể cần cách giải khác một mô hình nhỏ và dày đặc.

## 10. Kiểm tra đầu ra theo loại bảo đảm cần có

### Tính khả thi

Đưa nghiệm trở lại các ràng buộc gốc. Với số dấu phẩy động, báo cáo độ vi phạm và dung sai, thay vì chỉ chuyển một phép so sánh gần đúng thành kết luận tuyệt đối.

Biến nguyên cần được kiểm tra tính nguyên; ràng buộc logic cần được kiểm tra theo đúng ngữ nghĩa. Một nghiệm có mục tiêu rất tốt nhưng vượt ngân sách vẫn không phải nghiệm hợp lệ.

### Tối ưu địa phương hay toàn cục?

Tìm bằng thuật toán nào không quan trọng bằng bảo đảm thực sự của kết quả:

- Duyệt đầy đủ miền hữu hạn cho chứng nhận toàn cục nếu giá trị được so đúng.
- Chứng minh tính lồi cùng điều kiện tối ưu phù hợp có thể cho chứng nhận toàn cục.
- Cận đối ngẫu hoặc cận nhánh cận cho phép đánh giá khoảng cách tối ưu.
- Một phương pháp cục bộ trên hàm không lồi thường chỉ cung cấp một ứng viên tốt hoặc bảo đảm cục bộ trong điều kiện cụ thể.

Nhiều lần khởi tạo có thể cải thiện kết quả thực nghiệm nhưng không tự biến thành chứng minh toàn cục.

### Điều kiện dừng có phản ánh mục tiêu không?

Một bước lặp nhỏ có thể do đã hội tụ, nhưng cũng có thể do kích thước bước quá nhỏ hoặc số học làm tròn. Gradient nhỏ có thể không phản ánh sai số nghiệm nhỏ trong bài toán có độ cong yếu. Với bài toán có ràng buộc, cần xét cả tính khả thi và điều kiện dừng phù hợp, không chỉ gradient của mục tiêu.

Nên báo cáo một trong các căn cứ phù hợp: cận sai số, khoảng cách đối ngẫu, chuẩn phần dư KKT, độ rộng khoảng chứa nghiệm hoặc cận trên và dưới của giá trị tối ưu.

### Độ nhạy của quyết định

Trong mô hình lô xử lý:

\[
b_0=\sqrt{a/c}.
\]

Nếu `a` tăng gấp bốn và `c` giữ nguyên, kích thước lô liên tục tối ưu tăng gấp hai. Nếu các tham số được ước lượng thiếu chính xác, cần kiểm tra xem quyết định nguyên có thay đổi nhiều không.

Đừng đánh đồng “tính được nghiệm đến mười chữ số” với “mô hình và tham số đáng tin đến mười chữ số”. Trong nhiều quyết định hệ thống, một vùng lựa chọn có chi phí gần tối ưu và ít nhạy với tham số có thể hữu ích hơn việc cố định vào một giá trị thập phân rất chính xác.

## 11. Những lỗi lựa chọn công cụ thường gặp

- **Lấy đạo hàm cho mọi mô hình:** miền rời rạc, điểm không trơn hoặc ràng buộc logic có thể cần công cụ khác.
- **Chỉ giải phương trình đạo hàm bằng 0:** bỏ sót biên và không phân biệt cực tiểu, cực đại, điểm yên ngựa.
- **Dùng làm tròn như một thuật toán tối ưu nguyên tổng quát:** nghiệm sau làm tròn có thể không khả thi.
- **Dùng thuật toán mạnh để bù mô hình sai:** bộ giải tối ưu chính xác vẫn có thể tối ưu một đại lượng không phản ánh mục tiêu thực tế.
- **Cộng các mục tiêu khác đơn vị mà không xác định trọng số:** kết quả phụ thuộc tùy tiện vào đơn vị đo.
- **Đánh đồng nghiệm tốt nhất đã tìm với nghiệm tối ưu:** cần cận, cấu trúc hoặc chứng minh để nối hai khái niệm này.
- **Bỏ qua chi phí đánh giá hàm:** một thuật toán ít vòng lặp vẫn có thể chậm nếu mỗi vòng gọi mô phỏng đắt.

## 12. Bài tập tự kiểm tra

1. Với \(C(b)=a/b+cb\), hãy xác định khi nào nghiệm liên tục trên `[1, B]` nằm ở biên trái hoặc biên phải.
2. Dùng hiệu \(C(b+1)-C(b)\) để mô tả trường hợp có hai kích thước lô nguyên cùng tối ưu.
3. Cho \(f(x)=|x|\) trên `[-1, 1]`. Vì sao giải phương trình `f'(x) = 0` không phải cách đầy đủ để tìm cực tiểu?
4. Với bài toán phân bổ hai tài nguyên, hãy dùng cận `24` và nghiệm `(4, 6)` để viết một chứng minh tối ưu có lượng từ rõ ràng.
5. Một chương trình báo nghiệm tốt nhất là `105`, đồng thời chứng minh mọi nghiệm khả thi có chi phí ít nhất `100`. Có thể kết luận khoảng cách tuyệt đối với tối ưu không vượt quá bao nhiêu? Có thể gọi `105` là giá trị tối ưu chưa?
6. Nếu mục tiêu được tính bằng một mô phỏng có dao động lớn hơn khác biệt giữa hai cấu hình, cần thay đổi thiết kế đánh giá như thế nào trước khi quyết định cấu hình nào tốt hơn?

Một lựa chọn phương pháp có căn cứ cần trả lời được: biến thuộc miền nào, cấu trúc nào được khai thác, giả thiết nào bảo đảm tính đúng và đầu ra mang loại chứng nhận gì. Từ đó, giải tích và tối ưu hóa trở thành những công cụ có vai trò rõ ràng trong quá trình mô hình hóa và xây dựng thuật toán.