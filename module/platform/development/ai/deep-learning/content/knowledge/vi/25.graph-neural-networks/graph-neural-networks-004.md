# Graph convolution và nguyên lý GCN

Nhiều dữ liệu không chỉ gồm các đối tượng độc lập mà còn chứa quan hệ giữa chúng. Người dùng liên kết qua mạng xã hội, phân tử gồm nguyên tử nối bằng liên kết hóa học, máy móc tạo thành hệ thống cảm biến, và tài liệu có quan hệ trích dẫn. Nếu chỉ đưa đặc trưng từng đối tượng vào mạng nơ-ron thông thường, mô hình có thể bỏ qua thông tin quan hệ quan trọng. **Graph Neural Network (GNN)** học biểu diễn bằng cách kết hợp đặc trưng của nút với cấu trúc liên kết; một kiến trúc nền tảng là **Graph Convolutional Network (GCN)**.

GCN cập nhật biểu diễn mỗi nút bằng cách tổng hợp đặc trưng của chính nó và các nút lân cận. Trước khi tổng hợp, ma trận kề được thêm self-loop và chuẩn hóa theo bậc nút để kiểm soát thang đo khi truyền thông tin. Lặp nhiều lớp cho phép một nút nhận thông tin từ vùng lân cận xa hơn. Cơ chế này đơn giản, hiệu quả và là điểm xuất phát quan trọng để hiểu message passing trong GNN.

Bài học thuộc chương **Mạng đồ thị** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này trình bày cách biểu diễn graph, trực giác graph convolution, chuẩn hóa adjacency, công thức GCN, triển khai PyTorch và các giới hạn khi áp dụng.

Sau bài học, người học có thể:

1. Biểu diễn dữ liệu bằng node features, adjacency matrix và edge list.
2. Giải thích vai trò của degree matrix, graph Laplacian và self-loop.
3. Phân biệt graph convolution với convolution trên lưới ảnh.
4. Dẫn giải công thức cập nhật GCN và giải thích symmetric normalization.
5. Cài đặt một GCN layer và node classifier bằng PyTorch.
6. Chọn cách chia dữ liệu và đánh giá cho node, edge và graph tasks.
7. Nhận diện over-smoothing, over-squashing, heterophily và vấn đề scalability.

## 1. Dữ liệu đồ thị là gì?

Đồ thị (graph) mô tả tập đối tượng và quan hệ giữa chúng:

\[
G=(V,E),
\]

trong đó:

- \(V\): tập nút (vertices/nodes), có \(N=|V|\) nút.
- \(E\): tập cạnh (edges), biểu diễn quan hệ giữa các nút.

Ví dụ:

| Bài toán | Node | Edge |
|---|---|---|
| Mạng xã hội | Người dùng | Quan hệ bạn bè/theo dõi |
| Phân tử | Nguyên tử | Liên kết hóa học |
| Mạng giao thông | Giao lộ/trạm | Đường nối |
| Hệ thống cảm biến | Cảm biến | Quan hệ gần nhau/tương tác |
| Citation network | Bài báo | Quan hệ trích dẫn |
| Giao dịch | Tài khoản | Giao dịch giữa tài khoản |

Đồ thị có thể vô hướng hoặc có hướng, có trọng số hoặc không trọng số, đồng nhất hoặc dị thể. Lựa chọn mô hình phụ thuộc ý nghĩa của quan hệ, không chỉ phụ thuộc định dạng dữ liệu.

### 1.1. Node features

Mỗi nút có thể có vector đặc trưng:

\[
X\in\mathbb R^{N\times F},
\]

trong đó \(F\) là số feature mỗi nút. Hàng thứ \(i\), \(x_i\in\mathbb R^F\), mô tả nút \(i\).

Ví dụ:

- Người dùng: tuổi theo nhóm, số lần tương tác, embedding hồ sơ.
- Nguyên tử: loại nguyên tố, điện tích, số phối trí.
- Bài báo: bag-of-words, TF-IDF hoặc text embedding.
- Cảm biến: thống kê tín hiệu, vị trí và trạng thái.

Feature có thể là số, categorical đã mã hóa hoặc embedding. Cần tránh đưa trực tiếp ID nút tùy tiện làm feature vì mô hình có thể ghi nhớ node IDs mà không học cấu trúc có thể tổng quát hóa.

### 1.2. Adjacency matrix

Với đồ thị có \(N\) nút, ma trận kề:

\[
A\in\mathbb R^{N\times N}.
\]

Với đồ thị không trọng số:

\[
A_{ij}=
\begin{cases}
1,&(i,j)\in E,\\
0,&\text{ngược lại}.
\end{cases}
\]

Với graph vô hướng, \(A=A^\top\). Với graph có hướng, nói chung \(A\ne A^\top\). Nếu cạnh có trọng số, \(A_{ij}\) lưu trọng số quan hệ thay vì chỉ 0/1.

### 1.3. Edge list

Đồ thị lớn thường được lưu bằng danh sách cạnh thay vì ma trận dày:

\[
\text{edge\_index}\in\mathbb N^{2\times |E|}.
\]

Mỗi cột chứa cặp chỉ số nguồn/đích. Với graph vô hướng, nhiều thư viện lưu cả hai hướng \((i,j)\) và \((j,i)\) để truyền message hai chiều. Quy ước này cần được thống nhất với cách tính degree và thêm self-loop.

## 2. Ví dụ một đồ thị nhỏ

Xét bốn nút với cạnh vô hướng:

\[
E=\{(0,1),(0,2),(1,2),(2,3)\}.
\]

Ma trận kề:

\[
A=
\begin{bmatrix}
0&1&1&0\\
1&0&1&0\\
1&1&0&1\\
0&0&1&0
\end{bmatrix}.
\]

Bậc nút là tổng mỗi hàng:

\[
d=[2,2,3,1].
\]

Nút 2 có ba hàng xóm, trong khi nút 3 chỉ có một. Nếu chỉ cộng feature hàng xóm mà không chuẩn hóa, nút bậc cao thường nhận tổng có độ lớn lớn hơn. Chuẩn hóa adjacency giúp kiểm soát ảnh hưởng này.

~~~mermaid
graph LR
    n0((0)) --- n1((1))
    n0 --- n2((2))
    n1 --- n2
    n2 --- n3((3))
~~~

## 3. Neighborhood và phép tổng hợp

Neighborhood một bước của nút \(i\):

\[
\mathcal N(i)=\{j:(j,i)\in E\}.
\]

Trong graph vô hướng, có thể viết tương đương \((i,j)\in E\). Một phép cập nhật node embedding có dạng khái quát:

\[
h_i^{(l+1)}
=\operatorname{UPDATE}\left(
h_i^{(l)},
\operatorname{AGGREGATE}
\{h_j^{(l)}:j\in\mathcal N(i)\}
\right).
\]

`AGGREGATE` có thể là sum, mean, max, attention hoặc hàm học được. `UPDATE` kết hợp message đã tổng hợp với biểu diễn hiện tại. Đây là góc nhìn **message passing** chung cho nhiều GNN.

