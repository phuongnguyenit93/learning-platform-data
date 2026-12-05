# Phân biệt trung bình theo đầu vào với kỳ vọng theo lựa chọn ngẫu nhiên

Khi phân tích một thuật toán, cụm từ “thời gian trung bình” có thể chỉ hai cách lấy trung bình rất khác nhau. Ta có thể lấy trung bình trên **các đầu vào** theo một phân phối đã chọn, hoặc lấy kỳ vọng trên **các lựa chọn ngẫu nhiên mà thuật toán tự thực hiện**. Hai cách này trả lời hai câu hỏi khác nhau và dẫn đến những bảo đảm khác nhau.

Ví dụ, tìm kiếm tuyến tính trên một mảng có thể cần ít phép so sánh nếu giá trị cần tìm thường nằm gần đầu mảng. Đây là phân tích theo phân phối đầu vào. Ngược lại, quicksort ngẫu nhiên có thể chọn chốt ngẫu nhiên ngay cả khi mảng đầu vào đã cố định. Đây là kỳ vọng theo lựa chọn ngẫu nhiên của thuật toán.

Bài học thuộc môn **Computer Science Algorithm Analysis**, tập trung vào tính đúng đắn, thời gian và bộ nhớ của thuật toán theo quy mô đầu vào. Ta sẽ mô hình hóa riêng hai nguồn ngẫu nhiên, xây dựng công thức kỳ vọng có điều kiện, phân tích ví dụ, và học cách đọc chính xác các phát biểu như “trung bình”, “kỳ vọng” và “trường hợp xấu nhất”.

Sau bài học, bạn có thể:

- Xác định biến ngẫu nhiên đến từ đầu vào hay từ chính thuật toán.
- Viết kỳ vọng chi phí theo phân phối đầu vào cho thuật toán tất định.
- Viết kỳ vọng theo các lựa chọn ngẫu nhiên khi giữ cố định đầu vào.
- Phân biệt kỳ vọng trên đầu vào, kỳ vọng trên lựa chọn ngẫu nhiên và kỳ vọng trên cả hai.
- Nhận biết khác biệt giữa thời gian kỳ vọng, thời gian xấu nhất và bảo đảm xác suất cao.
- Trình bày kết quả phân tích kèm giả thiết phân phối và mô hình ngẫu nhiên rõ ràng.

## 1. Hai nguồn ngẫu nhiên khác nhau

Để phân tích một thuật toán, trước tiên hãy xác định điều gì thay đổi giữa các lần chạy.

**Nguồn thứ nhất là đầu vào.** Với các đầu vào có cùng kích thước \(n\), thuật toán có thể chạy nhanh hoặc chậm tùy nội dung đầu vào. Ta có thể mô tả cách các đầu vào xuất hiện bằng một phân phối xác suất \(D_n\). Kỳ vọng theo phân phối này thường được gọi là phân tích trung bình theo đầu vào (average-case analysis).

**Nguồn thứ hai là lựa chọn ngẫu nhiên của thuật toán.** Thuật toán có thể tung đồng xu, chọn một chỉ số ngẫu nhiên, lấy mẫu hoặc dùng một hạt giống ngẫu nhiên. Khi giữ đầu vào cố định, các lần chạy vẫn có thể có chi phí khác nhau. Kỳ vọng theo các lựa chọn nội bộ này là expected running time của thuật toán ngẫu nhiên trên đầu vào đó.

Hai nguồn có thể cùng xuất hiện. Một thuật toán ngẫu nhiên có thể được chạy trên dữ liệu lấy từ một phân phối. Khi ấy, ta có thể lấy kỳ vọng theo cả phân phối đầu vào và các lựa chọn ngẫu nhiên của thuật toán.

### Bảng phân biệt nhanh

| Câu hỏi | Đại lượng được lấy trung bình | Điều được giữ cố định |
|---|---|---|
| Trung bình theo đầu vào | Các đầu vào cùng kích thước theo phân phối \(D_n\) | Thuật toán và quy tắc chạy |
| Kỳ vọng theo lựa chọn ngẫu nhiên | Các kết quả ngẫu nhiên nội bộ của thuật toán | Đầu vào cụ thể |
| Kỳ vọng kết hợp | Cả đầu vào và lựa chọn ngẫu nhiên | Mô hình thuật toán và phân phối đã nêu |
| Trường hợp xấu nhất | Không lấy trung bình; chọn đầu vào có chi phí lớn nhất | Tập đầu vào được xét |

