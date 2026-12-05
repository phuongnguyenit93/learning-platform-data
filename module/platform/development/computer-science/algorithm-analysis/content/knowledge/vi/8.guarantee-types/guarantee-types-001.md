# Hàm chi phí trên từng đầu vào và trên một kích thước cố định

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao hai đầu vào có cùng kích thước vẫn có thể khiến một thuật toán thực hiện số phép toán khác nhau.
- Xây dựng hàm chi phí cho một đầu vào cụ thể và xác định tập các đầu vào có cùng kích thước.
- Phân biệt chi phí tốt nhất, xấu nhất và trung bình trên một kích thước cố định.
- Nêu rõ giả định về phân phối đầu vào khi phát biểu độ phức tạp trung bình.
- Đọc và viết các bảo đảm tiệm cận mà không nhầm lẫn giữa bảo đảm cho từng đầu vào, bảo đảm xấu nhất và kỳ vọng.

## 1. Vì sao chỉ viết `T(n)` đôi khi chưa đủ?

Khi phân tích thuật toán, ta thường mô tả thời gian chạy bằng một hàm theo kích thước đầu vào, chẳng hạn `T(n) = O(n log n)`. Cách viết này rất hữu ích, nhưng nó có thể che khuất một sự thật: **kích thước không mô tả hết cấu trúc của đầu vào**.

Hãy xét tìm kiếm tuyến tính trong một mảng có `n` phần tử. Nếu phần tử cần tìm nằm ở vị trí đầu tiên, thuật toán chỉ cần một phép so sánh. Nếu nó nằm ở cuối mảng hoặc không xuất hiện, thuật toán có thể phải kiểm tra cả `n` phần tử. Ba trường hợp này có cùng kích thước `n`, nhưng chi phí thực tế khác nhau.

Vì vậy, cần phân biệt hai góc nhìn:

1. **Chi phí trên từng đầu vào:** đầu vào cụ thể là gì và thuật toán tốn bao nhiêu tài nguyên khi xử lý chính đầu vào đó?
2. **Chi phí trên một kích thước cố định:** trong tất cả đầu vào có kích thước `n`, ta muốn mô tả trường hợp tốt nhất, xấu nhất, trung bình hay một mức bảo đảm xác suất nào?

Hai góc nhìn bổ sung cho nhau. Hàm chi phí trên từng đầu vào giữ lại thông tin về cấu trúc dữ liệu; các hàm theo kích thước giúp ta so sánh thuật toán và phát biểu bảo đảm tổng quát.

## 2. Mô hình đầu vào và hàm chi phí

Gọi `A` là thuật toán đang được phân tích và `x` là một đầu vào hợp lệ. Ta cần xác định ba thành phần trước khi đếm chi phí:

- **Miền đầu vào** `I`: tập hợp tất cả đầu vào mà thuật toán được thiết kế để xử lý.
- **Hàm kích thước** `s(x)`: cách đo quy mô của đầu vào `x`.
- **Mô hình chi phí:** những thao tác nào được tính và mỗi thao tác có trọng số ra sao.

Với thuật toán xác định, ký hiệu

\[
T_A(x) = \text{số đơn vị thời gian hoặc phép toán mà A thực hiện trên x}.
\]

`T_A` là một hàm trên **đầu vào**, không phải chỉ trên số nguyên `n`. Nếu dùng số phép so sánh làm đơn vị đo, `T_A(x)` trả về số phép so sánh. Nếu dùng mô hình RAM, ta có thể đếm các phép toán cơ bản như đọc, ghi, cộng, so sánh và truy cập mảng. Một phân tích cần nói rõ mô hình đang dùng, vì số phép toán trừu tượng và thời gian chạy trên máy thật không phải lúc nào cũng tỷ lệ chính xác với nhau.

Kích thước đầu vào cũng cần được định nghĩa cẩn thận. Tùy bài toán, kích thước có thể là:

- Số phần tử trong một mảng.
- Số đỉnh `V` và số cạnh `E` của đồ thị.
- Số bit dùng để biểu diễn một số nguyên.
- Số ký tự hoặc số byte của một chuỗi hay tệp.
- Một bộ tham số như `(n, m)` thay vì một số duy nhất.

Không nên mặc định kích thước là giá trị số học của dữ liệu. Ví dụ, số nguyên `N` được mã hóa nhị phân cần khoảng `log₂(N) + 1` bit. Một thuật toán có thời gian đa thức theo giá trị `N` có thể vẫn có thời gian mũ theo độ dài biểu diễn của `N`.

### Tập đầu vào có cùng kích thước

Với mỗi số nguyên `n`, định nghĩa

\[
I_n = \{x \in I \mid s(x)=n\}.
\]

`I_n` là tập tất cả đầu vào hợp lệ có kích thước đúng bằng `n`. Ta có thể xem `T_A(x)` trên toàn miền đầu vào, hoặc chỉ xét phần miền `I_n` để so sánh các trường hợp có cùng quy mô.

Nếu kích thước có nhiều tham số, ta dùng tập tương ứng, chẳng hạn

\[
I_{n,m}=\{x\in I\mid V(x)=n,\ E(x)=m\}.
\]

Việc cố ép nhiều tham số thành một con số có thể làm mất thông tin quan trọng. Phân tích đồ thị thường cần giữ riêng số đỉnh và số cạnh.

## 3. Chi phí trên một đầu vào cụ thể

Hàm `T_A(x)` mô tả chi phí của thuật toán khi xử lý chính xác đầu vào `x`. Hai đầu vào có cùng kích thước có thể cho kết quả khác nhau vì thuật toán đi qua các nhánh khác nhau, dừng ở thời điểm khác nhau hoặc phải xử lý cấu trúc dữ liệu khác nhau.

### Ví dụ: tìm kiếm tuyến tính

Giả sử mảng `a[1..n]` được duyệt từ trái sang phải để tìm giá trị `k`. Ta đếm số phép so sánh giữa phần tử mảng và `k`.

Nếu vị trí xuất hiện đầu tiên của `k` là `j`, thuật toán thực hiện `j` phép so sánh. Nếu `k` không xuất hiện, thuật toán thực hiện `n` phép so sánh. Do đó, với `n > 0`, có thể mô tả chi phí như sau:

\[
T_{\text{linear}}(x)=
\begin{cases}
j, & \text{nếu vị trí xuất hiện đầu tiên của k là j},\\
n, & \text{nếu k không có trong mảng}.
\end{cases}
\]

Với một mảng có 10 phần tử:

- Nếu `k` nằm ở vị trí 1, chi phí là 1 phép so sánh.
- Nếu `k` nằm ở vị trí 7, chi phí là 7 phép so sánh.
- Nếu `k` không có trong mảng, chi phí là 10 phép so sánh.

Kích thước của cả ba đầu vào đều bằng 10. Hàm theo từng đầu vào cho thấy rõ vị trí phần tử cần tìm ảnh hưởng đến chi phí như thế nào.

Trường hợp mảng rỗng có `n = 0`: thuật toán không thực hiện phép so sánh nào và trả về kết quả không tìm thấy. Đây là lý do nên định nghĩa miền và các trường hợp biên thay vì chỉ dựa vào một công thức áp dụng ngầm cho `n > 0`.

### Một ví dụ khác: sắp xếp chèn

Với sắp xếp chèn (insertion sort), chi phí phụ thuộc vào mức độ lộn xộn của dãy, không chỉ vào số phần tử. Một cách đo cấu trúc đầu vào là **số nghịch thế**:

\[
\operatorname{Inv}(x)=\left|\{(i,j)\mid i<j,\ x_i>x_j\}\right|.
\]

Mỗi nghịch thế là một cặp phần tử đang đứng sai thứ tự tương đối. Với cách cài đặt sắp xếp chèn chuẩn, số lần dịch phần tử tỷ lệ với số nghịch thế; khi tính cả phần kiểm tra và điều khiển vòng lặp, chi phí có dạng

