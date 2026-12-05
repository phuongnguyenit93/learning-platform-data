+# Phân tích nhạy theo đầu ra, đặc điểm dữ liệu và tham số

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao kích thước đầu vào \(n\) đôi khi chưa đủ để mô tả chi phí thuật toán.
- Phân tích thời gian theo kích thước đầu ra \(k\).
- Nhận biết các đại lượng mô tả cấu trúc dữ liệu, như số nghịch thế hoặc số cạnh.
- Phân biệt phân tích nhạy theo từng đầu vào với phân tích trung bình theo phân phối xác suất.
- Mô tả chi phí theo tham số \(k\) và phân biệt thuật toán FPT với XP.
- Đánh giá riêng thời gian, bộ nhớ và chi phí xuất kết quả.
- Chọn dạng cận phù hợp với yêu cầu và đặc điểm dữ liệu của ứng dụng.

## 1. Vì sao chỉ dùng kích thước đầu vào đôi khi chưa đủ?

Một cách phân tích phổ biến biểu diễn thời gian chạy bằng hàm \(T(n)\), trong đó \(n\) là kích thước đầu vào. Cách này hữu ích khi các đầu vào cùng kích thước có hành vi tương tự hoặc khi ta cần một bảo đảm xấu nhất chỉ phụ thuộc vào \(n\).

Tuy nhiên, hai đầu vào có cùng kích thước có thể khác nhau đáng kể về cấu trúc và dẫn đến lượng công việc khác nhau:

- Hai mảng cùng có \(n\) phần tử, nhưng một mảng đã gần được sắp xếp còn mảng kia đảo thứ tự hoàn toàn.
- Hai đồ thị có cùng số đỉnh \(V\), nhưng một đồ thị có rất ít cạnh còn đồ thị kia gần đầy đủ.
- Hai truy vấn trên cùng cơ sở dữ liệu có cùng số bản ghi đầu vào, nhưng một truy vấn trả về 2 kết quả còn truy vấn kia trả về hàng nghìn kết quả.
- Hai bài toán có kích thước tổng thể lớn như nhau, nhưng một bài có tham số cấu trúc nhỏ, chẳng hạn kích thước lời giải tối ưu hoặc độ rộng cây.

Nếu chỉ ghi \(O(n^2)\), ta có thể bỏ qua thông tin quan trọng giúp giải thích tại sao một số trường hợp chạy nhanh hơn hoặc cách cải thiện thuật toán. Phân tích nhạy theo đầu ra, dữ liệu và tham số bổ sung các biến có ý nghĩa với bài toán.

Ba hướng thường gặp là:

1. **Nhạy theo đầu ra (output-sensitive):** chi phí phụ thuộc cả kích thước đầu vào và lượng kết quả cần tạo ra.
2. **Nhạy theo dữ liệu hoặc từng trường hợp (input-sensitive, instance-sensitive):** chi phí phụ thuộc vào một đặc điểm cấu trúc đo được của đầu vào cụ thể.
3. **Nhạy theo tham số (parameterized):** chi phí được biểu diễn theo một tham số riêng, thường nhỏ hơn nhiều so với kích thước tổng thể.

Các hướng này có thể kết hợp với nhau. Chúng mô tả cấu trúc chi phí chi tiết hơn, nhưng không tự động thay thế bảo đảm xấu nhất, trung bình hoặc xác suất.

## 2. Phân tích nhạy theo đầu ra

Một thuật toán được gọi là nhạy theo đầu ra khi thời gian chạy được biểu diễn theo kích thước đầu vào và kích thước kết quả mà thuật toán phải tạo ra.

Giả sử \(n\) là kích thước đầu vào và \(k\) là số phần tử đầu ra hoặc số kết quả được báo cáo. Một cận có thể có dạng:

\[
T(n,k)=O(f(n)+k)
\]

hoặc:

\[
T(n,k)=O(f(n)+k\log n).
\]

Thành phần \(f(n)\) thường mô tả chi phí chuẩn bị hoặc tìm vùng kết quả; thành phần chứa \(k\) mô tả công việc xử lý hoặc xuất từng kết quả.

