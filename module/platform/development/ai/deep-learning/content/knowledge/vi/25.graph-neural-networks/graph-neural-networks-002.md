# Phân biệt bài toán node classification, link prediction và graph classification

Mạng nơ-ron đồ thị (Graph Neural Networks, GNN) học biểu diễn cho dữ liệu có cấu trúc quan hệ. Một graph có thể mô tả người dùng và quan hệ bạn bè, phân tử và liên kết hóa học, thiết bị và kết nối mạng, hoặc các thực thể cùng quan hệ trong tri thức. Sau khi xây dựng graph, ta cần xác định chính xác mô hình phải dự đoán đối tượng nào.

Ba bài toán cơ bản thường gặp là:

- **Node classification:** dự đoán nhãn của từng node, ví dụ phân loại tài khoản, bài báo hoặc nguyên tử.
- **Link prediction:** dự đoán một cạnh có tồn tại hoặc có khả năng xuất hiện giữa hai node hay không, ví dụ gợi ý kết bạn hoặc dự đoán tương tác phân tử.
- **Graph classification:** dự đoán nhãn cho toàn bộ graph, ví dụ phân loại phân tử có độc tính hay không hoặc phân loại một mạng con.

Điểm khác biệt quan trọng không chỉ nằm ở kích thước output. Mỗi task có đơn vị mẫu, cấu trúc label, cách tạo train/validation/test split, nguy cơ leakage và metric phù hợp riêng. Dùng nhầm split hoặc đưa thông tin cần dự đoán vào graph đầu vào có thể khiến kết quả rất cao nhưng không phản ánh khả năng tổng quát hóa.

Bài học thuộc chương **Mạng đồ thị** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này xây dựng nền tảng để xác định đúng mục tiêu học, chuẩn bị dữ liệu và đánh giá ba nhóm tác vụ GNN phổ biến.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả graph bằng tập node, edge, node features, edge features và graph labels.
2. Phân biệt node classification, link prediction và graph classification theo đơn vị dự đoán.
3. Viết hàm loss và xác định tensor target cho từng task.
4. Giải thích message passing và cách tạo embedding node/graph.
5. Phân biệt transductive learning với inductive learning.
6. Thiết kế split đúng cho node, edge và graph; ngăn leakage từ cấu trúc graph.
7. Hiểu negative sampling và các metric ranking trong link prediction.
8. Chọn metric phù hợp với class imbalance và mục tiêu ứng dụng.
9. Viết ví dụ PyTorch Geometric cho ba task.
10. Thiết kế thí nghiệm có thể tái lập và phản ánh đúng kịch bản triển khai.

## 1. Biểu diễn dữ liệu đồ thị

Một graph thường được ký hiệu:

\[
G=(V,E),
\]

trong đó \(V\) là tập node và \(E\) là tập edge. Graph có thể có hướng hoặc vô hướng, có trọng số hoặc không trọng số, có thể chứa nhiều loại node/edge trong graph dị thể.

Các thuộc tính thường dùng:

- \(N=|V|\): số node.
- \(M=|E|\): số edge.
- \(X\in\mathbb R^{N\times F}\): node feature matrix.
- \(A\) hoặc edge index: cấu trúc kết nối.
- \(E_f\): edge features nếu cạnh có thuộc tính.
- \(y_v\): label của node \(v\).
- \(y_{uv}\): label hoặc trạng thái của cặp node \((u,v)\).
- \(y_G\): label của toàn graph \(G\).

Một graph có thể có nhiều loại target cùng lúc. Ví dụ trong hóa học, có thể phân loại nguyên tử, dự đoán liên kết giữa nguyên tử và dự đoán tính chất của toàn phân tử. Vì vậy, tên dữ liệu không tự xác định task; phải nhìn vào đơn vị mà mô hình cần xuất dự đoán.

### 1.1. Message passing trong GNN

Một lớp message passing tổng quát cập nhật biểu diễn node từ biểu diễn của chính nó và các hàng xóm:

\[
\mathbf h_v^{(k)}
=
\operatorname{UPDATE}^{(k)}
\left(
\mathbf h_v^{(k-1)},
\operatorname{AGGREGATE}^{(k)}
\left(
\{\mathbf h_u^{(k-1)}:u\in\mathcal N(v)\}
\right)
\right).
\]

Trong đó:

- \(\mathbf h_v^{(0)}\) thường là node features ban đầu.
- \(\mathcal N(v)\) là tập hàng xóm của node \(v\).
- AGGREGATE tổng hợp thông tin từ hàng xóm.
- UPDATE kết hợp thông tin tổng hợp với trạng thái node hiện tại.

Sau \(K\) lớp, embedding \(\mathbf h_v^{(K)}\) chứa thông tin từ vùng lân cận có bán kính tối đa khoảng \(K\) bước trong các GNN message-passing thông thường.

Đầu ra của GNN được dùng theo task:

- Node classification dùng embedding của từng node.
- Link prediction dùng embedding của hai node và có thể thêm edge features.
- Graph classification tổng hợp embedding của các node thành một graph embedding.

### 1.2. Ví dụ graph nhỏ

~~~text
       A ----- B
       |       |
       |       C ----- D

Nodes: A, B, C, D
Edges: (A,B), (A,C), (B,C), (C,D)
~~~

Nếu task là node classification, mô hình có thể dự đoán A thuộc lớp 0, B thuộc lớp 1, v.v.

Nếu task là link prediction, mô hình có thể đánh giá cặp (A,D) có nên có cạnh hay không.

Nếu task là graph classification, cả cấu trúc trên là một sample và mô hình dự đoán nhãn của toàn graph.