\[
T_{\text{insertion}}(x)=\Theta(n+\operatorname{Inv}(x)).
\]

Một dãy đã tăng dần có `Inv(x) = 0`, nên chi phí là `Θ(n)`. Một dãy giảm dần có `n(n-1)/2` nghịch thế, nên chi phí là `Θ(n²)`. Hai dãy có cùng `n` nhưng chi phí khác nhau đáng kể.

Thông tin `Inv(x)` hữu ích khi ta biết đầu vào gần được sắp xếp. Khi đó, chỉ nói `O(n²)` theo trường hợp xấu nhất có thể đánh giá quá bi quan chi phí của các đầu vào cụ thể.

## 4. Tổng hợp chi phí trên một kích thước cố định

Khi cần một hàm chỉ phụ thuộc vào `n`, ta phải quyết định cách tổng hợp các giá trị `T_A(x)` với `x ∈ I_n`. Ba cách phổ biến là tốt nhất, xấu nhất và trung bình.

### Chi phí tốt nhất

Chi phí tốt nhất (best-case cost) là chi phí nhỏ nhất trong các đầu vào có kích thước `n`:

\[
T_{\mathrm{best}}(n)=\min_{x\in I_n}T_A(x).
\]

Nó trả lời câu hỏi: với kích thước `n`, thuật toán có thể xử lý nhanh nhất trong trường hợp nào?

Đối với tìm kiếm tuyến tính, nếu `n ≥ 1` và phần tử cần tìm nằm ở vị trí đầu tiên thì `T_best(n)=1`, do đó `T_best(n)=Θ(1)`. Kết quả này không có nghĩa mọi đầu vào kích thước `n` đều được xử lý trong thời gian hằng số. Nó chỉ mô tả đầu vào thuận lợi nhất.

### Chi phí xấu nhất

Chi phí xấu nhất (worst-case cost) là chi phí lớn nhất trong các đầu vào có kích thước `n`:

\[
T_{\mathrm{worst}}(n)=\max_{x\in I_n}T_A(x).
\]

Nó trả lời câu hỏi: thuật toán có thể phải tốn tối đa bao nhiêu chi phí cho một đầu vào bất kỳ có kích thước `n`?

Với tìm kiếm tuyến tính, nếu mảng không rỗng thì `T_worst(n)=n`, vì phần tử có thể nằm cuối mảng hoặc không tồn tại. Vì vậy, bảo đảm xấu nhất là `Θ(n)` phép so sánh.

Phân tích xấu nhất thường phù hợp khi ta cần giới hạn chi phí cho mọi đầu vào hợp lệ, chẳng hạn khi thiết kế hệ thống có giới hạn thời gian, bộ nhớ hoặc tài nguyên. Một phát biểu `T_worst(n) = O(g(n))` hàm ý rằng mọi đầu vào kích thước `n` đều có chi phí không vượt quá một hằng số nhân với `g(n)` khi `n` đủ lớn.

### Chi phí trung bình

Chi phí trung bình (average-case cost) là kỳ vọng của chi phí theo một phân phối xác suất đã chọn trên `I_n`:

\[
T_{\mathrm{avg}}(n)=\mathbb{E}_{x\sim D_n}[T_A(x)].
\]

Ở đây `D_n` là phân phối đầu vào kích thước `n`. Nếu tập đầu vào hữu hạn, ta có thể viết

\[
T_{\mathrm{avg}}(n)=\sum_{x\in I_n}P_{D_n}(x)\,T_A(x).
\]

Nếu mọi đầu vào có xác suất như nhau, phân phối là đều và kỳ vọng trở thành trung bình cộng. Nhưng **không được tự động giả định đầu vào phân phối đều**. Trong một ứng dụng thực tế, một số trường hợp có thể xuất hiện thường xuyên hơn hẳn những trường hợp khác.

