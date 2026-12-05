# Bản đồ thuật ngữ: cận trên, cận dưới, tiệm cận, kỳ vọng và khấu hao

Khi đánh giá một thuật toán, ta cần trả lời nhiều câu hỏi khác nhau: thời gian chạy tăng nhanh đến đâu khi đầu vào lớn lên, có thể bảo đảm chi phí không vượt quá mức nào, có giới hạn nào mà mọi thuật toán trong một mô hình đều phải chịu, và chi phí trung bình của một chuỗi thao tác được tính ra sao? Các thuật ngữ **cận trên**, **cận dưới**, **tiệm cận**, **kỳ vọng** và **khấu hao** giúp diễn đạt những câu hỏi đó một cách chính xác.

Các thuật ngữ này liên quan với nhau nhưng không thay thế cho nhau. Ký pháp tiệm cận mô tả quan hệ tăng trưởng giữa các hàm. Kỳ vọng mô tả giá trị trung bình theo một phân phối xác suất. Phân tích khấu hao giới hạn tổng chi phí của một chuỗi thao tác. Muốn đọc hoặc viết một kết luận về độ phức tạp đúng cách, trước hết phải biết kết luận đang nói về hàm chi phí nào, đầu vào nào, mô hình thực thi nào và loại bảo đảm nào.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt cận trên \(O\), cận dưới \(\Omega\), cận chặt \(\Theta\), cận trên nghiêm ngặt \(o\) và cận dưới nghiêm ngặt \(\omega\).
- Hiểu ý nghĩa của việc bỏ qua hệ số hằng và các số hạng bậc thấp khi xét tăng trưởng tiệm cận.
- Phân biệt trường hợp tốt nhất, xấu nhất, trung bình và thời gian kỳ vọng.
- Xác định phân phối xác suất nào đang được dùng khi một kết quả nói về kỳ vọng.
- Giải thích vì sao thời gian kỳ vọng và thời gian khấu hao là hai khái niệm khác nhau.
- Nhận diện ba cách phân tích khấu hao: tổng hợp, kế toán và thế năng.
- Đọc một kết luận độ phức tạp và kiểm tra xem nó đang mô tả cận nào, trường hợp nào và mô hình nào.

## 2. Hàm chi phí và tăng trưởng tiệm cận

Trước khi dùng ký pháp, cần xác định đại lượng được đo. Gọi \(n\) là kích thước đầu vào và \(T(n)\) là số đơn vị công việc mà thuật toán thực hiện với đầu vào kích thước \(n\). Tùy bài toán, \(T(n)\) có thể đếm phép so sánh, phép gán, thao tác số học, lần truy cập bộ nhớ hoặc một đơn vị chi phí khác.

Trong mô hình phân tích thuật toán, ta thường giả định mỗi thao tác cơ bản có chi phí hằng số. Khi đó, số thao tác là một cách đại diện cho thời gian chạy. Với thuật toán thực tế, thời gian còn phụ thuộc bộ xử lý, trình biên dịch, bộ nhớ đệm, hệ điều hành, dữ liệu và cách triển khai. Kết quả tiệm cận cho biết xu hướng tăng trưởng theo quy mô đầu vào; nó không dự đoán chính xác số mili giây trên một máy cụ thể.

**Tăng trưởng tiệm cận** nghiên cứu hành vi của hàm khi \(n\) đủ lớn. Chẳng hạn, nếu:

\[
T(n)=3n^2+12n+40,
\]

thì khi \(n\) tăng, số hạng \(3n^2\) chi phối các số hạng còn lại. Ta có thể mô tả tốc độ tăng trưởng bằng \(\Theta(n^2)\). Hệ số \(3\), hệ số \(12\) và số hạng hằng \(40\) vẫn có ảnh hưởng đến thời gian thực tế, nhưng không thay đổi lớp tăng trưởng tiệm cận.

Một kết luận tiệm cận luôn phải gắn với một biến kích thước và một hàm chi phí. Ví dụ, \(O(n\log n)\) có ý nghĩa khi ta biết \(n\) đo số phần tử, số bit, số đỉnh hay một đại lượng khác. Nếu đầu vào có nhiều tham số độc lập, chẳng hạn số đỉnh \(V\) và số cạnh \(E\), cần giữ cả hai tham số khi chúng ảnh hưởng đến chi phí.

## 3. Cận trên \(O\), cận dưới \(\Omega\) và cận chặt \(\Theta\)

Ba ký pháp thường gặp nhất là \(O\), \(\Omega\) và \(\Theta\). Chúng mô tả quan hệ giữa các hàm không âm khi kích thước đầu vào đủ lớn.

### 3.1. Cận trên tiệm cận — Big-O

Với các hàm không âm \(f(n)\) và \(g(n)\), ta viết:

\[
f(n)\in O(g(n))
\]

nếu tồn tại hai hằng số \(c>0\) và \(n_0\) sao cho:

\[
0\le f(n)\le c\,g(n)
\qquad\text{với mọi }n\ge n_0.
\]

