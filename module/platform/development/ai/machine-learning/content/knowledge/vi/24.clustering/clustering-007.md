# Spectral clustering và biểu diễn quan hệ giữa các mẫu

Không phải lúc nào các cụm dữ liệu cũng có dạng hình cầu hoặc tách biệt bằng ranh giới tuyến tính. Một tập điểm có thể tạo thành hai vòng tròn lồng nhau, hai dải cong hoặc các nhóm liên kết qua những quan hệ lân cận phức tạp. Trong các trường hợp đó, K-means có thể thất bại vì nó ưu tiên nhóm quanh tâm cụm và dùng khoảng cách Euclidean trực tiếp.

**Spectral clustering** giải quyết bài toán bằng cách biểu diễn dữ liệu thành một đồ thị tương đồng: mỗi mẫu là một nút, cạnh biểu thị mức độ giống nhau hoặc quan hệ giữa hai mẫu. Thuật toán dùng phổ trị riêng của ma trận Laplacian để tìm một biểu diễn mới, trong đó các mẫu có liên kết mạnh có xu hướng nằm gần nhau. Sau đó, một thuật toán phân cụm như K-means được áp dụng trên biểu diễn phổ.

Điểm cốt lõi của phương pháp là **cách xây dựng đồ thị**. Nếu cạnh không phản ánh đúng quan hệ trong dữ liệu, phổ của đồ thị cũng không thể tạo ra cụm có ý nghĩa.

Bài học thuộc chương **Phân cụm** của module **AI_MACHINE_LEARNING**. Module hướng dẫn chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài này tập trung vào việc biểu diễn quan hệ giữa các mẫu bằng đồ thị, xây dựng ma trận tương đồng, phân tích Laplacian và đánh giá kết quả spectral clustering.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao cần biểu diễn quan hệ giữa các mẫu bằng đồ thị.
2. Phân biệt ma trận khoảng cách, ma trận tương đồng và ma trận kề.
3. Xây dựng đồ thị bằng RBF kernel, k-nearest neighbors và quan hệ có sẵn.
4. Hiểu vai trò của degree matrix và graph Laplacian.
5. Phân biệt unnormalized, symmetric normalized và random-walk Laplacian.
6. Mô tả quy trình eigenvector embedding và bước gán nhãn cụm.
7. Hiểu mối liên hệ giữa spectral clustering, graph cut và normalized cut.
8. Chọn số cụm qua eigengap và kiểm tra độ nhạy theo cách xây dựng đồ thị.
9. Dùng scikit-learn cho dữ liệu đặc trưng hoặc affinity matrix có sẵn.
10. Đánh giá giới hạn tính toán, dữ liệu mới, đồ thị rời rạc và các nguy cơ leakage.

## 2. Vì sao cần biểu diễn quan hệ giữa các mẫu?

Nhiều thuật toán phân cụm dựa trên khoảng cách trực tiếp giữa các vector đặc trưng. Cách này hiệu quả khi cấu trúc cụm phù hợp với metric và hình dạng nhóm tương đối đơn giản. Nhưng trong dữ liệu thực tế, quan hệ giữa hai mẫu đôi khi được mô tả tốt hơn bằng liên kết hoặc độ tương đồng.

### 2.1. Cụm không lồi hoặc có hình dạng phức tạp

Hãy tưởng tượng hai nhóm điểm tạo thành hai vòng tròn đồng tâm. Các điểm thuộc cùng một vòng có thể gần nhau theo đường cong nhưng hai điểm ở hai vòng có thể gần nhau theo khoảng cách Euclidean nếu chúng nằm cạnh nhau theo hướng xuyên tâm.

K-means tìm tâm và phân chia theo khoảng cách tới tâm. Nó có thể chia vòng thành các phần thay vì nhận ra mỗi vòng là một cụm. Spectral clustering có thể biểu diễn các liên kết cục bộ dọc theo từng vòng; phổ của đồ thị sau đó giúp tách hai cấu trúc.

### 2.2. Dữ liệu có quan hệ sẵn

Không phải lúc nào quan hệ cũng cần suy ra từ vector đặc trưng. Có thể đã có:

- Mạng lưới bạn bè, theo dõi hoặc cộng tác.
- Quan hệ trích dẫn giữa bài báo.
- Quan hệ đồng mua hoặc cùng sử dụng dịch vụ.
- Liên kết giữa các trang web.
- Kết nối giữa thiết bị trong mạng.
- Quan hệ tiếp giáp giữa các khu vực địa lý.

Trong các bài toán này, đồ thị là biểu diễn tự nhiên của dữ liệu. Một cạnh có thể cho biết hai đối tượng có liên hệ, còn trọng số cạnh biểu thị cường độ quan hệ.

### 2.3. Từ vector sang đồ thị

Với \(n\) mẫu \(x_1,\ldots,x_n\), tạo đồ thị:

\[
G=(V,E,W),
\]

trong đó:

- \(V\): tập nút, mỗi nút tương ứng một mẫu.
- \(E\): tập cạnh nối các cặp nút có quan hệ.
- \(W\): ma trận trọng số, trong đó \(w_{ij}\) biểu thị độ mạnh của quan hệ giữa mẫu i và j.

Nếu hai mẫu rất giống nhau, ta muốn \(w_{ij}\) lớn. Nếu chúng không liên quan, trọng số có thể bằng 0 hoặc rất nhỏ.

### 2.4. Đồ thị không phải ma trận khoảng cách

Hai khái niệm cần phân biệt:

- **Distance matrix** \(D\): \(d_{ij}\) càng nhỏ thì hai mẫu càng gần.
- **Affinity/similarity matrix** \(W\): \(w_{ij}\) càng lớn thì hai mẫu càng giống hoặc liên kết càng mạnh.

Spectral clustering thường sử dụng affinity matrix hoặc adjacency matrix có trọng số. Không đưa trực tiếp ma trận khoảng cách vào nơi yêu cầu ma trận tương đồng: khoảng cách lớn sẽ bị hiểu nhầm thành quan hệ mạnh nếu không chuyển đổi.

## 3. Xây dựng ma trận tương đồng

Chất lượng spectral clustering phụ thuộc nhiều vào việc chọn cách nối các nút và gán trọng số cạnh. Có ba cách xây dựng phổ biến: dùng kernel trên mọi cặp mẫu, dùng k-nearest neighbors và dùng quan hệ có sẵn.

### 3.1. RBF/Gaussian similarity

Với hai vector \(x_i\) và \(x_j\), một hàm tương đồng thường dùng là Gaussian RBF:

\[
\boxed{
w_{ij}=
\exp\left(
-\frac{\|x_i-x_j\|^2}{2\sigma^2}
\right)
}
\]

Trong đó \(\sigma>0\) điều khiển phạm vi tương đồng:

- Nếu hai mẫu trùng nhau, \(w_{ij}=1\).
- Nếu khoảng cách tăng, trọng số giảm dần về 0.
- \(\sigma\) nhỏ làm quan hệ chỉ mạnh với các điểm rất gần.
- \(\sigma\) lớn khiến nhiều cặp điểm có trọng số tương đối cao.

Một cách tham số hóa tương đương thường gặp là:

\[
w_{ij}=\exp(-\gamma\|x_i-x_j\|^2),
\qquad
\gamma=\frac{1}{2\sigma^2}.
\]

### 3.2. Ảnh hưởng của bandwidth

Nếu \(\sigma\) quá nhỏ:

- Phần lớn cạnh có trọng số gần 0.
- Đồ thị có thể bị rời rạc thành nhiều thành phần.
- Một số nút có thể không có láng giềng.
- Cụm có thể bị chia vụn.

Nếu \(\sigma\) quá lớn:

- Trọng số giữa nhiều cặp gần giống nhau.
- Đồ thị trở nên gần như đầy đủ và ít phân biệt.
- Ranh giới giữa các nhóm có thể bị làm mờ.
- Tính toán ma trận dày trở nên tốn kém.

Bandwidth cần được chọn theo thang đo và mật độ dữ liệu, thường thông qua validation nội bộ, phân tích độ nhạy hoặc quy tắc dựa trên khoảng cách lân cận. Không có một giá trị sigma tốt cho mọi tập dữ liệu.

### 3.3. k-nearest-neighbor graph

Thay vì nối mọi cặp mẫu, có thể nối mỗi nút với \(k\) láng giềng gần nhất. Gọi \(\mathcal N_k(i)\) là tập k láng giềng của nút i. Đồ thị có thể được xây dựng từ quan hệ:

\[
w_{ij}>0
\quad\text{khi}\quad
j\in\mathcal N_k(i).
\]

Trọng số cạnh có thể:

- Bằng 1 nếu có kết nối.
- Dùng RBF similarity giữa hai nút được nối.
- Dùng một hàm tương đồng cục bộ theo khoảng cách.

Ưu điểm là đồ thị thưa hơn, thường chỉ có khoảng \(O(nk)\) cạnh có hướng trước khi đối xứng hóa, giúp tiết kiệm bộ nhớ và hỗ trợ eigen solver sparse.

### 3.4. Đối xứng hóa đồ thị kNN

Quan hệ kNN ban đầu có thể có hướng: j là láng giềng của i nhưng i không nhất thiết là láng giềng của j. Spectral clustering cổ điển thường dùng đồ thị vô hướng với ma trận tương đồng đối xứng. Có hai quy tắc phổ biến:

- **Union/symmetric kNN:** nối i và j nếu một trong hai nút xem nút còn lại là láng giềng.
- **Mutual kNN:** chỉ nối i và j nếu cả hai cùng xem nhau là láng giềng.

Union kNN tạo đồ thị kết nối rộng hơn, ít cô lập nút hơn nhưng có thể thêm cạnh dài. Mutual kNN chặt chẽ hơn, loại bớt cạnh yếu nhưng có thể làm đồ thị rời rạc.

Khi đối xứng hóa, trọng số có thể được gộp bằng max, average hoặc quy tắc phù hợp. Phải định nghĩa rõ quy tắc để có thể tái lập.

### 3.5. Local scaling và mật độ không đồng đều

Một bandwidth toàn cục có thể không phù hợp nếu dữ liệu có vùng rất dày và vùng rất thưa. Một lựa chọn là dùng local scaling:

\[
w_{ij}=
\exp\left(
-\frac{d(x_i,x_j)^2}
{\sigma_i\sigma_j}
\right),
\]

trong đó \(\sigma_i\) là khoảng cách từ điểm i tới một láng giềng tham chiếu, chẳng hạn láng giềng thứ k. Cách này điều chỉnh độ rộng kernel theo mật độ địa phương.

Local scaling có thể giúp biểu diễn các cụm có mật độ khác nhau, nhưng cũng thêm một tham số k và làm việc diễn giải phức tạp hơn. Cần so sánh với RBF bandwidth toàn cục.

### 3.6. Dùng quan hệ có sẵn

Nếu đã có mạng quan hệ, có thể xây W trực tiếp từ trọng số cạnh:

- Cường độ tương tác giữa hai tài khoản.
- Số lần hai sản phẩm được mua cùng.
- Số lần hai bài báo trích dẫn lẫn nhau sau khi quy định cách đối xứng hóa.
- Mức tiếp giáp hoặc kết nối giữa hai khu vực.

Trọng số cần không âm trong Laplacian chuẩn. Nếu quan hệ có hướng, cần quyết định có đối xứng hóa hay dùng một phương pháp spectral dành cho đồ thị có hướng. Nếu cạnh có trọng số âm, Laplacian thông thường không còn áp dụng trực tiếp; cần mô hình signed graph phù hợp.
## 4. Degree matrix và Graph Laplacian

Sau khi xây dựng affinity matrix \(W\), ta cần biểu diễn cấu trúc kết nối của đồ thị bằng một ma trận phù hợp cho phân tích phổ.

### 4.1. Adjacency/affinity matrix

Với đồ thị vô hướng có trọng số:

\[
W=[w_{ij}]\in\mathbb R^{n\times n}.
\]

Thông thường:

- \(w_{ij}=w_{ji}\): ma trận đối xứng.
- \(w_{ij}\ge0\): trọng số không âm.
- \(w_{ii}=0\) trong đồ thị không có self-loop.
- \(w_{ij}=0\) nếu không có cạnh giữa i và j.

Đường chéo có thể được xử lý khác nhau tùy thuật toán và thư viện. Với đồ thị lân cận, thường đặt self-loop bằng 0 để một nút không tự làm tăng degree của chính nó.

### 4.2. Degree matrix

Degree của nút i là tổng trọng số các cạnh đi ra khỏi nút:

\[
d_i=\sum_{j=1}^{n}w_{ij}.
\]

Degree matrix là ma trận đường chéo:

\[
D=\operatorname{diag}(d_1,d_2,\ldots,d_n).
\]

Nút có degree lớn kết nối mạnh hoặc với nhiều nút khác. Degree thấp biểu thị nút ít liên kết; degree bằng 0 là nút cô lập.

### 4.3. Unnormalized graph Laplacian

Graph Laplacian không chuẩn hóa:

\[
\boxed{L=D-W}.
\]

L là ma trận đối xứng, nửa xác định dương khi W đối xứng và không âm. Với vector \(f\in\mathbb R^n\):

\[
f^TLf=
\frac12\sum_{i,j=1}^{n}
w_{ij}(f_i-f_j)^2.
\]

Công thức cho thấy nếu hai nút được nối bằng cạnh trọng số lớn, việc gán giá trị f rất khác nhau cho chúng sẽ làm năng lượng Laplacian tăng. Các vector có biến thiên nhỏ trên những cạnh mạnh có năng lượng thấp.

### 4.4. Normalized Laplacian

Degree có thể khác nhau rất lớn giữa các nút. Nếu dùng L không chuẩn hóa, vùng có degree cao có thể chi phối cấu trúc phổ. Có hai dạng chuẩn hóa thường gặp.

**Symmetric normalized Laplacian:**

\[
\boxed{
L_{\mathrm{sym}}=
D^{-1/2}LD^{-1/2}
=I-D^{-1/2}WD^{-1/2}
}.
\]

**Random-walk normalized Laplacian:**

\[
\boxed{
L_{\mathrm{rw}}=
D^{-1}L
=I-D^{-1}W
}.
\]

Các công thức dùng nghịch đảo degree chỉ áp dụng trực tiếp khi các nút có degree dương. Nút cô lập cần được xử lý riêng hoặc theo quy ước của thư viện.

### 4.5. So sánh ba Laplacian

| Ma trận | Công thức | Đặc điểm |
| --- | --- | --- |
| Unnormalized | \(L=D-W\) | Giữ trực tiếp ảnh hưởng của degree. |
| Symmetric normalized | \(L_{\mathrm{sym}}=I-D^{-1/2}WD^{-1/2}\) | Đối xứng, thuận tiện cho eigen decomposition và giảm ảnh hưởng chênh lệch degree. |
| Random-walk normalized | \(L_{\mathrm{rw}}=I-D^{-1}W\) | Liên hệ với toán tử chuyển trạng thái của random walk; thường không đối xứng nhưng có phổ liên hệ với dạng symmetric khi degree dương. |