### Vì sao phải tính chi phí xuất kết quả?

Nếu thuật toán phải ghi ra \(k\) phần tử riêng biệt, chỉ riêng việc tạo đầu ra đã cần ít nhất \(\Omega(k)\) thao tác trong mô hình mà mỗi phần tử phải được ghi ít nhất một lần.

Vì vậy, cận \(O(\log n)\) cho bài toán báo cáo \(k\) kết quả thường không phải cận thời gian tổng thể nếu \(k\) có thể lớn. Cận đó có thể chỉ mô tả thời gian tìm vị trí bắt đầu; thời gian liệt kê kết quả phải được cộng thêm.

Đây là lý do phân tích output-sensitive phù hợp với các bài toán liệt kê, tìm kiếm vùng, hình học tính toán và truy vấn cơ sở dữ liệu.

### Ví dụ: báo cáo các phần tử thỏa điều kiện

Giả sử một mảng đã được sắp xếp có \(n\) phần tử. Ta cần báo cáo tất cả phần tử nằm trong đoạn giá trị \([L,R]\). Gọi \(k\) là số phần tử nằm trong đoạn.

Có thể dùng tìm kiếm nhị phân để tìm vị trí đầu tiên không nhỏ hơn \(L\), rồi tìm vị trí đầu tiên lớn hơn \(R\). Hai lần tìm kiếm mất \(O(\log n)\). Sau đó ta duyệt và xuất \(k\) phần tử.

Tổng thời gian là:

\[
T(n,k)=O(\log n+k).
\]

Nếu không có phần tử nào phù hợp, \(k=0\), thuật toán chỉ cần \(O(\log n)\) để xác định khoảng trống. Nếu gần như toàn bộ mảng phù hợp, \(k=\Theta(n)\), chi phí xuất kết quả chi phối và tổng thời gian là \(O(n)\).

~~~text
REPORT-RANGE(A, L, R):
    left = lower_bound(A, L)
    right = upper_bound(A, R)

    for i = left to right - 1:
        output A[i]
~~~

Giả định mảng đã được sắp xếp và hai thao tác tìm biên chạy trong \(O(\log n)\). Nếu cần sắp xếp mảng trước truy vấn, phải cộng cả chi phí tiền xử lý vào tổng chi phí vòng đời sử dụng dữ liệu.

## 3. Ví dụ hình học: bao lồi và số đỉnh đầu ra

Cho \(n\) điểm trên mặt phẳng, bài toán bao lồi (convex hull) yêu cầu tìm đa giác lồi nhỏ nhất chứa tất cả các điểm. Gọi \(h\) là số điểm được trả về trên biên bao lồi, tức kích thước đầu ra theo quy ước của thuật toán.

Một số thuật toán bao lồi có cận:

\[
O(n\log h).
\]

Cận này nhạy theo số đỉnh đầu ra \(h\), thay vì luôn biểu diễn chi phí bằng \(O(n\log n)\).

Với quy ước xử lý điểm trùng và trường hợp suy biến phù hợp, \(h\) không vượt quá \(n\). Khi chỉ có ít điểm nằm trên biên, \(h\) nhỏ và cận \(O(n\log h)\) có thể thấp hơn \(O(n\log n)\). Khi tất cả hoặc gần như tất cả điểm nằm trên biên, \(h\) có thể gần \(n\), và lợi thế giảm đi.

Cần chú ý định nghĩa đầu ra trong trường hợp suy biến: nhiều điểm có thể thẳng hàng, trùng nhau hoặc nằm trên cùng một đoạn biên. Thuật toán phải quy định có trả về tất cả điểm biên hay chỉ các đỉnh cực biên. Giá trị \(h\) và cận chi phí phụ thuộc vào quy ước đó.

Cận \(O(n\log n)\) vẫn là một cận trên tổng quát vì \(h\leq n\). Nhưng \(O(n\log h)\) giải thích tốt hơn lợi ích khi đầu ra nhỏ. Nếu \(h=n\), hai biểu thức có cùng bậc. Giá trị của phân tích nhạy đầu ra là giữ lại một đại lượng có ý nghĩa với cấu trúc bài toán.

