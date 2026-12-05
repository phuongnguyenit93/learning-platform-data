# Nêu đúng nguồn ngẫu nhiên, miền lượng hóa và phạm vi bảo đảm

Khi nói một thuật toán chạy trong \(O(n\log n)\), ta vẫn chưa biết phát biểu đó đang bảo đảm điều gì. Đây là thời gian trong trường hợp xấu nhất, trung bình theo một phân phối đầu vào, kỳ vọng theo các lựa chọn ngẫu nhiên của thuật toán, hay chi phí khấu hao trên một chuỗi thao tác? Một thuật toán ngẫu nhiên có thể chạy nhanh trong kỳ vọng nhưng vẫn có một số lần chạy rất chậm. Một cấu trúc dữ liệu có thể có chi phí khấu hao \(O(1)\) cho mỗi thao tác dù một thao tác riêng lẻ tốn \(O(n)\).

Để phát biểu độ phức tạp chính xác, cần nêu rõ **nguồn ngẫu nhiên**, **miền lượng hóa** và **phạm vi bảo đảm**. Nguồn ngẫu nhiên cho biết xác suất được lấy trên đầu vào hay trên các lựa chọn nội bộ của thuật toán. Miền lượng hóa cho biết phát biểu áp dụng cho mọi đầu vào, một phân phối đầu vào, mọi chuỗi thao tác hay chỉ một lần chạy. Phạm vi bảo đảm cho biết ta đang nói về thời gian, bộ nhớ, xác suất đúng, từng thao tác hay tổng chi phí của cả chuỗi.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, nơi người học phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Phạm vi học tập còn kết hợp cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Bài này xây dựng cách đọc và viết các bảo đảm sao cho không nhầm lẫn giữa trường hợp xấu nhất, trung bình, kỳ vọng, xác suất cao và khấu hao.

## 1. Một phát biểu độ phức tạp cần những thông tin nào?

Gọi:

- \(n\) là kích thước đầu vào.
- \(x\) là một đầu vào cụ thể thuộc tập đầu vào hợp lệ \(I_n\).
- \(R\) là các lựa chọn ngẫu nhiên nội bộ của thuật toán.
- \(T_A(x;R)\) là thời gian chạy của thuật toán \(A\) trên đầu vào \(x\), khi các lựa chọn ngẫu nhiên có giá trị \(R\).
- \(D_n\) là một phân phối xác suất trên các đầu vào có kích thước \(n\).

Một phát biểu như “thuật toán có thời gian kỳ vọng \(O(f(n))\)” chưa hoàn chỉnh nếu không cho biết kỳ vọng được lấy theo biến ngẫu nhiên nào.

Có thể dùng bảng câu hỏi sau để xác định phạm vi:

| Câu hỏi | Những khả năng cần phân biệt |
|---|---|
| Đầu vào được chọn thế nào? | Mọi đầu vào hợp lệ; đầu vào theo phân phối \(D_n\); đầu vào do đối thủ chọn |
| Nguồn ngẫu nhiên ở đâu? | Không có; dữ liệu đầu vào ngẫu nhiên; thuật toán tự tung đồng xu hoặc chọn pivot |
| Lượng hóa trên những gì? | Mọi đầu vào; trung bình theo phân phối; kỳ vọng theo bit ngẫu nhiên; mọi chuỗi thao tác |
| Đo đại lượng nào? | Thời gian, bộ nhớ, số phép so sánh, số lần I/O, xác suất trả lời sai |
| Phạm vi thời gian nào? | Một lần chạy; một thao tác; trung bình khấu hao trên chuỗi; toàn bộ quá trình |
| Điều kiện áp dụng? | Mọi \(n\) đủ lớn; giới hạn tải; giả định về hàm băm; mô hình đối thủ |

Một cách trình bày tốt có thể trả lời trực tiếp các câu hỏi này trong một hoặc hai câu. Chẳng hạn:

> Với mọi mảng đầu vào cố định có \(n\) phần tử phân biệt, nếu mỗi bước chọn pivot độc lập và đều trong đoạn hiện tại, số phép so sánh kỳ vọng của thuật toán là \(O(n\log n)\), trong đó kỳ vọng lấy theo các lựa chọn pivot.

Câu này cho biết đầu vào được giữ cố định, nguồn ngẫu nhiên là pivot, đại lượng đo là số phép so sánh và bảo đảm là kỳ vọng theo các lần chọn pivot.

## 2. Bảo đảm trường hợp xấu nhất

### 2.1. Định nghĩa

Với thuật toán xác định, thời gian trường hợp xấu nhất ở kích thước \(n\) là:

\[
T_{\mathrm{worst}}(n)
=\max_{x\in I_n}T_A(x).
\]

Phát biểu \(T_{\mathrm{worst}}(n)=O(f(n))\) có nghĩa tồn tại các hằng số \(c>0\) và \(n_0\) sao cho:

\[
\forall n\ge n_0,\ \forall x\in I_n:
\quad T_A(x)\le c f(n).
\]

Đây là một bảo đảm đồng đều trên mọi đầu vào hợp lệ có kích thước \(n\). Không cần giả định đầu vào thường gặp hay có phân phối xác suất nào.

### 2.2. Ví dụ: tìm kiếm tuyến tính

Tìm kiếm tuyến tính kiểm tra lần lượt các phần tử cho đến khi tìm thấy khóa hoặc hết mảng.

- Nếu khóa ở vị trí đầu, thuật toán có thể chỉ kiểm tra một phần tử.
- Nếu khóa ở cuối hoặc không xuất hiện, thuật toán có thể kiểm tra cả \(n\) phần tử.

Do đó, số phép so sánh trường hợp xấu nhất là \(\Theta(n)\). Phát biểu này áp dụng cho mọi mảng đầu vào có \(n\) phần tử, kể cả khi khóa được tìm thấy hay không, nếu tính trường hợp xấu nhất trên cả vị trí khóa và giá trị dữ liệu.

### 2.3. Ưu điểm và giới hạn

Bảo đảm trường hợp xấu nhất hữu ích khi hệ thống cần giới hạn tài nguyên có thể dự đoán, chẳng hạn dịch vụ phải đáp ứng thời hạn hoặc xử lý đầu vào do người dùng không tin cậy cung cấp.

Tuy nhiên, cận xấu nhất có thể không mô tả hiệu năng thường gặp. Nếu đầu vào xấu rất hiếm hoặc cấu trúc dữ liệu thực tế có tính chất đặc biệt, cận xấu nhất có thể khá bảo thủ. Điều đó không làm cận sai; nó chỉ trả lời một câu hỏi thận trọng hơn.

## 3. Bảo đảm trung bình theo phân phối đầu vào

### 3.1. Định nghĩa

Trường hợp trung bình yêu cầu một phân phối xác suất \(D_n\) trên các đầu vào kích thước \(n\). Thời gian trung bình được định nghĩa:

\[
T_{\mathrm{avg}}(n)
=\mathbb{E}_{X\sim D_n}[T_A(X)].
\]

Phát biểu \(T_{\mathrm{avg}}(n)=O(f(n))\) có nghĩa thời gian kỳ vọng khi đầu vào được lấy theo \(D_n\) có cận \(O(f(n))\).

Nguồn ngẫu nhiên ở đây là **việc chọn đầu vào theo phân phối \(D_n\)**. Thuật toán có thể hoàn toàn xác định. Nếu không nêu \(D_n\), cụm từ “thời gian trung bình” không xác định một đại lượng toán học duy nhất.

### 3.2. Ví dụ: tìm kiếm tuyến tính trên vị trí khóa đồng đều

Giả sử mảng có \(n\) phần tử và khóa chắc chắn xuất hiện đúng một lần. Giả sử vị trí của khóa được phân phối đều trong \(n\) vị trí. Số phép so sánh là vị trí của khóa, nên:

\[
\begin{aligned}
\mathbb{E}[C]
&=\frac{1}{n}\sum_{i=1}^{n}i\\
&=\frac{n+1}{2}\\
&=\Theta(n).
\end{aligned}
\]

Kết quả này phụ thuộc giả định vị trí khóa đồng đều. Nếu khóa thường nằm ở đầu mảng, chi phí trung bình có thể thấp hơn; nếu khóa thường nằm cuối, chi phí có thể cao hơn. Nếu khóa có thể vắng mặt, cần đưa trường hợp đó cùng xác suất của nó vào phân phối.

### 3.3. Vì sao phải nêu phân phối?

Cùng một thuật toán xác định có thể có nhiều thời gian trung bình khác nhau dưới các phân phối đầu vào khác nhau. Ví dụ, một thuật toán sắp xếp có thể hoạt động rất tốt trên dữ liệu gần như đã sắp xếp, nhưng tốn nhiều công việc trên dữ liệu đảo ngược.

Do đó, không nên viết đơn giản “thuật toán chạy \(O(n\log n)\) trung bình” nếu không chỉ rõ trung bình trên hoán vị đồng đều, trên một tập dữ liệu thực nghiệm hay trên một mô hình đầu vào khác.

Phân phối cần mô tả đủ rõ các yếu tố ảnh hưởng đến chi phí, chẳng hạn:

- Mỗi hoán vị có xác suất như nhau hay không.
- Các giá trị có độc lập và phân phối giống nhau hay không.
- Khóa tìm kiếm có thể vắng mặt hay không.
- Kích thước đầu vào được giữ cố định hay cũng là biến ngẫu nhiên.
- Các trường hợp hiếm có xác suất bao nhiêu.

## 4. Bảo đảm kỳ vọng của thuật toán ngẫu nhiên

### 4.1. Định nghĩa