## 2. Node classification

Node classification dự đoán nhãn cho một node dựa trên node features và cấu trúc lân cận.

Với graph \(G=(V,E)\), mỗi node \(v\) có feature \(\mathbf x_v\) và label \(y_v\). Mô hình tạo logits:

\[
\mathbf z_v=f_\theta(G,X)_v\in\mathbb R^C,
\]

với \(C\) là số lớp. Xác suất lớp:

\[
p_\theta(y_v=c\mid G,X)
=
\operatorname{softmax}(\mathbf z_v)_c.
\]

Cross-entropy trên tập node được gán nhãn trong train:

\[
L_{\mathrm{node}}
=
-\frac{1}{|\mathcal V_{\mathrm{train}}|}
\sum_{v\in\mathcal V_{\mathrm{train}}}
\log p_\theta(y_v\mid G,X).
\]

### 2.1. Đơn vị mẫu và label

- Đơn vị dự đoán: một node.
- Input: graph structure, node features và thông tin được phép dùng.
- Target: một class ID hoặc vector multi-label cho từng node.
- Output: logits/probabilities cho mỗi node.

Ví dụ:

| Node | Feature minh họa | Label |
|---|---|---|
| Tài khoản A | số kết nối, thời gian hoạt động | người dùng bình thường |
| Tài khoản B | số kết nối, lịch sử tương tác | tài khoản đáng ngờ |
| Bài báo C | embedding nội dung, số trích dẫn | lĩnh vực khoa học |
| Nguyên tử D | loại nguyên tử, điện tích | loại nguyên tử hóa học |

Label của một số node có thể không có. Khi đó chỉ tính loss trên các node có nhãn trong train; node không có label không tự động trở thành negative examples.

### 2.2. Transductive node classification

Trong thiết lập transductive, graph tổng thể có thể được biết trước trong lúc train, nhưng chỉ một phần node có labels được dùng để tối ưu. Các node validation/test có thể vẫn xuất hiện trong cấu trúc graph và node features nếu đó là protocol của benchmark.

Điều này cho phép message passing từ hàng xóm của node test. Nhưng label test phải được giữ kín và không được dùng trong loss, feature construction hoặc lựa chọn hyperparameter.

Transductive evaluation trả lời câu hỏi: với graph đã biết, mô hình có dự đoán được labels của các node chưa gán nhãn hay không?

### 2.3. Inductive node classification

Trong thiết lập inductive, mô hình cần tổng quát hóa sang node mới hoặc graph mới. Node test có thể chưa xuất hiện trong graph train. Khi inference, hệ thống nhận node mới cùng các kết nối/feature được phép và tính embedding.

Inductive evaluation cần quy định rõ:

- Node mới kết nối với node cũ hay chỉ nằm trong graph mới?
- Hàng xóm và features nào có sẵn tại inference?
- Có được cập nhật graph bằng node/edge mới không?
- Có cần xử lý node type hoặc feature chưa từng xuất hiện không?

Không nên gọi một thí nghiệm là inductive chỉ vì labels của test nodes bị ẩn; nếu node và cạnh của chúng đã có mặt trong graph train, đó thường là transductive setup.

### 2.4. Split cho node classification

Một cách phổ biến là tạo các mask theo node:

- train mask: node labels được dùng để tối ưu.
- validation mask: node labels dùng chọn checkpoint/hyperparameter.
- test mask: chỉ dùng đánh giá cuối.

Cần lưu ý split theo node khác với split theo graph. Nếu nhiều node đến từ cùng một người dùng, bệnh nhân, thiết bị hoặc tổ chức, random split node có thể để các thực thể liên quan xuất hiện ở nhiều tập. Khi mục tiêu là generalization sang entity mới, cần group split theo entity.

### 2.5. Metric cho node classification

- Accuracy: tỷ lệ node dự đoán đúng.
- Macro-F1: tính F1 từng lớp rồi lấy trung bình, hữu ích khi lớp hiếm quan trọng.
- Micro-F1: gộp TP/FP/FN trước khi tính F1.
- Balanced accuracy: trung bình recall theo lớp.
- ROC-AUC/PR-AUC: phù hợp với bài toán nhị phân hoặc multi-label khi dùng score.
- Confusion matrix: cho biết các cặp lớp hay bị nhầm.

Với class imbalance, accuracy có thể gây hiểu lầm. Ví dụ 95% node thuộc lớp phổ biến; mô hình luôn dự đoán lớp phổ biến có thể đạt 95% accuracy nhưng không phát hiện được lớp hiếm.

## 3. Link prediction

Link prediction dự đoán một cạnh giữa hai node có tồn tại, có khả năng xuất hiện hoặc có mức độ phù hợp cao hay không.

Với cặp node \((u,v)\), mô hình tạo score:

\[
s_\theta(u,v)=g_\theta(\mathbf h_u,\mathbf h_v,\mathbf e_{uv}),
\]

trong đó \(\mathbf h_u,\mathbf h_v\) là node embeddings và \(\mathbf e_{uv}\) là edge features nếu có.

Với binary link prediction, score được chuyển thành xác suất:

\[
p_\theta(y_{uv}=1\mid G,X)
=
\sigma(s_\theta(u,v)).
\]

Binary cross-entropy:

\[
L_{\mathrm{link}}
=
-\sum_{(u,v)\in\mathcal E^+}
\log \sigma(s_{uv})
-\sum_{(u,v)\in\mathcal E^-}
\log(1-\sigma(s_{uv})),
\]

