# So sánh GNN với mô hình chỉ dùng thuộc tính node hoặc graph

> **Chương:** So sánh thực nghiệm  
> **Module:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả dữ liệu đồ thị bằng node, edge, node features, edge features và graph-level attributes.
2. Phân biệt mô hình chỉ dùng thuộc tính node, mô hình chỉ dùng thuộc tính graph, mô hình tập hợp node không dùng cạnh và Graph Neural Network (GNN).
3. Chọn baseline đúng theo node-level, edge-level hoặc graph-level prediction.
4. Giải thích message passing và readout của GNN.
5. Thiết kế phép so sánh để xác định thông tin topology có thực sự cải thiện dự đoán hay không.
6. Phân biệt transductive, inductive, graph-level và temporal data splits.
7. Phát hiện graph leakage, label leakage và các nguồn rò rỉ qua preprocessing.
8. Kiểm soát fairness của feature availability, hyperparameter search, parameter budget và compute budget.
9. Chọn metric phù hợp với class imbalance, ranking, regression và calibration.
10. Dùng ablation, graph rewiring và feature controls để kiểm tra nguồn lợi ích của GNN.
11. Đánh giá quality, robustness, latency, memory và khả năng triển khai.
12. Viết báo cáo thực nghiệm có thể tái lập và diễn giải đúng giới hạn của kết quả.

## 1. Vì sao cần so sánh GNN với mô hình dùng thuộc tính?

Dữ liệu đồ thị biểu diễn các thực thể và quan hệ giữa chúng. Ví dụ:
- Node có thể là người dùng, sản phẩm, tài khoản, bài viết, phân tử hoặc cảm biến.
- Edge có thể là quan hệ mua hàng, kết bạn, tương tác, liên kết hóa học hoặc kết nối mạng.
- Node features mô tả từng thực thể.
- Edge features mô tả quan hệ.
- Graph-level attributes mô tả toàn bộ graph hoặc một snapshot.

GNN khai thác cả thuộc tính và cấu trúc liên kết. Tuy nhiên, không phải bài toán nào cũng cần topology. Một MLP dùng thuộc tính node có thể đã dự đoán tốt nếu nhãn chủ yếu được quyết định bởi các thuộc tính đó. Với graph classification, một mô hình tổng hợp tập hợp node features có thể đạt hiệu quả cao mà không cần biết node nào nối với node nào.

Vì vậy, chỉ báo cáo GNN có accuracy cao không đủ để kết luận message passing tạo ra giá trị. Cần so sánh với baseline không dùng edge structure nhưng có quyền truy cập cùng thông tin thuộc tính hợp lệ.

Câu hỏi thực nghiệm cốt lõi là:

**Khi giữ cùng dữ liệu thuộc tính, cùng protocol và ngân sách tuning hợp lý, việc sử dụng cấu trúc đồ thị có cải thiện chất lượng dự đoán hoặc hiệu quả vận hành hay không?**

### 1.1. Ví dụ

Trong bài toán dự đoán gian lận:
- MLP có thể dùng lịch sử và thuộc tính của một tài khoản.
- Graph attribute model có thể dùng số node, số edge hoặc thống kê tổng hợp của mạng.
- GNN có thể kết hợp thuộc tính tài khoản với các hàng xóm, giao dịch hoặc quan hệ đã quan sát.

Nếu GNN tốt hơn, lợi ích có thể đến từ thông tin lân cận. Nhưng cũng có thể do GNN có nhiều tham số hơn, preprocessing khác, dữ liệu rò rỉ hoặc split không công bằng. Thiết kế thí nghiệm phải tách các khả năng này.

## 2. Biểu diễn dữ liệu đồ thị

Một graph có thể viết:

\[
G=(V,E,X,Z,U),
\]

trong đó:
- \(V\): tập node.
- \(E\): tập edge.
- \(X\): node feature matrix.
- \(Z\): edge feature matrix hoặc thuộc tính cạnh.
- \(U\): graph-level attributes.

Với N node, F node features:

\[
X\in\mathbb R^{N\times F}.
\]

Với M edge, edge features có thể có dạng:

\[
Z\in\mathbb R^{M\times D}.
\]

Graph có thể có hướng hoặc vô hướng, có trọng số hoặc không, có nhiều loại node/edge hoặc chỉ một loại. Cách xây graph là một phần của định nghĩa dữ liệu và phải được ghi trong báo cáo.

### 2.1. Node features

Node features có thể gồm:
- Số liệu liên tục hoặc rời rạc.
- Category embeddings.
- Text/image/audio embeddings được tính trước.
- Thống kê lịch sử tại một thời điểm xác định.
- Metadata hợp lệ theo use case.

Cần biết feature được tạo khi nào. Một feature được tính từ tương lai hoặc từ nhãn mục tiêu có thể làm cả MLP lẫn GNN đạt điểm cao giả tạo.

### 2.2. Edge features

Edge features có thể gồm:
- Loại quan hệ.
- Timestamp.
- Trọng số hoặc tần suất.
- Giá trị giao dịch.
- Khoảng cách hoặc thuộc tính tương tác.

Nếu GNN dùng edge features mà baseline không được dùng thông tin tương đương, kết quả không chỉ đo tác động của message passing. Cần báo rõ feature set của từng mô hình.

### 2.3. Graph-level attributes

Graph-level attributes mô tả toàn graph, chẳng hạn:
- Quy mô graph.
- Thời điểm snapshot.
- Thống kê nguồn dữ liệu.
- Metadata của graph.
- Các chỉ số được phép tính từ graph tại thời điểm dự đoán.

Với graph-level prediction, có thể dùng riêng U hoặc kết hợp U với thống kê tổng hợp node features. Với node-level prediction, U có thể được ghép vào mỗi node trong graph nếu thông tin đó thực sự có sẵn tại thời điểm dự đoán.

### 2.4. Topology

Topology là thông tin về node nào liên kết với node nào, hướng cạnh, loại cạnh và cấu trúc lân cận. Hai graph có cùng tập node features và graph-level attributes vẫn có thể có topology khác nhau.

GNN có thể khai thác topology qua message passing. Mô hình attribute-only không nhận edge list trong forward pass.

## 3. Xác định prediction task trước khi chọn baseline

Baseline phải khớp với đơn vị dự đoán.

| Task | Đơn vị output | Ví dụ | Baseline không dùng message passing |
|---|---|---|---|
| Node classification/regression | Một node | Phân loại tài khoản | MLP trên node features |
| Edge prediction/link prediction | Một cặp node | Dự đoán liên kết | Pairwise MLP trên hai node features |
| Graph classification/regression | Một graph | Phân loại phân tử | MLP trên graph attributes hoặc DeepSets trên node features |
| Graph-level forecasting | Một graph/snapshot | Dự báo trạng thái mạng | MLP trên graph attributes và thống kê |
| Temporal node/edge prediction | Node/cặp node tại thời điểm t | Dự đoán tương tác tiếp theo | MLP trên features chỉ chứa lịch sử đến t |