Nói cách khác, từ một kích thước đủ lớn trở đi, \(f(n)\) không vượt quá \(g(n)\) nhân với một hệ số hằng.

Ví dụ, xét:

\[
f(n)=3n^2+12n+40.
\]

Với \(n\ge1\), ta có \(12n\le12n^2\) và \(40\le40n^2\), nên:

\[
f(n)\le55n^2.
\]

Do đó:

\[
f(n)\in O(n^2).
\]

Ta cũng có thể nói \(f(n)\in O(n^3)\), vì \(n^2\le n^3\) khi \(n\ge1\). Tuy nhiên, \(O(n^3)\) là một cận trên lỏng hơn. Nếu có thể chứng minh cận \(O(n^2)\), kết luận đó hữu ích hơn cho việc đánh giá tốc độ tăng trưởng.

**Big-O là một loại cận trên, không tự động có nghĩa là trường hợp xấu nhất.** Ta có thể dùng \(O\) cho thời gian tốt nhất, xấu nhất, trung bình, kỳ vọng, bộ nhớ hoặc bất kỳ hàm nào đang được xét. Cụm từ “thời gian xấu nhất \(O(n^2)\)” kết hợp hai thông tin: hàm được xét là chi phí xấu nhất, còn \(O(n^2)\) là cận trên của hàm đó.

### 3.2. Cận dưới tiệm cận — Big-Omega

Ta viết:

\[
f(n)\in\Omega(g(n))
\]

nếu tồn tại hai hằng số \(c>0\) và \(n_0\) sao cho:

\[
0\le c\,g(n)\le f(n)
\qquad\text{với mọi }n\ge n_0.
\]

Điều này có nghĩa \(f(n)\) tăng ít nhất nhanh bằng \(g(n)\), sai khác tối đa bởi một hệ số hằng theo chiều cận dưới.

Với:

\[
f(n)=3n^2+12n+40,
\]

ta có ngay \(f(n)\ge3n^2\) với mọi \(n\ge1\). Vì thế:

\[
f(n)\in\Omega(n^2).
\]

Một cận dưới có thể yếu hơn vẫn đúng. Chẳng hạn \(f(n)\in\Omega(n)\), nhưng \(\Omega(n^2)\) mô tả sát hơn tốc độ tăng của hàm này.

### 3.3. Cận chặt tiệm cận — Big-Theta

Ta viết:

\[
f(n)\in\Theta(g(n))
\]

nếu tồn tại các hằng số \(c_1,c_2>0\) và \(n_0\) sao cho:

\[
0\le c_1g(n)\le f(n)\le c_2g(n)
\qquad\text{với mọi }n\ge n_0.
\]

Như vậy, \(g(n)\) vừa là cận dưới vừa là cận trên của \(f(n)\), trong phạm vi các hệ số hằng. Có thể hiểu:

\[
f(n)\in\Theta(g(n))
\iff
f(n)\in O(g(n))
\text{ và }
f(n)\in\Omega(g(n)).
\]

Với ví dụ trên:

\[
3n^2\le3n^2+12n+40\le55n^2
\qquad(n\ge1),
\]

nên:

\[
\boxed{f(n)\in\Theta(n^2)}.
\]

Khi nói “hàm có tốc độ tăng trưởng bậc hai”, ký pháp \(\Theta(n^2)\) thường diễn đạt rõ hơn một cận trên đơn thuần \(O(n^2)\), vì nó cho biết cả cận trên lẫn cận dưới cùng bậc.

### 3.4. Cận nghiêm ngặt — little-o và little-omega

Ngoài ba ký pháp chính, còn có hai ký pháp dùng để nói rằng một hàm tăng chậm hơn hoặc nhanh hơn một hàm khác theo nghĩa nghiêm ngặt.

Ta viết:

\[
f(n)\in o(g(n))
\]

nếu với mọi hằng số \(c>0\), tồn tại \(n_0\) sao cho:

\[
0\le f(n)<c\,g(n)
\qquad(n\ge n_0).
\]

Ký pháp \(o(g(n))\) có nghĩa \(f\) nhỏ hơn \(g\) về tốc độ tăng trưởng một cách nghiêm ngặt. Ví dụ:

\[
n\in o(n^2),\qquad \log n\in o(n).
\]

Tương tự:

\[
f(n)\in\omega(g(n))
\]

nếu với mọi \(c>0\), từ một kích thước đủ lớn trở đi:

\[
f(n)>c\,g(n).
\]

Ví dụ:

\[
n^2\in\omega(n),\qquad n\log n\in\omega(n).
\]

Nếu các hàm dương và giới hạn tồn tại, có thể dùng tỉ số để kiểm tra:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=
\begin{cases}
0 &\Rightarrow f(n)\in o(g(n)),\\
c,\ 0<c<\infty &\Rightarrow f(n)\in\Theta(g(n)),\\
+\infty &\Rightarrow f(n)\in\omega(g(n)).
\end{cases}
\]

