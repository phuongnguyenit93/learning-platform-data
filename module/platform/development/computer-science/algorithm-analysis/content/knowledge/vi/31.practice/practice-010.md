# Dựng phản ví dụ cho một kết luận cận trên hoặc cận dưới sai

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Nội dung còn bao gồm cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Thực hành tổng hợp**. Khi đọc một lời giải phân tích thuật toán, ta thường gặp các phát biểu như “thời gian chạy là O(n log n)”, “mọi thuật toán sắp xếp đều cần Ω(n²)” hoặc “vòng lặp này luôn tốn ít nhất tuyến tính”. Một công thức có thể trông hợp lý nhưng sai vì đếm thiếu vòng lặp, nhầm trường hợp đầu vào, bỏ qua mô hình tính toán hoặc dùng sai lượng từ trong định nghĩa tiệm cận.

Cách kiểm tra có hệ thống là dựng một phản ví dụ: một hàm chi phí, một họ đầu vào hoặc một dãy kích thước n làm phát biểu không thể đúng. Với mệnh đề tiệm cận, một ví dụ nhỏ hữu hạn thường chưa đủ. Ta phải chỉ ra hành vi sai vẫn xuất hiện ở kích thước tùy ý lớn, hoặc chứng minh tỷ số cần bị chặn thực ra không bị chặn.

Bài học này hướng dẫn cách đọc chính xác phát biểu O và Ω, chuyển định nghĩa thành điều kiện phủ định, tìm phản ví dụ từ tổng vòng lặp và họ đầu vào, phân biệt best-case với worst-case, và kiểm tra cận của một thuật toán khác với cận dưới của cả bài toán. Mỗi phản ví dụ cần đi kèm mô hình, giả định và lập luận đủ để người khác kiểm chứng.

## 1. Phản ví dụ trong phân tích tiệm cận là gì?

Một phản ví dụ là trường hợp cụ thể làm một phát biểu tổng quát sai. Trong phân tích tiệm cận, đối tượng thường không chỉ là một đầu vào riêng lẻ mà là một hàm theo kích thước đầu vào hoặc một họ đầu vào có kích thước tăng không giới hạn.

Giả sử T(n) là số phép toán của thuật toán với kích thước n. Một phát biểu như:

\[
T(n)=O(g(n))
\]

khẳng định rằng từ một kích thước đủ lớn trở đi, T(n) luôn bị chặn trên bởi một hằng số nhân với g(n).

Muốn bác bỏ, ta cần chứng minh không tồn tại cặp hằng số hợp lệ nào có thể tạo ra cận đó. Một vài giá trị T(10), T(100) lớn hơn g(n) chưa đủ, vì hằng số c có thể hấp thụ khác biệt ở các kích thước nhỏ.

### 1.1. Phản ví dụ hữu hạn và phản ví dụ tiệm cận

Xét hai phát biểu:

- “Với n = 5, T(n) lớn hơn 10n.”
- “T(n) không thuộc O(n).”

Phát biểu đầu có thể được bác bỏ bằng một giá trị n = 5 phù hợp. Phát biểu sau nói về mọi kích thước đủ lớn, nên cần một lập luận tiệm cận.

Ví dụ, T(n) = n + 100 lớn hơn n với nhiều giá trị nhỏ, nhưng vẫn là O(n), vì:

\[
n+100\leq101n\quad\text{khi }n\geq1
\]

Do đó, “tìm một n khiến T(n) > g(n)” không phải cách bác bỏ O(g(n)); cận O cho phép một hằng số c lớn hơn 1 và bỏ qua một đoạn đầu hữu hạn.

### 1.2. Phản ví dụ phải khớp đúng mệnh đề

Trước khi dựng phản ví dụ, hãy xác định:
- Hàm chi phí là thời gian, bộ nhớ, số phép so sánh hay số lần I/O?
- n đo số phần tử, số bit, số đỉnh hay đại lượng nào?
- Phát biểu áp dụng cho mọi đầu vào, đầu vào xấu nhất, trung bình hay tốt nhất?
- Mô hình tính toán nào đang được giả định?
- Cận được khẳng định cho một chương trình cụ thể hay cho mọi thuật toán giải bài toán?

Một phản ví dụ cho best-case không bác bỏ worst-case. Một phản ví dụ trong mô hình RAM không tự động áp dụng cho mô hình I/O hoặc mô hình so sánh.

## 2. Viết định nghĩa thành lượng từ trước khi tìm phản ví dụ

Giả sử f(n) và g(n) không âm, và g(n) dương từ một kích thước đủ lớn trở đi.

### 2.1. Định nghĩa cận trên O

Ta có:

\[
f(n)=O(g(n))
\]

nếu tồn tại các hằng số c > 0 và n₀ sao cho:

\[
\forall n\geq n_0:\quad f(n)\leq c\,g(n)
\]

Có ba yếu tố:
- c là một hằng số, không phụ thuộc n.
- n₀ là một ngưỡng cố định.
- Bất đẳng thức phải đúng với mọi n đủ lớn.

Cận O cho phép bỏ qua các kích thước nhỏ hơn n₀. Nó cũng cho phép nhân g(n) với một hằng số bất kỳ dương.

### 2.2. Phủ định của cận trên

Phủ định trực tiếp là:

\[
\forall c>0,\ \forall n_0,\ \exists n\geq n_0:
f(n)>c\,g(n)
\]

Đây là tiêu chuẩn để bác bỏ O(g(n)). Với mọi c và mọi ngưỡng n₀ mà người khác chọn, ta vẫn tìm được một n đủ lớn làm tỷ số vượt c.

Một cách thuận tiện là chứng minh:

\[
\limsup_{n\to\infty}\frac{f(n)}{g(n)}=\infty
\]

nếu tỷ số được xác định. Đặc biệt, nếu f(n)/g(n) tiến tới vô cùng, thì f không thuộc O(g).

### 2.3. Định nghĩa cận dưới Ω

Ta có:

\[
f(n)=\Omega(g(n))
\]

nếu tồn tại c > 0 và n₀ sao cho:

\[
\forall n\geq n_0:\quad f(n)\geq c\,g(n)
\]

Cận dưới nói rằng f không thể nhỏ hơn g quá một hệ số hằng số, kể từ một ngưỡng đủ lớn.

