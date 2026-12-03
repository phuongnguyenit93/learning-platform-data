# So sánh bảo đảm tổng quát với bảo đảm có điều kiện về dữ liệu

Một thuật toán có thể có thời gian chạy khác nhau trên các đầu vào cùng kích thước. Một dãy đã gần được sắp xếp thường giúp insertion sort chạy nhanh; đồ thị thưa làm BFS chỉ phải duyệt ít cạnh; miền khóa nhỏ giúp counting sort hoạt động tuyến tính. Những kết quả này là **bảo đảm có điều kiện về dữ liệu**: chúng đúng khi đầu vào thỏa một thuộc tính đã nêu.

Ngược lại, bảo đảm tổng quát thường xét mọi đầu vào hợp lệ có cùng kích thước, kể cả trường hợp bất lợi nhất. Ví dụ, insertion sort có thời gian xấu nhất \(\Theta(n^2)\), dù có thể chạy trong \(\Theta(n)\) trên dữ liệu đã sắp xếp. Hai phát biểu không mâu thuẫn vì chúng xét những tập đầu vào khác nhau.

Khi đọc hoặc thiết kế phân tích thuật toán, cần ghi rõ điều kiện nào được giả định: chỉ kích thước \(n\), một tham số của dữ liệu như số nghịch thế hoặc số cạnh, một lời hứa về cấu trúc đầu vào, hay một phân bố xác suất. Bài học này xây dựng cách so sánh các loại bảo đảm, cách nhận diện tham số dữ liệu và cách tránh biến một kết quả có điều kiện thành lời hứa tổng quát.

## 1. Đầu vào không chỉ có kích thước n

Ký hiệu \(n\) thường mô tả kích thước đầu vào, nhưng nhiều bài toán có những đặc trưng khác ảnh hưởng trực tiếp đến thời gian chạy.

Ví dụ:

- Với mảng, ngoài số phần tử \(n\), có thể quan tâm số nghịch thế \(I\), số giá trị phân biệt \(d\), hoặc miền giá trị \(K\).
- Với đồ thị, ngoài số đỉnh \(V\), có số cạnh \(E\), bậc lớn nhất \(\Delta\), số thành phần liên thông hoặc độ dài đường đi.
- Với chuỗi, ngoài độ dài \(n\), có số lần xuất hiện một mẫu, số ký tự phân biệt hoặc mức độ lặp.
- Với tập dữ liệu, có thể quan tâm dữ liệu đã được sắp xếp, gần sắp xếp, phân bố đều, có nhiều giá trị trùng hoặc bị lệch mạnh.

Một phân tích chỉ viết \(T(n)\) có thể che khuất sự khác nhau giữa các đầu vào. Khi một tham số dữ liệu quan trọng, có thể viết:

\[
T(n,\kappa)
\]

trong đó \(\kappa\) mô tả thuộc tính bổ sung của đầu vào. Bậc thời gian theo \(n\) có thể thay đổi đáng kể khi \(\kappa\) nhỏ hoặc bị giới hạn.

## 2. Bảo đảm tổng quát và bảo đảm có điều kiện

Gọi \(D_n\) là tập mọi đầu vào hợp lệ có kích thước \(n\), và \(T_A(x)\) là thời gian thuật toán \(A\) chạy trên đầu vào \(x\).

Một bảo đảm tổng quát worst-case có dạng:

\[
\forall x\in D_n,\quad T_A(x)\leq f(n)
\]

Nó áp dụng cho mọi đầu vào hợp lệ có kích thước \(n\).

Một bảo đảm worst-case có điều kiện về dữ liệu có dạng:

\[
\forall x\in D_n\text{ thỏa }P(x),\quad
T_A(x)\leq g(n,\kappa(x))
\]

Trong đó \(P(x)\) là điều kiện hoặc lời hứa về dữ liệu, còn \(\kappa(x)\) là tham số đo mức độ của thuộc tính đó.

Ví dụ:

- Tổng quát: insertion sort có thời gian \(O(n^2)\) trên mọi mảng.
- Có điều kiện: insertion sort có thời gian \(O(n+I)\), trong đó \(I\) là số nghịch thế của mảng.
- Tổng quát: counting sort có thời gian phụ thuộc miền khóa \(K\), không chỉ số phần tử \(n\).
- Có điều kiện: nếu \(K=O(n)\), counting sort chạy \(O(n)\).

