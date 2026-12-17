# Nhận diện oversmoothing, oversquashing và ảnh hưởng của số lớp

Trong Graph Neural Network (GNN), tăng số lớp thường giúp một nút tiếp nhận thông tin từ vùng lân cận xa hơn. Tuy nhiên, mạng sâu không phải lúc nào cũng tốt hơn. Khi thông điệp được truyền qua nhiều lớp, hai vấn đề có thể xuất hiện:

- **Oversmoothing:** biểu diễn của các nút dần trở nên giống nhau, làm mất khả năng phân biệt nút hoặc lớp.
- **Oversquashing:** thông tin từ một vùng lân cận rất lớn bị nén qua một số ít nút/cạnh và đi vào vector ẩn có kích thước cố định; tín hiệu từ các nút xa khó ảnh hưởng đến nút đích.

Hai hiện tượng đều có thể làm hiệu năng GNN suy giảm khi tăng độ sâu, nhưng nguyên nhân khác nhau. Oversmoothing chủ yếu liên quan đến sự đồng nhất hóa biểu diễn qua phép truyền thông điệp lặp lại. Oversquashing liên quan đến cấu trúc đồ thị, bottleneck và giới hạn dung lượng truyền thông tin. Vì vậy, cách chẩn đoán và biện pháp khắc phục cũng khác nhau.

Bài thuộc chương **Mạng đồ thị** của module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

Sau bài học, người học có thể:

- Giải thích cơ chế message passing và receptive field theo số lớp.
- Nhận diện dấu hiệu oversmoothing qua cosine similarity, Dirichlet energy, variance và khả năng phân lớp.
- Giải thích oversquashing bằng neighborhood growth, graph bottleneck và Jacobian sensitivity.
- Phân biệt hai hiện tượng qua thí nghiệm và biểu đồ theo depth.
- Đánh giá tác động của số lớp đến chất lượng, gradient, bộ nhớ và thời gian.
- Chọn residual/skip connections, normalization, DropEdge, PairNorm, graph rewiring hoặc kiến trúc đa tỉ lệ theo đúng nguyên nhân.
- Thiết kế thí nghiệm depth ablation có kiểm soát và báo cáo được giới hạn của metric.

## 1. Message passing và receptive field

GNN thường cập nhật biểu diễn của nút bằng cách tổng hợp thông tin từ các nút lân cận. Một dạng message passing tổng quát:

$$
m_v^{(\ell)}=
\operatorname{AGG}_{u\in\mathcal{N}(v)}
\phi_\ell(h_v^{(\ell)},h_u^{(\ell)},e_{uv}),
$$

$$
h_v^{(\ell+1)}=
\psi_\ell(h_v^{(\ell)},m_v^{(\ell)}),
$$

trong đó:

- \(h_v^{(\ell)}\) là embedding của nút v ở layer \(\ell\).
- \(\mathcal{N}(v)\) là tập hàng xóm của v.
- \(e_{uv}\) là đặc trưng cạnh nếu có.
- \(\phi\) tạo thông điệp, AGG tổng hợp thông điệp, \(\psi\) cập nhật embedding.

Trong GNN truyền thông điệp một hop mỗi lớp, sau k lớp, embedding của v có thể phụ thuộc vào các nút trong k-hop neighborhood. Đây là **receptive field** theo cấu trúc đồ thị.

~~~text
Layer 0:       v
               |
Layer 1:    1-hop neighbors
               |
Layer 2:    2-hop neighborhood
               |
Layer 3:    3-hop neighborhood
~~~

Receptive field tăng không có nghĩa mọi thông tin ở xa đều đến được nút đích đầy đủ. Thông tin phải đi qua các phép tổng hợp, biến đổi và kích thước embedding hữu hạn tại mỗi bước.

### 1.1. Ví dụ GCN

Với adjacency matrix A, thêm self-loop:

$$
\tilde{A}=A+I,\qquad
\tilde{D}_{ii}=\sum_j\tilde{A}_{ij}.
$$

Một layer Graph Convolutional Network (GCN) có dạng:

$$
H^{(\ell+1)}=
\sigma\left(
\tilde{D}^{-\frac12}\tilde{A}
\tilde{D}^{-\frac12}
H^{(\ell)}W^{(\ell)}
\right).
$$

Phép nhân với ma trận kề đã chuẩn hóa trộn biểu diễn của các nút lân cận. Lặp phép trộn nhiều lần có thể làm giảm khác biệt giữa embedding của các nút gần nhau.

### 1.2. Tại sao tăng số lớp có thể hữu ích?

Một mô hình nông chỉ nhìn thấy vùng lân cận nhỏ. Nếu nhãn của nút phụ thuộc vào quan hệ nhiều hop, thêm lớp có thể đưa thông tin cần thiết vào receptive field.

Ví dụ:

- Trong mạng xã hội, hành vi của một người có thể phụ thuộc vào bạn của bạn.
- Trong mạng giao dịch, một nút rủi ro có thể liên quan đến một chuỗi trung gian.
- Trong đồ thị phân tử, tác động của một nguyên tử có thể lan qua nhiều liên kết.
- Trong mạng giao thông, trạng thái một nút có thể phụ thuộc vào vùng xa qua nhiều cạnh.

Tuy nhiên, khi receptive field lớn hơn, số nút có thể ảnh hưởng đến v tăng nhanh. Mô hình phải truyền và nén thông tin qua nhiều lớp, dẫn đến oversmoothing hoặc oversquashing.

## 2. Oversmoothing là gì?

Oversmoothing xảy ra khi embedding của các nút trở nên quá giống nhau sau nhiều bước message passing. Mạng mất khả năng phân biệt các nút, kể cả khi chúng thuộc các lớp khác nhau.

