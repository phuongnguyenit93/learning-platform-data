# Chỉ rõ nguồn ngẫu nhiên trong một phân tích kỳ vọng

Một kết luận như “thời gian chạy kỳ vọng là \(O(n\log n)\)” chưa đầy đủ nếu không nói rõ kỳ vọng được lấy theo biến ngẫu nhiên nào. Thuật toán có thể tự tung đồng xu, đầu vào có thể được lấy từ một phân bố xác suất, hoặc môi trường thực thi có thể tạo ra các biến động ngẫu nhiên. Ba nguồn này dẫn đến ba mô hình phân tích khác nhau.

Trong phân tích thuật toán, cần tách biệt **ngẫu nhiên của thuật toán** (*algorithmic randomness*) với **ngẫu nhiên của đầu vào** (*input randomness*). Một thuật toán xác định vẫn có thể có thời gian chạy kỳ vọng nếu đầu vào được giả sử lấy từ một phân bố. Ngược lại, một thuật toán ngẫu nhiên có thể được phân tích trên từng đầu vào cố định bằng cách lấy kỳ vọng theo các bit ngẫu nhiên nội bộ.

Bài thực hành này xây dựng cách xác định không gian xác suất, viết đúng ký hiệu kỳ vọng và kiểm tra nguồn ngẫu nhiên qua hai ví dụ: Randomized Quick Sort trên đầu vào cố định và tìm kiếm tuyến tính trên đầu vào ngẫu nhiên.

## 1. Chi phí chạy là một biến ngẫu nhiên khi nào?

Gọi \(x\) là một đầu vào và \(A\) là thuật toán. Chi phí chạy được ký hiệu \(C_A(x)\).

Nếu thuật toán xác định và đầu vào \(x\) đã cố định, \(C_A(x)\) là một số xác định. Không có phép lấy kỳ vọng nào cần thiết nếu chưa đưa thêm một nguồn ngẫu nhiên vào mô hình.

Chi phí trở thành biến ngẫu nhiên trong các trường hợp:

- Thuật toán sử dụng bit ngẫu nhiên, phép chọn ngẫu nhiên hoặc lấy mẫu.
- Đầu vào được sinh theo một phân bố xác suất.
- Môi trường được mô hình hóa bằng các biến ngẫu nhiên, chẳng hạn xác suất cache hit hoặc thời gian dịch vụ.
- Có nhiều nguồn ngẫu nhiên cùng xuất hiện.

Vì vậy, câu hỏi đầu tiên không phải là “kỳ vọng bằng bao nhiêu?” mà là:

> Biến ngẫu nhiên nào được lấy mẫu, phân bố của nó là gì, và những gì đã được cố định khi lấy kỳ vọng?

## 2. Ba nguồn ngẫu nhiên cần phân biệt

### Ngẫu nhiên từ chính thuật toán

Thuật toán chủ động sử dụng các bit ngẫu nhiên để chọn hành động. Ví dụ:

- Randomized Quick Sort chọn pivot ngẫu nhiên.
- Thuật toán băm ngẫu nhiên chọn hàm băm từ một họ hàm.
- Thuật toán lấy mẫu chọn một tập con ngẫu nhiên.
- Thuật toán Monte Carlo tung đồng xu để quyết định hoặc ước lượng.

Với đầu vào \(x\) đã cố định, chi phí phụ thuộc vào kết quả các lựa chọn ngẫu nhiên. Gọi \(R\) là toàn bộ ngẫu nhiên nội bộ, ta viết:

\[
C_A(x,R).
\]

Thời gian chạy kỳ vọng trên đầu vào cố định \(x\) là:

\[
\boxed{
\mathbb E_R[C_A(x,R)\mid X=x].
}
\]

Nếu \(x\) đã được cố định từ đầu và \(R\) độc lập với nó, thường viết gọn \(\mathbb E_R[C_A(x,R)]\).

### Ngẫu nhiên từ phân bố đầu vào

Thuật toán không nhất thiết có ngẫu nhiên nội bộ. Thay vào đó, đầu vào \(X\) được lấy theo một phân bố \(D\).

