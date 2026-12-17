# Message passing, aggregation, update và readout

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Mạng đồ thị  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; bài học tập trung vào cơ chế message passing và cách biến thông tin từ láng giềng thành biểu diễn có thể dùng cho dự đoán.

Một đồ thị biểu diễn các thực thể và quan hệ giữa chúng. Nút có thể là người dùng, sản phẩm, phân tử hoặc máy móc; cạnh biểu diễn quan hệ bạn bè, tương tác, liên kết hóa học hoặc kết nối mạng. Khác với dữ liệu dạng lưới như ảnh, mỗi nút có thể có số láng giềng khác nhau và thứ tự liệt kê các láng giềng không mang ý nghĩa. Mạng nơ-ron đồ thị (Graph Neural Network, GNN) xử lý cấu trúc này bằng cách trao đổi thông tin dọc theo cạnh.

**Message passing** là khung tính toán cốt lõi của nhiều GNN. Ở mỗi lớp, nút nhận thông điệp từ các láng giềng, tổng hợp chúng bằng một phép aggregation bất biến với thứ tự, rồi cập nhật biểu diễn của chính nút. Sau một hoặc nhiều lớp, mô hình có thể dự đoán nhãn nút, nhãn cạnh hoặc nhãn toàn đồ thị. Readout là bước tổng hợp các biểu diễn nút thành biểu diễn đồ thị khi tác vụ yêu cầu dự đoán ở cấp graph.

Sau bài này, người học có thể:

1. Mô tả đồ thị bằng node features, edge index, edge features và adjacency.
2. Giải thích message, aggregation, update và readout.
3. Hiểu vì sao aggregation cần bất biến với hoán vị láng giềng.
4. So sánh sum, mean, max và attention aggregation.
5. Diễn giải các biến thể GCN, GraphSAGE và GAT dưới góc nhìn message passing.
6. Xây dựng GNN cơ bản bằng PyTorch Geometric.
7. Phân biệt node-level, edge-level và graph-level prediction.
8. Tránh các lỗi về cạnh có hướng, self-loop, batching, leakage và oversmoothing.

## 1. Đồ thị và dữ liệu đầu vào

### 1.1. Định nghĩa đồ thị

Một đồ thị có thể viết:

\[
G=(V,E),
\]

trong đó \(V\) là tập nút và \(E\) là tập cạnh. Nếu đồ thị có \(N\) nút, ta có thể đánh chỉ số nút từ \(0\) đến \(N-1\).

Mỗi nút \(v\) có thể có vector đặc trưng:

\[
x_v\in\mathbb R^{F}.
\]

Gộp các đặc trưng nút thành ma trận:

\[
X\in\mathbb R^{N\times F}.
\]

Mỗi cạnh có thể có thuộc tính:

\[
e_{uv}\in\mathbb R^{D},
\]

chẳng hạn loại quan hệ, khoảng cách, trọng số hoặc thời gian tương tác.

### 1.2. Edge list và adjacency matrix

Một cách lưu đồ thị là danh sách cạnh. Với quy ước cạnh \(u\rightarrow v\), cột tương ứng trong edge index chứa nút nguồn \(u\) và nút đích \(v\):

\[
\mathrm{edge\_index}=
\begin{bmatrix}
u_1&u_2&\cdots&u_M\\
v_1&v_2&\cdots&v_M
\end{bmatrix}.
\]

Ở đây \(M\) là số cạnh có hướng được lưu. Trong PyTorch Geometric, edge index thường có shape [2, M], dòng đầu là source và dòng thứ hai là target theo flow mặc định source-to-target.

Adjacency matrix \(A\in\mathbb R^{N\times N}\) biểu diễn liên kết giữa các nút. Với quy ước \(A_{vu}=1\) khi có cạnh \(u\rightarrow v\), hàng \(v\) chứa các nút gửi thông tin đến \(v\). Luôn ghi rõ convention vì một số tài liệu dùng quy ước chuyển vị.

### 1.3. Đồ thị có hướng và vô hướng

- Đồ thị vô hướng biểu diễn quan hệ hai chiều. Khi dùng edge list, mỗi cạnh thường được lưu theo cả hai hướng.
- Đồ thị có hướng biểu diễn quan hệ một chiều, ví dụ tài khoản A theo dõi B nhưng B không theo dõi A.
- Đồ thị có trọng số gắn cường độ hoặc độ tin cậy lên cạnh.
- Đồ thị đa quan hệ có nhiều loại cạnh, ví dụ người dùng mua sản phẩm, đánh giá sản phẩm hoặc thêm sản phẩm vào danh sách.

Không tự chuyển đồ thị có hướng thành vô hướng nếu chiều quan hệ có ý nghĩa. Với đồ thị vô hướng trong edge list, cần bảo đảm cả hai chiều được tạo đúng.

### 1.4. Node features và edge features

Node features có thể gồm:

- Thuộc tính của thực thể.
- Vector embedding được học từ văn bản hoặc hình ảnh gắn với nút.
- Thống kê lịch sử chỉ được tính từ dữ liệu khả dụng trong split tương ứng.

Edge features có thể gồm:

- Loại quan hệ.
- Trọng số tương tác.
- Khoảng cách hoặc thời gian giữa hai nút.
- Thuộc tính liên kết trong mạng phân tử.

Nếu edge features có ý nghĩa, message function có thể sử dụng chúng. Nếu bỏ qua edge features, mô hình có thể không phân biệt được các loại quan hệ khác nhau giữa cùng hai nút.

## 2. Từ láng giềng đến biểu diễn nút

### 2.1. Neighborhood

Neighborhood của nút \(v\), ký hiệu \(\mathcal N(v)\), là tập các nút kết nối với \(v\) theo quy ước cạnh. Với cạnh có hướng, cần phân biệt:

- In-neighbors: nút có cạnh đi vào \(v\).
- Out-neighbors: nút mà \(v\) có cạnh đi tới.