### 2.4. Phủ định của cận dưới

Phủ định là:

\[
\forall c>0,\ \forall n_0,\ \exists n\geq n_0:
f(n)<c\,g(n)
\]

Muốn bác bỏ Ω(g(n)), ta cần tìm các kích thước tùy ý lớn mà f nhỏ hơn mọi hệ số cố định nhân với g.

Nếu:

\[
\liminf_{n\to\infty}\frac{f(n)}{g(n)}=0
\]

thì f không thuộc Ω(g), miễn tỷ số được xác định trong miền đang xét.

### 2.5. Quan hệ với Θ

Ta có:

\[
f(n)=\Theta(g(n))
\]

khi đồng thời f(n) = O(g(n)) và f(n) = Ω(g(n)).

Vì vậy, để bác bỏ Θ(g):
- Chỉ cần bác bỏ cận trên O(g), hoặc
- Chỉ cần bác bỏ cận dưới Ω(g).

Không cần chứng minh cả hai phía đều sai.

### 2.6. Mẫu suy luận nhanh

| Phát biểu cần kiểm tra | Điều cần tìm |
|---|---|
| f = O(g) | Tỷ số f/g có bị chặn trên từ một ngưỡng trở đi không? |
| f = Ω(g) | Tỷ số f/g có bị chặn dưới bởi một hằng số dương không? |
| f = Θ(g) | Cả cận trên và cận dưới có đúng không? |
| f = o(g) | f/g có tiến về 0 không? |
| f = ω(g) | f/g có tiến tới vô cùng không? |

Bảng này là công cụ định hướng. Khi tỷ số dao động hoặc có điểm bằng 0, phải quay lại định nghĩa lượng từ thay vì chỉ nhìn một giới hạn không tồn tại.

## 3. Quy trình dựng phản ví dụ

Một phản ví dụ tốt thường được xây theo các bước sau.

1. **Chép lại phát biểu chính xác.** Giữ nguyên O hay Ω, loại trường hợp và mô hình.
2. **Xác định đối tượng bị chặn.** Là T(n), số phép so sánh, bộ nhớ phụ hay chi phí của cả bài toán?
3. **Viết định nghĩa hoặc phủ định.** Làm rõ c, n₀ và lượng từ nào cần phá vỡ.
4. **Tìm cấu trúc gây sai.** Có thể là một vòng lặp bị đếm thiếu, một đầu vào khiến thuật toán dừng sớm, hoặc một thuật toán nhanh hơn cận được khẳng định.
5. **Chọn họ kích thước n tăng tùy ý.** Không dừng ở một ví dụ n nhỏ.
6. **Tính chi phí hoặc tỷ số.** Dùng tổng, truy hồi, số phép toán hoặc một cận đã biết.
7. **Lấy giới hạn hoặc chọn n đủ lớn.** Chứng minh bất đẳng thức cần bác bỏ thực sự thất bại.
8. **Nêu kết luận đúng.** Nếu có thể, thay phát biểu sai bằng cận đúng như Θ(n²) hoặc O(n log n).

Một phản ví dụ không cần dài, nhưng phải đủ thông tin để kiểm tra. Cụm từ “rõ ràng tăng nhanh hơn” không thay thế phép tính hoặc chứng minh.

## 4. Dựng phản ví dụ cho cận trên O(g(n)) sai

Muốn bác bỏ một cận trên, hãy tìm một họ kích thước mà chi phí thực tế tăng nhanh hơn mọi hằng số nhân với g(n).

### 4.1. Tổng vòng lặp tam giác không phải O(n log n)

Xét đoạn mã:

~~~text
count = 0
for i = 1 to n:
    for j = 1 to i:
        count = count + 1
~~~

Vòng lặp trong chạy i lần ở lượt i. Tổng số phép tăng biến đếm:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}{2}
=\Theta(n^2)
\]

Một kết luận sai có thể là T(n) = O(n log n). Để kiểm tra, xét tỷ số:

\[
\frac{T(n)}{n\log n}
=\frac{n(n+1)}{2n\log n}
=\frac{n+1}{2\log n}
\]

Khi n tiến tới vô cùng, tỷ số này tiến tới vô cùng. Vì vậy, không tồn tại hằng số c để T(n) ≤ c n log n với mọi n đủ lớn.

Kết luận đúng là:

\[
\boxed{T(n)=\Theta(n^2)}
\]

Phản ví dụ ở đây không phải một đầu vào đặc biệt; chính số lượt lặp của chương trình tạo ra một hàm tăng nhanh hơn cận được đề xuất.

### 4.2. Vòng lặp tuyến tính không phải O(log n)

Xét:

~~~text
i = 0
while i < n:
    process(i)
    i = i + 1
~~~

Vòng lặp chạy đúng n lần, nên T(n) = Θ(n). Nếu ai đó kết luận T(n) = O(log n), tỷ số:

\[
\frac{T(n)}{\log n}\sim\frac{n}{\log n}
\]

không bị chặn trên. Do đó cận O(log n) sai.

Lưu ý: chỉ nhìn câu lệnh while không đủ. Nếu cập nhật i = 2i thì số vòng lặp sẽ là Θ(log n). Phải phân tích chính xác cách biến điều khiển thay đổi.

### 4.3. Hàm bậc hai không thể bị chặn bởi hàm bậc nhất

Giả sử:

\[
f(n)=3n^2+5n+7
\]

Một phát biểu f(n) = O(n) là sai. Ta có:

\[
\frac{f(n)}n=3n+5+\frac7n
\]

Tỷ số tiến tới vô cùng. Vì vậy:

\[
3n^2+5n+7\notin O(n)
\]

Đây là một phản ví dụ đại số hữu ích khi không có mã nguồn.

### 4.4. Hàm mũ không phải O(n^k) với k cố định

Với mọi hằng số k > 0:

\[
f(n)=2^n
\]

không thuộc O(n^k). Trực giác là hàm mũ tăng nhanh hơn mọi đa thức. Có thể chứng minh bằng tỷ số:

\[
\frac{2^n}{n^k}\longrightarrow\infty
\]

Khi dùng kết quả này, k phải là hằng số độc lập với n. Nếu k = k(n) tăng theo n, đó là một phát biểu khác.