Nếu giới hạn tỉ số không tồn tại, không thể kết luận chỉ bằng bảng trên; cần quay lại định nghĩa hoặc dùng phương pháp khác.

### 3.5. Bảng đối chiếu

| Ký pháp | Ý nghĩa | Câu hỏi được trả lời |
|---|---|---|
| \(O(g(n))\) | Cận trên tiệm cận | Hàm không tăng nhanh hơn mức nào, tính đến hệ số hằng? |
| \(\Omega(g(n))\) | Cận dưới tiệm cận | Hàm tăng ít nhất ở mức nào? |
| \(\Theta(g(n))\) | Cận trên và dưới cùng bậc | Hàm có tốc độ tăng trưởng cùng bậc với hàm nào? |
| \(o(g(n))\) | Cận trên nghiêm ngặt | Hàm có tăng chậm hơn \(g(n)\) một cách tiệm cận không? |
| \(\omega(g(n))\) | Cận dưới nghiêm ngặt | Hàm có tăng nhanh hơn \(g(n)\) một cách tiệm cận không? |

Các ký pháp này là quan hệ giữa các hàm. Chúng không tự nói thuật toán có đúng hay không, cũng không cho biết trường hợp đầu vào nào đang được xét.

## 4. Cách đọc các kết luận về độ phức tạp

Một kết luận có ý nghĩa cần xác định ít nhất ba yếu tố:

1. **Đại lượng đo:** thời gian, bộ nhớ, số phép so sánh, số lần truy cập I/O hay một tài nguyên khác.
2. **Trường hợp đầu vào hoặc mô hình xác suất:** tốt nhất, xấu nhất, trung bình theo phân phối nào, hoặc kỳ vọng theo lựa chọn ngẫu nhiên nào.
3. **Loại cận:** cận trên, cận dưới hay cận chặt.

Ví dụ, câu “thuật toán có độ phức tạp \(O(n^2)\)” chưa nói rõ hàm nào đang được chặn. Câu “thời gian chạy xấu nhất của thuật toán là \(O(n^2)\) trong mô hình mỗi phép so sánh có chi phí hằng số” cung cấp nhiều thông tin hơn.

### 4.1. Trường hợp tốt nhất, xấu nhất và trung bình

Với tập đầu vào có kích thước \(n\), gọi \(C(x)\) là chi phí khi thuật toán xử lý đầu vào cụ thể \(x\). Ta có thể định nghĩa:

- Chi phí tốt nhất là giá trị nhỏ nhất của \(C(x)\) trên các đầu vào kích thước \(n\).
- Chi phí xấu nhất là giá trị lớn nhất của \(C(x)\) trên các đầu vào kích thước \(n\).
- Chi phí trung bình là kỳ vọng của \(C(x)\) theo một phân phối đầu vào đã xác định.

Ký hiệu:

\[
T_{\mathrm{best}}(n)=\min_{|x|=n}C(x),
\]

\[
T_{\mathrm{worst}}(n)=\max_{|x|=n}C(x),
\]

và nếu \(X_n\) là đầu vào ngẫu nhiên theo phân phối \(P_n\):

\[
T_{\mathrm{avg}}(n)=\mathbb{E}_{X_n\sim P_n}[C(X_n)].
\]

Trường hợp tốt nhất và xấu nhất chỉ xét các đầu vào cùng kích thước theo mô hình đã chọn. Trường hợp trung bình cần nêu rõ phân phối; nếu không có phân phối, khái niệm “trung bình” chưa được xác định đầy đủ.

### 4.2. Ví dụ: tìm kiếm tuyến tính

Xét mảng có \(n\) phần tử và thuật toán tìm kiếm tuyến tính từ đầu đến cuối. Nếu đếm số phép so sánh:

- Tìm thấy phần tử ở vị trí đầu tiên: một phép so sánh, nên chi phí tốt nhất là \(\Theta(1)\).
- Phần tử ở vị trí cuối hoặc không có trong mảng: tối đa \(n\) phép so sánh, nên chi phí xấu nhất là \(\Theta(n)\).
- Nếu chắc chắn phần tử có trong mảng và vị trí của nó phân bố đều trong \(n\) vị trí, số phép so sánh kỳ vọng là:

\[
\mathbb{E}[C]
=\frac{1+2+\cdots+n}{n}
=\frac{n+1}{2}
=\Theta(n).
\]

Nếu truy vấn không thành công và thuật toán luôn quét hết mảng, chi phí là \(n\). Nếu phân phối truy vấn trộn cả trường hợp thành công và thất bại, kỳ vọng phụ thuộc xác suất của từng trường hợp.

Ví dụ này cho thấy cùng một thuật toán có thể có thời gian tốt nhất \(\Theta(1)\), xấu nhất \(\Theta(n)\) và trung bình \(\Theta(n)\) theo một phân phối cụ thể. Không có mâu thuẫn: các kết luận đang mô tả các hàm chi phí khác nhau.