Một GNN source-to-target có thể tổng hợp từ in-neighbors. Nếu bài toán cần thông tin theo chiều ngược, có thể thêm reverse edges hoặc thiết kế hai luồng thông điệp riêng.

### 2.2. Vì sao cần truyền thông tin?

Đặc trưng ban đầu của một nút có thể chưa đủ để phân loại. Ví dụ, một sản phẩm mới có ít thông tin nội tại nhưng được mua bởi nhiều người dùng thuộc các nhóm khác nhau. Thông tin từ các nút liên kết có thể bổ sung ngữ cảnh cho biểu diễn sản phẩm.

Sau một lớp message passing, nút có thể kết hợp đặc trưng của láng giềng trực tiếp. Sau hai lớp, nó có thể nhận thông tin từ các nút cách hai cạnh. Vì vậy số lớp thường liên hệ với phạm vi neighborhood mà mô hình có thể tổng hợp.

### 2.3. Biểu diễn theo từng lớp

Gọi \(h_v^{(0)}=x_v\) là biểu diễn ban đầu. Sau lớp thứ \(l\), nút có biểu diễn:

\[
h_v^{(l)}\in\mathbb R^{d_l}.
\]

Thông thường, \(d_l\) là hidden dimension do người thiết kế chọn. Mục tiêu là học biểu diễn ngày càng hữu ích cho tác vụ, không phải đơn thuần sao chép đặc trưng của láng giềng.

## 3. Khung message passing tổng quát

### 3.1. Bốn bước cốt lõi

Một lớp message passing thường được mô tả bằng bốn bước:

1. **Message:** mỗi nút nguồn tạo thông điệp gửi đến nút đích.
2. **Aggregation:** nút đích gộp các thông điệp nhận được.
3. **Update:** nút đích kết hợp thông tin tổng hợp với trạng thái hiện tại để tạo biểu diễn mới.
4. **Readout:** sau một hoặc nhiều lớp, tổng hợp biểu diễn nút nếu cần dự đoán ở cấp toàn đồ thị.

Readout thường là bước sau các lớp message passing; với node classification, có thể không cần graph-level readout.

### 3.2. Message function

Thông điệp từ nút \(u\) đến nút \(v\) ở lớp \(l\) có thể viết:

\[
m_{u\rightarrow v}^{(l)}
=M_l\left(
h_u^{(l)},h_v^{(l)},e_{uv}
\right).
\]

Message function \(M_l\) có thể là:

- Identity hoặc linear projection của nút nguồn.
- MLP trên vector ghép nút nguồn, nút đích và edge features.
- Hàm có trọng số theo loại cạnh.
- Hàm attention tạo trọng số phụ thuộc cặp nút.

Không phải mô hình nào cũng dùng cả \(h_v\) và \(e_{uv}\) trong message. Đây là khung tổng quát để mô tả nhiều biến thể.

### 3.3. Aggregation

Nút \(v\) tổng hợp thông điệp từ các láng giềng:

\[
m_v^{(l)}
=\operatorname{AGG}_{u\in\mathcal N(v)}
m_{u\rightarrow v}^{(l)}.
\]

Phép AGG thường phải bất biến với thứ tự các láng giềng. Nếu hoán vị thứ tự liệt kê neighbors, kết quả aggregation phải giữ nguyên.

Các lựa chọn phổ biến:

- Sum.
- Mean.
- Max.
- Attention-weighted sum.
- Các phép tổng hợp theo nhóm cạnh hoặc loại quan hệ.

### 3.4. Update function

Sau aggregation, nút cập nhật trạng thái:

\[
h_v^{(l+1)}
=U_l\left(h_v^{(l)},m_v^{(l)}\right).
\]

Update có thể là:

- MLP trên vector ghép giữa trạng thái cũ và thông điệp.
- Cộng residual rồi qua activation.
- GRU update.
- Gated update.
- Linear layer kết hợp self representation và neighborhood representation.

Việc giữ \(h_v^{(l)}\) trong update giúp nút không mất toàn bộ thông tin riêng khi nhận thông tin từ hàng xóm.

### 3.5. Công thức tổng quát

\[
m_{u\rightarrow v}^{(l)}
=M_l(h_u^{(l)},h_v^{(l)},e_{uv}),
\]

\[
m_v^{(l)}
=\operatorname{AGG}_{u\in\mathcal N(v)}
m_{u\rightarrow v}^{(l)},
\]

\[
h_v^{(l+1)}
=U_l(h_v^{(l)},m_v^{(l)}).
\]

Sau \(L\) lớp, biểu diễn nút \(h_v^{(L)}\) chứa thông tin đã truyền qua tối đa \(L\) bước cạnh, tùy kiến trúc và cách kết nối.

## 4. Vì sao aggregation phải bất biến với hoán vị?

### 4.1. Thứ tự neighbor không có ý nghĩa mặc định

Giả sử nút \(v\) có ba láng giềng \(a,b,c\). Danh sách có thể được lưu thành [a,b,c] hoặc [c,a,b]. Nếu thứ tự này chỉ là thứ tự lưu trữ, mô hình phải cho cùng kết quả với cả hai cách.

Một phép aggregation phù hợp cần thỏa:

\[
\operatorname{AGG}(z_1,z_2,\ldots,z_k)
=\operatorname{AGG}(z_{\pi(1)},z_{\pi(2)},\ldots,z_{\pi(k)})
\]

với mọi hoán vị \(\pi\).

### 4.2. Sum aggregation

\[
m_v=\sum_{u\in\mathcal N(v)}m_{u\rightarrow v}.
\]

Sum bất biến với hoán vị và giữ thông tin về số lượng neighbor. Ví dụ, tổng của ba vector giống nhau có thể khác tổng của hai vector đó. Tuy nhiên, độ lớn tổng có thể tăng theo degree, làm phân phối activation khác nhau giữa nút degree thấp và cao.

### 4.3. Mean aggregation

