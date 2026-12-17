# Phân biệt transductive learning với inductive learning

> **Chương:** Mạng đồ thị  
> **Module:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa transductive learning và inductive learning trong bài toán học trên đồ thị.
2. Xác định node, edge, feature, label và graph nào được phép quan sát ở train, validation, test và inference.
3. Phân biệt transductive node classification, inductive node classification, link prediction và graph-level learning.
4. Giải thích cách message passing tạo embedding và điều kiện để GNN xử lý node/graph chưa xuất hiện trong huấn luyện.
5. Phân tích vai trò của node ID embeddings, node features, neighborhood aggregation và cấu trúc đồ thị.
6. Thiết kế split phù hợp với mục tiêu triển khai, tránh leakage từ cạnh, nhãn, thời gian và các bản sao đồ thị.
7. Cài đặt baseline GCN transductive và GraphSAGE theo hướng inductive bằng PyTorch Geometric.
8. Đánh giá mô hình theo nhóm node degree, cold-start, graph size, thời gian và mức độ thiếu feature.
9. So sánh chất lượng, chi phí, khả năng mở rộng và độ bền khi phân phối đồ thị thay đổi.

## 1. Bài toán học trên đồ thị

Đồ thị được biểu diễn:

\[
G=(V,E,X),
\]

trong đó:

- V: tập node.
- E: tập edge mô tả quan hệ giữa node.
- X: ma trận hoặc tập đặc trưng node.
- A: ma trận kề hoặc một biểu diễn tương đương của cấu trúc kết nối.
- Y: nhãn hoặc target cần dự đoán, nếu bài toán có giám sát.

Một node v có thể đại diện cho người dùng, bài báo, sản phẩm, tài khoản, protein hoặc thiết bị. Một edge (u,v) có thể mô tả quan hệ trích dẫn, giao dịch, tương tác, kết nối sinh học hoặc quan hệ xã hội.

Graph Neural Network (GNN) học biểu diễn bằng cách kết hợp đặc trưng của node với thông tin từ các node lân cận. Sau nhiều tầng message passing, embedding của node có thể chứa thông tin từ vùng lân cận rộng hơn.

Các tác vụ phổ biến:

- **Node classification/regression:** dự đoán nhãn hoặc giá trị cho từng node.
- **Link prediction:** dự đoán một edge có tồn tại hoặc có khả năng xuất hiện hay không.
- **Graph classification/regression:** dự đoán thuộc tính của toàn đồ thị.
- **Node/graph representation learning:** học embedding để dùng cho truy hồi, phân cụm hoặc tác vụ phía sau.

Cùng một kiến trúc GNN có thể được dùng trong các thiết lập transductive hoặc inductive. Điểm khác nhau nằm ở quan hệ giữa dữ liệu đã thấy khi huấn luyện và đối tượng cần dự đoán lúc triển khai.

## 2. Transductive learning là gì?

Trong thiết lập **transductive**, tập đối tượng cần dự đoán đã được xác định trong quá trình huấn luyện. Mô hình có thể quan sát cấu trúc hoặc đặc trưng của các node test, nhưng không được dùng nhãn test để tối ưu nếu protocol quy định nhãn đó bị giữ lại.

Với node classification trên một đồ thị cố định:

\[
G=(V,E,X),
\]

ta chia node thành:
- \(V_{\mathrm{train}}\): có nhãn được dùng để tối ưu.
- \(V_{\mathrm{val}}\): nhãn dùng chọn checkpoint/hyperparameter.
- \(V_{\mathrm{test}}\): nhãn chỉ dùng đánh giá cuối.

Trong protocol transductive phổ biến, toàn bộ node, feature và cạnh của G có thể hiện diện trong graph được truyền vào GNN. Chỉ các nhãn train được dùng tính loss. Mô hình vì vậy biết các node test tồn tại và biết cách chúng kết nối, dù không biết nhãn của chúng.

### 2.1. Ví dụ mạng trích dẫn

Xét mạng bài báo khoa học:
- Node là bài báo.
- Edge là quan hệ trích dẫn.
- Feature là bag-of-words hoặc embedding nội dung.
- Label là chủ đề của bài báo.

Nếu toàn bộ mạng và nội dung bài báo đã có, nhưng chỉ một phần bài báo được gán nhãn, ta có thể huấn luyện trên nhãn của node train và dự đoán nhãn node test. Đây là ví dụ transductive điển hình.

GNN có thể dùng các edge nối node test với node train để truyền thông tin. Việc sử dụng cấu trúc này là hợp lệ nếu mục tiêu đánh giá cho phép quan sát toàn graph tại thời điểm dự đoán.

### 2.2. Những gì transductive có thể tận dụng

Tùy protocol, mô hình có thể dùng:
- Danh sách node của toàn graph.
- Edge giữa các node train, validation và test.
- Node features của cả ba split.
- Neighborhood structure của node test.
- Một số thông tin graph-level đã biết trước.

Mô hình không được dùng nhãn validation/test để tính gradient, chọn trực tiếp đáp án hoặc tạo feature rò rỉ target. Cần phân biệt việc quan sát node/edge với việc quan sát label.

### 2.3. Transductive không có nghĩa là được xem nhãn test

Một lỗi diễn giải phổ biến là cho rằng transductive cho phép dùng mọi thông tin của test. Thực tế, protocol chỉ quy định những cấu trúc/đặc trưng nào được phép quan sát. Nhãn test vẫn phải được giữ lại đến lúc đánh giá nếu mục tiêu là supervised generalization.

Ví dụ, dùng node feature của test node có thể hợp lệ; dùng label test để cập nhật embedding hoặc chọn threshold dựa trên kết quả test là leakage.

## 3. Inductive learning là gì?

Trong thiết lập **inductive**, mô hình cần áp dụng cho node hoặc graph chưa xuất hiện trong dữ liệu huấn luyện. Mô hình học một hàm có thể tính embedding từ feature và neighborhood của đối tượng mới, thay vì chỉ lưu một vector riêng cho từng ID đã biết.

Một cách biểu diễn tổng quát:

\[
z_v=f_\theta(x_v,\mathcal N(v),G),
\]

trong đó:
- \(x_v\): đặc trưng của node v.
- \(\mathcal N(v)\): tập node lân cận.
- G: phần graph được phép quan sát.
- \(\theta\): tham số dùng chung được học từ dữ liệu train.

Khi có node mới v', mô hình dùng cùng hàm f để tạo embedding từ feature và neighborhood mới.

### 3.1. Ví dụ tài khoản mới

Một hệ thống phát hiện gian lận có graph tài khoản và giao dịch:
- Node là tài khoản.
- Edge là giao dịch hoặc quan hệ thiết bị.
- Feature gồm tuổi tài khoản, số lần giao dịch và thông tin thiết bị.
- Label là gian lận/không gian lận.

