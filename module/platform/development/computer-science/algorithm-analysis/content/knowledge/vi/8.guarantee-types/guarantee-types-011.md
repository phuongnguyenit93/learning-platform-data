# Nêu đúng nguồn ngẫu nhiên, miền lượng hóa và phạm vi bảo đảm

Khi một thuật toán có yếu tố ngẫu nhiên, câu “thuật toán chạy trong \(O(n\log n)\) thời gian” hoặc “thuật toán đúng với xác suất cao” vẫn chưa đủ để mô tả chính xác bảo đảm. Cần nói rõ xác suất đến từ đâu, phát biểu áp dụng cho đầu vào nào, và đại lượng nào được bảo đảm.

Một thuật toán có thể ngẫu nhiên hóa các lựa chọn bên trong dù đầu vào đã cố định. Một phân tích average-case có thể giả định đầu vào được lấy theo một phân phối. Một hệ thống cũng có thể nhận ngẫu nhiên từ môi trường như bộ băm có seed hoặc luồng yêu cầu. Các cách hiểu này tạo ra những mệnh đề toán học khác nhau.

Bài học xây dựng cách phát biểu bảo đảm bằng cách xác định nguồn ngẫu nhiên, thứ tự lượng hóa trên đầu vào và các biến ngẫu nhiên, rồi phân biệt worst-case, average-case, expected và high-probability. Các ví dụ quicksort và hashing cho thấy vì sao thiếu một trong các thành phần đó có thể làm kết luận sai hoặc bị hiểu rộng hơn điều đã chứng minh.

## 1. Một phát biểu bảo đảm cần những thành phần nào?

Khi đánh giá một thuật toán, trước hết xác định:

- **Đầu vào** \(x\): một thể hiện cụ thể của bài toán.
- **Kích thước** \(n=|x|\): thước đo đầu vào dùng trong phân tích.
- **Thuật toán** \(A\): cách xử lý đầu vào.
- **Nguồn ngẫu nhiên** \(R\): các bit ngẫu nhiên, seed, phân phối đầu vào hoặc yếu tố môi trường.
- **Đại lượng cần bảo đảm**: tính đúng đắn, thời gian, bộ nhớ, số phép toán, xác suất thất bại hoặc chất lượng nghiệm.
- **Miền lượng hóa**: bảo đảm đúng với mọi đầu vào, trung bình theo phân phối hay chỉ với một lớp đầu vào xác định.

Một phát biểu đủ rõ thường cho biết cả sáu thành phần này.

Ví dụ, câu “quicksort ngẫu nhiên có thời gian kỳ vọng \(O(n\log n)\)” cần được làm rõ: với mỗi đầu vào cố định có \(n\) phần tử, kỳ vọng được tính trên các lựa chọn pivot ngẫu nhiên của thuật toán. Khi phát biểu theo cách này, ta không giả định đầu vào tự nhiên là ngẫu nhiên.

## 2. Phân biệt các nguồn ngẫu nhiên

Không phải mọi xác suất trong phân tích thuật toán đều đến từ cùng một nguồn. Có thể gặp ba loại chính.

### 2.1. Ngẫu nhiên từ thuật toán

Thuật toán tự lấy các bit ngẫu nhiên để quyết định cách thực hiện, chẳng hạn:

- Chọn pivot ngẫu nhiên trong quicksort.
- Chọn hàm băm ngẫu nhiên từ một họ hàm.
- Chọn mẫu ngẫu nhiên trong thuật toán xấp xỉ.
- Tung đồng xu để chọn nhánh trong thuật toán tìm kiếm.

Với đầu vào \(x\) đã cố định, kết quả chạy vẫn có thể thay đổi theo các bit ngẫu nhiên \(R\). Ta ký hiệu:

\[
A(x;R).
\]

Thời gian chạy cũng là biến ngẫu nhiên:

\[
T_A(x;R).
\]

Khi phân tích riêng nguồn ngẫu nhiên nội bộ, xác suất và kỳ vọng được lấy theo phân phối của \(R\), với \(x\) giữ cố định.

### 2.2. Ngẫu nhiên từ đầu vào

Một thuật toán có thể hoàn toàn xác định nhưng được phân tích trên đầu vào ngẫu nhiên. Khi đó, ta giả định:

\[
X\sim D_n,
\]