Điểm mấu chốt: một thuật toán tất định không có lựa chọn ngẫu nhiên nội bộ, nhưng vẫn có thể có thời gian trung bình theo đầu vào. Ngược lại, một thuật toán ngẫu nhiên có thể có kỳ vọng thời gian trên từng đầu vào cố định, kể cả khi không giả định đầu vào được chọn ngẫu nhiên.

## 2. Mô hình toán học cho hai loại kỳ vọng

Gọi \(x\) là một đầu vào có kích thước \(n\). Ký hiệu \(T(x)\) là chi phí chạy thuật toán trên đầu vào đó.

### 2.1. Trung bình theo phân phối đầu vào

Với thuật toán tất định, chi phí \(T(x)\) được xác định khi biết \(x\). Nếu đầu vào được lấy theo phân phối \(D_n\), thời gian trung bình là:

\[
\boxed{
\mathbb{E}_{x\sim D_n}[T(x)]
=
\sum_{x\in\mathcal{I}_n}D_n(x)\,T(x)
}
\]

Trong đó:

- \(\mathcal{I}_n\) là tập các đầu vào hợp lệ có kích thước \(n\).
- \(D_n(x)\) là xác suất đầu vào bằng \(x\).
- Tổng xác suất trên mọi đầu vào bằng \(1\).

Nếu tập đầu vào liên tục, tổng được thay bằng tích phân theo phân phối tương ứng.

Kết quả phụ thuộc vào \(D_n\). Cùng một thuật toán có thể có thời gian trung bình khác nhau dưới hai phân phối đầu vào khác nhau. Vì vậy, không có một giá trị “trung bình” duy nhất nếu chưa nêu cách chọn đầu vào.

### 2.2. Kỳ vọng theo lựa chọn ngẫu nhiên của thuật toán

Với thuật toán ngẫu nhiên, ký hiệu \(\omega\) biểu diễn toàn bộ các lựa chọn ngẫu nhiên trong một lần chạy, chẳng hạn dãy kết quả tung đồng xu hoặc các chỉ số được chọn.

Chi phí được viết thành \(T(x,\omega)\). Khi đầu vào \(x\) đã cố định, kỳ vọng thời gian là:

\[
\boxed{
\mathbb{E}_{\omega}[T(x,\omega)\mid x]
}
\]

Ta có thể bỏ phần điều kiện khi đã nói rõ rằng đầu vào đang được giữ cố định:

\[
\mathbb{E}_{\omega}[T(x,\omega)].
\]

Kỳ vọng này chỉ lấy trung bình trên các lần chạy có thể xảy ra do thuật toán chọn ngẫu nhiên. Nó không cần giả định rằng đầu vào là ngẫu nhiên.

### 2.3. Kỳ vọng trên cả hai nguồn

Nếu đầu vào cũng được lấy theo phân phối \(D_n\), đồng thời thuật toán có lựa chọn ngẫu nhiên, ta có:

\[
\boxed{
\mathbb{E}_{x\sim D_n}
\left[
\mathbb{E}_{\omega}[T(x,\omega)\mid x]
\right]
}
\]

Theo quy tắc kỳ vọng lặp, biểu thức này cũng chính là kỳ vọng chung trên cả đầu vào và các lựa chọn ngẫu nhiên, khi mô hình xác suất được xác định đầy đủ.

Cần phân biệt rõ thứ tự điều kiện: trước hết cố định một đầu vào \(x\) để lấy kỳ vọng theo \(\omega\), sau đó mới lấy trung bình kết quả theo \(D_n\). Cách viết này làm rõ hai nguồn biến thiên.

## 3. Ví dụ 1: Tìm kiếm tuyến tính và phân phối vị trí đầu vào

Giả sử mảng có \(n\) phần tử phân biệt và ta tìm một giá trị chắc chắn có trong mảng bằng tìm kiếm tuyến tính từ trái sang phải.

Thuật toán kiểm tra lần lượt cho đến khi gặp giá trị cần tìm. Nếu giá trị ở vị trí \(i\), số phép so sánh là:

\[
T(i)=i.
\]

Trường hợp xấu nhất cần \(n\) phép so sánh. Trường hợp tốt nhất cần một phép so sánh.

### Giả sử vị trí xuất hiện phân bố đều

Nếu vị trí của giá trị cần tìm có xác suất bằng nhau ở mọi vị trí, thì:

\[
P(i)=\frac1n,\qquad i=1,\ldots,n.
\]

Số phép so sánh trung bình là:

\[
\begin{aligned}
\mathbb{E}[T]
&=\sum_{i=1}^{n}P(i)T(i)\\
&=\frac1n\sum_{i=1}^{n}i\\
&=\frac1n\cdot\frac{n(n+1)}2\\
&=\frac{n+1}{2}.
\end{aligned}
\]

Do đó:

\[
\boxed{\mathbb{E}[T]=\Theta(n).}
\]

Đây là trung bình theo phân phối vị trí đầu vào. Thuật toán không dùng bất kỳ lựa chọn ngẫu nhiên nào; cùng một vị trí luôn dẫn đến cùng số phép so sánh.

### Nếu xác suất các vị trí không đều

Giả sử các phần tử ở đầu mảng có khả năng được tìm nhiều hơn. Gọi \(p_i\) là xác suất giá trị cần tìm ở vị trí \(i\), với:

\[
\sum_{i=1}^{n}p_i=1.
\]

Khi đó:

\[
\mathbb{E}[T]=\sum_{i=1}^{n}p_i\,i.
\]

Nếu phân phối tập trung mạnh vào những vị trí nhỏ, kỳ vọng có thể thấp hơn đáng kể so với \((n+1)/2\). Nếu xác suất tập trung ở cuối mảng, kỳ vọng tiến gần \(n\).

Vì vậy, câu “tìm kiếm tuyến tính có thời gian trung bình \(\Theta(n)\)” chỉ đầy đủ khi ta đã nêu phân phối hoặc một giả thiết tương đương về vị trí tìm thấy.

### Nếu giá trị có thể không tồn tại

Gọi \(p_0\) là xác suất giá trị không xuất hiện, và \(p_i\) là xác suất nó xuất hiện ở vị trí \(i\). Khi không tìm thấy, thuật toán phải kiểm tra cả \(n\) phần tử. Khi ấy:

\[
\mathbb{E}[T]
=
p_0n+\sum_{i=1}^{n}p_i i,
\]

với:

\[
p_0+\sum_{i=1}^{n}p_i=1.
\]

Đây là công thức đầy đủ hơn khi tập dữ liệu có thể không chứa giá trị truy vấn.

## 4. Ví dụ 2: Kỳ vọng theo lựa chọn ngẫu nhiên của thuật toán

Xét một thủ tục không phụ thuộc vào nội dung đầu vào. Nó liên tục tung một đồng xu công bằng cho đến khi xuất hiện mặt ngửa; mỗi lần tung tốn một đơn vị thời gian.

Đặt \(X\) là số lần tung. Khi đó:

\[
P(X=k)=\left(\frac12\right)^k,
\qquad k=1,2,\ldots
\]

Vì phải có \(k-1\) lần sấp trước lần ngửa thứ \(k\), xác suất đúng bằng \(2^{-k}\).

Kỳ vọng là:

\[
\begin{aligned}
\mathbb{E}[X]
&=\sum_{k=1}^{\infty}kP(X=k)\\
&=\sum_{k=1}^{\infty}\frac{k}{2^k}\\
&=2.
\end{aligned}
\]

Vậy số lần tung kỳ vọng là \(2\), mặc dù không có giới hạn cố định cho số lần tung trong mọi lần chạy. Một lần chạy riêng lẻ vẫn có thể cần nhiều hơn \(2\) lần.

Đây là kỳ vọng theo lựa chọn ngẫu nhiên nội bộ. Không có phân phối đầu vào nào được dùng trong phép tính. Nếu đầu vào được giữ cố định và thủ tục không đọc nó, kết quả kỳ vọng vẫn bằng \(2\) trên mọi đầu vào.

Ví dụ này cho thấy một bảo đảm kỳ vọng không đồng nghĩa với việc mọi lần chạy đều có chi phí bằng kỳ vọng hoặc bị chặn bởi một hằng số cố định.

## 5. Ví dụ 3: Quicksort ngẫu nhiên trên đầu vào cố định

Quicksort chọn một phần tử làm chốt, phân hoạch các phần tử nhỏ hơn và lớn hơn chốt, rồi sắp xếp đệ quy hai phần.

Trong quicksort thông thường, nếu cách chọn chốt luôn cố định và đầu vào có thứ tự đặc biệt, phân hoạch có thể rất mất cân bằng. Khi đó, thời gian xấu nhất có thể là:

\[
\Theta(n^2).
\]

Quicksort ngẫu nhiên chọn chốt bằng một lựa chọn ngẫu nhiên trong đoạn đang xét. Ta có thể giữ nguyên một mảng đầu vào cụ thể rồi chạy thuật toán nhiều lần với các lựa chọn chốt khác nhau. Thời gian giữa các lần chạy có thể khác nhau.