Trực giác: mỗi lớp trộn embedding của một nút với hàng xóm. Lặp phép trộn nhiều lần khiến đặc trưng cục bộ bị hòa lẫn. Trong một số điều kiện, các biểu diễn tiến gần một không gian con có chiều thấp hoặc trạng thái đồng nhất trong từng thành phần liên thông.

### 2.1. Góc nhìn ma trận

Xét một mô hình tuyến tính đơn giản, bỏ qua activation và weight matrix:

$$
H^{(L)}=P^L X,
$$

trong đó P là ma trận propagation đã chuẩn hóa và X là đặc trưng đầu vào.

Nếu P có trị riêng với độ lớn nhỏ hơn 1, các thành phần tương ứng bị suy giảm khi lũy thừa P tăng. Thành phần ứng với trị riêng chi phối còn lại lâu hơn; biểu diễn có thể co lại về một số hướng phổ trội.

Với đồ thị liên thông và phép propagation phù hợp, các embedding có thể hội tụ về cùng một hướng sau chuẩn hóa. Với đồ thị có nhiều thành phần liên thông hoặc nhiều lớp/nhóm cấu trúc, mức hội tụ có thể khác nhau giữa các thành phần; không nên khẳng định mọi GNN đều làm toàn bộ nút thành một vector giống hệt nhau.

### 2.2. Liên hệ với low-pass filtering

Graph convolution thường làm trơn tín hiệu trên đồ thị: các nút kề nhau có embedding gần nhau hơn. Điều này có ích khi nhãn có homophily, tức nút nối với nhau thường có nhãn tương tự.

Nếu làm trơn quá mạnh:

- Khác biệt giữa các nút cùng vùng bị triệt tiêu.
- Ranh giới giữa các lớp bị nhòe.
- Tần số đồ thị cao bị suy giảm.
- Embedding mất thông tin phân biệt cần cho downstream task.

Trong đồ thị heterophily, nút kề nhau có thể mang nhãn khác nhau; làm trơn quá mạnh có thể gây hại ngay cả ở mạng nông.

### 2.3. Dấu hiệu quan sát

Một số dấu hiệu thường gặp:

- Cosine similarity trung bình giữa embedding của các nút tăng theo layer.
- Variance giữa embedding giảm.
- Dirichlet energy của tín hiệu embedding giảm mạnh.
- Khoảng cách giữa các lớp trong embedding giảm.
- Train loss có thể vẫn giảm nhưng validation accuracy/F1 đạt đỉnh rồi giảm khi thêm lớp.
- Linear probe trên embedding ở layer sâu cho kết quả kém hơn layer trung gian.

Không một dấu hiệu đơn lẻ nào chứng minh oversmoothing. Ví dụ Dirichlet energy thấp có thể phản ánh tín hiệu vốn mượt hoặc đồ thị homophilous; cần so sánh theo depth, baseline và hiệu năng tác vụ.

## 3. Đo oversmoothing

### 3.1. Pairwise cosine similarity

Với embedding nút \(h_i,h_j\):

$$
\operatorname{cos}(h_i,h_j)=
\frac{h_i^\top h_j}
{\|h_i\|_2\|h_j\|_2+\epsilon}.
$$

Có thể đo cosine similarity giữa các nút kề nhau hoặc các cặp nút khác nhau. Nếu similarity tăng nhanh theo depth, đó là một dấu hiệu embedding đang đồng nhất hóa.

Nên phân tích riêng:

- Cặp nút cùng nhãn.
- Cặp nút khác nhãn.
- Cặp nút có cạnh và cặp không có cạnh.
- Cặp trong cùng community và giữa community.

Nếu mọi cặp đều có cosine cao, biểu diễn có thể bị collapse. Nếu chỉ cặp cùng nhãn tăng similarity, đó có thể là tín hiệu phân cụm hữu ích.

### 3.2. Dirichlet energy

Với ma trận embedding H và graph Laplacian L:

$$
\mathcal{E}(H)=
\operatorname{Tr}(H^\top L H).
$$

Với đồ thị vô hướng không trọng số, một dạng tương đương:

$$
\mathcal{E}(H)=
\frac12\sum_{(u,v)\in E}
\|h_u-h_v\|_2^2.
$$

Dirichlet energy thấp nghĩa là embedding của các nút nối cạnh có xu hướng gần nhau. Nếu energy giảm dần rất mạnh theo layer, mô hình có thể đang làm trơn quá mức.

Cần nêu rõ Laplacian dùng dạng combinatorial hay normalized, có self-loop hay không, và có chuẩn hóa theo số cạnh/nút hay không. Nếu không, energy giữa đồ thị khác kích thước không thể so trực tiếp.

### 3.3. Embedding variance và rank

Có thể đo variance theo nút:

$$
V(H)=\frac1N\sum_{v=1}^{N}
\|h_v-\bar{h}\|_2^2,
\qquad
\bar{h}=\frac1N\sum_v h_v.
$$

Variance tiến về 0 là dấu hiệu các embedding co lại quanh cùng một vector. Ngoài ra, singular values của ma trận embedding có thể cho thấy effective rank giảm.

Variance thấp không nhất thiết là lỗi nếu tác vụ có biểu diễn tối ưu rất gọn; cần kết hợp với phân tách lớp và downstream performance.

### 3.4. Khả năng phân biệt downstream

Đóng băng embedding ở từng layer rồi huấn luyện cùng một linear classifier/probe trên cùng split. So sánh accuracy, macro-F1 hoặc metric phù hợp theo layer.

Nếu embedding ở layer sâu khó phân lớp hơn rõ rệt, trong khi các điều kiện probe được giữ cố định, đó là bằng chứng thực nghiệm mạnh hơn việc chỉ nhìn cosine similarity.