Trở lại tìm kiếm tuyến tính, giả sử ta biết chắc `k` xuất hiện và vị trí của nó phân phối đều trên `n` vị trí. Khi đó:

\[
T_{\mathrm{avg}}(n)=\frac{1}{n}\sum_{j=1}^{n}j
                 =\frac{n+1}{2}
                 =\Theta(n).
\]

Nếu đầu vào có thể không chứa `k`, ta phải đưa xác suất trường hợp không tìm thấy vào mô hình. Gọi `q` là xác suất `k` xuất hiện; giả sử khi xuất hiện, vị trí phân phối đều. Khi đó:

\[
T_{\mathrm{avg}}(n)
=q\frac{n+1}{2}+(1-q)n.
\]

Thay đổi `q` hoặc phân phối vị trí có thể làm thay đổi kỳ vọng. Vì vậy, câu “tìm kiếm tuyến tính trung bình cần khoảng `n/2` phép so sánh” chỉ chính xác khi nêu kèm giả định về việc phần tử có xuất hiện và cách phân bố vị trí.

### Quan hệ giữa ba đại lượng

Với chi phí không âm và phân phối xác suất nằm trên `I_n`, ta có:

\[
T_{\mathrm{best}}(n)\leq T_{\mathrm{avg}}(n)\leq T_{\mathrm{worst}}(n).
\]

Kỳ vọng không thể nhỏ hơn giá trị nhỏ nhất hoặc lớn hơn giá trị lớn nhất trong tập mà nó lấy trung bình. Tuy nhiên, khoảng cách giữa ba đại lượng có thể rất lớn. Chi phí trung bình cũng có thể gần chi phí tốt nhất hoặc gần chi phí xấu nhất, tùy phân phối đầu vào.

| Đại lượng | Cách xác định | Câu hỏi được trả lời |
|---|---|---|
| Tốt nhất | `min` trên `I_n` | Đầu vào thuận lợi nhất tốn bao nhiêu? |
| Xấu nhất | `max` trên `I_n` | Đầu vào bất kỳ có thể tốn tối đa bao nhiêu? |
| Trung bình | Kỳ vọng theo `D_n` | Với mô hình đầu vào đã chọn, chi phí kỳ vọng là bao nhiêu? |

## 5. Ví dụ so sánh trên cùng kích thước: sắp xếp chèn

Xét ba dãy có cùng `n` phần tử:

```text
Dãy đã tăng:  1, 2, 3, 4, 5, ...
Dãy gần tăng: 1, 3, 2, 4, 5, ...
Dãy giảm:     n, n-1, n-2, ..., 1
```

Dãy đã tăng không có nghịch thế. Dãy gần tăng chỉ có một nghịch thế nếu chỉ có cặp `3, 2` bị đảo. Dãy giảm có số nghịch thế tối đa. Với mô hình chi phí của sắp xếp chèn:

| Cấu trúc đầu vào | Số nghịch thế | Chi phí |
|---|---:|---:|
| Đã tăng | `0` | `Θ(n)` |
| Chỉ đảo một cặp kề nhau | `1` | `Θ(n)` |
| Giảm hoàn toàn | `n(n-1)/2` | `Θ(n²)` |

Nếu mỗi hoán vị của `n` phần tử phân biệt có xác suất như nhau, mỗi cặp vị trí có xác suất `1/2` tạo thành nghịch thế. Do đó số nghịch thế kỳ vọng là

\[
\mathbb{E}[\operatorname{Inv}(x)]
=\binom{n}{2}\frac{1}{2}
=\frac{n(n-1)}{4}.
\]

Suy ra chi phí trung bình của sắp xếp chèn trên hoán vị ngẫu nhiên là `Θ(n²)`. Kết quả này dựa trên giả định hoán vị phân phối đều. Nếu dữ liệu đến từ một hệ thống mà các dãy gần tăng dần chiếm đa số, chi phí quan sát được có thể thấp hơn đáng kể.