### 4.5. Một cận sai do bỏ qua tổng số phần tử

Giả sử thuật toán xử lý n danh sách, mỗi danh sách có thể chứa tối đa n phần tử. Nếu phân tích chỉ tính một lần duyệt n danh sách mà bỏ qua số phần tử bên trong, cận O(n) có thể sai.

Một họ đầu vào phản ví dụ là tất cả n danh sách đều có n phần tử. Khi thuật toán duyệt mọi phần tử, tổng số thao tác là:

\[
T(n)=n\cdot n=n^2
\]

Nếu kích thước đầu vào thực tế là tổng số phần tử N, cần cẩn thận: trong họ này N = n², nên chi phí là Θ(N), không phải Θ(N²). Chọn biến kích thước nào là một phần của mô hình và phải nói rõ.

### 4.6. Cận O vẫn có thể đúng dù vài giá trị vượt g(n)

Xét:

\[
f(n)=100n+1000
\]

Ta có f(n) = O(n), dù f(n) > n với nhiều n. Chọn c = 1100 và n₀ = 1 thì:

\[
100n+1000\leq1100n
\]

Do đó, để bác bỏ cận O, phải đánh bại mọi hằng số c ở các kích thước tùy ý lớn, không chỉ chọn c = 1.

### 4.7. Phản ví dụ bằng một dãy con

Đôi khi f(n)/g(n) không tiến tới vô cùng nhưng vẫn có thể bác bỏ O nếu tỷ số tăng vô hạn trên một dãy con.

Ví dụ:

\[
f(n)=
\begin{cases}
n^2,& n\text{ chẵn}\\
n,& n\text{ lẻ}
\end{cases}
\]

Xét g(n) = n. Với mọi n chẵn, f(n)/g(n) = n, và các số chẵn lớn tùy ý làm tỷ số vượt mọi c. Vì vậy f không thuộc O(n), dù trên các số lẻ tỷ số bằng 1.

Đây là lý do điều kiện dùng limsup hoặc lượng từ “có n tùy ý lớn” quan trọng hơn việc chỉ kiểm tra một giới hạn thông thường.

## 5. Dựng phản ví dụ cho cận dưới Ω(g(n)) sai

Muốn bác bỏ cận dưới, hãy tìm các kích thước lớn mà chi phí nhỏ hơn bất kỳ hằng số dương nào nhân với g(n).

### 5.1. n log n không phải Ω(n²)

Xét:

\[
f(n)=n\log n,\qquad g(n)=n^2
\]

Tỷ số:

\[
\frac{f(n)}{g(n)}=\frac{\log n}{n}
\longrightarrow0
\]

Vì tỷ số tiến về 0, không thể tồn tại c > 0 và n₀ sao cho n log n ≥ c n² với mọi n ≥ n₀.

Do đó:

\[
\boxed{n\log n\notin\Omega(n^2)}
\]

Phản ví dụ này thường dùng để bác bỏ một cận dưới quá mạnh.

### 5.2. Tìm kiếm tuyến tính không có cận dưới tuyến tính trên mọi đầu vào

Xét tìm kiếm tuyến tính trong mảng A có n phần tử:

~~~text
for i = 0 to n - 1:
    if A[i] == target:
        return i
return NOT_FOUND
~~~

Nếu target nằm ở vị trí đầu tiên, thuật toán chỉ thực hiện một phép so sánh, bất kể n lớn đến đâu. Họ đầu vào:

\[
A_n=[target,a_2,\ldots,a_n]
\]

có kích thước tăng tùy ý nhưng thời gian T(A_n) = Θ(1).

Vì vậy, phát biểu “tìm kiếm tuyến tính cần Ω(n) phép so sánh trên mọi đầu vào” là sai.

Tuy nhiên, kết luận “tìm kiếm tuyến tính không có worst-case Ω(n)” cũng sai. Nếu target không có trong mảng, thuật toán kiểm tra cả n phần tử. Worst-case vẫn là Θ(n).

### 5.3. Insertion sort không phải Ω(n²) trên mọi đầu vào

Insertion sort có thể chạy nhanh trên dữ liệu đã được sắp xếp. Với đầu vào tăng dần, mỗi phần tử chỉ cần một lần kiểm tra với phần tử đứng trước và không cần dịch chuyển dài.

Chi phí best-case là:

\[
T_{\mathrm{best}}(n)=\Theta(n)
\]

Do đó, phát biểu “insertion sort tốn Ω(n²) cho mọi đầu vào” sai.

Nhưng với đầu vào giảm dần, mỗi phần tử phải dịch chuyển qua phần lớn phần tử đã xử lý. Worst-case:

\[
T_{\mathrm{worst}}(n)=\Theta(n^2)
\]

Một phản ví dụ best-case không phủ định cận dưới worst-case.

### 5.4. Binary search bác bỏ cận dưới tuyến tính cho tìm kiếm có thứ tự

Trong mảng đã sắp xếp, binary search giảm khoảng tìm kiếm còn một nửa sau mỗi phép so sánh:

\[
T(n)=T(n/2)+\Theta(1)
\]

Giải ra:

\[
T(n)=\Theta(\log n)
\]

Vì log n / n tiến về 0, binary search không thuộc Ω(n). Vì vậy, phát biểu “mọi thuật toán tìm kiếm trong mảng có thứ tự đều cần Ω(n) phép so sánh” là sai trong mô hình truy cập ngẫu nhiên và so sánh chuẩn.

Điều này không có nghĩa mọi mô hình đều cho phép tìm kiếm O(log n). Nếu mảng không được sắp xếp, hoặc truy cập phần tử có chi phí khác, phải phân tích lại.

### 5.5. Một cận dưới sai vì nhầm best-case với average-case

Giả sử một thuật toán có:
- Best-case Θ(n).
- Average-case Θ(n log n) theo một phân bố đầu vào cụ thể.
- Worst-case Θ(n²).

Nếu phát biểu là “thuật toán luôn tốn Ω(n log n)”, best-case tuyến tính là phản ví dụ. Nhưng nếu phát biểu chỉ nói average-case theo đúng phân bố đã nêu, best-case không đủ để bác bỏ.

Cần giữ nguyên loại trường hợp trong phát biểu và trong phản ví dụ.

## 6. Phân biệt cận của thuật toán với cận của bài toán