Một thuật toán ngẫu nhiên có thể tự tạo ngẫu nhiên trong khi xử lý một đầu vào đã cố định. Khi đó, với mỗi đầu vào \(x\), thời gian \(T_A(x;R)\) là biến ngẫu nhiên theo các lựa chọn nội bộ \(R\).

Bảo đảm thời gian kỳ vọng theo thuật toán thường có dạng:

\[
\forall x\in I_n:\quad
\mathbb{E}_{R}[T_A(x;R)]
\le c f(n).
\]

Điểm quan trọng là đầu vào \(x\) được giữ cố định trong phát biểu; kỳ vọng được lấy theo nguồn ngẫu nhiên của thuật toán.

Đây là phát biểu mạnh hơn việc chỉ lấy trung bình trên một phân phối đầu vào cụ thể. Nó yêu cầu cận kỳ vọng đúng với từng đầu vào hợp lệ, với các giả định đã nêu về nguồn ngẫu nhiên.

### 4.2. Ví dụ: Quicksort ngẫu nhiên

Quicksort chọn pivot, phân hoạch mảng thành các phần tử nhỏ hơn và lớn hơn pivot, rồi sắp xếp đệ quy hai phần.

Nếu pivot được chọn ngẫu nhiên đều trong đoạn hiện tại, thì với mọi mảng đầu vào cố định gồm \(n\) khóa phân biệt, số phép so sánh kỳ vọng là:

\[
\mathbb{E}_{R}[C(x;R)]=O(n\log n).
\]

Ở đây:

- Đầu vào \(x\) được cố định trước khi chạy.
- \(R\) là chuỗi lựa chọn pivot ngẫu nhiên.
- Kỳ vọng được tính theo các lựa chọn pivot.
- Đại lượng được phân tích là số phép so sánh.

Một lần chạy cụ thể vẫn có thể chọn pivot rất xấu liên tiếp và thực hiện \(\Theta(n^2)\) phép so sánh. Vì vậy, \(O(n\log n)\) kỳ vọng không có nghĩa mọi lần chạy đều mất \(O(n\log n)\).

Với thuật toán ngẫu nhiên, cần phân biệt ít nhất hai cách lấy cực đại:

- **Thời gian kỳ vọng xấu nhất theo đầu vào:** \(\max_{x\in I_n}\mathbb{E}_{R}[T_A(x;R)]\). Với Quicksort ngẫu nhiên, đại lượng này là \(O(n\log n)\) khi xét số phép so sánh.
- **Thời gian xấu nhất theo cả đầu vào và lựa chọn ngẫu nhiên:** \(\max_{x\in I_n,\,R}T_A(x;R)\). Với Quicksort, đại lượng này có thể là \(\Theta(n^2)\).

Một số tài liệu dùng cụm “worst-case” cho đại lượng thứ nhất, một số ngữ cảnh lại nói đến đại lượng thứ hai. Khi có ngẫu nhiên nội bộ, hãy viết công thức hoặc giải thích rõ cực đại được lấy trên những gì.

### 4.3. Kỳ vọng không phải thời gian của từng lần chạy

Giả sử thời gian chạy bằng 1 đơn vị với xác suất rất cao, nhưng bằng \(n^3\) với xác suất rất nhỏ. Kỳ vọng có thể vẫn nhỏ hơn một cận nào đó, nhưng một lần chạy hiếm gặp vẫn có thể tốn rất nhiều thời gian.

Kỳ vọng là trung bình có trọng số theo xác suất:

\[
\mathbb{E}[T]=\sum_t t\Pr[T=t]
\]

trong trường hợp biến ngẫu nhiên rời rạc. Nó không bảo đảm mọi kết quả gần giá trị trung bình, cũng không trực tiếp giới hạn xác suất vượt một ngưỡng cụ thể.

Nếu hệ thống cần một giới hạn cho từng lần chạy hoặc xác suất trễ hạn rất nhỏ, cần một phát biểu xác suất cao hoặc một cận xấu nhất phù hợp.

## 5. Phân biệt trung bình đầu vào và kỳ vọng theo ngẫu nhiên nội bộ

Hai loại kỳ vọng có thể trông giống nhau về công thức, nhưng biến ngẫu nhiên và miền lượng hóa khác nhau.

| Loại bảo đảm | Biến ngẫu nhiên | Đầu vào |
|---|---|---|
| Trung bình theo đầu vào | \(X\sim D_n\) | Được lấy từ phân phối \(D_n\) |
| Kỳ vọng theo thuật toán | \(R\) là bit ngẫu nhiên hoặc lựa chọn nội bộ | Giữ cố định từng \(x\) |
| Kỳ vọng đồng thời | Cả \(X\) và \(R\) | Đầu vào theo \(D_n\), thuật toán cũng ngẫu nhiên |

### 5.1. Trung bình đầu vào của thuật toán xác định

Một thuật toán xác định có thể có thời gian trung bình \(O(n\log n)\) trên các hoán vị đồng đều, dù trường hợp xấu nhất là \(O(n^2)\). Xác suất chỉ đến từ cách chọn hoán vị đầu vào.