## 4. Cận dưới phụ thuộc kích thước đầu ra

Trong bài toán báo cáo kết quả, chi phí xuất dữ liệu đặt ra một cận dưới tự nhiên.

Nếu đầu ra gồm \(k\) phần tử tách biệt và mỗi phần tử phải được ghi ra, thuật toán cần ít nhất \(\Omega(k)\) thao tác xuất. Do đó, thuật toán có thời gian \(O(f(n)+k)\) có thể gần tối ưu nếu phần tìm kiếm \(f(n)\) cũng đạt cận dưới thích hợp.

Cần phân biệt:

- **Chi phí tìm kết quả:** xác định kết quả nào thỏa điều kiện.
- **Chi phí tạo kết quả:** tính nội dung của từng kết quả.
- **Chi phí xuất kết quả:** chuyển kết quả đến nơi nhận, chẳng hạn bộ đệm, tệp hoặc mạng.

Trong một số hệ thống, xuất một phần tử không có chi phí hằng số vì kích thước biểu diễn của phần tử có thể khác nhau. Khi đó, nên dùng tổng số byte đầu ra \(B\) thay vì chỉ dùng số phần tử \(k\). Trong mô hình xuất tuần tự, cận dưới có thể là \(\Omega(B)\) thao tác ghi byte.

## 5. Phân tích nhạy theo cấu trúc của dữ liệu

Hai đầu vào có cùng kích thước có thể khác nhau về một đại lượng cấu trúc. Nếu thuật toán khai thác được đại lượng đó, thời gian có thể được mô tả bằng:

\[
T(x)=O(f(n,s(x))),
\]

trong đó \(x\) là đầu vào cụ thể, \(n\) là kích thước và \(s(x)\) là một thước đo cấu trúc.

Khác với phân tích trung bình, \(s(x)\) là giá trị đo trực tiếp trên đầu vào đang xét. Ta không cần giả định đầu vào được lấy ngẫu nhiên từ một phân phối.

### Ví dụ: sắp xếp chèn và số nghịch thế

Với dãy \(A\) có \(n\) phần tử, số nghịch thế là:

\[
I(A)=
\left|\{(i,j):i<j,\ A[i]>A[j]\}\right|.
\]

Mỗi nghịch thế là một cặp phần tử đứng sai thứ tự tương đối. Sắp xếp chèn dịch các phần tử lớn hơn khóa hiện tại để đưa khóa vào vị trí đúng. Trong cách cài đặt chuẩn, số lần dịch chuyển liên hệ trực tiếp với số nghịch thế.

Thời gian có dạng:

\[
T(A)=\Theta(n+I(A)).
\]

- Nếu dãy đã tăng dần, \(I(A)=0\), thời gian là \(\Theta(n)\).
- Nếu dãy giảm dần và các phần tử phân biệt, \(I(A)=n(n-1)/2\), thời gian là \(\Theta(n^2)\).
- Nếu dãy gần tăng dần, \(I(A)\) nhỏ hơn nhiều so với \(n^2\), nên thuật toán có thể chạy nhanh.

Ví dụ, dãy [1, 2, 4, 3, 5] chỉ có một nghịch thế là cặp (4, 3). Dãy [5, 4, 3, 2, 1] có 10 nghịch thế. Cả hai đều có 5 phần tử, nhưng lượng dịch chuyển cần thiết khác nhau.

Số nghịch thế là một thước đo độ lộn xộn của đầu vào. Nó mô tả chính xác hơn hành vi của thuật toán thích ứng với dữ liệu gần có thứ tự.

### Ví dụ: đồ thị thưa và đồ thị dày

Một đồ thị có \(V\) đỉnh và \(E\) cạnh. Nếu lưu bằng danh sách kề, duyệt BFS hoặc DFS có thời gian:

\[
O(V+E).
\]

Chỉ ghi \(O(V^2)\) sẽ bỏ qua khác biệt giữa đồ thị thưa và đồ thị dày.

