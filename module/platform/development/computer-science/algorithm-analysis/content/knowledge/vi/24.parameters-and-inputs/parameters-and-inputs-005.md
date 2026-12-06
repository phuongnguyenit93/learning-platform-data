# Độ thưa của dữ liệu và số trạng thái thực sự đạt tới

Một bài toán có thể được mô tả bằng một không gian rất lớn nhưng chỉ sử dụng một phần nhỏ của không gian đó. Ma trận kích thước \(n\times m\) có \(nm\) ô, nhưng có thể chỉ chứa \(z\) giá trị khác không. Một đồ thị có thể khai báo hàng triệu đỉnh, nhưng từ đỉnh bắt đầu chỉ có một vùng nhỏ đi tới được. Một bài toán quy hoạch động có thể có hàng tỷ trạng thái hình thức, nhưng với đầu vào cụ thể chỉ một số ít trạng thái có thể xuất hiện.

Nếu phân tích chỉ dựa trên kích thước danh nghĩa, ta có thể đánh giá quá cao công việc thực tế. Ngược lại, chỉ đếm số trạng thái đã xử lý trong một lần chạy cũng có thể đánh giá quá thấp chi phí trong trường hợp xấu nhất. Cần xác định rõ dữ liệu được biểu diễn ra sao, trạng thái nào có thể đạt tới, thuật toán thực sự thăm hoặc mở rộng bao nhiêu trạng thái và có bao nhiêu chuyển tiếp được kiểm tra.

Độ thưa (sparsity) mô tả mức độ ít phần tử hoặc quan hệ tồn tại so với kích thước tối đa có thể có. Số trạng thái đạt tới mô tả phần của không gian trạng thái có thể được sinh từ trạng thái ban đầu theo các quy tắc chuyển. Hai khái niệm liên quan nhưng không đồng nhất: một cấu trúc dữ liệu thưa có thể vẫn dẫn đến rất nhiều trạng thái được thăm; một không gian trạng thái lớn có thể chỉ có một vùng nhỏ thực sự đạt tới.

Bài học này xây dựng các thước đo cho độ thưa và trạng thái đạt tới, phân biệt kích thước danh nghĩa với kích thước thực tế, phân tích chi phí duyệt đồ thị và quy hoạch động thưa, rồi chỉ ra cách chọn cấu trúc dữ liệu và mô hình độ phức tạp phù hợp.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Định nghĩa số phần tử khác không và mật độ của một cấu trúc dữ liệu.
- Phân biệt kích thước danh nghĩa, kích thước biểu diễn và số phần tử thực sự có mặt.
- Phân biệt trạng thái có thể đạt tới, trạng thái được phát hiện và trạng thái đã được mở rộng.
- Viết độ phức tạp theo số trạng thái được thăm và số chuyển tiếp được kiểm tra.
- Giải thích vì sao biểu diễn thưa có thể tiết kiệm thời gian và bộ nhớ.
- So sánh biểu diễn ma trận đặc với danh sách hoặc bảng thưa.
- Phân tích quy hoạch động khi chỉ một phần nhỏ các trạng thái hình thức xuất hiện.
- Nhận biết khi cấu trúc thưa không đem lại lợi ích do thuật toán vẫn phải quét toàn bộ miền.
- Tính chi phí lưu trữ chỉ số và con trỏ trong cấu trúc thưa.
- Chọn tham số đầu vào thích hợp cho một phân tích output-sensitive hoặc parameterized.

## 2. Kích thước danh nghĩa và độ thưa

### 2.1. Kích thước tối đa và số phần tử hiện có

Xét một ma trận \(A\) có \(n\) hàng và \(m\) cột. Ma trận có:

\[
N=nm
\]

vị trí có thể chứa dữ liệu.

Gọi \(z\) là số phần tử khác không (number of nonzeros, viết tắt là **nnz**). Ta có:

\[
0\le z\le nm.
\]

Mật độ của ma trận được định nghĩa:

\[
\rho=\frac{z}{nm}
\]

khi \(nm>0\).

- Nếu \(\rho\) gần 1, ma trận dày.
- Nếu \(\rho\) rất nhỏ, ma trận thưa.
- Nếu \(z=0\), ma trận không có phần tử khác không.

Ví dụ, ma trận \(10\,000\times10\,000\) có \(10^8\) vị trí. Nếu chỉ có \(2\times10^5\) phần tử khác không, mật độ là:

\[
\rho=\frac{2\times10^5}{10^8}=0.002.
\]

Chỉ 0,2% vị trí có giá trị khác không.

### 2.2. Độ thưa không chỉ áp dụng cho ma trận

Có thể dùng cùng ý tưởng cho nhiều cấu trúc:

| Cấu trúc | Kích thước danh nghĩa | Số lượng thực tế |
|---|---|---|
| Ma trận | \(nm\) ô | \(z\) phần tử khác không |
| Đồ thị đơn | Tối đa \(\Theta(V^2)\) cạnh | \(E\) cạnh thực tế |
| Vector | \(n\) vị trí | \(z\) phần tử khác không |
| Tập quan hệ | Tích Descartes của các miền | Số cặp thực sự xuất hiện |
| Không gian trạng thái | \(S\) trạng thái | \(R\) trạng thái đạt tới |
| Bảng băm | Dung lượng bảng | \(q\) khóa đang lưu |

Khi phân tích, cần nêu đại lượng nào là kích thước đầu vào và đại lượng nào đo số phần tử có mặt.