GCN dùng một phép tổng hợp tuyến tính dựa trên adjacency đã chuẩn hóa, sau đó nhân ma trận trọng số và áp dụng activation.

## 4. Graph convolution khác convolution trên ảnh thế nào?

Convolution trên ảnh sử dụng cấu trúc lưới đều: mỗi pixel có neighborhood theo vị trí tương đối cố định (trên, dưới, trái, phải...). Graph không có lưới đều:

- Mỗi nút có thể có số hàng xóm khác nhau.
- Không có thứ tự tự nhiên chung cho hàng xóm.
- Hai nút có thể cách nhau một cạnh hoặc nhiều cạnh.
- Quan hệ có thể có hướng, trọng số hoặc loại cạnh.

Do đó, không thể áp kernel 3×3 trực tiếp lên graph bất kỳ. Graph convolution thay neighborhood cố định bằng phép tổng hợp trên các nút được nối cạnh.

### 4.1. Tính bất biến với hoán vị node IDs

Đổi thứ tự đánh số nút không nên làm thay đổi ý nghĩa dự đoán. Nếu dùng ma trận hoán vị \(P\):

\[
X'=PX,\qquad A'=PAP^\top,
\]

thì một GCN chuẩn sẽ cho embedding hoán vị tương ứng:

\[
H'=PH.
\]

Đây là tính chất permutation equivariance ở node level. Với graph-level pooling đối xứng như sum/mean, đầu ra graph có thể permutation invariant.

Nếu mô hình phụ thuộc vào thứ tự cột/hàng của adjacency mà không đổi tương ứng node features, đó là lỗi triển khai hoặc biểu diễn không đúng.

## 5. Degree matrix và graph Laplacian

Degree matrix là ma trận đường chéo:

\[
D_{ii}=d_i=\sum_j A_{ij}.
\]

Với graph vô hướng không trọng số, \(d_i\) là số hàng xóm của nút \(i\). Với graph có trọng số không âm, degree là tổng trọng số cạnh kề.

### 5.1. Unnormalized Laplacian

Graph Laplacian:

\[
L=D-A.
\]

Với vector tín hiệu \(x\in\mathbb R^N\) trên các nút, nếu graph vô hướng và không trọng số:

\[
x^\top Lx
=\frac12\sum_{i,j}A_{ij}(x_i-x_j)^2.
\]

Biểu thức này cho thấy Laplacian đo mức biến thiên tín hiệu giữa các nút được nối với nhau. Nếu hai nút kề có giá trị tương tự, đóng góp vào graph smoothness nhỏ.

### 5.2. Symmetric normalized Laplacian

Một dạng chuẩn hóa:

\[
L_{\mathrm{sym}}
=I-D^{-1/2}AD^{-1/2}.
\]

Ma trận này giảm ảnh hưởng trực tiếp của chênh lệch degree. Cần xử lý nút bậc 0; trong GCN thường thêm self-loop trước nên degree mới dương.

### 5.3. Random-walk normalized Laplacian

\[
L_{\mathrm{rw}}=I-D^{-1}A.
\]

Ma trận \(D^{-1}A\) có thể diễn giải như phép lấy trung bình theo hàng xóm (random-walk transition matrix) với quy ước hàng/cột phù hợp. Symmetric normalization và random-walk normalization có liên hệ nhưng không giống nhau về tính đối xứng.

## 6. Trực giác graph smoothing

Phép nhân:

\[
\tilde A X
\]

với \(\tilde A\) là adjacency đã chuẩn hóa, thay feature của mỗi nút bằng tổ hợp có trọng số từ nút kề. Đây là một dạng smoothing trên graph.

Nếu hai nút được nối thường có feature tương tự, phép tổng hợp có thể làm embedding của chúng gần nhau và hỗ trợ phân loại. Nhưng nếu cạnh nối các nút khác lớp hoặc khác đặc tính (heterophily), smoothing có thể làm mất tín hiệu phân biệt.

GCN giả định một mức độ homophily/smoothness có ích trong cấu trúc graph. Giả định này phù hợp với một số citation/social networks nhưng không đúng với mọi graph.

## 7. Thêm self-loop

Trong message passing, nếu chỉ tổng hợp hàng xóm mà không bao gồm chính nút đó, thông tin gốc có thể bị mất qua mỗi layer. GCN thêm self-loop:

\[
\tilde A=A+I.
\]

Ma trận \(I\) thêm một cạnh tự nối cho mỗi nút. Degree mới:

\[
\tilde D_{ii}=\sum_j\tilde A_{ij}.
\]

Khi đó, mỗi nút nhận message từ chính nó cùng các hàng xóm. Self-loop giúp giữ thông tin node hiện tại trong phép tổng hợp.

### 7.1. Self-loop không phải residual connection

Self-loop đưa feature của nút vào aggregation thông qua adjacency. Residual connection cộng trực tiếp biểu diễn đầu vào với output của layer:

\[
h^{(l+1)}=h^{(l)}+F(h^{(l)}).
\]

Hai cơ chế có thể cùng xuất hiện nhưng không đồng nghĩa. Self-loop tham gia chuẩn hóa theo degree và trọng số cạnh; residual connection có hệ số/đường truyền riêng.

## 8. Chuẩn hóa adjacency

Sau khi thêm self-loop, GCN gốc thường dùng symmetric normalization:

\[
\hat A=\tilde D^{-1/2}\tilde A\tilde D^{-1/2},
\qquad \tilde A=A+I.
\]

Phần tử:

\[
\hat A_{ij}
=\frac{\tilde A_{ij}}
{\sqrt{\tilde d_i\tilde d_j}}.
\]

Đối với cạnh không tồn tại, phần tử vẫn bằng 0. Với cạnh có trọng số, trọng số được scale theo degree của hai đầu.

### 8.1. Vì sao chuẩn hóa hai phía?

- Giảm việc nút bậc cao tạo tổng message quá lớn.
- Điều chỉnh đóng góp của cạnh theo degree cả nút gửi và nút nhận.
- Với graph vô hướng, giữ ma trận chuẩn hóa đối xứng.
- Giúp scale biểu diễn ổn định hơn qua nhiều layer so với cộng thô.

Đây không phải chuẩn hóa xác suất duy nhất. Một số GNN dùng mean aggregation, random-walk normalization, attention hoặc edge normalization khác.

### 8.2. Ví dụ tính normalization

Với graph bốn nút ở mục 2, thêm self-loop:

\[
\tilde A=
\begin{bmatrix}
1&1&1&0\\
1&1&1&0\\
1&1&1&1\\
0&0&1&1
\end{bmatrix}.
\]

Degree mới:

\[
\tilde d=[3,3,4,2].
\]

Trọng số chuẩn hóa của cạnh giữa nút 0 và nút 2:

\[
\hat A_{0,2}
=\frac{1}{\sqrt{3\cdot4}}
=\frac{1}{\sqrt{12}}
\approx0.2887.
\]

Trọng số self-loop tại nút 2:

\[
\hat A_{2,2}=\frac{1}{4}=0.25.
\]

Các trọng số này dùng trong phép tổng hợp feature, không phải xác suất cạnh.

## 9. Graph convolution theo góc nhìn phổ