Đây là nguồn nhầm lẫn phổ biến khi dựng hoặc đánh giá phản ví dụ.

### 6.1. Cận của một thuật toán

Cận của thuật toán mô tả chi phí của một thủ tục cụ thể. Ví dụ:
- Insertion sort có worst-case Θ(n²).
- Merge sort có worst-case Θ(n log n).
- Binary search trên mảng đã sắp xếp có worst-case Θ(log n).

Một phản ví dụ cho phát biểu về thuật toán phải xét đúng chương trình, đầu vào và loại trường hợp mà phát biểu nêu.

### 6.2. Cận dưới của bài toán

Cận dưới của bài toán là giới hạn áp dụng cho mọi thuật toán trong một mô hình tính toán nhất định. Chẳng hạn, trong mô hình sắp xếp bằng so sánh, mọi thuật toán đúng đều cần Ω(n log n) phép so sánh ở worst-case.

Một chứng minh cận dưới của bài toán thường phải xem xét mọi thuật toán trong lớp được định nghĩa. Không thể lấy một thuật toán chậm rồi kết luận cả bài toán có cận dưới tương ứng.

### 6.3. Phản ví dụ cho khẳng định “sắp xếp cần Ω(n²)”

Giả sử có người phát biểu:

“Trong mô hình so sánh, mọi thuật toán sắp xếp n phần tử đều cần ít nhất c n² phép so sánh với một hằng số c dương.”

Merge sort là phản ví dụ. Nó sắp xếp bằng O(n log n) phép so sánh trong worst-case.

Vì:

\[
\frac{n\log n}{n^2}=\frac{\log n}{n}\longrightarrow0
\]

một thuật toán có chi phí O(n log n) không thể đồng thời bắt buộc có chi phí Ω(n²) cho mọi đầu vào worst-case. Khẳng định Ω(n²) cho toàn bộ bài toán vì thế sai.

Cận dưới đúng trong mô hình so sánh là Ω(n log n), có thể chứng minh bằng cây quyết định.

### 6.4. Ý tưởng cây quyết định cho cận dưới sắp xếp

Với n phần tử phân biệt, có n! thứ tự đầu vào có thể xảy ra. Một thuật toán sắp xếp bằng so sánh phải phân biệt được tất cả n! thứ tự đó.

Mỗi phép so sánh có tối đa hai kết quả, nên cây quyết định nhị phân có chiều cao h chỉ có tối đa \(2^h\) lá. Muốn có ít nhất n! lá:

\[
2^h\geq n!
\]

Suy ra:

\[
h\geq\log_2(n!)
\]

Dùng công thức Stirling hoặc một cận tương đương:

\[
\log(n!)=\Theta(n\log n)
\]

nên worst-case cần Ω(n log n) phép so sánh.

Đây là cận dưới cho mô hình so sánh. Nếu chuyển sang mô hình word-RAM và khai thác miền khóa nguyên có giới hạn, các thuật toán radix hoặc counting sort có thể có thời gian khác. Không được bỏ qua mô hình khi phát biểu cận dưới.

### 6.5. Cận dưới không có nghĩa mọi đầu vào đều tốn như nhau

Một lower bound worst-case nói rằng ở mỗi kích thước n, có ít nhất một đầu vào khó khiến thuật toán hoặc mọi thuật toán trong mô hình phải tốn một lượng công việc nhất định.

Nó không khẳng định tất cả đầu vào kích thước n đều tốn lượng công việc đó. Ví dụ, sắp xếp một mảng đã có thứ tự có thể dễ hơn nhiều so với một hoán vị ngẫu nhiên, tùy thuật toán.

Khi phát biểu “mọi thuật toán cần Ω(g(n))”, phải nói rõ đó là:
- Worst-case trên các đầu vào kích thước n.
- Average-case theo một phân bố.
- Best-case.
- Hay chi phí trên từng đầu vào riêng.

## 7. Kiểm tra cận bằng vòng lặp, truy hồi và họ đầu vào

Phản ví dụ có thể được dựng trực tiếp từ mã, từ một hệ thức truy hồi hoặc từ một họ đầu vào.

### 7.1. Đếm chính xác số vòng lặp

Xét:

~~~text
i = 1
while i <= n:
    j = 1
    while j <= n:
        operation()
        j = j + 1
    i = 2 * i
~~~

Vòng lặp ngoài chạy Θ(log n) lần vì i nhân đôi. Vòng lặp trong chạy n lần ở mỗi lượt ngoài. Do đó:

\[
T(n)=\Theta(n\log n)
\]

Nếu ai đó khẳng định T(n) = O(n), đây là phản ví dụ: tỷ số T(n)/n có cấp log n và không bị chặn.

### 7.2. Cẩn thận với vòng lặp lồng nhau phụ thuộc biến

Xét:

~~~text
for i = 1 to n:
    j = 1
    while j <= i:
        operation()
        j = 2 * j
~~~

Với mỗi i, vòng lặp trong chạy Θ(log i) lần. Tổng chi phí:

\[
T(n)=\sum_{i=1}^{n}\Theta(\log i)
=\Theta(n\log n)
\]

Một lỗi thường gặp là nhân n với log n mà không giải thích số vòng lặp từng lượt; ở ví dụ này phép tính đúng vì tổng log i có cùng cấp n log n. Với các giới hạn khác, cần tính tổng thực sự.

### 7.3. Dựng họ đầu vào cho best-case hoặc worst-case

Đối với thuật toán phụ thuộc dữ liệu, hãy tạo một họ \(I_n\) sao cho:
- Kích thước của I_n đúng bằng n theo định nghĩa.
- Cấu trúc của I_n được mô tả rõ.
- Thuật toán thực hiện số thao tác cần thiết trên I_n.
- Kết quả đúng với mọi n trong họ hoặc mọi n đủ lớn.

Ví dụ:
- Mảng đã sắp xếp để kiểm tra best-case của insertion sort.
- Mảng giảm dần để kiểm tra worst-case của insertion sort.
- Mục tiêu ở phần tử đầu tiên để kiểm tra best-case linear search.
- Mục tiêu không tồn tại để kiểm tra worst-case linear search.

Không được nói “chọn dữ liệu thuận lợi” mà không nêu dữ liệu đó là gì và vì sao nó tạo ra số thao tác tương ứng.

