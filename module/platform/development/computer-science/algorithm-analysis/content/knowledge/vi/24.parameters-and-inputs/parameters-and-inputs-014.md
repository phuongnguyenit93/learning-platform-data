# So sánh bảo đảm tổng quát với bảo đảm có điều kiện về dữ liệu

Một cận thời gian như \(O(n\log n)\) thường được hiểu là bảo đảm áp dụng cho mọi đầu vào hợp lệ có kích thước \(n\). Nhưng dữ liệu thực tế không phải lúc nào cũng có cấu trúc tùy ý: dãy có thể gần như đã sắp xếp, đồ thị có thể thưa, số giá trị phân biệt có thể nhỏ, hoặc khóa truy vấn có thể tuân theo một phân phối nhất định. Khi khai thác những đặc điểm này, ta có thể chứng minh một cận tốt hơn cho nhóm đầu vào thỏa điều kiện.

Hai cách phát biểu cần được phân biệt. **Bảo đảm tổng quát** áp dụng cho toàn bộ miền đầu vào mà không cần giả định thêm về cấu trúc dữ liệu. **Bảo đảm có điều kiện về dữ liệu** chỉ áp dụng khi đầu vào thỏa một thuộc tính, tham số hoặc mô hình phân phối đã nêu rõ. Bảo đảm có điều kiện có thể mô tả thời gian theo số nghịch thế, số cạnh, số đoạn tăng, số giá trị phân biệt hoặc một đặc trưng khác của dữ liệu.

Điều kiện càng cụ thể thì cận có thể càng sát với trường hợp cần giải, nhưng kết luận cũng có phạm vi hẹp hơn. Một cận trung bình theo phân phối không có nghĩa mọi đầu vào đều chạy nhanh; một cận xác suất cao vẫn cho phép một số lần chạy chậm; và một thuộc tính dữ liệu chỉ có ích nếu ta biết hoặc có thể khai thác nó với chi phí hợp lý. Bài học này xây dựng cách phát biểu chính xác các loại bảo đảm, dùng sắp xếp, băm, tìm kiếm và đồ thị làm ví dụ, rồi đưa ra quy trình lựa chọn và báo cáo cận phù hợp.

## 1. Hai câu hỏi khác nhau khi phân tích thuật toán

Khi đánh giá một thuật toán, cần tách hai câu hỏi:

1. Thuật toán có đúng với mọi đầu vào hợp lệ không?
2. Thuật toán cần bao nhiêu thời gian và bộ nhớ trên từng loại đầu vào?

Một thuật toán có thể luôn đúng, nhưng thời gian chạy thay đổi rất lớn theo cấu trúc dữ liệu. Ngược lại, một cận thời gian đẹp dưới giả định nào đó không tự chứng minh thuật toán đúng nếu giả định đầu vào bị vi phạm.

Ví dụ, tìm kiếm nhị phân trả về kết quả đúng khi dãy đã được sắp xếp. Nếu dãy không được sắp xếp, điều kiện tiền đề của thuật toán không còn đúng. Trong phạm vi dãy đã sắp xếp, thời gian \(O(\log n)\) áp dụng cho mọi giá trị truy vấn, không cần giả định truy vấn phân bố đều.

Vì vậy, khi đọc một phát biểu về hiệu năng, hãy xác định:

- Miền đầu vào nào được xét?
- Thuộc tính dữ liệu nào được giả định?
- Cận áp dụng cho mọi đầu vào trong miền đó, cho trung bình hay với xác suất cao?
- Xác suất, nếu có, lấy theo phân phối đầu vào hay theo ngẫu nhiên nội tại của thuật toán?
- Chi phí kiểm tra, tạo hoặc duy trì điều kiện dữ liệu đã được tính chưa?

## 2. Bảo đảm tổng quát trong trường hợp xấu nhất

Gọi \(X_n\) là tập mọi đầu vào hợp lệ có kích thước \(n\), và \(T_A(x)\) là thời gian thuật toán \(A\) chạy trên đầu vào \(x\). Một bảo đảm tổng quát trong trường hợp xấu nhất có dạng:

\[
\boxed{\forall x\in X_n,\quad T_A(x)\le g(n).}
\]

Nói cách khác:

\[
\boxed{T_A^{\mathrm{worst}}(n)
=\max_{x\in X_n}T_A(x)=O(g(n)).}
\]

Không cần biết dữ liệu có gần sắp xếp, thưa hay phân bố đều. Chỉ cần đầu vào thuộc miền hợp lệ và có kích thước \(n\), cận đã nêu phải đúng.

### 2.1. Ý nghĩa thực tế

Bảo đảm worst-case hữu ích khi:

- Cần giới hạn thời gian tối đa cho mọi đầu vào được phép.
- Đầu vào có thể do người dùng hoặc đối thủ kiểm soát.
- Một trường hợp hiếm nhưng rất chậm vẫn gây hậu quả nghiêm trọng.
- Không có mô hình phân phối đầu vào đáng tin cậy.
- Cần so sánh thuật toán theo tiêu chuẩn độc lập với dữ liệu quan sát được.

Ví dụ, heapsort và mergesort có cận thời gian worst-case \(O(n\log n)\) trong mô hình so sánh chuẩn. Cận này vẫn đúng nếu dãy đầu vào được sắp xếp, đảo ngược hoặc có nhiều giá trị lặp, miễn là thuật toán được cài đặt đúng theo giả định của phân tích.

### 2.2. Worst-case không có nghĩa mọi đầu vào tốn đúng g(n)

Phát biểu \(O(g(n))\) là một cận trên. Nhiều đầu vào có thể chạy nhanh hơn đáng kể. Nó chỉ nói rằng không có đầu vào hợp lệ nào vượt quá bậc tăng trưởng đã nêu, bỏ qua các hằng số và ngưỡng tiệm cận.

Một thuật toán có cận worst-case \(O(n^2)\) vẫn có thể chạy \(O(n)\) trên dữ liệu thuận lợi. Để thể hiện điều đó, ta cần một phân tích chi tiết hơn theo thuộc tính dữ liệu.

