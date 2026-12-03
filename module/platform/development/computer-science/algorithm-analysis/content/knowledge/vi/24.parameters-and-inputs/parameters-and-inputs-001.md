# Phân tích nhiều tham số và các miền mà mỗi thuật toán có lợi

Nhiều bài toán không được mô tả đầy đủ chỉ bằng một số `n`. Một đồ thị có cả số đỉnh `V` và số cạnh `E`; phép nhân ma trận có ba kích thước `r`, `s`, `t`; tìm kiếm chuỗi có độ dài văn bản `n` và mẫu `m`; sắp xếp số nguyên có thêm kích thước miền giá trị `U`. Nếu gộp mọi đại lượng thành một biến duy nhất quá sớm, ta có thể che mất cấu trúc đầu vào và chọn sai thuật toán.

**Phân tích nhiều tham số** giữ lại các đại lượng độc lập trong biểu thức chi phí, chẳng hạn `O(V+E)` hoặc `O(rst)`. Từ đó, ta xác định miền đầu vào mà thuật toán này tốt hơn thuật toán khác. Một thuật toán có thể vượt trội trên dữ liệu thưa nhưng kém trên dữ liệu dày; thuật toán khác có thể có lợi khi miền giá trị nhỏ hoặc khi một tham số phụ rất thấp.

Bài học này trình bày cách xác định tham số, viết cận đa biến, so sánh các hàm chi phí, tìm miền ưu thế, và kiểm tra các đánh đổi về bộ nhớ, I/O cùng kích thước biểu diễn.

## 1. Vì sao một biến n đôi khi không đủ?

Ký hiệu `n` thường biểu diễn kích thước đầu vào, nhưng “kích thước” có thể bao gồm nhiều thành phần. Ví dụ:

- Đồ thị: `V` đỉnh và `E` cạnh.
- Ma trận: số hàng `r`, số cột `s`; phép nhân còn có chiều `t` của ma trận thứ hai.
- Chuỗi: văn bản dài `n`, mẫu dài `m`, bảng chữ cái có kích thước `σ`.
- Sắp xếp: `n` phần tử, khóa nằm trong miền `U` giá trị.
- Bài toán có tham số cấu trúc: kích thước đầu vào `n` và tham số `k` như số đỉnh cần xóa hoặc kích thước lời giải.

Nếu viết mọi thứ chỉ theo `n`, ta có thể bỏ qua một đại lượng quyết định chi phí. Hai đồ thị cùng có `V=10^5` đỉnh nhưng một đồ thị có `E=2V`, đồ thị kia có `E=V²/10`; lượng dữ liệu và lựa chọn cấu trúc phù hợp rất khác nhau.

## 2. Biểu diễn đầu vào bằng vector tham số

Thay vì chỉ dùng một số, biểu diễn đầu vào bằng vector:

\[
\mathbf{x}=(x_1,x_2,\ldots,x_d).
\]

Ví dụ:

\[
\mathbf{x}_{graph}=(V,E),\qquad
\mathbf{x}_{matrix}=(r,s,t),\qquad
\mathbf{x}_{string}=(n,m,\sigma).
\]

Thời gian của thuật toán `A` được mô tả bằng hàm nhiều biến:

\[
T_A(\mathbf{x})=T_A(x_1,x_2,\ldots,x_d).
\]

Tương tự, bộ nhớ phụ trợ có thể là:

\[
S_A(\mathbf{x})=S_A(x_1,x_2,\ldots,x_d).
\]

Phân tích đa biến giúp ta thấy rõ thuật toán nhạy với tham số nào. Ví dụ `O(V+E)` tăng tuyến tính theo cả số đỉnh lẫn số cạnh, trong khi `O(V²)` không phụ thuộc trực tiếp vào `E` vì nó quét mọi cặp hoặc mọi ô của ma trận.

## 3. Không được tự ý thay một tham số bằng tham số khác

Các tham số có thể liên hệ với nhau, nhưng quan hệ đó phải được phát biểu rõ.

Với đồ thị đơn có hướng không có khuyên:

\[
0\le E\le V(V-1)=O(V^2).
\]

Với đồ thị vô hướng đơn:

\[
0\le E\le\frac{V(V-1)}2=O(V^2).
\]