\[
m_v=\frac{1}{|\mathcal N(v)|}
\sum_{u\in\mathcal N(v)}m_{u\rightarrow v}.
\]

Mean bất biến với hoán vị và chuẩn hóa theo số neighbor. Nó giảm ảnh hưởng trực tiếp của degree nhưng có thể làm mất thông tin số lượng. Một nút có hai neighbor giống nhau và một nút có hai mươi neighbor giống nhau có thể có mean giống nhau.

Nếu degree bằng 0, cần định nghĩa kết quả aggregation, thường là vector zero hoặc một default representation, và để update xử lý trường hợp nút cô lập.

### 4.4. Max aggregation

\[
(m_v)_j=\max_{u\in\mathcal N(v)}
(m_{u\rightarrow v})_j.
\]

Max giữ tín hiệu mạnh nhất theo từng chiều. Nó có thể hữu ích khi chỉ một neighbor mang tín hiệu nổi bật, nhưng mất thông tin số lượng và các giá trị nhỏ hơn. Các chiều của vector kết quả cũng có thể đến từ các neighbor khác nhau.

### 4.5. Attention aggregation

Attention gán trọng số khác nhau cho các neighbor:

\[
\alpha_{uv}=
\frac{\exp(a_{uv})}
{\sum_{w\in\mathcal N(v)}\exp(a_{wv})},
\]

\[
m_v=\sum_{u\in\mathcal N(v)}
\alpha_{uv}W h_u.
\]

Trọng số được chuẩn hóa trong neighborhood của \(v\), vì vậy tổng các \(\alpha_{uv}\) bằng 1 trong một head. Attention vẫn bất biến với thứ tự neighbor nếu scoring và normalization chỉ phụ thuộc nội dung cặp nút, không phụ thuộc vị trí trong danh sách.

### 4.6. So sánh aggregation

| Phép aggregation | Giữ thông tin | Điểm mạnh | Hạn chế |
|---|---|---|---|
| Sum | Có thể giữ tín hiệu về số lượng | Đơn giản, biểu đạt tốt trong nhiều thiết lập | Độ lớn phụ thuộc degree |
| Mean | Trung bình theo neighborhood | Ổn định hơn khi degree khác nhau | Mất thông tin số lượng |
| Max | Giá trị nổi bật theo từng chiều | Chọn tín hiệu mạnh | Bỏ qua đa số neighbor |
| Attention | Trọng số học được | Tập trung vào neighbor hữu ích | Tốn tính toán, trọng số không phải lời giải thích đầy đủ |

Không có phép aggregation tốt nhất cho mọi graph. Cần xem degree distribution, ý nghĩa quan hệ và mục tiêu dự đoán.

## 5. Ví dụ tính tay message passing

### 5.1. Đồ thị nhỏ

Giả sử nút \(v\) có biểu diễn hiện tại \(h_v=1\) và nhận thông điệp từ hai neighbor:

\[
h_a=2,\qquad h_b=4.
\]

Giả sử message function chỉ lấy biểu diễn neighbor:

\[
m_{a\rightarrow v}=h_a=2,\qquad
m_{b\rightarrow v}=h_b=4.
\]

### 5.2. Mean aggregation

\[
m_v=\frac{2+4}{2}=3.
\]

### 5.3. Update minh họa

Giả sử update là:

\[
h_v'=\operatorname{ReLU}(0.5h_v+1.0m_v).
\]

Thay số:

\[
h_v'=\operatorname{ReLU}(0.5\times1+1.0\times3)=3.5.
\]

Nút mới kết hợp thông tin riêng (0,5) với thông tin neighborhood (3). Đây là ví dụ số đơn giản, không phải một kiến trúc GNN chuẩn duy nhất.

### 5.4. Nếu dùng sum aggregation

Với cùng hai thông điệp:

\[
m_v^{sum}=2+4=6.
\]

Update sẽ cho:

\[
h_v'=\operatorname{ReLU}(0.5+6)=6.5.
\]

Khác biệt cho thấy sum và mean có thể tạo scale đầu vào khác nhau. Nếu degree biến thiên mạnh, cần cân nhắc normalization, residual path hoặc lựa chọn aggregation phù hợp.

## 6. Nhiều lớp message passing và receptive field

### 6.1. Một lớp nhìn neighbor một bước

Sau lớp thứ nhất, \(h_v^{(1)}\) phụ thuộc vào đặc trưng ban đầu của \(v\) và các neighbor trực tiếp. Đây là 1-hop neighborhood.

### 6.2. Hai lớp nhìn xa hơn

Sau lớp thứ hai, \(h_v^{(2)}\) có thể phụ thuộc vào neighbor của các neighbor, tức 2-hop neighborhood. Tổng quát, sau \(L\) lớp, nút có thể nhận thông tin từ các nút cách nó tối đa \(L\) cạnh.

### 6.3. Tăng số lớp không phải lúc nào cũng tốt

GNN sâu hơn có thể mở rộng receptive field, nhưng có các vấn đề:

- **Oversmoothing:** biểu diễn các nút dần trở nên giống nhau sau nhiều lần truyền và trộn thông tin.
- **Oversquashing:** lượng thông tin từ neighborhood lớn bị nén vào vector có chiều cố định, khiến tín hiệu xa khó truyền đầy đủ.
- **Noisy neighbors:** neighbor không liên quan có thể làm nhiễu biểu diễn.
- Chi phí tính toán và bộ nhớ tăng.

Các biện pháp có thể thử gồm residual/skip connections, normalization, jumping knowledge, sampling, attention, graph rewiring hoặc giảm số lớp. Mỗi biện pháp có trade-off và cần được kiểm tra trên validation.

## 7. Update: cách kết hợp self và neighbor information

### 7.1. Concatenation và MLP

Một update phổ biến:

\[
h_v^{(l+1)}
=\sigma\left(
W_l[h_v^{(l)}\Vert m_v^{(l)}]+b_l
\right).
\]