Với thuật toán xác định, chi phí \(C_A(X)\) là biến ngẫu nhiên do \(X\) ngẫu nhiên. Thời gian chạy trung bình theo phân bố đầu vào:

\[
\boxed{
\mathbb E_{X\sim D}[C_A(X)].
}
\]

Đây là phân tích trường hợp trung bình (*average-case analysis*). Kết quả phụ thuộc vào phân bố \(D\); nếu đổi phân bố, kỳ vọng có thể đổi dù thuật toán không thay đổi.

### Ngẫu nhiên từ môi trường

Trong một mô hình thực thi, thời gian có thể phụ thuộc các yếu tố như:

- Cache hit hoặc cache miss.
- Lịch CPU và thời điểm tiến trình được cấp tài nguyên.
- Thời gian phản hồi của thiết bị lưu trữ hoặc dịch vụ mạng.
- Nhiễu đo và tải nền.

Gọi \(E\) là biến ngẫu nhiên mô tả môi trường. Khi đó chi phí thực thi có thể viết:

\[
C_A(x,R,E).
\]

Đây thường là mô hình hiệu năng hệ thống hoặc phân tích thực nghiệm, không tự động là phân tích độ phức tạp của thuật toán trong mô hình RAM chuẩn. Cần nói rõ có tính các yếu tố môi trường này vào mô hình hay không.

### Bảng phân biệt

| Nguồn ngẫu nhiên | Biến được lấy mẫu | Thường cố định điều gì? | Câu hỏi |
|---|---|---|---|
| Thuật toán | \(R\): bit ngẫu nhiên, pivot, mẫu | Đầu vào \(x\) | Với một đầu vào cụ thể, thuật toán chạy trung bình bao lâu? |
| Đầu vào | \(X\sim D\) | Thuật toán và quy tắc thực thi | Thuật toán chạy trung bình bao lâu trên phân bố dữ liệu đã nêu? |
| Môi trường | \(E\): cache, lịch CPU, I/O | Có thể cố định đầu vào và thuật toán | Thời gian quan sát được biến động thế nào trong môi trường này? |

## 3. Ký hiệu kỳ vọng có điều kiện

Ký hiệu kỳ vọng cần thể hiện rõ biến ngẫu nhiên:

\[
\mathbb E_R[C_A(x,R)\mid X=x]
\]

nghĩa là đầu vào đã cố định ở \(x\), còn kỳ vọng lấy theo ngẫu nhiên nội bộ \(R\).

Trong khi đó:

\[
\mathbb E_{X\sim D}[C_A(X)]
\]

lấy trung bình trên các đầu vào được sinh theo phân bố \(D\).

Nếu cả đầu vào và thuật toán đều ngẫu nhiên:

\[
\boxed{
\mathbb E_{X,R}[C_A(X,R)]
=\mathbb E_X\left[
\mathbb E_R[C_A(X,R)\mid X]
\right].
}
\]

Đẳng thức này là luật kỳ vọng toàn phần (*law of total expectation*). Nó cho thấy có thể lấy kỳ vọng theo ngẫu nhiên thuật toán sau khi cố định đầu vào, rồi lấy trung bình kết quả theo phân bố đầu vào.

Nếu có thêm ngẫu nhiên môi trường \(E\), ta có thể viết:

\[
\mathbb E_{X,R,E}[C_A(X,R,E)].
\]

Nhưng chỉ nên thêm \(E\) nếu mô hình thực sự định nghĩa phân bố của môi trường và cách nó ảnh hưởng đến chi phí.

## 4. Ví dụ 1: Randomized Quick Sort trên đầu vào cố định

Xét dãy có \(n\) khóa phân biệt. Randomized Quick Sort chọn pivot đều ngẫu nhiên trong đoạn hiện tại, phân hoạch rồi đệ quy hai phía.

Đầu vào có thể được sắp tăng, giảm hoặc theo một thứ tự bất kỳ. Trong phân tích này, ta **cố định thứ tự đầu vào** và chỉ lấy kỳ vọng theo các lần chọn pivot ngẫu nhiên.