## 3. Bảo đảm có điều kiện về thuộc tính dữ liệu

Giả sử \(\phi(x)\) là một thuộc tính hoặc tham số của đầu vào, chẳng hạn số nghịch thế trong một dãy, số cạnh của đồ thị hoặc số giá trị phân biệt. Một cận có điều kiện có thể được viết:

\[
\boxed{
\forall x\in X_n\text{ thỏa }C,\quad
T_A(x)\le h(n,\phi(x)),
}
\]

trong đó \(C\) mô tả điều kiện dữ liệu.

Ví dụ:

\[
T_A(x)=O(n+I(x)),
\]

với \(I(x)\) là số nghịch thế của dãy đầu vào. Cận này nói rằng thời gian tăng theo cả số phần tử và mức độ lộn xộn của dãy.

Một bảo đảm có điều kiện vẫn có thể là bảo đảm worst-case trong nhóm dữ liệu đã điều kiện hóa. Nó không nhất thiết là trung bình hoặc xác suất. Nếu bất đẳng thức đúng với mọi đầu vào có thuộc tính \(C\), ta có thể phát biểu:

\[
T_{A,C}^{\mathrm{worst}}(n)
=\max_{x\in X_n:C(x)}T_A(x)
=O\left(\max_{x\in X_n:C(x)}h(n,\phi(x))\right).
\]

### 3.1. Điều kiện phải được nêu rõ

Không nên viết “thuật toán nhanh trên dữ liệu thực tế” mà không mô tả dữ liệu thực tế có đặc điểm gì. Thay vào đó, hãy nêu thuộc tính có thể kiểm tra hoặc định nghĩa được:

- Số nghịch thế \(I\) không vượt quá một ngưỡng.
- Dãy có \(r\) đoạn đơn điệu tự nhiên.
- Đồ thị có \(m\) cạnh, với \(m=O(n)\).
- Có \(d\) giá trị phân biệt trong \(n\) bản ghi.
- Bậc lớn nhất của đồ thị là \(\Delta\).
- Treewidth của đồ thị không vượt quá \(t\).
- Khóa được lấy độc lập theo một phân phối đã xác định.

Mỗi điều kiện dẫn đến một phạm vi kết luận khác nhau. Chẳng hạn, \(m=O(n)\) là điều kiện đồ thị thưa; nó không có nghĩa mọi thuật toán trên đồ thị đều chạy tuyến tính.

## 4. Phân biệt cận theo tham số với giả định phân phối

Có hai cách phổ biến để mô tả dữ liệu.

**Tham số cấu trúc:** \(\phi(x)\) được xác định trực tiếp từ đầu vào cụ thể. Ví dụ số nghịch thế, số cạnh hoặc treewidth. Cận theo tham số có thể đúng cho từng đầu vào mà không cần xác suất.

**Mô hình phân phối:** đầu vào được giả định sinh theo một phân phối \(D_n\). Ta phân tích kỳ vọng hoặc xác suất theo phân phối đó. Kết quả phụ thuộc vào việc phân phối có phù hợp với dữ liệu thực tế hay không.

Hai cách này có thể kết hợp. Một thuật toán có thể có cận theo tham số \(k\), rồi ta phân tích phân phối của \(k\) để ước lượng hiệu năng trung bình. Tuy nhiên, không được chuyển một kết quả trung bình thành cận cho mọi đầu vào.

## 5. Bốn dạng bảo đảm thường gặp

| Dạng bảo đảm | Câu hỏi được trả lời | Ký hiệu điển hình |
|---|---|---|
| Worst-case tổng quát | Đầu vào hợp lệ khó nhất tốn bao nhiêu? | \(\max_x T(x)\) |
| Worst-case có điều kiện | Trong nhóm đầu vào thỏa \(C\), trường hợp khó nhất tốn bao nhiêu? | \(\max_{x:C(x)}T(x)\) |
| Average-case | Kỳ vọng thời gian theo phân phối đầu vào là bao nhiêu? | \(\mathbb{E}_{x\sim D}[T(x)]\) |
| High-probability | Xác suất vượt một ngưỡng thời gian là bao nhiêu? | \(P(T(x)>g(n,\delta))\le\delta\) |

Ngoài ra, **smoothed analysis** nghiên cứu kỳ vọng thời gian sau khi đầu vào bị nhiễu nhẹ theo một mô hình đã nêu. Mỗi loại bảo đảm trả lời một câu hỏi khác nhau và cần giữ nguyên điều kiện khi diễn giải kết quả.

## 6. Ví dụ: insertion sort và số nghịch thế

Insertion sort xây dựng một tiền tố đã sắp xếp. Ở bước \(i\), thuật toán lấy phần tử hiện tại và dịch các phần tử lớn hơn nó sang phải để chèn vào vị trí thích hợp.

Giả sử dãy có \(n\) phần tử. Một **nghịch thế** là một cặp chỉ số \(i<j\) nhưng \(A[i]>A[j]\). Gọi:

\[
I(A)=|\{(i,j):i<j,\ A[i]>A[j]\}|.
\]

Số nghịch thế đo mức độ dãy chưa được sắp xếp. Dãy tăng không giảm có \(I=0\); dãy giảm nghiêm ngặt gồm các phần tử phân biệt có:

\[
I=\frac{n(n-1)}2.
\]

### 6.1. Cận thời gian theo số nghịch thế

Trong insertion sort, mỗi lần dịch một phần tử lớn hơn khóa đang chèn tương ứng với một nghịch thế được loại bỏ khỏi tiền tố đang xử lý. Tổng số lần dịch qua toàn bộ thuật toán không vượt quá \(I(A)\).

Mỗi vòng lặp ngoài có thêm một số phép kiểm tra hằng số ngoài các lần dịch. Vì có \(n-1\) vòng:

\[
T_{\mathrm{insert}}(A)=O(n+I(A)).
\]

Nếu tính cả chi phí ghi và dịch phần tử, tổng số thao tác cũng bị chặn bởi cùng bậc này.