Một cách xây dựng graph convolution bắt đầu từ graph signal processing. Trong phần phổ, ta dùng symmetric normalized Laplacian \(L=L_{\mathrm{sym}}\) của graph vô hướng có trọng số không âm. Ma trận này đối xứng và có phân rã trị riêng:

\[
L=U\Lambda U^\top,
\]

trong đó:

- \(U\): ma trận vector riêng (graph Fourier basis).
- \(\Lambda\): ma trận đường chéo chứa eigenvalues.

Graph Fourier transform của tín hiệu \(x\):

\[
\tilde x=U^\top x.
\]

Một bộ lọc phổ \(g_\theta\) tác động lên các thành phần graph frequency:

\[
g_\theta *_G x
=Ug_\theta(\Lambda)U^\top x.
\]

Biểu thức này tương tự convolution trong miền Fourier của tín hiệu trên lưới đều. Tuy nhiên, tính eigen decomposition của Laplacian có thể tốn kém với graph lớn và bộ lọc tổng quát có thể phụ thuộc toàn graph.

## 10. Xấp xỉ Chebyshev và phép gần đúng bậc một

Để tránh phân rã trị riêng trực tiếp, một hướng là xấp xỉ bộ lọc phổ bằng đa thức Chebyshev của Laplacian đã scale:

\[
g_\theta(\Lambda)\approx
\sum_{k=0}^{K}\theta_k T_k(\tilde\Lambda),
\]

trong đó \(T_k\) là đa thức Chebyshev bậc \(k\), \(\tilde L=2L/\lambda_{\max}-I\) và \(\tilde\Lambda=2\Lambda/\lambda_{\max}-I\). Với symmetric normalized Laplacian, eigenvalues nằm trong khoảng \([0,2]\); cách gần đúng kinh điển thường lấy \(\lambda_{\max}\approx2\). Phép lọc khi đó có thể tính bằng các phép nhân ma trận sparse với graph Laplacian mà không cần eigenvectors tường minh.

GCN phổ biến của Kipf và Welling sử dụng một phép gần đúng bậc thấp, chia sẻ tham số và sau đó áp dụng **renormalization trick**. Kết quả thực hành là phép nhân với adjacency có self-loop và symmetric normalization:

\[
\hat A=\tilde D^{-1/2}(A+I)\tilde D^{-1/2}.
\]

Điểm quan trọng về mặt trực giác: thay vì tính một bộ lọc phổ phức tạp trên toàn graph, GCN dùng một phép tổng hợp cục bộ đã chuẩn hóa, có thể thực hiện hiệu quả bằng sparse matrix multiplication.

Ở mức khái quát, xấp xỉ bậc một dẫn tới một toán tử dạng \(I+D^{-1/2}AD^{-1/2}\). Khi áp dụng lặp lại, scale/eigenvalues của toán tử này có thể không ổn định; renormalization thay nó bằng \(\tilde D^{-1/2}(A+I)\tilde D^{-1/2}\). Đây là động cơ của công thức GCN thường dùng, không phải khẳng định rằng mọi graph filter phổ đều tương đương với một GCN layer.

## 11. Công thức cập nhật của GCN

Với đầu vào layer \(H^{(l)}\), trọng số học được \(W^{(l)}\), công thức GCN:

\[
H^{(l+1)}
=\sigma\left(
\hat A H^{(l)}W^{(l)}
\right).
\]

Trong đó:

- \(H^{(0)}=X\in\mathbb R^{N\times F_0}\).
- \(\hat A\in\mathbb R^{N\times N}\): adjacency đã thêm self-loop và chuẩn hóa.
- \(W^{(l)}\in\mathbb R^{F_l\times F_{l+1}}\): tham số học được.
- \(\sigma\): activation như ReLU.
- \(H^{(l+1)}\in\mathbb R^{N\times F_{l+1}}\): node embeddings sau layer.

Thứ tự nhân thường viết \(\hat A(H^{(l)}W^{(l)})\) hoặc \((\hat A H^{(l)})W^{(l)}\); về đại số tuyến tính hai cách tương đương nếu phép toán chính xác và kích thước hợp lệ. Trong triển khai, có thể chọn thứ tự giúp tối ưu compute.

### 11.1. Ý nghĩa từng bước

Một layer có thể hiểu thành:

1. **Linear transform:** \(H^{(l)}W^{(l)}\) biến đổi feature của từng nút.
2. **Neighborhood aggregation:** \(\hat A(H^{(l)}W^{(l)})\) tổng hợp feature đã biến đổi từ nút kề và chính nút đó.
3. **Nonlinearity:** áp activation để mô hình hóa quan hệ phi tuyến.

Vì \(\hat A\) sparse, chỉ các cạnh có thật mới truyền message. Một node không cần tương tác với toàn bộ \(N\) nút.

### 11.2. GCN hai lớp cho node classification

Một kiến trúc cơ bản:

\[
H^{(1)}=
\operatorname{ReLU}(\hat A XW^{(0)}),
\]

\[
Z=\hat A H^{(1)}W^{(1)},
\]

\[
P=\operatorname{softmax}(Z).
\]

Với \(K\) lớp, \(Z\in\mathbb R^{N\times K}\) là logits và \(P_{i,k}\) là xác suất nút \(i\) thuộc lớp \(k\).

Loss cross-entropy chỉ tính trên các node có nhãn trong training set:

\[
\mathcal L=
-\sum_{i\in V_{\mathrm{train}}}
\log P_{i,y_i}.
\]

Các nút không có nhãn vẫn có thể tham gia message passing qua features và graph structure trong thiết lập transductive; điều này không có nghĩa nhãn validation/test được đưa vào loss.

## 12. Tại sao GCN được gọi là convolution?

Trong CNN, cùng một kernel được áp dụng tại nhiều vị trí của lưới. Trong GCN, cùng ma trận trọng số \(W^{(l)}\) được áp dụng cho mọi nút; neighborhood aggregation dùng cấu trúc cạnh thay cho offset pixel cố định.

Đặc điểm chia sẻ tham số:

- Không cần một bộ trọng số riêng cho từng nút.
- Có thể áp dụng lên graph có số nút khác nhau.
- Tôn trọng hoán vị node IDs.
- Học pattern trên neighborhood thay vì vị trí tuyệt đối.

GCN không phải convolution theo nghĩa kernel dịch trên tọa độ Euclidean; đó là phép lọc/tổng hợp được xác định bởi graph.

## 13. Một layer GCN qua ví dụ feature

Giả sử mỗi nút có một feature scalar:

\[
X=
\begin{bmatrix}
1\\2\\0\\4
\end{bmatrix}.
\]

Sau khi thêm self-loop và chuẩn hóa, biểu diễn tại nút \(i\) trước linear transform là:

\[
\bar x_i=\sum_j\hat A_{ij}x_j.
\]

Nút 0 nhận đóng góp từ nút 0, 1 và 2:

\[
\bar x_0=
\hat A_{00}x_0+
\hat A_{01}x_1+
\hat A_{02}x_2.
\]

Với graph ở mục 8:

\[
\hat A_{00}=\frac13,\quad
\hat A_{01}=\frac13,\quad
\hat A_{02}=\frac1{\sqrt{12}}.
\]