trong đó \(\mathcal E^+\) là positive edges và \(\mathcal E^-\) là negative pairs được lấy mẫu hoặc định nghĩa theo protocol.

### 3.1. Đơn vị mẫu và label

- Đơn vị dự đoán: một cặp node hoặc một candidate edge.
- Input: graph context, node features và candidate pair.
- Target: edge tồn tại/không tồn tại, hoặc mức độ liên kết.
- Output: edge score/probability hoặc ranking score.

Ví dụ:

| Cặp node | Ý nghĩa | Label minh họa |
|---|---|---:|
| Người dùng A – B | Có kết bạn | 1 |
| Người dùng A – C | Chưa có quan hệ | 0* |
| Protein P – Q | Có tương tác đã quan sát | 1 |
| Protein P – R | Candidate chưa quan sát | 0* |

Dấu * nhắc rằng “không quan sát thấy cạnh” không luôn đồng nghĩa “chắc chắn không có quan hệ”. Trong graph thực, dữ liệu thường incomplete; negative sampling tạo các cặp không có cạnh trong tập đã biết, nhưng một số có thể là positive chưa được ghi nhận.

### 3.2. Tạo train/validation/test edges

Trong link prediction, phải tách các positive edges được dùng làm supervision khỏi các cạnh mà encoder được phép nhìn trong message passing.

Một protocol static phổ biến:

1. Chia positive edges thành train, validation và test.
2. Encoder chỉ nhận các message-passing edges được phép theo protocol.
3. Train positives dùng tính loss.
4. Validation/test positives được giữ lại làm candidate targets.
5. Sinh negative pairs theo quy tắc thống nhất và tránh chọn các cạnh positive đã biết làm negative.
6. Đánh giá trên tập candidate cố định hoặc theo ranking protocol được mô tả.

Nếu cạnh cần dự đoán vẫn nằm trong edge_index dùng để tạo embedding, mô hình có thể trực tiếp nhìn thấy đáp án. Đây là edge leakage.

### 3.3. Undirected và directed links

Với graph vô hướng, cạnh \((u,v)\) tương đương \((v,u)\). Khi split, cần giữ cả hai hướng trong cùng partition hoặc dùng representation chuẩn hóa cặp node. Nếu chỉ bỏ một hướng mà reverse edge còn trong message-passing graph, target vẫn bị lộ.

Với graph có hướng, \((u,v)\) và \((v,u)\) có ý nghĩa khác nhau. Không được tự động thêm reverse edge trừ khi đó là quyết định kiến trúc và phù hợp với dữ liệu/task. Nếu dùng reverse edges để message passing, phải bảo đảm cạnh mục tiêu và reverse counterpart đều được loại khỏi graph context khi đánh giá link đó.

### 3.4. Negative sampling

Số lượng cặp node có thể rất lớn so với số cạnh thực. Negative sampling chọn một tập cặp không có cạnh quan sát để tạo binary training examples.

Các cách phổ biến:

- Uniform negative sampling: lấy ngẫu nhiên cặp node không có cạnh.
- Degree-aware sampling: lấy negative theo phân phối degree.
- Hard negative sampling: chọn cặp có vẻ hợp lý hoặc score cao nhưng không có cạnh đã biết.
- Temporal negative sampling: định nghĩa negative theo trạng thái chưa xảy ra tại một mốc thời gian.

Negative sampling ảnh hưởng đáng kể đến độ khó và metric. Nếu negative quá dễ, ROC-AUC có thể cao dù mô hình xếp hạng kém trong candidate set thực tế.

Với graph incomplete, cần tránh dùng một cạnh positive validation/test làm negative training. Với dự báo liên kết tương lai, một cặp chưa có cạnh ở thời điểm \(t\) có thể trở thành positive ở \(t+1\); protocol phải quyết định đây là negative tại thời điểm \(t\) hay cần loại khỏi negative pool.

### 3.5. Link prediction theo thời gian

Trong temporal link prediction, mục tiêu là dự đoán cạnh xuất hiện sau forecast time \(t\), dựa trên graph history đến \(t\).

Cần tách:

- Historical edges: cạnh đã xảy ra và được quan sát trước \(t\).
- Target future edges: cạnh xuất hiện trong khoảng dự báo.
- Negative candidates: cặp không xuất hiện trong khoảng dự báo theo định nghĩa của dataset.

Không được xây graph history bằng toàn bộ edges rồi dự đoán một cạnh tương lai; khi đó thông tin tương lai đã nằm trong graph context. Nếu cạnh có timestamp hoặc nhiều lần tương tác, cần quy định edge aggregation và time window.

### 3.6. Metric cho link prediction

- ROC-AUC: xác suất một positive được score cao hơn một negative ngẫu nhiên.
- Average Precision (AP)/PR-AUC: tóm tắt precision-recall, hữu ích khi positives hiếm.
- MRR: trung bình reciprocal rank của positive trong danh sách candidate.
- Hits@K: tỷ lệ positive được xếp trong top K.
- NDCG@K: đánh giá thứ hạng có xét vị trí và relevance.
- Precision@K/Recall@K: hữu ích khi hệ thống chỉ hiển thị K gợi ý.

ROC-AUC và AP phụ thuộc negative sampling/candidate distribution. MRR/Hits@K phụ thuộc candidate pool, số negative cho mỗi positive và cách lọc các cạnh đã biết. Khi báo metric, cần ghi rõ cách tạo candidates và ranking protocol.

## 4. Graph classification

Graph classification dự đoán nhãn của toàn bộ graph. Dataset thường gồm nhiều graph độc lập:

\[
\mathcal D=\{(G_i,y_i)\}_{i=1}^{N_G}.
\]

GNN tạo embedding cho từng node trong graph \(G_i\), sau đó readout/pooling tổng hợp các node embeddings thành graph embedding:

\[
\mathbf h_{G_i}
=
\operatorname{READOUT}
\left(
\{\mathbf h_v^{(K)}:v\in V_i\}
\right).
\]

Classifier dự đoán:

\[
p_\theta(y_i\mid G_i)
=
\operatorname{softmax}(W\mathbf h_{G_i}+b).
\]

### 4.1. Đơn vị mẫu và label

- Đơn vị dự đoán: một graph.
- Input: node features, edge structure và edge features của graph.
- Target: một label cho graph hoặc vector multi-label.
- Output: graph-level logits/probabilities.

Ví dụ:

| Graph | Nội dung | Label |
|---|---|---|
| Phân tử A | nguyên tử và liên kết hóa học | độc tính thấp/cao |
| Mạng con B | thiết bị và kết nối | có lỗi/không lỗi |
| Đồ thị tương tác C | người dùng và tương tác trong phiên | nhóm hành vi |
| Protein D | cấu trúc tương tác | chức năng |

### 4.2. Readout và pooling

Các phương pháp readout phổ biến:

- Sum pooling: tổng node embeddings.
- Mean pooling: trung bình node embeddings.
- Max pooling: lấy cực đại theo từng chiều.
- Attention pooling: học trọng số cho từng node.
- Set2Set hoặc hierarchical pooling: các phương pháp tổng hợp phức tạp hơn.

Mean pooling có thể giảm phụ thuộc trực tiếp vào số node nhưng làm mất một phần thông tin về kích thước graph. Sum pooling giữ thông tin tổng lượng nhưng embedding có thể tăng theo số node. Có thể bổ sung graph size hoặc dùng readout phù hợp với task.

### 4.3. Split cho graph classification

Đơn vị split thường là graph, không phải node bên trong graph. Không chia node của cùng một graph vào train và test nếu target được gán ở graph level.

Nếu các graph có liên quan, cần group split theo nguồn tạo graph:

- Nhiều graph được trích từ cùng một mạng lớn.
- Nhiều cấu trúc phân tử có scaffold gần giống.
- Nhiều graph là các snapshot của cùng một hệ thống.
- Nhiều graph thuộc cùng bệnh nhân, người dùng hoặc thiết bị.

Nếu mục tiêu là tổng quát hóa sang scaffold, site hoặc entity mới, phải giữ các nhóm liên quan trong cùng split. Random split graph có thể đánh giá quá lạc quan khi graph gần trùng nhau.

### 4.4. Metric cho graph classification

- Accuracy và balanced accuracy.
- Macro-F1/micro-F1.
- ROC-AUC hoặc PR-AUC cho binary/multi-label.
- Confusion matrix.
- Calibration nếu xác suất dùng trong quyết định.
- Với graph regression: MAE, RMSE và \(R^2\) khi phù hợp.

Nếu graph có kích thước rất khác nhau, nên phân tích metric theo số node, số edge, loại graph và nguồn dữ liệu để phát hiện model chỉ hoạt động tốt trên graph lớn hoặc một domain cụ thể.

## 5. So sánh trực tiếp ba bài toán

| Thuộc tính | Node classification | Link prediction | Graph classification |
|---|---|---|---|
| Đơn vị dự đoán | Node | Cặp node/candidate edge | Toàn graph |
| Input chính | Graph, node features | Graph context, candidate pair | Một graph và features |
| Target | Node label | Edge existence/score | Graph label |
| Output | Logits theo node | Score theo cặp node | Logits theo graph |
| Loss thường gặp | Cross-entropy/BCE | BCE hoặc ranking loss | Cross-entropy/BCE |
| Split phổ biến | Node masks hoặc group split | Edge split, temporal split | Graph-level split |
| Leakage đặc trưng | Dùng label test hoặc thông tin node test ngoài protocol | Target edge còn trong message passing graph | Graph/subject/scaffold liên quan nằm ở nhiều split |
| Metric | Accuracy, macro-F1, balanced accuracy | ROC-AUC, AP, MRR, Hits@K | Accuracy, macro-F1, AUROC; MAE/RMSE nếu regression |
| Ví dụ | Phân loại tài khoản | Gợi ý kết bạn | Phân loại mạng con |

Câu hỏi để nhận diện task nhanh:

- Nếu cần gán nhãn cho từng thực thể trong graph: node classification.
- Nếu cần dự đoán quan hệ giữa hai thực thể: link prediction.
- Nếu cần gán nhãn cho cả cấu trúc graph: graph classification.

## 6. Transductive và inductive learning

Đây là phân biệt về khả năng tổng quát hóa, không phải một task riêng.

### 6.1. Transductive

Mô hình có thể biết graph structure hoặc feature của các node trong tập đánh giá khi train, nhưng không được dùng target labels của chúng. Ví dụ node classification trên một citation graph cố định, nơi toàn bộ node/edge được cung cấp nhưng chỉ một phần node có label train.

Transductive protocol hợp lý khi triển khai trên một graph đã tồn tại và mục tiêu là gán nhãn cho các node trong graph đó.

### 6.2. Inductive

Mô hình cần hoạt động với node hoặc graph chưa xuất hiện trong training graph. Điều này thường đòi hỏi:

- Feature schema có thể áp dụng cho dữ liệu mới.
- Message passing chỉ dùng neighborhood có sẵn tại inference.
- Split theo node/group/graph phù hợp.
- Không dùng embedding ID học thuộc cho thực thể test nếu ID đó không tồn tại khi triển khai.