### 2.3. Độ thưa và kích thước tệp

Một cấu trúc có ít phần tử khác không không có nghĩa tệp đầu vào luôn nhỏ theo đúng tỷ lệ \(\rho\).

Ví dụ, ma trận thưa có thể được lưu bằng danh sách bộ ba:

\[
(row,\ column,\ value).
\]

Mỗi phần tử cần lưu cả chỉ số hàng, chỉ số cột và giá trị. Nếu chỉ số dùng nhiều bit hoặc kiểu dữ liệu rộng, phần chi phí chỉ số có thể đáng kể.

Do đó, phải phân biệt:

- Kích thước logic của miền dữ liệu.
- Số phần tử thực sự khác không.
- Số byte của cách mã hóa.
- Chi phí đọc và giải mã biểu diễn.

## 3. Biểu diễn đặc và biểu diễn thưa

### 3.1. Biểu diễn ma trận đặc

Ma trận đặc lưu mọi vị trí, kể cả các giá trị bằng không.

Bộ nhớ:

\[
S_{\mathrm{dense}}=\Theta(nm).
\]

Truy cập một ô theo chỉ số thường là \(O(1)\). Quét toàn bộ ma trận tốn \(\Theta(nm)\).

Ưu điểm:

- Truy cập trực tiếp đơn giản.
- Ít chi phí phụ cho chỉ số.
- Dễ tận dụng phép toán vector hóa và phần cứng chuyên dụng.
- Có thể nhanh hơn biểu diễn thưa khi mật độ cao.

Nhược điểm là phải lưu và thường phải xử lý cả những ô không chứa thông tin hữu ích.

### 3.2. Danh sách phần tử khác không

Một biểu diễn thưa có thể lưu mỗi phần tử khác không cùng tọa độ của nó.

Bộ nhớ theo số từ máy:

\[
S_{\mathrm{COO}}=\Theta(z)
\]

nếu mỗi bản ghi dùng số từ cố định cho hai chỉ số và một giá trị. Nếu cần lưu cả kích thước ma trận, chi phí thêm là hằng số.

Quét tất cả phần tử khác không tốn:

\[
\Theta(z).
\]

Tuy nhiên, tìm một ô bất kỳ có thể không còn \(O(1)\). Nếu danh sách chưa được sắp xếp hoặc lập chỉ mục, có thể cần quét \(O(z)\).

### 3.3. Biểu diễn CSR

Compressed Sparse Row (CSR) lưu ma trận theo từng hàng, thường gồm:

- Mảng **values**: các giá trị khác không.
- Mảng **col_idx**: chỉ số cột tương ứng.
- Mảng **row_ptr**: vị trí bắt đầu của từng hàng trong hai mảng trên.

Với ma trận có \(n\) hàng và \(z\) phần tử khác không, bộ nhớ là:

\[
S_{\mathrm{CSR}}=\Theta(n+z).
\]

CSR cho phép duyệt hiệu quả các phần tử khác không của một hàng. Nó đặc biệt hữu ích cho phép nhân ma trận thưa với vector và các thuật toán cần quét hàng.

### 3.4. Khi nào biểu diễn thưa có lợi?

So sánh bậc bộ nhớ:

\[
\Theta(nm)
\quad\text{với}\quad
\Theta(n+z).
\]

Nếu \(z\ll nm\), biểu diễn thưa thường tiết kiệm bộ nhớ đáng kể. Nhưng nếu \(z\) gần \(nm\), mảng chỉ số và con trỏ có thể khiến biểu diễn thưa tốn bộ nhớ hơn ma trận đặc.

Ví dụ, với ma trận \(1000\times1000\):

- Đặc: lưu một triệu giá trị.
- CSR: lưu \(z\) giá trị, \(z\) chỉ số cột và 1001 con trỏ hàng.

Nếu \(z=10\,000\), CSR có thể nhỏ hơn nhiều. Nếu \(z=900\,000\), chi phí lưu chỉ số có thể làm CSR kém hấp dẫn.

### 3.5. Chi phí phụ thuộc kiểu thao tác

Không có một biểu diễn thưa tối ưu cho mọi thao tác.

- Duyệt tất cả phần tử khác không: CSR hoặc COO có thể tốt.
- Truy cập ngẫu nhiên một ô: ma trận đặc thường thuận tiện hơn; cấu trúc thưa cần chỉ mục.
- Thêm phần tử liên tục: cấu trúc động hoặc bảng băm có thể phù hợp.
- Duyệt theo cột: CSC có thể phù hợp hơn CSR.
- Nhân ma trận với vector: cần xét cách truy cập theo hàng và số phần tử khác không.

Phân tích phải gắn với thao tác thực tế, không chỉ với tên cấu trúc.

## 4. Đồ thị thưa và đồ thị dày

Với đồ thị đơn vô hướng có \(V\) đỉnh, số cạnh tối đa là:

\[
\frac{V(V-1)}{2}=\Theta(V^2).
\]

Với đồ thị có hướng không có khuyên, số cung tối đa là:

\[
V(V-1)=\Theta(V^2).
\]

Gọi \(E\) là số cạnh hoặc cung thực tế.

- Đồ thị thưa thường có \(E=O(V)\), hoặc nói rộng hơn \(E\ll V^2\).
- Đồ thị dày có \(E=\Theta(V^2)\).

### 4.1. Danh sách kề

Danh sách kề lưu các láng giềng của mỗi đỉnh.