Ví dụ này cho thấy hai câu hỏi khác nhau cần hai mô tả khác nhau:

- “Dãy cụ thể này tốn bao nhiêu?” cần hàm `T_A(x)` hoặc một đặc trưng như `Inv(x)`.
- “Thuật toán được bảo đảm thế nào với mọi dãy dài `n`?” cần `T_worst(n)`.
- “Thuật toán thường tốn bao nhiêu dưới một mô hình dữ liệu?” cần `T_avg(n)` và phân phối `D_n`.

## 6. Khi kích thước cần nhiều tham số

Một số bài toán không thể được mô tả đầy đủ bằng một kích thước duy nhất. Với đồ thị `G`, gọi `V` là số đỉnh và `E` là số cạnh. Duyệt theo chiều rộng (BFS) với danh sách kề có chi phí `Θ(V + E)` trong mô hình biểu diễn thông thường.

Hai đồ thị có cùng số đỉnh `V` có thể có số cạnh rất khác nhau. Nếu chỉ viết `T(V)`, ta đã bỏ qua một yếu tố trực tiếp ảnh hưởng đến số lần duyệt cạnh. Cách viết `T(V,E)` diễn đạt chính xác hơn.

Khi cần tổng hợp theo kích thước cố định, phải nói rõ tham số nào được giữ cố định. Ví dụ:

- Giữ `V` cố định nhưng cho `E` thay đổi: chi phí thay đổi theo mật độ cạnh.
- Giữ cả `(V,E)` cố định: so sánh các cấu trúc đồ thị khác nhau có cùng số đỉnh và cạnh.
- Đặt `N = V + E`: có thể viết một cận theo `N`, nhưng cần bảo đảm phép quy đổi này phù hợp với mục đích phân tích.

Nguyên tắc tương tự áp dụng cho thuật toán xử lý chuỗi có cả độ dài chuỗi và kích thước bảng chữ cái, hoặc thuật toán xử lý ma trận có số hàng và số cột khác nhau.

## 7. Chi phí thời gian, bộ nhớ và các tài nguyên khác

Hàm chi phí không nhất thiết chỉ đo thời gian. Ta có thể định nghĩa các hàm riêng cho từng tài nguyên:

- `T_A(x)`: thời gian hoặc số phép toán.
- `S_A(x)`: bộ nhớ phụ cực đại được sử dụng khi xử lý `x`.
- `IO_A(x)`: số lần đọc/ghi hoặc số khối dữ liệu được truyền.
- `C_A(x)`: chi phí tổng hợp theo mô hình cụ thể, chẳng hạn có trọng số cho CPU, bộ nhớ và I/O.

Với bộ nhớ, cần phân biệt bộ nhớ đầu vào với bộ nhớ phụ do thuật toán sử dụng, đồng thời nói rõ đang đo lượng cấp phát tổng cộng hay mức sử dụng cực đại tại một thời điểm. Với I/O, số lần truy cập đĩa có thể quan trọng hơn số phép toán CPU khi dữ liệu lớn hơn bộ nhớ chính.

Ta có thể xây dựng các đại lượng tốt nhất, xấu nhất và trung bình tương ứng cho `S_A(x)` hoặc `IO_A(x)`. Ví dụ, một thuật toán đệ quy có thể dùng độ sâu ngăn xếp khác nhau trên các đầu vào cùng kích thước. Vì vậy, một bảo đảm thời gian tốt không tự động là bảo đảm bộ nhớ tốt.

## 8. Những bảo đảm dễ bị nhầm lẫn

Khi đọc một phát biểu độ phức tạp, hãy kiểm tra lượng từ và giả định xác suất đứng sau nó.

### Bảo đảm cho từng đầu vào

Một phát biểu dạng

\[
\forall x\in I\text{ với }s(x)\geq n_0,\quad T_A(x)\leq c\,g(s(x))
\]

với các hằng số `c` và `n₀` độc lập với `x` là cận trên đồng đều cho mọi đầu vào đủ lớn. Nó mạnh hơn một phát biểu chỉ nói về kỳ vọng dưới một phân phối cụ thể.