Bảo đảm có điều kiện vẫn có thể là worst-case trên toàn bộ tập đầu vào thỏa điều kiện. Nó không tự động có nghĩa là phân tích trung bình hoặc xác suất.

## 3. Phân biệt bốn loại phát biểu

Các phát biểu sau thường bị gộp chung, dù ý nghĩa khác nhau.

| Loại bảo đảm | Tập đầu vào hoặc nguồn ngẫu nhiên | Dạng phát biểu |
|---|---|---|
| Worst-case tổng quát | Mọi đầu vào hợp lệ | \(\max_{x\in D_n}T_A(x)\leq f(n)\) |
| Worst-case có điều kiện | Mọi đầu vào thỏa lời hứa \(P(x)\) | \(\forall x\in D_n:P(x),\ T_A(x)\leq g(n,\kappa(x))\) |
| Average-case theo dữ liệu | Đầu vào lấy từ phân bố \(\mathcal D_n\) | \(\mathbb E_{X\sim\mathcal D_n}[T_A(X)]\leq f(n)\) |
| Kỳ vọng theo ngẫu nhiên thuật toán | Giữ đầu vào cố định, lấy kỳ vọng theo lựa chọn ngẫu nhiên \(R\) | \(\mathbb E_R[T_A(x;R)]\leq f(n)\) |

Ở hàng average-case, công thức trên lấy kỳ vọng theo dữ liệu cho một thuật toán xác định. Nếu thuật toán cũng ngẫu nhiên, cần ghi rõ kỳ vọng được lấy theo cả dữ liệu lẫn lựa chọn ngẫu nhiên, hoặc nêu riêng từng nguồn.

Ngoài ra còn có bảo đảm xác suất cao:

\[
P_R(T_A(x;R)\leq f(n))\geq1-\delta
\]

Nó nói rằng với đầu vào đang xét, thời gian không vượt quá \(f(n)\) với xác suất ít nhất \(1-\delta\). Đây là phát biểu về phân bố của thời gian chạy, không phải cận worst-case tuyệt đối.

Khi báo cáo kết quả, phải chỉ rõ xác suất lấy theo dữ liệu hay theo ngẫu nhiên nội bộ của thuật toán. Hai nguồn ngẫu nhiên này không thể thay thế cho nhau.

## 4. Ví dụ: insertion sort và số nghịch thế

Insertion sort xây dựng đoạn đã sắp xếp bằng cách đưa từng phần tử mới về vị trí phù hợp. Nếu mảng gần được sắp xếp, số lần dịch chuyển có thể nhỏ.

Một nghịch thế là cặp chỉ số \(i<j\) nhưng:

\[
A[i]>A[j]
\]

Gọi \(I(A)\) là tổng số nghịch thế trong mảng. Với insertion sort trên mảng, mỗi nghịch thế cần được xử lý bằng một lần dịch chuyển phần tử qua phần tử đứng trước nó. Tổng số lần dịch chuyển tỷ lệ với \(I(A)\); ngoài ra còn có chi phí duyệt qua \(n\) phần tử.

Do đó:

\[
T_{\mathrm{insertion}}(A)=\Theta(n+I(A))
\]

Vì:

\[
0\leq I(A)\leq\binom n2=\Theta(n^2)
\]

nên:

- Mảng đã sắp xếp: \(I=0\), thời gian \(\Theta(n)\).
- Mảng có \(I=O(n)\): thời gian \(\Theta(n)\).
- Mảng đảo ngược với các khóa phân biệt: \(I=\binom n2\), thời gian \(\Theta(n^2)\).

Phát biểu \(O(n+I)\) là bảo đảm theo tham số dữ liệu. Nó giải thích vì sao insertion sort có thể rất hiệu quả khi dữ liệu gần có thứ tự, trong khi cận worst-case tổng quát vẫn là \(\Theta(n^2)\).

## 5. Ví dụ: counting sort và miền giá trị

Giả sử có \(n\) số nguyên nằm trong đoạn từ 0 đến \(K\). Counting sort đếm số lần xuất hiện của từng giá trị rồi xuất lại theo thứ tự.

Thời gian:

\[
T(n,K)=O(n+K)
\]

Bộ nhớ phụ thường là \(O(n+K)\) nếu cần mảng đầu ra và mảng đếm.

Nếu miền khóa nhỏ, chẳng hạn \(K=O(n)\), thời gian trở thành \(O(n)\). Nếu \(K\) lớn hơn rất nhiều so với \(n\), việc khởi tạo mảng đếm có thể chi phối thời gian và bộ nhớ.