### 3.5. Không nhầm oversmoothing với overfitting

Overfitting là mô hình học quá sát train và tổng quát hóa kém; oversmoothing là hiện tượng biểu diễn bị đồng nhất hóa do propagation. Hai hiện tượng có thể xuất hiện cùng lúc, nhưng không tương đương.

Để phân biệt:

- Theo dõi embedding statistics theo layer.
- So sánh train và validation.
- Thử linear probe trên từng layer.
- Kiểm tra mô hình có collapse ngay cả khi dropout/weight decay được điều chỉnh hay không.

## 4. Oversquashing là gì?

Oversquashing xảy ra khi thông tin từ một số lượng rất lớn nút trong receptive field phải đi qua một số ít cạnh hoặc nút trung gian, rồi được nén vào vector ẩn có chiều cố định.

Sau L lớp, một nút có thể nhận ảnh hưởng từ rất nhiều nút L-hop. Nhưng mỗi nút chỉ truyền một vector kích thước d qua mỗi cạnh; khi nhiều tín hiệu cạnh tranh qua bottleneck, mô hình khó giữ đầy đủ thông tin từ tất cả nguồn.

### 4.1. Neighborhood growth

Trong đồ thị có branching factor b, số nút cách nút gốc đúng k hop có thể tăng xấp xỉ:

$$
|\mathcal{N}_k(v)|\propto b^k
$$

trong một cấu trúc cây lý tưởng. Trong khi đó, kích thước hidden state của nút vẫn là d cố định. Thông tin từ vùng lân cận tăng nhanh nhưng kênh truyền tại bottleneck không tăng tương ứng.

### 4.2. Graph bottleneck

Một bottleneck là một tập nhỏ cạnh hoặc nút mà nhiều đường đi từ vùng nguồn đến nút đích phải đi qua. Nếu xóa một số ít cạnh đã làm ngắt nhiều đường truyền, vùng đó có thể là điểm nghẽn thông tin.

~~~text
Vùng nguồn rộng             Nút đích
 a1  a2  a3                   t
  \  |  /                     ^
   \ | /                      |
   [u] ---- [bottleneck] -----+
   / | \
  /  |  \
 a4  a5  a6

Nhiều tín hiệu phải đi qua một số ít kênh trung gian.
~~~

Trong GNN, bottleneck có thể xuất hiện ở cầu nối giữa hai community, nút articulation hoặc vùng có edge cut nhỏ.

### 4.3. Jacobian sensitivity

Một góc nhìn lý thuyết là đo mức độ biểu diễn ở nút đích v nhạy với đặc trưng ở nút nguồn u:

$$
J_{u\rightarrow v}^{(L)}
=\frac{\partial h_v^{(L)}}{\partial x_u}.
$$

Nếu nhiều nguồn xa có ảnh hưởng rất nhỏ đến embedding đích, gradient/Jacobian sensitivity có thể cho thấy tín hiệu bị suy yếu hoặc bị nén khi truyền qua graph.

Jacobian norm nhỏ không tự động chứng minh oversquashing: vanishing gradients, activation saturation hoặc kiến trúc cũng có thể gây ra. Cần phân tích theo khoảng cách, topology và can thiệp cấu trúc.

### 4.4. Tại sao chỉ tăng số lớp không giải quyết được?

Tăng L mở rộng receptive field, nhưng nếu các đường từ vùng xa vẫn phải đi qua bottleneck, thêm lớp chỉ làm thông tin đi qua cùng kênh nhiều lần. Tín hiệu có thể tiếp tục bị nén hoặc suy yếu.

Đây là khác biệt quan trọng với cách nhìn đơn giản “mạng sâu hơn sẽ biết nhiều ngữ cảnh hơn”. Mạng có thể có receptive field lớn về mặt lý thuyết nhưng không khai thác hiệu quả thông tin từ vùng đó.

## 5. Đo oversquashing

Oversquashing không có một scalar metric phổ quát. Nên kết hợp các phép đo cấu trúc, độ nhạy thông tin và hiệu năng theo khoảng cách.

### 5.1. Neighborhood size theo hop

Đếm số nút trong k-hop neighborhood:

$$
n_k(v)=|\{u:d(u,v)=k\}|.
$$

Nếu n_k tăng nhanh trong khi hidden dimension d không đổi, áp lực nén có thể lớn hơn ở các hop xa. Đây là chỉ báo cấu trúc, không trực tiếp đo lượng thông tin độc lập.

### 5.2. Edge cuts và bottleneck

Phân tích số cạnh cần cắt để tách vùng nguồn khỏi nút/vùng đích. Edge cut nhỏ nhưng phải truyền thông tin từ nhiều nút nguồn là một dấu hiệu bottleneck.

Các chỉ báo có thể dùng:

- Edge connectivity hoặc minimum cut.
- Số lượng đường đi độc lập giữa vùng nguồn và đích.
- Betweenness centrality của cạnh/nút.
- Kích thước frontier qua từng hop.
- Graph curvature hoặc curvature-inspired bottleneck score.

Không nên coi betweenness hoặc curvature là bằng chứng duy nhất. Chúng là chỉ báo cấu trúc cần đối chiếu với task và propagation scheme.

### 5.3. Độ nhạy theo khoảng cách

Chọn các nút nguồn ở khoảng cách 1, 2, ..., L từ nút đích. Đo norm của Jacobian hoặc thay đổi embedding đích khi perturb đặc trưng nguồn:

$$
s_k=
\mathbb{E}_{d(u,v)=k}
\left\|
\frac{\partial h_v^{(L)}}{\partial x_u}
\right\|_F.
$$