### 6.2. Cận tổng quát suy ra từ cận có điều kiện

Vì:

\[
0\le I(A)\le\frac{n(n-1)}2,
\]

ta suy ra:

\[
T_{\mathrm{insert}}(A)=O(n^2)
\]

cho mọi dãy. Đây là cận worst-case tổng quát của insertion sort.

Nhưng nếu đầu vào gần sắp xếp và \(I(A)=O(n)\), cận có điều kiện trở thành:

\[
T_{\mathrm{insert}}(A)=O(n).
\]

Hai kết quả không mâu thuẫn. Cận thứ nhất áp dụng cho mọi dãy; cận thứ hai áp dụng cho các dãy có số nghịch thế tuyến tính.

### 6.3. Ví dụ cụ thể

Xét ba dãy có cùng \(n=6\):

| Dãy | Số nghịch thế \(I\) | Cận \(O(n+I)\) |
|---|---:|---:|
| \(1,2,3,4,5,6\) | 0 | \(O(n)\) |
| \(1,3,2,4,6,5\) | 2 | \(O(n)\) |
| \(6,5,4,3,2,1\) | 15 | \(O(n^2)\) |

Kích thước bằng nhau nhưng cấu trúc dữ liệu khác nhau dẫn đến chi phí khác nhau. Đây là ví dụ điển hình về thuật toán nhạy với đầu vào (input-sensitive algorithm).

## 7. Bảo đảm tổng quát và bảo đảm có điều kiện có thể cùng đúng

Một thuật toán có thể có nhiều cận:

\[
T(A)=O(n+I(A))
\]

và do \(I(A)=O(n^2)\):

\[
T(A)=O(n^2).
\]

Cận thứ nhất giàu thông tin hơn khi biết \(I(A)\). Cận thứ hai đơn giản hơn và áp dụng trực tiếp theo kích thước \(n\).

Khi báo cáo thuật toán, có thể nêu cả hai:

- Cận worst-case tổng quát: \(O(n^2)\).
- Cận nhạy dữ liệu: \(O(n+I)\).
- Hệ quả trên nhóm dãy gần sắp xếp: \(O(n)\) nếu \(I=O(n)\).

Không nên bỏ cận tổng quát chỉ vì cận có điều kiện tốt hơn. Nếu điều kiện không được bảo đảm, người đọc vẫn cần biết giới hạn trong trường hợp xấu nhất.

## 8. Ví dụ: đồ thị thưa và đồ thị dày

Với đồ thị \(G=(V,E)\), đặt:

\[
n=|V|,\qquad m=|E|.
\]

Thuật toán duyệt danh sách kề để thăm mọi đỉnh và cạnh thường chạy trong:

\[
O(n+m).
\]

Đây là cận theo hai đặc trưng cấu trúc. Với đồ thị thưa \(m=O(n)\), ta có:

\[
O(n+m)=O(n).
\]

Với đồ thị đơn vô hướng dày nhất:

\[
m\le\frac{n(n-1)}2=O(n^2),
\]

nên cận tổng quát theo \(n\) là \(O(n^2)\).

Nếu chỉ báo cáo \(O(n^2)\), ta bỏ qua lợi ích của đồ thị thưa. Nếu chỉ báo cáo \(O(n)\), ta sai trên đồ thị dày. Cận \(O(n+m)\) giữ thông tin về dữ liệu và bao quát cả hai trường hợp.

### 8.1. Khi nào điều kiện thưa có ích?

Một đồ thị được gọi là thưa trong một họ đầu vào nếu số cạnh tăng tuyến tính theo số đỉnh, chẳng hạn \(m\le cn\) với hằng số \(c\). Cận \(O(n+m)\) khi đó là tuyến tính.

Điều kiện “đồ thị thưa” phải gắn với một định nghĩa hoặc giả định cụ thể. Chỉ quan sát vài đồ thị có ít cạnh chưa đủ để chứng minh toàn bộ dữ liệu tương lai luôn thỏa \(m=O(n)\).

## 9. Ví dụ: hashing và giả định về phân phối

Bảng băm thường được mô tả là hỗ trợ tìm kiếm, chèn và xóa trong thời gian kỳ vọng \(O(1)\), nếu hệ số tải được giữ ở mức hằng số và hàm băm phân phối khóa đủ đều theo mô hình phân tích.

Giả sử có \(n\) khóa và \(M\) ô bảng. Hệ số tải:

\[
\alpha=\frac nM.
\]

Trong chaining, nếu các khóa được phân phối đều vào các ô, số khóa kỳ vọng trong danh sách tại ô được truy cập là \(O(\alpha)\). Nếu \(\alpha=O(1)\), thời gian tìm kiếm kỳ vọng là \(O(1)\) theo mô hình đơn giản.

### 9.1. Điều kiện ẩn trong phát biểu

Phát biểu “hash lookup là \(O(1)\)” thường bỏ qua các điều kiện quan trọng:

- Hệ số tải được giới hạn.
- Hàm băm có tính phân phối phù hợp với mô hình.
- Chi phí tính hàm băm là hằng số hoặc được tính riêng theo độ dài khóa.
- Cách chọn khóa hoặc cách đối thủ quan sát hàm băm không phá vỡ giả định độc lập cần thiết.

Nếu nhiều khóa va chạm vào cùng một ô, tìm kiếm trong chaining có thể mất \(O(n)\) trong trường hợp xấu nhất.

### 9.2. Ngẫu nhiên của hàm băm khác với phân phối đầu vào

Có hai nguồn ngẫu nhiên cần phân biệt:

1. Khóa đầu vào được lấy theo một phân phối \(D\).
2. Thuật toán chọn hàm băm ngẫu nhiên từ một họ hàm.

Một chứng minh kỳ vọng theo lựa chọn hàm băm cho một tập khóa cố định không giống với chứng minh kỳ vọng theo phân phối khóa. Phải nêu rõ kỳ vọng được lấy theo biến ngẫu nhiên nào.