### 7.4. Dựng phản ví dụ từ hệ thức truy hồi

Giả sử một thuật toán chia đôi bài toán và chỉ làm thêm hằng số công việc:

\[
T(n)=T(n/2)+c,\qquad T(1)=d
\]

Khai triển:

\[
T(n)=T(n/2^k)+kc
\]

Dừng khi n/2^k = 1, tức k = log₂n. Vì vậy T(n) = Θ(log n).

Nếu một phát biểu cho rằng thuật toán này có lower bound Ω(n), thì:

\[
\frac{T(n)}{n}=\Theta\left(\frac{\log n}{n}\right)\to0
\]

đây là phản ví dụ cho cận dưới tuyến tính.

### 7.5. Một tổng bị đánh giá quá thấp

Xét tổng:

\[
\sum_{i=1}^{n}i^2
\]

Nếu nhầm tổng này là O(n²), ta có thể kiểm tra công thức:

\[
\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}{6}
=\Theta(n^3)
\]

Tỷ số với n² là Θ(n), tiến tới vô cùng. Cận O(n²) sai; cận đúng là Θ(n³).

### 7.6. Không suy ra cận từ vài mẫu nhỏ

Một benchmark với n = 10, 20, 40 có thể trông giống tuyến tính hoặc bậc hai. Dữ liệu hữu hạn không chứng minh một quan hệ tiệm cận. Khi muốn bác bỏ một cận đã được phát biểu toán học, dùng hàm chi phí hoặc họ đầu vào có lập luận tổng quát. Khi chỉ có thực nghiệm, kết luận nên giới hạn ở miền đã đo.

## 8. Chọn phản ví dụ hiệu quả bằng tỷ số

Tỷ số f(n)/g(n) thường là công cụ ngắn gọn nhất để kiểm tra cận.

### 8.1. Bác bỏ cận trên

Nếu tìm được một họ n_k tăng vô hạn sao cho:

\[
\frac{f(n_k)}{g(n_k)}\to\infty
\]

thì f không thuộc O(g). Chỉ cần một dãy con như vậy, không bắt buộc tỷ số phải tăng trên mọi số nguyên n.

Ví dụ với f(n) = n² khi n chẵn và f(n) = n khi n lẻ, chọn n_k = 2k sẽ cho tỷ số f(n_k)/n_k = 2k → ∞.

### 8.2. Bác bỏ cận dưới

Nếu tìm được một họ n_k tăng vô hạn sao cho:

\[
\frac{f(n_k)}{g(n_k)}\to0
\]

thì f không thuộc Ω(g).

Ví dụ f(n) = n log n và g(n) = n² cho tỷ số log n/n → 0 trên toàn bộ n đủ lớn.

### 8.3. Khi tỷ số không có giới hạn

Không cần tỷ số phải hội tụ. Để bác bỏ O(g), cần tỷ số vượt mọi hằng số ở các n tùy ý lớn. Để bác bỏ Ω(g), cần tỷ số nhỏ hơn mọi hằng số dương ở các n tùy ý lớn.

Một dãy dao động có thể thỏa một trong hai điều kiện dù không có giới hạn. Vì vậy, khi giới hạn thông thường không tồn tại, hãy dùng limsup, liminf hoặc viết trực tiếp lượng từ.

### 8.4. Kiểm tra miền xác định

Tỷ số f/g chỉ hữu ích khi g(n) > 0 ở miền đủ lớn. Nếu g có giá trị 0 vô hạn lần hoặc f, g có dấu thay đổi, cần dùng định nghĩa tổng quát với trị tuyệt đối hoặc kiểm tra bất đẳng thức trực tiếp.

Trong phân tích thời gian và bộ nhớ, hàm chi phí thường không âm. Dù vậy, cần nêu giả định này thay vì chia cho một biểu thức có thể bằng 0.

## 9. Những nhầm lẫn làm phản ví dụ không hợp lệ

Một phản ví dụ có thể đúng về phép tính nhưng không bác bỏ được mệnh đề vì nó đang xét sai loại trường hợp hoặc sai mô hình.

### 9.1. Nhầm best-case với worst-case

Gọi T(I) là chi phí trên đầu vào I có kích thước n.

- Best-case: \(T_{\mathrm{best}}(n)=\min_{|I|=n}T(I)\).
- Worst-case: \(T_{\mathrm{worst}}(n)=\max_{|I|=n}T(I)\).
- Average-case: kỳ vọng của T(I) theo một phân bố đầu vào đã nêu.

Một họ đầu vào dễ chỉ bác bỏ phát biểu áp dụng cho mọi đầu vào hoặc best-case. Nó không bác bỏ worst-case nếu vẫn tồn tại họ đầu vào khó.

Ngược lại, một đầu vào khó ở mỗi n có thể chứng minh một cận dưới worst-case, nhưng không chứng minh cận dưới best-case hoặc average-case.

### 9.2. Nhầm cận của một thuật toán với cận của bài toán

Một thuật toán chậm không chứng minh bài toán buộc phải chậm. Muốn bác bỏ một cận dưới cho mọi thuật toán, chỉ cần đưa ra một thuật toán đúng có cận trên nhỏ hơn cận dưới được khẳng định, trong cùng mô hình.

Muốn chứng minh cận dưới cho bài toán, phải lập luận về mọi thuật toán trong mô hình, ví dụ bằng cây quyết định, đối thủ, thông tin cần đọc hoặc số trạng thái phải phân biệt.

### 9.3. Bỏ qua mô hình tính toán

Một thuật toán có thể có độ phức tạp khác nhau tùy:
- RAM với phép toán trên từ máy.
- Mô hình bit, trong đó số bit của số nguyên ảnh hưởng chi phí.
- Mô hình so sánh, chỉ cho phép so sánh khóa.
- Mô hình I/O, trong đó đọc/ghi block là chi phí chính.
- Mô hình song song, trong đó xét work, span và số bộ xử lý.

Ví dụ, counting sort có thể chạy O(n + k) khi khóa nguyên nằm trong miền [0,k], nhưng không phải là thuật toán so sánh tổng quát. Nó không bác bỏ cận Ω(n log n) của comparison sorting vì hai thuật toán hoạt động trong các mô hình khác nhau.