Không nên dùng một baseline duy nhất cho mọi task. MLP node-level không phải baseline đầy đủ cho graph classification nếu nhãn được định nghĩa ở cấp graph; cần có cách tổng hợp node features phù hợp.

### 3.1. Node-level prediction

Mỗi node v có feature vector \(x_v\). MLP dự đoán:

\[
\hat y_v=f_\theta(x_v).
\]

MLP không dùng edge list và không trao đổi thông tin giữa node. Đây là baseline quan trọng để đo mức thông tin có sẵn trong thuộc tính riêng của node.

### 3.2. Edge-level prediction

Với cặp node (u,v), baseline có thể kết hợp:
- \(x_u\) và \(x_v\).
- \(|x_u-x_v|\).
- \(x_u\odot x_v\).
- Graph-level attributes hợp lệ.
- Pair metadata có sẵn tại thời điểm dự đoán.

Ví dụ:

\[
\hat y_{uv}=f_\theta([x_u,x_v,|x_u-x_v|,x_u\odot x_v]).
\]

Mô hình này không cần message passing, nhưng vẫn có thể học tương thích giữa hai node. Khi so với GNN link predictor, cần giữ cách tạo negative samples và candidate pairs giống nhau.

### 3.3. Graph-level prediction

Một graph có tập node không có thứ tự cố định. Mô hình attribute-only có thể:
- Dùng graph attributes U.
- Tổng hợp node features bằng mean/sum/max.
- Dùng một permutation-invariant set model như DeepSets.

Không nên nối node features theo thứ tự file hoặc ID tùy ý rồi coi đó là baseline hợp lệ; kết quả sẽ phụ thuộc thứ tự biểu diễn thay vì nội dung graph.

## 4. Các nhóm mô hình cần so sánh

Một thực nghiệm tốt nên có nhiều baseline, mỗi baseline trả lời một câu hỏi riêng.

| Mô hình | Dùng node attributes | Dùng graph attributes | Dùng edge topology | Mục đích |
|---|---:|---:|---:|---|
| Graph-attribute MLP | Không bắt buộc | Có | Không | Đo sức mạnh metadata toàn graph |
| Node-feature MLP | Có | Không | Không | Đo sức mạnh thuộc tính riêng node |
| Node + graph attributes MLP | Có | Có | Không | Baseline thuộc tính giàu thông tin |
| DeepSets/pooled attribute model | Có | Có thể | Không | Đo thông tin từ tập node, không dùng liên kết |
| Pairwise edge MLP | Có | Có thể | Không | Baseline cho link/edge prediction |
| Structural-feature MLP | Có thể không | Có thể | Chỉ qua thống kê đã tính | Đo sức mạnh thống kê cấu trúc |
| GNN | Có | Có thể | Có | Khai thác neighborhood/message passing |

### 4.1. Graph-attribute MLP

Chỉ dùng U, ví dụ metadata hoặc thống kê graph đã được xác định trước. Mô hình này trả lời: chỉ riêng thông tin cấp graph có đủ dự đoán không?

### 4.2. Node-feature MLP

Dùng x_v để dự đoán từng node. Mô hình này trả lời: thuộc tính riêng của node giải thích được bao nhiêu biến thiên của nhãn?

### 4.3. Node + graph attributes MLP

Ghép thuộc tính node với graph context:

\[
\hat y_v=f_\theta([x_v,u_G]).
\]

Mô hình không dùng adjacency. Đây thường là baseline mạnh hơn node-only MLP khi nhãn phụ thuộc vào bối cảnh toàn graph.

### 4.4. DeepSets hoặc pooled attribute model

Một mô hình permutation-invariant có thể có dạng:

\[
z_G=\rho\left(\sum_{v\in V}\phi(x_v),u_G\right).
\]

Trong đó \(\phi\) biến đổi từng node độc lập, phép sum tạo representation của tập node và \(\rho\) tạo prediction. Có thể thay sum bằng mean/max hoặc kết hợp nhiều phép pooling.

DeepSets dùng tập node nhưng không biết node nào nối với node nào. Đây là baseline quan trọng cho graph-level task.

### 4.5. Structural-feature MLP

Có thể tính các thống kê như degree, degree histogram, component count hoặc centrality rồi đưa vào MLP. Đây không phải mô hình chỉ dùng node/graph attributes thuần túy nếu các feature được tính từ edge structure.

Nên báo nó thành một baseline riêng: nó đo giá trị của structural summaries mà không dùng message passing end-to-end. Không gộp kết quả này với attribute-only model.

## 5. GNN và message passing

GNN cập nhật biểu diễn node bằng cách kết hợp trạng thái hiện tại với thông tin từ neighbors.

Một dạng tổng quát:

\[
h_v^{(0)}=x_v,
\]

\[
m_v^{(l)}=
\operatorname{AGG}_{u\in\mathcal N(v)}
\psi_l(h_v^{(l)},h_u^{(l)},z_{uv}),
\]

\[
h_v^{(l+1)}=
\phi_l(h_v^{(l)},m_v^{(l)}).
\]

Trong đó:
- \(h_v^{(l)}\): embedding node v ở layer l.
- \(\mathcal N(v)\): tập hàng xóm được dùng.
- \(z_{uv}\): edge feature nếu kiến trúc hỗ trợ.
- AGG: aggregation như sum, mean hoặc max.
- \(\psi,\phi\): hàm học được.

Sau L layers, embedding node chứa thông tin từ vùng lân cận có thể tiếp cận qua tối đa L bước message passing, tùy kiến trúc và graph sampling.

### 5.1. Node-level output

Với node classification:

\[
\hat y_v=g_\theta(h_v^{(L)}).
\]

Mỗi node có prediction riêng. GNN có thể dùng features của neighbors để bổ sung ngữ cảnh.

### 5.2. Graph-level readout

Với graph classification, cần tổng hợp node embeddings thành graph embedding:

\[
h_G=\operatorname{READOUT}
\{h_v^{(L)}:v\in V\}.
\]

Các phép readout phổ biến:
- Sum pooling.
- Mean pooling.
- Max pooling.
- Attention pooling.
- Set-based pooling.

Sau đó:

\[
\hat y_G=g_\theta([h_G,u_G]).
\]

Readout phải bất biến với hoán vị node nếu task không phụ thuộc thứ tự node.

### 5.3. Message passing không tự động dùng mọi thông tin graph