Nếu sensitivity giảm rất mạnh theo khoảng cách, thông tin từ xa có thể khó tác động tới đích. So sánh giữa graph gốc và graph đã rewiring giúp kiểm tra giả thuyết bottleneck.

### 5.4. Long-range task performance

Thiết kế tác vụ mà nhãn nút đích phụ thuộc vào feature của một nút nguồn ở xa. Đo accuracy/F1 theo shortest-path distance.

Nếu mô hình hoạt động tốt với nguồn gần nhưng giảm mạnh khi nguồn xa hơn, đây có thể là biểu hiện oversquashing hoặc thiếu receptive field. Để phân biệt, cần kiểm tra liệu tăng depth có cải thiện khoảng cách ngắn nhưng không cải thiện khoảng cách xa, và liệu rewiring có giúp khôi phục tín hiệu.

### 5.5. Kiểm tra bằng can thiệp

Một cách kiểm tra mạnh hơn là thay đổi cấu trúc có kiểm soát:

- Thêm cạnh shortcut giữa vùng nguồn và vùng đích.
- Tạo virtual node hoặc global token.
- Thay đổi edge connectivity mà giữ nguyên node features/labels.
- So sánh performance trước và sau rewiring.

Nếu thêm một số cạnh hợp lý cải thiện rõ long-range task mà không làm thay đổi thông tin đầu vào, bottleneck topology có thể là nguyên nhân. Cần đảm bảo không đưa trực tiếp nhãn hoặc thông tin target vào cạnh mới.

## 6. Phân biệt oversmoothing và oversquashing

| Tiêu chí | Oversmoothing | Oversquashing |
|---|---|---|
| Cơ chế chính | Embedding các nút bị đồng nhất hóa qua propagation lặp | Nhiều thông tin từ xa bị nén qua bottleneck vào vector hữu hạn |
| Yếu tố nổi bật | Số lớp, phép propagation, normalization, homophily | Neighborhood growth, graph topology, edge cuts, hidden dimension |
| Dấu hiệu embedding | Cosine similarity tăng, variance/rank giảm, Dirichlet energy thấp | Nguồn xa có ảnh hưởng yếu; long-range dependency khó học |
| Vai trò depth | Thường nặng hơn khi propagation lặp nhiều lớp | Receptive field lớn hơn nhưng thông tin có thể bị nén thêm |
| Chẩn đoán | Embedding similarity, energy, probe theo layer | Jacobian theo distance, bottleneck metrics, long-range task |
| Biện pháp thường thử | Residual/initial residual, normalization, DropEdge, PairNorm, layer aggregation | Graph rewiring, shortcut edges, virtual/global nodes, hierarchy, tăng kênh truyền |
| Rủi ro khi xử lý | Giảm smoothing quá mạnh có thể làm mất lợi ích homophily | Rewiring tùy tiện có thể thêm cạnh sai hoặc làm đổi semantics |

Hai hiện tượng có thể đồng thời xảy ra. Ví dụ, graph sâu có bottleneck và propagation mạnh có thể vừa nén thông tin xa vừa làm các embedding còn lại trở nên giống nhau. Khi đó cần nhiều phép đo và ablation, không gán mọi suy giảm cho một nguyên nhân.

## 7. Ảnh hưởng của số lớp

Số lớp quyết định receptive field, số lần biến đổi biểu diễn và chi phí tính toán. Quan hệ giữa depth và hiệu năng thường không đơn điệu.

### 7.1. Mạng quá nông

Nếu tác vụ cần thông tin nhiều hop nhưng mô hình chỉ có một hoặc hai lớp, receptive field có thể không đủ. Mô hình bỏ lỡ quan hệ dài hạn dù propagation mỗi lớp hoạt động tốt.

### 7.2. Độ sâu vừa phải

Một số lớp có thể cân bằng giữa:

- Thu thập ngữ cảnh đủ rộng.
- Giữ được khác biệt giữa nút.
- Tránh quá nhiều bước truyền thông điệp.
- Giới hạn compute, memory và overfitting.

Độ sâu phù hợp phụ thuộc graph diameter, degree distribution, homophily/heterophily và nhiệm vụ.

### 7.3. Mạng quá sâu

Khi tăng số lớp, có thể xuất hiện:

- Oversmoothing.
- Oversquashing.
- Vanishing/exploding gradients.
- Overfitting hoặc optimization khó.
- Tăng latency và memory.
- Thông tin cục bộ hữu ích bị pha loãng bởi nhiều bước aggregation.

Không nên đặt một ngưỡng “quá sâu” cố định cho mọi graph. Một mạng 8 lớp có thể sâu với graph nhỏ, nhưng vẫn nông với một tác vụ cần thông tin ở khoảng cách lớn.

### 7.4. Đường cong depth ablation

Huấn luyện cùng một kiến trúc ở các depth khác nhau, ví dụ 1, 2, 3, 4, 6, 8 và 12 lớp. Giữ các yếu tố khác tương đương rồi vẽ:

- Validation metric theo số lớp.
- Train/validation loss theo số lớp.
- Dirichlet energy hoặc embedding similarity theo layer.
- Gradient norm theo layer.
- Latency và peak memory.

Một đường cong validation tăng rồi giảm là dấu hiệu cần phân tích; nó chưa cho biết nguyên nhân là oversmoothing, oversquashing hay optimization. Ghép đường cong với diagnostic theo layer để kết luận.

### 7.5. Depth và receptive field không đồng nhất với thông tin hữu ích

Một nút có thể nằm trong k-hop neighborhood nhưng thông tin của nó không đóng góp hữu ích do:

- Cạnh trung gian có trọng số thấp hoặc bị attention loại.
- Nút trung gian tổng hợp quá nhiều tín hiệu.
- Thông tin bị triệt tiêu qua nonlinear transformation.
- Bottleneck hạn chế số kênh truyền.
- Nhiễu từ vùng lân cận không liên quan tăng theo depth.