Với một đầu vào cố định gồm các khóa phân biệt, thứ hạng tương đối của các khóa đã được xác định. Khi chọn chốt ngẫu nhiên đều trong đoạn, mọi phần tử có xác suất như nhau được chọn làm chốt ở mỗi lời gọi. Kỳ vọng số phép so sánh của quicksort ngẫu nhiên là:

\[
\mathbb{E}_{\omega}[C(n,\omega)]
=
2(n+1)H_n-4n,
\]

với \(H_n=1+\frac12+\cdots+\frac1n\) là số điều hòa.

Vì \(H_n=\Theta(\log n)\), ta có:

\[
\boxed{
\mathbb{E}_{\omega}[C(n,\omega)]
=
\Theta(n\log n).
}
\]

Đây là kỳ vọng theo lựa chọn ngẫu nhiên của thuật toán trên một đầu vào cố định. Kết quả không đòi hỏi các hoán vị đầu vào được chọn đều.

### Vì sao đầu vào cố định vẫn có kỳ vọng?

Từ “ngẫu nhiên” trong quicksort ngẫu nhiên mô tả cách thuật toán chọn chốt. Dù mảng đầu vào không thay đổi, dãy chốt có thể khác nhau giữa các lần chạy. Do đó, số phép so sánh là một biến ngẫu nhiên theo \(\omega\).

Nếu thay vào đó ta dùng quicksort tất định với một quy tắc chốt cố định, rồi lấy trung bình trên mọi hoán vị đầu vào, đó là phân tích trung bình theo đầu vào. Hai phép phân tích có thể dẫn đến biểu thức cùng bậc, nhưng lý do và giả thiết khác nhau.

## 6. Phân biệt các loại bảo đảm của thuật toán ngẫu nhiên

Với thuật toán ngẫu nhiên, cần nói rõ đang đo loại bảo đảm nào.

### 6.1. Thời gian kỳ vọng trên từng đầu vào

Đây là:

\[
\mathbb{E}_{\omega}[T(x,\omega)]
\]

với \(x\) cố định.

Nếu ta chứng minh được:

\[
\mathbb{E}_{\omega}[T(x,\omega)]
\leq c\,g(n)
\]

cho mọi đầu vào \(x\) có kích thước \(n\), thì thuật toán có cận thời gian kỳ vọng trong trường hợp xấu nhất:

\[
\max_{|x|=n}
\mathbb{E}_{\omega}[T(x,\omega)]
=O(g(n)).
\]

Đây là bảo đảm mạnh hơn việc chỉ chứng minh kỳ vọng dưới một phân phối đầu vào cụ thể, vì nó áp dụng cho mọi đầu vào có cùng kích thước.

### 6.2. Thời gian kỳ vọng dưới một phân phối đầu vào

Nếu chỉ xét:

\[
\mathbb{E}_{x\sim D_n}
\left[
\mathbb{E}_{\omega}[T(x,\omega)\mid x]
\right],
\]

thì kết quả phụ thuộc vào \(D_n\). Một số đầu vào có thể có kỳ vọng cao hơn, miễn là các đầu vào đó đủ ít xuất hiện theo phân phối.

Đây là kết hợp cả hai nguồn ngẫu nhiên. Nếu thuật toán tất định, phần kỳ vọng theo \(\omega\) biến mất.

### 6.3. Cận xác suất cao

Một phát biểu khác có dạng:

\[
P_{\omega}(T(x,\omega)\leq c\,g(n))
\geq 1-\delta.
\]

Nó nói rằng với xác suất ít nhất \(1-\delta\), thời gian chạy không vượt quá cận đã nêu. Đây là bảo đảm xác suất cao (high-probability guarantee).

Cận xác suất cao khác với cận kỳ vọng. Kỳ vọng có thể nhỏ dù vẫn tồn tại những lần chạy rất lâu, miễn là các lần chạy đó đủ hiếm. Ngược lại, một cận xác suất cao kiểm soát trực tiếp xác suất vượt ngưỡng.

### 6.4. Trường hợp xấu nhất theo mọi lựa chọn ngẫu nhiên

Ta cũng có thể hỏi chi phí lớn nhất có thể xảy ra trên một đầu vào và mọi kết quả ngẫu nhiên:

\[
\max_{\omega}T(x,\omega).
\]

Đây là bảo đảm nghiêm ngặt theo mọi lần chạy. Nó có thể lớn hơn nhiều so với kỳ vọng. Một thuật toán có kỳ vọng tốt không nhất thiết có cận xấu nhất tốt.

### Bảng tổng hợp