Một GNN có thể chỉ dùng adjacency và node features, bỏ edge features, timestamps hoặc graph attributes. Nếu các thông tin đó quan trọng, phải bổ sung đúng cách hoặc báo rõ giới hạn.

GNN cũng không tự động hiểu semantics của edge. Nếu edge type hoặc direction bị bỏ qua, model có thể trộn các quan hệ khác nhau.

## 6. Khi nào topology có thể hữu ích?

Topology có thể bổ sung thông tin khi nhãn phụ thuộc vào quan hệ hoặc neighborhood.

Ví dụ:
- Hành vi của một tài khoản liên quan đến các tài khoản tương tác.
- Tính chất phân tử phụ thuộc cấu trúc liên kết nguyên tử.
- Một node có trạng thái liên quan đến neighbors.
- Liên kết mạng ảnh hưởng tới khả năng lan truyền.
- Tương tác giữa người dùng và sản phẩm giúp dự đoán sở thích.

### 6.1. Homophily

Homophily là xu hướng node nối với node tương tự nhau theo một thuộc tính hoặc nhãn. Trong graph có homophily, neighbor aggregation có thể truyền tín hiệu hữu ích.

Một chỉ số thường dùng cho phân loại node là tỷ lệ cạnh nối hai node cùng nhãn, nhưng cách tính cần phù hợp với graph có hướng, nhiều lớp và edge weights.

### 6.2. Heterophily

Trong graph heterophilous, neighbors có thể khác nhãn hoặc loại. Một GNN giả định đồng nhất đơn giản có thể làm trộn thông tin gây hại.

Heterophily không có nghĩa topology vô dụng. Quan hệ khác loại có thể vẫn mang tín hiệu nếu model biểu diễn đúng edge type, role hoặc pattern nhiều bước.

### 6.3. Topology nhiễu hoặc không đầy đủ

GNN có thể bị ảnh hưởng khi:
- Edge sai hoặc thiếu.
- Graph snapshot cũ.
- Quan hệ bị thu thập không đồng đều.
- Một số node có degree rất cao.
- Edge có semantics không rõ.
- Graph được tạo từ chính target hoặc hậu quả của target.

Nếu topology kém chất lượng, node-only hoặc graph-attribute baseline có thể ổn định hơn.

## 7. Đặt giả thuyết thực nghiệm

Trước khi chạy thí nghiệm, hãy viết giả thuyết có thể kiểm chứng.

Ví dụ:
- H1: GNN cải thiện macro-F1 so với node-feature MLP vì neighborhood cung cấp tín hiệu bổ sung.
- H2: DeepSets đạt gần GNN trên graph classification, cho thấy phân phối node attributes giải thích phần lớn nhãn.
- H3: Lợi ích của GNN giảm khi edge bị nhiễu hoặc graph snapshot bị stale.
- H4: GNN có latency và memory cao hơn baseline MLP ở cùng batch.
- H5: GNN cải thiện nhóm node ít thuộc tính nhưng có neighborhood giàu thông tin.

Mỗi giả thuyết cần:
- Metric chính.
- Baseline đối chiếu.
- Data split.
- Phép kiểm tra/ablation.
- Tiêu chí chấp nhận.
- Giới hạn suy luận.

Không nên viết giả thuyết sau khi đã xem test results rồi coi đó là xác nhận ban đầu.

## 8. Thiết kế baseline cho node-level tasks

### 8.1. Baseline A — Node-feature MLP

Input: x_v.

Output: prediction của node v.

Không truyền edge_index vào model. Nếu train nhiều node từ cùng graph, cách split và sampling phải được xác định rõ.

### 8.2. Baseline B — Node + graph attributes

Input: [x_v, u_G].

Mô hình vẫn không dùng adjacency. Baseline này kiểm tra xem graph-level context có giải thích thêm nhãn node hay không.

### 8.3. Baseline C — GNN

Input: x_v, edge_index và edge features nếu được dùng.

Output: node embedding sau message passing rồi classifier.

### 8.4. Baseline D — Structural summaries

Có thể thêm degree, local clustering hoặc các thống kê cấu trúc được tính chỉ từ graph hợp lệ. Cần phân biệt rõ baseline này đã dùng thông tin topology qua feature engineering, dù không dùng message passing.

### 8.5. Cách diễn giải

Nếu GNN tốt hơn MLP A nhưng không tốt hơn MLP B, graph-level context có thể giải thích phần lớn lợi ích. Nếu GNN tốt hơn cả A và B, đó là bằng chứng mạnh hơn cho giá trị của neighborhood, nhưng vẫn cần kiểm tra leakage, tuning và ablation.

## 9. Thiết kế baseline cho graph-level tasks

Với graph classification/regression, mỗi graph G_i có một nhãn y_i.

### 9.1. Baseline graph attributes

Dùng U_i, chẳng hạn metadata được phép:

\[
\hat y_i=f_\theta(u_{G_i}).
\]

### 9.2. Baseline DeepSets

Dùng node features độc lập rồi pooling:

\[
z_{G_i}=\rho\left(
\sum_{v\in V_i}\phi(x_v),u_{G_i}
\right).
\]

Mô hình có thể nhận biết số lượng và phân bố node attributes tùy pooling. Nó không biết topology.

### 9.3. GNN + readout

GNN tính h_v từ neighborhood, sau đó readout thành h_G và dự đoán.

### 9.4. Kiểm soát graph size

Sum pooling thường phụ thuộc số node; mean pooling giảm ảnh hưởng trực tiếp của kích thước nhưng có thể làm mất thông tin số lượng. Có thể:
- Dùng mean + sum + max.
- Thêm node count/edge count như graph attributes.
- Báo riêng hiệu năng theo graph size buckets.

Cần đảm bảo graph size features không rò rỉ target hoặc thông tin chỉ có sau thời điểm dự đoán.

## 10. Baseline cho edge prediction và link prediction

Với cặp node (u,v), GNN có thể tạo embeddings z_u, z_v rồi dùng decoder:

\[
s_{uv}=g_\theta(z_u,z_v).
\]

Attribute-only pairwise baseline có thể dùng:

\[
s_{uv}=f_\theta(
[x_u,x_v,|x_u-x_v|,x_u\odot x_v,u_G]
).
\]

### 10.1. Negative sampling

Link prediction thường cần negative pairs. Phải dùng cùng:
- Positive edge split.
- Negative sampling distribution.
- Số lượng negative per positive.
- Quy tắc loại self-loops.
- Quy tắc loại duplicate và reverse edges.

Nếu negative samples của một mô hình dễ hơn mô hình khác, metric không còn so sánh công bằng.

### 10.2. Loại target edges khỏi message graph

Khi dự đoán một edge chưa biết, không được để chính edge target xuất hiện trong adjacency mà GNN dùng để truyền message. Nếu không, mô hình có thể nhìn thấy đáp án qua topology.