Từ quan hệ này, ta có thể suy ra `O(V+E)=O(V²)` trong trường hợp tổng quát của đồ thị đơn. Nhưng cận `O(V²)` đã làm mất thông tin rằng với đồ thị thưa `E=O(V)`, thuật toán chỉ cần `O(V)`.

Ngược lại, không thể giả sử `E=Θ(V²)` cho mọi đồ thị. Điều đó chỉ đúng trong một lớp đồ thị dày được xác định phù hợp.

Khi rút gọn biểu thức nhiều tham số, hãy ghi rõ đang xét miền nào:

- Mọi đầu vào hợp lệ.
- Đồ thị thưa: `E=O(V)`.
- Đồ thị dày: `E=Θ(V²)`.
- Một quan hệ khác do đề bài bảo đảm.

## 4. Cận đa biến và cách đọc chúng

Một biểu thức như:

\[
T(V,E)=O(V+E)
\]

nghĩa là có hằng số `c` và ngưỡng phù hợp sao cho chi phí bị chặn bởi `c(V+E)` trong miền đầu vào đang xét. Ta không cần chọn trước một tham số làm biến duy nhất.

Một số dạng thường gặp:

| Biểu thức | Ý nghĩa điển hình |
| --- | --- |
| `O(V+E)` | Duyệt đỉnh và cạnh của đồ thị |
| `O(V²+E)` | Quét `V` đỉnh mỗi vòng và duyệt cạnh |
| `O((V+E) log V)` | Xử lý đỉnh/cạnh cùng thao tác heap |
| `O(rst)` | Nhân ma trận kích thước `r×s` với `s×t` theo cách cổ điển |
| `O(n+m)` | Xử lý tuyến tính văn bản và mẫu |
| `O(n+U)` | Xử lý `n` phần tử với miền khóa kích thước `U` |
| `O(n log n + m)` | Sắp xếp `n` phần tử rồi xử lý thêm `m` mục |

Các biểu thức này chỉ có ý nghĩa khi biết thuật toán, mô hình chi phí và miền tham số tương ứng.

## 5. So sánh hai thuật toán trên miền tham số

Giả sử mô hình chi phí của hai thuật toán `A` và `B` được mô tả bằng `f_A` và `f_B`. Khi đã có cận chặt, ta có thể viết:

\[
T_A(\mathbf{x})=\Theta(f_A(\mathbf{x})),\qquad
T_B(\mathbf{x})=\Theta(f_B(\mathbf{x})).
\]

Để tìm miền mà `A` có lợi về tốc độ tăng tiệm cận, ta so sánh `f_A` và `f_B`. Nếu mới chỉ biết các cận trên `O(f_A)` và `O(f_B)`, việc so sánh hai hàm đó chưa đủ chứng minh thời gian thực tế của `A` nhỏ hơn `B`; cần thêm cận dưới hoặc mô hình chi phí chặt. Hằng số thực thi và chi phí hệ thống vẫn có thể quyết định kết quả benchmark.

Ở mức tiệm cận, có thể xét miền:

\[
\mathcal R_A=\{\mathbf{x}:f_A(\mathbf{x})=o(f_B(\mathbf{x}))\}.
\]

Trong miền đó, `A` có tốc độ tăng nhỏ hơn `B` khi tham số tiến đến giới hạn theo cách đang xét. Nếu hai hàm cùng bậc, ký hiệu tiệm cận có thể không quyết định thuật toán nào chạy nhanh hơn trong thực tế vì hằng số, truy cập bộ nhớ và chi phí khởi tạo có thể chi phối.

Không phải lúc nào cũng tồn tại một thuật toán tốt nhất cho mọi vector tham số. Các thuật toán có thể tạo thành một biên Pareto: cải thiện thời gian ở một miền bằng cách tăng bộ nhớ, hoặc giảm bộ nhớ bằng cách tăng thời gian.

## 6. Ví dụ đồ thị: duyệt bằng danh sách kề và ma trận kề

Với đồ thị có `V` đỉnh và `E` cạnh:

- Danh sách kề lưu các cạnh đi ra của từng đỉnh, dùng `O(V+E)` bộ nhớ.
- Ma trận kề lưu quan hệ giữa mọi cặp đỉnh, dùng `O(V²)` bộ nhớ.

Nếu duyệt tất cả đỉnh và cạnh bằng danh sách kề, BFS hoặc DFS có thời gian:

\[
T_{list}(V,E)=O(V+E).
\]