### Biến ngẫu nhiên chỉ báo

Sắp hạng các khóa theo thứ tự tăng dần:

\[
z_1<z_2<\cdots<z_n.
\]

Với mỗi cặp \(i<j\), đặt:

\[
X_{ij}=
\begin{cases}
1,&\text{nếu }z_i\text{ và }z_j\text{ được so sánh},\\
0,&\text{nếu không.}
\end{cases}
\]

Tổng số phép so sánh là:

\[
C=\sum_{1\le i<j\le n}X_{ij}.
\]

Theo tính tuyến tính của kỳ vọng:

\[
\mathbb E_R[C]
=\sum_{1\le i<j\le n}\mathbb E_R[X_{ij}]
=\sum_{1\le i<j\le n}\Pr_R(X_{ij}=1).
\]

Vì \(X_{ij}\) là biến chỉ báo, kỳ vọng của nó chính là xác suất cặp khóa được so sánh.

### Xác suất một cặp được so sánh

Hai khóa \(z_i,z_j\) chỉ có thể được so sánh nếu một trong hai trở thành pivot đầu tiên được chọn trong đoạn khóa:

\[
\{z_i,z_{i+1},\ldots,z_j\}.
\]

Nếu một khóa ở giữa \(z_i\) và \(z_j\) được chọn trước, hai khóa bị tách sang hai phân đoạn khác nhau và không còn được so sánh với nhau.

Do pivot được chọn đều trong đoạn hiện tại, phần tử đầu tiên được chọn trong tập gồm \(j-i+1\) khóa có xác suất bằng nhau. Cặp \(z_i,z_j\) được so sánh khi phần tử đầu tiên đó là \(z_i\) hoặc \(z_j\). Vì vậy:

\[
\boxed{
\Pr_R(X_{ij}=1)=\frac{2}{j-i+1}.
}
\]

### Tính kỳ vọng số phép so sánh

Thay xác suất vào tổng:

\[
\mathbb E_R[C]
=\sum_{1\le i<j\le n}\frac{2}{j-i+1}.
\]

Gom theo khoảng cách \(d=j-i\), có \(n-d\) cặp cách nhau \(d\):

\[
\begin{aligned}
\mathbb E_R[C]
&=2\sum_{d=1}^{n-1}\frac{n-d}{d+1}\\
&=2\left((n+1)\sum_{k=2}^{n}\frac1k-(n-1)\right)\\
&=2(n+1)H_n-4n,
\end{aligned}
\]

trong đó:

\[
H_n=\sum_{k=1}^{n}\frac1k
=\Theta(\log n)
\]

là số điều hòa thứ \(n\).

Suy ra:

\[
\boxed{
\mathbb E_R[C]=\Theta(n\log n).
}
\]

Nguồn ngẫu nhiên ở đây là pivot được chọn bởi thuật toán. Kết quả đúng với mọi thứ tự đầu vào cố định có \(n\) khóa phân biệt, vì kỳ vọng được lấy theo \(R\), không phải theo một giả thiết rằng đầu vào đã được xáo trộn ngẫu nhiên.

## 5. Ví dụ 2: tìm kiếm tuyến tính trên đầu vào ngẫu nhiên

Xét thuật toán tìm kiếm tuyến tính một khóa \(q\) trong mảng có \(n\) phần tử. Thuật toán duyệt từ trái sang phải và dừng khi gặp \(q\).

Giả sử:

- \(q\) chắc chắn xuất hiện đúng một lần.
- Vị trí của \(q\) được phân bố đều trên \(n\) vị trí.
- Thuật toán là xác định, không dùng bit ngẫu nhiên.

Gọi \(X\) là vị trí của \(q\). Số phép so sánh là:

\[
C(X)=X.
\]

Vì \(X\) phân bố đều trên \(\{1,2,\ldots,n\}\):

\[
\begin{aligned}
\mathbb E_X[C(X)]
&=\frac1n\sum_{k=1}^{n}k\\
&=\frac1n\cdot\frac{n(n+1)}2\\
&=\boxed{\frac{n+1}{2}}.
\end{aligned}
\]