Cần phân biệt:

- \(n\): số phần tử dữ liệu.
- \(K+1\): số giá trị có thể xuất hiện.
- Độ dài bit của \(K\): số bit cần để mã hóa cận miền giá trị.

Nếu \(K\) được mã hóa nhị phân, thuật toán chạy \(O(K)\) là đa thức theo giá trị \(K\), nhưng không nhất thiết là đa thức theo số bit dùng để biểu diễn \(K\). Trong trường hợp đó, ta thường gọi đây là thuật toán giả đa thức (pseudo-polynomial).

Counting sort không có bảo đảm tuyến tính tổng quát chỉ dựa vào \(n\). Bảo đảm tuyến tính phụ thuộc điều kiện miền khóa đủ nhỏ.

## 6. Ví dụ: đồ thị thưa và số cạnh E

Với đồ thị \(G=(V,E)\), BFS dùng danh sách kề có thời gian:

\[
T(V,E)=O(V+E)
\]

Đây là cận tổng quát theo hai tham số cấu trúc của đồ thị. Nếu đồ thị thưa thỏa:

\[
E=O(V)
\]

thì:

\[
T(V,E)=O(V)
\]

Nếu đồ thị dày có \(E=\Theta(V^2)\), cận trở thành \(O(V^2)\).

Cùng một thuật toán BFS, thời gian có thể khác nhau do số cạnh khác nhau. Việc gọi BFS là “tuyến tính” cần nói rõ tuyến tính theo \(V+E\), không chỉ theo số đỉnh.

Với ma trận kề, BFS có thể cần quét cả hàng của mỗi đỉnh đã thăm, nên cận là \(O(V^2)\) ngay cả khi đồ thị thưa. Như vậy, bảo đảm còn phụ thuộc biểu diễn dữ liệu chứ không chỉ thuộc tính của đồ thị.

## 7. Ví dụ: tìm kiếm nhị phân và lời hứa dữ liệu đã sắp xếp

Tìm kiếm nhị phân kiểm tra phần tử giữa rồi loại bỏ một nửa khoảng ứng viên. Trên mảng đã sắp xếp và truy cập ngẫu nhiên, nó chạy:

\[
T(n)=O(\log n)
\]

Điều kiện mảng đã sắp xếp là một lời hứa quan trọng. Nếu mảng chưa được sắp xếp, kết quả so sánh tại vị trí giữa không cho phép kết luận khóa nằm ở nửa nào; thuật toán không còn bảo đảm đúng.

Nếu dữ liệu ban đầu chưa sắp xếp nhưng cần \(q\) truy vấn, có thể sắp xếp một lần rồi tìm kiếm:

\[
T(n,q)=O(n\log n+q\log n)
\]

Nếu chỉ có một truy vấn, tìm kiếm tuyến tính \(O(n)\) có thể rẻ hơn sắp xếp trước. Nếu có nhiều truy vấn trên dữ liệu ít thay đổi, chi phí sắp xếp được phân bổ cho nhiều lần sử dụng.

Bảo đảm \(O(\log n)\) của một truy vấn chỉ áp dụng sau khi điều kiện sắp xếp đã được đáp ứng. Nếu thuật toán phải tự xác minh hoặc tạo điều kiện đó, cần cộng chi phí tương ứng.

## 8. Ví dụ: bảng băm và giả định về phân bố khóa

Hash set thường được mô tả có thao tác thêm, xóa và tìm kiếm \(O(1)\) kỳ vọng. Cận này dựa trên giả định về hàm băm, cách xử lý va chạm và phân bố khóa.

Nếu các khóa phân tán tốt giữa các bucket, số phần tử cần kiểm tra trung bình trong một bucket có thể nhỏ. Nhưng nếu nhiều khóa va chạm vào cùng bucket, thao tác có thể cần \(O(n)\) thời gian.

Cần phân biệt:

- \(O(1)\) kỳ vọng theo giả định băm.
- \(O(1)\) khấu hao theo chuỗi thao tác trong một số cấu trúc và cách phân tích.
- \(O(n)\) worst-case khi va chạm tập trung.

Không nên viết đơn giản “hash table luôn tìm kiếm \(O(1)\)”. Cần ghi rõ loại cận và giả định. Nếu đầu vào do đối thủ kiểm soát, hàm băm yếu có thể bị khai thác để tạo nhiều va chạm.