trong đó \(D_n\) là phân phối trên các đầu vào kích thước \(n\).

Ví dụ, phân tích average-case của insertion sort thường xét số nghịch thế hoặc thứ tự phần tử khi hoán vị đầu vào được chọn đều. Thuật toán không cần tung đồng xu; tính ngẫu nhiên nằm trong mô hình dữ liệu đầu vào.

Kỳ vọng thời gian lúc này là:

\[
\mathbb E_{X\sim D_n}[T_A(X)].
\]

Kết luận phụ thuộc vào phân phối \(D_n\). Nếu dữ liệu thực tế có phân phối khác, bảo đảm average-case đó có thể không mô tả đúng môi trường sử dụng.

### 2.3. Ngẫu nhiên từ môi trường hoặc hệ thống

Một số nguồn ngẫu nhiên nằm ngoài logic chính của thuật toán:

- Seed do hệ điều hành hoặc thư viện cung cấp.
- Hàm băm có khóa được sinh lúc khởi động.
- Thứ tự yêu cầu đến máy chủ.
- Lỗi truyền thông hoặc độ trễ mạng.
- Bộ lập lịch hoặc các tác vụ đồng thời.

Nếu các yếu tố này ảnh hưởng đến kết quả đo, cần xác định chúng có được mô hình hóa như biến ngẫu nhiên hay được giữ cố định.

Không nên gộp ngẫu nhiên của môi trường vào ngẫu nhiên nội bộ mà không nêu giả định. Một bảo đảm về thuật toán có thể không bao gồm nhiễu phần cứng, mất kết nối hoặc hành vi của tác nhân bên ngoài.

### 2.4. Khi có nhiều nguồn ngẫu nhiên

Giả sử đầu vào \(X\) được lấy từ phân phối \(D_n\), còn thuật toán dùng bit ngẫu nhiên \(R\). Có thể xét:

\[
\Pr_{X\sim D_n,\ R}[A(X;R)\text{ thành công}].
\]

Nếu \(X\) và \(R\) độc lập, phân phối chung là tích của hai phân phối. Nếu chúng phụ thuộc nhau, phải nêu phân phối chung hoặc cơ chế tạo dữ liệu và seed.

Một phát biểu khác là:

\[
\forall x\in\mathcal X_n,\quad
\Pr_R[A(x;R)\text{ thành công}]\geq1-\varepsilon(n).
\]

Phát biểu thứ hai mạnh hơn về phạm vi đầu vào: nó yêu cầu xác suất thành công đủ lớn cho từng đầu vào cố định, không chỉ trung bình trên dữ liệu được lấy theo \(D_n\).

## 3. Miền lượng hóa: “mọi đầu vào” hay “đầu vào ngẫu nhiên”?

Đây là điểm quan trọng nhất khi đọc một bảo đảm xác suất. Thứ tự của các lượng từ có thể thay đổi hoàn toàn ý nghĩa.

### 3.1. Bảo đảm cho mọi đầu vào cố định

Với thuật toán ngẫu nhiên \(A\), một bảo đảm đúng cho mọi đầu vào có dạng:

\[
\boxed{
\forall x\in\mathcal X_n,\quad
\Pr_R[E(x,R)]\geq1-\varepsilon(n)
}
\]

Trong đó \(E(x,R)\) là sự kiện cần bảo đảm, chẳng hạn thuật toán trả lời đúng hoặc chạy không quá một ngưỡng thời gian.

Ta cố định \(x\) trước, sau đó xét xác suất theo các lựa chọn ngẫu nhiên của thuật toán. Đầu vào có thể do một đối thủ chọn, miễn là đối thủ chọn trước khi biết các bit ngẫu nhiên mà thuật toán sẽ sử dụng.

Đây là cách phát biểu thường dùng cho bảo đảm worst-case theo đầu vào nhưng có xác suất theo thuật toán.

### 3.2. Bảo đảm trung bình theo phân phối đầu vào

Một bảo đảm average-case có dạng:

\[
\boxed{
\Pr_{X\sim D_n}[E(X)]\geq1-\varepsilon(n)
}
\]

hoặc với thời gian:

\[
\mathbb E_{X\sim D_n}[T_A(X)].
\]