Thuật toán có thời gian chạy trung bình \(\Theta(n)\) theo phân bố đầu vào đã nêu. Nguồn ngẫu nhiên là vị trí của khóa trong đầu vào, không phải thuật toán.

Nếu khóa không xuất hiện, thuật toán thực hiện \(n\) phép so sánh. Nếu xác suất khóa xuất hiện là \(p\), còn xác suất không xuất hiện là \(1-p\), thì:

\[
\mathbb E[C]
=p\cdot\frac{n+1}{2}+(1-p)n,
\]

vẫn dưới giả thiết vị trí của khóa là đều khi khóa có xuất hiện.

## 6. Cùng một thuật toán có thể có hai phân tích khác nhau

Quick Sort là ví dụ rõ ràng cho việc cần ghi nguồn ngẫu nhiên.

### Quick Sort xác định, đầu vào ngẫu nhiên

Giả sử Quick Sort luôn chọn phần tử đầu tiên làm pivot. Nếu đầu vào là hoán vị ngẫu nhiên của \(n\) khóa phân biệt, thứ hạng của pivot trong mỗi đoạn có thể được phân tích theo phân bố của đầu vào. Trong mô hình hoán vị đều, thời gian chạy kỳ vọng là:

\[
\mathbb E_{X\sim D}[C_{\mathrm{det}}(X)]
=\Theta(n\log n).
\]

Ở đây thuật toán xác định, còn \(X\) ngẫu nhiên.

### Randomized Quick Sort, đầu vào cố định

Nếu đầu vào được cố định bất kỳ và thuật toán chọn pivot ngẫu nhiên, ta có:

\[
\mathbb E_R[C_{\mathrm{rand}}(x,R)]
=\Theta(n\log n).
\]

Ở đây \(x\) cố định, còn \(R\) ngẫu nhiên.

### Trường hợp xấu nhất không biến mất

Hai kết quả kỳ vọng trên không nói rằng mọi lần chạy đều có \(O(n\log n)\) phép so sánh. Randomized Quick Sort vẫn có thể chọn pivot rất lệch trong một lần chạy và tốn \(\Theta(n^2)\) phép so sánh. Kết quả \(\Theta(n\log n)\) là kỳ vọng theo các lựa chọn pivot, không phải cận trên cho từng chuỗi bit ngẫu nhiên.

Tương tự, phân tích trung bình trên đầu vào ngẫu nhiên không đảm bảo mọi đầu vào đều chạy nhanh. Một đầu vào hiếm nhưng bất lợi vẫn có thể tốn \(\Theta(n^2)\) nếu thuật toán xác định chọn pivot đầu tiên.

## 7. Ngẫu nhiên thuật toán không đồng nghĩa với ngẫu nhiên đầu vào

Có thể dùng bảng kiểm sau:

| Câu hỏi | Nếu Có | Nếu Không |
|---|---|---|
| Thuật toán có gọi bộ sinh số ngẫu nhiên, chọn pivot hoặc lấy mẫu không? | Xác định biến \(R\) và phân bố của nó | Không được tự gán ngẫu nhiên nội bộ |
| Đầu vào có được giả sử lấy từ phân bố \(D\) không? | Xác định \(X\sim D\) và mô tả \(D\) | Phân tích trên đầu vào cố định hoặc trường hợp xấu nhất |
| Môi trường có được đưa vào mô hình không? | Xác định biến \(E\), điều kiện và phân bố | Không trộn nhiễu hệ thống vào độ phức tạp thuật toán |
| Có nhiều nguồn ngẫu nhiên không? | Nêu quan hệ độc lập hoặc phụ thuộc và thứ tự lấy kỳ vọng | Không cần tạo thêm biến không tồn tại |

Đặc biệt, “đầu vào có vẻ tự nhiên” không phải là một phân bố xác suất. Muốn làm average-case analysis, cần nêu rõ cách sinh dữ liệu, ví dụ hoán vị đều, bit độc lập Bernoulli với xác suất \(p\), hay đồ thị ngẫu nhiên theo một mô hình cụ thể.

## 8. Kỳ vọng, trường hợp xấu nhất và xác suất thành công