## 5. Kỳ vọng và thời gian chạy kỳ vọng

Kỳ vọng là giá trị trung bình có trọng số theo xác suất. Với biến ngẫu nhiên rời rạc \(X\), kỳ vọng được tính bằng:

\[
\mathbb{E}[X]=\sum_x x\,\Pr(X=x).
\]

Nếu biến ngẫu nhiên liên tục có mật độ xác suất \(p(x)\), kỳ vọng được biểu diễn bằng tích phân:

\[
\mathbb{E}[X]=\int_{-\infty}^{+\infty}x\,p(x)\,dx,
\]

khi tích phân tồn tại.

Trong phân tích thuật toán, biến ngẫu nhiên có thể là đầu vào, các lựa chọn ngẫu nhiên bên trong thuật toán hoặc cả hai. Vì vậy, cần nói rõ nguồn gốc của tính ngẫu nhiên.

### 5.1. Kỳ vọng theo phân phối đầu vào

Nếu thuật toán là xác định nhưng đầu vào được lấy ngẫu nhiên từ một phân phối \(P_n\), ta tính:

\[
\mathbb{E}_{X_n\sim P_n}[T(X_n)].
\]

Đây thường là thời gian trung bình theo phân phối đầu vào. Ví dụ tìm kiếm tuyến tính ở trên có thời gian kỳ vọng \((n+1)/2\) khi vị trí cần tìm phân bố đều và luôn tồn tại.

Nếu thay đổi phân phối, kết quả có thể thay đổi. Một thuật toán có thể hoạt động tốt trên dữ liệu thường gặp nhưng có trường hợp xấu rất tốn kém. Vì thế, một kết luận trung bình chỉ có giá trị trong phạm vi giả định xác suất được nêu.

### 5.2. Kỳ vọng theo lựa chọn ngẫu nhiên của thuật toán

Một thuật toán ngẫu nhiên có thể dùng bộ sinh số ngẫu nhiên để chọn pivot, lấy mẫu, hoán vị dữ liệu hoặc quyết định bước tiếp theo. Khi giữ cố định đầu vào \(x\), thời gian chạy vẫn có thể thay đổi theo kết quả ngẫu nhiên \(R\):

\[
\mathbb{E}_{R}[T(x,R)].
\]

Ví dụ, Quicksort ngẫu nhiên chọn pivot bằng một quy tắc ngẫu nhiên. Với cách phân tích chuẩn trên \(n\) khóa phân biệt và chi phí đếm số phép so sánh, số phép so sánh kỳ vọng có bậc \(\Theta(n\log n)\). Tuy nhiên, vẫn có những chuỗi lựa chọn pivot dẫn đến phân hoạch rất mất cân bằng và thời gian \(\Theta(n^2)\). Kết quả kỳ vọng không loại bỏ khả năng xảy ra trường hợp xấu.

### 5.3. Kỳ vọng không phải bảo đảm cho từng lần chạy

Giả sử thời gian chạy kỳ vọng là \(O(n\log n)\). Điều đó nói rằng trung bình theo phép lấy kỳ vọng đã xác định, chi phí bị chặn bởi một hàm có bậc \(n\log n\). Nó không nói mọi lần chạy đều hoàn thành trong \(O(n\log n)\).

Để mô tả rủi ro của các lần chạy riêng lẻ, đôi khi cần thêm xác suất vượt ngưỡng, cận đuôi hoặc một bảo đảm xác suất cao. Chẳng hạn, bất đẳng thức Markov cho biến ngẫu nhiên không âm \(X\):

\[
\Pr(X\ge t)\le\frac{\mathbb{E}[X]}{t}
\qquad(t>0).
\]

Đây là một cận xác suất suy ra từ kỳ vọng; nó không thay thế việc phân tích đầy đủ phân phối thời gian chạy.

## 6. Cận dưới của thuật toán và cận dưới của bài toán

Cận dưới có hai cách dùng thường gặp, cần phân biệt rõ.

**Cận dưới của một thuật toán** nói về chi phí mà một thuật toán cụ thể phải chịu. Ví dụ, nếu thời gian xấu nhất của thuật toán \(A\) là \(T_A(n)\) và ta chứng minh \(T_A(n)\in\Omega(n)\), điều đó nói rằng chi phí xấu nhất của chính thuật toán \(A\) ít nhất có bậc tuyến tính.

**Cận dưới của bài toán** nói về mọi thuật toán thuộc một mô hình tính toán đã xác định. Ví dụ, trong mô hình sắp xếp dựa trên so sánh, với \(n\) khóa phân biệt, mọi thuật toán đúng trong trường hợp xấu nhất cần \(\Omega(n\log n)\) phép so sánh. Đây là cận dưới của lớp bài toán trong mô hình đó. Nó không áp dụng nguyên trạng cho mọi mô hình, chẳng hạn thuật toán có thể khai thác miền khóa nguyên bị giới hạn bằng phương pháp không dựa hoàn toàn trên so sánh.