### 5.2. Kỳ vọng của thuật toán ngẫu nhiên trên từng đầu vào

Một thuật toán ngẫu nhiên có thể bảo đảm kỳ vọng \(O(n\log n)\) cho mọi đầu vào cố định. Khi đó không cần giả định đầu vào được chọn ngẫu nhiên.

### 5.3. Kỳ vọng đồng thời

Nếu đầu vào \(X\sim D_n\) và thuật toán dùng ngẫu nhiên \(R\), ta có thể xét:

\[
\mathbb{E}_{X\sim D_n}
\left[
\mathbb{E}_{R}[T_A(X;R)\mid X]
\right].
\]

Đây là kỳ vọng trên cả phân phối đầu vào và lựa chọn nội bộ. Nếu chỉ công bố giá trị này, không thể tự suy ra rằng cận đúng cho từng đầu vào cố định. Một số đầu vào có thể có chi phí kỳ vọng cao nhưng xác suất xuất hiện thấp trong \(D_n\).

Khi viết kết quả, cần nói rõ đang lấy kỳ vọng theo \(X\), theo \(R\), hay theo cả hai.

## 6. Bảo đảm xác suất cao

### 6.1. Định nghĩa

Bảo đảm xác suất cao (with high probability) nói rằng một sự kiện tốt xảy ra với xác suất rất gần 1. Ví dụ, một thuật toán có thời gian \(O(f(n))\) với xác suất cao nếu tồn tại các hằng số \(c_1,c_2>0\) sao cho:

\[
\Pr_R[T_A(x;R)\le c_1 f(n)]
\ge 1-\frac{1}{n^{c_2}}
\]

với mọi đầu vào \(x\) thuộc miền đã nêu và \(n\) đủ lớn.

Số mũ trong xác suất thất bại có thể được chọn theo định lý cụ thể. Một cách viết tổng quát hơn là:

\[
\Pr_R[T_A(x;R)>c f(n)]\le\delta(n),
\]

trong đó \(\delta(n)\) là xác suất thất bại và phải được mô tả rõ. Thường \(\delta(n)\) giảm về 0 khi \(n\) tăng, nhưng tốc độ giảm có ý nghĩa thực tế: \(1/n\), \(1/n^3\) và \(2^{-n}\) là các mức khác nhau.

### 6.2. Nguồn xác suất phải được nêu

Xác suất cao có thể được tính theo:

- Các lựa chọn ngẫu nhiên của thuật toán, với đầu vào cố định.
- Đầu vào lấy từ một phân phối đã xác định.
- Cả đầu vào và lựa chọn nội bộ.

Ví dụ, câu “cấu trúc có chiều cao \(O(\log n)\) với xác suất cao” chưa đủ rõ. Cần nêu xác suất được lấy theo các phép tung đồng xu xây dựng cấu trúc, theo tập khóa đầu vào, hay theo cả hai.

### 6.3. Xác suất cao khác kỳ vọng

Kỳ vọng giới hạn trung bình có trọng số. Xác suất cao giới hạn xác suất vượt một ngưỡng cụ thể.

Ví dụ, nếu:

\[
\mathbb{E}[T]\le 100,
\]

thì theo bất đẳng thức Markov, với \(a>0\):

\[
\Pr[T\ge a]\le\frac{100}{a}.
\]

Chọn \(a=100n\) chỉ cho cận xác suất không quá \(1/n\). Đây là một suy luận có thể dùng khi \(T\) không âm, nhưng cận thu được có thể lỏng. Một định lý tập trung xác suất mạnh hơn có thể cho xác suất thất bại giảm nhanh hơn.

Vì vậy, không nên đổi một bảo đảm kỳ vọng thành bảo đảm xác suất cao cùng ngưỡng mà không có chứng minh bổ sung.

### 6.4. Xác suất đúng và xác suất chạy nhanh là hai đại lượng khác nhau

Một thuật toán có thể:

- Trả kết quả đúng với xác suất cao nhưng thời gian chạy có cận xấu.
- Luôn trả kết quả đúng nhưng thời gian chạy là biến ngẫu nhiên.
- Có thời gian chạy ổn định nhưng có xác suất trả kết quả sai.

Khi công bố bảo đảm, phải chỉ rõ xác suất đang áp dụng cho tính đúng đắn, thời gian, bộ nhớ hay một sự kiện khác.

## 7. Bảo đảm khấu hao trên chuỗi thao tác

### 7.1. Định nghĩa

Phân tích khấu hao (amortized analysis) xét tổng chi phí của một chuỗi thao tác, thay vì chỉ xét chi phí lớn nhất của một thao tác riêng lẻ.

Gọi \(\sigma=(op_1,\ldots,op_m)\) là một chuỗi gồm \(m\) thao tác hợp lệ, và \(c_i\) là chi phí thực tế của thao tác thứ \(i\). Một bảo đảm tổng chi phí có dạng:

\[
\forall \sigma\in\Sigma_m:\quad
\sum_{i=1}^{m}c_i=O(m).
\]

Khi đó, chi phí khấu hao trung bình trên mỗi thao tác là \(O(1)\).

Từ “trung bình” trong câu này không nhất thiết có nghĩa lấy kỳ vọng theo phân phối xác suất. Đây là chi phí trung bình trên một chuỗi thao tác, với bảo đảm có thể đúng cho mọi chuỗi hợp lệ.

### 7.2. Ví dụ: mảng động tăng gấp đôi dung lượng

Giả sử một mảng động tăng dung lượng gấp đôi mỗi khi đầy. Thao tác thêm phần tử thường chỉ ghi một phần tử mới, chi phí \(O(1)\). Khi mảng đầy, chương trình cấp phát vùng nhớ lớn hơn và sao chép các phần tử cũ; thao tác đó có thể tốn \(O(n)\).

Dù một lần thêm có thể đắt, tổng chi phí của \(m\) lần thêm liên tiếp vẫn là \(O(m)\), nếu dung lượng tăng theo cấp số nhân và mỗi lần mở rộng sao chép số phần tử đã lưu.

Các lần sao chép có kích thước xấp xỉ:

\[
1+2+4+\cdots+2^k<2^{k+1}.
\]

Nếu số phần tử cuối cùng là \(m\), tổng số phần tử được sao chép là \(O(m)\). Cộng thêm \(m\) thao tác ghi phần tử, tổng chi phí là \(O(m)\).

Vì vậy, thao tác thêm có chi phí khấu hao \(O(1)\) trên chuỗi thao tác, nhưng không có nghĩa từng thao tác đều chạy trong \(O(1)\) thời gian trường hợp xấu nhất.

### 7.3. Ba phương pháp phân tích khấu hao

**Phương pháp tổng hợp (aggregate method):** tính trực tiếp tổng chi phí của \(m\) thao tác rồi chia cho \(m\). Nếu tổng là \(O(m)\), chi phí khấu hao là \(O(1)\) mỗi thao tác.

**Phương pháp kế toán (accounting method):** gán cho mỗi thao tác một khoản phí khấu hao. Thao tác rẻ có thể trả dư để tích lũy tín dụng, dùng chi trả cho thao tác đắt về sau. Cần bảo đảm số dư tín dụng không âm ở mọi thời điểm.

**Phương pháp thế năng (potential method):** định nghĩa hàm thế năng \(\Phi_i\) cho trạng thái cấu trúc dữ liệu sau thao tác thứ \(i\). Chi phí khấu hao của thao tác \(i\) là:

\[
\widehat c_i=c_i+\Phi_i-\Phi_{i-1}.
\]

Cộng từ thao tác 1 đến \(m\):

\[
\sum_{i=1}^{m}\widehat c_i
=\sum_{i=1}^{m}c_i+\Phi_m-\Phi_0.
\]

Nếu \(\Phi_0=0\) và \(\Phi_m\ge0\), ta suy ra:

\[
\sum_{i=1}^{m}c_i
\le\sum_{i=1}^{m}\widehat c_i.
\]

Do đó, nếu tổng chi phí khấu hao được chặn bởi \(O(m)\), tổng chi phí thực tế cũng được chặn bởi \(O(m)\).

### 7.4. Khấu hao không phải kỳ vọng

Một chứng minh khấu hao có thể áp dụng cho mọi chuỗi thao tác hợp lệ, kể cả chuỗi được đối thủ chọn, và không cần tung đồng xu. Không được kết luận “mỗi thao tác chạy \(O(1)\) với xác suất cao” từ một chứng minh khấu hao \(O(1)\).

Nếu cấu trúc dữ liệu là ngẫu nhiên, có thể có phân tích khấu hao kỳ vọng hoặc xác suất cao. Khi đó cần nêu cả hai yếu tố: tổng chi phí trên chuỗi thao tác và nguồn ngẫu nhiên mà xác suất hoặc kỳ vọng dựa vào.

## 8. Miền lượng hóa và thứ tự các lượng từ

Thứ tự các lượng từ là phần cốt lõi của một bảo đảm.

### 8.1. Cận xấu nhất

\[
\forall x\in I_n:\quad T(x)\le c f(n).
\]

Mọi đầu vào hợp lệ đều phải thỏa cận.

### 8.2. Kỳ vọng theo thuật toán cho từng đầu vào

\[
\forall x\in I_n:\quad
\mathbb{E}_{R}[T(x;R)]\le c f(n).
\]

Với mỗi đầu vào cố định, lấy kỳ vọng theo ngẫu nhiên nội bộ và yêu cầu cận đúng.

### 8.3. Trung bình theo phân phối đầu vào

\[
\mathbb{E}_{X\sim D_n}[T(X)]\le c f(n).
\]