Khi một tài khoản mới xuất hiện, hệ thống cần đánh giá nó dù node ID chưa có trong training graph. Nếu mô hình có thể tổng hợp feature của tài khoản mới và các hàng xóm đã biết, đây là khả năng inductive.

Trong môi trường thực tế, edge và feature mới phải được giới hạn theo thời điểm quyết định. Không được dùng giao dịch phát sinh sau thời điểm dự đoán để tạo neighborhood cho node đó.

### 3.2. Node mới và graph mới

Inductive có thể nói đến hai dạng khác nhau:

- **Unseen-node generalization:** node test mới, có thể kết nối với một graph đã biết.
- **Unseen-graph generalization:** toàn bộ graph test chưa xuất hiện trong training, ví dụ phân loại các phân tử mới khi train trên các phân tử khác.

Hai tình huống cần protocol khác nhau. Một node mới có thể kết nối vào graph cũ; một graph mới thường có cấu trúc và node set riêng.

### 3.3. Inductive không đồng nghĩa với out-of-distribution

Một node chưa thấy có thể vẫn đến từ cùng phân phối với node train. Đó là generalization sang mẫu mới nhưng không nhất thiết là OOD.

Ngược lại, một node mới có thể có feature, degree, loại quan hệ hoặc cấu trúc khác xa train. Đây là distribution shift/OOD, khó hơn inductive generalization thông thường.

Mô hình inductive có khả năng xử lý đối tượng mới theo cấu trúc kiến trúc, nhưng không đảm bảo dự đoán chính xác khi phân phối thay đổi mạnh.

## 4. Khác biệt cốt lõi: đối tượng đã biết hay chưa?

| Khía cạnh | Transductive | Inductive |
|---|---|---|
| Đối tượng test | Đã nằm trong tập node/graph quan sát khi train theo protocol | Có node hoặc graph chưa xuất hiện trong train |
| Cấu trúc test | Có thể được biết trước | Được cung cấp khi inference theo protocol |
| Feature test | Có thể được dùng nếu benchmark cho phép | Được dùng khi node/graph mới đến |
| Label test | Giữ lại để đánh giá | Giữ lại để đánh giá |
| Cách tổng quát hóa | Suy luận trên các đối tượng đã biết trong graph | Áp dụng hàm học được cho đối tượng mới |
| Phụ thuộc node ID | Có thể tận dụng embedding riêng theo ID | Không thể chỉ dựa vào ID chưa thấy |
| Ví dụ | Phân loại node trong một citation graph cố định | Phân loại node mới hoặc graph phân tử mới |
| Rủi ro chính | Leakage nhãn/cạnh và overfit graph cụ thể | Cold-start, feature shift và neighborhood shift |

Không phải mọi benchmark đều tuân theo cùng một định nghĩa chi tiết. Khi đọc kết quả, cần xác minh test node/edge có được đưa vào adjacency khi train không, feature nào có sẵn, và graph có bị tách theo thời gian hay nguồn hay không.

## 5. Message passing và khả năng inductive

Nhiều GNN có dạng message passing:

\[
h_v^{(0)}=x_v,
\]

\[
m_v^{(k)}=
\operatorname{AGG}^{(k)}
\left(
\left\{
\operatorname{MSG}^{(k)}
(h_v^{(k)},h_u^{(k)},e_{uv})
:u\in\mathcal N(v)
\right\}
\right),
\]

\[
h_v^{(k+1)}=
\operatorname{UPDATE}^{(k)}
(h_v^{(k)},m_v^{(k)}).
\]

Trong đó:
- \(h_v^{(k)}\): embedding của node v ở tầng k.
- MSG: tạo thông điệp từ node hoặc edge.
- AGG: tổng hợp thông điệp từ hàng xóm.
- UPDATE: cập nhật embedding.

Sau K tầng, node có thể nhận thông tin từ K-hop neighborhood.

### 5.1. Hàm dùng chung tạo khả năng áp dụng cho node mới

Nếu message function, aggregation và update function dùng cùng tham số cho mọi node, mô hình có thể áp dụng cho node mới miễn là có đầu vào hợp lệ:
- Feature của node mới.
- Neighborhood/edge được phép quan sát.
- Loại feature và edge tương thích với schema train.
- Kích thước và định dạng tensor đúng.

Đây là một nền tảng quan trọng của inductive GNN.

### 5.2. Aggregation không phụ thuộc thứ tự

Một neighborhood thường là tập không có thứ tự. Các phép aggregation như sum, mean, max hoặc pooling tạo biểu diễn bất biến với hoán vị hàng xóm.

Ví dụ:

\[
h_{\mathcal N(v)}=
\operatorname{MEAN}
\{h_u:u\in\mathcal N(v)\}.
\]

Nếu thay thứ tự node trong danh sách lân cận mà kết quả thay đổi, pipeline có thể đã vô tình phụ thuộc thứ tự lưu trữ.

### 5.3. Số tầng và receptive field trên graph

Một tầng message passing nhận thông tin từ 1-hop; K tầng có thể truyền thông tin từ K-hop. Tăng số tầng không luôn cải thiện:
- Over-smoothing: embedding các node gần nhau trở nên quá giống.
- Over-squashing: nhiều thông tin từ vùng rộng bị nén vào vector nhỏ.
- Chi phí neighborhood tăng.
- Nhiễu từ hàng xóm xa có thể làm giảm chất lượng.

Các vấn đề này ảnh hưởng cả transductive và inductive, nhưng inductive deployment có thể gặp neighborhood khác hẳn train.

## 6. Node ID embeddings và giới hạn inductive

Một số mô hình gán một vector học được cho mỗi node ID:

\[
z_v=E[\operatorname{id}(v)].
\]

Cách này có thể hiệu quả trong transductive setting vì mọi node cần dự đoán đã có ID trong bảng embedding. Nhưng node mới không có hàng tương ứng trong E.

### 6.1. Khi nào node ID embedding hữu ích?

- Graph cố định, node set ổn định.
- Mỗi node có ID có ý nghĩa và được quan sát trong train.
- Feature content yếu hoặc không có.
- Mục tiêu dự đoán trên các node đã biết.

### 6.2. Vì sao ID embedding không tự tổng quát hóa?

Nếu một node mới có ID chưa từng thấy, không có vector đã học để tra. Gán một vector ngẫu nhiên hoặc thêm hàng mới không giúp mô hình biết đặc tính node đó.

Muốn inductive, cần một encoder tạo embedding từ feature, neighborhood hoặc metadata có thể tính cho node mới.

### 6.3. Kết hợp ID embedding với feature encoder

Có thể dùng:

\[
z_v=g_\theta(x_v,\mathcal N(v))+e_v,
\]