### Bảo đảm xấu nhất

Phát biểu `T_worst(n) = O(g(n))` nghĩa là tồn tại các hằng số `c > 0` và `n₀` sao cho với mọi `n ≥ n₀`, mọi đầu vào kích thước `n` đều có chi phí không vượt quá `c g(n)`. Ký pháp `O` biểu diễn cận trên tiệm cận; `Ω` biểu diễn cận dưới; `Θ` biểu diễn cận trên và dưới cùng bậc.

Khi nói một thuật toán có thời gian `O(n²)`, cần xác định đó là cận xấu nhất, cận trung bình hay một cận cho từng đầu vào. Theo quy ước trong nhiều tài liệu, nếu không nói rõ, độ phức tạp thời gian được trình bày thường là cận xấu nhất; nhưng trong một tài liệu kỹ thuật, nên ghi rõ để tránh hiểu sai.

### Bảo đảm trung bình và dữ liệu thực nghiệm

Kỳ vọng `T_avg(n)` là một phát biểu toán học dựa trên phân phối `D_n`. Việc chạy chương trình trên một tập dữ liệu mẫu rồi lấy thời gian trung bình chỉ là kết quả thực nghiệm trên tập mẫu đó. Nó không tự động chứng minh độ phức tạp trung bình cho mọi đầu vào.

Để kết quả thực nghiệm có ý nghĩa, cần mô tả nguồn dữ liệu, cách lấy mẫu, kích thước mẫu, cách tạo đầu vào, môi trường chạy và cách đo. Nếu phân phối dữ liệu thay đổi theo thời gian, kỳ vọng đo được cũng có thể thay đổi.

### Thuật toán ngẫu nhiên và bảo đảm xác suất

Với thuật toán ngẫu nhiên, cùng một đầu vào `x` có thể dẫn đến các thời gian chạy khác nhau do các bit ngẫu nhiên. Khi đó, viết `T_A(x,r)` để biểu diễn chi phí theo đầu vào `x` và kết quả ngẫu nhiên `r`.

Ta cần phân biệt:

- **Kỳ vọng theo ngẫu nhiên của thuật toán trên đầu vào cố định:** `E_R[T_A(x,R)]`.
- **Xấu nhất theo đầu vào của thời gian kỳ vọng:** `max_{x∈I_n} E_R[T_A(x,R)]`.
- **Kỳ vọng theo cả dữ liệu và ngẫu nhiên:** `E_{x∼D_n,R}[T_A(x,R)]`.

Một bảo đảm xác suất cao có thể được viết dưới dạng

\[
P_R(T_A(x,R)\leq g(n))\geq 1-\delta,
\]

cho mọi đầu vào `x` kích thước `n`, nếu xác suất ở đây chỉ lấy theo ngẫu nhiên nội bộ của thuật toán. Nếu xác suất còn lấy theo dữ liệu đầu vào, cần ghi rõ điều đó. Tham số `δ` biểu thị xác suất vượt quá ngưỡng cho phép.

### Phân tích khấu hao không phải chi phí trung bình theo xác suất

Phân tích khấu hao (amortized analysis) xét tổng chi phí của một chuỗi thao tác và giới hạn chi phí trung bình trên mỗi thao tác trong chuỗi đó. Nó không cần giả định rằng đầu vào được chọn ngẫu nhiên. Ngược lại, phân tích trung bình theo xác suất cần một phân phối xác suất cụ thể.

Ví dụ, một thao tác trên cấu trúc dữ liệu có thể thỉnh thoảng rất tốn kém nhưng tổng chi phí của mọi chuỗi `m` thao tác vẫn bị chặn bởi `O(m)`. Đây là bảo đảm khấu hao về chuỗi thao tác, không phải kết luận rằng một thao tác riêng lẻ luôn tốn `O(1)` hoặc có kỳ vọng `O(1)` dưới mọi phân phối.