Inductive không có nghĩa là model không bao giờ nhìn graph structure của test. Nó có thể nhận graph mới lúc inference; điều quan trọng là model parameters và preprocessing không được học từ test labels hoặc thông tin ngoài deployment protocol.

### 6.3. Bảng lựa chọn protocol

| Kịch bản triển khai | Protocol thường phù hợp |
|---|---|
| Phân loại node mới trong graph đã biết | Transductive node split nếu graph structure được biết trước |
| Node mới được thêm dần vào mạng | Inductive/temporal node evaluation |
| Dự đoán cạnh mới trong graph hiện hữu | Edge holdout link prediction |
| Dự đoán quan hệ sẽ xuất hiện sau thời điểm hiện tại | Temporal link prediction |
| Phân loại phân tử mới | Graph-level split, có thể scaffold split |
| Phân loại graph từ site/thiết bị mới | Group holdout theo site/device |

## 7. Leakage và cách chia dữ liệu đúng

GNN có thể truyền thông tin qua nhiều lớp message passing. Vì vậy, leakage không chỉ đến từ cột feature mà còn từ cạnh, neighborhood, duplicate graph và cách tạo negative examples.

### 7.1. Node classification leakage

Các nguồn leakage:

- Dùng labels validation/test trong loss hoặc feature.
- Tạo feature thống kê từ toàn bộ labels trước khi split.
- Dùng test performance để chọn hyperparameter hoặc threshold.
- Random split node khi nhiều node cùng entity/session phải được giữ cùng group.
- Dùng cạnh tương lai trong temporal node prediction.
- Label propagation sử dụng nhãn test chưa được phép biết.

Trong transductive node classification, việc test nodes xuất hiện trong edge_index có thể hợp lệ nếu benchmark cho phép. Phải phân biệt graph structure được biết với target labels bị giữ kín.

### 7.2. Link prediction leakage

Các nguồn leakage đặc thù:

- Positive target edge vẫn nằm trong message-passing edge_index.
- Graph vô hướng chỉ xóa \((u,v)\) nhưng vẫn giữ \((v,u)\).
- Dùng reverse edge hoặc duplicate edge làm lộ target.
- Negative sampling chọn nhầm positive edge chưa được split.
- Dùng toàn bộ graph để tính degree/embedding có chứa cạnh test.
- Với temporal task, dùng cạnh xuất hiện sau forecast time.
- Dùng cùng candidate pair ở train và test trái protocol.

Cần phân biệt **supervision edges** và **message-passing edges**. Một cạnh dùng làm nhãn dương để tính loss không nhất thiết được phép làm message-passing edge trong cùng bước đánh giá.

### 7.3. Graph classification leakage

Các nguồn leakage:

- Graph trùng hoặc gần trùng nằm ở cả train và test.
- Subgraph từ cùng một graph nguồn được chia sang nhiều tập.
- Các graph của cùng subject/site/device bị chia ngẫu nhiên khi mục tiêu là generalization sang group mới.
- Feature normalization hoặc vocabulary được fit trên toàn bộ graph dataset.
- Target-derived graph feature được tạo trước khi split.
- Dùng test set trong model selection.

### 7.4. Split trước hay sau khi tạo graph?

Quy trình phụ thuộc dữ liệu và task:

- Với graph classification từ các graph độc lập, tạo split theo graph/group trước khi fit preprocessing.
- Với node classification transductive, graph structure có thể được cung cấp chung theo benchmark; split labels theo node và giữ test labels kín.
- Với link prediction, tách supervision edges và xây message-passing graph theo protocol trước khi huấn luyện/evaluation.
- Với temporal graph, cắt graph theo thời điểm; mỗi forecast origin chỉ nhận nodes/edges/attributes đã có tại thời điểm đó.

Không có một thao tác split duy nhất phù hợp cho cả ba task. Hãy ghi rõ đối tượng được split và thông tin nào còn được phép nhìn thấy.

## 8. PyTorch Geometric: ví dụ node classification

Ví dụ dưới đây dùng GCN hai lớp để phân loại node. Giả sử data có:

- x: node features, shape [num_nodes, num_features].
- edge_index: graph connectivity.
- y: class ID theo node.
- train_mask, val_mask, test_mask: boolean masks.

~~~python
import torch
import torch.nn.functional as F
from torch_geometric.nn import GCNConv

class NodeGCN(torch.nn.Module):
    def __init__(self, in_channels, hidden_channels, num_classes):
        super().__init__()
        self.conv1 = GCNConv(in_channels, hidden_channels)
        self.conv2 = GCNConv(hidden_channels, num_classes)

    def forward(self, x, edge_index):
        x = self.conv1(x, edge_index).relu()
        x = F.dropout(x, p=0.5, training=self.training)
        return self.conv2(x, edge_index)

model = NodeGCN(
    in_channels=data.x.size(-1),
    hidden_channels=64,
    num_classes=num_classes,
)
optimizer = torch.optim.Adam(model.parameters(), lr=0.01, weight_decay=5e-4)

for epoch in range(1, 101):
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
        val_pred = logits[data.val_mask].argmax(dim=-1)
        val_acc = (
            val_pred == data.y[data.val_mask]
        ).float().mean().item()
~~~

Trong transductive protocol, data.edge_index có thể chứa graph structure của cả node train/validation/test, trong khi loss chỉ dùng train_mask. Với inductive protocol, phải xây graph/context phù hợp cho node mới và bảo đảm test graph/node không làm thay đổi preprocessing hoặc tham số đã fit.