trong đó e_v là ID embedding cho node đã biết. Khi node mới không có e_v, hệ thống vẫn có thể dùng phần g nếu được thiết kế với fallback hợp lệ.

Tuy nhiên, phải huấn luyện và đánh giá rõ trường hợp thiếu ID embedding; nếu chỉ train trên node luôn có ID vector, nhánh feature có thể không học đủ để cold-start.

## 7. GCN và GraphSAGE trong hai thiết lập

### 7.1. GCN cổ điển

Một lớp GCN thường được viết:

\[
H^{(k+1)}
=
\sigma\left(
\tilde D^{-1/2}\tilde A\tilde D^{-1/2}
H^{(k)}W^{(k)}
\right),
\]

với:
- \(\tilde A=A+I\): adjacency thêm self-loop.
- \(\tilde D\): degree matrix tương ứng.
- \(W^{(k)}\): tham số học được.
- \(\sigma\): activation.

GCN full-batch cổ điển thường được dùng trên một graph cố định và là baseline transductive phổ biến. Vì propagation sử dụng adjacency của graph, việc thay graph hoặc đưa node mới đòi hỏi xây dựng adjacency/normalization phù hợp.

### 7.2. GCN có thể inductive không?

GCN layer dùng tham số chia sẻ và về mặt hàm có thể chạy trên graph mới nếu:
- Feature schema tương thích.
- Adjacency mới được cung cấp.
- Normalization được tính trên graph inference đúng cách.
- Không phụ thuộc embedding riêng theo node ID.

Do đó, không nên khẳng định mọi GCN đều chỉ transductive. Cách huấn luyện full-graph trên một adjacency cố định là transductive protocol phổ biến; kiến trúc message passing có tham số chia sẻ vẫn có thể được dùng trong inductive protocol.

### 7.3. GraphSAGE

GraphSAGE học cách tổng hợp feature của hàng xóm:

\[
h_{\mathcal N(v)}^{(k)}
=
\operatorname{AGG}^{(k)}
\{h_u^{(k-1)}:u\in\mathcal N(v)\},
\]

\[
h_v^{(k)}
=
\sigma\left(
W^{(k)}
\left[
h_v^{(k-1)}
\Vert
h_{\mathcal N(v)}^{(k)}
\right]
\right).
\]

Các aggregator có thể là mean, pooling hoặc LSTM-style aggregator. Vì hàm tổng hợp dùng tham số chia sẻ, GraphSAGE được thiết kế để tính embedding cho node chưa thấy dựa trên feature và neighborhood.

### 7.4. So sánh thực dụng

| Khía cạnh | GCN full-batch cổ điển | GraphSAGE |
|---|---|---|
| Cách tính | Propagation trên adjacency chuẩn hóa | Lấy mẫu/tổng hợp neighborhood |
| Training phổ biến | Toàn graph | Mini-batch neighborhood sampling hoặc full graph nhỏ |
| Inductive | Có thể, nếu dùng shared function và graph mới hợp lệ | Được thiết kế rõ cho unseen nodes |
| Node ID embedding | Không bắt buộc | Không bắt buộc |
| Graph lớn | Full-batch có thể tốn bộ nhớ | Sampling hỗ trợ mở rộng |
| Nhạy với neighborhood mới | Có | Có |
| Điều cần kiểm tra | Recompute adjacency normalization | Sampling policy và fanout |

Không phải GraphSAGE tự động giải quyết cold-start. Node mới không có feature và không có neighbor sẽ cần default representation, metadata hoặc một cơ chế fallback khác.

## 8. Transductive và inductive theo từng tác vụ

### 8.1. Node classification

**Transductive node classification:**
- Một graph cố định.
- Train/validation/test chia theo node labels.
- Có thể dùng adjacency và features của mọi node nếu protocol cho phép.
- Loss chỉ tính trên train labels.

**Inductive node classification:**
- Train trên node hoặc subgraph train.
- Validation/test gồm node mới hoặc graph snapshot mới.
- Inference tính embedding cho node chưa xuất hiện trong training graph.
- Feature/edge của node mới chỉ được dùng từ thời điểm được phép.

Ví dụ:
- Phân loại chủ đề bài báo trong một citation graph đã biết: transductive.
- Phân loại bài báo mới được thêm sau cutoff: inductive hoặc temporal-inductive.

### 8.2. Link prediction

Link prediction dự đoán quan hệ giữa hai node.

**Transductive link prediction:**
- Tập node thường đã biết.
- Một số edge bị giữ lại làm positive test edges.
- Mô hình dự đoán edge giữa các node đã biết.

Cần loại target edge khỏi message-passing graph. Với graph vô hướng, phải loại cả hai hướng (u,v) và (v,u), nếu không edge test có thể bị lộ qua reverse edge.

**Inductive link prediction:**
- Một hoặc cả hai endpoint là node mới.
- Mô hình cần tạo representation cho node mới và dự đoán edge.
- Có thể dùng edge mới được quan sát trong neighborhood theo thời điểm dự đoán.

### 8.3. Graph classification

Ví dụ phân loại phân tử:
- Mỗi phân tử là một graph.
- Node là nguyên tử, edge là liên kết.
- Label là hoạt tính hoặc thuộc tính phân tử.

Train/test chia theo graph ID. Mô hình cần dự đoán trên graph chưa thấy, đây thường là inductive graph-level learning.

Nếu nhiều graph là bản sao hoặc biến thể gần nhau của cùng một scaffold, random split có thể làm kết quả quá lạc quan. Cần cân nhắc scaffold split hoặc group split theo nguồn.

### 8.4. Heterogeneous graph

Đồ thị dị thể có nhiều node types và edge types. Inductive setting cần xác định:
- Node type mới có xuất hiện không?
- Edge type mới có xuất hiện không?
- Feature schema của type đó có được biết không?
- Relation mới có được hỗ trợ bởi model không?

Nếu model có embedding riêng cho mỗi relation type, relation type chưa thấy có thể không có tham số tương ứng. Nếu schema mới hoàn toàn xuất hiện, đây có thể là OOD/schema evolution thay vì inductive đơn giản.

## 9. Thiết kế split đúng với mục tiêu triển khai

Trước khi chia dữ liệu, hãy viết rõ câu hỏi mà phép đánh giá cần trả lời.

### 9.1. Split theo node

Dùng khi mục tiêu là dự đoán nhãn của node chưa được gán nhãn trong graph đã biết. Cần công bố:
- Node IDs của từng split hoặc manifest tương ứng.
- Feature nào của test nodes được phép nhìn.
- Edge giữa train/test nodes có được dùng không.
- Nhãn nào được giữ kín.

### 9.2. Split theo graph