Phát biểu này chỉ nói về các đầu vào theo phân phối \(D_n\). Một số đầu vào hiếm có thể có hành vi rất xấu mà không làm kỳ vọng hoặc xác suất trung bình thay đổi nhiều.

Nếu thuật toán cũng dùng ngẫu nhiên nội bộ, phát biểu đầy đủ có thể là:

\[
\Pr_{X\sim D_n,\ R}[E(X,R)]\geq1-\varepsilon(n).
\]

Đây là xác suất đồng thời trên đầu vào và bit ngẫu nhiên.

### 3.3. Hai phát biểu không tương đương

Xét một thuật toán có hai loại đầu vào cùng kích thước:

- Với 99% đầu vào theo \(D_n\), thuật toán thành công.
- Với 1% đầu vào còn lại, thuật toán luôn thất bại.

Khi đó xác suất thành công trung bình theo \(D_n\) là 99%. Nhưng không thể kết luận rằng với mọi đầu vào cố định, thuật toán có xác suất thành công 99%.

Một đầu vào thuộc nhóm 1% có xác suất thành công bằng 0. Vì vậy:

\[
\Pr_{X\sim D_n,R}[E(X,R)]\geq0.99
\]

không suy ra:

\[
\forall x,\quad\Pr_R[E(x,R)]\geq0.99.
\]

### 3.4. Bảng phân biệt miền lượng hóa

| Cách phát biểu | Điều được cố định | Xác suất hoặc kỳ vọng lấy trên |
|---|---|---|
| Với mọi đầu vào, thuật toán ngẫu nhiên | Đầu vào \(x\) bất kỳ | Bit ngẫu nhiên \(R\) |
| Average-case của thuật toán xác định | Thuật toán cố định | Đầu vào \(X\sim D_n\) |
| Average-case của thuật toán ngẫu nhiên | Phân phối đầu vào và thuật toán | Cả \(X\) và \(R\) |
| Worst-case theo mọi kết quả ngẫu nhiên | Đầu vào và seed bất kỳ | Không lấy trung bình; xét mọi \(x,R\) |

## 4. Worst-case, average-case và expected là những khái niệm khác nhau

Các thuật ngữ này trả lời những câu hỏi khác nhau. “Worst-case” mô tả miền đầu vào hoặc kết quả chạy đang được lấy cực đại. “Average-case” cần một phân phối đầu vào. “Expected” nói rằng ta lấy kỳ vọng trên một biến ngẫu nhiên đã xác định.

### 4.1. Worst-case thời gian của thuật toán xác định

Với thuật toán xác định, thời gian chỉ phụ thuộc đầu vào. Worst-case ở kích thước \(n\) là:

\[
T_{\mathrm{worst}}(n)
=
\max_{x\in\mathcal X_n}T_A(x).
\]

Đây là thời gian lớn nhất trên mọi đầu vào hợp lệ có kích thước \(n\).

### 4.2. Average-case thời gian

Nếu đầu vào được lấy theo phân phối \(D_n\), average-case là:

\[
T_{\mathrm{avg}}(n)
=
\mathbb E_{X\sim D_n}[T_A(X)].
\]

Không có phân phối \(D_n\) thì phát biểu average-case chưa đầy đủ. Phân phối đều trên các hoán vị, phân phối dữ liệu gần sắp xếp và phân phối từ nhật ký sản xuất có thể cho kết quả khác nhau.

### 4.3. Expected time của thuật toán ngẫu nhiên trên đầu vào cố định

Với thuật toán ngẫu nhiên, thời gian là \(T_A(x;R)\). Kỳ vọng trên ngẫu nhiên nội bộ cho đầu vào cố định \(x\):

\[
\mathbb E_R[T_A(x;R)].
\]

Nếu muốn bảo đảm cho đầu vào xấu nhất, ta lấy cực đại sau khi tính kỳ vọng:

\[
\boxed{
\max_{x\in\mathcal X_n}\mathbb E_R[T_A(x;R)]
}.
\]

Đây thường được gọi là worst-case expected running time. Nó cho phép thuật toán có những lần chạy chậm, nhưng yêu cầu kỳ vọng không vượt cận cho mọi đầu vào cố định.

### 4.4. Expected time trên phân phối đầu vào và bit ngẫu nhiên

Nếu cả đầu vào và thuật toán đều ngẫu nhiên:

\[
\mathbb E_{X\sim D_n,\ R}[T_A(X;R)].
\]

Đây là kỳ vọng theo phân phối chung. Nó không đồng nghĩa với worst-case expected time.

Tổng quát, luôn cần ghi rõ thứ tự lấy cực đại, kỳ vọng và xác suất. Ví dụ:

\[
\max_x\mathbb E_R[T_A(x;R)]
\]

khác với:

\[
\mathbb E_R\left[\max_x T_A(x;R)\right].
\]

Biểu thức thứ hai cho phép chọn đầu vào xấu nhất sau khi đã biết kết quả ngẫu nhiên; nó mô tả một đối thủ mạnh hơn.

## 5. Bảo đảm xác suất cao (with high probability)

Một thuật toán có thể không chỉ có thời gian kỳ vọng tốt mà còn có xác suất rất cao chạy trong một ngưỡng thời gian.

Một phát biểu thường dùng là:

\[
\boxed{
\Pr_R[T_A(x;R)\leq c\,g(n)]
\geq1-\frac1{n^d}
}
\]

với mọi đầu vào \(x\) trong miền đã nêu, và các hằng số \(c,d>0\).

Khi đó, ta nói thời gian là \(O(g(n))\) với xác suất cao (with high probability, w.h.p.) theo nguồn ngẫu nhiên \(R\), trên miền đầu vào đã xác định.

### 5.1. “Xác suất cao” cần có cận cụ thể

Cụm từ “xác suất cao” không tự cho biết xác suất thất bại giảm nhanh đến mức nào. Cần nêu một cận như:

\[
1-\frac1n,\qquad
1-\frac1{n^3},\qquad
1-e^{-\Theta(n)}.
\]

Các cận này có tốc độ hội tụ khác nhau. Một bài toán có thể chỉ cần xác suất thành công 0.99 cho mỗi lần chạy, trong khi hệ thống chạy hàng triệu lần cần xác suất thất bại nhỏ hơn nhiều.

Trong tài liệu, w.h.p. thường có nghĩa xác suất ít nhất \(1-n^{-c}\) với một hằng số \(c>0\). Nhưng cần nêu rõ \(c\) hoặc dạng cận thất bại nếu kết quả phụ thuộc vào nó.

### 5.2. Kỳ vọng tốt không tự động cho w.h.p.

Giả sử:

\[
\mathbb E[T]\leq g(n).
\]

Bất đẳng thức Markov cho:

\[
\Pr[T\geq c\,g(n)]\leq\frac1c.
\]

Với \(c\) là hằng số, cận này chỉ cho xác suất thất bại bị chặn bởi một hằng số. Nó không tự động cho cận dạng \(n^{-d}\).

Muốn chứng minh w.h.p., thường cần một cận đuôi mạnh hơn, chẳng hạn Chernoff, Hoeffding, Azuma hoặc một lập luận cấu trúc riêng. Không nên thay chữ “expected” bằng “with high probability” nếu chưa có chứng minh bổ sung.

### 5.3. Bảo đảm w.h.p. có thể áp dụng cho thời gian hoặc tính đúng đắn

Hai phát biểu sau khác nhau:

\[
\Pr_R[A(x;R)=f(x)]\geq1-\delta(n)
\]

là bảo đảm về tính đúng đắn.

\[
\Pr_R[T_A(x;R)\leq g(n)]\geq1-\delta(n)
\]

là bảo đảm về thời gian.

Một thuật toán có thể luôn đúng nhưng đôi khi chạy lâu; cũng có thể chạy nhanh nhưng đôi khi trả lời sai. Nếu cần cả hai, phải phát biểu và chứng minh riêng, hoặc dùng xác suất của giao hai sự kiện.

Theo bất đẳng thức hợp:

\[
\Pr[\text{sai hoặc quá thời gian}]
\leq
\Pr[\text{sai}]+\Pr[\text{quá thời gian}].
\]

## 6. Monte Carlo và Las Vegas

Hai lớp thuật toán ngẫu nhiên thường được phân biệt theo việc chúng đánh đổi tính đúng đắn hay thời gian.

### 6.1. Thuật toán Monte Carlo

Thuật toán Monte Carlo có thời gian chạy được giới hạn hoặc có cận tài nguyên đã nêu, nhưng có thể trả lời sai với xác suất nhỏ.