Do đó:

\[
\bar x_0=
\frac13(1)+\frac13(2)+\frac1{\sqrt{12}}(0)
=1.
\]

Ví dụ minh họa cách feature nút được trộn với hàng xóm. Khi có nhiều feature dimensions, phép tính áp dụng độc lập theo cột sau khi nhân trọng số học được \(W\).

## 14. Số lớp GCN và receptive field

Một GCN layer truyền thông tin qua một cạnh. Sau \(L\) layer, embedding của nút có thể phụ thuộc vào các nút cách nó tối đa \(L\) hops:

- 1 layer: node và 1-hop neighbors.
- 2 layers: node và tối đa 2-hop neighborhood.
- 3 layers: node và tối đa 3-hop neighborhood.

Đây là receptive field theo graph distance. Thêm layer mở rộng vùng thông tin nhưng không bảo đảm hiệu suất tăng. Quá nhiều layer có thể khiến embedding các nút trở nên giống nhau (over-smoothing) và đường truyền thông tin xa bị nén (over-squashing).

## 15. Homophily và heterophily

**Homophily** là xu hướng nút nối với nhau có nhãn hoặc đặc trưng tương tự. Ví dụ trong một số citation networks, bài báo cùng chủ đề có thể trích dẫn lẫn nhau. Neighborhood averaging thường hữu ích khi graph có homophily.

**Heterophily** là khi nút nối thường khác nhãn hoặc khác đặc trưng. Ví dụ giao dịch giữa tài khoản bình thường và tài khoản gian lận, hoặc mạng quan hệ có tính đối lập. Trong trường hợp này, smoothing feature của hàng xóm có thể làm giảm khả năng phân biệt.

Không nên suy luận homophily chỉ từ việc graph có nhiều cạnh. Cần đo:

- Tỷ lệ cạnh nối hai nút cùng nhãn (label homophily).
- Similarity của node features giữa các cạnh.
- Tỷ lệ homophily theo từng lớp và từng loại cạnh.
- Khác biệt giữa train/validation/test.

Nếu graph heterophilous, có thể thử mô hình dùng ego features mạnh hơn, separate self/neighbor transforms, relation-aware aggregation, attention, higher-order neighborhoods hoặc kiến trúc chuyên cho heterophily.

## 16. Đồ thị có hướng và có trọng số

GCN phổ biến ban đầu được trình bày cho graph vô hướng. Với graph có hướng, adjacency không đối xứng:

\[
A\ne A^\top.
\]

Khi đó, phép symmetric normalization theo degree cần được định nghĩa cẩn thận; không thể tự động giả định công thức vô hướng mang nguyên ý nghĩa. Một số lựa chọn:

- Tách adjacency theo hướng vào và hướng ra.
- Dùng hai phép aggregation cho incoming/outgoing neighbors.
- Dùng directed Laplacian hoặc random-walk normalization.
- Chuyển graph thành vô hướng nếu nghiệp vụ thực sự xem quan hệ hai chiều; phải nêu rõ quy tắc chuyển đổi.

Với graph có trọng số không âm, degree là tổng trọng số. Cần kiểm tra trọng số có ý nghĩa cộng được hay không; trọng số âm không thể xử lý trực tiếp bằng công thức degree chuẩn này mà không chọn một kiến trúc/định nghĩa khác.

### 16.1. Edge type và heterogeneous graph

Một graph có thể chứa nhiều loại nút/cạnh: người dùng mua sản phẩm, người dùng viết đánh giá, sản phẩm thuộc danh mục. Khi đó, một adjacency duy nhất có thể làm mất semantics quan hệ. Có thể dùng relational GCN (R-GCN), heterogeneous graph transformer hoặc một encoder riêng cho từng relation type.

Không gộp mọi loại cạnh thành một cạnh vô danh nếu loại quan hệ mang ý nghĩa khác nhau cho dự đoán.

## 17. Node classification, link prediction và graph classification

GCN là encoder; head và loss thay đổi theo tác vụ.

### 17.1. Node classification

Mục tiêu là dự đoán nhãn cho từng nút:

\[
f_\theta(G,X)\rightarrow
\hat Y\in\mathbb R^{N\times K}.
\]

Ví dụ: phân loại bài báo theo chủ đề, tài khoản theo nhóm rủi ro, hoặc cảm biến theo trạng thái.

### 17.2. Link prediction

Mục tiêu là ước lượng khả năng có cạnh giữa hai nút:

\[
s(i,j)=g(h_i,h_j).
\]

Một decoder đơn giản là inner product:

\[
s(i,j)=h_i^\top h_j.
\]

Có thể dùng sigmoid + binary cross-entropy với positive edges và negative sampled pairs. Khi đánh giá, phải loại các cạnh validation/test khỏi graph encoder input theo protocol để tránh mô hình nhìn thấy cạnh cần dự đoán.

### 17.3. Graph classification

Mục tiêu là dự đoán nhãn của cả graph, ví dụ phân loại phân tử hoặc mạng con:

\[
f_\theta(G)\rightarrow\hat y.
\]

Sau các GCN layers, cần readout/pooling trên node embeddings:

\[
g_G=\operatorname{READOUT}
\{h_i:i\in V\}.
\]

READOUT có thể là sum, mean, max hoặc attention pooling. Sum pooling giữ thông tin về số nút nhưng phụ thuộc graph size; mean pooling giảm ảnh hưởng size; max nhấn mạnh feature nổi bật.

## 18. Transductive và inductive learning

Hai thiết lập này cần được phân biệt rõ:

- **Transductive:** toàn bộ graph (kể cả node validation/test) có thể hiện diện trong adjacency/features lúc huấn luyện, nhưng chỉ một phần node có nhãn train. Model dự đoán nhãn cho node còn lại trong cùng graph.
- **Inductive:** cần tổng quát hóa sang node/graph mới chưa xuất hiện trong graph train. Encoder phải áp dụng được lên cấu trúc mới và feature schema tương thích.

Trong transductive node classification, dùng cấu trúc graph có cả test nodes có thể hợp lệ nếu benchmark quy định như vậy và không sử dụng test labels. Nhưng kết quả không chứng minh mô hình tổng quát hóa sang graph hoàn toàn mới.

## 19. Xây dựng GCN layer bằng PyTorch

Ta có thể tính phép nhân \(\hat A X\) bằng edge list mà không tạo adjacency dense. Ví dụ dưới đây giả định:

- Graph vô hướng.
- Mỗi cạnh được lưu cả hai hướng.
- `edge_index` chưa chứa self-loop.
- Không có duplicate edges.
- Node IDs liên tục từ 0 đến `num_nodes - 1`.

### 19.1. Chuẩn hóa edge list

~~~python
import torch

def normalize_undirected_edges(edge_index, num_nodes):
    """
    edge_index: LongTensor [2, E], lưu cả (u, v) và (v, u).
    Trả về edge_index có thêm self-loop và symmetric norm weights.
    """
    device = edge_index.device
    loops = torch.arange(num_nodes, device=device)
    loop_edges = torch.stack([loops, loops], dim=0)
    edge_index = torch.cat([edge_index, loop_edges], dim=1)

    src, dst = edge_index
    degree = torch.bincount(dst, minlength=num_nodes).float()
    inv_sqrt_degree = degree.clamp_min(1).rsqrt()
    norm = inv_sqrt_degree[src] * inv_sqrt_degree[dst]
    return edge_index, norm