Concatenation giữ riêng hai nguồn thông tin trước khi MLP học cách kết hợp. Ký hiệu \(\Vert\) là nối vector.

### 7.2. Residual update

\[
h_v^{(l+1)}
=h_v^{(l)}+
F_l(h_v^{(l)},m_v^{(l)}).
\]

Residual path giúp giữ đường truyền thông tin từ lớp trước và có thể hỗ trợ huấn luyện mạng sâu.

### 7.3. Gated update

Có thể học cổng \(g_v\):

\[
g_v=\sigma(W_g[h_v\Vert m_v]),
\]

\[
h_v' = g_v\odot \tilde h_v
+(1-g_v)\odot h_v.
\]

Mô hình quyết định mức độ cập nhật từ thông tin neighborhood và mức độ giữ biểu diễn cũ.

### 7.4. GRU update

Một số MPNN dùng GRU để cập nhật hidden state từ aggregated message. GRU có cổng update/reset giúp điều khiển việc giữ hoặc thay đổi thông tin. Cách này hữu ích khi chạy nhiều bước message passing lặp trên cùng cấu trúc.

### 7.5. Self-loop và self information

Có hai cách phổ biến để nút giữ thông tin của chính nó:

- Thêm self-loop vào graph để nút gửi message cho chính mình.
- Tách self transformation và neighborhood aggregation rồi kết hợp trong update.

Nếu dùng cả hai mà không chủ đích, self information có thể bị tính hai lần. Cần kiểm tra kiến trúc và self-loop policy của layer.

## 8. Readout: từ node embeddings đến graph embedding

### 8.1. Khi nào cần readout?

Với node classification, mô hình dùng embedding \(h_v^{(L)}\) để dự đoán nhãn cho từng nút. Không cần gộp toàn graph nếu mỗi nút là một mẫu dự đoán.

Với graph classification hoặc graph regression, cần một vector biểu diễn toàn đồ thị:

\[
g_G=\operatorname{READOUT}
\{h_v^{(L)}:v\in V\}.
\]

Readout cần bất biến với thứ tự nút nếu thứ tự node ID không mang ý nghĩa.

### 8.2. Sum readout

\[
g_G=\sum_{v\in V}h_v.
\]

Sum có thể giữ tín hiệu về số lượng nút hoặc mẫu lặp. Nhưng scale graph embedding thường tăng theo số nút.

### 8.3. Mean readout

\[
g_G=\frac1{|V|}\sum_{v\in V}h_v.
\]

Mean chuẩn hóa theo số nút, hữu ích khi graph có kích thước khác nhau. Nó có thể làm mất thông tin kích thước; có thể nối thêm số nút hoặc dùng sum song song nếu quy mô graph có ý nghĩa.

### 8.4. Max readout

\[
(g_G)_j=\max_{v\in V}(h_v)_j.
\]

Max tập trung vào tín hiệu nổi bật nhất trong graph, nhưng không giữ số nút hay số lần xuất hiện.

### 8.5. Attention readout

Attention readout học trọng số nút:

\[
\beta_v=\operatorname{softmax}_{u\in V}(q^\top W h_u),
\]

\[
g_G=\sum_{v\in V}\beta_v h_v.
\]

Nút có embedding phù hợp hơn với query vector sẽ nhận trọng số lớn hơn. Đây là cơ chế tổng hợp học được, nhưng không nên diễn giải trọng số như giải thích nhân quả đầy đủ.

### 8.6. So sánh readout

| Readout | Đặc điểm | Phù hợp khi |
|---|---|---|
| Sum | Giữ tín hiệu số lượng | Kích thước/đếm cấu trúc có ý nghĩa |
| Mean | Chuẩn hóa theo số nút | Muốn biểu diễn trung bình của graph |
| Max | Giữ tín hiệu mạnh nhất | Một motif/nút nổi bật có thể quyết định |
| Attention | Học mức quan trọng của nút | Các nút đóng góp không đồng đều |

Có thể nối nhiều kiểu readout, ví dụ sum và mean, để giữ cả thông tin tổng lượng và trung bình.

## 9. GCN: message passing với chuẩn hóa degree

### 9.1. Công thức GCN

Graph Convolutional Network (GCN) của Kipf và Welling dùng adjacency có self-loops:

\[
\tilde A=A+I,
\]

\[
\tilde D_{ii}=\sum_j\tilde A_{ij}.
\]

Một lớp GCN:

\[
H^{(l+1)}
=\sigma\left(
\tilde D^{-1/2}\tilde A\tilde D^{-1/2}
H^{(l)}W^{(l)}
\right).
\]

Chuẩn hóa đối xứng giúp điều chỉnh ảnh hưởng của degree ở nút nguồn và nút đích. Tùy convention adjacency, hướng nhân ma trận có thể được viết khác; điều quan trọng là xác định rõ neighbor nào gửi message đến nút nào.

### 9.2. Diễn giải message passing

GCN có thể hiểu là:

1. Thêm self-loop để nút nhận cả thông tin của chính nó.
2. Chiếu node features bằng ma trận trọng số.
3. Tổng hợp neighbor features theo trọng số adjacency đã chuẩn hóa.
4. Áp dụng activation.

Trọng số normalization phụ thuộc degree, không được học riêng cho từng cặp nút như attention.

### 9.3. Khi nào dùng GCN?

GCN là baseline mạnh và đơn giản cho graph tương đối đồng nhất, đặc biệt khi graph topology đã biết và node features hữu ích. Nó thường phù hợp với semi-supervised node classification trên một graph cố định.

Hạn chế có thể gặp khi:

- Degree rất không đồng đều.
- Quan hệ có nhiều loại hoặc edge attributes phức tạp.
- Cần inductive generalization trên node/graph mới.
- Nút có neighborhood lớn hoặc nhiễu.

## 10. GraphSAGE: học từ neighborhood

### 10.1. Ý tưởng