Do đó, receptive field lý thuyết chỉ cho biết nơi thông tin có thể đến, không đo mức thông tin thực tế được giữ lại.

## 8. Biện pháp giảm oversmoothing

Các biện pháp sau tác động đến quá trình đồng nhất hóa biểu diễn. Cần chọn theo kiến trúc và kiểm tra bằng ablation; kết hợp quá nhiều kỹ thuật cùng lúc khiến khó xác định yếu tố nào có tác dụng.

### 8.1. Residual connections

Residual connection giữ một phần biểu diễn trước đó:

$$
h_v^{(\ell+1)}=
\sigma\left(
F_\ell(h_v^{(\ell)},\{h_u^{(\ell)}\})
+h_v^{(\ell)}
\right).
$$

Đường tắt giúp thông tin gốc đi qua nhiều lớp và hỗ trợ gradient. Tuy nhiên, residual đơn giản không bảo đảm loại bỏ oversmoothing nếu nhánh message passing vẫn chi phối hoặc graph propagation vẫn làm embedding co lại.

### 8.2. Initial residual và GCNII

GCNII đưa biểu diễn đầu vào ban đầu trở lại các layer sâu, kết hợp identity mapping:

$$
H^{(\ell+1)}=
\sigma\left(
\left((1-\alpha_\ell)\tilde{P}H^{(\ell)}
+\alpha_\ell H^{(0)}\right)
\left((1-\beta_\ell)I+\beta_\ell W^{(\ell)}\right)
\right),
$$

trong đó \(\tilde{P}\) là propagation operator, \(\alpha_\ell\) kiểm soát lượng initial residual và \(\beta_\ell\) điều khiển identity mapping. Công thức trên mô tả ý tưởng cốt lõi; cách tham số hóa và chuẩn hóa chi tiết phụ thuộc implementation.

Initial residual giúp giữ thông tin đầu vào xuyên suốt mạng sâu, giảm nguy cơ biểu diễn bị đồng nhất hóa hoàn toàn.

### 8.3. PairNorm

PairNorm chuẩn hóa embedding để giữ độ phân tán giữa các nút. Một dạng đơn giản:

$$
\tilde{h}_i=h_i-\frac1N\sum_j h_j,
$$

$$
h_i'=
s\frac{\tilde{h}_i}
{\sqrt{\frac1N\sum_j\|\tilde{h}_j\|_2^2+\epsilon}}.
$$

Hệ số s đặt mức scale chung. PairNorm hạn chế embedding co lại về một điểm, nhưng không tự khôi phục thông tin đã mất do bottleneck và có thể ảnh hưởng đến scale feature cần cho tác vụ.

### 8.4. DropEdge

DropEdge ngẫu nhiên bỏ một phần cạnh trong quá trình training. Việc giảm số cạnh mỗi propagation step có thể làm chậm quá trình làm trơn và hoạt động như regularization.

Đánh đổi:

- Bỏ cạnh quá mạnh làm mất quan hệ hữu ích.
- Có thể gây bất lợi cho graph thưa hoặc node degree thấp.
- Cần phân biệt dropout cạnh lúc train với topology thật khi inference.

### 8.5. Jumping Knowledge (JK)

Jumping Knowledge kết hợp embedding từ nhiều layer:

$$
h_v^{\mathrm{JK}}=
\operatorname{COMBINE}
(h_v^{(1)},h_v^{(2)},\ldots,h_v^{(L)}).
$$

COMBINE có thể là concatenation, max pooling hoặc attention. Mô hình downstream có thể chọn thông tin ở layer nông thay vì chỉ dùng layer cuối đã bị oversmoothing.

JK không ngăn propagation sâu làm mượt embedding bên trong; nó giữ lại các biểu diễn trung gian để bộ dự đoán sử dụng.

### 8.6. Normalization và graph-specific normalization

BatchNorm, LayerNorm, GraphNorm hoặc PairNorm có thể ổn định scale và phân phối embedding. Tuy nhiên, normalization không đồng nghĩa với việc giữ khác biệt giữa các nút. Cần chọn loại normalization theo cách tính statistics và cấu trúc batch/graph.

GraphNorm chuẩn hóa theo graph có thể giúp tối ưu trên graph-level tasks; PairNorm được thiết kế để kiểm soát khoảng cách giữa node embeddings. Không nên thay thế các loại normalization cho nhau mà không kiểm tra.

### 8.7. Decoupled propagation

Một số kiến trúc tách bước lan truyền đặc trưng khỏi bước học biến đổi, hoặc kết hợp nhiều bậc propagation thay vì xếp chồng các layer message passing đồng nhất. APPNP là ví dụ dùng prediction network kết hợp personalized PageRank propagation, giúp giữ kết nối với biểu diễn ban đầu qua nhiều bước.

Ý tưởng chung là tránh để mỗi layer liên tục thay thế hoàn toàn embedding bằng trung bình hàng xóm.

## 9. Biện pháp giảm oversquashing

Oversquashing thường cần can thiệp vào đường truyền thông tin hoặc cách mô hình biểu diễn thông tin xa. Chỉ thêm residual hoặc normalization không nhất thiết giải quyết bottleneck topology.

### 9.1. Graph rewiring và shortcut edges

Graph rewiring thêm, bỏ hoặc thay đổi cạnh để cải thiện đường truyền giữa vùng nguồn và đích:

- Thêm shortcut giữa các nút ở xa nhưng có quan hệ liên quan.
- Tăng connectivity qua bottleneck.
- Dùng curvature hoặc graph structure để tìm vùng cần nối.
- Loại cạnh nhiễu nếu chúng tạo đường truyền không hữu ích.