Với validation/test edge prediction, cần tạo message-passing graph đúng theo protocol và đảm bảo target edges được loại khỏi graph input tương ứng.

### 10.3. Temporal link prediction

Nếu dự đoán edge trong tương lai, chỉ dùng edges và features có sẵn trước cutoff time. Random split trên toàn bộ edges có thể vô tình cho mô hình thấy tương lai.

## 11. Chọn data split đúng

Graph learning có nhiều kiểu split. Không có một split duy nhất đúng cho mọi câu hỏi.

### 11.1. Transductive node split

Trong transductive setting, graph topology và node features của graph lớn có thể được biết trước, nhưng chỉ một số node labels được dùng để train. Validation/test labels được giữ kín.

Cần mô tả:
- Toàn graph có sẵn hay không.
- Test nodes có thể xuất hiện trong message-passing graph không.
- Node features của test có sẵn ở thời điểm train/inference không.
- Edges nào được phép sử dụng.

### 11.2. Inductive node split

Trong inductive setting, test nodes hoặc graph mới không được dùng trong quá trình train representation. Mô hình phải khái quát sang node/graph chưa thấy.

Có thể split theo:
- Node groups.
- Graph instances.
- Entity IDs.
- Thời gian.
- Domain/source.

Nếu node test vẫn kết nối với training nodes, đó có thể là một setting inductive có shared context; cần định nghĩa chính xác thay vì chỉ gọi tên.

### 11.3. Graph-level split

Khi mỗi sample là một graph độc lập, thường split theo graph ID, không split node ngẫu nhiên trong cùng graph. Nếu nhiều graph được tạo từ cùng một thực thể, cùng người hoặc cùng chuỗi thời gian, cần group split để tránh leakage qua các bản sao tương quan.

### 11.4. Temporal split

Với graph động:
- Train trên thời gian trước.
- Validation trên khoảng thời gian sau.
- Test trên giai đoạn tương lai hơn.

Feature, edge và label phải được tính theo cutoff time. Không dùng thông tin tương lai để xây node degree, centrality, neighbor statistics hoặc target encoding.

### 11.5. Chọn split theo deployment question

Hãy hỏi: khi triển khai, model sẽ dự đoán node mới trong graph đã biết, graph hoàn toàn mới, edge tương lai hay node trong snapshot cập nhật? Split phải mô phỏng câu hỏi đó.

## 12. Ngăn graph leakage và label leakage

Graph leakage có thể khiến GNN đạt metric cao mà không có khả năng triển khai thực tế.

Các nguồn thường gặp:
- Target edge còn trong message graph.
- Feature được tính từ label hoặc hậu quả của label.
- Dùng toàn bộ graph để tính normalization/centrality trước split.
- Random split làm node của cùng entity xuất hiện ở cả train và test.
- Duplicate graphs hoặc near-duplicate records nằm ở hai split.
- Temporal feature chứa thông tin tương lai.
- Neighbor sampling vô tình truy cập test labels.
- Graph construction dùng event phát sinh sau thời điểm dự đoán.

### 12.1. Preprocessing phải nằm trong protocol

Scaler, imputer, vocabulary, category encoder và feature selection phải fit trên training data theo đúng setting. Với transductive learning, một số unsupervised graph structure có thể được phép dùng trên toàn graph nếu deployment thực sự biết graph đó; cần ghi rõ.

### 12.2. Label propagation và leakage

Nếu label của neighbors được dùng làm feature, phải phân biệt:
- Label đã quan sát hợp lệ tại thời điểm dự đoán.
- Label train được phép truyền.
- Label validation/test bị cấm.
- Pseudo-label do model tạo.

Không để ground-truth test labels đi vào message passing hoặc feature construction.

### 12.3. Checklist leakage

- Xác định prediction timestamp.
- Xác định graph snapshot được phép.
- Loại target labels/edges khỏi input.
- Fit preprocessing theo split.
- Deduplicate theo entity/group.
- Kiểm tra feature provenance.
- Audit pipeline tạo graph.
- Chạy negative control hoặc shuffled-label test khi phù hợp.

## 13. Đảm bảo so sánh công bằng

GNN thường phức tạp hơn MLP. Cần tránh để kết quả phản ánh chênh lệch tài nguyên thay vì giá trị của topology.

### 13.1. Feature parity

Ghi rõ mỗi model dùng:
- Node features.
- Edge features.
- Graph attributes.
- Structural summaries.
- Temporal context.
- Pretrained embeddings.

Baseline attribute-only phải được cấp tất cả thuộc tính hợp lệ mà GNN nhận, trừ edge topology mà thí nghiệm muốn kiểm tra.

### 13.2. Parameter budget

Có thể so sánh theo hai protocol:
- **Practical best model:** mỗi họ mô hình được tuning hợp lý để đạt hiệu năng tốt nhất trong ngân sách chung.
- **Capacity-controlled:** chọn số tham số gần nhau để giảm tác động của capacity.

Không nhất thiết phải buộc mọi model có cùng parameter count, vì cấu trúc khác nhau. Nhưng phải báo số tham số và giải thích protocol.

### 13.3. Hyperparameter search budget

Dùng số trial, thời gian tuning hoặc quy trình search tương đương. GNN có thêm hyperparameters như:
- Số message-passing layers.
- Hidden dimension.
- Aggregation.
- Neighbor sampling.
- Dropout.
- Edge features.
- Readout.

Nếu GNN được tuning kỹ hơn nhiều so với MLP, kết luận về lợi ích topology sẽ yếu.

### 13.4. Training budget

Ghi:
- Số epochs/steps.
- Early stopping rule.
- Optimizer và learning-rate schedule.
- Batch size hoặc neighbor fanout.
- Số seeds.
- Hardware và wall-clock.
- Compute budget.

So sánh cả best validation score lẫn chi phí để đạt score đó.

### 13.5. Feature parity không có nghĩa kiến trúc phải giống nhau

MLP không dùng edges theo định nghĩa baseline. Nhưng nó có thể dùng node/graph attributes hợp lệ. GNN dùng thêm topology. Cần tránh vô tình cấp structural features cho MLP trong một thí nghiệm gọi là attribute-only mà không ghi rõ.

## 14. Metric đánh giá

Metric phải phù hợp task và phân phối nhãn.

### 14.1. Node/graph classification

Có thể dùng:
- Accuracy.
- Macro-F1.
- Weighted-F1.
- Precision/Recall.
- ROC-AUC.
- PR-AUC.
- Balanced accuracy.

Với class imbalance, accuracy có thể cao dù model bỏ sót lớp hiếm. Macro-F1 và PR-AUC thường cung cấp góc nhìn hữu ích hơn, nhưng metric chính cần được chọn theo chi phí false positive/false negative.