Với bài toán quyết định có hàm đúng \(f(x)\), một bảo đảm bounded-error thường có dạng:

\[
\forall x,\quad
\Pr_R[A(x;R)=f(x)]\geq1-\varepsilon.
\]

Nếu \(\varepsilon<1/2\), thuật toán tốt hơn đoán ngẫu nhiên trong mô hình bài toán quyết định nhị phân. Có thể phân biệt:

- **Sai số một phía:** chỉ có thể sai theo một hướng, chẳng hạn có thể báo “có” sai nhưng không bao giờ báo “không” khi đáp án đúng là “có”.
- **Sai số hai phía:** có thể sai ở cả hai loại đáp án.

Cần nêu hướng sai nếu điều đó quan trọng cho ứng dụng.

### 6.2. Thuật toán Las Vegas

Thuật toán Las Vegas luôn trả lời đúng, nhưng thời gian chạy là biến ngẫu nhiên.

Một bảo đảm điển hình:

\[
\forall x,\quad
\Pr_R[A(x;R)=f(x)]=1
\]

và:

\[
\forall x,\quad
\mathbb E_R[T_A(x;R)]\leq g(n).
\]

Có thể có những lần chạy rất lâu, nhưng kết quả cuối cùng luôn đúng theo mô hình thuật toán. Nếu thuật toán có xác suất không kết thúc dương, phải nêu riêng điều kiện kết thúc gần chắc chắn và kỳ vọng thời gian hữu hạn.

### 6.3. Bảng so sánh

| Thuộc tính | Monte Carlo | Las Vegas |
|---|---|---|
| Tính đúng đắn | Có xác suất sai được chặn | Luôn đúng theo mô hình |
| Thời gian | Thường có cận chạy đã định | Là biến ngẫu nhiên |
| Đại lượng thường báo cáo | Xác suất sai và thời gian | Kỳ vọng hoặc phân phối thời gian |
| Câu hỏi chính | Có thể sai bao nhiêu? | Có thể phải chạy lâu đến mức nào? |

Tên gọi phân loại loại đánh đổi. Một thuật toán cụ thể vẫn cần nêu cận thời gian, xác suất sai và miền đầu vào chính xác.

## 7. Ví dụ: quicksort chọn pivot ngẫu nhiên

Quicksort phân hoạch mảng quanh một pivot, sau đó sắp xếp đệ quy hai phần. Nếu luôn chọn phần tử đầu làm pivot, đầu vào đã sắp xếp có thể gây phân hoạch rất lệch và thời gian \(\Theta(n^2)\).

Khi chọn pivot ngẫu nhiên, ta có thể phát biểu:

> Với mọi mảng đầu vào cố định gồm \(n\) phần tử phân biệt, nếu mỗi lần chọn pivot đều và độc lập trong đoạn đang xét, số phép so sánh kỳ vọng của quicksort là \(O(n\log n)\), trong đó kỳ vọng lấy trên các lựa chọn pivot ngẫu nhiên.

Đây là bảo đảm worst-case theo đầu vào nhưng expected theo ngẫu nhiên nội bộ.

### 7.1. Vì sao không phải worst-case thời gian \(O(n\log n)\)?

Với một chuỗi lựa chọn pivot không thuận lợi, thuật toán vẫn có thể liên tục chọn phần tử nhỏ nhất hoặc lớn nhất. Khi đó kích thước hai nhánh lần lượt là 0 và \(n-1\), và truy hồi thời gian trở thành:

\[
T(n)=T(n-1)+\Theta(n).
\]

Tổng chi phí:

\[
T(n)=\Theta(n^2).
\]

Vì vậy, random pivot không loại bỏ mọi lần chạy bậc hai. Nó làm cho các chuỗi lựa chọn xấu đủ hiếm để kỳ vọng trên random coins là \(O(n\log n)\).

### 7.2. Đầu vào ngẫu nhiên là một giả định khác

Có hai cách tạo ra một phân tích tốt:

1. Giữ đầu vào cố định, chọn pivot ngẫu nhiên.
2. Dùng quicksort xác định nhưng giả định đầu vào là một hoán vị ngẫu nhiên theo phân phối đều.