| Loại phân tích | Biểu thức khái quát | Điều được bảo đảm |
|---|---|---|
| Trung bình theo đầu vào | \(\mathbb{E}_{x\sim D_n}[T(x)]\) | Chi phí trung bình dưới phân phối đầu vào đã nêu |
| Kỳ vọng theo thuật toán ngẫu nhiên | \(\mathbb{E}_{\omega}[T(x,\omega)]\) | Chi phí kỳ vọng trên một đầu vào cố định |
| Kỳ vọng xấu nhất của thuật toán ngẫu nhiên | \(\max_{|x|=n}\mathbb{E}_{\omega}[T(x,\omega)]\) | Cận kỳ vọng áp dụng cho mọi đầu vào kích thước \(n\) |
| Kỳ vọng kết hợp | \(\mathbb{E}_{x,\omega}[T(x,\omega)]\) | Chi phí trung bình theo cả phân phối đầu vào và lựa chọn ngẫu nhiên |
| Xác suất cao | \(P(T\leq c g(n))\geq 1-\delta\) | Xác suất vượt ngưỡng nhỏ |
| Xấu nhất theo mọi lần chạy | \(\max_{x,\omega}T(x,\omega)\) | Cận cho mọi đầu vào và mọi lựa chọn ngẫu nhiên |

Không được bỏ cụm điều kiện khi báo cáo kết quả. Ví dụ, “quicksort có thời gian \(\Theta(n\log n)\)” cần làm rõ đó là thời gian kỳ vọng dưới chọn chốt ngẫu nhiên hay một loại phân tích khác.

## 7. Kỳ vọng không đồng nghĩa với bảo đảm cho từng lần chạy

Giả sử một thuật toán có thời gian:

\[
T=
\begin{cases}
1, & \text{với xác suất } 1-\frac1n,\\
n^2, & \text{với xác suất } \frac1n.
\end{cases}
\]

Kỳ vọng là:

\[
\begin{aligned}
\mathbb{E}[T]
&=\left(1-\frac1n\right)\cdot1
+\frac1n\cdot n^2\\
&=1-\frac1n+n\\
&=\Theta(n).
\end{aligned}
\]

Trong phần lớn lần chạy, chi phí chỉ là \(1\), nhưng có xác suất \(1/n\) để chi phí là \(n^2\). Kỳ vọng vẫn tăng tuyến tính vì các lần chạy hiếm nhưng đắt có ảnh hưởng đáng kể.

Ví dụ này cho thấy:

- Kỳ vọng không phải chi phí của lần chạy điển hình trong mọi cách hiểu.
- Kỳ vọng không bảo đảm mọi lần chạy đều gần giá trị trung bình.
- Muốn biết độ phân tán hoặc rủi ro vượt ngưỡng, cần xét phân phối, phương sai hoặc xác suất đuôi.

### Dùng bất đẳng thức Markov để suy ra cận xác suất

Nếu \(T\) là biến ngẫu nhiên không âm và \(a>0\), bất đẳng thức Markov cho:

\[
P(T\geq a)\leq \frac{\mathbb{E}[T]}{a}.
\]

Ví dụ, nếu \(\mathbb{E}[T]\leq 10n\), thì:

\[
P(T\geq 100n)\leq \frac{10n}{100n}=0.1.
\]

Như vậy, kỳ vọng tuyến tính cho ta một cận xác suất đơn giản, nhưng cận này có thể chưa chặt. Các bất đẳng thức tập trung khác như Chebyshev hoặc Chernoff có thể cho bảo đảm mạnh hơn khi có thêm thông tin về phương sai, tính độc lập hoặc cấu trúc của biến ngẫu nhiên.

## 8. Phân biệt Las Vegas và Monte Carlo

Hai nhóm thuật toán ngẫu nhiên thường được phân biệt theo cách chúng bảo đảm tính đúng đắn.

**Thuật toán Las Vegas** luôn trả về kết quả đúng, nhưng thời gian chạy có thể là biến ngẫu nhiên. Quicksort ngẫu nhiên là ví dụ: lựa chọn chốt ảnh hưởng thời gian, nhưng thuật toán vẫn sắp xếp đúng.

**Thuật toán Monte Carlo** có thời gian chạy được giới hạn theo thiết kế, nhưng có thể trả về kết quả sai với xác suất nhỏ. Một số thuật toán kiểm tra tính nguyên tố hoặc kiểm tra cấu trúc có thể thuộc nhóm này, tùy phiên bản và mức bảo đảm.