## 10. Ví dụ: interpolation search và phân phối khóa

Interpolation search ước lượng vị trí của khóa dựa trên giá trị khóa ở hai đầu đoạn tìm kiếm. Với các khóa số được phân bố gần đều trên miền giá trị, ước lượng có thể đưa thuật toán gần vị trí cần tìm nhanh hơn tìm kiếm nhị phân trong mô hình lý tưởng.

Trong mô hình các khóa độc lập và phân bố đều trên một khoảng số, các phân tích chuẩn cho thời gian tìm kiếm kỳ vọng khoảng:

\[
O(\log\log n)
\]

trong những giả định thích hợp.

Tuy nhiên, nếu các khóa tập trung không đều hoặc có khoảng cách rất khác nhau, phép nội suy có thể liên tục chọn vị trí kém và thời gian worst-case có thể là:

\[
O(n).
\]

Tìm kiếm nhị phân vẫn có cận worst-case \(O(\log n)\) trên mảng đã sắp xếp mà không cần giả định phân phối giá trị khóa. Vì vậy:

- Interpolation search có thể tận dụng điều kiện phân phối để cải thiện kỳ vọng.
- Binary search có bảo đảm worst-case mạnh hơn và ít phụ thuộc mô hình dữ liệu.

Đây là đánh đổi giữa hiệu năng kỳ vọng dưới giả định và giới hạn cho mọi đầu vào.

## 11. Average-case: kỳ vọng theo phân phối đầu vào

Gọi \(D_n\) là một phân phối trên tập đầu vào kích thước \(n\). Thời gian trung bình theo mô hình này là:

\[
\boxed{
\mathbb{E}_{x\sim D_n}[T_A(x)]
=\sum_{x\in X_n}P_{D_n}(x)T_A(x).
}
\]

Với miền đầu vào lớn hoặc vô hạn, tổng được hiểu theo kỳ vọng tương ứng.

Average-case không có nghĩa là lấy thời gian trên một tập dữ liệu thử nghiệm rồi chia trung bình. Nó là một phát biểu toán học về phân phối \(D_n\). Muốn kết quả có ý nghĩa, phải xác định hoặc biện minh được mô hình phân phối.

### 11.1. Đầu vào hiếm nhưng rất chậm

Một thuật toán có thể chạy nhanh trên hầu hết đầu vào nhưng rất chậm trên một nhóm nhỏ. Nếu nhóm hiếm có xác suất đủ thấp, kỳ vọng vẫn có thể nhỏ.

Điều đó không xóa bỏ trường hợp xấu nhất. Nếu một ứng dụng không chấp nhận bất kỳ lần chạy quá chậm nào, average-case không đủ để bảo đảm yêu cầu.

### 11.2. Phân phối thay đổi thì kết luận có thể thay đổi

Nếu dữ liệu ban đầu được giả định phân bố đều nhưng hệ thống sau đó nhận dữ liệu do người dùng chọn có chủ đích, mô hình cũ có thể không còn phù hợp. Kết quả average-case cần được xem xét lại khi nguồn dữ liệu, hành vi người dùng hoặc quy trình tạo dữ liệu thay đổi.

## 12. High-probability: bảo đảm với xác suất cao

Một phát biểu high-probability thường có dạng:

\[
\boxed{
P(T_A(x,R)>g(n,\delta))\le\delta,
}
\]

trong đó \(R\) có thể là ngẫu nhiên nội tại của thuật toán, ngẫu nhiên của dữ liệu hoặc cả hai; \(\delta\) là xác suất thất bại mục tiêu.

Tương đương:

\[
P(T_A(x,R)\le g(n,\delta))\ge1-\delta.
\]

Phải nói rõ xác suất lấy theo nguồn ngẫu nhiên nào. Nếu đầu vào \(x\) được giữ cố định và chỉ thuật toán ngẫu nhiên, kết quả là bảo đảm theo \(R\). Nếu đầu vào được lấy từ \(D_n\), kết quả còn phụ thuộc mô hình dữ liệu.

### 12.1. “Với xác suất cao” cần có định lượng

Một phát biểu định tính “chạy nhanh với xác suất cao” chưa đủ để đánh giá. Cần nêu:

- Ngưỡng thời gian \(g(n,\delta)\).
- Xác suất lỗi \(\delta\).
- Cách \(\delta\) phụ thuộc \(n\), nếu có.
- Các giả định độc lập hoặc phân phối được dùng trong chứng minh.

Ví dụ, \(\delta=n^{-3}\) cho xác suất vượt ngưỡng giảm theo kích thước đầu vào. Một giá trị \(\delta=0.1\) là bảo đảm yếu hơn nếu ứng dụng yêu cầu độ tin cậy rất cao.

## 13. Smoothed analysis

Smoothed analysis nằm giữa worst-case và average-case. Thay vì giả định đầu vào hoàn toàn ngẫu nhiên, ta bắt đầu từ một đầu vào tùy ý \(x\), rồi thêm nhiễu nhỏ theo mô hình đã xác định. Ta phân tích kỳ vọng thời gian theo nhiễu:

\[
\mathbb{E}_{\eta}[T_A(x+\eta)].
\]

Một dạng phát biểu tổng quát là lấy supremum trên đầu vào gốc \(x\) của kỳ vọng sau nhiễu:

\[
\sup_x\mathbb{E}_{\eta}[T_A(x+\eta)].
\]

Mô hình nhiễu phải nêu rõ phân phối, biên độ và cách nhiễu tác động lên dữ liệu. Không thể nói một thuật toán có smoothed complexity tốt mà không định nghĩa phép nhiễu.

Smoothed analysis hữu ích khi đầu vào thực tế có thể không hoàn toàn ngẫu nhiên nhưng thường có sai số đo, nhiễu số học hoặc biến động nhỏ. Nó giúp giải thích vì sao một thuật toán có worst-case xấu vẫn có thể hoạt động tốt trên dữ liệu có nhiễu tự nhiên.

## 14. Bảng phân biệt các lượng từ