GraphSAGE học hàm tổng hợp neighbor để tạo embedding cho nút, thay vì yêu cầu lưu embedding riêng cho từng nút của một graph cố định. Điều này hỗ trợ inductive learning trên nút mới nếu có features và neighborhood.

### 10.2. Mean aggregator

Một dạng GraphSAGE:

\[
m_v^{(l)}=
\operatorname{MEAN}_{u\in\mathcal N(v)}
h_u^{(l)},
\]

\[
h_v^{(l+1)}
=\sigma\left(
W^{(l)}
[h_v^{(l)}\Vert m_v^{(l)}]
\right).
\]

Các biến thể có thể dùng pooling aggregator hoặc LSTM aggregator. Với LSTM aggregator, thứ tự neighbor cần được xử lý theo một quy tắc; điều này khác yêu cầu permutation-invariant tự nhiên của sum/mean/max.

### 10.3. Neighbor sampling

Nếu node degree rất lớn, tổng hợp toàn bộ neighbor có thể tốn kém. GraphSAGE thường lấy mẫu số lượng neighbor giới hạn ở mỗi layer. Ví dụ, lấy tối đa 15 neighbor ở lớp gần và 10 neighbor ở lớp kế tiếp.

Sampling giảm chi phí nhưng thêm phương sai và có thể bỏ sót neighbor quan trọng. Cần đánh giá số lượng sample, sampling policy và khả năng tái lập.

### 10.4. Khi nào dùng GraphSAGE?

- Graph lớn, không thể đưa toàn bộ neighborhood vào một batch.
- Cần tạo embedding cho node mới.
- Có node features và neighborhood có thể truy cập.
- Muốn minibatch training với neighbor sampling.

## 11. GAT: attention trên neighborhood

### 11.1. Ý tưởng

Graph Attention Network (GAT) học trọng số cho các neighbor của mỗi nút. Sau khi chiếu feature:

\[
z_v=Wh_v,
\]

attention score có thể viết:

\[
e_{vu}=a^\top[z_v\Vert z_u].
\]

Chuẩn hóa trong neighborhood:

\[
\alpha_{vu}=
\frac{\exp(\operatorname{LeakyReLU}(e_{vu}))}
{\sum_{k\in\mathcal N(v)}
\exp(\operatorname{LeakyReLU}(e_{vk}))}.
\]

Thông điệp tổng hợp:

\[
h_v'=\sigma\left(
\sum_{u\in\mathcal N(v)}\alpha_{vu}Wh_u
\right).
\]

Trong thực tế có thể có self-loop và multi-head attention.

### 11.2. Multi-head attention

Nhiều attention heads học các cách chú ý khác nhau. Đầu ra có thể concat hoặc average:

\[
h_v'=\Vert_{k=1}^{K}h_{v,k}'
\]

hoặc trung bình các head. Concat làm chiều đầu ra tăng theo số head; average giữ chiều theo thiết kế.

### 11.3. Ưu điểm và giới hạn

GAT linh hoạt khi các neighbor đóng góp không đồng đều. Nhưng attention score không tự động cho biết quan hệ nào quan trọng về mặt nhân quả; nó chỉ là trọng số trong phép tổng hợp đã học. Với degree lớn, tính attention trên mọi cạnh cũng có thể tốn tài nguyên.

## 12. So sánh GCN, GraphSAGE và GAT

| Tiêu chí | GCN | GraphSAGE | GAT |
|---|---|---|---|
| Aggregation | Degree-normalized neighbor sum | Mean/pooling/LSTM hoặc biến thể | Attention-weighted sum |
| Self information | Thường qua self-loop | Ghép self với neighbor aggregate | Thường qua self-loop |
| Neighbor sampling | Có thể cần trên graph lớn | Là cơ chế quan trọng trong nhiều pipeline | Có thể kết hợp sampling |
| Inductive setting | Phụ thuộc cách áp dụng và features | Thiết kế hướng inductive | Có thể inductive nếu dùng shared parameters |
| Edge attributes | Không có trong công thức cơ bản | Có thể mở rộng | Có thể đưa vào attention/message |
| Chi phí | Tương đối gọn | Phụ thuộc sampling và aggregator | Attention tốn hơn sum/mean |

Không nên chọn mô hình chỉ theo tên kiến trúc. Hãy xem graph size, degree distribution, edge semantics, inductive/transductive setting và ngân sách inference.

## 13. PyTorch Geometric: dữ liệu và message passing layer

### 13.1. Cấu trúc Data

Trong PyTorch Geometric, một graph thường được biểu diễn bằng:

- x: node features, shape [num_nodes, num_node_features].
- edge_index: shape [2, num_edges].
- edge_attr: optional edge features.
- y: target labels.

Ví dụ graph vô hướng có ba nút và các cạnh 0–1, 1–2. Edge list lưu cả hai chiều:

~~~python
import torch
from torch_geometric.data import Data

x = torch.tensor([
    [1.0, 0.0],
    [0.0, 1.0],
    [1.0, 1.0],
])

edge_index = torch.tensor([
    [0, 1, 1, 2],
    [1, 0, 2, 1],
], dtype=torch.long)

data = Data(x=x, edge_index=edge_index)
print(data)
~~~

Đây là graph vô hướng được lưu thành bốn cạnh có hướng. Nếu chỉ lưu [0→1, 1→2], message passing source-to-target sẽ chỉ truyền theo một chiều.

### 13.2. Custom MessagePassing layer

Ví dụ sau dùng mean aggregation. Mỗi target nhận trung bình node features từ source neighbors; update kết hợp phép chiếu self và neighbor:

~~~python
import torch
from torch import nn
import torch.nn.functional as F
from torch_geometric.nn import MessagePassing