Shortcut có thể giảm số hop và giảm số thông điệp phải nén qua một bottleneck. Nhưng thêm cạnh tùy tiện có thể phá semantics, tạo shortcut giả hoặc làm tăng nhiễu. Quy tắc rewiring phải chỉ dựa trên thông tin có sẵn và không dùng nhãn test.

### 9.2. Virtual node hoặc global node

Thêm một virtual node kết nối với nhiều hoặc toàn bộ nút để tạo kênh trao đổi toàn cục. Các nút có thể gửi thông tin lên global node rồi nhận thông tin đã tổng hợp.

Ưu điểm là rút ngắn đường truyền giữa các vùng xa. Hạn chế là global node có thể trở thành bottleneck mới nếu mọi thông tin đều phải nén vào một vector; cần kiểm tra kích thước, số global tokens và cách tổng hợp.

### 9.3. Hierarchical pooling và coarsening

Graph pooling gom nút thành supernodes ở các mức khác nhau. Thông tin có thể được truyền ở cấp coarse graph rồi phân phối lại xuống các nút.

Hierarchical processing giúp mô hình học quan hệ đa tỉ lệ và rút ngắn đường truyền dài. Đổi lại, pooling có thể làm mất chi tiết nút/cạnh; cần giữ skip connections hoặc unpooling nếu tác vụ cần dự đoán node-level.

### 9.4. Attention và edge features

Attention cho phép mô hình chọn trọng số khác nhau cho hàng xóm thay vì lấy trung bình đồng đều. Edge features có thể mô tả loại quan hệ, khoảng cách hoặc cường độ kết nối.

Attention không tự động loại bỏ oversquashing: nếu thông tin quan trọng vẫn phải đi qua một số ít cạnh, trọng số attention không tạo thêm dung lượng đường truyền. Nó giúp chọn lọc thông điệp, nhưng topology vẫn quan trọng.

### 9.5. Tăng hidden dimension

Vector ẩn rộng hơn có thể mang nhiều thành phần thông tin hơn qua một cạnh. Tuy nhiên:

- Chi phí tham số, activation và truyền thông điệp tăng.
- Không khắc phục được bottleneck topology trong mọi trường hợp.
- Thông tin có thể vẫn bị suy yếu qua nhiều bước.

Tăng dimension nên được đánh giá cùng graph rewiring và long-range task, không coi là lời giải duy nhất.

### 9.6. Positional và structural encodings

Distance encoding, Laplacian positional encoding, random-walk structural encoding hoặc shortest-path features giúp mô hình biết vị trí tương đối và cấu trúc xa. Chúng có thể cung cấp tín hiệu đường đi mà message passing cục bộ khó truyền.

Các encoding này có chi phí tiền xử lý và có thể không ổn định khi graph thay đổi. Với graph động, cần bảo đảm encoding được tính từ topology khả dụng tại thời điểm dự báo.

## 10. Chọn biện pháp theo dấu hiệu

| Quan sát | Nguyên nhân cần kiểm tra | Hướng thử nghiệm |
|---|---|---|
| Cosine similarity giữa node embeddings tăng nhanh theo layer | Oversmoothing | JK, residual/initial residual, PairNorm, DropEdge |
| Dirichlet energy giảm mạnh, probe sâu kém hơn probe trung gian | Oversmoothing | Giảm propagation depth, GCNII, decoupled propagation |
| Nút xa có ảnh hưởng rất nhỏ dù nằm trong receptive field | Oversquashing hoặc vanishing sensitivity | Jacobian-by-distance, shortcut/rewiring, global nodes |
| Hiệu năng giảm theo shortest-path distance trên long-range task | Oversquashing hoặc receptive field thiếu hiệu quả | Rewiring, hierarchy, structural encodings |
| Thêm shortcut cạnh hợp lệ cải thiện long-range task | Bottleneck topology có khả năng là nguyên nhân | Phân tích edge cut, rewiring có kiểm soát |
| Train metric cao, validation thấp nhưng embedding không collapse | Overfitting/domain shift có thể nổi trội | Regularization, split, data augmentation |
| Gradient norm giảm qua nhiều layer | Optimization/vanishing gradient | Residual, normalization, initialization, optimizer |

Không nên chọn kỹ thuật chỉ từ một dấu hiệu. Ví dụ gradient nhỏ có thể do vanishing gradient mà không phải oversquashing; cosine cao có thể do graph homophily tự nhiên.

## 11. Ví dụ Python: đo chỉ báo oversmoothing theo layer

Ví dụ dùng PyTorch tensor và `edge_index` theo quy ước [2, E]. Nó tính:

- Mean cosine similarity giữa embedding của hai đầu cạnh.
- Dirichlet energy trung bình trên cạnh.
- Variance giữa node embeddings.

~~~python
import torch
import torch.nn.functional as F

def graph_embedding_diagnostics(x, edge_index, eps=1e-8):
    # x: [num_nodes, hidden_dim]
    # edge_index: [2, num_edges], graph vô hướng nên mỗi cạnh
    # có thể xuất hiện theo cả hai chiều.
    src, dst = edge_index

    x_src = x[src]
    x_dst = x[dst]

    cosine = F.cosine_similarity(x_src, x_dst, dim=-1, eps=eps)
    edge_sq_dist = (x_src - x_dst).pow(2).sum(dim=-1)

    centered = x - x.mean(dim=0, keepdim=True)
    node_variance = centered.pow(2).sum(dim=-1).mean()

    return {
        "mean_edge_cosine": cosine.mean().item(),
        "mean_edge_squared_distance": edge_sq_dist.mean().item(),
        "node_embedding_variance": node_variance.item(),
    }
~~~