Điểm khác biệt sâu nhất giữa các bảo đảm là lượng từ và phép lấy kỳ vọng:

| Loại | Phát biểu | Phạm vi |
|---|---|---|
| Worst-case | \(\forall x\in X_n:T(x)\le g(n)\) | Mọi đầu vào hợp lệ |
| Worst-case có điều kiện | \(\forall x:C(x):T(x)\le h(n,\phi(x))\) | Mọi đầu vào thỏa điều kiện |
| Average-case | \(\mathbb{E}_{x\sim D_n}[T(x)]\le g(n)\) | Kỳ vọng theo phân phối |
| High-probability | \(P(T>g(n,\delta))\le\delta\) | Xác suất vượt ngưỡng |
| Smoothed | \(\sup_x\mathbb{E}_{\eta}[T(x+\eta)]\le g(n,\sigma)\) | Kỳ vọng theo nhiễu quanh đầu vào gốc |

Không được thay một dòng bằng dòng khác khi viết kết luận. Ví dụ, kỳ vọng \(O(n)\) không kéo theo thời gian \(O(n)\) cho mọi đầu vào.

## 15. Cận tổng quát và cận có điều kiện: cách kết hợp

Giả sử thuật toán \(A\) có:

\[
T_A(x)\le n^2
\]

cho mọi đầu vào, đồng thời:

\[
T_A(x)\le n+I(x)
\]

cho một thuộc tính dữ liệu cụ thể. Vì \(I(x)\le n(n-1)/2\), cận thứ hai cũng không vượt quá bậc \(n^2\).

Khi \(I(x)=O(n)\), ta có cận tuyến tính. Khi \(I(x)=\Theta(n^2)\), cận trở thành bậc \(n^2\). Cận có điều kiện giải thích sự thay đổi theo dữ liệu; cận tổng quát cho giới hạn chung.

Một cách báo cáo tốt là nêu cả:

1. Bảo đảm tổng quát.
2. Bảo đảm theo thuộc tính dữ liệu.
3. Miền dữ liệu mà thuộc tính thường xuất hiện.
4. Chi phí để biết hoặc khai thác thuộc tính.

## 16. Cận theo số giá trị phân biệt

Giả sử một tập dữ liệu có \(n\) bản ghi nhưng chỉ chứa \(d\) giá trị phân biệt, với \(d\le n\). Một số thuật toán có thể tận dụng \(d\) thay vì xử lý mọi giá trị như khác nhau.

Ví dụ, nếu miền giá trị là các số nguyên trong khoảng nhỏ \([0,U)\), ta có thể dùng counting sort với thời gian:

\[
O(n+U)
\]

và bộ nhớ:

\[
O(U).
\]

Nếu \(U=O(n)\), thời gian là \(O(n)\). Nhưng nếu \(U\) rất lớn so với \(n\), chi phí khởi tạo mảng đếm có thể không phù hợp.

Nếu chỉ có \(d\) giá trị phân biệt, ta có thể kết hợp nén tọa độ hoặc cấu trúc lưu số lần xuất hiện. Tuy nhiên, chi phí tìm và sắp xếp các giá trị phân biệt cần được tính. Không thể tự động thay \(n\) bằng \(d\) trong cận của mọi thuật toán.

## 17. Thuộc tính dữ liệu có thể cần chi phí để xác định

Một cận \(O(n+I)\) rất hữu ích nếu \(I\) là số nghịch thế, nhưng việc tính chính xác \(I\) trước khi sắp xếp cũng là một bài toán. Nếu phải chạy một thuật toán \(O(n\log n)\) chỉ để biết \(I\), rồi mới quyết định dùng insertion sort, tổng chi phí có thể mất lợi ích trên dãy gần sắp xếp.

Có ba tình huống:

1. **Thuộc tính đã biết từ hợp đồng dữ liệu:** ví dụ nguồn dữ liệu bảo đảm đã được sắp xếp từng phần.
2. **Thuộc tính có thể ước lượng rẻ:** lấy mẫu hoặc kiểm tra một số vị trí có thể gợi ý cấu trúc, nhưng ước lượng không phải chứng minh chính xác.
3. **Thuộc tính chỉ biết sau khi xử lý:** thuật toán có thể tự thích nghi và chi phí được phân tích trực tiếp theo thuộc tính mà không cần tính nó trước.

Một thuật toán thích nghi tốt thường không cần biết chính xác tham số trước khi chạy. Nó thực hiện các thao tác có chi phí tỷ lệ với mức độ khó thực tế, như insertion sort thực hiện số lần dịch tỷ lệ với nghịch thế.

## 18. Điều kiện dữ liệu có thể bị phá vỡ

Một bảo đảm có điều kiện chỉ có giá trị nếu điều kiện được duy trì. Ví dụ:

- Hệ thống nhận dữ liệu đã sắp xếp nhưng một bước cập nhật làm thứ tự bị phá vỡ.
- Đồ thị được giả định thưa nhưng một tác vụ nhập dữ liệu bổ sung rất nhiều cạnh.
- Hàm băm được phân tích dưới giả định khóa không do đối thủ thích nghi lựa chọn, nhưng hệ thống công khai seed và cho phép truy vấn thăm dò.
- Phân phối truy vấn thay đổi theo mùa hoặc theo hành vi người dùng.

Trong thiết kế hệ thống, cần có cách kiểm tra hoặc giám sát điều kiện. Nếu điều kiện bị vi phạm, hệ thống phải có phương án dự phòng với bảo đảm phù hợp, chẳng hạn chuyển sang thuật toán worst-case mạnh hơn.

## 19. Đối thủ và dữ liệu do người dùng kiểm soát

Một mô hình dữ liệu tự nhiên có thể không phù hợp khi người dùng có động cơ chọn đầu vào để làm chậm hệ thống. Khi đó, phân tích worst-case hoặc mô hình đối thủ thích nghi quan trọng hơn.