Khi đặt cận dưới của bài toán cạnh cận trên của một thuật toán, ta có thể đánh giá thuật toán đã đạt đến giới hạn lý thuyết hay chưa. Nếu một thuật toán có cận trên \(O(n\log n)\) và bài toán có cận dưới \(\Omega(n\log n)\) trong cùng mô hình, thuật toán đạt bậc tối ưu tiệm cận trong mô hình đó.

Cần kiểm tra các giả định trước khi so sánh: loại đầu vào, yêu cầu đầu ra, mô hình tính toán, tài nguyên được đo và trường hợp đang xét phải tương thích. Nếu các giả định khác nhau, hai cận có thể không tạo thành một kết luận tối ưu hợp lệ.

## 7. Phân tích khấu hao — Amortized analysis

Phân tích khấu hao nghiên cứu chi phí của một **chuỗi thao tác**. Một thao tác riêng lẻ có thể rất tốn kém, nhưng nếu những thao tác đắt tiền xảy ra không thường xuyên, tổng chi phí của cả chuỗi vẫn có thể được giới hạn tốt.

Giả sử một cấu trúc dữ liệu nhận chuỗi \(m\) thao tác:

\[
\sigma=(op_1,op_2,\ldots,op_m).
\]

Gọi \(c_i\) là chi phí thực tế của thao tác thứ \(i\). Phân tích khấu hao tìm một cận cho:

\[
C(\sigma)=\sum_{i=1}^{m}c_i.
\]

Nếu với mọi chuỗi thao tác hợp lệ có độ dài \(m\), ta chứng minh được:

\[
C(\sigma)\le K m
\]

với một hằng số \(K\), thì chi phí khấu hao trung bình trên mỗi thao tác là \(O(1)\).

Điểm quan trọng là cận này áp dụng cho mọi chuỗi hợp lệ theo mô hình đã nêu. Nó không cần giả định rằng các thao tác được chọn ngẫu nhiên. Một thao tác riêng lẻ vẫn có thể tốn \(\Theta(n)\), miễn là tổng chi phí của chuỗi được kiểm soát.

### 7.1. Ví dụ: thêm phần tử vào mảng động

Mảng động có sức chứa hữu hạn. Khi còn chỗ, thao tác thêm một phần tử chỉ cần ghi vào ô tiếp theo, có chi phí \(O(1)\). Khi mảng đầy, cấu trúc dữ liệu cấp phát vùng nhớ lớn hơn, sao chép các phần tử cũ sang vùng mới rồi thêm phần tử. Một lần mở rộng có thể tốn \(\Theta(n)\).

Giả sử sức chứa ban đầu là \(1\), và mỗi lần đầy thì sức chứa được nhân đôi. Xét chuỗi \(m\) lần thêm phần tử.

Số lần sao chép ở các lần mở rộng lần lượt không vượt quá:

\[
1,\ 2,\ 4,\ 8,\ \ldots,\ 2^k,
\]

với \(2^k<m\). Tổng số phần tử được sao chép bị chặn bởi cấp số nhân:

\[
1+2+4+\cdots+2^k
=2^{k+1}-1
<2m.
\]

Ngoài chi phí sao chép, mỗi thao tác thêm còn ghi một phần tử mới, tổng cộng \(m\) lần ghi. Vì thế tổng chi phí của \(m\) lần thêm là \(O(m)\), và chi phí khấu hao mỗi lần thêm là:

\[
\boxed{O(1)}.
\]

Điều này không có nghĩa mọi lần thêm đều tốn hằng số. Một lần làm đầy mảng và mở rộng vẫn có thể tốn \(\Theta(n)\). Kết luận \(O(1)\) nói về chi phí trung bình khấu hao trên một chuỗi thao tác.

## 8. Ba phương pháp phân tích khấu hao

Có ba phương pháp phổ biến để chứng minh cận khấu hao. Mỗi phương pháp diễn đạt cùng một mục tiêu bằng một cách nhìn khác.

### 8.1. Phương pháp tổng hợp (aggregate method)

Ta cộng trực tiếp chi phí của toàn bộ chuỗi thao tác rồi chia cho số thao tác.

Nếu mọi chuỗi có \(m\) thao tác đều thỏa:

\[
\sum_{i=1}^{m}c_i\le K m,
\]

thì chi phí khấu hao của mỗi thao tác không vượt quá \(K\) theo nghĩa trung bình trên chuỗi.

Với mảng động, tổng số phần tử phải sao chép qua mọi lần tăng sức chứa là nhỏ hơn \(2m\), còn \(m\) lần ghi phần tử mới tạo thêm chi phí tuyến tính. Do đó tổng chi phí là \(O(m)\). Phương pháp này đơn giản khi có thể tính trực tiếp tổng chi phí bằng một chuỗi hoặc một cấp số.

### 8.2. Phương pháp kế toán (accounting method)