### 14.2. Regression

Dùng:
- MAE.
- RMSE.
- R².
- MAPE khi target khác zero và metric này có ý nghĩa.
- Pinball loss cho quantile forecasts.

Báo metric theo target scale và theo nhóm graph/node khi quy mô khác nhau.

### 14.3. Link prediction

Có thể dùng:
- ROC-AUC.
- Average Precision.
- MRR.
- Hits@K.
- Recall@K.

Kết quả phụ thuộc negative sampling và candidate set. Phải ghi protocol tạo candidates.

### 14.4. Calibration

Nếu prediction được dùng để ưu tiên review hoặc ra quyết định theo threshold, đo:
- Reliability diagram.
- Expected Calibration Error (ECE) với binning được mô tả.
- Brier score.
- Calibration theo subgroup.

Một GNN có ranking tốt hơn nhưng calibration kém hơn có thể cần post-hoc calibration riêng trên validation.

### 14.5. Metrics vận hành

Ngoài quality:
- Training time.
- Inference latency p50/p95/p99.
- Throughput.
- Peak GPU/CPU memory.
- Graph preprocessing time.
- Neighbor sampling time.
- Model size.
- Cost per node/graph/edge.

GNN có thể đạt quality cao hơn nhưng không phù hợp latency hoặc memory budget.

## 15. Ablation để chứng minh topology tạo giá trị

Ablation kiểm tra thành phần nào đóng góp vào hiệu quả.

### 15.1. Remove edges

Chạy cùng GNN architecture nhưng không có edges hoặc dùng graph rỗng. Điều này có thể làm GNN suy biến thành một dạng node-wise model tùy kiến trúc. So sánh với MLP độc lập để kiểm tra implementation.

### 15.2. Shuffle edges

Hoán vị endpoint hoặc tạo graph ngẫu nhiên có kiểm soát để phá quan hệ thật. Cần giữ:
- Số node.
- Số edge.
- Degree distribution nếu mục tiêu là kiểm soát degree.
- Directed/undirected semantics.
- Self-loop policy.

Nếu GNN không giảm chất lượng sau khi shuffle, có thể topology thật không đóng góp nhiều, hoặc model đang dựa vào degree/feature shortcuts.

### 15.3. Degree-only baseline

Dùng degree hoặc degree histogram làm feature. Nếu baseline này đạt gần GNN, một phần lợi ích có thể đến từ node/graph connectivity statistics đơn giản.

### 15.4. Feature-only và topology-only

- Feature-only: node/graph attributes, không adjacency.
- Topology-only: cấu trúc hoặc positional/structural encodings, không node semantic features.

Topology-only là baseline chẩn đoán, không phải attribute-only. Nó giúp hiểu model lấy tín hiệu từ đâu.

### 15.5. Feature shuffle

Hoán vị node features giữa node trong cùng graph hoặc trong nhóm phù hợp để kiểm tra dependence vào attributes. Cần tránh tạo phân phối giả quá khác dữ liệu thật.

### 15.6. Edge feature ablation

So sánh:
- Topology không edge features.
- Topology + edge features.
- Edge features-only pair model nếu phù hợp.

Điều này giúp tách tác động của connectivity và thuộc tính quan hệ.

## 16. Robustness và sensitivity

GNN có thể nhạy với graph construction. Nên đánh giá dưới các perturbations phù hợp:
- Random edge deletion.
- Edge addition noise.
- Missing node features.
- Stale graph snapshots.
- Degree distribution shift.
- Node/edge type imbalance.
- New nodes hoặc components.
- Temporal drift.

### 16.1. Robustness curve

Thay đổi tỷ lệ edge bị xóa/thêm theo một dải và vẽ quality metric. So sánh GNN với attribute-only baseline.

Nếu GNN vượt baseline trên graph sạch nhưng suy giảm nhanh khi edge noise tăng, deployment cần kiểm soát chất lượng graph và có fallback.

### 16.2. Không perturb tùy tiện

Perturbation phải phản ánh lỗi có thể xảy ra. Xóa edge ngẫu nhiên có thể không mô phỏng đúng việc một nguồn dữ liệu cụ thể bị mất. Cần tạo scenario theo graph pipeline thực tế.

### 16.3. Subgroup analysis

Đánh giá theo:
- Degree thấp/cao.
- Graph nhỏ/lớn.
- Node mới/cũ.
- Nhóm label.
- Nguồn dữ liệu.
- Mức độ thiếu features.
- Thời gian snapshot.

Metric trung bình có thể che giấu nhóm GNN kém hơn MLP.

## 17. Statistical reliability

Một lần train không đủ để kết luận khác biệt nhỏ là có ý nghĩa.

### 17.1. Random seeds

Chạy nhiều seeds cho:
- Initialization.
- Data order.
- Neighbor sampling.
- Negative sampling.
- Dropout.

Báo mean và standard deviation hoặc confidence interval. Nêu rõ seed nào được dùng cho selection và seed nào cho final evaluation.

### 17.2. Paired comparison

Khi có thể, dùng cùng data split và seeds cho hai model để so chênh lệch theo cặp. Có thể bootstrap theo graph/entity thay vì bootstrap node độc lập nếu samples phụ thuộc trong cùng graph.

### 17.3. Confidence interval

Báo uncertainty của metric, đặc biệt khi:
- Test set nhỏ.
- Positive class hiếm.
- Graph samples có kích thước khác nhau.
- Chênh lệch giữa model nhỏ.

Không diễn giải chênh lệch rất nhỏ như cải thiện chắc chắn nếu interval rộng hoặc kết quả không ổn định.

### 17.4. Model selection và test set

Dùng validation để:
- Chọn hyperparameters.
- Chọn rank/depth/threshold.
- Early stopping.
- Chọn checkpoint.

Test set chỉ dùng đánh giá cuối theo protocol đã khóa. Không lặp lại việc điều chỉnh model dựa trên test score.

## 18. Phân tích lỗi và diễn giải

Sau khi có metric, cần kiểm tra loại lỗi.

### 18.1. Error slices

Phân tích:
- False positives.
- False negatives.
- Low-degree nodes.
- High-degree hubs.
- Isolated nodes.
- Small/large graphs.
- Rare classes.
- Missing/stale features.
- OOD nodes.
- Temporal boundary cases.

### 18.2. Neighbor influence

Có thể kiểm tra:
- Prediction thay đổi thế nào khi bỏ một nhóm neighbors?
- Neighbor nào đóng góp nhiều vào output?
- GNN có phụ thuộc vào một hub duy nhất không?
- Edge type nào mang tín hiệu?