Kỳ vọng là trung bình có trọng số theo xác suất. Nó không đồng nghĩa với cận xấu nhất:

\[
\mathbb E_R[C_A(x,R)]
\le \max_R C_A(x,R)
\]

khi không gian kết quả hữu hạn và mọi kết quả đều hợp lệ.

Một thuật toán có kỳ vọng thấp vẫn có thể có một số lần chạy rất chậm. Nếu yêu cầu bảo đảm mạnh hơn, có thể cần phân tích:

- **Cận xấu nhất:** chi phí lớn nhất trên mọi đầu vào và mọi lựa chọn ngẫu nhiên.
- **Cận kỳ vọng:** trung bình theo nguồn ngẫu nhiên được chỉ rõ.
- **Cận với xác suất cao:** xác suất chi phí vượt một ngưỡng là rất nhỏ.
- **Xác suất đúng:** khả năng thuật toán trả về đáp án chính xác.

Các đại lượng này trả lời những câu hỏi khác nhau và không thể thay thế cho nhau.

### Las Vegas và Monte Carlo

- Thuật toán **Las Vegas** luôn trả lời đúng, nhưng thời gian chạy có thể ngẫu nhiên. Ta thường phân tích \(\mathbb E_R[T(x,R)]\) với đầu vào \(x\) cố định.
- Thuật toán **Monte Carlo** có thời gian chạy được khống chế theo mô hình, nhưng có xác suất trả lời sai. Ta phân tích xác suất sai theo các bit ngẫu nhiên, có thể có điều kiện trên đầu vào cố định.

Khi báo cáo thuật toán ngẫu nhiên, cần nói riêng thời gian chạy kỳ vọng và xác suất đúng/sai nếu cả hai cùng có ý nghĩa.

## 9. Khi nguồn ngẫu nhiên phụ thuộc lẫn nhau

Không phải mọi biến ngẫu nhiên đều độc lập. Ví dụ:

- Đầu vào được sinh trước, sau đó thuật toán chọn pivot độc lập.
- Thuật toán chọn mẫu dựa trên các phần tử đã đọc.
- Đối thủ thích nghi chọn yêu cầu tiếp theo sau khi quan sát quyết định của thuật toán.
- Môi trường có thể chịu ảnh hưởng của kích thước dữ liệu hoặc số lần truy cập.

Trong các trường hợp này, không được tự ý tách kỳ vọng thành tích các kỳ vọng hoặc nhân xác suất như thể các biến độc lập.

Nếu \(R\) phụ thuộc vào \(X\), có thể viết:

\[
\mathbb E_X\left[
\mathbb E_{R\mid X}[C_A(X,R)\mid X]
\right].
\]

Ký hiệu có điều kiện làm rõ rằng phân bố của lựa chọn ngẫu nhiên có thể thay đổi theo đầu vào.

Với đối thủ thích nghi, cần xác định đối thủ quan sát được gì. Đối thủ không thích nghi chọn toàn bộ chuỗi trước khi thuật toán chạy; đối thủ thích nghi có thể phản ứng với trạng thái hoặc hành động đã quan sát. Hai mô hình có thể tạo ra bảo đảm khác nhau cho thuật toán ngẫu nhiên.

## 10. Quy trình trình bày một phân tích kỳ vọng

Khi viết một chứng minh có kỳ vọng, hãy trình bày theo thứ tự:

1. **Xác định đại lượng cần đo:** số phép so sánh, thời gian, số lần truy cập bộ nhớ hay xác suất sai.
2. **Liệt kê nguồn ngẫu nhiên:** thuật toán, đầu vào, môi trường hoặc kết hợp.
3. **Định nghĩa biến ngẫu nhiên:** ví dụ \(R\), \(X\), \(E\) và miền giá trị của chúng.
4. **Nêu phân bố:** xác suất chọn pivot, phân bố hoán vị hoặc mô hình môi trường.
5. **Nêu điều kiện đã cố định:** đầu vào cố định hay lấy trung bình trên phân bố.
6. **Định nghĩa biến chỉ báo nếu hữu ích:** chuyển tổng chi phí thành tổng các biến 0/1.
7. **Tính xác suất hoặc kỳ vọng từng phần:** dùng tính tuyến tính của kỳ vọng khi phù hợp.
8. **Kết hợp các nguồn:** dùng kỳ vọng có điều kiện và luật kỳ vọng toàn phần.
9. **Nêu loại bảo đảm:** kỳ vọng, worst-case, high-probability hay xác suất đúng.
10. **Kiểm tra giả thiết:** độc lập, phân bố đều, đầu vào hợp lệ và mô hình đối thủ.