Ta gán cho mỗi thao tác một khoản phí khấu hao. Khoản phí có thể lớn hơn chi phí thực tế của thao tác hiện tại; phần dư được giữ lại dưới dạng tín dụng để trả cho thao tác đắt tiền trong tương lai.

Với mảng động, có thể thu ba đơn vị tín dụng cho mỗi lần thêm:

- Một đơn vị trả cho việc ghi phần tử mới.
- Hai đơn vị còn lại được giữ làm tín dụng.

Khi mảng đầy ở sức chứa \(C\), có \(C\) phần tử cũ cần sao chép. Các thao tác thêm trước đó đã tích lũy đủ tín dụng để thanh toán chi phí sao chép theo quy tắc này. Vì mỗi thao tác chỉ bị thu một khoản phí hằng số, tổng phí khấu hao của \(m\) thao tác là \(O(m)\).

Một chứng minh kế toán phải bảo đảm số tín dụng tích lũy luôn không âm và mỗi chi phí thực tế đều được thanh toán. Nếu có thời điểm tài khoản âm, cách gán phí đó chưa chứng minh được cận mong muốn.

### 8.3. Phương pháp thế năng (potential method)

Phương pháp thế năng gán cho trạng thái cấu trúc dữ liệu một giá trị \(\Phi\), gọi là thế năng. Thế năng đại diện cho lượng công việc đã được tích lũy hoặc có thể dùng để thanh toán chi phí trong tương lai.

Nếu trạng thái trước thao tác \(i\) có thế năng \(\Phi_{i-1}\), trạng thái sau thao tác có thế năng \(\Phi_i\), và chi phí thực tế là \(c_i\), ta định nghĩa chi phí khấu hao:

\[
\widehat c_i=c_i+\Phi_i-\Phi_{i-1}.
\]

Cộng cho \(m\) thao tác:

\[
\begin{aligned}
\sum_{i=1}^{m}\widehat c_i
&=\sum_{i=1}^{m}c_i+
\sum_{i=1}^{m}(\Phi_i-\Phi_{i-1})\\
&=\sum_{i=1}^{m}c_i+\Phi_m-\Phi_0.
\end{aligned}
\]

Các số hạng thế năng ở giữa triệt tiêu nhau. Nếu thế năng ban đầu được cố định và thế năng luôn không âm, thì:

\[
\sum_{i=1}^{m}c_i
\le
\sum_{i=1}^{m}\widehat c_i+\Phi_0.
\]

Do đó, nếu mỗi chi phí khấu hao được chặn bởi một hằng số, tổng chi phí thực tế của chuỗi là tuyến tính theo \(m\).

Với mảng động chỉ tăng sức chứa bằng cách nhân đôi, gọi \(s\) là số phần tử hiện có và \(C\) là sức chứa. Có thể dùng hàm thế năng:

\[
\Phi=2s-C+1
\]

cho trạng thái có sức chứa ban đầu \(1\) và chỉ thực hiện thao tác thêm. Hàm này không âm trên các trạng thái đạt được của quá trình thêm: ban đầu \(s=0,C=1\), nên \(\Phi=0\); sau mỗi lần mở rộng, số phần tử đã vượt quá một nửa sức chứa mới, và giữa hai lần mở rộng thế năng tiếp tục tăng.

- Nếu mảng còn chỗ, chi phí thực tế là \(1\), số phần tử tăng một và sức chứa không đổi. Thế năng tăng \(2\), nên chi phí khấu hao là \(1+2=3\).
- Nếu mảng đầy với sức chứa \(C\), thao tác thêm sao chép \(C\) phần tử rồi ghi phần tử mới, nên chi phí thực tế là \(C+1\). Sau thao tác, sức chứa là \(2C\), số phần tử là \(C+1\). Thế năng thay đổi từ \(C+1\) thành \(3\), tức giảm \(C-2\). Chi phí khấu hao là:

\[
(C+1)+(3-(C+1))=3.
\]

Vậy mỗi thao tác có chi phí khấu hao không quá \(3\) trong mô hình đếm chi phí này. Tổng chi phí của \(m\) lần thêm là \(O(m)\).

Hàm thế năng không phải một đại lượng vật lý; ta chọn nó để làm cho phép chứng minh thuận tiện. Một hàm thế năng hợp lệ cần được xác định trên các trạng thái liên quan và thỏa điều kiện ban đầu, không âm hoặc có cận dưới thích hợp, cùng phép tính thay đổi thế năng chính xác.

## 9. Phân biệt kỳ vọng và khấu hao

Đây là hai khái niệm dễ bị nhầm vì cả hai đều có thể tạo ra một con số “trung bình” trên nhiều thao tác hoặc nhiều lần chạy.