class MeanMessageLayer(MessagePassing):
    def __init__(self, in_channels, out_channels):
        super().__init__(aggr="mean", flow="source_to_target")
        self.lin_self = nn.Linear(in_channels, out_channels)
        self.lin_neigh = nn.Linear(in_channels, out_channels)

    def forward(self, x, edge_index):
        # propagate sẽ gửi x_j từ source đến target.
        neighbor_mean = self.propagate(edge_index, x=x)
        out = self.lin_self(x) + self.lin_neigh(neighbor_mean)
        return F.relu(out)

    def message(self, x_j):
        return x_j

layer = MeanMessageLayer(2, 8)
out = layer(data.x, data.edge_index)
print(out.shape)  # [3, 8]
~~~

Layer này không tự thêm self-loops vì self information đã được đưa qua lin_self. Với nút không có incoming neighbors, mean aggregation trả về vector zero theo cơ chế aggregation của framework; self projection vẫn giữ được biểu diễn riêng.

### 13.3. GCN classifier

PyTorch Geometric cung cấp GCNConv:

~~~python
import torch.nn.functional as F
from torch import nn
from torch_geometric.nn import GCNConv

class GCNNodeClassifier(nn.Module):
    def __init__(self, in_channels, hidden_channels, num_classes):
        super().__init__()
        self.conv1 = GCNConv(in_channels, hidden_channels)
        self.conv2 = GCNConv(hidden_channels, num_classes)

    def forward(self, x, edge_index):
        x = self.conv1(x, edge_index)
        x = F.relu(x)
        x = F.dropout(x, p=0.5, training=self.training)
        return self.conv2(x, edge_index)

model = GCNNodeClassifier(
    in_channels=2,
    hidden_channels=16,
    num_classes=3,
)
logits = model(data.x, data.edge_index)
print(logits.shape)  # [num_nodes, num_classes]
~~~

GCNConv thường tự xử lý self-loops và normalization theo cấu hình mặc định. Không nên thêm self-loops thủ công rồi mặc định layer tiếp tục thêm lần nữa; hãy đọc rõ cấu hình layer và chọn một policy nhất quán.

### 13.4. GraphSAGE và GAT

~~~python
from torch_geometric.nn import SAGEConv, GATConv

sage = SAGEConv(
    in_channels=2,
    out_channels=16,
    aggr="mean",
)
sage_out = sage(data.x, data.edge_index)

gat = GATConv(
    in_channels=2,
    out_channels=8,
    heads=2,
    concat=True,
)
gat_out = gat(data.x, data.edge_index)

print(sage_out.shape)  # [num_nodes, 16]
print(gat_out.shape)   # [num_nodes, 16]
~~~

Với GAT có 2 heads và concat, mỗi head tạo 8 chiều nên output có 16 chiều. Nếu concat=False, output thường giữ chiều out_channels theo cấu hình.

## 14. Node-level, edge-level và graph-level tasks

### 14.1. Node classification

Mục tiêu là dự đoán nhãn cho từng nút:

\[
\hat y_v=f_\theta(h_v^{(L)}).
\]

Ví dụ: phân loại tài khoản đáng ngờ, phân loại bài báo theo chủ đề hoặc phân loại protein residue. Loss chỉ tính trên các nút có nhãn thuộc training split.

### 14.2. Edge classification và link prediction

Edge classification dự đoán loại hoặc thuộc tính của một cạnh đã tồn tại. Link prediction dự đoán khả năng có liên kết giữa hai nút:

\[
s(u,v)=g_\theta(h_u,h_v).
\]

Có thể dùng dot product, MLP trên vector ghép hoặc decoder có cấu trúc. Huấn luyện thường cần positive edges và negative sampled pairs.

### 14.3. Graph classification

Mỗi graph có một nhãn, ví dụ phân loại phân tử có hoạt tính hay không. Sau message passing, readout gộp node embeddings thành graph embedding:

\[
g_G=\operatorname{READOUT}(H^{(L)}),
\qquad
\hat y_G=\operatorname{MLP}(g_G).
\]

### 14.4. Graph regression

Thay vì nhãn lớp, mô hình dự đoán giá trị liên tục, ví dụ năng lượng phân tử hoặc một chỉ số của mạng. Loss có thể là MSE, MAE hoặc objective phù hợp với phân phối target.

## 15. Readout và graph batching trong PyTorch Geometric

### 15.1. Batch nhiều graph

PyTorch Geometric gộp nhiều graph thành một graph rời rạc lớn, đồng thời lưu vector batch cho biết mỗi node thuộc graph nào. Không cần padding mọi graph về cùng số nút như cách batch tensor ảnh.

### 15.2. Global pooling

Các hàm thường dùng:

- global_add_pool.
- global_mean_pool.
- global_max_pool.

Ví dụ graph classifier:

~~~python
import torch
from torch import nn
import torch.nn.functional as F
from torch_geometric.nn import (
    GCNConv,
    global_mean_pool,
)

class GraphClassifier(nn.Module):
    def __init__(self, in_channels, hidden_channels, num_classes):
        super().__init__()
        self.conv1 = GCNConv(in_channels, hidden_channels)
        self.conv2 = GCNConv(hidden_channels, hidden_channels)
        self.head = nn.Sequential(
            nn.Linear(hidden_channels, hidden_channels),
            nn.ReLU(),
            nn.Linear(hidden_channels, num_classes),
        )

    def forward(self, x, edge_index, batch):
        x = F.relu(self.conv1(x, edge_index))
        x = F.relu(self.conv2(x, edge_index))
        graph_embedding = global_mean_pool(x, batch)
        return self.head(graph_embedding)
~~~

Vector batch có shape [num_nodes_total] và mỗi giá trị là graph index. Nếu chỉ có một graph, có thể tạo batch toàn số 0. Với graph rỗng hoặc không có node, cần policy riêng vì global pooling không thể tự tạo biểu diễn có ý nghĩa cho graph không có nút.

### 15.3. Thêm kích thước graph

Mean pooling loại bỏ scale theo số node. Nếu số nút có ý nghĩa, có thể:

- Dùng sum pooling.
- Nối mean pooling với sum pooling.
- Nối thêm log số node hoặc graph-level metadata.