Ví dụ, bảng băm có thời gian kỳ vọng tốt dưới một họ hàm băm ngẫu nhiên và một mô hình khóa nhất định. Nếu kẻ tấn công có thể tạo nhiều khóa va chạm, hiệu năng có thể suy giảm mạnh. Các biện pháp như hàm băm có khóa bí mật, giới hạn tải, đổi cấu trúc hoặc phát hiện va chạm có thể giảm rủi ro.

Khi dùng average-case trong một dịch vụ công khai, cần hỏi:

- Ai tạo dữ liệu?
- Người tạo có biết thuật toán hoặc seed không?
- Có thể gửi nhiều truy vấn để suy ra cấu trúc nội bộ không?
- Có giới hạn kích thước và tần suất đầu vào không?
- Hệ thống có đường đi worst-case để bảo vệ tài nguyên không?

## 20. Bảo đảm thời gian và bộ nhớ phải được tách riêng

Một thuật toán có thể có thời gian có điều kiện tốt nhưng bộ nhớ không cải thiện tương ứng. Ví dụ, counting sort chạy \(O(n+U)\) thời gian nhưng cần \(O(U)\) bộ nhớ phụ. Nếu miền giá trị \(U\) lớn, bộ nhớ có thể là nút thắt dù thời gian vẫn được chấp nhận.

Với thuật toán có tham số \(k\), cận thời gian có thể là:

\[
T(N,k)=O(f(k)N^c),
\]

trong khi bộ nhớ là:

\[
S(N,k)=O(g(k)N^d).
\]

Phải báo cáo hai đại lượng riêng. Không thể suy ra bộ nhớ nhỏ chỉ từ thời gian chạy tốt.

Tương tự, một cận I/O có thể khác cận CPU. Nếu dữ liệu lớn hơn bộ nhớ chính, số lần đọc/ghi khối có thể chi phối thời gian. Điều kiện dữ liệu như số bản ghi, thứ tự vật lý, kích thước khối và mức độ tuần tự của truy cập cần được mô tả riêng.

## 21. Cận theo dữ liệu và chi phí thực nghiệm

Thử nghiệm trên dữ liệu thực có thể cho thấy một thuộc tính thường xuất hiện, nhưng kết quả thực nghiệm không tự tạo ra bảo đảm lý thuyết cho mọi dữ liệu tương lai.

Khi đo một thuật toán nhạy dữ liệu, nên ghi:

- Kích thước \(n\).
- Giá trị tham số hoặc thuộc tính \(\phi(x)\), nếu có thể đo.
- Cách tạo dữ liệu và phân phối được giả định.
- Thời gian tiền xử lý.
- Thời gian thuật toán chính.
- Bộ nhớ cực đại và số thao tác quan trọng.
- Số lần chạy, seed và cách tổng hợp kết quả.
- Các trường hợp cực trị đã thử.

Nên nhóm kết quả theo thuộc tính dữ liệu. Chẳng hạn, với insertion sort, đo theo các mức nghịch thế \(I\) sẽ giải thích hiệu năng tốt hơn chỉ vẽ thời gian theo \(n\).

Nếu chỉ báo cáo trung bình của một bộ dữ liệu, cần ghi đó là trung bình thực nghiệm trên bộ dữ liệu cụ thể, không gọi nó là average-case theo nghĩa lý thuyết nếu chưa có mô hình phân phối.

## 22. Chọn thuật toán theo mức bảo đảm cần thiết

Không có một loại bảo đảm tốt nhất cho mọi ứng dụng. Lựa chọn phụ thuộc vào hậu quả của trường hợp chậm, độ tin cậy của giả định và cấu trúc dữ liệu.

| Bối cảnh | Bảo đảm nên ưu tiên | Lý do |
|---|---|---|
| Dịch vụ công khai nhận đầu vào không tin cậy | Worst-case hoặc cận chống đối thủ | Tránh đầu vào cố ý làm chậm |
| Dữ liệu nội bộ có cấu trúc được kiểm soát | Cận theo thuộc tính dữ liệu | Có thể khai thác đặc điểm đã biết |
| Mô phỏng với phân phối sinh dữ liệu rõ ràng | Average-case hoặc high-probability | Phân phối là một phần của mô hình |
| Hệ thống cần giới hạn độ trễ | Worst-case hoặc phân vị cao có ngưỡng rõ | Trung bình không bảo đảm độ trễ từng yêu cầu |
| Dữ liệu có nhiễu tự nhiên quanh đầu vào gốc | Smoothed analysis | Phản ánh mô hình nhiễu nhỏ |

Trong một hệ thống thực tế, có thể kết hợp nhiều thuật toán. Chẳng hạn, dùng thuật toán thích nghi khi phát hiện dữ liệu thuận lợi, nhưng chuyển sang thuật toán có worst-case tốt khi cấu trúc vượt ngưỡng.

## 23. Ví dụ lựa chọn thuật toán sắp xếp

Giả sử cần sắp xếp dãy \(n\) phần tử:

- Insertion sort có \(O(n+I)\), nhưng worst-case \(O(n^2)\).
- Mergesort có \(O(n\log n)\) worst-case và không phụ thuộc số nghịch thế.
- Heapsort có \(O(n\log n)\) worst-case với bộ nhớ phụ nhỏ theo cách cài đặt chuẩn.

Nếu nguồn dữ liệu bảo đảm gần sắp xếp và \(I=O(n)\), insertion sort có thể có chi phí tuyến tính. Nếu dữ liệu không kiểm soát được và \(n\) lớn, mergesort hoặc heapsort cung cấp cận tổng quát mạnh hơn.

Một chiến lược thực dụng có thể dùng thuật toán lai: xử lý các đoạn nhỏ bằng insertion sort và dùng thuật toán chia để trị cho phần còn lại. Khi đánh giá thuật toán lai, phải chứng minh cận worst-case và chỉ ra điều kiện nào tạo ra lợi ích thích nghi.

## 24. Một ví dụ về cận có điều kiện không phải là cận trung bình

Giả sử một thuật toán chạy:

\[
T(x)=O(n+I(x)).
\]