Gọi hàm sau mỗi layer và lưu kết quả để vẽ theo depth. Nếu graph có self-loop, nên loại self-loop khỏi edge_index khi tính edge cosine và energy vì self-distance luôn bằng 0, còn self-cosine luôn gần 1. Với graph có trọng số, cần cân nhắc trọng số cạnh trong phép tổng hợp.

Các chỉ báo này là diagnostic, không phải metric chất lượng mô hình. Cần so sánh cùng graph, cùng node subset và cùng quy tắc chuẩn hóa giữa các layer.

## 12. Ví dụ thí nghiệm depth ablation

Một thí nghiệm cơ bản có thể dùng cùng dataset và kiến trúc GNN, chỉ thay số message-passing layers.

### 12.1. Thiết kế

Chọn depth:

$$
L\in\{1,2,3,4,6,8,12\}.
$$

Giữ cố định:

- Train/validation/test split.
- Hidden dimension và loại aggregation.
- Optimizer, learning rate schedule và epoch budget.
- Dropout, weight decay và preprocessing.
- Early stopping protocol.
- Số seed và cách chọn checkpoint.

Nếu depth lớn làm số tham số tăng, báo cả parameter count. Có thể chạy thêm một thí nghiệm giữ tổng parameter budget gần tương đương để tách ảnh hưởng depth khỏi model capacity.

### 12.2. Metric cần ghi

| Nhóm | Chỉ số |
|---|---|
| Downstream | Accuracy, macro-F1, ROC-AUC hoặc metric tác vụ |
| Embedding | Edge cosine, Dirichlet energy, variance, effective rank |
| Optimization | Train/validation loss, gradient norm, convergence steps |
| Resource | Parameter count, peak memory, epoch time, inference latency |
| Long-range | Metric theo shortest-path distance hoặc source-target separation |

### 12.3. Đọc kết quả

- Nếu metric tác vụ đạt đỉnh ở depth nhỏ rồi giảm, đồng thời edge cosine tăng và variance giảm, oversmoothing là giả thuyết đáng kiểm tra.
- Nếu metric giảm mạnh theo khoảng cách nguồn-đích, nhưng embedding không collapse rõ, oversquashing có thể là vấn đề.
- Nếu rewiring cải thiện long-range performance nhưng ít thay đổi embedding similarity, kết quả ủng hộ giả thuyết bottleneck.
- Nếu train metric cao nhưng validation thấp, cần kiểm tra overfitting và split trước khi quy kết cho depth.
- Nếu gradient norm suy giảm mạnh, cần kiểm tra optimization và vanishing gradient.

## 13. Ví dụ thí nghiệm kiểm tra oversquashing

Thiết kế một tác vụ synthetic có cấu trúc:

1. Tạo graph có hai vùng liên kết dày, nối nhau bằng một edge cut nhỏ.
2. Chọn node nguồn trong vùng A và node đích trong vùng B.
3. Gán nhãn node đích theo một bit hoặc thuộc tính ở node nguồn xa.
4. Tăng khoảng cách nguồn-đích hoặc số nhánh trong vùng A.
5. Huấn luyện cùng GNN trên graph gốc và graph đã thêm shortcut hợp lệ.
6. Đo accuracy theo distance, Jacobian sensitivity và thời gian huấn luyện.

Nếu mô hình thất bại khi số nguồn tăng hoặc đường truyền đi qua bottleneck, rồi cải thiện sau rewiring trong khi các yếu tố khác giữ nguyên, đây là bằng chứng hỗ trợ oversquashing.

Lưu ý: nếu nhãn được tạo trực tiếp từ node nguồn, không được thêm cạnh hoặc feature chứa chính nhãn vào input. Cần tách graph generator và split test độc lập để tránh mô hình ghi nhớ topology cụ thể.

## 14. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
|---|---|---|
| Gọi mọi suy giảm khi tăng depth là oversmoothing | Có thể do overfitting, optimization hoặc oversquashing | Đo embedding, gradient và long-range sensitivity |
| Dùng cosine similarity duy nhất để kết luận | Similarity cao có thể do homophily | Kết hợp variance, energy, probe và label separation |
| Coi Dirichlet energy thấp luôn xấu | Tín hiệu mượt có thể phù hợp graph/task | So với baseline và downstream metric |
| Nghĩ thêm lớp luôn làm mô hình biết thêm thông tin hữu ích | Receptive field lớn nhưng thông tin có thể bị nén | Kiểm tra bottleneck và sensitivity theo distance |
| Dùng residual để tuyên bố đã giải quyết oversquashing | Residual không thay đổi topology của đường truyền | Thử rewiring, global node hoặc hierarchy |
| Dùng attention và cho rằng bottleneck biến mất | Attention chọn trọng số nhưng không tự thêm capacity đường đi | Phân tích edge cut và can thiệp topology |
| Rewire tùy tiện để tăng số cạnh | Có thể tạo quan hệ giả và leakage | Dùng quy tắc cấu trúc/miền hợp lệ, ablation |
| So sánh depth với hyperparameter khác nhau | Không biết thay đổi nào gây ra kết quả | Giữ protocol cố định và dùng nhiều seed |
| Chỉ báo accuracy trung bình | Che lỗi trên nút xa hoặc nhóm hiếm | Báo metric theo distance, degree và community |
| Bỏ qua chi phí khi tăng hidden dimension | Chất lượng tăng nhưng không khả thi triển khai | Báo parameters, memory và latency |

## 15. Quy trình chẩn đoán và lựa chọn kiến trúc