| Đặc điểm | Las Vegas | Monte Carlo |
|---|---|---|
| Tính đúng đắn | Kết quả luôn đúng | Có xác suất sai được kiểm soát |
| Thời gian chạy | Có thể ngẫu nhiên | Thường có cận theo thiết kế |
| Đại lượng thường phân tích | Thời gian kỳ vọng và xác suất thời gian lớn | Xác suất lỗi và thời gian chạy |
| Ví dụ minh họa | Quicksort chọn chốt ngẫu nhiên | Kiểm tra nguyên tố xác suất với số vòng lặp cố định |

Khi đọc một kết quả về thuật toán ngẫu nhiên, hãy kiểm tra xem xác suất đang mô tả thời gian chạy, tính đúng đắn hay cả hai. Một cận kỳ vọng về thời gian không nói gì trực tiếp về xác suất trả lời sai nếu thuật toán có thể sai.

## 9. Chọn đúng phân phối đầu vào

Phân tích trung bình theo đầu vào chỉ có ý nghĩa khi phân phối được mô tả đủ rõ. Một số cách chọn phân phối thường gặp:

- Chọn đều mọi hoán vị của một tập khóa phân biệt.
- Chọn mỗi bit đầu vào độc lập với xác suất \(1/2\).
- Chọn một vị trí truy vấn theo tần suất quan sát trong hệ thống thực tế.
- Dùng phân phối sinh dữ liệu của một ứng dụng cụ thể.
- Dùng phân phối có điều kiện, chẳng hạn chỉ xét các đồ thị thỏa một ràng buộc nhất định.

Không nên tự giả định “mọi đầu vào có cùng kích thước đều có khả năng như nhau”. Tập đầu vào có thể rất lớn, và phân phối thực tế có thể tập trung vào một phần nhỏ của tập đó.

### Ví dụ: tìm kiếm tuyến tính dưới hai phân phối

Vẫn xét mảng có \(n\) phần tử, giá trị truy vấn chắc chắn có mặt.

**Phân phối A — vị trí đều.**

\[
P(i)=\frac1n.
\]

Khi đó:

\[
\mathbb{E}[T]=\frac{n+1}{2}=\Theta(n).
\]

**Phân phối B — truy vấn luôn ở vị trí đầu.**

\[
P(1)=1.
\]

Khi đó:

\[
\mathbb{E}[T]=1=\Theta(1).
\]

Cùng thuật toán, cùng kích thước mảng, nhưng thời gian trung bình khác bậc vì phân phối đầu vào khác nhau.

Nếu hệ thống thực tế thường truy vấn một vài phần tử có tần suất cao, ta có thể sắp xếp dữ liệu hoặc dùng cấu trúc dữ liệu hỗ trợ truy cập theo tần suất. Tuy nhiên, quyết định đó phải dựa trên phân phối đã đo hoặc giả thiết ứng dụng được nêu rõ.

## 10. Cách báo cáo một kết quả trung bình hoặc kỳ vọng

Một báo cáo phân tích nên trả lời ít nhất năm câu hỏi:

1. **Biến ngẫu nhiên là gì?** Đầu vào, lựa chọn ngẫu nhiên của thuật toán hay cả hai?
2. **Phân phối nào được dùng?** Nếu lấy trung bình theo đầu vào, phân phối phải được nêu.
3. **Điều gì được giữ cố định?** Đầu vào cụ thể, kích thước \(n\), cấu trúc dữ liệu hoặc hạt giống ngẫu nhiên?
4. **Đại lượng chi phí nào được đo?** Số phép so sánh, số phép toán, thời gian, bộ nhớ hay số lần I/O?
5. **Loại bảo đảm nào được chứng minh?** Kỳ vọng, cận xấu nhất, xác suất cao hay xác suất lỗi?

Ví dụ, một phát biểu rõ ràng là:

“Với mọi mảng gồm \(n\) khóa phân biệt được giữ cố định, quicksort chọn chốt đều ngẫu nhiên có số phép so sánh kỳ vọng \(\Theta(n\log n)\), trong đó kỳ vọng lấy theo các lựa chọn chốt của thuật toán.”

Một phát biểu khác là:

“Với mảng có \(n\) phần tử và vị trí truy vấn phân bố đều trong \(n\) vị trí, tìm kiếm tuyến tính có số phép so sánh trung bình \((n+1)/2\).”

Hai câu đều nói về trung bình hoặc kỳ vọng, nhưng nguồn xác suất được nêu rõ nên không gây nhầm lẫn.

## 11. Những lỗi thường gặp