## 9. Lời hứa về dữ liệu và promise problem

Một promise problem là bài toán mà thuật toán chỉ cần hoạt động đúng trên những đầu vào thỏa một lời hứa được quy định trước.

Ví dụ:

- Mảng đầu vào đã được sắp xếp.
- Đồ thị đầu vào luôn liên thông.
- Mọi trọng số cạnh nằm trong một miền giới hạn.
- Mỗi đỉnh có bậc không vượt quá \(\Delta\).
- Dữ liệu có không quá \(k\) phần tử sai vị trí.
- Đầu vào thuộc một lớp cấu trúc đặc biệt như cây hoặc đồ thị hai phía.

Lời hứa thu hẹp tập đầu vào cần xét. Thuật toán có thể tận dụng cấu trúc đó để chạy nhanh hơn hoặc đơn giản hơn.

Tuy nhiên, nếu lời hứa không được bảo đảm bởi hệ thống tạo dữ liệu, chương trình cần kiểm tra điều kiện trước khi dùng thuật toán chuyên biệt. Chi phí kiểm tra phải được tính. Nếu điều kiện sai, cần trả lỗi, từ chối đầu vào hoặc chuyển sang thuật toán tổng quát.

Không được dùng cận có điều kiện để tuyên bố bảo đảm cho đầu vào nằm ngoài lời hứa.

## 10. Tham số dữ liệu và phân tích theo nhiều chiều

Thay vì chỉ viết \(T(n)\), ta có thể giữ các tham số độc lập:

- \(n\): số phần tử.
- \(K\): miền khóa.
- \(I\): số nghịch thế.
- \(V\): số đỉnh.
- \(E\): số cạnh.
- \(\Delta\): bậc lớn nhất.
- \(q\): số truy vấn.
- \(k\): kích thước mẫu hoặc số phần tử cần chọn.

Ví dụ:

| Bài toán hoặc thuật toán | Tham số bổ sung | Bảo đảm |
|---|---|---|
| Insertion sort | Số nghịch thế \(I\) | \(\Theta(n+I)\) |
| Counting sort | Miền khóa \(K\) | \(O(n+K)\) |
| BFS trên danh sách kề | Số cạnh \(E\) | \(O(V+E)\) |
| Fisher–Yates từng phần | Kích thước mẫu \(k\) | \(O(k)\) |
| Sắp xếp rồi tìm nhiều lần | Số truy vấn \(q\) | \(O(n\log n+q\log n)\) |

Phân tích nhiều chiều giúp biết thuật toán nhạy với thuộc tính nào. Nó cũng giúp lựa chọn cấu trúc dữ liệu hoặc thuật toán phù hợp với dữ liệu thực tế.

## 11. Kiểm tra điều kiện có làm thay đổi tổng chi phí không?

Một số điều kiện dữ liệu giúp thuật toán chạy nhanh hơn nhưng bản thân việc kiểm tra điều kiện cũng có chi phí.

Ví dụ, nếu muốn dùng tìm kiếm nhị phân, cần biết mảng đã sắp xếp. Kiểm tra toàn bộ mảng có thể mất \(O(n)\). Nếu dữ liệu được một hệ thống khác bảo đảm đã sắp xếp và thuộc tính này được tin cậy, không cần trả chi phí kiểm tra mỗi lần. Nếu chương trình phải xác minh, tổng chi phí gồm:

\[
T_{\mathrm{total}}=T_{\mathrm{check}}+T_{\mathrm{algorithm}}
\]

Tương tự, nếu thuật toán chuyên biệt chỉ nhanh khi số nghịch thế nhỏ nhưng không có cách biết trước \(I\), cần cân nhắc cách phát hiện dữ liệu gần sắp xếp hoặc dùng thuật toán thích nghi có thể tận dụng thứ tự trong lúc chạy.

Có ba cách xử lý:

1. **Lời hứa từ bên ngoài:** hệ thống đầu vào cam kết điều kiện đúng.
2. **Kiểm tra trước:** xác minh điều kiện rồi chọn thuật toán phù hợp.
3. **Thuật toán thích nghi:** tự điều chỉnh công việc theo cấu trúc phát hiện được trong quá trình chạy.

Mỗi cách có chi phí và mức bảo đảm khác nhau.

## 12. Bảo đảm tổng quát có thể kết hợp với bảo đảm có điều kiện

Một thuật toán có thể có nhiều cận cùng lúc. Ví dụ insertion sort có:

\[
T(A)=O(n+I(A))
\]

và vì \(I(A)\leq n(n-1)/2\), suy ra:

\[
T(A)=O(n^2)
\]

Cận theo \(I\) mô tả tốt dữ liệu gần sắp xếp; cận theo \(n\) cho bảo đảm tổng quát. Không cần chọn một trong hai và bỏ cận còn lại.

Một thuật toán thích nghi có thể có cận tốt hơn trên một lớp đầu vào nhưng vẫn có cận worst-case hữu hạn trên toàn bộ đầu vào. Khi báo cáo, nên trình bày cả hai nếu chúng giúp người đọc hiểu hành vi của thuật toán.

Ví dụ với BFS trên danh sách kề:

\[
T(V,E)=O(V+E)
\]

Đây đã là cận tổng quát theo kích thước biểu diễn đồ thị. Nếu có lời hứa \(E=O(V)\), có thể suy ra \(O(V)\). Cận thứ hai là hệ quả của cận thứ nhất dưới điều kiện về dữ liệu.

## 13. Đổi phân bố đầu vào không giống thêm lời hứa cấu trúc

Một lời hứa cấu trúc xác định tập đầu vào được phép. Một giả định phân bố xác định xác suất của từng đầu vào.

Ví dụ:

- “Mảng đã sắp xếp” là điều kiện xác định: mọi đầu vào được xét đều có thứ tự.
- “Mảng là hoán vị ngẫu nhiên” là giả định phân bố: các thứ tự có xác suất theo mô hình đã nêu.
- “Mảng có tối đa \(I\) nghịch thế” là điều kiện tham số.
- “Mỗi phần tử độc lập và phân bố đều” là giả định xác suất về cách sinh dữ liệu.

Với điều kiện cấu trúc, ta thường xét worst-case trên tất cả đầu vào thỏa điều kiện. Với phân bố, ta tính kỳ vọng hoặc xác suất trên các đầu vào được sinh ra.

Không được suy ra bảo đảm worst-case từ một kết quả average-case. Một thuật toán có thời gian trung bình tuyến tính vẫn có thể có trường hợp xấu nhất bậc hai.

## 14. Cách viết một bảo đảm có điều kiện rõ ràng

Một phát biểu tốt cần trả lời đủ các câu hỏi:

1. Kích thước đầu vào được đo bằng gì?
2. Thuộc tính dữ liệu nào được giả định?
3. Tham số bổ sung được định nghĩa ra sao?
4. Bảo đảm là worst-case trong lớp dữ liệu đó, kỳ vọng hay xác suất cao?
5. Thuật toán có cần kiểm tra điều kiện không?
6. Chi phí kiểm tra và tiền xử lý có được tính không?
7. Nếu điều kiện không đúng, kết quả hoặc hành vi là gì?

Ví dụ phát biểu rõ:

> Với mảng \(n\) phần tử có \(I\) nghịch thế, insertion sort thực hiện \(\Theta(n+I)\) thao tác dịch chuyển và so sánh theo mô hình chi phí chuẩn. Vì \(I\leq n(n-1)/2\), worst-case tổng quát là \(\Theta(n^2)\).

Ví dụ phát biểu thiếu điều kiện:

> Insertion sort chạy tuyến tính.

Phát biểu thứ hai bỏ mất thuộc tính dữ liệu khiến cận tuyến tính đúng và dễ bị hiểu thành bảo đảm tổng quát.

## 15. Những lỗi thường gặp

**Bỏ tham số dữ liệu.** Chỉ viết \(T(n)\) có thể che mất ảnh hưởng của miền khóa, số cạnh hoặc mức độ gần sắp xếp.

**Gọi bảo đảm có điều kiện là average-case.** Worst-case trên tập đầu vào thỏa lời hứa vẫn là worst-case, không phải trung bình.

**Nhầm kỳ vọng thuật toán với phân bố đầu vào.** Quicksort ngẫu nhiên trên đầu vào cố định và quicksort xác định trên hoán vị ngẫu nhiên là hai mô hình khác nhau.

**Bỏ qua chi phí kiểm tra lời hứa.** Nếu chương trình phải tự xác minh dữ liệu đã sắp xếp hoặc thỏa một cấu trúc, cần tính thời gian đó.

**Dùng cận tốt trên dữ liệu mẫu làm bảo đảm tổng quát.** Thử nghiệm với dữ liệu gần sắp xếp không chứng minh insertion sort luôn tuyến tính.