Đoạn code chỉ minh họa một split mask; cần chọn checkpoint bằng validation metric và chỉ tính test metric sau khi đã khóa lựa chọn.

## 9. PyTorch Geometric: ví dụ link prediction

Một cách đơn giản là tạo node embeddings bằng GNN rồi chấm điểm cặp node bằng dot product:

\[
s(u,v)=\mathbf z_u^\top\mathbf z_v.
\]

~~~python
import torch
import torch.nn.functional as F
from torch_geometric.nn import GCNConv

class LinkEncoder(torch.nn.Module):
    def __init__(self, in_channels, hidden_channels):
        super().__init__()
        self.conv1 = GCNConv(in_channels, hidden_channels)
        self.conv2 = GCNConv(hidden_channels, hidden_channels)

    def forward(self, x, message_edge_index):
        x = self.conv1(x, message_edge_index).relu()
        return self.conv2(x, message_edge_index)

def edge_scores(z, edge_label_index):
    src, dst = edge_label_index
    return (z[src] * z[dst]).sum(dim=-1)

encoder = LinkEncoder(data.x.size(-1), 64)
optimizer = torch.optim.Adam(encoder.parameters(), lr=0.01)

# Các biến sau được tạo từ edge split theo protocol:
# train_message_edge_index: edges được phép dùng để message passing
# train_pos_edge_index: positive training pairs dùng làm labels
# train_neg_edge_index: sampled negative training pairs
for epoch in range(1, 101):
    encoder.train()
    optimizer.zero_grad()

    z = encoder(data.x, train_message_edge_index)
    pos_score = edge_scores(z, train_pos_edge_index)
    neg_score = edge_scores(z, train_neg_edge_index)

    scores = torch.cat([pos_score, neg_score])
    labels = torch.cat([
        torch.ones_like(pos_score),
        torch.zeros_like(neg_score),
    ])

    loss = F.binary_cross_entropy_with_logits(scores, labels)
    loss.backward()
    optimizer.step()
~~~

Điểm cốt lõi là encoder chỉ nhận train_message_edge_index đã loại bỏ các target edges theo protocol. Nếu đưa train positives vào message graph trong khi đồng thời yêu cầu mô hình dự đoán chính các cạnh đó, mô hình có thể học từ cạnh đáp án trực tiếp; một số phương pháp tự giám sát có thể có thiết kế khác, nhưng phải định nghĩa rõ nhiệm vụ và masking.

Khi đánh giá validation/test, dùng đúng message-passing graph và candidate edges dành cho split đó. Không tái sử dụng negative samples một cách vô thức giữa train và test; lưu candidate set để tái lập ranking.

## 10. PyTorch Geometric: ví dụ graph classification

Với graph classification, dùng GNN để tạo node embeddings rồi pooling theo batch graph:

~~~python
import torch
import torch.nn.functional as F
from torch_geometric.nn import GCNConv, global_mean_pool

class GraphGCN(torch.nn.Module):
    def __init__(self, in_channels, hidden_channels, num_classes):
        super().__init__()
        self.conv1 = GCNConv(in_channels, hidden_channels)
        self.conv2 = GCNConv(hidden_channels, hidden_channels)
        self.classifier = torch.nn.Linear(hidden_channels, num_classes)

    def forward(self, x, edge_index, batch):
        x = self.conv1(x, edge_index).relu()
        x = self.conv2(x, edge_index).relu()

        graph_embedding = global_mean_pool(x, batch)
        return self.classifier(graph_embedding)

# DataLoader của PyG gộp nhiều graph thành một batch rời nhau.
for batch in train_loader:
    model.train()
    optimizer.zero_grad()

    logits = model(batch.x, batch.edge_index, batch.batch)
    loss = F.cross_entropy(logits, batch.y.view(-1))

    loss.backward()
    optimizer.step()
~~~

Trong PyG, batch vector ánh xạ mỗi node về graph ID trong batch. Message passing không nối các graph riêng biệt nếu batch được tạo đúng cách; pooling dùng batch vector để tổng hợp node embeddings theo graph.

Ví dụ dùng mean pooling. Nếu nhãn phụ thuộc mạnh vào graph size, có thể thử sum pooling hoặc đưa số node/edge thành feature phù hợp. Cần giữ preprocessing nhất quán giữa train và inference.

## 11. Chọn metric và báo cáo kết quả

Metric phải phản ánh mục tiêu thực tế và cách tạo candidate/label.

| Task | Metric cơ bản | Khi cần bổ sung |
|---|---|---|
| Node classification | Accuracy, macro-F1 | Balanced accuracy, per-class recall, AUROC/PR-AUC |
| Binary link prediction | ROC-AUC, AP | MRR, Hits@K, Precision@K, candidate protocol |
| Graph classification | Accuracy, macro-F1 | AUROC/PR-AUC, calibration, group-wise metric |
| Graph regression | MAE, RMSE | \(R^2\), metric theo graph size/domain |

### 11.1. Class imbalance

Với node/graph classification, nếu một lớp chiếm đa số, accuracy có thể cao dù recall lớp hiếm thấp. Cần báo per-class support và macro-F1 hoặc balanced accuracy.

Với link prediction, số cặp không có cạnh thường lớn hơn rất nhiều số positive edges. Negative sampling tạo tỷ lệ positive/negative nhân tạo. ROC-AUC có thể không phản ánh precision ở candidate distribution thật; AP/PR-AUC và ranking metrics thường bổ sung thông tin.

### 11.2. Ranking protocol