Hai cách có thể cho cùng bậc kỳ vọng, nhưng nguồn ngẫu nhiên khác nhau. Cách thứ nhất bảo đảm cho từng đầu vào cố định khi lấy kỳ vọng trên pivot. Cách thứ hai chỉ là average-case theo phân phối hoán vị.

### 7.3. Đối thủ thích nghi

Bảo đảm cho đầu vào cố định giả định đầu vào được chọn trước khi thuật toán tiết lộ các lựa chọn ngẫu nhiên. Nếu một đối thủ quan sát được pivot hoặc trạng thái ngẫu nhiên rồi mới quyết định dữ liệu tiếp theo, phân phối đầu vào có thể phụ thuộc vào \(R\).

Khi đó, phát biểu “với mọi đầu vào cố định” không còn đủ để mô tả mô hình. Cần xác định đối thủ là:

- **Oblivious:** chọn đầu vào trước khi biết các bit ngẫu nhiên.
- **Adaptive:** có thể quan sát một phần hành vi ngẫu nhiên rồi chọn hành động tiếp theo.

Một thuật toán có thể có bảo đảm tốt trước đối thủ oblivious nhưng không giữ nguyên bảo đảm trước đối thủ adaptive.

## 8. Ví dụ: hashing với họ hàm băm phổ dụng

Giả sử ta chọn ngẫu nhiên một hàm băm \(h\) từ một họ hàm có tính phổ dụng. Với hai khóa phân biệt \(x\neq y\), tính chất phổ dụng có thể bảo đảm:

\[
\Pr_h[h(x)=h(y)]\leq\frac1m,
\]

trong đó \(m\) là số bucket và xác suất lấy trên việc chọn hàm băm \(h\).

Nếu tập khóa \(S\) đã cố định trước khi chọn \(h\), số khóa khác va chạm với một khóa \(x\in S\) có kỳ vọng:

\[
\begin{aligned}
\mathbb E_h[\text{collisions}(x)]
&=\sum_{y\in S\setminus\{x\}}
\Pr_h[h(x)=h(y)]\\
&\leq\frac{|S|-1}{m}.
\end{aligned}
\]

Nếu hệ số tải \(\alpha=|S|/m\) bị chặn, số va chạm kỳ vọng trên mỗi khóa là \(O(1)\). Trong mô hình chaining, điều này hỗ trợ bảo đảm kỳ vọng \(O(1+\alpha)\) cho thao tác tìm kiếm với khóa được cố định độc lập với hàm băm ngẫu nhiên.

### 8.1. Phạm vi của bảo đảm hashing

Kết luận trên không nói rằng mọi bucket luôn có độ dài hằng số. Một lần chọn hàm băm vẫn có thể tạo nhiều va chạm. Bảo đảm là về kỳ vọng của số va chạm theo họ hàm băm.

Nếu đối thủ biết chính xác hàm băm đã chọn rồi mới tạo các khóa, họ có thể cố ý chọn nhiều khóa cùng bucket. Khi đó giả định tập khóa cố định độc lập với \(h\) bị vi phạm.

Vì vậy, khi công bố hiệu năng hashing, cần nêu:

- Họ hàm băm và tính chất xác suất được giả định.
- Hàm băm được chọn khi nào.
- Tập khóa được cố định trước hay có thể thích nghi theo hàm băm.
- Số bucket và hệ số tải.
- Bảo đảm là kỳ vọng, xác suất cao hay worst-case.

## 9. Khuếch đại xác suất thành công

Một thuật toán Monte Carlo có xác suất thành công cơ sở \(1-\varepsilon\) có thể được chạy độc lập nhiều lần để giảm xác suất sai, nếu các lần chạy sử dụng nguồn ngẫu nhiên độc lập và ta biết cách kết hợp kết quả.

### 9.1. Sai số hai phía và biểu quyết đa số

Giả sử mỗi lần chạy trả lời đúng với xác suất ít nhất \(2/3\), độc lập có điều kiện trên đầu vào cố định. Chạy \(k\) lần với \(k\) lẻ và lấy đa số.

Thuật toán đa số sai chỉ khi hơn một nửa lần chạy sai. Bất đẳng thức Chernoff cho một cận dạng:

\[
\Pr[\text{đa số sai}]
\leq e^{-c k}
\]

với một hằng số \(c>0\) khi xác suất đúng cơ sở được chặn cách \(1/2\) một hằng số.