**Không xét kích thước biểu diễn.** Thuật toán phụ thuộc miền số nguyên \(K\) có thể giả đa thức khi \(K\) được mã hóa bằng ít bit.

**Bỏ qua biểu diễn dữ liệu.** BFS với danh sách kề có cận \(O(V+E)\), còn quét ma trận kề có thể tốn \(O(V^2)\).

**Dùng cận kỳ vọng như bảo đảm cho từng lần chạy.** Kỳ vọng thấp không loại trừ những lần chạy riêng lẻ rất chậm.

**Không nói hành vi khi điều kiện sai.** Thuật toán chuyên biệt có thể trả sai hoặc không kết thúc đúng nếu lời hứa bị vi phạm; cần quy định rõ cách xử lý.

## 16. Quy trình chọn và báo cáo bảo đảm

1. **Mô tả đầu vào.** Ghi rõ cấu trúc và cách mã hóa dữ liệu.
2. **Chọn thước đo kích thước.** Xác định \(n\), số bit hoặc các tham số cơ bản.
3. **Tìm thuộc tính quan trọng.** Xem miền giá trị, độ thưa, số nghịch thế, số truy vấn hoặc phân bố dữ liệu.
4. **Định nghĩa tham số.** Viết rõ \(K\), \(I\), \(E\), \(\Delta\), \(q\) hoặc tham số phù hợp khác.
5. **Xác định loại bảo đảm.** Worst-case tổng quát, worst-case có điều kiện, average-case, expected hay high-probability.
6. **Phân tích chi phí kiểm tra điều kiện.** Cộng chi phí xác minh lời hứa và tiền xử lý nếu cần.
7. **Xét trường hợp điều kiện không đúng.** Chọn cách từ chối, fallback hoặc dùng thuật toán tổng quát.
8. **Giữ cả cận tổng quát và cận có điều kiện.** Trình bày cận phù hợp với dữ liệu nhưng không làm mất bảo đảm worst-case.
9. **Đối chiếu với dữ liệu thực tế.** Đo các tham số liên quan thay vì chỉ ghi thời gian chạy.
10. **Viết kết luận có phạm vi.** Nêu rõ cận áp dụng cho loại đầu vào và mô hình nào.

## 17. Bài tập tự luyện

1. Phân biệt bảo đảm worst-case tổng quát và worst-case trên tập đầu vào đã sắp xếp.
2. Một mảng có \(n\) phần tử và \(I\) nghịch thế. Giải thích vì sao insertion sort có thời gian \(\Theta(n+I)\).
3. Counting sort có thời gian \(O(n+K)\). Điều kiện nào giúp thời gian trở thành \(O(n)\)?
4. Vì sao BFS với danh sách kề chạy \(O(V+E)\), và khi nào có thể rút gọn thành \(O(V)\)?
5. Một hash set có thời gian tìm kiếm kỳ vọng \(O(1)\). Nêu giả định và cận xấu nhất cần lưu ý.
6. Mảng chưa sắp xếp có \(n\) phần tử và cần \(q\) truy vấn. So sánh chi phí sắp xếp một lần rồi tìm với tìm tuyến tính cho từng truy vấn.
7. Phân biệt lời hứa “mảng đã sắp xếp” với giả định “mảng là hoán vị ngẫu nhiên”.
8. Một thuật toán chạy \(O(K+n)\), trong đó \(K\) là số nguyên mã hóa nhị phân. Vì sao cận này có thể là giả đa thức?
9. Nếu thuật toán chuyên biệt cần kiểm tra điều kiện dữ liệu trước khi chạy, tổng thời gian cần được tính thế nào?
10. Hãy chọn một thuật toán khác, xác định tham số dữ liệu ảnh hưởng đến thời gian và viết cả cận tổng quát lẫn cận có điều kiện.

Bảo đảm tổng quát áp dụng cho mọi đầu vào hợp lệ trong mô hình đã nêu; bảo đảm có điều kiện chỉ áp dụng cho những đầu vào thỏa một lời hứa hoặc có tham số dữ liệu phù hợp. Cận có điều kiện vẫn có thể là worst-case trong lớp đầu vào đó. Muốn so sánh đúng, cần phân biệt lời hứa cấu trúc với giả định phân bố xác suất, tính chi phí kiểm tra điều kiện và ghi rõ phạm vi của từng kết luận.