| Tiêu chí | Thời gian kỳ vọng | Chi phí khấu hao |
|---|---|---|
| Nguồn gốc của phép trung bình | Phân phối xác suất trên đầu vào hoặc lựa chọn ngẫu nhiên | Tổng chi phí trên một chuỗi thao tác |
| Có cần xác suất không? | Có, phải xác định biến ngẫu nhiên và phân phối | Không |
| Bảo đảm nói về điều gì? | Giá trị kỳ vọng của chi phí | Cận tổng chi phí của mọi chuỗi hợp lệ theo giả định |
| Một lần chạy hoặc thao tác riêng lẻ | Có thể vượt xa kỳ vọng | Có thể đắt hơn chi phí khấu hao |
| Ví dụ | Pivot ngẫu nhiên trong Quicksort | Mở rộng mảng động khi đầy |

Giả sử một cấu trúc dữ liệu có một thao tác thỉnh thoảng tốn \(\Theta(n)\) để mở rộng mảng. Phân tích khấu hao có thể chứng minh mọi chuỗi \(m\) lần thêm đều tốn \(O(m)\), không cần xác suất. Nếu một thuật toán khác chọn pivot ngẫu nhiên, thời gian kỳ vọng của nó được tính bằng cách lấy trung bình theo các lựa chọn ngẫu nhiên.

Một thuật toán có thể đồng thời cần cả hai kiểu phân tích. Chẳng hạn, cấu trúc dữ liệu ngẫu nhiên có thể có cận khấu hao cho chuỗi thao tác và thêm một kỳ vọng theo lựa chọn ngẫu nhiên. Khi đó, phải ghi rõ cận nào đến từ chuỗi thao tác và cận nào đến từ xác suất.

## 10. Những nhầm lẫn thường gặp

- **Đồng nhất \(O\) với trường hợp xấu nhất.** \(O\) chỉ là cận trên của một hàm. Phải nói rõ hàm đó là thời gian tốt nhất, xấu nhất, trung bình, kỳ vọng hay bộ nhớ.
- **Dùng \(O\) như thể đó luôn là cận chặt.** \(f(n)\in O(n^3)\) không có nghĩa \(f(n)\in\Theta(n^3)\). Muốn kết luận cận chặt, cần cả cận trên và cận dưới cùng bậc.
- **Nghĩ rằng cận dưới của thuật toán là cận dưới của bài toán.** Cận của một thuật toán chỉ nói về thuật toán đó; cận của bài toán phải áp dụng cho mọi thuật toán trong mô hình đã nêu.
- **Nói thời gian trung bình mà không chỉ rõ phân phối.** Trung bình theo dữ liệu đều, dữ liệu thực tế hay lựa chọn ngẫu nhiên của thuật toán có thể cho kết quả khác nhau.
- **Coi thời gian kỳ vọng là giới hạn của từng lần chạy.** Kỳ vọng không ngăn một số lần chạy có chi phí cao.
- **Coi chi phí khấu hao là chi phí thực tế của từng thao tác.** Một thao tác có thể đắt hơn nhiều; điều được chặn là tổng chi phí trên chuỗi.
- **Dùng từ “trung bình” cho khấu hao như thể có xác suất.** Phân tích khấu hao không cần phân phối xác suất; phép chia tổng chi phí cho số thao tác là cách diễn giải cận trên trên chuỗi.
- **Bỏ qua mô hình tính toán.** Một cận dưới trong mô hình so sánh không tự động áp dụng cho mô hình có phép toán mạnh hơn hoặc giả định đầu vào khác.
- **Bỏ qua tài nguyên được đo.** Thời gian, bộ nhớ, số phép so sánh và số lần truy cập đĩa có thể có các hàm độ phức tạp khác nhau.

## 11. Quy trình đọc và viết một kết luận độ phức tạp

Khi gặp một kết luận trong tài liệu hoặc khi tự phân tích, hãy kiểm tra theo trình tự:

1. **Xác định đầu vào.** \(n\) đo đại lượng nào? Có thêm tham số như số cạnh, số bit hoặc số truy vấn không?
2. **Xác định tài nguyên.** Kết luận đang đo thời gian, bộ nhớ, phép so sánh, I/O hay một chi phí khác?
3. **Xác định hàm đang xét.** Đó là chi phí của một đầu vào cụ thể, tốt nhất, xấu nhất, trung bình hay kỳ vọng?
4. **Xác định giả định xác suất.** Nếu dùng kỳ vọng, biến ngẫu nhiên nào được lấy trung bình và theo phân phối nào?
5. **Xác định loại cận.** \(O\) cho cận trên, \(\Omega\) cho cận dưới, \(\Theta\) cho cận chặt; \(o\) và \(\omega\) là các cận nghiêm ngặt.
6. **Nếu là khấu hao, xác định chuỗi thao tác.** Cận tổng chi phí áp dụng cho mọi chuỗi hợp lệ nào và có độ dài bao nhiêu?
7. **Kiểm tra mô hình.** Các giả định về phép toán, biểu diễn dữ liệu, máy tính và cách thực thi có phù hợp với kết luận không?

Một câu kết luận tốt có thể viết như sau:

> Trong mô hình mỗi phép so sánh có chi phí hằng số, thời gian xấu nhất của thuật toán sắp xếp này là \(\Theta(n\log n)\) phép so sánh.