- Đồ thị thưa có \(E=O(V)\), nên duyệt có thời gian \(O(V)\).
- Đồ thị dày có \(E=\Theta(V^2)\), nên thời gian là \(O(V^2)\).

Ở đây \(E\) là một đại lượng cấu trúc của dữ liệu. Cận \(O(V+E)\) nhạy theo mật độ cạnh và mô tả lượng dữ liệu mà thuật toán phải duyệt.

Nếu dùng ma trận kề, việc duyệt các láng giềng của một đỉnh có thể cần quét \(V\) vị trí, dẫn đến tổng thời gian \(O(V^2)\). Vì vậy, cận còn phụ thuộc cách biểu diễn dữ liệu, không chỉ cấu trúc đồ thị.

## 6. Phân tích nhạy theo tham số

Trong phân tích tham số (parameterized analysis), ta biểu diễn thời gian theo kích thước tổng thể \(n\) và một tham số \(k\) phản ánh đặc điểm riêng của bài toán.

Ví dụ:

- \(k\) là số phần tử cần chọn.
- \(k\) là số đỉnh cần xóa để thỏa một tính chất.
- \(k\) là số màu cần dùng.
- \(k\) là độ rộng cây hoặc một thước đo cấu trúc đồ thị.
- \(k\) là số lỗi hoặc số ngoại lệ được phép.

Mục tiêu là xác định liệu bài toán có thể giải hiệu quả khi \(k\) nhỏ, ngay cả khi \(n\) lớn hay không.

### Thuật toán FPT

Một thuật toán fixed-parameter tractable (FPT) có thời gian:

\[
T(n,k)=f(k)\,n^c,
\]

trong đó \(f\) là một hàm chỉ phụ thuộc vào \(k\), còn \(c\) là hằng số không phụ thuộc vào \(k\).

Ví dụ:

\[
T(n,k)=2^k n^3.
\]

Với \(k\) nhỏ, phần \(2^k\) có thể chấp nhận được và phần phụ thuộc vào \(n\) vẫn là đa thức bậc cố định.

FPT không có nghĩa thuật toán nhanh với mọi giá trị \(k\). Nếu \(k\) tăng cùng \(n\), \(2^k\) vẫn có thể rất lớn. Bảo đảm FPT nói rằng khi tham số nhỏ, độ phức tạp có cấu trúc thuận lợi.

### Thuật toán XP

Một thuật toán thuộc lớp XP nếu với mỗi giá trị cố định của \(k\), thời gian là đa thức theo \(n\), nhưng số mũ có thể phụ thuộc vào \(k\):

\[
T(n,k)=n^{f(k)}.
\]

Ví dụ:

\[
T(n,k)=n^{k+2}.
\]

Với \(k\) cố định, đây là đa thức theo \(n\). Nhưng khi \(k\) tăng, số mũ tăng theo \(k\), nên thuật toán không có dạng FPT nói chung.

| Lớp | Dạng thời gian điển hình | Ý nghĩa |
|---|---|---|
| FPT | \(f(k)n^c\) | Số mũ của \(n\) cố định |
| XP | \(n^{f(k)}\) | Số mũ của \(n\) phụ thuộc \(k\) |

FPT là bảo đảm mạnh hơn XP. Mọi thuật toán FPT đều thuộc XP, nhưng không phải mọi thuật toán XP đều là FPT.

### Ví dụ trực quan về tham số nhỏ

Giả sử cần tìm một tập đỉnh có tối đa \(k\) đỉnh sao cho xóa tập đó làm đồ thị thỏa một tính chất. Một thuật toán vét cạn thử mọi tập gồm tối đa \(k\) đỉnh có thể xem xét khoảng:

\[
\sum_{i=0}^{k}\binom{V}{i}
\]

ứng viên. Với \(k\) nhỏ, số ứng viên có thể được giới hạn bởi một biểu thức đa thức bậc phụ thuộc \(k\), nhưng cách vét cạn trực tiếp thường có dạng XP. Một thuật toán FPT cần cấu trúc hoặc kỹ thuật bổ sung để tách phần phụ thuộc \(k\) thành \(f(k)\) và giữ số mũ của \(V\) cố định.