Dùng cho graph classification/regression hoặc graph mới. Mỗi graph phải thuộc duy nhất một split. Tránh các graph trùng/biến thể gần nhau xuất hiện ở nhiều split nếu mục tiêu là generalization sang cấu trúc mới.

### 9.3. Split theo thời gian

Với graph động:
- Train dùng node/edge/feature có timestamp không vượt cutoff.
- Validation/test đánh giá sự kiện sau cutoff.
- Snapshot tại origin chỉ chứa thông tin đã biết đến thời điểm đó.
- Node/edge tương lai không được đưa ngược vào graph train.

Temporal split đặc biệt quan trọng trong giao dịch, mạng xã hội, logistics và hệ thống recommendation.

### 9.4. Split theo nhóm hoặc nguồn

Có thể hold out:
- Người dùng hoặc tổ chức.
- Khu vực/địa điểm.
- Thiết bị hoặc hệ thống.
- Họ phân tử/scaffold.
- Nguồn thu thập hoặc cộng đồng.
- Cụm node có liên quan mạnh.

Chọn group theo cách phản ánh deployment. Không có một split nào đồng thời trả lời mọi mục tiêu tổng quát hóa.

### 9.5. Ma trận lựa chọn protocol

| Mục tiêu cần đo | Protocol nên cân nhắc |
|---|---|
| Nhãn node chưa biết trong graph cố định | Transductive node split |
| Node mới trong graph đang hoạt động | Inductive node split |
| Node được thêm theo thời gian | Temporal-inductive split |
| Edge mới giữa node đã biết | Transductive link split |
| Edge có endpoint mới | Inductive link split |
| Graph mới độc lập | Graph-level split |
| Graph mới từ nguồn khác | Group/source holdout |
| Hành vi tương lai | Temporal split với snapshot tại origin |

## 10. Leakage trong GNN

Graph structure làm leakage phức tạp hơn dữ liệu dạng bảng. Một target có thể rò rỉ qua feature, edge, neighborhood, preprocessing hoặc cách tạo negative samples.

### 10.1. Label leakage qua neighborhood

Nếu feature của node chứa trực tiếp nhãn hoặc một biến được tạo từ nhãn tương lai, message passing có thể truyền thông tin đó sang node khác.

Ví dụ:
- Feature “số lần bị xác nhận gian lận” được tính sau thời điểm dự đoán.
- Edge chỉ được tạo sau khi biết nhãn.
- Node embedding được precompute bằng toàn bộ label.
- Target aggregate được tính từ node test.

### 10.2. Edge leakage trong link prediction

Nếu edge cần dự đoán vẫn nằm trong message-passing graph, mô hình có thể trực tiếp thấy quan hệ mục tiêu.

Với edge split:
1. Tạo positive train/validation/test edges.
2. Chỉ giữ train edges trong adjacency dùng message passing (theo protocol).
3. Loại validation/test positives khỏi graph input.
4. Với graph vô hướng, loại cả reverse edges.
5. Sinh negative edges không trùng positive edges hoặc edge đã tồn tại theo định nghĩa task.

Một số benchmark cho phép dùng toàn bộ node features nhưng giữ lại test edges. Cần mô tả chính xác adjacency ở mỗi giai đoạn.

### 10.3. Leakage từ graph preprocessing

Các bước có thể làm lộ test:
- Tính degree/centrality từ graph có chứa edge tương lai.
- Tính normalization statistics trên toàn graph khi protocol yêu cầu chỉ train.
- Dùng label propagation qua test labels.
- Chọn vocabulary hoặc feature selection dựa trên test performance.
- Tạo cluster/community bằng edge không có sẵn tại forecast origin.

Không phải mọi thống kê cấu trúc trên toàn graph đều tự động là leakage; điều đó phụ thuộc thông tin nào thực sự có sẵn khi triển khai và mục tiêu benchmark. Phải khai báo thay vì giả định.

### 10.4. Leakage qua node/graph duplicates

Hai node có thể là bản ghi cùng một thực thể dưới ID khác nhau. Hai graph có thể là cùng cấu trúc sau đổi thứ tự node hoặc thay metadata. Nếu chia qua train/test, mô hình có thể nhận diện thực thể đã thấy.

Cần deduplicate theo entity/source hoặc group split khi dữ liệu có duplicate identities.

## 11. Cold-start và node thiếu thông tin

Inductive learning thường gặp node mới có ít hoặc không có lịch sử.

### 11.1. Node mới có feature nhưng chưa có neighbor

Mô hình có thể tạo embedding từ self-feature:

\[
h_v^{(0)}=x_v.
\]

Nếu aggregator trả vector zero cho neighborhood rỗng, update function vẫn có thể dùng self-feature. Tuy nhiên, phải kiểm tra model có được huấn luyện với empty-neighborhood cases hay không.

### 11.2. Node có neighbor nhưng thiếu feature

Có thể:
- Dùng learned missing-feature token/vector.
- Dùng metadata hoặc content encoder khác.
- Tổng hợp embedding từ hàng xóm.
- Thêm feature availability mask.
- Dùng default representation được huấn luyện có chủ đích.

Không nên thay feature thiếu bằng zero nếu zero là một giá trị hợp lệ mà không có missingness indicator.

### 11.3. Node không có feature và không có neighbor

Đây là cold-start cực hạn. GNN không thể suy ra thông tin cá thể từ cấu trúc/feature nếu không có dữ liệu nào liên quan.

Các hướng giải quyết:
- Thu thập metadata tối thiểu.
- Dùng content hoặc side information.
- Khởi tạo prior theo nhóm.
- Chờ thêm tương tác rồi cập nhật.
- Dùng fallback/population baseline.
- Đưa ra uncertainty hoặc abstain nếu hệ thống cho phép.

### 11.4. Degree shift

Node mới thường có degree thấp hơn node cũ. Mô hình train trên node degree cao có thể không hoạt động tốt ở low-degree nodes.

Đánh giá theo degree buckets:
- Isolated/degree 0.
- Degree 1.
- Degree thấp.
- Degree trung bình.
- Degree cao.

Báo số node trong mỗi bucket và metric tương ứng. Tránh tạo bucket quá nhỏ rồi kết luận mạnh từ vài mẫu.

## 12. Đánh giá transductive và inductive công bằng

### 12.1. Cùng target và cùng metric

Khi so hai protocol, cần giữ:
- Định nghĩa task và label.
- Metric và evaluator.
- Quy tắc negative sampling nếu link prediction.
- Cùng evaluation cutoff nếu temporal graph.
- Cùng chính sách xử lý class imbalance.

Tuy nhiên, train/test objects khác nhau theo bản chất protocol; không thể yêu cầu cùng node IDs trong mọi trường hợp.

### 12.2. Báo support và phân phối graph