Nếu dùng ma trận kề và với mỗi đỉnh quét toàn bộ `V` cột để tìm hàng xóm, thời gian là:

\[
T_{matrix}(V)=O(V^2).
\]

### Miền ưu thế

Với đồ thị thưa `E=O(V)`, danh sách kề cho `O(V)`, trong khi ma trận vẫn cần `O(V²)` thời gian duyệt.

Với đồ thị dày `E=Θ(V²)`, cả hai cách đều có thời gian `Θ(V²)` cho việc duyệt toàn bộ cấu trúc; ma trận có lợi thế kiểm tra cạnh `(u,v)` trong `O(1)` và có bố trí bộ nhớ đều, còn danh sách kề lưu ít ô hơn nếu đồ thị chưa thực sự dày.

| Đặc điểm đầu vào | Danh sách kề | Ma trận kề |
| --- | --- | --- |
| `E=O(V)` | Thời gian `O(V)`, bộ nhớ `O(V)` | Thời gian `O(V²)`, bộ nhớ `O(V²)` |
| `E=Θ(V²)` | Thời gian `O(V²)`, bộ nhớ `O(V²)` | Thời gian `O(V²)`, bộ nhớ `O(V²)` |
| Kiểm tra một cạnh | Thường `O(deg(u))` nếu tìm trong danh sách chưa có chỉ mục | `O(1)` |
| Liệt kê hàng xóm | `O(deg(u))` | `O(V)` |

Đây là ví dụ điển hình về một miền đầu vào làm thay đổi lựa chọn biểu diễn.

## 7. Ví dụ đồ thị: Dijkstra bằng mảng và heap

Với trọng số không âm và danh sách kề, Dijkstra có hai triển khai phổ biến:

**Quét mảng để tìm đỉnh có khoảng cách nhỏ nhất:**

\[
T_{array}(V,E)=O(V^2+E).
\]

**Heap nhị phân có decrease-key:**

\[
T_{heap}(V,E)=O((V+E)\log V).
\]

Trong đồ thị thưa `E=O(V)`:

\[
T_{array}=O(V^2),\qquad
T_{heap}=O(V\log V).
\]

Heap có lợi thế tiệm cận rõ rệt.

Trong đồ thị dày `E=Θ(V²)`:

\[
T_{array}=O(V^2),\qquad
T_{heap}=O(V^2\log V).
\]

Quét mảng có cận tiệm cận tốt hơn. Vì vậy, “Dijkstra dùng heap luôn nhanh hơn” là một kết luận sai nếu không nêu miền mật độ đồ thị và chi phí thực thi.

### Ước lượng ranh giới

So sánh các hạng chính `V²` và `E log V`. Heap có lợi về cận khi:

\[
E\log V\ll V^2,
\]

tức:

\[
E\ll\frac{V^2}{\log V}.
\]

Đây là ranh giới tiệm cận thô, không phải ngưỡng benchmark chính xác. Hằng số của heap, cách triển khai decrease-key, cache và biểu diễn cạnh đều có thể thay đổi điểm giao trong thực tế.

## 8. Ví dụ sắp xếp: số phần tử n và miền khóa U

Nếu sắp xếp `n` khóa bất kỳ bằng so sánh, một thuật toán tốt có thời gian `O(n log n)`.

Nếu khóa là số nguyên trong miền `0,...,U-1`, counting sort có thể đếm số lần xuất hiện của từng khóa rồi dựng kết quả:

\[
T_{count}(n,U)=O(n+U),\qquad
S_{count}(n,U)=O(U)
\]

hoặc `O(n+U)` bộ nhớ nếu cần bảo toàn thứ tự ổn định bằng mảng đầu ra.

So sánh thời gian:

\[
n+U\quad\text{với}\quad n\log n.
\]

Counting sort không tệ hơn về bậc thời gian khi `U=O(n log n)`; nó có bậc tốt hơn khi `U=o(n log n)`, chẳng hạn `U=O(n)`. Nếu `U` lớn hơn nhiều `n log n`, mảng đếm có thể tốn thời gian và bộ nhớ quá lớn; comparison sort có thể phù hợp hơn.

| Miền khóa | Counting sort | Comparison sort |
| --- | --- | --- |
| `U=O(n)` | `O(n)` | `O(n log n)` |
| `U=Θ(n log n)` | `O(n log n)` | `O(n log n)` |
| `U≫n log n` | `O(U)` và bộ nhớ lớn | `O(n log n)` |