Khi tính MRR hoặc Hits@K, cần mô tả:

- Mỗi positive được so với bao nhiêu negatives?
- Negative candidates là uniform, hard hay theo domain?
- Có lọc các edges đã biết khỏi candidate list không?
- Đánh giá một destination cho mỗi source hay ranking trên toàn graph?
- Với graph vô hướng, có tính hai hướng như hai query riêng không?

Kết quả MRR@K trên 100 negatives không tương đương kết quả trên toàn bộ node candidates. Cần ghi rõ candidate pool.

### 11.3. Repeated runs và độ bất định

GNN có thể nhạy với random seed, initialization, sampling và split. Nên chạy nhiều seeds khi ngân sách cho phép, báo mean và standard deviation hoặc confidence interval.

Nếu split theo node/edge nhưng các mẫu cùng thuộc graph lớn, việc bootstrap từng node/cạnh như quan sát độc lập có thể đánh giá thấp độ bất định. Cân nhắc bootstrap theo graph, source entity hoặc cluster phù hợp với mục tiêu generalization.

## 12. Bảng chọn task từ yêu cầu nghiệp vụ

| Câu hỏi nghiệp vụ | Task | Ví dụ output |
|---|---|---|
| Node này thuộc nhóm nào? | Node classification | Class probabilities cho từng node |
| Hai node này có quan hệ không? | Link prediction | Edge score hoặc xác suất |
| Node nào nên được kết nối với node hiện tại? | Link prediction/ranking | Top-K candidate nodes |
| Toàn graph thuộc loại nào? | Graph classification | Class probabilities cho mỗi graph |
| Graph có thuộc tính số nào? | Graph regression | Giá trị dự đoán cho graph |
| Mỗi node có vai trò nào và graph có thuộc nhóm nào? | Multi-task node + graph prediction | Node labels và graph label |

Một pipeline có thể huấn luyện nhiều task đồng thời. Khi đó cần xác định loss riêng:

\[
L_{\mathrm{total}}
=
\lambda_n L_{\mathrm{node}}
+
\lambda_e L_{\mathrm{link}}
+
\lambda_g L_{\mathrm{graph}},
\]

với \(\lambda_n,\lambda_e,\lambda_g\) là trọng số loss. Chỉ thêm một head không đủ để tạo multi-task learning đúng; labels, masks, split và evaluation của từng task vẫn phải tách bạch.

## 13. Quy trình thiết kế thí nghiệm

1. **Xác định đơn vị dự đoán:** node, edge/cặp node hay graph.
2. **Xác định target:** class, binary relation, ranking relevance hay giá trị liên tục.
3. **Xác định graph context:** node/edge nào được biết tại thời điểm dự đoán.
4. **Chọn protocol:** transductive, inductive, static hay temporal.
5. **Thiết kế split:** theo node, edge, graph, group hoặc thời gian.
6. **Kiểm tra leakage:** labels, target edges, reverse edges, duplicate graphs và preprocessing.
7. **Chọn baseline:** majority class, feature-only model, heuristic graph score hoặc simple GNN.
8. **Chọn metric:** theo class imbalance và candidate protocol.
9. **Huấn luyện và chọn checkpoint:** chỉ dùng train loss và validation metrics.
10. **Đánh giá cuối:** khóa test, báo support và nhiều seeds.
11. **Phân tích lỗi:** theo node degree, graph size, class, component, time hoặc domain.
12. **Lưu cấu hình:** split manifest, negative candidates, seed, graph preprocessing và model version.

### 13.1. Baseline cần thiết

- Node classification: majority class, MLP chỉ dùng node features, GCN/GAT.
- Link prediction: common neighbors, Adamic-Adar, preferential attachment, dot-product embeddings.
- Graph classification: majority class, graph statistics + MLP, simple GNN + pooling.

Nếu GNN không vượt baseline đơn giản, cần kiểm tra feature quality, graph construction, split và metric trước khi tăng độ sâu mô hình.

## 14. Những lỗi thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Nhầm node label với graph label | Output/loss sai đơn vị | Xác định rõ target gắn với node, edge hay graph. |
| Dùng node masks cho graph dataset | Chia một graph sai cấp | Split theo graph/group. |
| Để target edge trong message graph | Link prediction bị edge leakage | Tách supervision edges khỏi message-passing edges. |
| Chỉ xóa một hướng của cạnh vô hướng | Reverse edge vẫn tiết lộ target | Xóa cả hai hướng hoặc dùng split transform phù hợp. |
| Xem mọi non-edge là negative chắc chắn | False negatives trong graph incomplete | Dùng negative sampling và mô tả giả định. |
| Dùng negative dễ quá | Metric link prediction lạc quan | Thiết kế candidate set gần với deployment. |
| Gọi transductive là inductive vì ẩn test labels | Đánh giá sai khả năng node mới | Mô tả rõ graph structure của test có xuất hiện lúc train không. |
| Random split graph gần trùng | Test không độc lập | Group/scaffold/source split. |
| Dùng accuracy khi lớp lệch mạnh | Bỏ sót lớp hiếm | Macro-F1, balanced accuracy, PR-AUC và per-class support. |
| Chọn checkpoint theo test metric | Test leakage | Chọn trên validation, khóa test. |
| Không cố định candidate pool khi ranking | MRR/Hits@K khó so sánh | Lưu candidate sets và protocol. |
| Pooling không phù hợp graph size | Mất hoặc thiên lệch thông tin kích thước | So sánh sum/mean/attention pooling và kiểm tra theo size. |
| Bootstrap từng edge/node có tương quan | Confidence interval quá hẹp | Bootstrap theo graph/entity/group thích hợp. |