Chỉ cần cận trung bình theo phân phối \(D_n\). Điều này không yêu cầu mọi đầu vào đều có chi phí nhỏ.

### 8.4. Xác suất cao cho từng đầu vào

\[
\forall x\in I_n:\quad
\Pr_R[T(x;R)\le c f(n)]\ge1-\delta(n).
\]

Đầu vào được cố định trước; xác suất được lấy theo lựa chọn ngẫu nhiên của thuật toán.

Các công thức này không thể thay thế lẫn nhau. Đặc biệt, một phát biểu trung bình theo \(D_n\) không tự động cho cận với mọi \(x\), và một cận kỳ vọng không tự động cho cận xác suất cao cùng ngưỡng.

## 9. Mô hình đối thủ khi thuật toán có ngẫu nhiên

Với thuật toán ngẫu nhiên, cách đối thủ chọn đầu vào có thể ảnh hưởng đến bảo đảm.

### 9.1. Đối thủ không biết các bit ngẫu nhiên

Trong mô hình đối thủ không thích nghi (oblivious adversary), đầu vào hoặc chuỗi thao tác được chọn trước khi các lựa chọn ngẫu nhiên của thuật toán được biết. Thuật toán có thể dùng ngẫu nhiên để chống lại cấu trúc đầu vào bất lợi.

Một bảo đảm dạng:

\[
\forall x:\quad \mathbb{E}_{R}[T(x;R)]\le O(f(n))
\]

thường được hiểu là đúng cho mọi đầu vào cố định, với kỳ vọng theo \(R\).

### 9.2. Đối thủ thích nghi

Trong mô hình đối thủ thích nghi (adaptive adversary), đối thủ có thể chọn thao tác tiếp theo dựa trên những gì đã quan sát từ quá trình chạy. Nếu đối thủ quan sát được thông tin về các lựa chọn ngẫu nhiên hoặc trạng thái nội bộ, chuỗi thao tác tương lai có thể phụ thuộc vào \(R\).

Khi đó, không thể tự động dùng một chứng minh chỉ đúng cho chuỗi được cố định trước. Cần nêu đối thủ quan sát được gì và chứng minh được thiết kế cho mô hình nào.

Ví dụ, một hàm băm ngẫu nhiên có thể phân phối khóa tốt nếu tập khóa được cố định độc lập với hàm băm. Nếu đối thủ biết hàm băm đã chọn và có thể chủ động tạo khóa va chạm, giả định về tính độc lập không còn đúng.

### 9.3. Mô tả đối thủ là một phần của định lý

Khi đọc một kết quả về thuật toán ngẫu nhiên, hãy kiểm tra:

- Đối thủ chọn toàn bộ đầu vào trước hay chọn từng phần trong lúc chạy?
- Đối thủ biết thuật toán nhưng có biết seed hoặc hàm băm cụ thể không?
- Đối thủ quan sát đầu ra trung gian nào?
- Đối thủ có thể thay đổi đầu vào sau khi quan sát không?
- Bảo đảm là kỳ vọng, xác suất cao hay trường hợp xấu nhất theo đối thủ?

Một phát biểu “đúng với mọi đầu vào” vẫn cần làm rõ “đầu vào” được chọn độc lập với ngẫu nhiên nội bộ hay có thể phụ thuộc vào thông tin mà đối thủ quan sát.

## 10. Bảo đảm thời gian và bảo đảm tính đúng đắn

Độ phức tạp thời gian không nói lên xác suất thuật toán trả kết quả đúng. Với thuật toán ngẫu nhiên, cần tách hai loại bảo đảm.

### 10.1. Thuật toán Las Vegas

Thuật toán Las Vegas luôn trả kết quả đúng, nhưng thời gian chạy có thể là biến ngẫu nhiên. Ví dụ, một thuật toán có thể lặp lại cho đến khi lấy được một cấu hình thỏa điều kiện. Ta phân tích kỳ vọng hoặc xác suất cao của thời gian, còn tính đúng đắn được bảo đảm cho mọi lần chạy kết thúc.

Phát biểu điển hình:

- Kết quả luôn đúng.
- Thời gian kỳ vọng là \(O(f(n))\).

Cần kiểm tra thêm thuật toán có kết thúc với xác suất 1 hay không và thời gian kỳ vọng có hữu hạn hay không.

### 10.2. Thuật toán Monte Carlo

Thuật toán Monte Carlo có giới hạn thời gian hoặc số bước, nhưng có thể trả kết quả sai với một xác suất nhỏ.

Một phát biểu có thể là:

\[
\Pr_R[\text{thuật toán trả lời sai trên }x]\le\varepsilon.
\]

Ở đây xác suất áp dụng cho tính đúng đắn, không phải thời gian. Có thể đồng thời có một cận thời gian xác định và một cận xác suất lỗi.

### 10.3. Không trộn xác suất lỗi với xác suất chậm