Nếu khóa nằm trong miền lớn nhưng số lượng giá trị thực tế khác nhau nhỏ, có thể cân nhắc nén tọa độ hoặc cấu trúc khác. Quyết định phải dựa trên biểu diễn và yêu cầu đầu ra.

## 9. Ví dụ chuỗi: độ dài văn bản n và mẫu m

Cho văn bản dài `n` và mẫu dài `m`.

Thuật toán so khớp ngây thơ thử mẫu tại tối đa `n-m+1` vị trí; mỗi vị trí có thể cần so sánh `m` ký tự:

\[
T_{naive}(n,m)=O((n-m+1)m)=O(nm)
\]

khi `1≤m≤n`.

Knuth–Morris–Pratt (KMP) tiền xử lý mẫu trong `O(m)` và duyệt văn bản trong `O(n)`:

\[
T_{KMP}(n,m)=O(n+m).
\]

KMP có cận tốt hơn khi `n` và `m` tăng, đặc biệt khi mẫu dài. Nhưng nếu văn bản rất ngắn, mẫu nhỏ và chỉ thực hiện một lần tìm, hằng số khởi tạo của một triển khai đơn giản có thể khiến tìm kiếm ngây thơ nhanh hơn trên đầu vào nhỏ.

Điểm quan trọng là giữ cả `n` và `m`; chỉ viết `O(n²)` sẽ che mất trường hợp mẫu ngắn hoặc văn bản dài.

## 10. Ví dụ ma trận chữ nhật

Nhân ma trận `A` kích thước `r×s` với ma trận `B` kích thước `s×t` bằng thuật toán cổ điển cần:

\[
T(r,s,t)=O(rst).
\]

Nếu ba chiều đều bằng `n`, ta thu được `O(n³)`. Nhưng với ma trận chữ nhật, thay `r,s,t` bằng một `n` duy nhất có thể gây hiểu nhầm.

Ví dụ:

- `A` là `1000×10`.
- `B` là `10×1000`.

Chi phí phép nhân cổ điển tỷ lệ với `1000·10·1000`, không phải `1000³`.

Nếu một chiều rất nhỏ, thuật toán có thể có lợi thế lớn. Đây cũng là lý do thư viện đại số tuyến tính thường tối ưu theo kích thước khối và hình dạng ma trận, không chỉ theo tổng số phần tử.

## 11. Tham số cấu trúc k và fixed-parameter tractability

Một số bài toán có kích thước đầu vào `n` nhưng còn có tham số cấu trúc `k`, chẳng hạn:

- Số đỉnh trong một tập đỉnh cần xóa để đồ thị trở thành rừng.
- Kích thước lời giải cần tìm.
- Treewidth của đồ thị.
- Số lượng ngoại lệ hoặc số thành phần cần sửa.

Một thuật toán có thời gian:

\[
T(n,k)=f(k)\,n^c
\]

với `c` là hằng số độc lập với `k`, được gọi là fixed-parameter tractable (FPT) theo tham số `k`.

Điều này khác với thuật toán thuộc lớp XP có dạng:

\[
T(n,k)=n^{f(k)}.
\]

Với `k` cố định, cả hai đều là đa thức theo `n`; nhưng trong FPT, số mũ của `n` không tăng theo `k`. Nếu `k` nhỏ, FPT có thể xử lý đầu vào lớn dù hàm `f(k)` tăng nhanh.

Không nên gọi một thuật toán là FPT chỉ vì nó chạy nhanh khi `k` nhỏ. Cần chứng minh đúng dạng `f(k)n^c` với số mũ `c` độc lập với `k`.

## 12. Nhiều tham số có thể tạo miền ưu thế giao nhau

Một thuật toán có thể tốt hơn theo một tham số nhưng kém hơn theo tham số khác.

Ví dụ, xét hai phương pháp có chi phí:

\[
T_A(n,k)=n+k^2,
\qquad
T_B(n,k)=n\log n+k.
\]

Không thể nói `A` luôn tốt hơn hoặc `B` luôn tốt hơn chỉ từ một tham số. Ta cần xác định miền mà:

\[
n+k^2<n\log n+k.
\]

Chuyển vế:

\[
k^2-k<n(\log n-1).
\]