Điểm quan trọng là phải chỉ rõ tham số đang đo điều gì. Một kết quả FPT theo \(k\) không tự động là FPT theo một tham số khác.

## 7. Phân biệt nhạy theo đầu vào với phân tích trung bình

Một thuật toán có thể chạy nhanh trên một số đầu vào vì cấu trúc của chúng đơn giản. Điều này khác với việc thuật toán có thời gian trung bình thấp dưới một phân phối xác suất.

### Phân tích nhạy theo từng đầu vào

Ta biểu diễn chi phí bằng một đặc điểm \(s(x)\) của chính đầu vào:

\[
T(x)=O(f(n,s(x))).
\]

Ví dụ, thời gian sắp xếp chèn là \(\Theta(n+I(x))\), với \(I(x)\) là số nghịch thế của dãy đang xử lý.

Không cần giả định xác suất nào cho dãy. Với mỗi dãy cụ thể, ta có thể tính hoặc chặn số nghịch thế và suy ra cận tương ứng.

### Phân tích trung bình

Phân tích trung bình yêu cầu một phân phối xác suất \(D_n\) trên các đầu vào kích thước \(n\):

\[
T_{\mathrm{avg}}(n)
=
\mathbb E_{x\sim D_n}[T(x)].
\]

Giá trị trung bình phụ thuộc vào cách đầu vào được chọn. Nếu phân phối thay đổi, kết quả kỳ vọng có thể thay đổi.

Ví dụ, nếu giả định mọi hoán vị của \(n\) phần tử đều có xác suất như nhau, số nghịch thế kỳ vọng là:

\[
\mathbb E[I(A)]=\frac{n(n-1)}{4}.
\]

Khi đó, từ cận \(T(A)=\Theta(n+I(A))\), thời gian trung bình của sắp xếp chèn trên hoán vị ngẫu nhiên là \(\Theta(n^2)\).

Nhưng với các đầu vào gần tăng dần có ít nghịch thế, phân tích nhạy theo đầu vào cho cận thấp hơn. Hai kết quả không mâu thuẫn: một kết quả mô tả từng trường hợp theo cấu trúc, kết quả kia lấy kỳ vọng theo một phân phối.

### Bảng phân biệt

| Loại phân tích | Đại lượng bổ sung | Câu hỏi được trả lời |
|---|---|---|
| Xấu nhất theo \(n\) | Chỉ kích thước \(n\) | Đầu vào nào cũng không vượt quá cận nào? |
| Nhạy theo đầu vào | Đặc điểm \(s(x)\) | Trường hợp có cấu trúc này tốn bao nhiêu? |
| Trung bình | Phân phối \(D_n\) | Chi phí kỳ vọng dưới cách chọn đầu vào đã nêu là bao nhiêu? |
| Xác suất cao | Ngẫu nhiên và ngưỡng xác suất | Với xác suất nào chi phí không vượt ngưỡng? |
| Tham số hóa | Tham số \(k\) | Khi \(k\) nhỏ, chi phí phụ thuộc \(n,k\) ra sao? |

Một thuật toán có thể đồng thời có cận xấu nhất, cận nhạy theo đầu vào và cận trung bình. Cần ghi rõ mỗi cận đang mô tả điều gì.

## 8. Kết hợp nhiều đại lượng trong cùng một cận

Trong ứng dụng thực tế, thời gian có thể phụ thuộc đồng thời vào kích thước đầu vào, đầu ra, cấu trúc và tham số:

\[
T(n,k,h,s).
\]

Ví dụ, một truy vấn trên đồ thị có thể phụ thuộc vào:

- \(V\): số đỉnh.
- \(E\): số cạnh.
- \(k\): số kết quả được báo cáo.
- \(s\): một tham số cấu trúc như độ rộng cây.

Một cận tổng quát có thể là:

\[
T(V,E,k)=O(V+E+k).
\]

Hoặc trong một thuật toán khác:

\[
T(n,k)=O(2^k n^3).
\]

Không nên gộp các tham số thành một biến duy nhất nếu điều đó làm mất thông tin hữu ích. Ví dụ, viết \(O(n^2)\) cho một thuật toán đồ thị có thể che khuất việc đồ thị thưa chỉ có \(O(V)\) cạnh.