Bộ nhớ:

\[
\Theta(V+E).
\]

Duyệt tất cả láng giềng của một đỉnh \(u\) tốn thời gian tỷ lệ với bậc của \(u\):

\[
\Theta(\deg(u)).
\]

Duyệt toàn bộ đồ thị bằng BFS hoặc DFS tốn:

\[
O(V+E).
\]

### 4.2. Ma trận kề

Ma trận kề lưu một ô cho mỗi cặp đỉnh.

Bộ nhớ:

\[
\Theta(V^2).
\]

Kiểm tra có cạnh từ \(u\) đến \(v\) hay không thường tốn \(O(1)\). Nhưng để liệt kê tất cả láng giềng của \(u\), thuật toán phải quét cả hàng, tốn \(O(V)\).

BFS hoặc DFS dùng ma trận kề có thể tốn:

\[
O(V^2)
\]

trong trường hợp tổng quát, kể cả khi đồ thị thực tế rất thưa.

### 4.3. Ví dụ

Một mạng có \(V=1\,000\,000\) đỉnh và \(E=3\,000\,000\) cạnh.

Danh sách kề cần bộ nhớ tỷ lệ với vài triệu cạnh và một triệu danh sách đỉnh. Ma trận kề cần tỷ lệ với \(10^{12}\) ô.

Với bài toán duyệt từ một nguồn, danh sách kề thường phù hợp hơn nhiều vì chỉ cần đi qua các cạnh thực tế.

## 5. Không gian trạng thái: danh nghĩa và đạt tới

Một thuật toán có thể được mô hình hóa bằng một đồ thị trạng thái có hướng:

\[
G_S=(S,T),
\]

trong đó:

- \(S\) là tập trạng thái hình thức.
- \(T\) là các chuyển tiếp hợp lệ giữa trạng thái.
- \(I\subseteq S\) là tập trạng thái ban đầu.

Một trạng thái \(v\) đạt tới được nếu tồn tại một đường đi từ một trạng thái ban đầu trong \(I\) đến \(v\).

Tập các trạng thái đạt tới được ký hiệu \(R\):

\[
R=\{v\in S\mid v\text{ đạt tới từ }I\}.
\]

Ta có:

\[
R\subseteq S,
\qquad
|R|\le|S|.
\]

Đặt:

- \(S_0=|S|\): số trạng thái danh nghĩa.
- \(R_0=|R|\): số trạng thái có thể đạt tới.
- \(X\): số trạng thái thuật toán thực sự phát hiện hoặc ghi nhận trong một lần chạy.
- \(U\): số trạng thái đã được mở rộng, tức thuật toán đã liệt kê các chuyển tiếp đi ra từ chúng.

Các đại lượng này không nhất thiết bằng nhau.

### 5.1. Trạng thái đạt tới và trạng thái được mở rộng

Một trạng thái có thể đạt tới nhưng thuật toán chưa cần thăm vì đã tìm thấy lời giải và dừng sớm.

Một trạng thái có thể đã được phát hiện, đưa vào hàng đợi, nhưng chưa được mở rộng khi thuật toán kết thúc.

Vì vậy, trong một lần chạy thường có:

\[
U\le X\le R_0\le S_0
\]

nếu thuật toán không phát hiện trạng thái ngoài tập đạt tới.

Đối với thuật toán dừng sớm, \(U\) có thể nhỏ hơn nhiều so với \(R_0\).

### 5.2. Ví dụ về không gian lớn nhưng vùng đạt tới nhỏ

Giả sử một chương trình có \(n\) biến nhị phân. Không gian cấu hình tối đa là:

\[
S_0=2^n.
\]

Nhưng quy tắc chuyển chỉ cho phép lật một bit theo một thứ tự cố định và dừng sau tối đa \(n\) bước. Khi đó số cấu hình thực sự đạt tới có thể chỉ là \(n+1\).

Nếu thuật toán duyệt trực tiếp toàn bộ \(2^n\) cấu hình, nó bỏ qua cấu trúc hạn chế của bài toán. Nếu thuật toán sinh trạng thái theo chuyển tiếp từ trạng thái ban đầu, nó có thể chỉ xử lý \(O(n)\) trạng thái.

Điều kiện quan trọng là phải chứng minh không có đường chuyển hợp lệ nào dẫn đến các trạng thái còn lại.

## 6. Chi phí duyệt các trạng thái đạt tới

Giả sử thuật toán duyệt đồ thị trạng thái bằng BFS hoặc DFS, sinh các trạng thái kế tiếp khi cần.

Đặt:

- \(X\) là số trạng thái được phát hiện.
- \(U\) là số trạng thái được mở rộng.
- \(A_U\) là tổng số chuyển tiếp được kiểm tra từ các trạng thái mở rộng.

Khi mỗi trạng thái được đánh dấu đã thăm và không xử lý lặp vô hạn, chi phí cốt lõi thường có dạng:

\[
T=O(X+A_U).
\]

Công thức này giả định thao tác kiểm tra và ghi nhận một trạng thái có chi phí hằng số, chẳng hạn tra cứu bảng băm trong kỳ vọng. Nếu dùng cây tìm kiếm cân bằng, mỗi lần tra cứu có thể tốn \(O(\log X)\), làm phát sinh thêm hệ số logarit cho các thao tác trạng thái. Nếu khóa trạng thái có độ dài lớn, chi phí so sánh hoặc băm khóa cũng cần được tính.