~~~

Vì graph vô hướng được lưu hai hướng, degree đếm số cạnh đi vào mỗi nút cũng bằng degree vô hướng. Sau khi thêm self-loop, degree luôn ít nhất 1. `norm[e]` là hệ số symmetric normalization cho cạnh `src[e] -> dst[e]`.

Nếu đầu vào đã có self-loop hoặc duplicate edges, cần loại/giữ theo một quy tắc rõ ràng trước khi gọi hàm; đoạn mã này không khử trùng lặp và sẽ cộng trọng số của cạnh lặp.

### 19.2. GCN layer dùng `index_add_`

~~~python
import torch
from torch import nn

class GCNLayer(nn.Module):
    def __init__(self, in_features, out_features, bias=True):
        super().__init__()
        self.linear = nn.Linear(
            in_features, out_features, bias=bias
        )

    def forward(self, x, edge_index, norm):
        # x: [N, F_in], edge_index: [2, E], norm: [E]
        src, dst = edge_index
        messages = x[src] * norm.unsqueeze(-1)  # [E, F_in]

        aggregated = torch.zeros_like(x)        # [N, F_in]
        aggregated.index_add_(0, dst, messages)

        return self.linear(aggregated)          # [N, F_out]
~~~

`index_add_` cộng message từ mọi cạnh vào nút đích. Vì adjacency được chuẩn hóa đối xứng, kết quả tương đương \(\hat A XW+b\) theo quy ước cạnh đã nêu. Với graph lớn, sparse kernels của PyTorch Geometric hoặc sparse matrix multiplication thường tiện và hiệu quả hơn implementation minh họa này.

### 19.3. GCN node classifier hai lớp

~~~python
import torch
from torch import nn
import torch.nn.functional as F

class GCN(nn.Module):
    def __init__(self, in_features, hidden_features, num_classes,
                 dropout=0.5):
        super().__init__()
        self.conv1 = GCNLayer(in_features, hidden_features)
        self.conv2 = GCNLayer(hidden_features, num_classes)
        self.dropout = dropout

    def forward(self, x, edge_index, norm):
        x = self.conv1(x, edge_index, norm)
        x = F.relu(x)
        x = F.dropout(x, p=self.dropout, training=self.training)
        x = self.conv2(x, edge_index, norm)
        return x  # logits [N, num_classes]
~~~

Output là logits, không áp softmax trước `CrossEntropyLoss`. Softmax chỉ cần khi muốn chuyển logits thành xác suất để hiển thị hoặc ra quyết định.

## 20. Huấn luyện node classification

Giả sử:

- `x`: node features `[N,F]`.
- `edge_index`: graph edges `[2,E]`, graph vô hướng hai hướng.
- `y`: class IDs `[N]`.
- `train_mask`, `val_mask`, `test_mask`: Boolean masks `[N]`.

~~~python
import torch
import torch.nn.functional as F
import copy

edge_index, norm = normalize_undirected_edges(
    edge_index.to(x.device), num_nodes=x.size(0)
)
y = y.to(device=x.device, dtype=torch.long)
train_mask = train_mask.to(x.device)
val_mask = val_mask.to(x.device)
test_mask = test_mask.to(x.device)

model = GCN(
    in_features=x.size(1),
    hidden_features=64,
    num_classes=int(y.max().item()) + 1,
).to(x.device)

optimizer = torch.optim.Adam(
    model.parameters(), lr=0.01, weight_decay=5e-4
)
best_val_acc = -1.0
best_state = None

for epoch in range(200):
    model.train()
    optimizer.zero_grad(set_to_none=True)

    logits = model(x, edge_index, norm)
    loss = F.cross_entropy(
        logits[train_mask], y[train_mask]
    )
    loss.backward()
    optimizer.step()

    model.eval()
    with torch.no_grad():
        val_logits = model(x, edge_index, norm)
        val_pred = val_logits[val_mask].argmax(dim=-1)
        val_acc = (
            val_pred == y[val_mask]
        ).float().mean().item()

    if val_acc > best_val_acc:
        best_val_acc = val_acc
        best_state = copy.deepcopy(model.state_dict())

    if epoch % 20 == 0:
        print(epoch, float(loss), val_acc)
~~~

Đây là ví dụ transductive full-batch cho một graph. `train_mask`, `val_mask` và `test_mask` cần được tạo từ protocol hợp lệ, không chia ngẫu nhiên các node có quan hệ leakage nếu mục tiêu cần kiểm tra generalization theo nhóm. Không chọn hyperparameters dựa trên test accuracy.

Ví dụ giả định class IDs là số nguyên liên tục từ 0 đến \(K-1\); nếu labels không liên tục, hãy encode chúng trước và lưu mapping. Node features, labels, masks, edge indices và normalization weights phải ở device tương thích.

### 20.1. Test sau khi chọn checkpoint

Sau khi chọn checkpoint tốt nhất theo validation, đánh giá test một lần:

~~~python
model.load_state_dict(best_state)
model.eval()
with torch.no_grad():
    test_logits = model(x, edge_index, norm)
    test_pred = test_logits[test_mask].argmax(dim=-1)
    test_accuracy = (
        test_pred == y[test_mask]
    ).float().mean().item()
print("test accuracy:", test_accuracy)
~~~

`best_state` cần được lưu khi validation metric cải thiện, ví dụ `copy.deepcopy(model.state_dict())`. Ví dụ ngắn này không bao gồm early stopping và checkpoint serialization.

## 21. Graph-level classification và readout

Với graph classification, sau \(L\) GCN layers ta có node embeddings:

\[
H^{(L)}\in\mathbb R^{N\times d}.
\]

Readout gộp tất cả node embeddings thành vector graph:

\[
g_G=\operatorname{READOUT}(H^{(L)}).
\]

Ví dụ mean pooling:

\[
g_G=\frac1N\sum_{i=1}^{N}h_i^{(L)}.
\]

Sau đó MLP hoặc linear classifier dự đoán nhãn graph.

### 21.1. Ví dụ graph pooling

~~~python
import torch

def global_mean_pool(node_embeddings, batch):
    """
    node_embeddings: [total_nodes, F]
    batch: [total_nodes], graph ID của từng node từ 0 đến B-1.
    """
    num_graphs = int(batch.max().item()) + 1
    pooled = torch.zeros(
        num_graphs,
        node_embeddings.size(1),
        device=node_embeddings.device,
        dtype=node_embeddings.dtype,
    )
    pooled.index_add_(0, batch, node_embeddings)

    counts = torch.bincount(
        batch, minlength=num_graphs
    ).to(node_embeddings.device).clamp_min(1)
    return pooled / counts.unsqueeze(-1)
~~~

`batch` phải đánh số graph liên tục từ 0 và mỗi graph có ít nhất một node. Với graph rỗng, cần quy định riêng. Sum/mean/max/attention pooling có inductive bias khác nhau; nên so sánh theo kích thước graph và semantics tác vụ.