Giải thích GNN không tự động chứng minh quan hệ nhân quả. Attention weight hoặc saliency chỉ là tín hiệu phụ thuộc phương pháp và không nên diễn giải thành bằng chứng nhân quả nếu chưa có thiết kế phù hợp.

### 18.3. Shortcut learning

GNN có thể học shortcut từ:
- Degree.
- Node ID hoặc ordering.
- Graph size.
- Source-specific artifacts.
- Temporal leakage.
- Label-correlated edges.

Dùng ablation và controlled splits để phát hiện.

## 19. Hiệu quả tính toán và khả năng triển khai

GNN và attribute-only models có execution patterns khác nhau.

### 19.1. MLP

MLP thường:
- Dùng dense matrix multiplication.
- Dễ batch.
- Không cần neighbor sampling.
- Có memory access tương đối đều.
- Dễ export sang nhiều inference runtimes.

### 19.2. GNN

GNN có thể cần:
- Graph storage và adjacency.
- Neighbor sampling.
- Gather/scatter.
- Sparse aggregation.
- Irregular memory access.
- Graph partition hoặc distributed communication.

Dù FLOPs lý thuyết thấp, GNN có thể chậm do memory-bound aggregation và data movement.

### 19.3. Batch inference

MLP có thể batch node records trực tiếp. GNN node inference cần xác định neighborhood:
- Full graph.
- Sampled neighborhood.
- Cached embeddings.
- Subgraph batches.

Nếu graph lớn, thời gian truy xuất neighbors có thể lớn hơn model forward.

### 19.4. Online inference

Cần đo end-to-end:
- Fetch node features.
- Retrieve graph neighborhood.
- Build subgraph.
- Model forward.
- Postprocess.

Attribute-only model có thể phản hồi nhanh hơn vì không cần graph lookup. Tuy nhiên, nếu graph neighborhood được cache tốt, chênh lệch có thể giảm.

### 19.5. Memory

GNN memory phụ thuộc node embeddings, edge indices, edge features, sampled subgraphs và intermediate messages. Báo peak memory theo graph size và fanout, không chỉ parameter count.

## 20. Ví dụ PyTorch Geometric: node MLP so với GCN

Ví dụ sau minh họa hai model cho node classification. NodeMLP chỉ dùng x; GCN dùng cả x và edge_index. Hai model phải được train/evaluate với cùng split và feature preprocessing.

~~~python
import torch
from torch import nn
import torch.nn.functional as F
from torch_geometric.nn import GCNConv


class NodeMLP(nn.Module):
    def __init__(self, in_channels, hidden_channels, num_classes):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_channels, hidden_channels),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(hidden_channels, num_classes),
        )

    def forward(self, x):
        return self.net(x)


class NodeGCN(nn.Module):
    def __init__(self, in_channels, hidden_channels, num_classes):
        super().__init__()
        self.conv1 = GCNConv(in_channels, hidden_channels)
        self.conv2 = GCNConv(hidden_channels, num_classes)

    def forward(self, x, edge_index):
        x = self.conv1(x, edge_index)
        x = F.relu(x)
        x = F.dropout(x, p=0.3, training=self.training)
        return self.conv2(x, edge_index)


# MLP:
# logits_mlp = mlp(data.x)
#
# GCN:
# logits_gcn = gcn(data.x, data.edge_index)
#
# Train loss must use train_mask only.
# Validation/test labels must not be used in optimization.
~~~

Ví dụ này dùng GCN cơ bản và bỏ qua edge attributes. Nếu graph có hướng, multi-relational edges hoặc edge weights, cần chọn kiến trúc phù hợp và ghi rõ cách xử lý.

### 20.1. Training loop minh họa

~~~python
def train_node_model(model, data, optimizer, use_edges):
    model.train()
    optimizer.zero_grad()

    if use_edges:
        logits = model(data.x, data.edge_index)
    else:
        logits = model(data.x)

    loss = F.cross_entropy(
        logits[data.train_mask],
        data.y[data.train_mask],
    )
    loss.backward()
    optimizer.step()

    return float(loss.detach())
~~~

Trong transductive setting, data.x và edge_index có thể chứa toàn graph nếu protocol cho phép, nhưng chỉ train labels được dùng trong loss. Với inductive setting, phải tách graph/node theo đúng deployment scenario thay vì dùng nguyên graph test trong training.

## 21. Ví dụ graph-level: DeepSets so với GNN readout

DeepSets tổng hợp node features mà không dùng cạnh. GNN trước tiên cập nhật node embeddings bằng message passing rồi mới pooling.

~~~python
import torch
from torch import nn
import torch.nn.functional as F
from torch_geometric.nn import GCNConv, global_mean_pool


class DeepSetsGraphModel(nn.Module):
    def __init__(self, in_channels, hidden_channels, num_classes):
        super().__init__()
        self.phi = nn.Sequential(
            nn.Linear(in_channels, hidden_channels),
            nn.ReLU(),
            nn.Linear(hidden_channels, hidden_channels),
            nn.ReLU(),
        )
        self.rho = nn.Sequential(
            nn.Linear(hidden_channels, hidden_channels),
            nn.ReLU(),
            nn.Linear(hidden_channels, num_classes),
        )

    def forward(self, x, batch):
        node_repr = self.phi(x)
        graph_repr = global_mean_pool(node_repr, batch)
        return self.rho(graph_repr)


class GCNGraphModel(nn.Module):
    def __init__(self, in_channels, hidden_channels, num_classes):
        super().__init__()
        self.conv1 = GCNConv(in_channels, hidden_channels)
        self.conv2 = GCNConv(hidden_channels, hidden_channels)
        self.head = nn.Linear(hidden_channels, num_classes)

    def forward(self, x, edge_index, batch):
        x = F.relu(self.conv1(x, edge_index))
        x = F.relu(self.conv2(x, edge_index))
        graph_repr = global_mean_pool(x, batch)
        return self.head(graph_repr)
~~~

Hai model ở đây không có cùng parameter count mặc định. Cần tune hidden dimensions trong protocol đã định và báo capacity, training time cùng chất lượng.

### 21.1. Thêm graph attributes

Nếu graph attributes U có sẵn cho mọi model, ghép chúng vào graph representation:

~~~python
graph_repr = torch.cat([graph_repr, graph_attr], dim=-1)
logits = prediction_head(graph_repr)
~~~

Không cấp graph attributes cho riêng GNN nếu baseline attribute-only được thiết kế để kiểm tra tác động topology.

## 22. Ví dụ pairwise MLP cho link prediction