Nếu thuật toán mở rộng mọi trạng thái đạt tới và liệt kê toàn bộ chuyển tiếp của chúng, ta có:

\[
T=O(R_0+T_R),
\]

trong đó \(T_R\) là số chuyển tiếp đi ra từ các trạng thái đạt tới.

Bộ nhớ cho tập đã thăm và hàng đợi hoặc ngăn xếp thường là:

\[
S=O(X).
\]

Nếu lưu toàn bộ đồ thị chuyển tiếp trước khi duyệt, cần cộng thêm chi phí lưu biểu diễn.

### 6.1. Vì sao không chỉ đếm trạng thái?

Một trạng thái có thể có rất nhiều chuyển tiếp. Hai đồ thị trạng thái có cùng \(R_0\) nhưng số chuyển tiếp rất khác nhau.

Ví dụ:

- Đồ thị thứ nhất có \(R_0\) trạng thái và mỗi trạng thái trung bình hai cạnh.
- Đồ thị thứ hai có \(R_0\) trạng thái và gần như mọi cặp trạng thái đều nối với nhau.

Chi phí duyệt phụ thuộc cả số trạng thái và số chuyển tiếp.

### 6.2. Sinh chuyển tiếp có chi phí riêng

Nếu từ một trạng thái \(s\), thuật toán phải chạy một thủ tục tốn \(g(s)\) để tạo các trạng thái kế tiếp, thì:

\[
T=
O\left(
\sum_{s\text{ được mở rộng}}g(s)
+
A_U
\right)
\]

nếu \(A_U\) là chi phí xử lý từng chuyển tiếp sau khi sinh.

Nếu mỗi chuyển tiếp có chi phí kiểm tra hoặc cập nhật \(c(s,t)\), cần cộng các chi phí đó:

\[
T=
O\left(
\sum_{s\in U}g(s)
+
\sum_{(s,t)\text{ được xét}}c(s,t)
\right).
\]

Không nên coi việc sinh một trạng thái mới luôn là \(O(1)\) nếu nó phải sao chép một cấu trúc lớn hoặc giải một bài toán con.

## 7. Ví dụ: BFS chỉ trên vùng liên thông từ nguồn

Cho đồ thị \(G=(V,E)\), chọn một đỉnh nguồn \(s\). BFS chỉ thăm các đỉnh có đường đi từ \(s\).

Gọi:

- \(V_s\) là số đỉnh đạt tới từ \(s\).
- \(E_s\) là số cạnh được quét từ các đỉnh đạt tới.

Với danh sách kề:

\[
T_{\mathrm{BFS}}=O(V_s+E_s)
\]

và bộ nhớ phụ cho hàng đợi, mảng đánh dấu và khoảng cách là:

\[
S_{\mathrm{aux}}=O(V_s)
\]

nếu chỉ lưu các đỉnh được phát hiện; một mảng đánh dấu kích thước toàn bộ \(V\) sẽ cần \(O(V)\).

Cần lưu ý: nếu đầu vào là một danh sách kề đã được lưu trong bộ nhớ và có thể truy cập trực tiếp theo đỉnh, BFS không cần quét các thành phần không liên quan. Nhưng nếu dữ liệu đầu vào phải được đọc tuần tự từ tệp, chi phí đọc tệp có thể vẫn là \(O(V+E)\) trước khi BFS bắt đầu.

### 7.1. Ví dụ số

Một đồ thị có:

\[
V=10^7,\qquad E=2\times10^7.
\]

Từ nguồn \(s\), chỉ có:

\[
V_s=1000,\qquad E_s=2500
\]

đỉnh và cạnh thuộc thành phần đạt tới.

Nếu danh sách kề đã có cấu trúc truy cập trực tiếp, phần duyệt BFS chỉ cần xử lý khoảng vài nghìn phần tử. Tuy nhiên, nếu chương trình phải nạp toàn bộ tệp chứa đồ thị từ đĩa, thời gian nạp vẫn phụ thuộc toàn bộ dữ liệu.

Kết luận hiệu năng phải nói rõ đang đo:

- Thời gian nạp và giải mã đầu vào.
- Thời gian duyệt từ nguồn.
- Tổng thời gian từ lúc nhận tệp đến khi trả lời.

## 8. Quy hoạch động với số trạng thái thực sự xuất hiện

Quy hoạch động thường mô tả một tập trạng thái hình thức \(S\), rồi tính giá trị cho từng trạng thái theo quan hệ truy hồi.

Nếu dùng bảng đầy đủ, thuật toán thường tốn thời gian tỷ lệ với toàn bộ số trạng thái:

\[
T_{\mathrm{dense}}=O(S+\text{số chuyển tiếp hình thức}).
\]

Nhưng trong một số bài toán, chỉ một tập con nhỏ của trạng thái có thể được yêu cầu hoặc đạt tới. Kỹ thuật top-down với memoization hoặc một bảng thưa có thể chỉ tính các trạng thái cần thiết.

Gọi:

- \(R\) là số trạng thái được tính.
- \(A_R\) là số cạnh chuyển tiếp được xét từ các trạng thái đó.
- \(c\) là chi phí tính toán cục bộ trên một trạng thái.

Khi đó, một mô hình chi phí thường dùng là:

\[
T_{\mathrm{sparseDP}}
=
O(Rc+A_R).
\]

Bộ nhớ memoization thường là \(O(R)\), cộng bộ nhớ đệ quy hoặc hàng đợi.

### 8.1. Ví dụ: bài toán tổng tập con