## 22. Sparse và dense computation

Adjacency dense có \(N^2\) phần tử. Với graph thưa, số cạnh \(|E|\) nhỏ hơn nhiều \(N^2\), nên lưu edge list/sparse matrix tiết kiệm bộ nhớ.

Chi phí gần đúng của một GCN layer:

- Dense adjacency aggregation: \(O(N^2F)\).
- Sparse aggregation: \(O(|E|F)\).
- Linear transform: \(O(NFF')\), với \(F,F'\) là số chiều vào/ra.

Tổng chi phí phụ thuộc thứ tự nhân ma trận và implementation. Nếu \(F\) lớn, linear projection có thể chiếm phần đáng kể.

### 22.1. Dense implementation cho graph nhỏ

Với graph nhỏ, có thể tính trực tiếp:

~~~python
import torch
from torch import nn

class DenseGCNLayer(nn.Module):
    def __init__(self, in_features, out_features):
        super().__init__()
        self.linear = nn.Linear(in_features, out_features)

    def forward(self, x, normalized_adjacency):
        aggregated = normalized_adjacency @ x
        return self.linear(aggregated)
~~~

`normalized_adjacency` phải là \(\hat A\), không phải adjacency thô. Dense implementation dễ kiểm tra nhưng không phù hợp graph lớn vì bộ nhớ tăng theo \(N^2\).

## 23. GCN với PyTorch Geometric

PyTorch Geometric (PyG) cung cấp `GCNConv`, giúp xử lý edge index, self-loop và normalization theo cấu hình layer.

~~~python
import torch
import torch.nn.functional as F
from torch_geometric.nn import GCNConv

class PyGGCN(torch.nn.Module):
    def __init__(self, in_channels, hidden_channels, num_classes):
        super().__init__()
        self.conv1 = GCNConv(
            in_channels, hidden_channels,
            add_self_loops=True,
            normalize=True,
        )
        self.conv2 = GCNConv(
            hidden_channels, num_classes,
            add_self_loops=True,
            normalize=True,
        )

    def forward(self, x, edge_index):
        x = self.conv1(x, edge_index)
        x = F.relu(x)
        x = F.dropout(x, p=0.5, training=self.training)
        return self.conv2(x, edge_index)
~~~

Trong PyG, `edge_index` có shape `[2,E]`, mỗi cột là source/destination. Với graph vô hướng, thường lưu cả hai hướng. `GCNConv` có tùy chọn tự thêm self-loop và normalize; nếu tự chuẩn hóa trước, tránh bật thêm lần nữa hoặc thêm self-loop lặp ngoài ý muốn. Hãy đọc đúng API version đang dùng.

## 24. Sampling cho graph lớn

Full-batch GCN tính embedding toàn graph mỗi bước, phù hợp graph nhỏ/vừa. Với graph rất lớn, có thể không đủ memory hoặc tốn thời gian. Một số chiến lược:

- **Neighbor sampling:** lấy một số hàng xóm mỗi node theo từng layer.
- **Subgraph sampling:** lấy các subgraph minibatch.
- **Cluster-based training:** phân hoạch graph thành cụm rồi train theo cluster.
- **GraphSAINT-style sampling:** lấy subgraph ngẫu nhiên và hiệu chỉnh sampling bias.
- **Layer-wise sampling:** lấy node set theo layer để giới hạn số message.

Sampling làm giảm chi phí nhưng có thể thay đổi phân phối neighborhood và gây bias. Cần kiểm tra hiệu suất, độ ổn định và inference protocol trên graph đầy đủ.

### 24.1. Neighbor explosion

Nếu mỗi node lấy \(s\) hàng xóm ở mỗi layer và có \(L\) layer, số node được lấy có thể tăng gần theo:

\[
1+s+s^2+\cdots+s^L.
\]

Với \(s=10\), \(L=3\), vùng lấy mẫu có thể gồm tới \(1+10+100+1000=1111\) node trước khi tính trùng lặp. Đây là lý do cần giới hạn fanout và số layer khi graph lớn.

## 25. Giới hạn của GCN

GCN là baseline mạnh nhưng có một số hạn chế quan trọng.

### 25.1. Over-smoothing

Khi xếp nhiều lớp graph smoothing, node embeddings có xu hướng trở nên giống nhau, đặc biệt trong connected components. Khi đó, khoảng cách giữa node embeddings của các lớp khác nhau giảm, khiến classifier khó phân biệt.

Dấu hiệu:

- Training loss có thể tiếp tục giảm nhưng validation giảm.
- Pairwise cosine similarity giữa node embeddings tăng mạnh.
- Embedding variance giữa node giảm theo layer.
- Tăng số layer làm hiệu suất xấu đi.

Biện pháp có thể thử:

- Giảm số GCN layers.
- Residual/skip connections.
- Jumping Knowledge hoặc layer aggregation.
- Normalization và dropout phù hợp.
- Architectures giữ riêng ego features và neighbor features.

### 25.2. Over-squashing

Khi thông tin từ vùng graph rất lớn phải đi qua một số ít node/edge trong các layer hữu hạn, nhiều tín hiệu bị nén vào vector có chiều cố định. Quan hệ xa có thể không truyền tới đích đầy đủ.

Biện pháp nghiên cứu gồm graph rewiring, positional/structural encodings, attention hoặc tăng khả năng truyền thông tin. Thêm layer đơn thuần không phải lúc nào cũng giải quyết được vì có thể làm over-smoothing nặng hơn.

### 25.3. Heterophily

GCN averaging thường hợp với graph homophilous. Nếu hàng xóm thường khác nhãn, tổng hợp có thể làm nhiễu. Có thể dùng separate self/neighbor transformations, relation-aware layers, attention hoặc kiến trúc heterophily-aware.

### 25.4. Thiếu thông tin cấu trúc ngoài 1-hop

GCN cơ bản chỉ dùng adjacency và features. Nó không tự động biết node position, motif, cycle, path semantics hoặc edge type phức tạp. Có thể bổ sung positional encodings, structural features, edge attributes hoặc relation-specific message passing.

## 26. Các biến thể liên quan

| Mô hình | Ý tưởng chính | Khác biệt so với GCN cơ bản |
|---|---|---|
| GraphSAGE | Aggregate neighborhood bằng mean/pool/LSTM | Thiết kế inductive, có sampling |
| GAT | Attention học trọng số hàng xóm | Neighbor contribution phụ thuộc feature |
| GIN | Sum aggregation + MLP | Tăng khả năng phân biệt cấu trúc trong điều kiện lý thuyết nhất định |
| R-GCN | Relation-specific transformations | Xử lý nhiều loại quan hệ |
| APPNP | Propagate prediction/embedding nhiều bước với restart | Giảm phụ thuộc vào nhiều learned convolution layers |
| Graph Transformer | Attention trên graph/node tokens, có structural bias | Linh hoạt nhưng có thể tốn compute |

GCN là một trường hợp đơn giản của message passing. Khi baseline không phù hợp, hãy xác định vấn đề là sampling, heterophily, relation types, long-range dependency hay over-smoothing trước khi đổi kiến trúc.

## 27. Thiết kế dữ liệu và tránh leakage

Graph tasks có các kiểu leakage đặc thù:

- **Node feature leakage:** feature chứa trực tiếp nhãn hoặc thông tin được tạo sau thời điểm dự đoán.
- **Edge leakage:** cạnh validation/test còn xuất hiện trong adjacency dùng train cho link prediction.
- **Temporal leakage:** dùng cạnh hoặc feature phát sinh sau timestamp dự đoán.
- **Identity leakage:** node IDs hoặc metadata tiết lộ đáp án.
- **Split leakage:** cùng entity/nhóm xuất hiện ở train và test dù mục tiêu cần generalization sang entity mới.

### 27.1. Split cho node classification

Có thể chia node IDs thành train/validation/test masks. Với transductive setting, adjacency/features của toàn graph có thể được dùng theo benchmark; chỉ loss dùng train labels. Với inductive setting, cần giữ node/graph mới tách khỏi graph train theo protocol.

### 27.2. Split cho link prediction

Tách positive edges thành train/validation/test. Khi huấn luyện encoder, loại validation/test positive edges khỏi message-passing graph; nếu không, encoder có thể nhìn thấy chính cạnh cần dự đoán. Negative edges phải được sample theo quy tắc rõ ràng, tránh sample cặp thực sự có cạnh nhưng bị coi là negative khi graph incomplete.

### 27.3. Temporal graph

Nếu dự đoán quan hệ trong tương lai, chỉ dùng node features/edges có timestamp không vượt quá thời điểm dự đoán. Random split có thể khiến tương lai lọt vào train, làm kết quả không phản ánh triển khai.

## 28. Đánh giá GCN

Metric phụ thuộc tác vụ:

| Tác vụ | Metric gợi ý |
|---|---|
| Node/graph classification cân bằng | Accuracy, macro-F1, confusion matrix |
| Classification mất cân bằng | Macro-F1, balanced accuracy, per-class recall, AUPRC |
| Link prediction | ROC-AUC, Average Precision, Hits@K, MRR |
| Temporal prediction | Metric theo thời gian và protocol forecast |
| Large-scale retrieval | Recall@K, Precision@K, MRR |

Nên báo:

- Số node/edge/graph và mật độ graph.
- Số feature, số lớp, class support.
- Homophily hoặc phân bố edge types nếu liên quan.
- Transductive hay inductive protocol.
- Split strategy và seed.
- Số layer, hidden dimensions, dropout, optimizer và weight decay.
- Thời gian train/inference và peak memory.

Với benchmark nhỏ, chạy nhiều seed và báo mean ± standard deviation. Không chỉ báo accuracy nếu dữ liệu mất cân bằng.

## 29. Các lỗi thường gặp khi triển khai GCN

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Không thêm self-loop | Nút không nhận lại feature của chính nó | Thêm \(I\) đúng một lần |
| Dùng adjacency thô | Node degree cao có thể chi phối aggregation | Dùng normalization phù hợp |
| Chuẩn hóa degree sai chiều | Message weights không đúng quy ước cạnh | Xác định rõ source/destination và degree |
| Graph vô hướng chỉ lưu một hướng | Chỉ truyền message một chiều | Lưu cả hai hướng hoặc dùng directed model |
| Thêm self-loop trùng lặp | Tăng trọng số self-message ngoài dự kiến | Chuẩn hóa/khử loop theo quy tắc |
| Edge index và node features khác device | Runtime error hoặc copy không cần thiết | Đưa tensors về cùng device |
| Dùng dense adjacency cho graph lớn | Tốn bộ nhớ \(O(N^2)\) | Edge list/sparse matrix |
| Quá nhiều GCN layers | Over-smoothing/over-squashing | Giảm depth, skip connections, đổi aggregation |
| Mặc định graph homophilous | Neighbor smoothing có thể làm hỏng tín hiệu | Đo homophily, thử heterophily-aware model |
| Test labels đi vào loss | Leakage trực tiếp | Mask loss chỉ trên train nodes |
| Cạnh test còn trong encoder graph khi link prediction | Mô hình nhìn thấy cạnh cần dự đoán | Loại cạnh val/test khỏi message graph |
| Random split temporal graph | Dùng thông tin tương lai | Temporal split theo thời điểm |
| Chỉ báo accuracy | Lớp hiếm có thể bị bỏ qua | Macro-F1, per-class recall, AUPRC |
| Không kiểm tra node ID mapping | Nhãn/feature gắn nhầm nút | Lưu và kiểm tra mapping |
| Dùng `argmax` trên xác suất đã softmax không cần thiết | Tính toán thừa | `argmax` trực tiếp trên logits |
| Thay đổi adjacency normalization giữa train và inference | Feature distribution thay đổi | Đóng gói cùng preprocessing/config |

## 30. Quy trình xây dựng mô hình GCN

1. **Xác định đối tượng:** node, edge hay graph là đơn vị dự đoán?
2. **Định nghĩa graph:** node/edge semantics, directed/undirected, weighted/unweighted, edge types.
3. **Chuẩn bị features:** xử lý missing values, categorical encoding, normalization và node ID mapping.
4. **Kiểm tra cấu trúc:** self-loop, duplicate edges, isolated nodes, connected components và degree distribution.
5. **Đo graph properties:** density, homophily/heterophily, edge types và temporal structure.
6. **Chọn protocol:** transductive, inductive, temporal hoặc group split.
7. **Tạo baseline:** MLP chỉ dùng node features, sau đó GCN để đo lợi ích từ graph.
8. **Chọn normalization:** symmetric, random-walk hoặc relation-specific theo graph semantics.
9. **Chọn depth/hidden size:** bắt đầu 2 layers, sau đó ablation.
10. **Huấn luyện:** mask loss đúng split, early stopping theo validation.
11. **Đánh giá:** metric phù hợp, nhiều seed, subgroup và chi phí.
12. **Phân tích lỗi:** node degree, homophily, source/domain, isolated nodes và long-range dependencies.
13. **Đóng gói:** node mapping, feature preprocessing, edge policy, model weights và inference graph protocol.

### 30.1. So sánh với MLP không dùng graph

Để chứng minh graph structure có ích, nên có baseline MLP:

\[
H^{(1)}=\operatorname{ReLU}(XW_0+b_0),
\qquad Z=H^{(1)}W_1+b_1.
\]

MLP chỉ dùng node features. Nếu GCN không vượt MLP, có thể adjacency không bổ sung thông tin, graph construction chưa đúng, hoặc aggregation làm nhiễu. Cũng cần kiểm tra GCN có lợi thế do leakage từ cấu trúc hay không.

## 31. Bài tập thực hành

### Bài A — Ma trận kề và degree

Cho graph vô hướng có bốn nút và các cạnh:

\[
E=\{(0,1),(0,2),(1,2),(2,3)\}.
\]

1. Viết ma trận kề \(A\).
2. Tính degree vector \(d\).
3. Thêm self-loop và viết \(\tilde A=A+I\).
4. Tính degree mới \(\tilde d\).

### Bài B — Symmetric normalization

Với graph ở bài A:

1. Tính \(\hat A_{0,1}\).
2. Tính \(\hat A_{0,2}\).
3. Tính \(\hat A_{2,2}\).
4. Giải thích vì sao \(\hat A\) không nhất thiết là ma trận xác suất theo hàng có tổng bằng 1.

### Bài C — Kích thước tensor GCN

Một graph có \(N=500\) node features với \(F_0=32\). GCN hai lớp dùng hidden size \(F_1=64\) và \(K=5\) lớp đầu ra.

1. Shape của \(X\), \(W^{(0)}\), \(H^{(1)}\), \(W^{(1)}\) và logits \(Z\)?
2. Vì sao logits có shape `[500, 5]`?
3. Target cho single-label node classification có shape nào?

### Bài D — Receptive field

Một GCN có 3 message-passing layers.

1. Một node có thể nhận thông tin từ tối đa bao nhiêu hops?
2. Vì sao thêm layer thứ 8 không chắc cải thiện?
3. Nêu hai dấu hiệu over-smoothing.

### Bài E — Transductive hay inductive?

Một benchmark node classification cho phép adjacency và features của tất cả node (kể cả test nodes) xuất hiện trong graph khi train, nhưng loss chỉ dùng train labels.

1. Đây là transductive hay inductive?
2. Có phải test labels bị leakage không?
3. Kết quả này có chứng minh mô hình tổng quát hóa sang graph mới hoàn toàn không?

### Bài F — Link prediction

Nhóm tách 10% edges làm test, nhưng vẫn giữ các cạnh này trong adjacency encoder khi train.

1. Vấn đề là gì?
2. Cần thay đổi message-passing graph thế nào?
3. Nêu hai metric cho link prediction.

### Bài G — Homophily và heterophily

Một graph có nhiều cạnh nối node khác lớp. GCN chuẩn cho kết quả thấp hơn MLP.

1. Giải thích vì sao neighbor averaging có thể làm giảm chất lượng.
2. Nêu hai kiến trúc/biện pháp nên thử.
3. Cần đo thông tin gì trước khi kết luận graph không hữu ích?

### Bài H — Graph classification

Một tập dữ liệu có 2.000 phân tử; mỗi phân tử là một graph có số nguyên tử khác nhau.

1. Vì sao không thể đưa tất cả graph vào một adjacency matrix duy nhất mà không có quy ước batch?
2. Sau GCN layers, cần phép toán nào để có vector cho mỗi phân tử?
3. So sánh mean pooling và sum pooling.

## 32. Tự đối chiếu

**Bài A:** 

\[
A=
\begin{bmatrix}
0&1&1&0\\
1&0&1&0\\
1&1&0&1\\
0&0&1&0
\end{bmatrix},
\qquad d=[2,2,3,1].
\]

Sau self-loop:

\[
\tilde A=
\begin{bmatrix}
1&1&1&0\\
1&1&1&0\\
1&1&1&1\\
0&0&1&1
\end{bmatrix},
\qquad \tilde d=[3,3,4,2].
\]

**Bài B:** \(\hat A_{0,1}=1/\sqrt{3\cdot3}=1/3\). \(\hat A_{0,2}=1/\sqrt{3\cdot4}=1/\sqrt{12}\approx0.2887\). \(\hat A_{2,2}=1/4=0.25\). Symmetric normalization chia theo degree của cả hai đầu cạnh, không chuẩn hóa mỗi hàng để tổng bằng 1; do đó không phải random-walk transition matrix.

**Bài C:** \(X:[500,32]\), \(W^{(0)}:[32,64]\), \(H^{(1)}:[500,64]\), \(W^{(1)}:[64,5]\), logits \(Z:[500,5]\). Mỗi node có 5 logits cho 5 lớp. Target class index có shape `[500]` (hoặc dùng train subset `[N_train]` khi tính loss).

**Bài D:** 3 layers cho receptive field tối đa 3 hops. Thêm layer có thể làm node embeddings giống nhau và thông tin xa bị nén. Dấu hiệu over-smoothing: cosine similarity giữa embeddings tăng, embedding variance giữa node giảm, validation giảm khi tăng depth.

**Bài E:** Đây là transductive learning vì graph/features của test nodes có mặt trong graph train. Nếu test labels không dùng trong loss, không nhất thiết có label leakage. Tuy nhiên, kết quả không chứng minh inductive generalization sang graph mới hoặc node mới không có trong cấu trúc train.

**Bài F:** Test edges lộ trong adjacency, khiến encoder đã nhìn thấy cạnh cần dự đoán. Phải loại validation/test edges khỏi message-passing graph trong training và tuân thủ protocol negative sampling. Metric: ROC-AUC, Average Precision, Hits@K hoặc MRR.

**Bài G:** Neighbor averaging trộn feature của các node khác lớp, làm mất tín hiệu phân biệt. Có thể thử GAT/attention, separate ego-neighbor transforms, relation-aware hoặc heterophily-aware GNN. Cần đo label homophily, feature similarity, degree, edge types và so sánh với MLP trên split không leakage.

**Bài H:** Các graph có số node khác nhau; cần batch graph theo block-diagonal adjacency/edge index với node offsets và graph assignment vector. Readout như mean/sum/max pooling tạo một vector mỗi graph. Mean giảm phụ thuộc số node; sum giữ thông tin về quy mô/số nguyên tử nhưng có thể nhạy với graph size.

## 33. Ghi nhớ

- Graph gồm nodes, edges, node features và adjacency; edge list/sparse matrix phù hợp graph thưa.
- Degree matrix \(D\) chứa tổng trọng số cạnh; Laplacian \(L=D-A\) đo biến thiên tín hiệu trên graph.
- GCN thêm self-loop \(A+I\) để giữ thông tin node hiện tại.
- Symmetric normalization \(\hat A=\tilde D^{-1/2}(A+I)\tilde D^{-1/2}\) kiểm soát ảnh hưởng degree ở hai đầu cạnh.
- Một GCN layer tính \(H^{(l+1)}=\sigma(\hat A H^{(l)}W^{(l)})\): biến đổi feature, tổng hợp hàng xóm và áp activation.
- Nhiều layer mở rộng receptive field theo số hops, nhưng có thể gây over-smoothing và over-squashing.
- GCN thường phù hợp hơn khi graph có homophily; graph heterophilous có thể cần kiến trúc khác.
- Phân biệt node/edge/graph tasks, transductive/inductive protocols và tránh feature/edge/temporal leakage.
- Dùng sparse computation cho graph lớn, sampling khi cần và so sánh với MLP baseline.
- Báo metric phù hợp, support, graph properties, split protocol, nhiều seed và chi phí triển khai.

GCN là một kiến trúc nền tảng giúp mạng nơ-ron học từ cả đặc trưng nút và cấu trúc quan hệ. Hiểu đúng self-loop, degree normalization và message passing là điều kiện để triển khai mô hình chính xác. Hiệu quả cuối cùng vẫn phụ thuộc graph có phản ánh quan hệ thực hay không, dữ liệu được chia đúng protocol và kiến trúc có phù hợp với homophily, quy mô cũng như mục tiêu dự đoán.