~~~python
class PairwiseEdgeMLP(nn.Module):
    def __init__(self, node_dim, hidden_dim):
        super().__init__()
        pair_dim = node_dim * 4
        self.scorer = nn.Sequential(
            nn.Linear(pair_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 1),
        )

    def forward(self, x, edge_label_index):
        src, dst = edge_label_index
        x_src = x[src]
        x_dst = x[dst]

        pair_features = torch.cat(
            [
                x_src,
                x_dst,
                torch.abs(x_src - x_dst),
                x_src * x_dst,
            ],
            dim=-1,
        )
        return self.scorer(pair_features).squeeze(-1)
~~~

Baseline này dùng node attributes của hai đầu cạnh, không dùng message passing. Nếu GNN link predictor dùng embeddings từ graph, cần giữ cùng positive/negative pairs và bảo đảm target edges không xuất hiện trong message graph.

## 23. Bảng kết quả và cách diễn giải

Một bảng kết quả nên nêu rõ split, feature set và ngân sách.

| Model | Input features | Topology | Params | Main metric | Latency p50/p95 | Peak memory |
|---|---|---|---:|---:|---:|---:|
| Graph-attribute MLP | U | Không | ... | ... | ... | ... |
| Node-feature MLP | X | Không | ... | ... | ... | ... |
| Node + graph MLP | X, U | Không | ... | ... | ... | ... |
| DeepSets | X, U | Không | ... | ... | ... | ... |
| Structural MLP | Structural summaries | Thống kê | ... | ... | ... | ... |
| GNN | X, Z, U theo cấu hình | Có | ... | ... | ... | ... |

### 23.1. Kết quả GNN cao hơn

Nếu GNN tốt hơn attribute-only baselines:
- Kiểm tra chênh lệch có ổn định qua seeds không.
- Xem graph shuffle/remove-edge ablation.
- Kiểm tra leakage.
- Xem nhóm node/graph nào được lợi.
- So sánh runtime và memory.

Kết luận phù hợp là topology cung cấp tín hiệu hữu ích trong setting đã kiểm tra, không phải GNN luôn tốt hơn.

### 23.2. Kết quả tương đương

Nếu MLP/DeepSets gần bằng GNN:
- Thuộc tính có thể đã chứa phần lớn tín hiệu.
- Topology có thể ít hữu ích cho task này.
- Graph có thể nhiễu hoặc thiếu.
- GNN có thể chưa được tuning phù hợp.
- Message passing có thể không phù hợp với heterophily hoặc long-range dependencies.

Nếu hiệu năng tương đương và MLP rẻ hơn, MLP có thể là lựa chọn thực dụng hơn trong deployment đã định.

### 23.3. GNN kém hơn

Kiểm tra:
- Edge quality.
- Split và leakage.
- Over-smoothing/over-squashing.
- Heterophily.
- Neighbor sampling.
- Feature scaling.
- Model capacity và tuning.
- Graph construction mismatch.

Không nên bỏ qua GNN chỉ từ một cấu hình chưa được kiểm tra, nhưng cũng không nên cố bảo vệ GNN nếu topology không mang lại lợi ích đo được.

## 24. Mẫu protocol thực nghiệm

Một protocol có thể được viết theo các phần:

**Câu hỏi nghiên cứu:** Topology có cải thiện dự đoán so với node/graph attributes không?

**Task và deployment setting:** node, edge hay graph prediction; transductive, inductive hay temporal.

**Dataset:** graph construction, node/edge/graph features, thời điểm dữ liệu, target và population.

**Splits:** train/validation/test, group IDs, temporal cutoffs và quy tắc loại leakage.

**Models:** graph-attribute MLP, node MLP, node+graph MLP, DeepSets, pairwise model và GNN phù hợp task.

**Feature parity:** liệt kê chính xác feature mỗi model nhận.

**Training:** optimizer, loss, epochs, early stopping, seeds và tuning budget.

**Metrics:** primary metric, secondary metrics, calibration và operational metrics.

**Ablations:** remove/shuffle edges, degree-only, feature-only, edge-feature ablation và robustness perturbations.

**Efficiency:** training time, inference latency, throughput, peak memory và preprocessing.

**Statistics:** mean, standard deviation/confidence interval, paired comparisons và unit of resampling.

**Limitations:** graph coverage, label quality, missing edges, subgroup performance và khả năng generalize.

## 25. Bài tập tự kiểm tra

### Bài 1 — Chọn baseline theo task

Một dataset có node features, edges và một nhãn cho mỗi graph.

1. Vì sao node-feature MLP đơn lẻ chưa đủ làm baseline graph-level?
2. Hãy đề xuất hai baseline không dùng edge topology.
3. Mô hình nào cần readout và vì sao?

### Bài 2 — Tách tác động của graph attributes

Một GNN tốt hơn node-only MLP 4 điểm macro-F1, nhưng chỉ tốt hơn node+graph attributes MLP 0,5 điểm.

1. Có thể kết luận gì về graph-level context?
2. Cần thêm ablation nào để kiểm tra giá trị topology?
3. Vì sao không nên chỉ báo so sánh với node-only MLP?

### Bài 3 — Transductive hay inductive?

Một graph duy nhất có 100.000 nodes. Train labels chỉ có trên một phần node; test nodes vẫn xuất hiện trong graph structure.

1. Đây có thể là setting nào?
2. Thông tin nào của test nodes có thể được dùng tùy protocol?
3. Những loại leakage nào vẫn bị cấm?

### Bài 4 — Link prediction leakage

Bạn dự đoán edge giữa u và v. Edge đó vẫn nằm trong edge_index dùng cho GNN.

1. Vì sao kết quả có thể bị leakage?
2. Cần tạo message-passing graph thế nào?
3. Vì sao negative sampling phải giống giữa các model?

### Bài 5 — DeepSets và GNN

Một graph classification task có nhãn gần như được quyết định bởi số lượng node thuộc từng loại, không phụ thuộc topology.

1. DeepSets có thể học tín hiệu này không?
2. GNN có nhất thiết tốt hơn không?
3. Pooling mean có thể làm mất thông tin gì?

### Bài 6 — Graph shuffle ablation

GNN đạt macro-F1 0,84 trên graph thật và 0,83 sau khi shuffle edges nhưng giữ degree distribution gần tương tự.

1. Kết quả gợi ý điều gì?
2. Cần kiểm tra baseline nào?
3. Có thể kết luận topology hoàn toàn vô ích không?

### Bài 7 — Đánh giá hiệu quả

GNN tăng PR-AUC từ 0,60 lên 0,64 nhưng p95 latency tăng từ 20 ms lên 95 ms và memory tăng gấp ba.

1. Vì sao chỉ nhìn PR-AUC chưa đủ?
2. Cần đối chiếu với yêu cầu triển khai nào?
3. Khi nào MLP có thể là lựa chọn tốt hơn?

### Bài 8 — Thiết kế thí nghiệm