Cho \(n\) số nguyên dương \(a_1,\ldots,a_n\), cần xác định có tập con nào có tổng đúng bằng \(W\) hay không.

Một trạng thái có thể là:

\[
DP(i,s):
\]

có thể tạo tổng \(s\) bằng cách chọn từ \(i\) phần tử đầu hay không.

Không gian trạng thái danh nghĩa có:

\[
S_0=(n+1)(W+1)=\Theta(nW).
\]

Công thức chuyển thường xét hai lựa chọn:

\[
DP(i,s)
=
DP(i-1,s)
\lor
DP(i-1,s-a_i)
\]

với điều kiện chỉ số hợp lệ.

Nếu dùng bảng đặc, ta tính gần như toàn bộ \(nW\) trạng thái.

Nếu dùng tập các tổng thực sự đạt được ở mỗi bước, gọi \(R_i\) là số tổng phân biệt đạt được sau khi xét \(i\) phần tử, tổng số trạng thái được lưu là:

\[
R=\sum_{i=0}^{n}R_i.
\]

Vì mỗi tổng có thể sinh tối đa hai tổng kế tiếp, số chuyển tiếp được xét là \(O(R)\). Một cách cài đặt dùng tập hoặc bảng băm có thời gian kỳ vọng:

\[
O(R)
\]

nếu mỗi thao tác thêm/tra cứu có thời gian kỳ vọng \(O(1)\), và bộ nhớ \(O(\max_i R_i)\) nếu chỉ giữ hai lớp liên tiếp, hoặc \(O(R)\) nếu cần lưu toàn bộ lịch sử.

### 8.2. Khi nào quy hoạch động thưa có lợi?

Nếu \(R\ll nW\), lưu các tổng đạt được có thể giảm đáng kể thời gian và bộ nhớ.

Ví dụ, nếu các số đầu vào lớn và số lượng tổng khả thi nhỏ, tập trạng thái thực tế có thể thưa.

Nhưng nếu các số \(a_i\) tạo ra gần như mọi tổng từ 0 đến \(W\), thì:

\[
R=\Theta(nW)
\]

và cách lưu thưa không cải thiện bậc tiệm cận. Nó còn có thể chậm hơn do chi phí băm, cấp phát và lưu chỉ số.

### 8.3. Dừng sớm làm số trạng thái được tính nhỏ hơn nữa

Nếu chỉ cần trả lời có/không và tìm được tổng \(W\) sớm, thuật toán có thể dừng trước khi tính hết các trạng thái có thể đạt tới.

Khi đó cần phân biệt:

- \(R\): số trạng thái có thể đạt tới theo quan hệ chuyển.
- \(X\): số trạng thái thực sự được tính trước khi dừng.

Chi phí của lần chạy phụ thuộc \(X\), nhưng cận xấu nhất phải xét đầu vào khiến thuật toán cần xử lý nhiều trạng thái nhất.

## 9. Trạng thái danh nghĩa, đạt tới, phát hiện và mở rộng

Các thuật ngữ này cần được dùng nhất quán.

| Đại lượng | Ý nghĩa | Có thể dùng trong cận nào? |
|---|---|---|
| \(S_0\) | Tổng số trạng thái hình thức | Cận của thuật toán quét toàn bộ không gian |
| \(R_0\) | Số trạng thái đạt tới từ trạng thái ban đầu | Cận khi thuật toán phải duyệt toàn bộ vùng đạt tới |
| \(X\) | Số trạng thái được phát hiện/ghi nhận trong lần chạy | Chi phí thực nghiệm hoặc phân tích dừng sớm |
| \(U\) | Số trạng thái đã được mở rộng | Số lần sinh chuyển tiếp |
| \(A_U\) | Số chuyển tiếp được kiểm tra | Chi phí xử lý quan hệ giữa trạng thái |

Một phát biểu như “thuật toán chạy \(O(R)\)” cần nói rõ R là trạng thái đạt tới hay trạng thái được thăm, và chi phí xử lý chuyển tiếp có được tính hay không.

### 9.1. Vì sao số trạng thái đạt tới có thể phụ thuộc đầu vào?

Một đầu vào khác có thể:

- Kích hoạt nhiều nhánh điều kiện hơn.
- Làm xuất hiện thêm trạng thái con.
- Thay đổi số phần tử trùng lặp.
- Tạo ra nhiều giá trị trung gian khác nhau.
- Làm đồ thị có thành phần liên thông lớn hơn.

Do đó, \(R\) thường là một tham số phụ thuộc đầu vào. Trong phân tích xấu nhất theo \(n\), cần tìm:

\[
R_{\max}(n)=
\max_{|x|=n}R(x).
\]

Nếu \(R_{\max}(n)=\Theta(S_0(n))\), biểu diễn thưa không cải thiện cận xấu nhất, dù có thể cải thiện nhiều trên dữ liệu thực tế.

## 10. Độ thưa và thuật toán output-sensitive

Một thuật toán output-sensitive có thời gian được biểu diễn theo cả kích thước đầu vào và kích thước đầu ra.

Ví dụ, nếu thuật toán phải liệt kê \(k\) đối tượng thỏa điều kiện, chỉ riêng việc ghi kết quả đã cần \(\Omega(k)\) thời gian.

Một cận thường có dạng:

\[
T(n,k)=O(f(n)+k).
\]