Một thuật toán có thể chạy trong \(O(n^3)\) thời gian ở mọi lần chạy nhưng trả lời sai với xác suất \(1/1000\). Một thuật toán khác luôn đúng nhưng có thời gian kỳ vọng \(O(n^2)\) và một số lần chạy rất chậm.

Hai phát biểu này đo hai rủi ro khác nhau. Khi viết đặc tả hệ thống, nên nêu riêng giới hạn thời gian và xác suất lỗi.

## 11. Bảng so sánh các loại bảo đảm

| Loại bảo đảm | Nguồn ngẫu nhiên | Miền lượng hóa | Ý nghĩa |
|---|---|---|---|
| Worst-case | Không cần xác suất | Mọi đầu vào hợp lệ | Chặn chi phí lớn nhất |
| Average-case | Phân phối đầu vào \(D_n\) | Trung bình theo \(D_n\) | Chi phí trung bình của đầu vào được lấy mẫu |
| Expected randomized | Ngẫu nhiên nội bộ \(R\) | Với từng đầu vào cố định | Trung bình thời gian theo các lần chạy ngẫu nhiên |
| High probability | Phải nêu nguồn xác suất | Xác suất sự kiện tốt | Xác suất vượt ngưỡng được giới hạn |
| Amortized | Không nhất thiết có ngẫu nhiên | Mọi chuỗi thao tác hợp lệ | Chặn tổng chi phí trên chuỗi |

Các loại bảo đảm có thể cùng xuất hiện trong một kết quả. Chẳng hạn, một cấu trúc dữ liệu ngẫu nhiên có thể có thời gian thao tác kỳ vọng \(O(\log n)\) và tổng chi phí khấu hao \(O(m\log n)\) trên một chuỗi \(m\) thao tác. Khi đó, phải nêu rõ kỳ vọng lấy theo cách xây dựng cấu trúc, theo thao tác hay theo cả hai.

## 12. Cách viết một bảo đảm đầy đủ

Có thể dùng mẫu sau để tránh phát biểu mơ hồ.

**Bước 1 — Nêu đại lượng:** số phép so sánh, thời gian, bộ nhớ, số lần truy cập hoặc xác suất lỗi.

**Bước 2 — Nêu kích thước:** \(n\) là số phần tử, số đỉnh, số bit hay độ dài chuỗi thao tác.

**Bước 3 — Nêu nguồn ngẫu nhiên:** đầu vào theo \(D_n\), lựa chọn nội bộ \(R\), hoặc không có nguồn ngẫu nhiên.

**Bước 4 — Nêu miền lượng hóa:** mọi đầu vào cố định, đầu vào lấy theo phân phối, mọi chuỗi thao tác hay xác suất trên các lần chạy.

**Bước 5 — Nêu phạm vi:** từng thao tác hay tổng chuỗi; một lần chạy hay kỳ vọng; cận trên, cận dưới hay cận chặt.

**Bước 6 — Nêu giả định:** phân phối khóa, hệ số tải, mô hình đối thủ, độc lập của các phép chọn ngẫu nhiên, hoặc giới hạn tài nguyên.

Ví dụ phát biểu tốt:

> Với mọi mảng cố định gồm \(n\) khóa phân biệt, Quicksort chọn pivot độc lập và đều trong đoạn hiện tại có số phép so sánh kỳ vọng \(O(n\log n)\), trong đó kỳ vọng lấy theo các lựa chọn pivot. Một lần chạy cụ thể vẫn có thể dùng \(\Theta(n^2)\) phép so sánh.

Ví dụ phát biểu chưa đủ:

> Quicksort nhanh \(O(n\log n)\) trung bình.

Phát biểu thứ hai không nói rõ trung bình theo hoán vị đầu vào hay theo pivot ngẫu nhiên, cũng không nêu đại lượng đang đếm.

## 13. Những lỗi thường gặp

- **Nói “trung bình” mà không nêu phân phối.** Trung bình theo dữ liệu đầu vào cần một phân phối cụ thể.
- **Nói “kỳ vọng” mà không nêu biến ngẫu nhiên.** Cần nói kỳ vọng theo đầu vào, bit ngẫu nhiên của thuật toán hay cả hai.
- **Nhầm expected với high probability.** Cận kỳ vọng không bảo đảm mọi lần chạy gần giá trị trung bình.
- **Nhầm amortized với average-case.** Khấu hao là tổng chi phí trên chuỗi thao tác; average-case là kỳ vọng theo phân phối đầu vào.
- **Dùng cận kỳ vọng cho từng đầu vào nhưng chỉ chứng minh trung bình theo phân phối.** Hai miền lượng hóa khác nhau.
- **Bỏ qua mô hình đối thủ.** Bảo đảm cho đầu vào được chọn trước có thể không áp dụng khi đối thủ thích nghi.
- **Nhầm xác suất đúng với xác suất chạy nhanh.** Đây là hai sự kiện khác nhau.
- **Cho rằng amortized \(O(1)\) có nghĩa mỗi thao tác worst-case \(O(1)\).** Một số thao tác riêng lẻ vẫn có thể tốn \(O(n)\).
- **Bỏ qua điều kiện của định lý.** Các giả định về độc lập, phân phối đều, hệ số tải hoặc giới hạn kích thước là một phần của bảo đảm.