**Gọi mọi kỳ vọng là thời gian trung bình theo đầu vào.** Kỳ vọng có thể được lấy theo lựa chọn ngẫu nhiên nội bộ, theo phân phối đầu vào hoặc theo cả hai. Phải xác định biến ngẫu nhiên trước khi viết công thức.

**Nói trung bình mà không nêu phân phối.** Kết quả trung bình theo đầu vào phụ thuộc vào cách chọn đầu vào. Nếu không có phân phối hoặc mô hình đầu vào, phát biểu chưa đủ cơ sở.

**Giả định đầu vào ngẫu nhiên khi thuật toán đã tự ngẫu nhiên hóa.** Một thuật toán ngẫu nhiên vẫn có thể được phân tích trên một đầu vào cố định. Không cần giả định dữ liệu được xáo trộn ngẫu nhiên để lấy kỳ vọng theo lựa chọn của thuật toán.

**Đồng nhất kỳ vọng với trường hợp xấu nhất.** Kỳ vọng nhỏ không loại trừ những lần chạy rất đắt. Cận xấu nhất xét chi phí lớn nhất, còn kỳ vọng xét trung bình có trọng số xác suất.

**Đồng nhất kỳ vọng với bảo đảm xác suất cao.** Một cận kỳ vọng có thể cho cận xác suất qua Markov, nhưng thường không cung cấp trực tiếp mức xác suất rất cao nếu thiếu giả thiết bổ sung.

**Quên điều kiện đúng đắn của thuật toán ngẫu nhiên.** Las Vegas luôn đúng nhưng thời gian ngẫu nhiên; Monte Carlo có thể sai với xác suất nhỏ. Phải tách phân tích thời gian và phân tích lỗi.

**Không tính chi phí mỗi cấu hình.** Nếu thuật toán lấy mẫu hoặc liệt kê nhiều cấu hình, số lần lấy mẫu chưa phải tổng thời gian. Cần nhân với chi phí tạo, kiểm tra và cập nhật mỗi cấu hình.

**Dùng kết quả thực nghiệm để thay thế phân phối lý thuyết.** Đo nhiều lần có thể ước lượng kỳ vọng trong môi trường cụ thể, nhưng không tự chứng minh một bảo đảm cho mọi đầu vào hoặc mọi hạt giống ngẫu nhiên.

## 12. Quy trình phân tích thực hành

Khi gặp một thuật toán có yếu tố trung bình hoặc ngẫu nhiên, hãy làm theo quy trình sau:

1. **Mô tả thuật toán:** xác định phần nào tất định, phần nào dùng lựa chọn ngẫu nhiên.
2. **Xác định đầu vào:** nêu kích thước và tập đầu vào hợp lệ.
3. **Chọn nguồn xác suất:** phân phối đầu vào \(D_n\), không gian lựa chọn ngẫu nhiên \(\omega\), hoặc cả hai.
4. **Định nghĩa biến chi phí:** số phép so sánh, số vòng lặp, thời gian hoặc bộ nhớ.
5. **Viết kỳ vọng có điều kiện:** giữ đầu vào cố định nếu đang phân tích randomization.
6. **Tính kỳ vọng theo phân phối:** nếu đang phân tích average-case, gán xác suất cho từng trường hợp.
7. **Tìm bảo đảm bổ sung:** cận xấu nhất, cận xác suất cao hoặc xác suất lỗi nếu bài toán cần.
8. **Ghi rõ kết luận:** nêu phân phối, giả thiết và loại bảo đảm đi kèm ký hiệu độ phức tạp.

### Mẫu công thức

Với thuật toán tất định và đầu vào ngẫu nhiên:

\[
\mathbb{E}_{x\sim D_n}[T(x)].
\]

Với thuật toán ngẫu nhiên và đầu vào cố định:

\[
\mathbb{E}_{\omega}[T(x,\omega)\mid x].
\]

Với thuật toán ngẫu nhiên trên đầu vào lấy từ phân phối:

\[
\mathbb{E}_{x\sim D_n}
\left[
\mathbb{E}_{\omega}[T(x,\omega)\mid x]
\right].
\]

Ba công thức này giúp tránh nhầm lẫn ngay từ bước mô hình hóa.

## 13. Bài tập tự kiểm tra

### Bài 1 — Phân loại nguồn ngẫu nhiên

Một thuật toán tất định tìm kiếm tuyến tính trên mảng. Các truy vấn được lấy từ một phân phối vị trí đã biết. Đây là trung bình theo đầu vào hay kỳ vọng theo lựa chọn ngẫu nhiên của thuật toán?