Đối với dữ liệu thưa, số phần tử khác không \(z\) hoặc số trạng thái đạt tới \(R\) có thể đóng vai trò tham số đầu ra hoặc tham số cấu trúc.

Ví dụ:

- Liệt kê mọi cạnh của đồ thị: ít nhất \(\Omega(E)\) thời gian.
- Liệt kê mọi phần tử khác không của ma trận: ít nhất \(\Omega(z)\) thời gian.
- Xuất mọi trạng thái đạt tới: ít nhất \(\Omega(R)\) thời gian.
- Tìm mọi đường đi thỏa điều kiện: chi phí phải tính cả tổng độ dài đầu ra.

### 10.1. Không nhầm output-sensitive với average-case

Một cận \(O(n+z)\) theo số phần tử khác không không nhất thiết là cận trung bình. Nó có thể đúng cho mọi đầu vào nếu z được đo trên chính đầu vào đó.

Average-case cần phân phối xác suất. Output-sensitive chỉ nêu chi phí phụ thuộc vào lượng kết quả hoặc cấu trúc thực tế.

### 10.2. Output có thể lớn hơn đầu vào

Một thuật toán có thể có đầu ra kích thước lớn hơn nhiều so với đầu vào, chẳng hạn liệt kê tất cả các tập con của một tập \(n\) phần tử. Khi đó số đầu ra có thể là \(2^n\), nên bất kỳ thuật toán liệt kê đầy đủ nào cũng cần ít nhất \(\Omega(2^n)\) thời gian chỉ để ghi kết quả.

Cận theo kích thước đầu ra là cách mô tả chính xác hơn việc chỉ nói thuật toán “chậm”.

## 11. Liên hệ với phân tích tham số

Trong phân tích tham số, ta biểu diễn thời gian theo kích thước tổng thể \(n\) và một tham số \(k\) phản ánh cấu trúc hoặc độ khó riêng.

Ví dụ:

\[
T(n,k)=O(n+k^2)
\]

có thể hiệu quả khi \(k\) nhỏ so với \(n\), dù cận theo n trong trường hợp xấu nhất có thể lớn hơn.

Số phần tử khác không \(z\), số cạnh \(E\), số trạng thái đạt tới \(R\) hoặc số chuyển tiếp \(A_R\) có thể được dùng làm tham số cấu trúc.

### 11.1. Tham số phải được xác định từ đầu vào

Không thể chỉ đặt tên \(R\) cho một con số nhỏ quan sát được rồi kết luận thuật toán hiệu quả. Cần định nghĩa R một cách độc lập với việc thuật toán đã chạy xong, chẳng hạn:

- Số trạng thái có thể đạt tới từ tập khởi tạo.
- Số cạnh trong đồ thị.
- Số phần tử khác không trong ma trận.
- Số cặp quan hệ thực sự có mặt.

Sau đó chứng minh thuật toán có thời gian phụ thuộc vào tham số đó.

### 11.2. Cận theo R và cận theo n trả lời hai câu hỏi khác nhau

Một thuật toán có thể chạy:

\[
O(R+A_R)
\]

với \(R\le 2^n\). Cận này rất hữu ích nếu R nhỏ trong ứng dụng.

Nhưng nếu yêu cầu cận xấu nhất chỉ theo n, ta phải xét trường hợp \(R\) lớn nhất có thể. Khi đó có thể thu được cận \(O(2^n)\).

Hai phát biểu không mâu thuẫn; chúng dùng các tham số và mục tiêu khác nhau.

## 12. Cấu trúc thưa không luôn làm thuật toán nhanh hơn

Độ thưa chỉ có ích khi thuật toán có thể tận dụng nó.

### 12.1. Thuật toán vẫn quét toàn bộ miền

Nếu một ma trận được lưu dưới dạng đặc và thuật toán chạy hai vòng lặp trên mọi ô, thời gian vẫn là:

\[
\Theta(nm)
\]

kể cả khi gần như mọi ô bằng không.

Muốn có thời gian theo z, cần biểu diễn và thuật toán cho phép bỏ qua các ô không có dữ liệu.

### 12.2. Chi phí chỉ số và tra cứu

Một cấu trúc thưa có thể cần:

- Lưu chỉ số hàng và cột.
- Tìm kiếm trong danh sách hoặc cây.
- Băm khóa.
- Cấp phát đối tượng.
- Quản lý con trỏ.

Các chi phí này có thể khiến thao tác trên biểu diễn thưa chậm hơn thao tác trên mảng đặc ở mật độ vừa hoặc cao.

### 12.3. Phần cứng và tính cục bộ

Mảng đặc thường có bố trí liên tục trong bộ nhớ, giúp tận dụng cache và SIMD. Cấu trúc thưa có thể phải nhảy giữa các vị trí không liên tục, làm tăng cache miss và chi phí truy cập bộ nhớ.

Vì vậy, so sánh chỉ dựa trên số phép toán trừu tượng có thể không dự đoán đúng thời gian thực tế.

### 12.4. Độ thưa có thể thay đổi trong quá trình tính toán

Một ma trận đầu vào thưa có thể trở nên dày sau một phép biến đổi. Ví dụ, phép nhân hai ma trận thưa có thể tạo nhiều phần tử khác không hơn mỗi ma trận ban đầu.

Tương tự, một tập trạng thái ban đầu nhỏ có thể sinh ra một vùng trạng thái lớn sau nhiều bước.

Cần phân tích độ thưa của các cấu trúc trung gian và kết quả, không chỉ của đầu vào ban đầu.