Không có một dạng Laplacian luôn tốt nhất. Lựa chọn phụ thuộc cách xây dựng graph, phân bố degree và mục tiêu phân cụm.

### 4.6. Ví dụ ma trận nhỏ

Giả sử có ba nút với cạnh 1–2 trọng số 2 và cạnh 2–3 trọng số 1:

\[
W=
\begin{bmatrix}
0&2&0\\
2&0&1\\
0&1&0
\end{bmatrix}.
\]

Degree:

\[
D=
\begin{bmatrix}
2&0&0\\
0&3&0\\
0&0&1
\end{bmatrix}.
\]

Do đó:

\[
L=D-W=
\begin{bmatrix}
2&-2&0\\
-2&3&-1\\
0&-1&1
\end{bmatrix}.
\]

L thể hiện quan hệ kết nối: hai nút 1 và 2 có liên kết mạnh hơn cặp 2 và 3.

### 4.7. Nút cô lập và thành phần liên thông

Nếu \(d_i=0\), nút i không có cạnh. Khi đó:

- Công thức \(D^{-1}\) và \(D^{-1/2}\) không xác định tại nút đó.
- Nút cô lập không cung cấp quan hệ để xác định cụm cùng các nút khác.
- Nếu có nhiều thành phần liên thông, graph có thể biểu diễn nhiều nhóm tách biệt hoàn toàn.

Cần phân biệt thành phần liên thông có ý nghĩa nghiệp vụ với sự rời rạc do chọn k quá nhỏ hoặc bandwidth quá hẹp. Không tự động nối các thành phần chỉ để thuật toán chạy; trước hết phải xem nguyên nhân và ý nghĩa của việc không có cạnh.

## 5. Vì sao trị riêng và vector riêng giúp tìm cụm?

Spectral clustering dùng các vector riêng của Laplacian để tạo biểu diễn mới. Trực giác là các vector riêng ứng với trị riêng nhỏ mô tả những cách gán giá trị biến thiên chậm trên các cạnh mạnh của đồ thị.

### 5.1. Eigenvalue và eigenvector

Với ma trận Laplacian L, giải bài toán:

\[
Lu=\lambda u,
\]

trong đó:

- \(\lambda\) là trị riêng.
- \(u\) là vector riêng tương ứng.

Các trị riêng của Laplacian đối xứng không âm khi graph có trọng số không âm. Trị riêng nhỏ gắn với những vector có năng lượng Laplacian thấp.

Với symmetric normalized Laplacian và degree dương, các trị riêng nằm trong khoảng từ 0 đến 2. Unnormalized Laplacian không có cùng cận trên cố định vì phổ còn phụ thuộc trọng số và degree của graph.

### 5.2. Vector hằng và trị riêng 0

Với đồ thị vô hướng, không âm:

\[
L\mathbf 1=0,
\]

trong đó \(\mathbf 1\) là vector toàn số 1. Vì vậy, 0 là một trị riêng của L.

Nếu đồ thị có đúng C thành phần liên thông, số trị riêng bằng 0 của L (tính cả bội số) bằng C. Các vector riêng tương ứng có thể được tạo từ vector chỉ thị của từng thành phần liên thông.

Điều này cho một kết quả quan trọng: nếu graph tách thành C thành phần liên thông, cấu trúc graph đã chỉ ra C nhóm rời nhau. Trong thực tế, graph thường liên thông nhưng có các vùng kết nối yếu; các trị riêng nhỏ tiếp theo mô tả những phân tách gần đúng.

### 5.3. Năng lượng Laplacian

Với vector \(f\):

\[
f^TLf=
\frac12\sum_{i,j}w_{ij}(f_i-f_j)^2.
\]

Nếu f gán giá trị gần nhau cho các nút được nối mạnh, tổng này nhỏ. Một vector riêng có trị riêng thấp vì thế thường thay đổi chậm dọc theo các cạnh mạnh.

Khi lấy nhiều vector riêng nhỏ nhất, ta tạo tọa độ mới cho mỗi nút. Các nút cùng vùng kết nối có thể gần nhau trong không gian embedding ngay cả khi hình dạng cụm ban đầu không lồi.

### 5.4. Liên hệ với graph cut

Với phân hoạch hai nhóm A và B, cut giữa hai nhóm:

\[
\operatorname{cut}(A,B)=
\sum_{i\in A,j\in B}w_{ij}.
\]

Một phân hoạch tốt nên có cạnh mạnh bên trong từng nhóm và ít cạnh mạnh nối giữa hai nhóm. Tuy nhiên, chỉ tối thiểu cut có thể tạo ra nghiệm tầm thường: cô lập một nút có degree nhỏ để cut rất thấp.

Các tiêu chí RatioCut và Normalized Cut thêm yếu tố chuẩn hóa theo kích thước hoặc tổng degree của nhóm.

**RatioCut:**

\[
\operatorname{RatioCut}(A,B)=
\operatorname{cut}(A,B)
\left(\frac1{|A|}+\frac1{|B|}\right).
\]

**Normalized Cut:**

\[
\operatorname{Ncut}(A,B)=
\operatorname{cut}(A,B)
\left(\frac1{\operatorname{vol}(A)}
+\frac1{\operatorname{vol}(B)}\right),
\]

trong đó:

\[
\operatorname{vol}(A)=\sum_{i\in A}d_i.
\]

Chuẩn hóa giúp tránh tạo nhóm rất nhỏ chỉ vì chúng có ít kết nối.

### 5.5. Relaxation dẫn tới bài toán trị riêng

Tối ưu graph cut rời rạc là bài toán khó. Spectral clustering thay biến chỉ thị rời rạc bằng vector thực liên tục, giải bài toán tối ưu thư giãn qua eigen decomposition rồi chuyển embedding về nhãn cụm.

- RatioCut liên hệ với eigenvector của unnormalized Laplacian.
- Normalized Cut liên hệ với generalized eigenproblem hoặc normalized Laplacian.

Đây là lý do spectral clustering dùng các vector riêng của L hoặc Laplacian chuẩn hóa thay vì chạy K-means trực tiếp trên dữ liệu gốc.

## 6. Quy trình Spectral Clustering

Một quy trình phổ biến cho normalized spectral clustering gồm các bước sau:

1. Chuẩn bị dữ liệu và định nghĩa metric.
2. Xây dựng affinity matrix W.
3. Tạo degree matrix D và normalized Laplacian.
4. Tìm K vector riêng ứng với K trị riêng nhỏ nhất.
5. Tạo embedding phổ cho từng mẫu.
6. Chuẩn hóa hàng của embedding trong biến thể symmetric normalized.
7. Dùng K-means hoặc phương pháp gán nhãn khác để tạo k cụm.

### 6.1. Chọn k vector riêng

Giả sử cần tìm \(K\) cụm. Với symmetric normalized Laplacian, chọn \(K\) vector riêng trực chuẩn ứng với \(K\) trị riêng nhỏ nhất:

\[
U=[u_1,u_2,\ldots,u_K]\in\mathbb R^{n\times K}.
\]

Mỗi hàng của U tương ứng một mẫu gốc, nhưng tọa độ của nó giờ nằm trong không gian phổ K chiều.

### 6.2. Row normalization