### 9.4. Nhầm kích thước đầu vào với giá trị số

Một số nguyên N được mã hóa nhị phân cần Θ(log N) bit. Thuật toán chạy O(N) theo giá trị số có thể là thời gian mũ theo độ dài bit của đầu vào.

Khi bác bỏ hoặc khẳng định một cận, hãy xác định n là giá trị số, số phần tử hay số bit. Nếu không, hai phát biểu có thể đang đo hai đại lượng khác nhau.

### 9.5. Nhầm cận dưới với cận chặt

Nếu T(n) = O(n²), điều đó không nói T(n) phải là Ω(n²). Ví dụ T(n) = n log n cũng thuộc O(n²).

Nếu T(n) = Ω(n), điều đó không nói T(n) phải là O(n). Ví dụ T(n) = n² cũng thuộc Ω(n).

Muốn kết luận Θ(n²), cần cả hai phía. Một cận đơn phía không tự động là cận chặt.

### 9.6. Bỏ qua hằng số và ngưỡng n₀

Một hàm có thể vượt g(n) trên hàng nghìn kích thước nhỏ nhưng vẫn thuộc O(g(n)) do một hằng số c đủ lớn. Ngược lại, một hàm có thể nhỏ hơn g(n) ở nhiều giá trị đầu nhưng vẫn không thuộc Ω(g(n)) nếu tỷ số tiếp tục tiến về 0.

Cận tiệm cận chỉ yêu cầu bất đẳng thức đúng từ một n₀ cố định trở đi. Không được chọn n₀ thay đổi theo n.

### 9.7. Dùng trung bình thực nghiệm để chứng minh cận worst-case

Một bộ benchmark ngẫu nhiên có thể không chứa đầu vào xấu. Thời gian trung bình đo được không chứng minh worst-case O(g(n)) hoặc Ω(g(n)).

Để phân tích worst-case, cần chứng minh trên mọi đầu vào kích thước n hoặc tìm đầu vào cực trị. Thực nghiệm chỉ hỗ trợ khám phá và kiểm tra các giả thuyết trong phạm vi đã đo.

### 9.8. Bỏ qua tính đúng đắn của thuật toán phản ví dụ

Một chương trình chạy nhanh nhưng không giải đúng bài toán không thể bác bỏ cận dưới của bài toán. Thuật toán phản ví dụ phải:
- Trả kết quả đúng cho mọi đầu vào trong phạm vi bài toán.
- Thỏa ràng buộc đã nêu.
- Hoạt động trong đúng mô hình tính toán.
- Có cận trên được chứng minh, không chỉ đo một vài lần.

## 10. Mẫu chứng minh ngắn để bác bỏ O và Ω

Có thể dùng các mẫu dưới đây khi viết lời giải hoặc phản biện một phân tích.

### 10.1. Mẫu bác bỏ O(g)

Giả sử cần kiểm tra phát biểu \(f(n)=O(g(n))\).

1. Giả sử ngược lại rằng tồn tại c > 0 và n₀ sao cho f(n) ≤ c g(n) với mọi n ≥ n₀.
2. Chọn một họ n_k ≥ n₀ tăng vô hạn.
3. Chứng minh f(n_k)/g(n_k) → ∞.
4. Khi k đủ lớn, f(n_k)/g(n_k) > c, mâu thuẫn với giả thiết.
5. Kết luận f(n) không thuộc O(g(n)).

Ví dụ:

\[
f(n)=n^2,\qquad g(n)=n\log n
\]

Ta có:

\[
\frac{f(n)}{g(n)}=\frac{n}{\log n}\to\infty
\]

nên n² không thuộc O(n log n).

### 10.2. Mẫu bác bỏ Ω(g)

Giả sử cần kiểm tra phát biểu \(f(n)=\Omega(g(n))\).

1. Giả sử ngược lại rằng tồn tại c > 0 và n₀ sao cho f(n) ≥ c g(n) với mọi n ≥ n₀.
2. Chọn một họ n_k ≥ n₀ tăng vô hạn.
3. Chứng minh f(n_k)/g(n_k) → 0.
4. Khi k đủ lớn, f(n_k)/g(n_k) < c, mâu thuẫn.
5. Kết luận f(n) không thuộc Ω(g(n)).

Ví dụ:

\[
f(n)=n\log n,\qquad g(n)=n^2
\]

Ta có:

\[
\frac{f(n)}{g(n)}=\frac{\log n}{n}\to0
\]

nên n log n không thuộc Ω(n²).

### 10.3. Mẫu phản ví dụ bằng họ đầu vào

Khi chi phí phụ thuộc dữ liệu, viết theo dạng:

- Xét họ đầu vào \(I_n=...\), với \(|I_n|=n\).
- Trên I_n, thuật toán thực hiện chính xác ... thao tác.
- Do đó \(T(I_n)=...\).
- Họ I_n tồn tại với mọi n đủ lớn.
- Kết quả này mâu thuẫn với phát biểu đã lượng từ hóa.

Ví dụ tìm kiếm tuyến tính:
- \(I_n\) là mảng có target ở vị trí đầu tiên.
- Thuật toán dừng sau một phép so sánh.
- \(T(I_n)=\Theta(1)\) với mọi n.
- Vì vậy không thể nói chi phí trên mọi đầu vào là Ω(n).

### 10.4. Mẫu bác bỏ cận dưới cho bài toán

Khi một phát biểu nói mọi thuật toán trong mô hình M cần Ω(g(n)):
- Nêu thuật toán A giải đúng bài toán.
- Chứng minh A hoạt động trong mô hình M.
- Chứng minh worst-case của A là O(h(n)).
- Chứng minh h(n) = o(g(n)).
- Suy ra cận dưới Ω(g(n)) không thể đúng.

Phải bảo đảm mô hình M không bị thay đổi giữa phát biểu và thuật toán phản ví dụ.

## 11. Bảng các phát biểu sai thường gặp và cách sửa