## 13. Ví dụ tổng hợp: tìm các trạng thái đạt tới

Giả sử có một hệ thống trạng thái với:

\[
|S|=10^9
\]

trạng thái hình thức. Từ trạng thái ban đầu, thuật toán chỉ có thể đạt tới một vùng gồm \(R=50\,000\) trạng thái. Mỗi trạng thái được mở rộng có trung bình 3 chuyển tiếp.

Khi dùng danh sách chuyển tiếp hoặc sinh chuyển tiếp theo yêu cầu, số chuyển tiếp được xét xấp xỉ:

\[
A_R=3R=150\,000.
\]

Chi phí duyệt có dạng:

\[
T=O(R+A_R)
\]

theo số thao tác trạng thái và chuyển tiếp. Với các con số minh họa này, thuật toán xử lý khoảng 200.000 trạng thái và chuyển tiếp, thay vì quét \(10^9\) trạng thái.

Bộ nhớ cho tập đã thăm và hàng đợi là \(O(R)\).

Tuy nhiên, để kết luận đây là cận xấu nhất, cần chứng minh rằng với mọi đầu vào hợp lệ ở kích thước đang xét, số trạng thái đạt tới không vượt mức đã nêu. Nếu R chỉ là số quan sát ở một đầu vào thuận lợi, đây chỉ là mô tả lần chạy đó.

## 14. Quy trình phân tích một bài toán có dữ liệu hoặc trạng thái thưa

Có thể áp dụng các bước sau.

**Bước 1: Định nghĩa miền danh nghĩa.**

Nêu số vị trí, số đỉnh, số trạng thái hoặc số quan hệ tối đa. Gọi kích thước đó là N hoặc S.

**Bước 2: Định nghĩa lượng thực tế.**

Chọn đại lượng phù hợp như z, E, R, X hoặc A_R. Không dùng một ký hiệu cho nhiều ý nghĩa.

**Bước 3: Xác định cách mã hóa.**

Mô tả mảng đặc, danh sách, CSR, bảng băm, cây hoặc cách sinh trạng thái theo yêu cầu.

**Bước 4: Đếm công việc thực sự.**

Đếm số phần tử được quét, số trạng thái được phát hiện, số trạng thái được mở rộng và số chuyển tiếp được xét.

**Bước 5: Cộng chi phí cục bộ.**

Nếu mỗi trạng thái có chi phí xử lý \(c(s)\), dùng:

\[
T=\sum_{s\text{ được xử lý}}c(s)+
\text{chi phí chuyển tiếp}.
\]

**Bước 6: Phân tích bộ nhớ.**

Tính dữ liệu đầu vào, chỉ số, bảng đã thăm, hàng đợi và cấu trúc trung gian.

**Bước 7: Xác định loại bảo đảm.**

Đây là cận xấu nhất theo n, cận theo z/R, kỳ vọng theo phân phối hay thời gian thực nghiệm?

**Bước 8: Kiểm tra trường hợp dày nhất.**

Tìm đầu vào làm z hoặc R lớn nhất. Điều này cho cận xấu nhất theo kích thước danh nghĩa.

**Bước 9: So sánh biểu diễn và phần cứng.**

Nếu mục tiêu là thời gian thực tế, xem xét chi phí chỉ số, cache, cấp phát và I/O.

## 15. Những lỗi thường gặp

- **Đồng nhất kích thước danh nghĩa với số phần tử có mặt.** Ma trận \(n\times m\) có \(nm\) ô dù chỉ có z phần tử khác không.
- **Gọi mọi đồ thị ít cạnh là thưa mà không nêu tiêu chí.** Cần so sánh E với giới hạn \(\Theta(V^2)\).
- **Nhầm trạng thái đạt tới với trạng thái đã mở rộng.** Thuật toán có thể dừng trước khi xử lý hết vùng đạt tới.
- **Chỉ đếm trạng thái mà bỏ qua chuyển tiếp.** Một trạng thái có thể có rất nhiều cạnh đi ra.
- **Dùng \(O(R)\) khi mỗi trạng thái có chi phí lớn.** Phải cộng chi phí sinh và xử lý chuyển tiếp.
- **Giả định biểu diễn thưa luôn nhanh hơn.** Chi phí chỉ số, tra cứu và cache có thể làm nó chậm hơn.
- **Bỏ qua chi phí đọc đầu vào.** Duyệt vùng nhỏ không có nghĩa nạp toàn bộ tệp là miễn phí.
- **Dùng số trạng thái của một lần chạy làm cận xấu nhất.** Cần lấy cực đại trên mọi đầu vào có kích thước tương ứng.
- **Nhầm output-sensitive với average-case.** Một bên phụ thuộc kích thước đầu ra; bên kia phụ thuộc phân phối xác suất.
- **Không xét cấu trúc trung gian.** Đầu vào thưa có thể sinh ra trạng thái hoặc kết quả dày.
- **Không nêu đơn vị kích thước.** Số đỉnh, số cạnh, số byte và số trạng thái là các đại lượng khác nhau.
- **Quên bộ nhớ phụ.** Bảng đánh dấu toàn bộ miền có thể tốn \(O(S)\) dù chỉ thăm R trạng thái.

## 16. Bài tập tự kiểm tra

### Bài 1: Mật độ ma trận

Một ma trận có \(2000\) hàng, \(3000\) cột và \(12\,000\) phần tử khác không. Mật độ là bao nhiêu?

**Lời giải.**