Trong thuật toán normalized spectral clustering kiểu Ng–Jordan–Weiss, chuẩn hóa từng hàng:

\[
y_i=
\frac{U_{i,:}}{\|U_{i,:}\|_2}.
\]

Gọi Y là ma trận sau chuẩn hóa. Bước này đưa các hàng về mặt cầu đơn vị, giảm ảnh hưởng của độ lớn vector embedding và tập trung vào hướng của chúng.

Nếu một hàng có norm bằng 0 hoặc rất gần 0 do graph/embedding suy biến, cần xử lý theo quy tắc số học ổn định thay vì chia trực tiếp cho 0.

### 6.3. Gán cụm trong không gian phổ

Áp dụng K-means lên các hàng của Y:

\[
\text{cluster}(i)=
\operatorname{KMeans}(y_i,K).
\]

K-means ở bước cuối hoạt động trên embedding phổ, không phải trực tiếp trên vector đặc trưng gốc. Các mẫu có quan hệ graph tương tự có xu hướng nằm gần nhau trong không gian mới.

### 6.4. Các biến thể thuật toán

Spectral clustering không chỉ có một công thức duy nhất:

- Dùng unnormalized Laplacian rồi lấy eigenvectors nhỏ nhất.
- Dùng generalized eigenproblem \(Lu=\lambda Du\).
- Dùng symmetric normalized Laplacian rồi row-normalize embedding.
- Dùng random-walk Laplacian với một quy tắc gán cụm phù hợp.

Các biến thể có liên hệ nhưng không phải lúc nào cũng cho kết quả giống nhau, đặc biệt khi degree không đồng đều. Khi dùng thư viện, cần hiểu nó sử dụng dạng Laplacian và quy tắc gán nhãn nào.

### 6.5. Sơ đồ quy trình

~~~mermaid
flowchart TD
    A["Dữ liệu hoặc quan hệ có sẵn"] --> B["Chuẩn hóa và chọn metric"]
    B --> C["Xây dựng affinity graph W"]
    C --> D["Degree matrix D"]
    D --> E["Graph Laplacian"]
    E --> F["Eigen decomposition"]
    F --> G["Chọn K eigenvectors"]
    G --> H["Spectral embedding và row normalization"]
    H --> I["K-means hoặc label assignment"]
    I --> J["Nhãn cụm và đánh giá"]
~~~

## 7. Chọn số cụm bằng Eigengap

Trong nhiều bài toán, số cụm \(K\) chưa được biết trước. Một gợi ý dựa trên phổ là eigengap heuristic.

### 7.1. Trị riêng sắp xếp tăng dần

Gọi các trị riêng của Laplacian là:

\[
0\le\lambda_1\le\lambda_2\le\cdots\le\lambda_n.
\]

Nếu graph có cấu trúc gồm K nhóm kết nối mạnh và ít liên kết giữa nhóm, thường có K trị riêng đầu tương đối nhỏ, sau đó xuất hiện khoảng cách lớn hơn:

\[
\operatorname{gap}(K)=\lambda_{K+1}-\lambda_K.
\]

Chọn K tại một eigengap lớn trong dãy trị riêng đầu có thể là một chỉ báo về số cụm.

### 7.2. Ví dụ minh họa

Giả sử các trị riêng đầu tiên là:

| Chỉ số | Trị riêng |
| ---: | ---: |
| 1 | 0,00 |
| 2 | 0,02 |
| 3 | 0,04 |
| 4 | 0,07 |
| 5 | 0,72 |
| 6 | 0,81 |

Khoảng cách giữa \(\lambda_4\) và \(\lambda_5\) là 0,65, lớn hơn các khoảng trước. Điều này gợi ý thử K=4.

Đây chỉ là minh họa. Một eigengap lớn không tự chứng minh có đúng bốn nhóm tự nhiên; cần kiểm tra đồ thị, embedding và độ ổn định của kết quả.

### 7.3. Khi graph có nhiều thành phần liên thông

Nếu graph có đúng K thành phần liên thông, Laplacian có K trị riêng bằng 0. Trong trường hợp lý tưởng, số thành phần liên thông chính là số cụm rời nhau theo graph.

Nhưng nếu graph bị rời rạc do k quá nhỏ hoặc bandwidth quá hẹp, số trị riêng 0 có thể phản ánh lỗi thiết kế graph thay vì cấu trúc nhóm có ý nghĩa. Cần kiểm tra số thành phần liên thông và phân bố kích thước của chúng.

### 7.4. Eigengap không phải tiêu chí duy nhất

Nên kết hợp:

- Ý nghĩa nghiệp vụ của số nhóm.
- Độ ổn định khi thay kNN neighbors, sigma hoặc cách đối xứng hóa.
- Silhouette trên không gian phù hợp.
- Davies–Bouldin hoặc Calinski–Harabasz nếu giả định metric của chúng hợp lý.
- Độ ổn định cụm khi thay seed hoặc lấy mẫu con.
- ARI/NMI nếu có nhãn tham chiếu bên ngoài và chỉ dùng cho đánh giá.

Không chọn K chỉ bằng một biểu đồ eigengap mà bỏ qua chất lượng graph.

## 8. Tham số của đồ thị và độ nhạy

Spectral clustering có hai nhóm lựa chọn: cách xây graph và cách phân cụm embedding. Một mô hình có thể thay đổi đáng kể chỉ vì đổi một tham số của graph.

### 8.1. Số láng giềng k

Với kNN graph:

- k nhỏ: cạnh ít, graph thưa, có thể xuất hiện nhiều thành phần rời.
- k lớn: graph dày, các nhóm có thể nối qua cầu yếu hoặc cạnh dài.
- k quá lớn: cấu trúc cục bộ bị làm mờ.

Nên thử một dải k hợp lý và kiểm tra connectivity, degree distribution, eigengap và độ ổn định cụm.

### 8.2. Bandwidth sigma hoặc gamma

Với RBF:

- sigma nhỏ/gamma lớn: tương đồng giảm nhanh theo khoảng cách.
- sigma lớn/gamma nhỏ: tương đồng giảm chậm, nhiều cặp được nối mạnh hơn.

Không chọn gamma bằng cách xem test. Có thể thử lưới trên train hoặc dùng quy tắc khoảng cách lân cận, rồi kiểm tra độ nhạy của cụm.

### 8.3. Union hay mutual kNN

Union kNN thường tăng connectivity; mutual kNN ưu tiên quan hệ hai chiều. Nếu mutual kNN làm graph rời rạc, cần xem các thành phần có ý nghĩa hay do k quá nhỏ. Nếu union kNN tạo cạnh dài bất thường, cần kiểm tra điểm ngoại lệ và mật độ.

### 8.4. Trọng số cạnh

Đồ thị nhị phân đặt mọi cạnh cùng trọng số 1. Đồ thị có trọng số dùng độ tương đồng để phân biệt cạnh mạnh và yếu. Hai cách có thể tạo phổ khác nhau:

- Binary graph tập trung vào việc có quan hệ hay không.
- Weighted graph giữ thêm cường độ quan hệ.

Nếu trọng số bị chi phối bởi một số giá trị cực lớn, có thể cần biến đổi hoặc chuẩn hóa theo quy tắc có căn cứ. Không chuẩn hóa một cách máy móc vì điều đó có thể thay đổi ý nghĩa tương đối của cạnh.

### 8.5. Degree distribution

Trước khi phân cụm, nên xem:

- Histogram hoặc phân vị degree.
- Số nút cô lập.
- Số thành phần liên thông.
- Kích thước thành phần lớn nhất và nhỏ nhất.
- Tỷ lệ cạnh yếu và cạnh mạnh.

Một graph có degree rất lệch có thể cần normalized Laplacian hoặc local scaling. Tuy nhiên, chuẩn hóa không thể sửa một graph được xây dựng sai về mặt nghiệp vụ.

## 9. Python với scikit-learn

scikit-learn cung cấp SpectralClustering để thực hiện quy trình từ affinity graph đến nhãn cụm. Người học cần xác định đầu vào là vector đặc trưng hay ma trận tương đồng đã xây dựng.

### 9.1. Spectral clustering với kNN graph

Ví dụ dùng dữ liệu hai vòng cong tổng hợp:

~~~python
from sklearn.datasets import make_moons
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import SpectralClustering


X, _ = make_moons(
    n_samples=500,
    noise=0.06,
    random_state=42,
)

X_scaled = StandardScaler().fit_transform(X)

model = SpectralClustering(
    n_clusters=2,
    affinity="nearest_neighbors",
    n_neighbors=12,
    assign_labels="kmeans",
    random_state=42,
)

cluster_labels = model.fit_predict(X_scaled)
print(cluster_labels[:20])
~~~

Ví dụ giả định dữ liệu hai chiều có cấu trúc phi lồi. Nhãn do make_moons trả về chỉ phục vụ tạo dữ liệu minh họa; code không dùng nhãn thật để huấn luyện spectral clustering. Vì ví dụ phân cụm toàn bộ tập theo kiểu transductive, scaler được fit trên toàn bộ X; nếu thiết kế đánh giá có tập holdout, chỉ fit scaler trên phần dữ liệu phát triển và xử lý tập mới theo quy trình out-of-sample đã định.

### 9.2. Spectral clustering với RBF affinity

Có thể để estimator tự xây RBF affinity từ vector đầu vào:

~~~python
rbf_model = SpectralClustering(
    n_clusters=2,
    affinity="rbf",
    gamma=8.0,
    assign_labels="kmeans",
    random_state=42,
)

rbf_labels = rbf_model.fit_predict(X_scaled)
~~~

gamma điều khiển tốc độ suy giảm tương đồng theo khoảng cách bình phương. Giá trị 8.0 chỉ là ví dụ minh họa; cần thử nhiều giá trị theo thang đo và graph được tạo.

### 9.3. Dùng affinity matrix có sẵn

Nếu đã có ma trận tương đồng W, dùng affinity="precomputed". Ví dụ dưới đây xây RBF matrix từ dữ liệu số:

~~~python
import numpy as np
from sklearn.metrics.pairwise import rbf_kernel
from sklearn.cluster import SpectralClustering


W = rbf_kernel(X_scaled, gamma=8.0)

# Đồ thị không self-loop trong ví dụ này.
np.fill_diagonal(W, 0.0)

precomputed_model = SpectralClustering(
    n_clusters=2,
    affinity="precomputed",
    assign_labels="kmeans",
    random_state=42,
)

precomputed_labels = precomputed_model.fit_predict(W)
~~~

Ma trận W phải có kích thước n x n, đối xứng, không âm và biểu diễn độ tương đồng. Không truyền ma trận khoảng cách trực tiếp vào affinity="precomputed"; hãy chuyển distance thành similarity trước.

RBF kernel tạo ma trận dày, cần bộ nhớ \(O(n^2)\). Ví dụ này phù hợp để minh họa trên tập vừa/nhỏ; dữ liệu lớn nên cân nhắc graph thưa kNN và eigen solver sparse.

### 9.4. Các tham số chính của SpectralClustering

| Tham số | Ý nghĩa |
| --- | --- |
| n_clusters | Số cụm cần tìm. |
| affinity | Cách xây affinity: rbf, nearest_neighbors, precomputed hoặc lựa chọn được thư viện hỗ trợ. |
| gamma | Hệ số RBF khi affinity="rbf". |
| n_neighbors | Số láng giềng khi affinity="nearest_neighbors". |
| assign_labels | Cách chuyển embedding thành nhãn, thường là kmeans, discretize hoặc cluster_qr tùy phiên bản. |
| n_init | Số lần khởi tạo cho bước gán nhãn K-means khi phương pháp này được dùng. |
| eigen_solver | Bộ giải trị riêng, ví dụ arpack, lobpcg hoặc amg nếu môi trường hỗ trợ. |
| random_state | Seed hỗ trợ tái lập các bước ngẫu nhiên. |

Các tham số và giá trị mặc định có thể thay đổi theo phiên bản scikit-learn. Cần khóa phiên bản trong môi trường thực nghiệm và kiểm tra tài liệu API đang dùng.

### 9.5. assign_labels

Sau khi tạo spectral embedding, cần chuyển tọa độ mới thành nhãn cụm:

- **kmeans:** chạy K-means trên các hàng embedding; kết quả có thể thay đổi theo seed.
- **discretize:** dùng phép rời rạc hóa embedding để tạo nhãn.
- **cluster_qr:** dùng phép phân rã QR để gán nhãn, có thể giảm nhu cầu tuning seed của K-means; chỉ có ở các phiên bản hỗ trợ.

Nên so sánh kết quả gán nhãn khi cấu trúc cụm nhạy với bước cuối này.

### 9.6. SpectralClustering không có predict tổng quát cho điểm mới

SpectralClustering trong scikit-learn chủ yếu cung cấp fit/fit_predict cho tập được phân cụm. Nó không có predict theo cách một mô hình phân loại thông thường gán nhãn cho một điểm mới độc lập.

Lý do là embedding phổ phụ thuộc vào toàn bộ graph và eigenvectors của graph. Khi thêm điểm mới, ma trận affinity và embedding có thể thay đổi.

Nếu cần gán cụm cho dữ liệu mới liên tục, có thể:

- Cập nhật graph với điểm mới và chạy lại quy trình theo batch.
- Dùng Nyström extension hoặc phương pháp out-of-sample phù hợp.
- Học một mô hình gán nhãn phụ trên embedding hoặc nhãn cụm, sau khi thiết kế cách đưa điểm mới vào graph.
- Chọn thuật toán phân cụm có cơ chế predict rõ ràng nếu yêu cầu triển khai là gán nhãn online.

Không dùng nhãn cụm huấn luyện như một classifier supervised nếu chưa định nghĩa và kiểm tra quy trình mở rộng cho dữ liệu mới.

## 10. Spectral Clustering so với các phương pháp khác

Spectral clustering là lựa chọn mạnh khi quan hệ cục bộ hoặc cấu trúc graph quan trọng. Tuy nhiên, nó có chi phí và giả định khác với K-means, DBSCAN và hierarchical clustering.

| Phương pháp | Cơ chế chính | Ưu điểm | Hạn chế thường gặp |
| --- | --- | --- | --- |
| K-means | Tối ưu khoảng cách tới tâm cụm | Nhanh, dễ mở rộng, dễ diễn giải tâm. | Ưu tiên cụm gần hình cầu, cần chọn K. |
| DBSCAN | Mật độ và vùng lân cận | Tìm cụm hình dạng bất kỳ, nhận diện noise. | Nhạy với eps/min_samples; khó khi mật độ thay đổi nhiều. |
| Agglomerative | Gộp cụm theo linkage | Có dendrogram, nhiều cách đo khoảng cách. | Chi phí bộ nhớ/tính toán có thể cao; linkage ảnh hưởng hình dạng cụm. |
| Spectral clustering | Eigenvectors của graph Laplacian | Tách cấu trúc phi lồi và dùng quan hệ có sẵn. | Nhạy với graph, cần eigendecomposition và thường cần K. |