1. **Xác định quan hệ cần học:** tác vụ cần thông tin mấy hop, có phụ thuộc xa hay không, graph homophilous hay heterophilous?
2. **Đo cấu trúc graph:** degree distribution, diameter, neighborhood growth, community, edge cuts và component.
3. **Tạo depth baseline:** huấn luyện vài depth với cùng protocol và nhiều seed.
4. **Theo dõi embedding theo layer:** edge cosine, Dirichlet energy, variance, effective rank và linear probe.
5. **Theo dõi long-range behavior:** metric theo shortest-path distance, Jacobian/perturbation sensitivity và bottleneck.
6. **Kiểm tra nguyên nhân khác:** overfitting, gradient vanishing, oversmoothing, oversquashing, heterophily và data leakage.
7. **Chọn can thiệp:** residual/JK/PairNorm cho biểu diễn bị làm trơn; rewiring/global node/hierarchy cho bottleneck; optimizer/initialization cho vấn đề gradient.
8. **Ablation từng kỹ thuật:** thay một yếu tố mỗi lần, sau đó thử kết hợp các kỹ thuật có bằng chứng hỗ trợ.
9. **Đánh giá trade-off:** chất lượng, độ ổn định theo seed, số tham số, memory và latency.
10. **Báo cáo giới hạn:** nêu graph split, depth, hidden dimension, diagnostic và trường hợp mô hình vẫn thất bại.

## 16. Bài tập tự kiểm tra

1. Với message passing một hop mỗi layer, sau L lớp nút v có receptive field tối đa bao nhiêu hop?
2. Giải thích vì sao GCN có xu hướng làm mượt embedding khi lặp propagation nhiều lần.
3. Oversmoothing khác oversquashing ở cơ chế nào?
4. Nếu edge cosine similarity tăng từ layer 1 đến layer 8 và node variance giảm mạnh, giả thuyết nào cần kiểm tra?
5. Dirichlet energy thấp cho biết điều gì? Vì sao không đủ để kết luận mô hình kém?
6. Một nút có 500 nút trong 4-hop neighborhood nhưng hidden dimension chỉ là 64. Vì sao đây có thể là tình huống oversquashing?
7. Graph bottleneck ảnh hưởng truyền thông tin từ nguồn xa đến đích như thế nào?
8. Jacobian sensitivity theo distance có thể dùng để kiểm tra giả thuyết nào?
9. Vì sao thêm residual có thể giúp oversmoothing nhưng chưa chắc giải quyết oversquashing?
10. PairNorm và Jumping Knowledge tác động đến biểu diễn theo cách nào?
11. Graph rewiring có thể giảm oversquashing bằng cơ chế nào? Nêu một rủi ro.
12. Một mô hình sâu có validation F1 giảm, edge cosine tăng, nhưng long-range task vẫn ổn. Dữ kiện này gợi ý gì và cần kiểm tra thêm điều gì?
13. Thiết kế depth ablation để so sánh 2, 4, 6 và 8 lớp mà không làm thay đổi các yếu tố khác.
14. Vì sao phải báo metric theo shortest-path distance bên cạnh metric tổng?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Tối đa L-hop neighborhood, nếu mỗi layer truyền thông điệp đúng một hop.
2. Mỗi lớp trộn đặc trưng của các nút kề nhau; lặp lại làm suy giảm thành phần khác biệt và tăng tính đồng nhất cục bộ.
3. Oversmoothing làm embedding các nút giống nhau; oversquashing nén nhiều thông tin từ xa qua bottleneck vào vector hữu hạn.
4. Oversmoothing là giả thuyết hợp lý; kiểm tra thêm linear probe, label separation, Dirichlet energy và validation metric.
5. Năng lượng thấp cho thấy embedding trên hai đầu cạnh gần nhau; nó có thể phù hợp graph homophilous và không tự chứng minh collapse.
6. Nhiều nguồn thông tin phải được tổng hợp qua một số ít vector 64 chiều; nếu cấu trúc có bottleneck, tín hiệu từ các nguồn có thể bị mất.
7. Nhiều đường truyền bị dồn qua một edge cut nhỏ, giới hạn số kênh và làm suy yếu thông tin từ vùng nguồn.
8. Mức ảnh hưởng của feature nút nguồn lên embedding nút đích theo khoảng cách và depth.
9. Residual giữ đường truyền biểu diễn/gradient cục bộ; nó không nhất thiết thay đổi bottleneck topology hoặc dung lượng thông tin qua cạnh.
10. PairNorm giữ độ phân tán embedding; JK kết hợp các biểu diễn từ nhiều depth để dùng cả đặc trưng nông và sâu.
11. Thêm shortcut hợp lệ làm giảm path length hoặc tăng edge connectivity; rủi ro là thêm cạnh giả, nhiễu hoặc rò rỉ target.
12. Có thể có oversmoothing nhưng long-range task chưa bị ảnh hưởng, hoặc suy giảm do nguyên nhân khác; kiểm tra probe theo layer, class separation, seed và optimization.
13. Dùng cùng split, hidden dimension, optimizer, schedule, dropout, epoch/early stopping, seed; chỉ thay số lớp và báo parameter count.
14. Metric tổng có thể che việc mô hình chỉ dự đoán tốt quan hệ gần; distance slices cho biết khả năng khai thác thông tin xa.

</details>

**Ghi nhớ:** Oversmoothing là sự đồng nhất hóa node embeddings do propagation lặp lại; oversquashing là sự nén thông tin từ vùng xa qua bottleneck của đồ thị. Depth làm receptive field rộng hơn nhưng không bảo đảm thông tin được truyền hữu ích. Hãy chẩn đoán oversmoothing bằng embedding similarity, Dirichlet energy, variance và probe; chẩn đoán oversquashing bằng neighborhood growth, bottleneck, sensitivity theo distance và long-range tasks. Chọn biện pháp theo cơ chế, rồi xác nhận bằng depth ablation và đánh giá cả chất lượng lẫn chi phí.