Tổng số vị trí là:

\[
2000\cdot3000=6\,000\,000.
\]

Mật độ:

\[
\rho=\frac{12\,000}{6\,000\,000}=0.002=0.2\%.
\]

### Bài 2: Bộ nhớ CSR

Ma trận có \(n\) hàng và \(z\) phần tử khác không. Bỏ qua hằng số kích thước mỗi từ, bộ nhớ CSR có bậc nào?

**Lời giải.** CSR lưu z giá trị, z chỉ số cột và \(n+1\) con trỏ hàng, nên bộ nhớ là:

\[
\Theta(n+z).
\]

### Bài 3: BFS trên vùng đạt tới

Một đồ thị có \(V=10^6\), nhưng từ nguồn chỉ có \(V_s=500\) đỉnh đạt tới và tổng cộng \(E_s=1200\) cạnh được quét. BFS dùng danh sách kề có chi phí duyệt nào?

**Lời giải.**

\[
O(V_s+E_s)=O(500+1200).
\]

Cần cộng chi phí đọc toàn bộ dữ liệu nếu đồ thị chưa được nạp hoặc không thể truy cập trực tiếp.

### Bài 4: Trạng thái quy hoạch động

Bảng DP có \((n+1)(W+1)\) trạng thái danh nghĩa. Một cách memoization chỉ tính R trạng thái và xét A_R chuyển tiếp. Cận thời gian tổng quát là gì nếu chi phí cục bộ mỗi trạng thái là O(1)?

**Lời giải.**

\[
O(R+A_R).
\]

Nếu mỗi trạng thái có số chuyển tiếp bị chặn bởi hằng số, \(A_R=O(R)\) và thời gian là \(O(R)\).

### Bài 5: Đếm trạng thái sai

Một thuật toán tìm kiếm dừng ngay khi tìm thấy mục tiêu. Số trạng thái được mở rộng trong lần chạy là 100, nhưng có 10.000 trạng thái có thể đạt tới. Có thể nói toàn bộ vùng đạt tới có kích thước 100 không?

**Lời giải.** Không. 100 là số trạng thái đã mở rộng trong lần chạy đó. Tập trạng thái đạt tới có thể lớn hơn nhiều.

### Bài 6: Khi biểu diễn thưa không lợi

Một ma trận \(n\times n\) có 90% phần tử khác không. Vì sao CSR chưa chắc tiết kiệm bộ nhớ hoặc thời gian?

**Lời giải.** CSR phải lưu thêm chỉ số cột và con trỏ hàng. Với mật độ cao, phần chỉ số có thể làm bộ nhớ lớn hơn ma trận đặc; truy cập gián tiếp và cache miss cũng có thể làm thời gian chậm hơn.

### Bài 7: Output-sensitive

Một thuật toán liệt kê mọi cạnh của đồ thị có E cạnh. Vì sao thời gian không thể nhỏ hơn \(\Omega(E)\) nếu phải xuất tất cả cạnh?

**Lời giải.** Chỉ riêng việc ghi E cạnh đã cần ít nhất thời gian tỷ lệ với kích thước đầu ra, nên có cận \(\Omega(E)\).

### Bài 8: Cận xấu nhất theo R

Một thuật toán có thời gian \(O(R+A_R)\). Để viết cận chỉ theo kích thước n, cần làm gì?

**Lời giải.** Phải tìm cận trên lớn nhất của R và A_R trên mọi đầu vào kích thước n. Nếu số trạng thái đạt tới có thể bằng toàn bộ không gian hình thức, cận theo n phải phản ánh trường hợp đó.

### Bài 9: Chi phí đầu vào

BFS chỉ thăm một thành phần nhỏ, nhưng chương trình phải đọc tuần tự toàn bộ tệp cạnh trước khi bắt đầu. Tổng thời gian có thể được mô tả thế nào?

**Lời giải.** Tách thời gian nạp dữ liệu \(O(V+E)\) khỏi thời gian duyệt thành phần \(O(V_s+E_s)\). Tổng thời gian gồm cả hai phần.

## 17. Kết luận

Độ thưa và số trạng thái thực sự đạt tới giúp mô tả công việc của thuật toán sát với cấu trúc dữ liệu và đường thực thi. Với ma trận, số phần tử khác không z có thể nhỏ hơn nhiều so với \(nm\). Với đồ thị hoặc không gian trạng thái, số đỉnh đạt tới và số chuyển tiếp được xét có thể nhỏ hơn nhiều so với toàn bộ miền danh nghĩa.

Một phân tích rõ ràng cần phân biệt kích thước danh nghĩa, kích thước biểu diễn, số trạng thái đạt tới, số trạng thái được phát hiện, số trạng thái được mở rộng và số chuyển tiếp đã xét. Khi thuật toán tận dụng được cấu trúc thưa, thời gian có thể được biểu diễn theo z, R hoặc A_R thay vì chỉ theo kích thước cực đại.

Tuy nhiên, lợi ích phụ thuộc vào cách biểu diễn và thao tác. Thuật toán quét toàn bộ ma trận vẫn tốn \(O(nm)\); cấu trúc thưa có chi phí chỉ số và truy cập gián tiếp; đầu vào thưa có thể sinh ra trạng thái hoặc kết quả dày. Cuối cùng, cận theo số trạng thái thực tế không thay thế cận xấu nhất: phải xác định giá trị lớn nhất mà các tham số thưa có thể đạt trên những đầu vào hợp lệ.