## 15. Bài tập tự luyện

**Bài 1 — Nhận diện task.** Một mạng xã hội cần (a) phân loại tài khoản đáng ngờ, (b) gợi ý hai tài khoản có thể kết nối, (c) phân loại toàn bộ cộng đồng theo mức độ hoạt động. Hãy ghép từng yêu cầu với node classification, link prediction hoặc graph classification và xác định đơn vị output.

**Bài 2 — Loss.** Một graph có 1.000 node, trong đó 200 node có label train. Node classifier tạo logits shape [1000, 4]. Nên tính cross-entropy trên toàn bộ logits hay chỉ trên train nodes? Giải thích.

**Bài 3 — Transductive/inductive.** Test node labels bị ẩn nhưng node features và edges của test nodes đã có trong graph lúc train. Đây là thiết lập nào? Nếu muốn đánh giá trên node mới chưa xuất hiện trong graph train, cần thay đổi gì?

**Bài 4 — Edge leakage.** Một link prediction model cần dự đoán cạnh vô hướng (u,v). Cạnh (u,v) bị xóa khỏi train graph nhưng (v,u) vẫn còn. Vì sao đây vẫn là leakage? Cần xử lý ra sao?

**Bài 5 — Negative sampling.** Vì sao cặp không có cạnh trong graph chưa chắc là negative thật? Nêu hai cách giảm false negatives và một rủi ro của hard negative sampling.

**Bài 6 — Graph classification split.** Một dataset gồm nhiều graph phân tử, nhiều graph có cùng scaffold. Nếu mục tiêu là dự đoán phân tử có scaffold mới, random split graph có thể gây vấn đề gì? Nên split thế nào?

**Bài 7 — Metric ranking.** ROC-AUC cao nhưng Precision@10 thấp trong link recommendation có thể xảy ra không? Giải thích vai trò candidate pool và negative sampling.

**Bài 8 — Thiết kế thí nghiệm.** Bạn xây dựng hệ thống dự đoán tương tác giữa protein. Hãy đề xuất graph context, edge split, negative sampling, metric và các kiểm tra leakage cần có trước khi báo cáo test.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. (a) Node classification, output class cho mỗi tài khoản/node; (b) link prediction, score cho cặp tài khoản/candidate edge; (c) graph classification nếu mỗi cộng đồng được biểu diễn thành một graph và cần một label cho cả graph.
2. Chỉ tính loss trên 200 train nodes có labels. Validation/test labels không được tham gia tối ưu; các node khác vẫn có thể cung cấp graph context trong transductive protocol nếu benchmark cho phép.
3. Đây là transductive node classification. Với inductive evaluation, giữ node test khỏi training graph/parameter fitting và chỉ cung cấp node mới cùng neighborhood hợp lệ ở inference.
4. Với graph vô hướng, hai hướng là cùng một quan hệ. Reverse edge còn trong message graph nên target vẫn lộ; cần bỏ cả cặp hai hướng khỏi message-passing edges.
5. Graph incomplete có thể chưa ghi nhận một positive relation. Có thể dùng temporal definition để xác định negative tại một mốc hoặc lọc known positives trên toàn dataset. Hard negatives gần positive giúp tăng độ khó nhưng có thể vô tình chọn false negatives hoặc tạo distribution quá khác triển khai.
6. Random split có thể đặt graph scaffold gần giống vào cả train/test, làm kết quả lạc quan. Dùng scaffold/group split để giữ scaffold trong một split.
7. Có. ROC-AUC đánh giá thứ tự positive so với negative ngẫu nhiên trên candidate distribution; Precision@10 phụ thuộc top candidates, tỷ lệ positive và độ khó candidate pool. Negative sampling quá dễ có thể làm ROC-AUC cao.
8. Dùng historical protein interaction graph làm context; tách held-out positive edges khỏi message-passing graph; bảo đảm reverse/duplicate edges cũng được loại; lấy negatives không trùng known positives theo protocol; báo ROC-AUC/AP và MRR/Hits@K trên candidate set cố định; split theo protein family hoặc thời gian nếu mục tiêu là protein/interaction mới; kiểm tra duplicate pairs, feature/degree leakage, target edge trong graph và candidate contamination.

</details>

## Ghi nhớ khi áp dụng

- **Node classification** dự đoán nhãn từng node; **link prediction** dự đoán quan hệ/cạnh giữa cặp node; **graph classification** dự đoán nhãn toàn graph.
- Xác định đơn vị dự đoán trước khi chọn output head, target tensor, loss và split.
- Message passing tổng hợp thông tin từ neighborhood; graph context được phép dùng phụ thuộc transductive/inductive và thời điểm triển khai.
- Trong link prediction, tách target edges khỏi message-passing graph; với graph vô hướng phải xử lý cả reverse edge.
- Negative sampling là giả định về candidate non-edges, không chứng minh mọi cặp không quan sát đều là negative thật.
- Node/graph classification cần metric nhạy với class imbalance; link prediction cần mô tả negative sampling và candidate pool khi báo ranking metrics.
- Graph classification phải split theo graph hoặc group nguồn; tránh graph trùng, subgraph liên quan hoặc cùng scaffold ở nhiều tập nếu mục tiêu yêu cầu generalization.
- Không dùng validation/test labels để train hoặc chọn model; giữ split manifest, seeds, graph preprocessing và candidate sets để tái lập.
- Kết luận về khả năng triển khai chỉ đáng tin khi split và graph context mô phỏng đúng thông tin thực sự có sẵn lúc dự đoán.