| Phát biểu sai | Phản ví dụ hoặc lập luận | Cách sửa |
|---|---|---|
| Tổng 1 + 2 + ... + n là O(n log n) | Tổng bằng n(n+1)/2 = Θ(n²) | Dùng Θ(n²) |
| Vòng lặp tăng i thêm 1 chạy O(log n) | Có n lượt lặp | Dùng Θ(n) |
| n log n là Ω(n²) | log n/n → 0 | Cận đúng là n log n = o(n²) |
| Mọi lần chạy linear search đều Ω(n) | Target ở vị trí đầu cho Θ(1) | Chỉ worst-case là Θ(n) |
| Insertion sort luôn Ω(n²) | Mảng đã sắp xếp cho Θ(n) | Worst-case Θ(n²), best-case Θ(n) |
| Mọi thuật toán sắp xếp cần Ω(n²) phép so sánh | Merge sort có O(n log n) | Cận dưới so sánh là Ω(n log n) |
| Một benchmark trung bình nhỏ chứng minh worst-case nhỏ | Mẫu không bao phủ mọi đầu vào | Cần chứng minh hoặc tìm trường hợp xấu |
| O(n²) đồng nghĩa Θ(n²) | Có hàm O(n²) nhưng nhỏ hơn, như n log n | Chứng minh thêm Ω(n²) |

Bảng là điểm khởi đầu để luyện tập. Khi gặp một phát biểu mới, đừng chỉ ghi nhớ ví dụ; hãy dựng lại phủ định từ định nghĩa và kiểm tra giả định của bài toán.

## 12. Bài thực hành có hướng dẫn

Phần này ghép các bước từ phát biểu sai đến phản ví dụ và kết luận đã sửa.

### 12.1. Bài thực hành A: bác bỏ cận trên tuyến tính

**Phát biểu cần kiểm tra:** thuật toán có hai vòng lặp, vòng ngoài chạy n lần và vòng trong chạy i lần ở lượt thứ i, nhưng thời gian được kết luận là O(n).

**Bước 1 — Đếm công việc.**

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}2
\]

**Bước 2 — So với cận được nêu.**

\[
\frac{T(n)}n=\frac{n+1}{2}\to\infty
\]

**Bước 3 — Kết luận.**

Không tồn tại hằng số c và ngưỡng n₀ để T(n) ≤ cn với mọi n ≥ n₀. Cận O(n) sai; cận chặt là Θ(n²).

### 12.2. Bài thực hành B: bác bỏ cận dưới cho mọi đầu vào

**Phát biểu cần kiểm tra:** tìm kiếm tuyến tính luôn cần Ω(n) phép so sánh.

**Bước 1 — Xác định lượng từ.**

Từ “luôn” có nghĩa là mọi đầu vào kích thước n.

**Bước 2 — Dựng họ đầu vào.**

Với mỗi n, tạo mảng A_n có target ở vị trí đầu tiên.

**Bước 3 — Đếm thao tác.**

Thuật toán so sánh A[0] với target rồi trả về. Số phép so sánh là 1, không phụ thuộc n.

**Bước 4 — So với n.**

\[
\frac{T(A_n)}n=\frac1n\to0
\]

**Bước 5 — Kết luận.**

Phát biểu Ω(n) cho mọi đầu vào sai. Cận Ω(n) vẫn đúng cho worst-case nếu target không xuất hiện hoặc nằm ở cuối mảng.

### 12.3. Bài thực hành C: bác bỏ cận dưới của bài toán

**Phát biểu cần kiểm tra:** mọi thuật toán sắp xếp trong mô hình so sánh đều cần Ω(n²) phép so sánh.

**Bước 1 — Xác định phạm vi.**

Phát biểu áp dụng cho mọi thuật toán đúng trong mô hình so sánh.

**Bước 2 — Đưa thuật toán phản ví dụ.**

Merge sort là thuật toán sắp xếp đúng trong mô hình so sánh và có worst-case O(n log n).

**Bước 3 — So sánh hai cấp tăng trưởng.**

\[
\frac{n\log n}{n^2}=\frac{\log n}{n}\to0
\]

**Bước 4 — Kết luận.**

Một thuật toán đúng có chi phí nhỏ hơn cấp n² đã bác bỏ cận dưới Ω(n²) cho toàn bộ bài toán. Cận dưới chuẩn trong mô hình này là Ω(n log n).

### 12.4. Bài thực hành D: cận bộ nhớ bị đánh giá sai

Xét DFS đệ quy trên đồ thị có V đỉnh và E cạnh. Một phát biểu có thể cho rằng bộ nhớ phụ luôn O(1) vì mỗi lần chỉ xử lý một đỉnh.

Họ phản ví dụ là một đường đi gồm V đỉnh. DFS có thể tạo độ sâu đệ quy V trước khi quay lui. Ngăn xếp lời gọi cần Θ(V) khung trong trường hợp này.

Do đó, cận O(1) cho bộ nhớ phụ worst-case sai. Nếu dùng DFS lặp với stack tường minh, stack cũng có thể chứa Θ(V) đỉnh. Bộ nhớ tổng còn phụ thuộc cách lưu danh sách kề; cần tách bộ nhớ biểu diễn đồ thị khỏi bộ nhớ phụ của thuật toán.

### 12.5. Bài thực hành E: một cận đúng nhưng không chặt

Giả sử thuật toán có T(n) = 5n + 20. Các phát biểu sau đều đúng:
- T(n) = O(n).
- T(n) = O(n²).
- T(n) = Ω(n).
- T(n) = Θ(n).

Nhưng T(n) không thuộc Ω(n²), vì T(n)/n² tiến về 0.

Điều này nhắc rằng một cận trên lỏng vẫn đúng. Không thể bác bỏ O(n²) chỉ vì cận chặt hơn là Θ(n).

## 13. Checklist trước khi nộp một phản ví dụ

Dùng danh sách kiểm tra sau khi phản biện một kết luận cận trên hoặc cận dưới.

- [ ] Đã chép đúng phát biểu và không thay đổi O, Ω hoặc Θ.
- [ ] Đã xác định rõ n đo đại lượng nào.
- [ ] Đã xác định cận nói về thời gian, bộ nhớ hay số thao tác cụ thể.
- [ ] Đã phân biệt best-case, average-case và worst-case.
- [ ] Đã xác định cận cho một thuật toán hay cho cả bài toán.
- [ ] Đã nêu mô hình tính toán và giả định cần thiết.
- [ ] Đã viết phủ định của định nghĩa bằng lượng từ.
- [ ] Đã dựng một họ kích thước hoặc đầu vào tăng tùy ý lớn.
- [ ] Đã tính số thao tác hoặc tỷ số f(n)/g(n).
- [ ] Đã chứng minh bất đẳng thức thất bại ở các kích thước đủ lớn.
- [ ] Đã kiểm tra không nhầm cận lỏng với cận chặt.
- [ ] Đã thay phát biểu sai bằng kết luận đúng nếu có thể.
- [ ] Đã giải thích vì sao phản ví dụ thỏa điều kiện bài toán.