## 14. Bài tập tự kiểm tra

1. Một thuật toán xác định có thời gian trung bình \(O(n)\). Cần biết thêm thông tin nào để phát biểu này có nghĩa?
2. Phân biệt \(\mathbb{E}_{X\sim D_n}[T(X)]\) và \(\mathbb{E}_{R}[T(x;R)]\).
3. Quicksort ngẫu nhiên có số phép so sánh kỳ vọng \(O(n\log n)\) trên mỗi đầu vào cố định. Điều này có nghĩa mọi lần chạy đều \(O(n\log n)\) không?
4. Bảo đảm xác suất cao cần nêu những thành phần nào?
5. Vì sao expected \(O(n)\) không tự động có nghĩa thời gian vượt \(10n\) với xác suất cực nhỏ?
6. Mảng động có thao tác thêm khấu hao \(O(1)\). Một lần thêm có thể tốn \(O(n)\) không? Vì sao?
7. Phân tích khấu hao có nhất thiết dùng xác suất không?
8. Một đối thủ thích nghi có thể làm thay đổi cách áp dụng bảo đảm của thuật toán ngẫu nhiên như thế nào?
9. Phân biệt thuật toán Las Vegas và Monte Carlo theo tính đúng đắn và thời gian.
10. Khi một bài báo nói “\(O(1)\) kỳ vọng”, hãy nêu ít nhất bốn câu hỏi cần kiểm tra trước khi áp dụng kết quả.

**Đáp án gợi ý**

1. Cần nêu phân phối \(D_n\) trên đầu vào kích thước \(n\), hoặc làm rõ nguồn ngẫu nhiên khác nếu có.
2. Vế thứ nhất lấy trung bình theo đầu vào ngẫu nhiên từ \(D_n\); vế thứ hai giữ đầu vào \(x\) cố định và lấy trung bình theo lựa chọn nội bộ của thuật toán.
3. Không. Một lần chạy cụ thể có thể chọn pivot xấu và cần \(\Theta(n^2)\) phép so sánh.
4. Nêu sự kiện được bảo đảm, ngưỡng chi phí, xác suất thất bại \(\delta(n)\), nguồn xác suất và miền đầu vào áp dụng.
5. Kỳ vọng có thể bị ảnh hưởng bởi các trường hợp hiếm nhưng rất đắt; muốn có cận đuôi cần bất đẳng thức xác suất hoặc định lý tập trung phù hợp.
6. Có. Khi mảng đầy, thao tác thêm có thể cấp phát mảng mới và sao chép \(n\) phần tử; tổng chi phí trên chuỗi thao tác vẫn tuyến tính.
7. Không. Có thể chứng minh tổng chi phí trên mọi chuỗi thao tác bằng phương pháp tổng hợp, kế toán hoặc thế năng mà không dùng xác suất.
8. Đối thủ có thể chọn thao tác tiếp theo dựa trên thông tin đã quan sát, khiến chuỗi đầu vào phụ thuộc vào các lựa chọn ngẫu nhiên; chứng minh cho chuỗi cố định có thể không còn áp dụng.
9. Las Vegas luôn đúng khi kết thúc nhưng thời gian có thể ngẫu nhiên; Monte Carlo có giới hạn thời gian nhưng có xác suất trả lời sai.
10. Kỳ vọng theo biến nào; đầu vào cố định hay theo phân phối; miền lượng hóa là gì; đại lượng đo là thời gian hay số phép toán; phạm vi là mỗi thao tác hay cả chuỗi; mô hình đối thủ và giả định nào được dùng.

## 15. Ghi nhớ

Một bảo đảm độ phức tạp chỉ rõ nghĩa khi biết nguồn ngẫu nhiên, miền lượng hóa và phạm vi đo. Worst-case chặn chi phí trên mọi đầu vào; average-case lấy trung bình theo một phân phối đầu vào; expected của thuật toán ngẫu nhiên lấy kỳ vọng theo các lựa chọn nội bộ cho đầu vào đã cố định; high probability giới hạn xác suất vượt ngưỡng; amortized chặn tổng chi phí trên một chuỗi thao tác.

Khi đọc hoặc viết một định lý, hãy xác định biến ngẫu nhiên, thứ tự lượng hóa, mô hình đối thủ, đại lượng được đo và việc bảo đảm áp dụng cho một lần chạy, một thao tác hay cả chuỗi. Cách diễn đạt chính xác giúp tránh biến một kết quả trung bình thành lời hứa cho mọi lần chạy, hoặc nhầm chi phí khấu hao với một bảo đảm xác suất.