### Hàm chi phí kết nối với các kỹ thuật phân tích khác

Hàm chi phí là kết quả cần tìm; các kỹ thuật khác nhau giúp ta xây dựng và đánh giá hàm đó:

- **Tính đúng đắn** xác định miền đầu vào hợp lệ và bảo đảm thuật toán trả về kết quả đúng trên miền đó. Phân tích chi phí cần dựa trên đúng thuật toán và đúng miền đầu vào đã xác định.
- **Phân tích vòng lặp** đếm số lần lặp trên đầu vào `x`. Với tìm kiếm tuyến tính, vòng lặp dừng ở vị trí `j` nếu tìm thấy phần tử, nên số lần lặp phụ thuộc vào `x`; nếu chỉ đếm tối đa `n` vòng lặp, ta đang tìm cận xấu nhất.
- **Hệ thức truy hồi** mô tả chi phí của thuật toán đệ quy qua chi phí các lời gọi con. Kích thước các bài toán con có thể phụ thuộc vào cách dữ liệu được chia, vì vậy việc giải truy hồi cần giữ đúng giả định về kích thước và trường hợp đang xét.
- **Cận dưới** `L(n)` của một bài toán mô tả chi phí mà mọi thuật toán giải bài toán đó phải chịu trong mô hình đã chọn. Nếu một thuật toán có cận trên xấu nhất `O(L(n))` và bài toán có cận dưới `Ω(L(n))`, thuật toán đạt chi phí `Θ(L(n))` và là tối ưu tiệm cận trong mô hình đó.
- **Thuật toán song song** cần nhiều đại lượng hơn thời gian tuần tự. Gọi `W(x)` là tổng công việc và `D(x)` là độ dài đường găng (span). Trên `p` bộ xử lý, thời gian song song `T_p(x)` phải thỏa `T_p(x) ≥ max(W(x)/p, D(x))`; việc phân tích còn cần tính đến đồng bộ và giao tiếp giữa các bộ xử lý nếu mô hình có các chi phí này.

Những kỹ thuật trên đều hướng đến một mô tả chi phí có điều kiện rõ ràng: đầu vào nào, kích thước nào, mô hình tài nguyên nào và loại bảo đảm nào.

## 9. Quy trình phân tích thực tế

Khi gặp một thuật toán mà chi phí phụ thuộc vào cấu trúc đầu vào, có thể thực hiện theo trình tự sau:

1. **Xác định miền đầu vào.** Ghi rõ điều kiện hợp lệ, kiểu dữ liệu và các trường hợp biên.
2. **Chọn thước đo kích thước.** Dùng số phần tử, số bit, `(V,E)` hoặc một bộ tham số phù hợp với thao tác thuật toán thực hiện.
3. **Chọn mô hình chi phí.** Quyết định đếm phép so sánh, phép gán, truy cập bộ nhớ, I/O hay thời gian thực nghiệm.
4. **Mô tả chi phí theo đầu vào.** Tìm đặc trưng cấu trúc ảnh hưởng đến đường chạy, chẳng hạn vị trí phần tử cần tìm, số nghịch thế, số cạnh hoặc độ sâu đệ quy.
5. **Chọn loại bảo đảm.** Dùng cực đại nếu cần bảo đảm cho mọi đầu vào; dùng kỳ vọng khi có phân phối đáng tin cậy; dùng cận xác suất nếu yêu cầu là xác suất vượt ngưỡng.
6. **Nêu giả định và lượng từ.** Ghi rõ “với mọi đầu vào”, “trên đầu vào phân phối theo `D_n`”, hoặc “với xác suất ít nhất `1-δ`”.
7. **Rút gọn tiệm cận.** Sau khi có biểu thức chi phí, dùng `O`, `Ω` hoặc `Θ` để mô tả tốc độ tăng khi kích thước lớn.

Một phát biểu tốt cần cho người đọc biết chi phí đang được đo, kích thước là gì, tập đầu vào nào được xét và loại bảo đảm nào đang được đưa ra.