### Xác định đại lượng nào thật sự độc lập

Các tham số đôi khi có quan hệ ràng buộc. Với đồ thị đơn vô hướng:

\[
0\leq E\leq \frac{V(V-1)}{2}.
\]

Do đó, \(V\) và \(E\) không hoàn toàn độc lập. Tuy nhiên, \(E\) vẫn có thể thay đổi từ 0 đến bậc \(V^2\), nên giữ \(E\) trong biểu thức \(O(V+E)\) vẫn mang thông tin quan trọng.

Với đầu ra gồm \(k\) phần tử lấy từ \(n\) phần tử đầu vào, ta thường có \(0\leq k\leq n\). Nhưng nếu mỗi phần tử đầu ra là một cặp hoặc một cấu hình, \(k\) có thể lớn hơn \(n\), chẳng hạn số cặp có thể là \(\Theta(n^2)\). Vì vậy, cần xác định chính xác đầu ra được đếm là gì.

### Không cộng hai lần cùng một công việc

Nếu thuật toán duyệt đầu vào một lần và xuất mỗi phần tử được chọn ngay trong lúc duyệt, cận có thể là \(O(n+k)\). Vì \(k\leq n\), cận này cũng là \(O(n)\), nhưng dạng \(O(n+k)\) cho biết rõ phần xuất kết quả.

Nếu việc xuất kết quả đã nằm trong một vòng lặp duyệt \(n\) phần tử, không nên cộng thêm \(k\) một cách máy móc nếu thao tác xuất không tạo thêm một lượt riêng. Hãy xây dựng biểu thức từ các bước thực thi thực tế.

## 9. Bảo đảm thời gian và bộ nhớ có thể nhạy theo các đại lượng khác nhau

Một thuật toán có thể có thời gian nhạy theo đầu ra nhưng bộ nhớ phụ lại không phụ thuộc vào toàn bộ đầu ra nếu nó xuất kết quả theo luồng.

Ví dụ, thuật toán duyệt một cấu trúc và ghi từng kết quả ra tệp có thể dùng:

\[
T(n,k)=O(f(n)+k)
\]

và bộ nhớ phụ:

\[
S(n)=O(1)
\]

hoặc \(O(d)\) cho một trạng thái nhỏ, tùy cấu trúc thuật toán.

Ngược lại, nếu thuật toán giữ toàn bộ \(k\) kết quả trong một danh sách trước khi trả về, bộ nhớ đầu ra hoặc bộ nhớ phụ có thể là \(O(k)\).

Cần phân biệt:

- **Bộ nhớ phụ:** vùng nhớ thuật toán dùng ngoài dữ liệu đầu vào và đầu ra, theo quy ước đo đã nêu.
- **Bộ nhớ đầu ra:** vùng nhớ cần để lưu kết quả.
- **Bộ nhớ đỉnh (peak memory):** lượng bộ nhớ tối đa cùng tồn tại trong quá trình chạy.

Một cận thời gian \(O(n+k)\) không tự động cho biết cận bộ nhớ. Mỗi tài nguyên cần được phân tích riêng, và nếu đầu ra lớn thì phải nói rõ có tính bộ nhớ đầu ra hay không.

## 10. Cách xây dựng một phân tích nhạy đúng

Khi muốn mô tả thuật toán bằng nhiều đại lượng, hãy làm theo quy trình:

1. **Xác định đầu vào:** kích thước tổng thể được đo bằng gì?
2. **Xác định đầu ra:** số kết quả, số byte hoặc số cấu hình cần tạo là bao nhiêu?
3. **Chọn thước đo cấu trúc:** số nghịch thế, số cạnh, số giá trị phân biệt, độ sâu, độ rộng hoặc đại lượng khác.
4. **Chọn tham số:** tham số nào có thể nhỏ trong ứng dụng và có ý nghĩa lý thuyết?
5. **Đếm từng giai đoạn:** tiền xử lý, tìm kiếm, xử lý, tạo kết quả và xuất kết quả.
6. **Xác định loại bảo đảm:** xấu nhất, trung bình, xác suất cao, khấu hao hay cận theo từng đầu vào?
7. **Phân tích tài nguyên riêng:** thời gian, bộ nhớ, I/O và giao tiếp.
8. **Kiểm tra quan hệ giữa các biến:** có biến nào bị chặn bởi biến khác không?
9. **Nêu giả định:** cấu trúc dữ liệu, thứ tự đầu vào, phân phối xác suất hoặc điều kiện đặc biệt.
10. **So sánh với cận xấu nhất:** xác định phần cải thiện đến từ cấu trúc dữ liệu nào và khi nào lợi thế biến mất.

### Ví dụ tổng hợp: truy vấn trên đồ thị

Giả sử đồ thị được lưu bằng danh sách kề, và ta cần duyệt từ một đỉnh nguồn rồi xuất danh sách các đỉnh được thăm. Gọi:

- \(V_r\) là số đỉnh thực sự được thăm.
- \(E_r\) là số cạnh được xét trong phần đồ thị đạt tới.
- \(k\) là số đỉnh được xuất.

Thời gian có thể mô tả là:

\[
T=O(V_r+E_r+k).
\]

Nếu mỗi đỉnh được thăm đúng một lần và xuất một lần, \(k=V_r\), nên:

\[
T=O(V_r+E_r).
\]

Cận này nhạy theo phần đồ thị có thể tiếp cận từ nguồn, thay vì luôn dùng toàn bộ \(V\) và \(E\). Nếu đồ thị liên thông, \(V_r=V\) và \(E_r=E\), ta thu được cận quen thuộc \(O(V+E)\).

Ví dụ này cho thấy việc chọn đại lượng phù hợp có thể mô tả chính xác phần dữ liệu mà thuật toán thật sự xử lý.

## 11. Giới hạn và cách trình bày các cận nhạy

Một cận nhạy theo đầu ra hoặc dữ liệu chỉ hữu ích khi đại lượng bổ sung có thể được xác định, tính toán hoặc chặn bằng thông tin sẵn có.

Có một số giới hạn cần lưu ý:

- Tính chính xác tham số cấu trúc có thể tốn thời gian bằng hoặc lớn hơn chính thuật toán.
- Đại lượng đầu ra \(k\) có thể chỉ biết sau khi chạy; cận vẫn có giá trị phân tích nhưng không nhất thiết dùng được để dự đoán chính xác trước khi chạy.
- Một thuật toán có thể nhạy theo \(k\) nhưng cận xấu nhất theo \(n\) vẫn lớn.
- Phân tích tham số không loại bỏ sự phụ thuộc hàm mũ nếu tham số tăng lớn.
- Cận nhạy theo dữ liệu không đảm bảo dữ liệu thực tế luôn có cấu trúc thuận lợi.
- Nếu tham số được chọn không phản ánh công việc thực tế, biểu thức có thể phức tạp nhưng ít giá trị giải thích.

Khi viết báo cáo, nên nêu cả dạng cận nhạy và cận xấu nhất nếu chúng phục vụ hai mục đích khác nhau. Ví dụ:

\[
T(A)=\Theta(n+I(A)),
\qquad
T_{\mathrm{worst}}(n)=\Theta(n^2).
\]

Cách viết này cho biết sắp xếp chèn thích ứng với số nghịch thế của từng dãy, đồng thời vẫn cho biết giới hạn xấu nhất theo \(n\).

## 12. Những lỗi thường gặp