**Đáp án:** Trung bình theo đầu vào. Thuật toán không có lựa chọn ngẫu nhiên nội bộ.

### Bài 2 — Tính kỳ vọng vị trí

Mảng có \(n\) phần tử phân biệt. Giá trị truy vấn chắc chắn có mặt và vị trí phân bố đều. Tính số phép so sánh kỳ vọng của tìm kiếm tuyến tính.

**Gợi ý:** Dùng \(\frac1n\sum_{i=1}^{n}i\).

### Bài 3 — Phân phối không đều

Với tìm kiếm tuyến tính, xác suất tìm thấy ở vị trí \(i\) là \(p_i\). Viết công thức số phép so sánh trung bình và nêu điều kiện của các \(p_i\).

**Đáp án:**

\[
\mathbb{E}[T]=\sum_{i=1}^{n}p_i i,
\qquad p_i\geq 0,\quad \sum_{i=1}^{n}p_i=1.
\]

### Bài 4 — Kỳ vọng trên đầu vào cố định

Quicksort chọn chốt đều ngẫu nhiên. Nếu giữ nguyên mảng đầu vào nhưng chạy nhiều lần với các lựa chọn chốt khác nhau, biến ngẫu nhiên nào tạo ra sự khác biệt về số phép so sánh?

**Đáp án:** Dãy lựa chọn chốt của thuật toán, ký hiệu \(\omega\). Kỳ vọng được lấy theo các lựa chọn ngẫu nhiên nội bộ.

### Bài 5 — Kỳ vọng và cận xác suất

Một biến ngẫu nhiên không âm \(T\) có \(\mathbb{E}[T]\leq 20n\). Dùng Markov để chặn xác suất \(T\geq 200n\).

**Đáp án:**

\[
P(T\geq 200n)\leq \frac{20n}{200n}=0.1.
\]

### Bài 6 — Hai nguồn ngẫu nhiên

Một thuật toán ngẫu nhiên được chạy trên dữ liệu lấy từ phân phối \(D_n\). Hãy viết biểu thức kỳ vọng thời gian lấy cả hai nguồn ngẫu nhiên và giải thích thứ tự điều kiện.

**Đáp án:**

\[
\mathbb{E}_{x\sim D_n}
\left[
\mathbb{E}_{\omega}[T(x,\omega)\mid x]
\right].
\]

Trước hết lấy kỳ vọng theo lựa chọn của thuật toán trên đầu vào đã cố định, sau đó lấy trung bình kết quả theo phân phối đầu vào.

### Bài 7 — Las Vegas hay Monte Carlo?

Một thuật toán luôn trả lời đúng nhưng số vòng lặp phụ thuộc vào các lần tung đồng xu. Thuật toán thuộc loại nào? Đại lượng nào cần phân tích?

**Đáp án:** Las Vegas. Cần phân tích thời gian kỳ vọng và có thể cả xác suất thời gian vượt ngưỡng.

## 14. Tiêu chí hoàn thành bài học

Bạn đã nắm được sự khác biệt giữa trung bình theo đầu vào và kỳ vọng theo lựa chọn ngẫu nhiên khi có thể:

- Xác định nguồn xác suất trong mô hình thuật toán.
- Viết công thức kỳ vọng theo phân phối đầu vào cho thuật toán tất định.
- Viết kỳ vọng theo lựa chọn ngẫu nhiên khi giữ cố định đầu vào.
- Kết hợp hai nguồn xác suất bằng kỳ vọng có điều kiện.
- Tính được thời gian trung bình của tìm kiếm tuyến tính dưới một phân phối vị trí.
- Giải thích vì sao quicksort ngẫu nhiên có kỳ vọng trên đầu vào cố định.
- Phân biệt kỳ vọng, cận xấu nhất và cận xác suất cao.
- Phân biệt bảo đảm thời gian của Las Vegas với xác suất đúng của Monte Carlo.
- Báo cáo đầy đủ phân phối, biến chi phí và giả thiết đi kèm kết quả.

Trung bình theo đầu vào mô tả cách một thuật toán hoạt động trên một tập dữ liệu có phân phối xác định. Kỳ vọng theo lựa chọn ngẫu nhiên mô tả sự biến thiên giữa các lần chạy của một thuật toán ngẫu nhiên trên đầu vào đã cố định. Khi cả hai nguồn cùng tồn tại, ta có thể lấy kỳ vọng có điều kiện rồi lấy trung bình theo phân phối đầu vào. Nêu rõ nguồn xác suất và loại bảo đảm là điều kiện cần để kết quả phân tích thuật toán có ý nghĩa và có thể kiểm tra được.