Một phản ví dụ tốt không cần dùng nhiều kỹ thuật. Nó cần nhắm đúng lượng từ, đúng loại trường hợp và đúng mô hình.

## 14. Bài tập tự kiểm tra

**Bài 1.** Viết phủ định lượng từ của phát biểu f(n) = O(g(n)).

**Bài 2.** Viết phủ định lượng từ của phát biểu f(n) = Ω(g(n)).

**Bài 3.** Dựng phản ví dụ bác bỏ \(n^2=O(n\log n)\).

**Bài 4.** Dựng phản ví dụ bác bỏ \(n\log n=\Omega(n^2)\).

**Bài 5.** Một vòng lặp ngoài chạy n lần; ở lượt i, vòng trong chạy i lần. Tính tổng số lượt và bác bỏ kết luận O(n log n).

**Bài 6.** Vì sao một mảng có target ở phần tử đầu tiên bác bỏ phát biểu “linear search luôn cần Ω(n)” nhưng không bác bỏ worst-case Ω(n)?

**Bài 7.** Vì sao mảng đã sắp xếp là phản ví dụ cho phát biểu “insertion sort cần Ω(n²) trên mọi đầu vào”?

**Bài 8.** Nêu thuật toán phản ví dụ cho phát biểu “mọi thuật toán sắp xếp so sánh cần Ω(n²)” và giải thích mô hình.

**Bài 9.** Một thuật toán có T(n) = n + 1000. Tại sao việc T(n) > n ở nhiều giá trị nhỏ không chứng minh T(n) không thuộc O(n)?

**Bài 10.** Một dãy hàm có f(n) = n² khi n chẵn và f(n) = n khi n lẻ. Hãy chứng minh f không thuộc O(n).

**Bài 11.** DFS đệ quy trên một đường đi V đỉnh có thể dùng bao nhiêu bộ nhớ ngăn xếp? Phát biểu O(1) cho stack worst-case có đúng không?

**Bài 12.** Một thuật toán có best-case Θ(n), average-case Θ(n log n), worst-case Θ(n²). Một họ đầu vào best-case có bác bỏ được phát biểu worst-case Ω(n²) không? Giải thích.

**Bài 13.** Phân biệt cận dưới của một thuật toán với cận dưới của bài toán.

**Bài 14.** Vì sao thuật toán counting sort không tự động bác bỏ cận Ω(n log n) của comparison sorting?

**Bài 15.** Nêu các bước cần có để một phản ví dụ tiệm cận đủ chặt chẽ.

### Gợi ý đáp án

1. Với mọi c > 0 và mọi n₀, tồn tại n ≥ n₀ sao cho f(n) > c g(n).
2. Với mọi c > 0 và mọi n₀, tồn tại n ≥ n₀ sao cho f(n) < c g(n).
3. \(n^2/(n\log n)=n/\log n\to\infty\), nên n² không thuộc O(n log n).
4. \(n\log n/n^2=\log n/n\to0\), nên n log n không thuộc Ω(n²).
5. Tổng là n(n+1)/2 = Θ(n²); tỷ số với n log n có cấp n/log n và tiến tới vô cùng.
6. Họ đầu vào đó cho chi phí Θ(1) nên bác bỏ cận áp dụng cho mọi đầu vào. Worst-case vẫn có đầu vào buộc kiểm tra Θ(n) phần tử.
7. Trên mảng tăng dần, insertion sort chỉ kiểm tra vị trí thích hợp và không dịch chuyển dài; best-case Θ(n).
8. Merge sort có worst-case O(n log n) phép so sánh; nó hoạt động trong mô hình so sánh nên bác bỏ Ω(n²) cho toàn bộ bài toán.
9. Chọn hằng số c đủ lớn, chẳng hạn c = 1001 với n ≥ 1: n + 1000 ≤ 1001n.
10. Xét n chẵn tăng vô hạn; f(n)/n = n tiến tới vô cùng, nên không có cận trên tuyến tính.
11. Độ sâu có thể là Θ(V), nên stack worst-case không thuộc O(1).
12. Không. Một đầu vào best-case không bác bỏ worst-case; cần xem đầu vào khó nhất ở mỗi kích thước.
13. Cận của thuật toán mô tả một thủ tục; cận của bài toán phải áp dụng cho mọi thuật toán đúng trong mô hình đã nêu.
14. Counting sort khai thác miền khóa nguyên và mô hình truy cập trực tiếp vào bucket; nó không phải thuật toán chỉ dùng so sánh khóa trong mô hình comparison sorting.
15. Nêu mệnh đề, mô hình, lượng từ, họ n hoặc I_n, tính chi phí/tỷ số, chứng minh điều kiện thất bại ở kích thước tùy ý lớn và kết luận đúng.

## Kết luận

Muốn bác bỏ một cận tiệm cận, trước hết phải đọc đúng lượng từ. O(g(n)) bị bác bỏ khi có các kích thước tùy ý lớn mà f(n)/g(n) vượt mọi hằng số; Ω(g(n)) bị bác bỏ khi có các kích thước tùy ý lớn mà tỷ số nhỏ hơn mọi hằng số dương. Một vài giá trị nhỏ không đủ vì định nghĩa cho phép hằng số và ngưỡng n₀.

Phản ví dụ phải giữ đúng loại trường hợp, kích thước đầu vào, mô hình tính toán và phạm vi phát biểu. Họ đầu vào có thể cho thấy thuật toán dừng sớm; tổng vòng lặp hoặc hệ thức truy hồi có thể cho thấy cận trên bị đánh giá thấp; một thuật toán nhanh hơn có thể bác bỏ cận dưới được khẳng định cho cả bài toán. Sau khi bác bỏ, hãy nêu cận đúng và giả định của nó để biến phản biện thành một phân tích có thể kiểm chứng.