Các thống kê cần có:
- Số graph, node và edge.
- Số node có feature/label.
- Degree distribution.
- Component sizes.
- Graph size và density.
- Số node/edge mới ở test.
- Tỷ lệ cold-start và missing features.
- Class distribution.
- Thời gian hoặc nguồn thu thập.

### 12.3. Metric theo tác vụ

Node classification:
- Accuracy.
- Macro-F1 và micro-F1.
- ROC-AUC/PR-AUC khi phù hợp.
- Calibration và confusion matrix.

Link prediction:
- ROC-AUC.
- Average Precision.
- MRR hoặc Hits@K nếu protocol ranking.
- Metrics theo node degree và cold-start endpoint.

Graph classification:
- Accuracy, macro-F1.
- MAE/RMSE cho regression.
- Metrics theo graph size/scaffold/source.

Không so sánh trực tiếp metric giữa benchmark có negative sampling, candidate set hoặc split protocol khác nhau mà không giải thích.

### 12.4. Transductive score cao hơn không chứng minh model tốt hơn

Transductive và inductive đo các câu hỏi khác nhau. Một mô hình đạt 90% trên graph cố định và 82% trên node mới không nhất thiết kém hơn mô hình khác đạt 85% trên cả hai protocol nếu test populations khác nhau.

Nên báo kết quả theo protocol và mục tiêu deployment, không gộp thành một thứ hạng chung.

## 13. Cài đặt PyTorch Geometric: chuẩn bị dữ liệu

Các ví dụ dưới đây dùng PyTorch và PyTorch Geometric (PyG). Cài phiên bản PyG tương thích với môi trường PyTorch/CUDA trước khi chạy.

Một object Data phổ biến gồm:
- x: node feature matrix, shape [num_nodes, num_features].
- edge_index: danh sách edge, shape [2, num_edges].
- y: labels.
- train_mask, val_mask, test_mask: mask node split cho node classification.

~~~python
import torch
from torch_geometric.data import Data

num_nodes = 100
num_features = 16
num_classes = 3

x = torch.randn(num_nodes, num_features)

# Ví dụ edge_index có hai hướng cho graph vô hướng.
edge_index = torch.tensor([
    [0, 1, 1, 2, 2, 3, 4, 5],
    [1, 0, 2, 1, 3, 2, 5, 4],
], dtype=torch.long)

y = torch.randint(0, num_classes, (num_nodes,))

train_mask = torch.zeros(num_nodes, dtype=torch.bool)
val_mask = torch.zeros(num_nodes, dtype=torch.bool)
test_mask = torch.zeros(num_nodes, dtype=torch.bool)

train_mask[:60] = True
val_mask[60:80] = True
test_mask[80:] = True

data = Data(
    x=x,
    edge_index=edge_index,
    y=y,
    train_mask=train_mask,
    val_mask=val_mask,
    test_mask=test_mask,
)
~~~

Đây chỉ là dữ liệu minh họa nhỏ. Trong dữ liệu thực, phải bảo đảm edge indices hợp lệ, graph không chứa edge trùng ngoài chủ đích và masks không overlap.

## 14. PyTorch Geometric: baseline transductive GCN

Trong ví dụ này, toàn bộ node features và edge structure nằm trong data. Loss chỉ tính trên train_mask; validation và test labels không tham gia gradient.

~~~python
import torch
import torch.nn.functional as F
from torch_geometric.nn import GCNConv

class TransductiveGCN(torch.nn.Module):
    def __init__(self, in_channels, hidden_channels, num_classes):
        super().__init__()
        self.conv1 = GCNConv(in_channels, hidden_channels)
        self.conv2 = GCNConv(hidden_channels, num_classes)

    def forward(self, x, edge_index):
        x = self.conv1(x, edge_index)
        x = F.relu(x)
        x = F.dropout(x, p=0.5, training=self.training)
        x = self.conv2(x, edge_index)
        return x


model = TransductiveGCN(
    in_channels=num_features,
    hidden_channels=32,
    num_classes=num_classes,
)

optimizer = torch.optim.Adam(model.parameters(), lr=0.01, weight_decay=5e-4)

for epoch in range(100):
    model.train()
    optimizer.zero_grad()

    logits = model(data.x, data.edge_index)
    loss = F.cross_entropy(
        logits[data.train_mask],
        data.y[data.train_mask],
    )

    loss.backward()
    optimizer.step()

    model.eval()
    with torch.no_grad():
        logits = model(data.x, data.edge_index)
        val_prediction = logits[data.val_mask].argmax(dim=-1)
        val_accuracy = (
            val_prediction == data.y[data.val_mask]
        ).float().mean()

    if epoch % 20 == 0:
        print(epoch, float(loss), float(val_accuracy))
~~~

Điểm cần chú ý:
- data.y[data.train_mask] là phần nhãn duy nhất dùng tính loss.
- Validation labels chỉ dùng đo validation metric.
- Test labels không được dùng chọn epoch/hyperparameter.
- Việc forward trên toàn graph bao gồm node validation/test phù hợp với transductive protocol đang giả định.
- Nếu benchmark yêu cầu graph input chỉ chứa train nodes hoặc train edges, phải xây adjacency tương ứng; không dùng đoạn code này nguyên trạng.

## 15. PyTorch Geometric: GraphSAGE theo hướng inductive

GraphSAGE học hàm tổng hợp feature của hàng xóm. Mô hình có thể áp dụng lên graph mới nếu schema feature và edge tương thích.

~~~python
import torch
import torch.nn.functional as F
from torch_geometric.nn import SAGEConv

class InductiveGraphSAGE(torch.nn.Module):
    def __init__(self, in_channels, hidden_channels, num_classes):
        super().__init__()
        self.conv1 = SAGEConv(in_channels, hidden_channels)
        self.conv2 = SAGEConv(hidden_channels, num_classes)

    def forward(self, x, edge_index):
        x = self.conv1(x, edge_index)
        x = F.relu(x)
        x = F.dropout(x, p=0.5, training=self.training)
        x = self.conv2(x, edge_index)
        return x
~~~

Để giữ đúng inductive protocol, chỉ đưa graph train vào quá trình tối ưu. Ví dụ khái quát:

~~~python
model = InductiveGraphSAGE(
    in_channels=num_features,
    hidden_channels=32,
    num_classes=num_classes,
)

optimizer = torch.optim.Adam(model.parameters(), lr=0.01)

# train_graph chứa node/edge/feature được phép dùng ở train.
for epoch in range(100):
    model.train()
    optimizer.zero_grad()

    logits = model(
        train_graph.x,
        train_graph.edge_index,
    )
    loss = F.cross_entropy(
        logits[train_graph.train_mask],
        train_graph.y[train_graph.train_mask],
    )

    loss.backward()
    optimizer.step()