## 10. Các lỗi thường gặp

- **Đồng nhất mọi đầu vào cùng kích thước.** Cùng `n` không có nghĩa cùng cấu trúc hoặc cùng đường chạy.
- **Gọi trường hợp tốt nhất là hiệu năng thông thường.** Giá trị nhỏ nhất không mô tả những đầu vào còn lại.
- **Nói “trung bình” mà không nêu phân phối.** Kỳ vọng không có ý nghĩa đầy đủ nếu chưa xác định cách đầu vào được chọn.
- **Lấy trung bình dữ liệu thử nghiệm làm chứng minh.** Kết quả benchmark chỉ mô tả mẫu và môi trường đã đo.
- **Nhầm trung bình xác suất với khấu hao.** Một khái niệm lấy kỳ vọng theo phân phối; khái niệm kia giới hạn chi phí trên chuỗi thao tác.
- **Chỉ dùng một tham số khi thuật toán phụ thuộc nhiều tham số.** Với đồ thị, `V` và `E` thường đều quan trọng.
- **Không xác định đơn vị chi phí.** Số phép toán, số lần I/O và giây chạy trên máy thật trả lời các câu hỏi khác nhau.

## 11. Tự kiểm tra

### Câu 1

Một thuật toán tìm kiếm tuyến tính xử lý mảng gồm `n` phần tử. Nếu phần tử cần tìm được bảo đảm xuất hiện ở một vị trí phân phối đều, chi phí trung bình theo số phép so sánh là bao nhiêu?

**Đáp án:** `((n + 1) / 2) = Θ(n)`. Kết quả này phụ thuộc vào giả định phần tử chắc chắn xuất hiện và vị trí xuất hiện phân phối đều.

### Câu 2

Vì sao phát biểu “sắp xếp chèn có chi phí `Θ(n²)`” chưa mô tả đầy đủ chi phí trên từng đầu vào?

**Đáp án:** Đây thường là mô tả cận xấu nhất theo kích thước. Chi phí trên từng dãy còn phụ thuộc số nghịch thế. Dãy đã tăng dần chỉ cần `Θ(n)`, trong khi dãy giảm dần cần `Θ(n²)`.

### Câu 3

Một nhóm đo thời gian chạy trên 100 tệp dữ liệu và lấy trung bình. Kết quả đó có đủ để khẳng định độ phức tạp trung bình của thuật toán không?

**Đáp án:** Không. Cần biết cách chọn 100 tệp có đại diện cho phân phối đầu vào mục tiêu hay không, đồng thời kiểm soát kích thước, môi trường và phương pháp đo. Trung bình thực nghiệm không tự nó xác lập kỳ vọng toán học trên toàn bộ tập đầu vào.

### Câu 4

Với BFS trên đồ thị biểu diễn bằng danh sách kề, vì sao nên viết `Θ(V + E)` thay vì chỉ viết `Θ(V)`?

**Đáp án:** BFS phải duyệt các đỉnh và các cạnh được lưu trong danh sách kề. Hai đồ thị có cùng `V` nhưng khác `E` có thể cần số thao tác khác nhau; cả hai tham số đều ảnh hưởng đến chi phí.

## Kết luận

Hàm `T_A(x)` cho biết chi phí của một thuật toán trên một đầu vào cụ thể và giữ lại ảnh hưởng của cấu trúc đầu vào. Khi tổng hợp các đầu vào cùng kích thước `n`, ta có thể lấy cực tiểu để mô tả trường hợp tốt nhất, cực đại để có bảo đảm xấu nhất, hoặc kỳ vọng theo một phân phối đã nêu để phân tích trung bình. Các phát biểu này trả lời những câu hỏi khác nhau. Muốn đánh giá đúng thuật toán, hãy xác định rõ đầu vào, thước đo kích thước, mô hình chi phí và loại bảo đảm trước khi rút gọn kết quả bằng ký pháp tiệm cận.