Hoặc:

> Với mảng động tăng sức chứa bằng cách nhân đôi, mọi chuỗi \(m\) thao tác thêm đều có tổng chi phí \(O(m)\), nên chi phí khấu hao mỗi thao tác là \(O(1)\).

Hoặc:

> Với đầu vào cố định và pivot được chọn ngẫu nhiên độc lập theo quy tắc đã nêu, số phép so sánh kỳ vọng của thuật toán là \(O(n\log n)\).

Mỗi câu xác định rõ đối tượng, trường hợp hoặc giả định, tài nguyên và loại cận.

## 12. Bài tập tự kiểm tra

### Bài 1: Phân biệt các ký pháp

Cho:

\[
f(n)=5n^2+7n+9.
\]

Hãy chọn các kết luận đúng trong số sau:

- \(f(n)\in O(n^2)\).
- \(f(n)\in\Omega(n^2)\).
- \(f(n)\in\Theta(n^2)\).
- \(f(n)\in o(n^2)\).

**Lời giải.** Ba kết luận đầu đúng: với \(n\) đủ lớn, \(f(n)\) bị chặn trên và dưới bởi các bội hằng của \(n^2\), nên \(f(n)\in\Theta(n^2)\). Kết luận cuối sai vì:

\[
\lim_{n\to\infty}\frac{5n^2+7n+9}{n^2}=5\ne0.
\]

### Bài 2: Big-O có luôn là trường hợp xấu nhất không?

Một tài liệu viết rằng thời gian tốt nhất của thuật toán là \(O(n)\). Câu này có sai không?

**Lời giải.** Không sai về mặt ký pháp. \(O(n)\) là cận trên của hàm thời gian tốt nhất. Tuy nhiên, cần xem tác giả có muốn diễn đạt cận chặt hay không. Nếu thời gian tốt nhất thực sự là \(\Theta(n)\), nên nêu cả cận dưới để thể hiện chính xác bậc tăng trưởng.

### Bài 3: Tính thời gian trung bình của tìm kiếm tuyến tính

Một phần tử chắc chắn có trong mảng \(n\) phần tử và vị trí của nó phân bố đều. Tính số phép so sánh kỳ vọng.

**Lời giải.** Vị trí có thể là \(1,2,\ldots,n\), mỗi vị trí có xác suất \(1/n\). Vì vậy:

\[
\mathbb{E}[C]
=\sum_{i=1}^{n}i\cdot\frac1n
=\frac{n(n+1)}{2n}
=\frac{n+1}{2}.
\]

Số phép so sánh kỳ vọng là \(\Theta(n)\).

### Bài 4: Kỳ vọng hay khấu hao?

Một thao tác thêm vào mảng động thường tốn một phép ghi, nhưng thỉnh thoảng phải sao chép toàn bộ mảng khi tăng sức chứa. Ta chứng minh mọi chuỗi \(m\) thao tác thêm đều tốn \(O(m)\). Đây là phân tích kỳ vọng hay khấu hao?

**Lời giải.** Đây là phân tích khấu hao. Chứng minh áp dụng cho mọi chuỗi thao tác hợp lệ và không dùng xác suất. Một lần thêm riêng lẻ vẫn có thể tốn \(\Theta(n)\).

### Bài 5: Cận dưới của bài toán

Một thuật toán sắp xếp dựa trên so sánh có thời gian xấu nhất \(O(n\log n)\). Trong mô hình so sánh, cận dưới của bài toán sắp xếp là \(\Omega(n\log n)\). Có thể kết luận thuật toán tối ưu tiệm cận trong mô hình này không?

**Lời giải.** Có, nếu thuật toán đáp ứng đúng bài toán và hai kết quả dùng cùng mô hình, loại đầu vào và trường hợp xấu nhất. Cận trên của thuật toán và cận dưới của bài toán cùng bậc \(n\log n\), nên thời gian xấu nhất của thuật toán là \(\Theta(n\log n)\), đạt bậc tối ưu trong mô hình so sánh.

## 13. Kết luận

Ký pháp \(O\), \(\Omega\) và \(\Theta\) mô tả cận trên, cận dưới và cận chặt của các hàm chi phí. Các ký pháp \(o\) và \(\omega\) diễn đạt quan hệ tăng trưởng nghiêm ngặt. Chúng chỉ có ý nghĩa khi xác định rõ hàm, biến kích thước và tài nguyên đang đo.

Trường hợp tốt nhất, xấu nhất và trung bình xác định cách chọn đầu vào để lập hàm chi phí. Kỳ vọng yêu cầu một mô hình xác suất cụ thể. Phân tích khấu hao giới hạn tổng chi phí trên chuỗi thao tác và không cần xác suất. Khi đọc một kết luận về thuật toán, hãy luôn hỏi: hàm nào đang được xét, cận nào đang được khẳng định, và kết luận dựa trên giả định nào?