### 10.1. Khi nào nên thử Spectral Clustering?

- Cụm có hình dạng cong hoặc không lồi.
- Quan hệ cục bộ quan trọng hơn khoảng cách tới tâm.
- Có graph quan hệ hoặc affinity matrix đáng tin cậy.
- Số mẫu đủ nhỏ/vừa hoặc có graph thưa và eigen solver phù hợp.
- Có thể xây dựng và kiểm tra graph theo ý nghĩa miền.

### 10.2. Khi nào nên cân nhắc phương pháp khác?

- Dữ liệu rất lớn, không thể lưu hoặc phân rã graph phù hợp.
- Cần gán nhãn nhanh cho từng điểm mới liên tục.
- Cụm có mật độ rất khác nhau và DBSCAN/HDBSCAN phù hợp hơn.
- Cần mô hình dễ giải thích theo tâm cụm.
- Quan hệ tương đồng không thể xác định đáng tin cậy.

Không có thuật toán phân cụm tốt nhất trong mọi trường hợp. Chọn phương pháp theo mục tiêu sử dụng, cấu trúc dữ liệu, quy mô và cách đánh giá.

## 11. Đánh giá chất lượng cụm

Clustering thường không có nhãn đúng để so sánh. Vì vậy, cần kết hợp metric nội bộ, độ ổn định và ý nghĩa nghiệp vụ thay vì dựa vào một con số.

### 11.1. Silhouette score

Với mẫu i:

- \(a(i)\): khoảng cách trung bình tới các mẫu cùng cụm.
- \(b(i)\): khoảng cách trung bình nhỏ nhất tới một cụm khác.

Silhouette:

\[
s(i)=\frac{b(i)-a(i)}{\max(a(i),b(i))}.
\]

Giá trị gần 1 cho thấy mẫu gần cụm của mình và xa cụm khác; gần 0 biểu thị nằm gần ranh giới; âm có thể cho thấy mẫu gần một cụm khác hơn cụm được gán.

Silhouette thường được tính trên khoảng cách của không gian đặc trưng gốc. Với spectral clustering, cần nhớ cụm được tạo từ graph và embedding phổ; khoảng cách Euclidean trong không gian gốc có thể không phản ánh đúng cấu trúc quan hệ đã dùng để phân cụm. Có thể báo thêm đánh giá dựa trên graph hoặc embedding, nhưng phải ghi rõ metric và không so sánh các score được tính trên những không gian khác nhau như thể chúng tương đương.

### 11.2. Davies–Bouldin và Calinski–Harabasz

- **Davies–Bouldin index:** so sánh độ phân tán trong cụm với khoảng cách giữa các cụm; thấp hơn thường tốt hơn.
- **Calinski–Harabasz index:** tỷ lệ giữa độ phân tán giữa cụm và trong cụm; cao hơn thường tốt hơn.

Hai chỉ số này dựa trên hình học và độ phân tán trong không gian đặc trưng. Chúng hữu ích khi metric hình học phù hợp, nhưng có thể đánh giá thấp cụm phi lồi mà spectral clustering tìm ra.

### 11.3. External metrics khi có nhãn tham chiếu

Nếu có nhãn tham chiếu độc lập với quá trình clustering, có thể dùng:

- Adjusted Rand Index (ARI).
- Normalized Mutual Information (NMI).
- Homogeneity, completeness và V-measure.

Các chỉ số này dùng nhãn để đánh giá sau khi phân cụm, không có nghĩa thuật toán đã được huấn luyện supervised. Không đưa nhãn tham chiếu vào affinity graph nếu mục tiêu là đánh giá unsupervised.

### 11.4. Độ ổn định của cụm

Thay đổi nhỏ trong dữ liệu hoặc tham số graph có thể làm nhãn cụm đổi. Có thể đánh giá stability bằng cách:

1. Chạy nhiều seed hoặc nhiều mẫu con.
2. Thay nhẹ kNN neighbors, sigma hoặc quy tắc đối xứng hóa.
3. So sánh nhãn của các lần chạy trên cùng tập điểm bằng ARI/NMI.
4. Kiểm tra các cụm có giữ được đặc điểm nghiệp vụ hay không.

Vì số hiệu cụm có thể hoán đổi giữa các lần chạy, không so sánh trực tiếp số 0/1/2 theo từng dòng; dùng metric bất biến với hoán đổi nhãn.

### 11.5. Đánh giá đồ thị trước khi đánh giá cụm

Một kết quả cụm có vẻ hợp lý vẫn có thể đến từ graph sai. Cần kiểm tra:

- Đồ thị có đối xứng và trọng số không âm không?
- Có quá nhiều nút cô lập hoặc thành phần rời không?
- Degree distribution có quá lệch không?
- Các cạnh mạnh có ý nghĩa theo miền không?
- Cụm có phụ thuộc quá mức vào một lựa chọn sigma hoặc k không?

## 12. Độ phức tạp tính toán và mở rộng quy mô

Spectral clustering thường tốn tài nguyên hơn K-means vì cần lưu graph và giải bài toán trị riêng.

### 12.1. Bộ nhớ của affinity matrix

Ma trận affinity dày có kích thước \(n\times n\), cần bộ nhớ \(O(n^2)\). Khi số mẫu tăng gấp đôi, số phần tử tăng gấp bốn.

Với kNN graph thưa, số cạnh thường tỷ lệ với \(O(nk)\) trước khi đối xứng hóa. Sparse matrix giúp giảm bộ nhớ đáng kể khi k nhỏ hơn nhiều so với n.

### 12.2. Eigen decomposition

Phân rã toàn bộ ma trận dày có chi phí tính toán lớn, thường có độ lớn bậc \(O(n^3)\) trong mô tả cơ bản và bộ nhớ bậc \(O(n^2)\). Nếu chỉ cần một số eigenvectors nhỏ nhất, có thể dùng sparse iterative eigensolver như Lanczos/ARPACK hoặc LOBPCG.

Thời gian thực tế phụ thuộc:

- Số eigenvectors cần tìm.
- Mức thưa và connectivity của graph.
- Độ hội tụ của solver.
- Kích thước và cấu trúc ma trận.
- Phần cứng và thư viện số học.

Không nên suy ra thời gian chạy chính xác chỉ từ số mẫu; cần benchmark với graph đại diện.

### 12.3. Cách mở rộng

Với dữ liệu lớn, có thể cân nhắc:

- kNN graph thưa thay cho affinity dày.
- Approximate nearest neighbors để tìm ứng viên láng giềng.
- Sparse eigen solvers chỉ lấy eigenvectors cần thiết.
- Nyström approximation hoặc landmark-based spectral clustering.
- Giảm số mẫu bằng prototype/landmark có chọn lọc.
- Phân cụm theo vùng hoặc theo batch nếu bài toán cho phép.

Các phép xấp xỉ có thể làm thay đổi graph và phổ. Cần so sánh chất lượng cụm, độ ổn định, thời gian và bộ nhớ với baseline chính xác trên một tập con.

### 12.4. Thời gian dự đoán và cập nhật

Spectral clustering là phương pháp mang tính transductive: embedding phụ thuộc vào graph của tập mẫu được đưa vào. Khi có mẫu mới, thêm nút và cạnh có thể làm thay đổi eigenvectors của toàn graph.

Nếu hệ thống cần cập nhật liên tục:

- Có thể gom mẫu mới theo batch rồi cập nhật graph và phân cụm lại.
- Có thể dùng Nyström extension để xấp xỉ tọa độ phổ của điểm mới.
- Có thể học một bước gán cụm phụ trên embedding đã tạo.
- Hoặc chọn thuật toán có cơ chế predict/partial update phù hợp hơn.

Phải đánh giá cách xử lý dữ liệu mới như một phần của thiết kế hệ thống, không giả định nhãn cụm có thể được dự đoán trực tiếp như classifier thông thường.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đưa ma trận khoảng cách vào tham số yêu cầu affinity | Cặp càng xa có thể bị hiểu là càng liên quan. | Chuyển distance thành similarity hoặc dùng đúng API nhận distance. |
| Không scale đặc trưng trước khi dùng Euclidean/RBF | Biến có đơn vị lớn chi phối graph. | Chuẩn hóa phù hợp trong quy trình xây graph. |
| Chọn sigma quá nhỏ | Graph rời rạc, nhiều nút cô lập. | Kiểm tra connectivity và thử bandwidth phù hợp. |
| Chọn sigma quá lớn | Graph gần như đầy đủ, mất cấu trúc cục bộ. | Kiểm tra phân phối affinity và thử sigma nhỏ hơn. |
| Chọn k quá nhỏ | Nhiều thành phần liên thông hoặc cụm vụn. | Kiểm tra số thành phần và tăng k có căn cứ. |
| Chọn k quá lớn | Nối các cụm qua cạnh dài, làm mờ ranh giới. | Kiểm tra cạnh biên và thử mutual/union kNN. |
| Nhầm directed kNN với graph đối xứng | Laplacian không đúng giả định đồ thị vô hướng. | Đối xứng hóa theo quy tắc rõ ràng hoặc dùng phương pháp directed graph. |
| Dùng cạnh âm với Laplacian chuẩn | Mất các tính chất PSD và diễn giải thông thường. | Dùng trọng số không âm hoặc signed graph method. |
| Bỏ qua nút cô lập | Degree inverse không xác định và embedding bất ổn. | Kiểm tra degree, xử lý graph hoặc nút cô lập. |
| Chọn K chỉ theo eigengap | Có thể chọn số cụm do graph lỗi hoặc nhiễu. | Kết hợp eigengap, graph diagnostics và stability. |
| Đánh giá silhouette trong không gian không phù hợp | Kết luận sai về cụm phi lồi. | Nêu rõ metric và kiểm tra cấu trúc graph/embedding. |
| Dùng nhãn thật để xây affinity rồi báo ARI | Rò rỉ nhãn vào kết quả clustering. | Chỉ dùng nhãn tham chiếu cho đánh giá cuối. |
| Kỳ vọng SpectralClustering có predict cho điểm mới | Không có quy trình out-of-sample rõ ràng. | Dùng batch refit, Nyström hoặc mô hình gán nhãn phụ. |
| Dùng graph dày cho hàng trăm nghìn mẫu | Bộ nhớ và eigen decomposition quá tốn kém. | Sparse kNN, ANN, landmark hoặc phương pháp khác. |
| Tuning graph trên test | Test bị dùng để lựa chọn cấu hình. | Tuning và kiểm tra stability trên dữ liệu phát triển; giữ đánh giá độc lập. |

## 14. Checklist trước khi sử dụng Spectral Clustering

**Dữ liệu và quan hệ**

- [ ] Đơn vị mẫu và mục tiêu phân cụm đã rõ.
- [ ] Metric hoặc quan hệ có sẵn phản ánh đúng mức tương đồng.
- [ ] Đã xử lý scale, biến phân loại, missing và ngoại lệ.
- [ ] Đã phân biệt distance matrix với affinity matrix.
- [ ] Graph có trọng số không âm, đối xứng theo yêu cầu.

**Đồ thị và phổ**

- [ ] Đã chọn RBF, kNN hoặc quan hệ có sẵn.
- [ ] Đã chọn cách đối xứng hóa union/mutual nếu cần.
- [ ] Đã kiểm tra sigma/gamma, k, degree distribution và thành phần liên thông.
- [ ] Laplacian được chọn phù hợp với phân bố degree.
- [ ] Đã kiểm tra nút cô lập và số trị riêng nhỏ.
- [ ] Số cụm được chọn có căn cứ, không chỉ dựa trên một eigengap.

**Phân cụm và đánh giá**

- [ ] Hiểu bước embedding và cách gán nhãn.
- [ ] Đã kiểm tra độ ổn định theo seed và tham số graph.
- [ ] Metric nội bộ được diễn giải đúng không gian.
- [ ] Nhãn tham chiếu chỉ dùng để đánh giá nếu có.
- [ ] Test không tham gia xây graph/tuning nếu mục tiêu là đánh giá độc lập.

**Triển khai**

- [ ] Bộ nhớ affinity graph và chi phí eigen solver đáp ứng quy mô.
- [ ] Có kế hoạch gán cụm cho điểm mới hoặc cập nhật batch.
- [ ] Lưu tham số graph, metric, phiên bản dữ liệu và seed.

## 15. Bài tập thực hành

Các dữ kiện trong bài tập là **giả định để luyện tập**, không phải kết quả từ một hệ thống thực tế.

### Bài A — Phân biệt distance và affinity

Ba mẫu có khoảng cách:

| Cặp | Khoảng cách |
| --- | ---: |
| A–B | 1 |
| A–C | 4 |
| B–C | 2 |

1. Cặp nào gần nhau nhất?
2. Nếu dùng affinity, cặp nào nên có trọng số lớn nhất?
3. Vì sao không nên đưa nguyên ma trận khoảng cách vào API yêu cầu affinity?

### Bài B — Tính RBF similarity

Cho khoảng cách Euclidean giữa hai điểm là \(d=2\), bandwidth \(\sigma=2\):

\[
w=\exp\left(-\frac{d^2}{2\sigma^2}\right).
\]

1. Tính w.
2. Nếu giữ d nhưng tăng sigma lên 4, affinity thay đổi thế nào?
3. Điều gì có thể xảy ra với graph nếu sigma quá lớn?

### Bài C — Đọc đồ thị kNN

Có bốn điểm A, B, C, D. Quan hệ láng giềng có hướng:

- A chọn B và C.
- B chọn A và C.
- C chọn B và D.
- D chọn C và B.

1. Liệt kê cạnh của union kNN.
2. Liệt kê cạnh của mutual kNN.
3. Cách nào tạo đồ thị nhiều cạnh hơn?

### Bài D — Degree và Laplacian

Cho đồ thị vô hướng có trọng số:

\[
W=
\begin{bmatrix}
0&2&0\\
2&0&1\\
0&1&0
\end{bmatrix}.
\]

1. Tính degree của ba nút.
2. Viết degree matrix D.
3. Tính \(L=D-W\).

### Bài E — Diễn giải trị riêng

Một graph có bốn thành phần liên thông, không có cạnh nối giữa các thành phần.

1. Laplacian có bao nhiêu trị riêng bằng 0?
2. Điều này gợi ý gì về số nhóm theo graph?
3. Vì sao cần kiểm tra graph trước khi kết luận dữ liệu thực sự có bốn cụm?

### Bài F — Eigengap

Các trị riêng đầu của normalized Laplacian:

| Chỉ số | Trị riêng |
| ---: | ---: |
| 1 | 0,00 |
| 2 | 0,03 |
| 3 | 0,05 |
| 4 | 0,08 |
| 5 | 0,65 |
| 6 | 0,77 |