# Inference trên graph hoặc subgraph mới có schema tương thích.
model.eval()
with torch.no_grad():
    new_logits = model(
        new_graph.x,
        new_graph.edge_index,
    )
    new_predictions = new_logits.argmax(dim=-1)
~~~

new_graph ở đây là graph test mới theo protocol. Nếu node mới kết nối với node cũ, cần xây graph inference gồm đúng neighborhood được phép biết; nếu node test thuộc graph hoàn toàn mới, truyền graph đó riêng. Không đưa nhãn test vào forward hoặc preprocessing.

### 15.1. Vì sao code này mang tính inductive?

Mô hình không có bảng embedding gắn riêng từng node ID. Các trọng số SAGEConv được dùng lại cho mọi node. Khi có graph mới, model tính embedding từ x và edge_index của graph đó.

Tuy nhiên, code chỉ minh họa khả năng áp dụng hàm đã học. Một thí nghiệm inductive hợp lệ còn cần bảo đảm:
- train_graph và new_graph tách đúng theo protocol.
- Không có duplicate node/entity leakage.
- Feature preprocessing fit trên train.
- Label mapping giống nhau và unknown categories có policy.
- Không sử dụng cạnh/feature chỉ xuất hiện sau thời điểm dự đoán.

## 16. Inductive node mới gắn vào graph hiện có

Một trường hợp phổ biến là node mới xuất hiện nhưng kết nối với các node đã biết. Ví dụ tài khoản mới có giao dịch với tài khoản cũ.

Pipeline inference có thể:
1. Tạo feature cho node mới.
2. Xác định các edge đã quan sát tại thời điểm quyết định.
3. Lấy neighborhood cần thiết theo số tầng message passing.
4. Chạy shared GNN trên computation graph đó.
5. Dùng embedding mới cho classifier/link scorer.

Nếu dùng K tầng message passing, embedding node mới có thể phụ thuộc vào K-hop neighborhood. Khi sampling, phải giữ đủ các lớp neighbor cần thiết và dùng cùng quy tắc fanout đã kiểm chứng.

### 16.1. Neighbor sampling

Graph lớn không thể luôn tính toàn graph. Có thể lấy một số lượng hàng xóm cố định mỗi tầng:

- Tầng 1: lấy tối đa s1 hàng xóm.
- Tầng 2: với mỗi node tầng 1, lấy tối đa s2 hàng xóm.
- Tiếp tục theo số tầng.

Sampling giảm compute nhưng tạo variance và có thể bỏ lỡ neighbor quan trọng. Cần đánh giá chất lượng theo fanout, degree và latency.

### 16.2. Temporal neighborhood

Trong graph động, neighborhood phải được cắt theo prediction time. Nếu node mới được chấm điểm tại thời điểm t, chỉ dùng edge có timestamp không vượt t.

Không dùng edge tương lai để tạo embedding, ngay cả khi edge đó nằm trong cùng graph snapshot được dựng sau này.

## 17. Graph-level inductive learning

Với graph classification, mỗi sample là một graph riêng. Mô hình cần học hàm ánh xạ:

\[
f_\theta:G_i\rightarrow \hat y_i.
\]

Một kiến trúc thường gồm:
1. Message passing để cập nhật node embeddings.
2. Readout/pooling để tổng hợp node embeddings thành graph embedding.
3. Prediction head cho graph label/value.

Ví dụ readout:

\[
z_G=\operatorname{POOL}\{h_v^{(K)}:v\in V_G\}.
\]

Pooling có thể là sum, mean, max hoặc attention pooling. Nếu số node có ý nghĩa đối với target, sum pooling giữ thông tin về quy mô tốt hơn mean pooling; nếu muốn giảm phụ thuộc graph size, mean pooling có thể phù hợp.

### 17.1. Ví dụ phân tử

- Node: nguyên tử và atom features.
- Edge: liên kết hóa học và bond features.
- Graph label: thuộc tính phân tử.

Train trên các phân tử có label, test trên phân tử mới. Đây là inductive graph-level learning nếu graph test chưa xuất hiện trong train.

### 17.2. Group/scaffold split

Random split có thể đặt các phân tử có scaffold rất giống nhau vào cả train và test. Mô hình có thể khai thác motif đã thấy.

Nếu mục tiêu là generalization sang hóa học mới, scaffold split hoặc group split phù hợp hơn. Cần báo cả random split và scaffold split nếu muốn phân biệt interpolation với khả năng tổng quát hóa sang cấu trúc khác.

## 18. Feature engineering và preprocessing cho inductive setting

Inductive GNN phụ thuộc vào khả năng xử lý feature của đối tượng mới. Các bước preprocessing cần được fit và version hóa.

### 18.1. Numerical features

- Fit scaler trên train nodes/graphs.
- Lưu mean/std hoặc min/max.
- Áp dụng nguyên trạng cho validation/test.
- Xử lý out-of-range values và missing values.
- Không cập nhật scaler từ test nếu protocol không cho phép.

### 18.2. Categorical features

- Fit vocabulary/category mapping trên train.
- Có UNK/unknown category cho giá trị mới.
- Không gán ID mới theo cách làm thay đổi mapping của checkpoint.
- Cân nhắc hashing hoặc content embeddings nếu cardinality lớn.

Nếu categorical encoder chỉ có embedding cho ID đã thấy, category mới cũng là cold-start. Cần một fallback được huấn luyện.

### 18.3. Feature availability

Node mới có thể thiếu một số trường. Tạo missingness indicators khi việc thiếu dữ liệu có ý nghĩa. Phân tích performance theo tỷ lệ feature missing để biết model có phụ thuộc vào metadata khó thu thập trong production hay không.

### 18.4. Structural features

Degree, PageRank, centrality hoặc community ID có thể hữu ích. Nhưng phải tính chúng từ graph snapshot hợp lệ tại inference time.

Một số structural features có thể thay đổi khi graph mở rộng. Cần kiểm tra distribution shift và cách tính trên graph mới, không tái sử dụng giá trị được tính từ graph tương lai.

## 19. Mở rộng quy mô và chi phí

### 19.1. Transductive full-batch

Full-batch GCN có thể đơn giản trên graph vừa/nhỏ:
- Tính toàn graph mỗi epoch.
- Dùng adjacency sparse.
- Loss chỉ trên train nodes.

Với graph rất lớn, memory và compute của full graph có thể trở thành nút thắt.

### 19.2. Inductive mini-batch

Neighbor sampling hoặc subgraph sampling giúp tạo computation graph nhỏ cho mỗi batch. Lợi ích:
- Không cần giữ mọi node trong một forward.
- Hỗ trợ node mới.
- Có thể xử lý graph lớn theo batch.

Chi phí:
- Sampling overhead.
- Neighborhood explosion nếu fanout lớn và nhiều tầng.
- Variance do sampling.
- Duplicate node computations giữa các batch.