Bạn cần đánh giá GNN cho dự đoán rủi ro node trong một graph động.

Hãy lập protocol gồm:
- Prediction timestamp và temporal split.
- Node/edge/graph feature availability.
- MLP, graph-attribute và GNN baselines.
- Target edge/label leakage controls.
- Negative controls/edge ablations.
- Macro-F1, PR-AUC, calibration và subgroup metrics.
- Multi-seed evaluation.
- Latency, memory, neighbor retrieval và graph freshness.
- Điều kiện triển khai hoặc fallback.

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** Nhãn thuộc graph nên node MLP cần cơ chế tổng hợp để tạo graph prediction. Hai baseline không dùng edges là graph-attribute MLP trên U và DeepSets trên node features (có thể ghép U). DeepSets cần readout/pooling để biến tập node thành một vector graph-level bất biến với thứ tự node.

**Bài 2.** Chênh lệch cho thấy graph-level context giải thích phần lớn lợi ích so với node-only baseline trong setting này; lợi ích thêm từ topology có thể nhỏ. Cần edge shuffle/remove-edge, degree-only và feature parity checks. Chỉ so với node-only MLP có thể phóng đại giá trị message passing vì GNN còn nhận context khác.

**Bài 3.** Đây có thể là transductive node prediction vì graph structure có cả test nodes trong lúc chỉ labels được giữ kín. Có thể dùng test node features/topology nếu deployment biết trước chúng và protocol cho phép. Không được dùng test labels, target-derived features, tương lai hoặc edges làm lộ target.

**Bài 4.** GNN có thể trực tiếp nhìn thấy target relation trong adjacency, khiến prediction không còn là dự đoán edge chưa biết. Phải loại target edge khỏi message graph theo split; với undirected graph cần loại cả hai hướng. Negative sampling/candidate distribution giống nhau để task difficulty không lệch.

**Bài 5.** DeepSets có thể học phân bố/số lượng node types qua sum pooling hoặc thêm count features. GNN không nhất thiết tốt hơn nếu topology không mang tín hiệu. Mean pooling có thể làm mất thông tin quy mô/số lượng node vì các graph có phân bố tương tự nhưng số node khác nhau có thể có mean giống nhau.

**Bài 6.** Kết quả gợi ý GNN có thể đang dựa nhiều vào degree hoặc node features hơn là quan hệ endpoint cụ thể. Cần degree-only/structural MLP và feature-only baseline. Không thể kết luận topology hoàn toàn vô ích vì shuffle có thể vẫn giữ một phần tín hiệu cấu trúc và phép perturbation có thể chưa phá đúng thông tin cần kiểm tra.

**Bài 7.** PR-AUC tăng có thể không bù được latency/memory vượt SLA hoặc chi phí. Cần đối chiếu p95 latency, throughput, memory budget, graph lookup/freshness và quality threshold. MLP có thể phù hợp hơn nếu đáp ứng quality requirement với chi phí thấp hơn, hoặc khi graph data không ổn định.

**Bài 8.** Chốt prediction timestamp; chỉ dùng features/edges có trước timestamp. Dùng temporal train/validation/test. So sánh node MLP, node+graph MLP, graph attributes/structural baseline và GNN với feature parity. Loại target labels/edges và tương lai. Thử remove/shuffle edges, degree-only, nhiều seeds. Báo PR-AUC, macro-F1, calibration, subgroup, p95 latency, peak memory, neighbor retrieval và graph freshness. Đặt fallback attribute-only khi graph stale/OOD hoặc graph service không khả dụng.

## 26. Checklist trước khi kết luận GNN tốt hơn attribute-only models

- [ ] Prediction task và đơn vị output đã được xác định.
- [ ] Node, edge và graph features được mô tả cùng thời điểm khả dụng.
- [ ] Có baseline node-feature MLP cho node task.
- [ ] Có node+graph attributes baseline khi graph context sẵn có.
- [ ] Có graph-attribute MLP hoặc DeepSets cho graph-level task.
- [ ] Có pairwise attribute baseline cho edge prediction.
- [ ] Structural-feature baseline được ghi riêng, không gọi nhầm attribute-only.
- [ ] GNN architecture, message passing, edge features và readout được mô tả.
- [ ] Split mô phỏng đúng transductive/inductive/temporal deployment.
- [ ] Không có target edge/label leakage.
- [ ] Preprocessing chỉ fit trên dữ liệu được phép.
- [ ] Feature parity và hyperparameter search budget được báo.
- [ ] Parameter count, training compute và inference cost được ghi.
- [ ] Metric phù hợp class imbalance và decision objective.
- [ ] Có nhiều seeds và uncertainty estimate.
- [ ] Có edge removal/shuffle hoặc topology ablations.
- [ ] Có degree-only và feature-only controls khi phù hợp.
- [ ] Có robustness tests với missing/noisy/stale graph data.
- [ ] Có subgroup/error analysis.
- [ ] Có latency p50/p95/p99, throughput và peak memory.
- [ ] Graph retrieval, preprocessing và neighbor sampling được tính trong end-to-end timing.
- [ ] Kết luận chỉ giới hạn trong setting và data split đã kiểm tra.
- [ ] Có fallback khi graph topology không khả dụng hoặc không đáng tin.

## Kết luận

GNN khai thác node attributes cùng topology thông qua message passing, còn attribute-only models dự đoán từ node features, graph-level attributes hoặc tập hợp node features mà không dùng edge connectivity. So sánh đúng cần chọn baseline theo task: node MLP cho node prediction, pairwise MLP cho edge prediction, và graph-attribute MLP/DeepSets cho graph prediction. Structural-feature models có thể là baseline hữu ích nhưng phải được ghi riêng vì chúng đã sử dụng thông tin cấu trúc qua feature engineering.

Một GNN tốt hơn baseline chỉ là bằng chứng có điều kiện. Cần giữ feature availability, split, preprocessing, tuning budget và evaluation protocol công bằng; ngăn label/edge/temporal leakage; kiểm tra topology bằng edge removal, shuffle và degree-only controls. Transductive, inductive, graph-level và temporal settings trả lời các câu hỏi triển khai khác nhau nên phải được mô tả chính xác.

Cuối cùng, chọn mô hình theo cả chất lượng và chi phí. GNN có thể cải thiện PR-AUC hoặc macro-F1 nhưng cũng tăng neighbor retrieval, latency và memory. Nếu DeepSets hoặc MLP đạt chất lượng tương đương với vận hành đơn giản hơn, attribute-only model có thể là lựa chọn phù hợp hơn. Kết luận đáng tin phải chỉ ra topology đã đóng góp gì, trong điều kiện nào, cho nhóm dữ liệu nào và với chi phí triển khai ra sao.