1. Tính eigengap giữa \(\lambda_4\) và \(\lambda_5\).
2. Giá trị này gợi ý thử bao nhiêu cụm?
3. Nêu hai kiểm tra cần làm trước khi chốt K.

### Bài G — Chọn cách xây graph

Một bộ dữ liệu có vùng rất dày và vùng rất thưa. RBF với một sigma toàn cục làm vùng thưa bị tách thành nhiều thành phần.

1. Vì sao hiện tượng này có thể xảy ra?
2. Nêu hai lựa chọn graph có thể thử.
3. Vì sao cần kiểm tra số nút cô lập và degree distribution?

### Bài H — Affinity matrix có sẵn

Một nhóm có ma trận D gồm khoảng cách giữa mọi cặp người dùng. Họ truyền D vào SpectralClustering với affinity="precomputed".

1. Có vấn đề gì trong cách làm này?
2. Đề xuất một cách chuyển D thành W.
3. Nêu ba điều kiện cần kiểm tra với W.

### Bài I — Đánh giá clustering

Một kết quả phân cụm tạo ra hai vòng đồng tâm. Silhouette tính trên Euclidean của dữ liệu gốc khá thấp, nhưng đồ thị kNN thể hiện hai vòng tách biệt.

1. Vì sao silhouette có thể không phản ánh đúng chất lượng cấu trúc graph?
2. Nêu hai cách đánh giá bổ sung.
3. Nếu có nhãn tham chiếu độc lập, có thể dùng metric nào?

### Bài J — Gán cụm cho điểm mới

Một hệ thống cần phân cụm khách hàng mỗi ngày và gán cụm cho khách hàng mới ngay khi họ đăng ký.

1. Vì sao fit_predict của SpectralClustering chưa giải quyết trọn vẹn yêu cầu?
2. Nêu hai phương án triển khai.
3. Cần đánh giá điều gì khi dùng Nyström extension hoặc mô hình gán nhãn phụ?

## 16. Gợi ý đáp án và tự đối chiếu

**Bài A.**

1. A–B gần nhất với khoảng cách 1.
2. A–B nên có affinity lớn nhất.
3. Distance càng lớn là càng xa, trong khi affinity càng lớn là càng liên quan. Đưa distance vào vị trí affinity sẽ đảo ngược ý nghĩa trọng số.

**Bài B.**

1. \(w=\exp(-4/8)=\exp(-0{,}5)\approx0{,}607\).
2. Với \(\sigma=4\), \(w=\exp(-4/32)=\exp(-0{,}125)\approx0{,}882\), lớn hơn.
3. Nhiều cặp xa cũng có affinity cao, làm graph dày và ranh giới nhóm bị mờ.

**Bài C.**

- Union kNN: A–B, A–C, B–C, C–D, B–D.
- Mutual kNN: A–B, B–C, C–D. B–D không mutual vì B không chọn D; A–C không mutual vì C không chọn A.

Union có thêm cạnh A–C nên nhiều cạnh hơn mutual.

**Bài D.**

\[
d_1=2,\quad d_2=3,\quad d_3=1.
\]

\[
D=
\begin{bmatrix}
2&0&0\\
0&3&0\\
0&0&1
\end{bmatrix},
\qquad
L=
\begin{bmatrix}
2&-2&0\\
-2&3&-1\\
0&-1&1
\end{bmatrix}.
\]

**Bài E.**

1. Có bốn trị riêng bằng 0, tính cả bội số.
2. Theo graph, có bốn thành phần rời nhau, tương ứng bốn nhóm liên thông.
3. Graph có thể bị tách do k quá nhỏ, sigma quá hẹp hoặc dữ liệu lỗi; cần xác nhận thành phần rời có ý nghĩa thực.

**Bài F.**

1. \(\lambda_5-\lambda_4=0{,}65-0{,}08=0{,}57\).
2. Gợi ý thử K=4.
3. Kiểm tra connectivity/degree và độ ổn định khi thay graph parameters; xem ý nghĩa nghiệp vụ và metric cụm.

**Bài G.**

1. Một sigma toàn cục có thể quá nhỏ so với khoảng cách ở vùng thưa, khiến các affinity giảm gần 0 và graph bị rời.
2. Thử kNN graph hoặc local scaling; cũng có thể thử bandwidth lớn hơn nhưng phải kiểm tra ranh giới cụm.
3. Các chỉ số này cho biết graph có rời rạc hoặc mất cân bằng kết nối trước khi tính eigenvectors.

**Bài H.**

1. D là khoảng cách: giá trị lớn biểu thị hai người dùng xa nhau, không phải tương đồng cao.
2. Có thể dùng \(W_{ij}=\exp(-D_{ij}^2/(2\sigma^2))\), hoặc xây kNN graph rồi gán trọng số.
3. W cần có đúng kích thước, đối xứng, không âm và mang ý nghĩa similarity; đường chéo/self-loop cần xử lý theo quy ước.

**Bài I.**

1. Euclidean trong không gian gốc không nhất thiết phản ánh quan hệ cục bộ dọc theo vòng; silhouette có thể phạt các điểm cùng vòng vì khoảng cách hình học.
2. Kiểm tra độ ổn định qua nhiều tham số graph; đánh giá graph cut/quan hệ nội cụm và embedding; xem kết quả theo hiểu biết miền.
3. Có thể dùng ARI hoặc NMI với nhãn tham chiếu độc lập.

**Bài J.**

1. Spectral embedding phụ thuộc graph toàn cục; estimator không có predict trực tiếp cho điểm mới như classifier.
2. Cập nhật graph theo batch và phân cụm lại; hoặc dùng Nyström extension/mô hình gán nhãn phụ đã được kiểm chứng.
3. Độ chính xác gán cụm mới, độ ổn định embedding, latency, memory và drift khi graph thay đổi.

## 17. Ghi nhớ

- **Spectral clustering** biểu diễn mẫu thành graph và tìm cấu trúc cụm qua eigenvectors của graph Laplacian.
- **Affinity** càng lớn biểu thị quan hệ càng mạnh; ma trận khoảng cách không thể được dùng thay affinity nếu chưa chuyển đổi.
- **RBF graph** dùng bandwidth sigma/gamma; **kNN graph** nối các láng giềng gần; union và mutual kNN tạo connectivity khác nhau.
- **Degree matrix** ghi tổng trọng số cạnh; **Laplacian** \(L=D-W\) và các dạng chuẩn hóa biểu diễn cấu trúc liên kết.
- Các trị riêng nhỏ tương ứng với hướng biến thiên chậm trên cạnh mạnh; số thành phần liên thông bằng bội số của trị riêng 0.
- **Eigengap** gợi ý số cụm nhưng phải kết hợp graph diagnostics, stability và ý nghĩa nghiệp vụ.
- Spectral embedding đưa các nút vào không gian mới; bước gán nhãn có thể dùng K-means, discretize hoặc cluster_qr tùy thư viện.
- Chất lượng phụ thuộc graph; cần kiểm tra sigma, k, degree, nút cô lập, đối xứng và cạnh biên.
- Phương pháp có chi phí bộ nhớ/eigen decomposition đáng kể và không có predict tổng quát cho điểm mới trong scikit-learn.
- Trong module **AI_MACHINE_LEARNING**, spectral clustering là công cụ hữu ích khi quan hệ giữa các mẫu và hình dạng cụm phi lồi quan trọng hơn việc tìm tâm cụm; cần kiểm chứng cả graph lẫn kết quả phân cụm.