Với `k` nhỏ so với `√(n log n)`, hạng `k²` có thể không chi phối; khi `k` lớn, nó có thể làm `A` chậm hơn. Đây là ví dụ minh họa cách miền ưu thế phụ thuộc đồng thời vào nhiều tham số.

Trong một bài toán thực tế, các hàm chi phí cần được suy ra từ thuật toán cụ thể; không chọn hàm chỉ để có một bất đẳng thức đẹp.

## 13. Quan hệ giữa các tham số và miền đầu vào hợp lệ

Không phải mọi tổ hợp tham số đều là đầu vào hợp lệ. Ví dụ:

- Với đồ thị đơn, `E=O(V²)`.
- Với mẫu chuỗi dài hơn văn bản, `m>n`, có thể kết luận không khớp ngay sau khi kiểm tra độ dài.
- Với nhân ma trận, số cột của ma trận thứ nhất phải bằng số hàng của ma trận thứ hai.
- Với bài toán chọn `k` phần tử từ `n`, phải có `0≤k≤n`.

Miền hợp lệ được ký hiệu `D`. Khi so sánh hai thuật toán, chỉ cần xét:

\[
\mathbf{x}\in D.
\]

Một kết luận về miền ưu thế ngoài `D` không có ý nghĩa cho bài toán. Tương tự, một quan hệ như `m≤n` có thể giúp đơn giản hóa biểu thức nhưng phải đến từ định nghĩa bài toán, không phải giả định tùy tiện.

## 14. So sánh tiệm cận không thay thế đo thực nghiệm

Khi hai thuật toán có cận `O(f(\mathbf{x}))` và `O(g(\mathbf{x}))`, ta biết tốc độ tăng ở quy mô lớn theo mô hình. Nhưng thời gian thực tế còn phụ thuộc:

- Hằng số ẩn và chi phí khởi tạo.
- Cấp phát bộ nhớ và sao chép dữ liệu.
- Cache locality và tính liên tục của vùng nhớ.
- Branch prediction và vectorization.
- Mức song song và đồng bộ.
- Kích thước dữ liệu thực tế, phân bố khóa và cấu trúc đầu vào.

Ví dụ, thuật toán `O(n log n)` có thể chậm hơn thuật toán `O(n²)` trên `n` rất nhỏ vì hằng số và chi phí khởi tạo. Khi `n` tăng, thuật toán có tốc độ tăng thấp hơn có thể vượt lên. Điểm giao này phụ thuộc môi trường và phải đo nếu cần quyết định triển khai.

Vì vậy, cần tách hai câu hỏi:

- Thuật toán nào có cận tiệm cận tốt hơn trong miền tham số lớn?
- Thuật toán nào nhanh hơn trên kích thước và phần cứng thực tế?

## 15. Chi phí bộ nhớ cũng là hàm nhiều tham số

Không chỉ thời gian cần phân tích đa biến. Bộ nhớ có thể phụ thuộc nhiều đại lượng:

| Cấu trúc | Bộ nhớ điển hình |
| --- | --- |
| Danh sách kề đồ thị | `O(V+E)` |
| Ma trận kề | `O(V²)` |
| Ma trận `r×s` | `O(rs)` |
| Bảng đếm miền khóa | `O(U)` |
| Bảng DP theo hai chiều | `O(nm)` |
| DP có thể cuộn hai hàng | `O(m)` hoặc `O(min(n,m))` |

Một thuật toán có thời gian tốt hơn nhưng bộ nhớ vượt quá giới hạn có thể không khả thi. Khi so sánh, cần xét cả cặp:

\[
(T_A(\mathbf{x}),S_A(\mathbf{x})).
\]

Nếu `A` nhanh hơn nhưng dùng nhiều bộ nhớ hơn, không có thuật toán nào trội tuyệt đối trên cả hai tiêu chí; lựa chọn phụ thuộc ngân sách tài nguyên.

## 16. Chi phí I/O và số khối dữ liệu

Khi dữ liệu lớn hơn bộ nhớ chính, số phép toán CPU không còn là thước đo duy nhất. Trong mô hình I/O, thường dùng:

- `N`: số phần tử dữ liệu.
- `B`: số phần tử trong một khối truyền.
- `M`: dung lượng bộ nhớ trong, tính theo phần tử.

Một lần đọc hoặc ghi một khối được tính là một I/O. Ví dụ, đọc tuần tự `N` phần tử cần:

\[
\Theta\left(1+\frac NB\right)
\]

I/O, giả sử dữ liệu nằm trên bộ nhớ ngoài và được đọc theo khối.

Hai thuật toán cùng có `O(N log N)` phép toán CPU có thể có số lần truy cập ngẫu nhiên rất khác nhau. Thuật toán quét tuần tự thường tận dụng khối tốt hơn thuật toán nhảy qua dữ liệu. Vì vậy, phân tích nhiều tham số có thể cần thêm `B` và `M`, không chỉ `N`.

## 17. Cận nhiều tham số và phép thay thế hợp lệ

Đôi khi ta muốn rút gọn một biểu thức nhiều tham số để dễ so sánh. Có thể làm vậy nếu nêu rõ quan hệ.

Ví dụ, nếu `E=O(V)`:

\[
O(V+E)=O(V).
\]

Nếu `E=Θ(V²)`:

\[
O(V+E)=O(V²).
\]

Nếu `m≤n`:

\[
O(n+m)=O(n).
\]

Nhưng nếu không có quan hệ giữa `m` và `n`, cần giữ `O(n+m)`. Cũng cần phân biệt `O(n+m)` với `O(max(n,m))`: chúng cùng bậc vì `n+m≤2 max(n,m)` khi `n,m≥0`, nhưng dạng tổng thường thể hiện rõ hai lượt xử lý độc lập hơn.

## 18. Chọn thuật toán theo miền tham số

Một chương trình có thể chọn chiến lược theo đặc điểm đầu vào. Quy trình khái quát:

1. Đo hoặc biết các tham số quan trọng trước khi chạy.
2. Xác định miền đầu vào hợp lệ và quan hệ giữa tham số.
3. Liệt kê các thuật toán ứng viên cùng cận thời gian và bộ nhớ.
4. So sánh các hàm chi phí trên từng miền.
5. Loại phương án vượt ngân sách bộ nhớ hoặc I/O.
6. Dùng benchmark để xác định hằng số và điểm giao thực tế.
7. Chọn chiến lược theo ngưỡng đã đo, đồng thời giữ phương án dự phòng nếu tham số không ổn định.

Ví dụ minh họa chọn biểu diễn đồ thị:

```text
chooseGraphRepresentation(V, E, matrixBudget):
    if E < alpha * V * V or V * V > matrixBudget:
        return adjacencyList
    else:
        return adjacencyMatrix
```

`alpha` không phải hằng số phổ quát. Nó phải được hiệu chỉnh theo ngôn ngữ, cấu trúc dữ liệu, phần cứng và thao tác mà ứng dụng thực hiện. `matrixBudget` biểu diễn ngân sách ô ma trận mà bộ nhớ cho phép. Đoạn mã chỉ minh họa rằng lựa chọn có thể phụ thuộc mật độ `E/V²` và giới hạn bộ nhớ; ứng dụng thực tế còn phải tính chi phí của các thao tác sẽ thực hiện trên đồ thị.

## 19. Các miền ưu thế không phải lúc nào cũng có ranh giới đơn giản

Trong ví dụ `O(n+U)` và `O(n log n)`, ta có thể so sánh bằng một bất đẳng thức đơn giản. Nhưng ở hệ thống thực tế, chi phí có thể gồm nhiều hạng:

\[
T_A=c_1n+c_2U+c_3\,alloc(U),
\]

\[
T_B=d_1n\log n+d_2n+d_3\,cacheMiss(n).
\]

Các hàm `alloc` và `cacheMiss` có thể không tuyến tính hoặc phụ thuộc môi trường. Khi đó, miền ưu thế lý thuyết là một chỉ dẫn; điểm giao thực tế cần được đo.

Một phương án có thể nhanh hơn về thời gian nhưng cần bộ nhớ lớn hơn; một phương án khác có thể chậm hơn một chút nhưng hoạt động ổn định khi bộ nhớ bị giới hạn. Do đó, lựa chọn thuật toán là bài toán đa mục tiêu, không chỉ là so sánh một số mũ.

## 20. Quy trình phân tích nhiều tham số

Khi bắt đầu phân tích một bài toán, hãy làm theo các bước:

1. Liệt kê tất cả đại lượng có thể ảnh hưởng chi phí: số phần tử, số cạnh, chiều ma trận, miền khóa, kích thước lời giải, số bit.
2. Xác định tham số độc lập và quan hệ bắt buộc giữa chúng.
3. Mô tả miền đầu vào hợp lệ.
4. Viết thời gian và bộ nhớ dưới dạng hàm nhiều biến.
5. Rút gọn biểu thức chỉ khi có quan hệ tham số đã chứng minh.
6. So sánh thuật toán bằng bất đẳng thức giữa các hàm chi phí.
7. Xác định miền mà mỗi thuật toán có lợi.
8. Xét các giới hạn bộ nhớ, I/O và khả năng song song.
9. Dùng benchmark để tìm hằng số và điểm giao trên môi trường triển khai.
10. Ghi rõ miền tham số của kết luận, tránh tuyên bố một thuật toán luôn tốt nhất.

```mermaid
flowchart TD
    A[Xác định bài toán và đầu vào] --> B[Liệt kê vector tham số]
    B --> C[Xác định quan hệ và miền hợp lệ]
    C --> D[Viết T(x) và S(x) cho từng thuật toán]
    D --> E[So sánh hàm chi phí]
    E --> F[Chia miền ưu thế]
    F --> G{Có ràng buộc bộ nhớ hoặc I/O?}
    G -->|Có| H[Loại phương án vượt ngân sách]
    G -->|Không| I[Benchmark các ứng viên]
    H --> I
    I --> J[Chọn chiến lược theo tham số và điểm giao]
```

## 21. Những lỗi thường gặp

- **Gộp mọi tham số thành `n` quá sớm:** có thể che mất khác biệt giữa đầu vào thưa và dày.
- **Giả sử quan hệ không được đề bài bảo đảm:** không thể tự đặt `E=Θ(V²)` hoặc `m=O(n)`.
- **So sánh thuật toán ngoài miền đầu vào hợp lệ:** các tổ hợp tham số không thỏa điều kiện bài toán không cần được xét.
- **Chỉ so sánh thời gian:** bộ nhớ và I/O có thể quyết định thuật toán có khả thi hay không.
- **Coi cận tiệm cận là thời gian thực tế:** hằng số và cache có thể làm điểm giao thay đổi.
- **Gọi một thuật toán là tốt nhất cho mọi đầu vào:** có thể tồn tại nhiều miền ưu thế khác nhau.
- **Nhầm FPT với XP:** trong FPT, số mũ của `n` không phụ thuộc `k`.
- **Bỏ qua kích thước biểu diễn:** số bit của giá trị có thể quan trọng hơn số lượng phần tử.
- **Dùng ngưỡng chọn thuật toán không đo đạc:** hằng số chuyển đổi phụ thuộc môi trường.
- **Rút gọn cận mà không nêu giả định:** `O(V+E)=O(V)` chỉ trong miền `E=O(V)`.

## 22. Danh sách kiểm tra

Trước khi kết luận thuật toán nào có lợi, hãy tự hỏi:

- Đầu vào có bao nhiêu tham số độc lập?
- Mỗi tham số đo số lượng, kích thước, miền giá trị hay cấu trúc gì?
- Quan hệ giữa các tham số được đề bài bảo đảm hay chỉ là giả định?
- Đã viết riêng thời gian và bộ nhớ theo từng tham số chưa?
- Miền đầu vào hợp lệ đã được xác định chưa?
- Bất đẳng thức nào mô tả miền ưu thế của từng thuật toán?
- Kết luận có phụ thuộc hằng số ẩn hoặc chi phí khởi tạo không?
- Dữ liệu có vượt bộ nhớ trong và làm I/O chi phối không?
- Có tham số cấu trúc `k` cho phép thuật toán FPT không?
- Benchmark có bao phủ các miền thưa/dày, nhỏ/lớn và hình dạng đầu vào khác nhau không?
- Phát biểu cuối cùng có nêu rõ miền mà thuật toán được khuyến nghị không?

Phân tích nhiều tham số giữ lại những đặc điểm của đầu vào có ảnh hưởng trực tiếp đến chi phí. Thay vì tuyên bố một thuật toán luôn tốt nhất, ta so sánh các hàm thời gian, bộ nhớ và I/O trên miền đầu vào hợp lệ để xác định nơi mỗi phương án có lợi. Khi cần chọn triển khai thực tế, cận tiệm cận cho biết xu hướng tăng, còn benchmark giúp xác định hằng số và điểm giao trên môi trường cụ thể.