- **Chỉ ghi \(O(n)\) cho bài toán phải xuất \(k\) kết quả mà không giải thích quan hệ giữa \(k\) và \(n\).** Có thể cần cận \(O(f(n)+k)\) hoặc cận theo số byte đầu ra.
- **Nhầm cận nhạy theo đầu vào với cận trung bình.** Đại lượng cấu trúc của một trường hợp không phải phân phối xác suất.
- **Bỏ qua tiền xử lý.** Chỉ mục hoặc cấu trúc hỗ trợ truy vấn nhanh có thể cần chi phí xây dựng và cập nhật.
- **Chọn tham số nhưng không định nghĩa.** Phải nói rõ \(k\) đếm gì và thuộc miền nào.
- **Cho rằng FPT đồng nghĩa với đa thức cho mọi \(k\).** Hàm \(f(k)\) có thể tăng rất nhanh.
- **Nhầm XP với FPT.** XP cho phép số mũ của \(n\) phụ thuộc \(k\), còn FPT giữ số mũ của \(n\) cố định.
- **Không phân tích bộ nhớ riêng.** Thuật toán xuất kết quả theo luồng và thuật toán lưu toàn bộ kết quả có mức dùng bộ nhớ khác nhau.
- **Cộng trùng chi phí.** Nếu xuất kết quả đã nằm trong vòng lặp xử lý, cần đếm đúng số thao tác thực tế.
- **Không nêu giả định về cấu trúc.** Cận phụ thuộc số cạnh, số nghịch thế hoặc độ rộng cây chỉ có ý nghĩa khi đại lượng được định nghĩa rõ.

## 13. Tự kiểm tra

### Câu 1

Một mảng đã sắp xếp có \(n\) phần tử. Cần báo cáo \(k\) phần tử nằm trong một khoảng giá trị. Nếu dùng hai lần tìm kiếm nhị phân rồi xuất kết quả, thời gian là bao nhiêu?

**Đáp án:** \(O(\log n+k)\). Hai lần tìm kiếm nhị phân mất \(O(\log n)\); xuất \(k\) phần tử mất \(O(k)\).

### Câu 2

Vì sao cận \(\Theta(n+I(A))\) mô tả sắp xếp chèn tốt hơn chỉ ghi \(O(n^2)\)?

**Đáp án:** \(I(A)\) là số nghịch thế của chính đầu vào. Cận cho biết dãy gần tăng dần có ít nghịch thế nên xử lý nhanh, trong khi cận \(O(n^2)\) chỉ mô tả trường hợp xấu nhất theo kích thước.

### Câu 3

Phân tích nhạy theo đầu vào khác phân tích trung bình ở điểm nào?

**Đáp án:** Phân tích nhạy biểu diễn chi phí theo đặc điểm đo được của một đầu vào cụ thể. Phân tích trung bình lấy kỳ vọng theo một phân phối xác suất đã nêu.

### Câu 4

Thời gian \(T(n,k)=2^k n^3\) có dạng FPT theo \(k\) không?

**Đáp án:** Có. Nó có dạng \(f(k)n^c\) với \(f(k)=2^k\) và \(c=3\) cố định. Thuật toán thuận lợi khi \(k\) nhỏ, nhưng vẫn có thể rất chậm khi \(k\) lớn.

### Câu 5

Một thuật toán xuất \(k\) kết quả nhưng giữ tất cả trong bộ nhớ trước khi trả về. Bộ nhớ có thể phụ thuộc vào đại lượng nào?

**Đáp án:** Bộ nhớ cần ít nhất đủ chứa biểu diễn của các kết quả được giữ lại; nếu mỗi kết quả có kích thước hằng số, thành phần bộ nhớ đầu ra là \(O(k)\). Nếu xuất theo luồng, bộ nhớ phụ có thể nhỏ hơn.

## Kết luận

Phân tích nhạy theo đầu ra, cấu trúc dữ liệu và tham số giúp mô tả chi phí sát với công việc thực tế hơn một hàm chỉ phụ thuộc vào kích thước tổng thể. Kích thước đầu ra giải thích chi phí báo cáo kết quả; các đại lượng như số nghịch thế hoặc số cạnh phản ánh cấu trúc của từng đầu vào; tham số hóa cho biết thuật toán hoạt động ra sao khi một đặc điểm riêng nhỏ. Những cận này cần được đặt cạnh bảo đảm xấu nhất, trung bình hoặc xác suất, đồng thời phải phân tích riêng thời gian, bộ nhớ và I/O. Khi định nghĩa rõ mọi đại lượng và giả định, ta có thể hiểu chính xác thuật toán hiệu quả trong trường hợp nào và giới hạn của lợi thế đó.