### 19.3. Chi phí inference cho node mới

Đối với node mới, chi phí phụ thuộc:
- Số tầng message passing.
- Degree và fanout.
- Kích thước feature.
- Kích thước neighborhood.
- Có cache embedding của node cũ hay không.
- Graph snapshot có cần cập nhật không.

Caching giúp giảm chi phí nhưng cần invalidation khi feature/edge của node lân cận thay đổi.

### 19.4. Bảng so sánh triển khai

| Khía cạnh | Transductive | Inductive |
|---|---|---|
| Graph input | Thường graph cố định hoặc snapshot đã biết | Graph/subgraph mới khi inference |
| Embedding cache | Có thể cache theo node ID | Cache theo version node/neighborhood |
| Node mới | Cần cập nhật graph/model hoặc fallback | Tính embedding bằng shared encoder |
| Feature schema | Có thể dựa vào tập node đã biết | Cần hỗ trợ unknown/missing values |
| Sampling | Full-batch hoặc sampled | Thường sampled khi graph lớn |
| Cập nhật graph | Có thể cần retrain/recompute | Có thể inference trên node/graph mới |
| Rủi ro | Overfit graph cụ thể, leakage | Cold-start, shift và sampling variance |

## 20. Thiết kế thí nghiệm so sánh transductive và inductive

Một thí nghiệm tốt không chỉ chạy cùng model trên hai split rồi so một metric. Cần xác định chính xác mục tiêu và dữ liệu quan sát của từng protocol.

### 20.1. Câu hỏi nghiên cứu

Ví dụ:
- Model có dự đoán tốt node chưa có label trong graph đã biết không?
- Model có dự đoán tốt node mới khi thêm vào graph không?
- Model có tổng quát hóa sang graph hoàn toàn mới không?
- Performance giảm bao nhiêu khi degree thấp hoặc feature thiếu?
- Node ID embeddings có tạo lợi thế chỉ ở transductive setting không?

### 20.2. Thiết kế ablation

Có thể so sánh:
1. Feature-only MLP, không dùng graph.
2. GCN/GraphSAGE với node features.
3. GNN có thêm structural features.
4. GNN có node ID embeddings (chỉ baseline transductive).
5. GNN không ID embeddings.
6. Neighbor sampling với nhiều fanout.
7. Model có/không feature missingness indicators.

Ablation giúp xác định lợi ích đến từ graph structure, node features hay việc ghi nhớ node IDs.

### 20.3. Kiểm soát protocol

- Dùng cùng task definition và label space.
- Công bố node/edge/graph split.
- Chỉ dùng dữ liệu sẵn có tại prediction time.
- Fit preprocessing trên train.
- Khóa negative sampling và candidate sets.
- Dùng validation để chọn checkpoint.
- Không chọn model bằng test score.
- Báo nhiều seed và confidence intervals khi cần.
- Lưu code, graph snapshots và manifest.

### 20.4. Slice metrics

Báo theo:
- Degree bucket.
- Node age hoặc thời gian xuất hiện.
- Feature completeness.
- Neighborhood size.
- Component size.
- Graph size/density.
- Source/domain.
- Known vs unseen relation types nếu phù hợp.

Các slice này giúp tìm trường hợp model inductive có vẻ tốt tổng thể nhưng thất bại với cold-start hoặc node hiếm.

## 21. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Transductive score cao bất thường | Test edges/labels rò rỉ vào train | Kiểm tra adjacency, masks và preprocessing |
| Inductive inference lỗi với node mới | Phụ thuộc node ID hoặc category ID chưa biết | Tìm embedding lookup theo ID, kiểm tra UNK path |
| Node mới degree 0 dự đoán kém | Không có neighborhood signal | Đánh giá feature-only baseline và cold-start fallback |
| GraphSAGE test thấp hơn nhiều | Feature/neighborhood shift | So sánh feature/degree distributions |
| GCN chạy được graph mới nhưng metric kém | Normalization hoặc graph domain khác | Recompute adjacency normalization, kiểm tra schema |
| Link prediction gần hoàn hảo | Target edge còn trong message-passing graph | Loại cả edge và reverse edge |
| Test node ảnh hưởng train loss | Mask sai hoặc loss dùng toàn label | Assert train_mask và label indexing |
| Random graph split score cao | Graph duplicate/scaffold leakage | Group/scaffold split |
| Temporal test score quá cao | Edge/feature tương lai lọt vào snapshot | Kiểm tra timestamp và feature generation |
| Neighbor sampling không ổn định | Fanout thấp hoặc seed variance | Sweep fanout và nhiều seed |
| Feature scaling lệch | Scaler fit trên toàn graph | Fit scaler trên train, lưu artifact |
| Node type mới không chạy | Model không có encoder/relation mapping | Xác định schema support và fallback |

## 22. Bài tập tự kiểm tra

### Bài 1 — Phân loại protocol

Một citation graph có 10.000 bài báo. Toàn bộ node features và edges được biết trước; chỉ 2.000 node có label train, 2.000 node validation và 6.000 node test.

1. Đây là transductive hay inductive node classification?
2. Thông tin nào được phép dùng trong forward nếu benchmark cho phép full graph?
3. Vì sao vẫn không được dùng test labels để tính loss?

### Bài 2 — Node mới

Một tài khoản chưa xuất hiện trong training graph có feature hồ sơ và ba giao dịch với tài khoản đã biết trước thời điểm scoring.

1. Đây là tình huống nào?
2. GNN cần những dữ liệu nào để tạo embedding?
3. Nếu node mới không có feature nhưng có neighbor thì có thể làm gì?

### Bài 3 — Node ID embedding

Một mô hình học một vector embedding riêng cho mỗi node ID. Nó đạt điểm cao trên graph cố định nhưng không chạy được cho node mới.

1. Vì sao?
2. Đây là hạn chế transductive hay lỗi triển khai?
3. Nêu một thay đổi kiến trúc để hỗ trợ inductive.

### Bài 4 — Link prediction leakage

Một edge test (u,v) bị giữ lại trong danh sách test nhưng vẫn xuất hiện trong edge_index dùng message passing.

1. Vì sao kết quả có thể sai lệch?
2. Với graph vô hướng cần loại những edge nào?
3. Negative samples cần tránh những trường hợp nào?

### Bài 5 — Graph classification

Một bộ dữ liệu có nhiều phân tử. Nhóm dùng random graph split và đạt accuracy cao. Các phân tử có scaffold gần giống nhau xuất hiện ở cả train/test.

1. Vì sao có thể overestimate generalization?
2. Đề xuất split phù hợp nếu mục tiêu là phân tử scaffold mới.
3. Cần báo thêm thông tin nào để diễn giải?

### Bài 6 — Transductive hay inductive trong GCN?