Đây là cận xác định theo từng đầu vào. Nếu ta biết \(I(x)\le cn\), ta kết luận mọi đầu vào trong nhóm đó có thời gian \(O(n)\). Không cần xác suất.

Ngược lại, nếu ta chỉ biết:

\[
\mathbb{E}[I(X)]\le cn
\]

theo một phân phối ngẫu nhiên \(X\), thì ta chỉ có thể suy ra:

\[
\mathbb{E}[T(X)]=O(n)
\]

với điều kiện cận \(T(X)\le C(n+I(X))\) và kỳ vọng được lấy theo cùng phân phối. Điều này không bảo đảm mọi mẫu \(X\) đều có \(I(X)=O(n)\).

Sự khác nhau nằm ở lượng từ:

- Điều kiện từng đầu vào: với mọi \(x\) thỏa \(I(x)\le cn\).
- Điều kiện kỳ vọng: trung bình theo phân phối, \(\mathbb{E}[I(X)]\le cn\).

## 25. Cách biến một giả định mơ hồ thành điều kiện có thể kiểm tra

Các cụm từ như “dữ liệu gần đều”, “đồ thị nhỏ”, “dữ liệu gần sắp xếp” hoặc “khóa phân bố tốt” không đủ để làm giả định trong một chứng minh.

Hãy chuyển chúng thành phát biểu định lượng:

- “Gần sắp xếp” → \(I(A)\le cn\), hoặc số đoạn đơn điệu \(r\le r_0\).
- “Đồ thị thưa” → \(m\le cn\).
- “Ít giá trị khác nhau” → \(d(A)\le d_0\).
- “Tham số nhỏ” → \(k\le k_0\) hoặc cận thời gian \(f(k)n^c\).
- “Phân phối đều” → nêu biến ngẫu nhiên, miền giá trị và xác suất của mỗi giá trị.
- “Va chạm hiếm” → nêu họ hàm băm và cận xác suất va chạm.

Điều kiện càng định lượng thì càng dễ chứng minh, đo lường và giám sát.

## 26. Cận điều kiện và thuật toán thích nghi

Một thuật toán thích nghi (adaptive algorithm) tự điều chỉnh lượng công việc theo cấu trúc đầu vào. Nó không nhất thiết cần một bước phân loại đầu vào trước.

Ví dụ insertion sort tự thực hiện ít phép dịch khi dãy có ít nghịch thế. Thuật toán có thể được phân tích theo \(I(A)\) dù không tính \(I(A)\) trước.

Một thuật toán khác có thể lấy mẫu để chọn chiến lược:

1. Đọc một phần nhỏ của dữ liệu.
2. Ước lượng thuộc tính như độ phân tán hoặc số giá trị phân biệt.
3. Chọn một thuật toán chuyên biệt.
4. Theo dõi điều kiện trong lúc chạy.
5. Nếu ước lượng sai hoặc điều kiện bị phá vỡ, chuyển sang chiến lược an toàn.

Nếu bước lấy mẫu hoặc phân loại tốn thời gian \(P(n)\), tổng thời gian phải bao gồm:

\[
T_{\mathrm{total}}(n)
=P(n)+T_{\mathrm{selected}}(n).
\]

Nếu việc chọn chiến lược chỉ có bảo đảm xác suất, kết luận tổng thể cũng cần ghi xác suất sai phân loại và hậu quả của nó.

## 27. Phân biệt dữ liệu được bảo đảm với dữ liệu được quan sát

Một hợp đồng dữ liệu có thể cam kết rằng đầu vào đã sắp xếp hoặc có tối đa \(k\) ngoại lệ. Đây là điều kiện được bảo đảm và có thể dùng trực tiếp trong chứng minh.

Một tập dữ liệu lịch sử chỉ cho thấy thuộc tính thường đúng. Đây là quan sát thực nghiệm, không phải cam kết cho đầu vào tương lai.

Nên phân loại nguồn điều kiện:

| Nguồn điều kiện | Ví dụ | Cách sử dụng |
|---|---|---|
| Hợp đồng hoặc đặc tả | Dữ liệu đầu vào luôn tăng dần | Có thể dùng làm tiền đề chứng minh |
| Cấu trúc được tính trực tiếp | Đồ thị có \(m\) cạnh | Dùng tham số \(m\) trong cận |
| Mô hình thống kê | Khóa độc lập, phân phối đều | Dùng cho average-case hoặc xác suất |
| Quan sát thực nghiệm | 99% dãy có ít nghịch thế | Dùng để dự báo, không thay thế chứng minh |
| Giả định đối thủ | Người gửi không biết seed băm | Chỉ hợp lệ nếu mô hình đe dọa bảo đảm điều đó |

## 28. Các lỗi thường gặp

- **Đồng nhất cận average-case với worst-case.** Kỳ vọng nhỏ không giới hạn từng lần chạy.
- **Gọi cận theo tham số là cận trung bình.** \(O(n+I)\) có thể đúng cho từng đầu vào, không cần phân phối xác suất.
- **Nêu điều kiện dữ liệu mơ hồ.** “Gần sắp xếp” cần được thay bằng một đại lượng như số nghịch thế hoặc số đoạn.
- **Bỏ qua lượng từ.** Phải nói cận đúng với mọi đầu vào thỏa điều kiện, theo kỳ vọng hay với xác suất ít nhất \(1-\delta\).
- **Quên nguồn ngẫu nhiên.** Kỳ vọng có thể lấy theo dữ liệu, theo thuật toán hoặc theo cả hai.
- **Không tính chi phí xác định thuộc tính.** Bước phân loại dữ liệu có thể làm mất lợi ích của thuật toán chuyên biệt.
- **Suy rộng kết quả từ một bộ dữ liệu thử nghiệm.** Quan sát thực nghiệm không bảo đảm dữ liệu tương lai có cùng cấu trúc.
- **Dùng giả định phân phối khi có đối thủ thích nghi.** Người dùng có thể cố tình tạo dữ liệu vi phạm mô hình.
- **Chỉ báo cáo thời gian.** Bộ nhớ, I/O và chi phí tiền xử lý có thể là nút thắt.
- **Cho rằng cận có điều kiện thay thế cận tổng quát.** Nếu điều kiện không được bảo đảm, vẫn cần biết hành vi ngoài miền đó.
- **Quên điều kiện đúng đắn.** Một cận thời gian dưới giả định dữ liệu không chứng minh thuật toán đúng khi tiền đề về dữ liệu bị vi phạm.
- **Đưa ra con số xác suất mà không có mô hình.** Xác suất phải gắn với biến ngẫu nhiên và phân phối cụ thể.