Chọn readout dựa trên bản chất tác vụ, không chỉ theo metric validation.

## 16. Huấn luyện và đánh giá GNN

### 16.1. Node classification với train mask

Trong transductive node classification, topology và node features của graph có thể được biết cho cả train/test nodes, nhưng chỉ nhãn train được dùng để tối ưu. Validation/test labels không được dùng trong loss hoặc feature engineering.

Ví dụ training step:

~~~python
import torch.nn.functional as F

optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=0.01,
    weight_decay=5e-4,
)

model.train()
for epoch in range(100):
    optimizer.zero_grad(set_to_none=True)
    logits = model(data.x, data.edge_index)
    loss = F.cross_entropy(
        logits[data.train_mask],
        data.y[data.train_mask],
    )
    loss.backward()
    optimizer.step()
~~~

Đoạn mã giả định data.y chứa class indices và train_mask đánh dấu node train. Không dùng data.y toàn bộ để tối ưu.

### 16.2. Validation

~~~python
model.eval()
with torch.no_grad():
    logits = model(data.x, data.edge_index)
    prediction = logits.argmax(dim=-1)
    val_accuracy = (
        prediction[data.val_mask] == data.y[data.val_mask]
    ).float().mean()
~~~

Chọn checkpoint theo validation metric. Test chỉ nên dùng cho báo cáo cuối sau khi đã khóa lựa chọn.

### 16.3. Transductive và inductive

- **Transductive:** graph topology và có thể cả features của các nút test đã có trong graph khi huấn luyện; nhãn test bị giữ lại.
- **Inductive:** mô hình cần tổng quát hóa sang nút hoặc graph chưa thấy trong huấn luyện.

Một split transductive không chứng minh mô hình inductive tốt. Khi mục tiêu là node mới, cần kiểm tra cách node mới được kết nối và liệu neighborhood features có khả dụng lúc inference hay không.

### 16.4. Link prediction và negative sampling

Trong link prediction, positive edges thường lấy từ các liên kết quan sát được. Negative pairs được tạo bằng cách lấy các cặp nút không có cạnh trong graph train. Nhưng một cặp chưa có cạnh có thể là liên kết thật chưa quan sát, nên negative sampling có thể tạo false negatives.

Khi chia train/validation/test:

- Giữ các positive edges của validation/test khỏi message-passing graph nếu protocol yêu cầu dự đoán cạnh chưa thấy.
- Không để cạnh test rò rỉ vào adjacency dùng để encode.
- Dùng negative sampling riêng và ghi rõ quy tắc.
- Với temporal link prediction, chỉ dùng cạnh xuất hiện trước origin.

### 16.5. Graph classification split

Nếu nhiều graph là các mẫu độc lập, chia theo graph ID. Nếu nhiều graph được tạo từ cùng một thực thể hoặc cùng nguồn, cân nhắc group split để tránh near-duplicate leakage.

## 17. Leakage và các lỗi cấu trúc thường gặp

| Lỗi | Hệ quả | Cách kiểm tra |
|---|---|---|
| Quên reverse edge ở graph vô hướng | Message chỉ đi một chiều | Kiểm tra edge list hai hướng |
| Đảo source/target | Neighbor aggregate sai nút | Dùng graph nhỏ để kiểm tra tay |
| Thêm self-loop hai lần | Self information bị tăng trọng số | Kiểm tra layer và preprocessing |
| Node ID được dùng như feature số | Mô hình học thứ tự ID giả tạo | Thay permutation ID và đánh giá |
| Dùng test labels trong preprocessing | Leakage nhãn | Audit pipeline và mask |
| Dùng test edges trong adjacency link prediction | Mô hình thấy cạnh cần dự đoán | Tách message-passing graph |
| Random split node có quan hệ quá gần | Đánh giá lạc quan trong inductive setting | Split theo graph, entity hoặc thời gian |
| Dùng future edges trong temporal graph | Biết trước quan hệ chưa xảy ra | Point-in-time edge filtering |
| Neighbor sampling không tái lập | Kết quả dao động | Cố định seed và sampling policy |
| Degree lớn làm memory tăng | Out-of-memory | Sampling, mini-batch hoặc partition |
| Quá nhiều lớp GNN | Oversmoothing/oversquashing | Theo dõi node embedding similarity |
| Mean readout bỏ mất quy mô graph | Mất tín hiệu số lượng | So sánh sum/mean và thêm size feature |
| Attention được xem là giải thích đầy đủ | Diễn giải quá mức | Kiểm tra bằng perturbation/ablation |

### 17.1. Kiểm tra permutation invariance

Một phép thử đơn giản là hoán vị thứ tự edge columns, chạy lại model ở eval mode và so sánh output. Với message passing chuẩn không phụ thuộc thứ tự, output nên giữ nguyên trong sai số số học.

### 17.2. Kiểm tra node relabeling

Nếu hoán đổi node IDs và cập nhật đồng bộ edge_index, x và labels, dự đoán sau khi ánh xạ ngược phải tương đương. Nếu kết quả thay đổi lớn, có thể pipeline đã vô tình dùng node index như tín hiệu hoặc có lỗi khi remap.

### 17.3. Kiểm tra degree và isolated nodes

Thống kê degree distribution, số node cô lập và component sizes. Một mô hình có thể hoạt động tốt trên node degree cao nhưng thất bại ở node degree thấp. Nên báo metric theo degree buckets khi điều đó quan trọng.

## 18. Bài tập thực hành và lời giải tự đối chiếu

Các bài tập dùng đồ thị và số liệu giả định độc lập. Hãy tự giải trước khi xem lời giải.

### Bài 1 — Message passing

Nút \(v\) có biểu diễn hiện tại \(h_v=2\), hai neighbor có biểu diễn \(h_a=1\) và \(h_b=5\). Message function lấy trực tiếp biểu diễn neighbor. Tính sum và mean aggregation.