## 11. Ví dụ về cách viết kết luận chính xác

Các phát biểu sau có ý nghĩa khác nhau:

**Chưa đủ thông tin**

> Thời gian chạy trung bình của Quick Sort là \(O(n\log n)\).

Phát biểu này không nói pivot có ngẫu nhiên không, đầu vào có phân bố gì và “trung bình” được lấy theo đâu.

**Đã chỉ rõ ngẫu nhiên của thuật toán**

> Với mọi đầu vào cố định gồm \(n\) khóa phân biệt, Randomized Quick Sort chọn pivot đều ngẫu nhiên ở mỗi đoạn. Kỳ vọng số phép so sánh theo các lựa chọn pivot là \(\Theta(n\log n)\).

**Đã chỉ rõ ngẫu nhiên của đầu vào**

> Quick Sort xác định chọn phần tử đầu tiên làm pivot. Nếu đầu vào là hoán vị đều ngẫu nhiên của \(n\) khóa phân biệt, kỳ vọng số phép so sánh theo phân bố đầu vào là \(\Theta(n\log n)\).

Hai kết luận cuối có thể cùng đúng nhưng dựa trên hai không gian xác suất khác nhau.

## 12. Những lỗi thường gặp

- **Nói “kỳ vọng” mà không chỉ biến ngẫu nhiên:** không rõ đang lấy trung bình theo thuật toán hay đầu vào.
- **Cho rằng average-case đồng nghĩa randomized algorithm:** thuật toán xác định vẫn có thể được phân tích trung bình theo phân bố đầu vào.
- **Cho rằng randomized algorithm cần đầu vào ngẫu nhiên:** có thể cố định đầu vào và chỉ lấy kỳ vọng theo bit ngẫu nhiên.
- **Không mô tả phân bố đầu vào:** “đầu vào ngẫu nhiên” không xác định một mô hình toán học nếu chưa nêu cách sinh.
- **Nhầm kỳ vọng với worst-case:** một số lần chạy có thể chậm hơn nhiều so với thời gian kỳ vọng.
- **Dùng tính độc lập khi chưa chứng minh:** các biến ngẫu nhiên có thể phụ thuộc qua trạng thái thuật toán.
- **Bỏ điều kiện của kỳ vọng:** \(\mathbb E_R[C(x,R)]\) và \(\mathbb E_X[C(X)]\) không phải cùng một đại lượng.
- **Trộn nhiễu hệ thống với độ phức tạp thuật toán:** cần nêu rõ có đưa cache, I/O hoặc lịch CPU vào mô hình hay không.
- **Chỉ báo cáo thời gian mà quên xác suất đúng:** thuật toán Monte Carlo cần nêu cả bảo đảm thời gian và xác suất sai.
- **Dùng kết quả kỳ vọng như bảo đảm từng lần chạy:** kỳ vọng không giới hạn mọi kết quả riêng lẻ.

Một phân tích kỳ vọng tốt phải nói rõ nguồn ngẫu nhiên, biến ngẫu nhiên, phân bố và điều kiện được cố định. Randomized Quick Sort có kỳ vọng \(\Theta(n\log n)\) trên từng đầu vào cố định vì pivot do thuật toán chọn ngẫu nhiên; tìm kiếm tuyến tính có kỳ vọng \((n+1)/2\) trong ví dụ trên vì vị trí khóa được giả sử phân bố đều. Chỉ khi phân biệt được hai nguồn này, ký hiệu kỳ vọng mới mô tả đúng điều đang được chứng minh.