## 29. Quy trình viết một bảo đảm thuật toán

Khi trình bày độ phức tạp của thuật toán, hãy theo quy trình:

1. Xác định đầu vào hợp lệ và kích thước mã hóa.
2. Nêu thuật toán luôn đúng trên miền đầu vào nào.
3. Định nghĩa các tham số dữ liệu được sử dụng.
4. Chứng minh cận worst-case tổng quát.
5. Nếu có cấu trúc đặc biệt, chứng minh thêm cận có điều kiện.
6. Nếu dùng phân phối, xác định rõ phân phối và biến ngẫu nhiên.
7. Nếu dùng high-probability, nêu ngưỡng và \(\delta\).
8. Nếu dùng smoothed analysis, mô tả mô hình nhiễu.
9. Tính chi phí tiền xử lý, kiểm tra điều kiện, bộ nhớ và I/O.
10. Nêu rõ điều gì xảy ra khi điều kiện không còn đúng.
11. Phân biệt kết quả chứng minh với kết quả thực nghiệm.

Một phát biểu tốt cho phép người đọc xác định chính xác khi nào cận có hiệu lực và khi nào cần dùng một bảo đảm khác.

## 30. Mẫu báo cáo ngắn

Có thể trình bày kết quả theo mẫu:

| Thành phần | Nội dung cần ghi |
|---|---|
| Miền đầu vào | Dữ liệu hợp lệ và kích thước \(n\) |
| Đúng đắn | Thuật toán đúng với mọi đầu vào nào |
| Worst-case | Cận tổng quát theo \(n\) |
| Thuộc tính dữ liệu | Tham số \(\phi(x)\) hoặc điều kiện \(C(x)\) |
| Cận có điều kiện | Cận cho mọi đầu vào thỏa \(C\) |
| Mô hình xác suất | Phân phối đầu vào hoặc ngẫu nhiên nội tại |
| Average/high-probability | Kỳ vọng, ngưỡng và xác suất lỗi |
| Tài nguyên khác | Bộ nhớ, I/O, tiền xử lý |
| Giới hạn | Điều kiện nào có thể bị vi phạm |

Ví dụ với insertion sort:

- Miền đầu vào: dãy \(n\) phần tử có thứ tự toàn phần.
- Đúng đắn: sắp xếp đúng mọi dãy.
- Worst-case: \(O(n^2)\).
- Thuộc tính: số nghịch thế \(I\).
- Cận có điều kiện: \(O(n+I)\).
- Khi \(I=O(n)\): thời gian \(O(n)\).
- Bộ nhớ phụ: \(O(1)\) với cài đặt tại chỗ.

## 31. Bài tập tự kiểm tra

**Câu 1.** Bảo đảm worst-case tổng quát có lượng từ nào?

**Đáp án:** Với mọi đầu vào hợp lệ có kích thước \(n\), thời gian không vượt quá cận \(g(n)\).

**Câu 2.** Cận \(O(n+I)\) của insertion sort là bảo đảm có điều kiện hay average-case?

**Đáp án:** Đây là cận theo thuộc tính dữ liệu \(I\), có thể đúng cho từng đầu vào cụ thể; không cần giả định phân phối xác suất.

**Câu 3.** Nếu đồ thị có \(m=O(n)\), cận \(O(n+m)\) trở thành gì?

**Đáp án:** \(O(n)\), vì số cạnh tăng tuyến tính theo số đỉnh.

**Câu 4.** Average-case cần nêu điều gì?

**Đáp án:** Phân phối \(D_n\) của đầu vào và phép lấy kỳ vọng theo phân phối đó.

**Câu 5.** High-probability cần báo cáo những đại lượng nào?

**Đáp án:** Ngưỡng thời gian, xác suất lỗi \(\delta\), và nguồn ngẫu nhiên được xét.

**Câu 6.** Vì sao “dữ liệu gần sắp xếp” chưa phải một giả định định lượng?

**Đáp án:** Cần định nghĩa mức độ gần sắp xếp bằng một tham số cụ thể, chẳng hạn số nghịch thế \(I\) hoặc số đoạn đơn điệu.

**Câu 7.** Một cận trung bình \(O(n)\) có bảo đảm mọi đầu vào chạy trong \(O(n)\) không?

**Đáp án:** Không. Một số đầu vào hiếm có thể chạy chậm hơn; kỳ vọng chỉ mô tả trung bình theo phân phối đã chọn.

---

Bảo đảm tổng quát và bảo đảm có điều kiện khác nhau ở phạm vi đầu vào và lượng từ của phát biểu. Cận worst-case áp dụng cho mọi đầu vào hợp lệ; cận theo thuộc tính dữ liệu áp dụng cho mọi đầu vào thỏa điều kiện đã định nghĩa; average-case lấy kỳ vọng theo một phân phối; high-probability giới hạn xác suất vượt ngưỡng. Insertion sort minh họa cận \(O(n+I)\) theo số nghịch thế và hệ quả worst-case \(O(n^2)\), còn đồ thị thưa minh họa cách giữ tham số \(m\) trong cận \(O(n+m)\). Khi sử dụng một bảo đảm có điều kiện, phải nêu rõ điều kiện, nguồn dữ liệu, chi phí kiểm tra điều kiện và phương án khi điều kiện bị phá vỡ; không được biến một kết quả trung bình hoặc thực nghiệm thành cam kết cho mọi đầu vào.