### Bài 2 — Update

Với mean aggregate ở Bài 1 và update \(h_v'=\operatorname{ReLU}(h_v+0.5m_v)\), tính biểu diễn mới.

### Bài 3 — Permutation invariance

Một nút nhận ba message [2, 4, 6]. Tính mean aggregation cho hai thứ tự [2,4,6] và [6,2,4]. Vì sao kết quả phải bằng nhau?

### Bài 4 — Số lớp và receptive field

Một nút cần nhận thông tin từ một nút cách nó ba cạnh. Trong message passing thông thường, tối thiểu cần bao nhiêu lớp để đường thông tin đó có thể truyền tới? Nêu một rủi ro nếu cứ tăng depth.

### Bài 5 — Chọn aggregation

Hai nút có neighborhood lần lượt là [3,3] và [3,3,3,3]. Mean aggregation cho kết quả giống nhau. Nếu số neighbor có ý nghĩa cho tác vụ, hãy nêu một cách giữ thông tin đó.

### Bài 6 — Cạnh có hướng

Edge list chỉ có cạnh 0→1. Với flow source-to-target, nút nào nhận message? Nếu quan hệ là vô hướng, cần thay đổi edge list ra sao?

### Bài 7 — Readout

Hai graph có node embeddings giống nhau nhưng graph A có 4 node, graph B có 10 node. Vì sao mean pooling có thể cho cùng graph embedding? Chọn một readout hoặc feature bổ sung nếu graph size quan trọng.

### Bài 8 — Link prediction leakage

Bạn muốn dự đoán cạnh (u,v) nhưng vẫn giữ cạnh đó trong edge_index khi tính node embeddings. Vì sao kết quả không hợp lệ? Cần xử lý cạnh đó như thế nào?

### Bài 9 — Transductive và inductive

Trong thí nghiệm, node test đã có features và edges trong graph lúc training nhưng labels bị ẩn. Đây là thiết lập nào? Nó chứng minh điều gì và không chứng minh điều gì?

### Lời giải tự đối chiếu

**Bài 1.** Sum là \(1+5=6\). Mean là \((1+5)/2=3\).

**Bài 2.** \(h_v'=\operatorname{ReLU}(2+0.5\times3)=3.5\).

**Bài 3.** Cả hai thứ tự đều có mean \(12/3=4\). Neighbor order chỉ là thứ tự lưu trữ, nên phép aggregation phải bất biến với hoán vị.

**Bài 4.** Cần tối thiểu ba lớp để thông tin có thể truyền qua đường ba cạnh. Tăng depth có thể gây oversmoothing, oversquashing và tăng chi phí.

**Bài 5.** Có thể dùng sum aggregation, vì tổng lần lượt là 6 và 12; hoặc nối mean với log degree.

**Bài 6.** Nút 1 nhận message từ nút 0. Với quan hệ vô hướng, thêm cạnh ngược 1→0.

**Bài 7.** Mean chỉ lấy trung bình node embeddings nên nếu phân phối embeddings giống nhau, số node khác nhau vẫn có thể cho cùng mean. Dùng sum pooling hoặc nối thêm số node.

**Bài 8.** Encoder đã nhìn thấy cạnh cần dự đoán nên thông tin target rò rỉ vào representation. Loại cạnh đó khỏi message-passing graph khi tạo embeddings cho bài toán link prediction.

**Bài 9.** Đây là transductive setting. Nó đánh giá dự đoán nhãn cho node trong graph đã biết cấu trúc/features; không chứng minh khả năng tổng quát hóa sang node hoặc graph hoàn toàn mới.

## 19. Checklist xây dựng GNN

- [ ] Đã xác định node, edge, hướng cạnh và loại quan hệ.
- [ ] Node features và edge features có định nghĩa, shape và nguồn rõ ràng.
- [ ] Edge index tuân thủ convention source-to-target.
- [ ] Đồ thị vô hướng có đủ hai chiều cạnh.
- [ ] Đã xác định self-loop được thêm ở preprocessing hay trong layer.
- [ ] Message function dùng đúng node/edge information.
- [ ] Aggregation bất biến với hoán vị neighbor.
- [ ] Đã cân nhắc sum/mean/max/attention theo degree và tác vụ.
- [ ] Update giữ hoặc kết hợp self representation có chủ đích.
- [ ] Số lớp phù hợp receptive field và không gây oversmoothing rõ rệt.
- [ ] Readout phù hợp node-level hay graph-level task.
- [ ] Graph batching giữ đúng graph assignment.
- [ ] Train/validation/test labels và edges được tách đúng protocol.
- [ ] Link prediction không để positive test edges trong message-passing graph.
- [ ] Temporal graph chỉ dùng edges/features khả dụng tại origin.
- [ ] Đã xác định transductive hay inductive evaluation.
- [ ] Neighbor sampling có policy và seed rõ ràng.
- [ ] Metric được báo theo lớp, degree hoặc graph size khi cần.
- [ ] Đã kiểm tra permutation invariance và node relabeling.
- [ ] Checkpoint đi kèm feature schema, edge policy và preprocessing version.

**Ghi nhớ:** Message passing gồm message từ neighbor, aggregation bất biến với thứ tự, update trạng thái nút và readout khi cần biểu diễn toàn graph. Sum giữ tín hiệu số lượng, mean chuẩn hóa theo degree, max giữ tín hiệu nổi bật, còn attention học trọng số neighbor. GCN dùng degree normalization; GraphSAGE dùng hàm neighborhood có thể kết hợp sampling; GAT dùng attention trên cạnh. Số lớp quyết định phạm vi truyền thông tin nhưng tăng depth có thể gây oversmoothing và oversquashing. Hãy xác định rõ hướng cạnh, self-loop, readout và protocol transductive/inductive; kiểm soát leakage từ node labels và test edges để đánh giá **đúng khả năng tổng quát hóa của mô hình trên cấu trúc đồ thị**.