Một GCN layer dùng trọng số chia sẻ và nhận x, edge_index làm input. Nhóm cho rằng GCN luôn transductive.

1. Nhận định này có chính xác không?
2. Vì sao full-batch GCN cổ điển thường được dùng transductive?
3. Điều kiện nào cho phép dùng một message-passing GNN trên graph mới?

### Bài 7 — Temporal graph

Một mô hình chấm điểm tài khoản tại ngày 1/6. Graph snapshot được tạo từ dữ liệu đến ngày 30/6.

1. Có nguy cơ gì?
2. Cần tạo snapshot thế nào?
3. Nếu feature là số giao dịch 30 ngày gần nhất, cửa sổ phải kết thúc khi nào?

### Bài 8 — Đánh giá cold-start

Một GNN có macro-F1 tốt nhưng F1 thấp ở node degree 0–1 và node thiếu feature.

1. Vì sao metric tổng thể che vấn đề này?
2. Nêu hai baseline/fallback cần thử.
3. Cần báo support và slice metrics nào?

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** Đây là transductive node classification vì toàn bộ node/edge/features đã được quan sát và chỉ labels được chia split. Nếu protocol cho phép, forward có thể dùng full graph structure và features. Test labels chỉ dùng đánh giá; nếu dùng loss thì mô hình đã học trực tiếp từ đáp án test.

**Bài 2.** Đây là inductive node prediction vì tài khoản chưa có trong training graph. Cần feature của node, các edge đã quan sát trước thời điểm scoring và feature/neighborhood của hàng xóm. Nếu thiếu self-feature nhưng có neighbor, có thể dùng neighbor aggregation cùng missingness indicator hoặc default self representation đã được huấn luyện.

**Bài 3.** Bảng embedding chỉ có vector cho ID đã biết nên không có hàng cho node mới. Đây là hạn chế của cách biểu diễn nếu mục tiêu deployment cần unseen nodes. Thêm feature encoder/message-passing aggregator dùng tham số chia sẻ, và huấn luyện/evaluate trên node holdout để nhánh đó thực sự học được cold-start.

**Bài 4.** Mô hình đã nhìn thấy edge cần dự đoán trong message passing, nên có thể ghi nhớ hoặc truyền trực tiếp quan hệ mục tiêu. Với graph vô hướng, loại cả (u,v) và (v,u). Negative samples không được trùng positive edges, edge đã tồn tại hoặc cạnh không hợp lệ theo candidate/time policy.

**Bài 5.** Các graph gần giống nhau cho phép mô hình tận dụng scaffold/motif đã gặp, khiến test không đại diện graph mới. Dùng scaffold split hoặc group split theo scaffold. Báo số scaffold, graph/node/edge counts, phân phối label và metric theo scaffold/source.

**Bài 6.** Không chính xác khi khái quát mọi GCN. Full-batch GCN cổ điển thường chạy trên adjacency của graph cố định nên hay dùng transductive. Một message-passing GNN có thể chạy trên graph mới nếu dùng shared parameters, feature schema tương thích, adjacency hợp lệ và không phụ thuộc node-ID embedding riêng.

**Bài 7.** Snapshot đến 30/6 chứa edge/feature tương lai so với thời điểm scoring 1/6, gây temporal leakage. Tạo graph snapshot chỉ từ dữ liệu có timestamp không vượt 1/6 theo quy tắc cutoff. Cửa sổ 30 ngày phải kết thúc tại thời điểm scoring và chỉ dùng giao dịch đã quan sát trước đó.

**Bài 8.** Macro-F1 tổng hợp các node có thể che nhóm cold-start nhỏ nhưng quan trọng. Thử feature-only MLP, degree/neighbor baseline, default prior hoặc abstention/fallback. Báo số node, label support, feature missing rate, degree buckets, graph component và F1/recall theo từng slice.

## 23. Checklist trước khi công bố kết quả GNN

- [ ] Đã định nghĩa rõ đối tượng mới là node, edge hay graph.
- [ ] Đã ghi transductive/inductive protocol và thông tin nào được thấy ở từng giai đoạn.
- [ ] Đã phân biệt node classification, link prediction và graph-level learning.
- [ ] Đã xác định node/edge/feature/label availability tại prediction time.
- [ ] Split theo node, graph, source hoặc thời gian phù hợp deployment.
- [ ] Test labels không tham gia loss, preprocessing hoặc model selection.
- [ ] Link prediction đã loại target edges và reverse edges khỏi message-passing graph.
- [ ] Negative sampling không tạo false negatives hoặc trùng positives.
- [ ] Không có duplicate entities/graphs xuyên split ngoài chủ đích.
- [ ] Node ID embeddings được nhận diện là transductive signal nếu không có fallback.
- [ ] Feature preprocessing và category mappings chỉ fit trên train.
- [ ] Unknown/missing features có policy rõ.
- [ ] Temporal features/neighborhood chỉ dùng dữ liệu đã có tại origin.
- [ ] Đã đánh giá cold-start, degree buckets và feature completeness.
- [ ] Graph-level task có group/scaffold split khi cần.
- [ ] Đã báo graph/node/edge counts, degree distribution và support.
- [ ] Metric phù hợp task và protocol.
- [ ] Đã đo chi phí sampling, memory, latency và cập nhật graph.
- [ ] Checkpoint, graph snapshot, split manifest và preprocessing config được version hóa.
- [ ] Kết luận không đánh đồng transductive score với khả năng tổng quát hóa sang graph mới.

## Kết luận

Transductive learning đánh giá khả năng dự đoán trên các node/graph đã nằm trong tập đối tượng được quan sát, thường với nhãn một phần được giữ lại. Inductive learning đánh giá khả năng áp dụng hàm đã học cho node hoặc graph chưa xuất hiện trong training. Điểm phân biệt nằm ở đối tượng và thông tin nào được biết tại thời điểm train/inference, không chỉ ở tên kiến trúc GNN.

Message passing với tham số chia sẻ giúp GNN tính embedding cho node mới từ feature và neighborhood; node ID embeddings riêng lẻ lại phù hợp hơn với graph cố định và không tự hỗ trợ cold-start. GCN full-batch thường được dùng trong benchmark transductive, trong khi GraphSAGE được thiết kế rõ cho neighborhood aggregation inductive, nhưng cả hai cần được đánh giá theo protocol cụ thể. Muốn có kết quả đáng tin cậy, phải split đúng theo node/edge/graph/time, ngăn leakage, kiểm tra feature và neighborhood shift, rồi báo metric theo degree, cold-start và nguồn dữ liệu. Chọn transductive hay inductive dựa trên câu hỏi triển khai thực tế sẽ giúp kết quả GNN phản ánh đúng khả năng tổng quát hóa cần thiết.