Để xác suất sai không vượt \(\delta\), chỉ cần:

\[
k=O(\log(1/\delta)).
\]

Nếu thời gian mỗi lần chạy là \(t(n)\), tổng thời gian tăng thành \(O(t(n)\log(1/\delta))\).

### 9.2. Sai số một phía

Nếu thuật toán không bao giờ tạo một loại câu trả lời sai, có thể kết hợp các lần chạy đơn giản hơn.

Ví dụ, nếu thuật toán chỉ có thể báo dương tính giả với xác suất tối đa \(\varepsilon\), còn khi đáp án thật là “có” thì luôn tìm được chứng cứ hợp lệ, ta có thể chạy độc lập \(k\) lần và chấp nhận nếu bất kỳ lần nào tìm được chứng cứ.

Với đầu vào có đáp án “không”, xác suất tất cả lần chạy đều báo dương tính giả là tối đa:

\[
\varepsilon^k.
\]

Chọn:

\[
k\geq\frac{\ln\delta}{\ln\varepsilon}
\]

sẽ làm xác suất dương tính giả không vượt \(\delta\). Cách kết hợp phải phù hợp với hướng sai một phía; không thể áp dụng cùng quy tắc cho mọi thuật toán.

### 9.3. Độc lập là giả định quan trọng

Chạy lại cùng thuật toán với cùng seed không tạo ra các thử nghiệm độc lập. Nếu các lần chạy dùng chung trạng thái ngẫu nhiên hoặc phụ thuộc lẫn nhau, cận Chernoff có thể không áp dụng.

Cần nêu rõ mỗi lần lặp lấy bit ngẫu nhiên mới độc lập, hoặc dùng một lập luận khác chứng minh sự phụ thuộc không làm hỏng cận.

## 10. Kết hợp nhiều bảo đảm bằng union bound

Một thuật toán hoặc hệ thống có thể cần nhiều sự kiện cùng đúng: không có lỗi, thời gian dưới ngưỡng, bộ nhớ dưới giới hạn, và mọi truy vấn đều đáp ứng điều kiện.

Nếu các sự kiện xấu là \(E_1,\ldots,E_k\), bất đẳng thức hợp cho:

\[
\Pr\left[\bigcup_{i=1}^{k}E_i\right]
\leq\sum_{i=1}^{k}\Pr[E_i].
\]

Không cần các sự kiện độc lập để dùng union bound.

Ví dụ, nếu mỗi trong \(n\) sự kiện có xác suất thất bại không quá \(\delta/n\), thì:

\[
\Pr[\text{ít nhất một sự kiện thất bại}]
\leq n\cdot\frac{\delta}{n}
=\delta.
\]

Đây là cách chuyển bảo đảm cho từng thao tác thành bảo đảm cho toàn bộ một chuỗi thao tác. Nhưng phải xác định rõ mỗi xác suất thành phần đang lấy trên cùng nguồn ngẫu nhiên hay trên các nguồn khác nhau.

## 11. Đọc một phát biểu bảo đảm và viết lại cho đầy đủ

Khi gặp một câu như “thuật toán có thời gian \(O(n\log n)\) với xác suất cao”, hãy đặt các câu hỏi sau:

1. Đầu vào có cố định hay được lấy theo phân phối?
2. Bit ngẫu nhiên đến từ thuật toán, môi trường hay cả hai?
3. Xác suất lấy trên biến ngẫu nhiên nào?
4. Bảo đảm đúng cho mọi đầu vào kích thước \(n\), hay chỉ trung bình theo một phân phối?
5. Đại lượng được bảo đảm là thời gian, bộ nhớ, tính đúng đắn hay chất lượng nghiệm?
6. Cận xác suất thất bại là hằng số, \(1/n^c\), hay hàm mũ?
7. Có giả định độc lập giữa các lần chạy hoặc giữa các biến ngẫu nhiên không?
8. Đối thủ có được quan sát kết quả ngẫu nhiên trước khi chọn đầu vào không?
9. Cận áp dụng cho một lần chạy, một thao tác hay toàn bộ chuỗi thao tác?
10. Mô hình chi phí là số phép toán đơn vị, bit, I/O hay thời gian thực nghiệm?

Một mẫu phát biểu rõ ràng:

> Với mọi đầu vào cố định \(x\) có kích thước \(n\), khi thuật toán chọn các bit ngẫu nhiên độc lập theo phân phối đã nêu, xác suất trả lời sai không vượt \(\varepsilon(n)\). Kỳ vọng số phép toán, lấy trên các bit ngẫu nhiên và giữ \(x\) cố định, không vượt \(g(n)\).

Mẫu này tách riêng tính đúng đắn và thời gian. Nếu chỉ có một trong hai bảo đảm, bỏ phần không được chứng minh thay vì ngầm suy diễn.

## 12. Những lỗi thường gặp

- **Nói “ngẫu nhiên” nhưng không chỉ ra nguồn.** Cần phân biệt random coins của thuật toán với phân phối đầu vào.
- **Dùng average-case mà không nêu phân phối.** Kỳ vọng theo phân phối nào là một phần của giả định.
- **Đổi \(\forall x\) thành trung bình theo \(X\).** Bảo đảm trung bình không tự động đúng cho mọi đầu vào.
- **Gọi expected time là worst-case time.** Kỳ vọng trên bit ngẫu nhiên vẫn có thể có những lần chạy chậm hơn nhiều.
- **Đồng nhất expected với w.h.p.** Kỳ vọng tốt không tự cho cận đuôi xác suất cao.
- **Nói “xác suất cao” mà không nêu cận thất bại.** Cần chỉ ra xác suất là \(1-n^{-c}\), \(1-\delta\) hay một dạng cụ thể khác.
- **Quên phân biệt thời gian và tính đúng đắn.** Chạy nhanh không có nghĩa trả lời đúng; luôn đúng không có nghĩa chạy nhanh.
- **Giả định các lần chạy độc lập mà không bảo đảm seed độc lập.** Khuếch đại xác suất cần điều kiện độc lập hoặc một chứng minh thay thế.
- **Bỏ qua mô hình đối thủ.** Đầu vào cố định trước seed và đầu vào thích nghi theo seed có thể cho bảo đảm khác nhau.
- **Khái quát bảo đảm của một phân phối sang dữ liệu sản xuất.** Cần kiểm tra phân phối thực tế có phù hợp giả định hay không.
- **Không nói rõ đại lượng đo.** Số phép toán, bit thao tác, bộ nhớ, số lần truy cập và thời gian thực không phải một đại lượng.

## 13. Câu hỏi tự kiểm tra

1. Một thuật toán dùng pivot ngẫu nhiên có nguồn ngẫu nhiên nằm ở đâu nếu đầu vào đã cố định?
2. Phân tích average-case của thuật toán xác định lấy kỳ vọng trên biến nào?
3. Vì sao \(\forall x\,\Pr_R[E(x,R)]\geq1-\varepsilon\) mạnh hơn bảo đảm trung bình theo \(X\sim D_n\)?
4. Worst-case expected time khác worst-case time trên mọi kết quả ngẫu nhiên như thế nào?
5. “Thời gian \(O(n\log n)\) với xác suất cao” cần nêu thêm những gì?
6. Vì sao expected time \(O(n\log n)\) không tự động chứng minh thời gian \(O(n\log n)\) w.h.p.?
7. Monte Carlo khác Las Vegas ở cách đánh đổi tính đúng đắn và thời gian ra sao?
8. Quicksort chọn pivot ngẫu nhiên có thể có thời gian \(\Theta(n^2)\) trong một lần chạy hay không, dù kỳ vọng là \(O(n\log n)\)?
9. Bảo đảm hashing theo họ hàm phổ dụng dựa trên giả định nào về tập khóa và thời điểm chọn hàm?
10. Vì sao khuếch đại bằng biểu quyết đa số cần các lần chạy độc lập?
11. Union bound có cần các sự kiện độc lập không?
12. Đối thủ adaptive khác oblivious ở quyền quan sát và thời điểm chọn đầu vào như thế nào?

Một bảo đảm thuật toán chỉ có ý nghĩa khi nguồn ngẫu nhiên, miền lượng hóa và đại lượng được đo được nêu rõ. Việc viết đúng các lượng từ và giả định giúp phân biệt một thuật toán tốt trung bình với thuật toán có bảo đảm cho mọi đầu vào, đồng thời ngăn việc diễn giải quá mức từ một kết quả kỳ vọng hoặc xác suất cao.

