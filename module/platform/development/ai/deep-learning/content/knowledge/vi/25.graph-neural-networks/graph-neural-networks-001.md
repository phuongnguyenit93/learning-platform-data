# Biểu diễn node, edge, thuộc tính và ma trận kề

Trong module **AI_DEEP_LEARNING**, mạng nơ-ron học từ ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị bằng cách biến dữ liệu thành biểu diễn số phù hợp với kiến trúc. Dữ liệu dạng bảng hoặc chuỗi thường có trục và thứ tự tương đối rõ ràng; dữ liệu đồ thị mô tả các thực thể cùng quan hệ giữa chúng. Một đồ thị có thể biểu diễn người dùng và quan hệ theo dõi, phân tử và liên kết hóa học, thiết bị và kết nối mạng, hoặc các trang web và liên kết giữa trang.

Một đồ thị được mô tả bởi tập **node** (đỉnh), tập **edge** (cạnh) và các thuộc tính gắn với node, edge hoặc toàn đồ thị. **Ma trận kề** ghi nhận cạnh nào nối cặp node nào; **edge list** lưu trực tiếp các cặp đầu-cuối. Trong học sâu, node features và edge attributes mang thông tin mô tả, còn cấu trúc cạnh xác định cách thông tin truyền giữa các thực thể. Cách mã hóa phải giữ đúng hướng cạnh, trọng số, loại quan hệ, định danh và quy ước chỉ số.

Bài học thuộc chương **Mạng đồ thị** trình bày các loại đồ thị, node/edge/graph attributes, adjacency matrix, degree matrix, incidence matrix, sparse edge list và cách tổ chức dữ liệu cho Graph Neural Networks (GNN). Các ví dụ NumPy, PyTorch và PyTorch Geometric minh họa cách tạo graph, kiểm tra shape, xây dựng batch nhiều đồ thị và biểu diễn graph dị thể. Mục tiêu là tạo đầu vào nhất quán, không làm mất ý nghĩa quan hệ và có thể mở rộng tới dữ liệu lớn.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích node, edge, graph và các thuộc tính gắn với từng cấp.
2. Phân biệt đồ thị có hướng, vô hướng, có trọng số, đa cạnh và đồ thị dị thể.
3. Xác định quy ước biểu diễn cạnh và hướng của ma trận kề.
4. Xây dựng adjacency matrix từ edge list và chuyển ngược lại.
5. Giải thích degree, in-degree, out-degree và degree matrix.
6. Mô tả incidence matrix và graph Laplacian ở mức cơ bản.
7. Phân biệt dense adjacency với sparse edge list/COO/CSR.
8. Biểu diễn node features, edge attributes và graph-level attributes bằng tensor.
9. Xử lý categorical, numerical, missing và normalized features.
10. Hiểu self-loops, duplicate edges, isolated nodes và parallel edges.
11. Tổ chức nhiều đồ thị có số node/edge khác nhau thành mini-batch.
12. Nhận biết cách PyTorch Geometric lưu graph bằng edge_index.
13. Biểu diễn heterogeneous graphs với node types và relation types.
14. Chuẩn bị graph data cho node-level, edge-level và graph-level tasks.
15. Tránh leakage khi chia dữ liệu đồ thị và xây dựng đặc trưng cấu trúc.
16. Kiểm tra tính đúng đắn của graph representation trước khi huấn luyện GNN.

## 2. Đồ thị là gì?

Một đồ thị thường được ký hiệu:

\[
G=(V,E),
\]

trong đó V là tập node (đỉnh) và E là tập edge (cạnh) nối các node.

Ví dụ mạng xã hội có node là tài khoản và edge là quan hệ theo dõi. Mạng có thể mô tả ai theo dõi ai, thời điểm quan hệ được tạo và loại tương tác.

### 2.1. Node

Node đại diện cho một thực thể có thể được mô hình hóa riêng:

- Người dùng trong mạng xã hội.
- Tài khoản ngân hàng trong mạng giao dịch.
- Nguyên tử trong phân tử.
- Máy chủ hoặc router trong mạng máy tính.
- Sản phẩm trong hệ thống thương mại.
- Tài liệu hoặc trang web trong mạng liên kết.

Mỗi node có định danh để phân biệt với node khác. Định danh thường được ánh xạ thành số nguyên liên tiếp từ 0 đến N-1 để làm chỉ số tensor. ID nội bộ này không nhất thiết có ý nghĩa ngữ nghĩa.

### 2.2. Edge

Edge mô tả quan hệ giữa hai node. Một cạnh có thể mang:
- Node nguồn (source).
- Node đích (destination).
- Hướng.
- Trọng số.
- Loại quan hệ.
- Timestamp hoặc khoảng thời gian.
- Thuộc tính của quan hệ.

Ví dụ trong mạng giao dịch, cạnh từ tài khoản A đến tài khoản B có thể mang số tiền, thời điểm và loại giao dịch. Đảo chiều cạnh có thể làm thay đổi ý nghĩa.

### 2.3. Graph-level information

Ngoài node và edge, toàn đồ thị có thể có thuộc tính chung như loại phân tử, thời điểm snapshot, domain/nguồn thu thập, nhãn graph classification hoặc metadata về điều kiện thí nghiệm. Không phải bài toán nào cũng có graph-level feature. Nếu có, cần lưu riêng và không lặp lại tùy tiện vào từng node.

## 3. Các loại đồ thị

### 3.1. Đồ thị vô hướng

Trong đồ thị vô hướng, quan hệ giữa u và v không có chiều:

\[
(u,v)=(v,u).
\]

Ví dụ cạnh biểu diễn hai người là bạn bè trong một mạng quan hệ đối xứng. Ma trận kề của đồ thị vô hướng thường đối xứng:

\[
A_{uv}=A_{vu}.
\]

### 3.2. Đồ thị có hướng

Trong đồ thị có hướng, cạnh u → v khác với v → u. Ví dụ người dùng A theo dõi B không có nghĩa B theo dõi A; trang web A liên kết đến B không có nghĩa B liên kết đến A; tài khoản A chuyển tiền cho B không đồng nghĩa B chuyển tiền cho A.

Ma trận kề có hướng nói chung không đối xứng. Khi chuyển sang edge list, thứ tự source/destination phải được giữ nguyên.

### 3.3. Đồ thị có trọng số

Mỗi cạnh có trọng số w_uv thể hiện cường độ, khoảng cách, số lần tương tác hoặc giá trị quan hệ. Ý nghĩa của trọng số phụ thuộc domain: trọng số lớn có thể là kết nối mạnh, nhưng cũng có thể là khoảng cách xa hoặc chi phí cao.

Không được mặc định cạnh trọng số lớn luôn có nghĩa là quan hệ gần hơn. GNN và thuật toán graph phải hiểu quy ước trọng số.

### 3.4. Đa đồ thị và parallel edges

Multigraph cho phép nhiều cạnh giữa cùng một cặp node. Ví dụ hai tài khoản có thể giao dịch nhiều lần; mỗi giao dịch có số tiền và timestamp riêng.

Nếu cộng tất cả cạnh thành một adjacency value, ta có thể mất danh tính và thuộc tính từng giao dịch. Edge list với một hàng cho mỗi sự kiện thường phù hợp hơn khi các cạnh song song có ý nghĩa riêng.

### 3.5. Đồ thị dị thể

Heterogeneous graph có nhiều loại node và/hoặc edge. Ví dụ hệ thống thương mại có node user, product, category; edge user-purchases-product, product-belongs-to-category và user-follows-user.

Mỗi loại node có thể có feature schema khác nhau; mỗi relation type có ý nghĩa và hướng riêng. Không nên gộp mọi quan hệ thành một cạnh vô danh nếu loại quan hệ ảnh hưởng tác vụ.

## 4. Quy ước node ID và edge direction

Giả sử graph có 4 node, ID là 0, 1, 2, 3. Ta lưu mapping từ ID gốc sang chỉ số tensor:

| Original ID | Internal index |
|---|---:|
| user_17 | 0 |
| user_42 | 1 |
| user_91 | 2 |
| user_105 | 3 |

Mapping này phải được lưu cùng graph data/checkpoint để suy luận có thể diễn giải output trở lại ID gốc.

### 4.1. Quy ước source và destination

Trong bài học này, một edge list có hướng được ghi theo thứ tự (source, destination). Với PyTorch Geometric, tensor edge_index có hai hàng:
- edge_index[0]: source node indices.
- edge_index[1]: destination node indices.

Một số thư viện hoặc định dạng ma trận dùng quy ước khác. Khi chuyển dữ liệu, hãy kiểm tra bằng một graph nhỏ mà ta biết chính xác hướng cạnh.

### 4.2. Node indices phải nằm trong miền hợp lệ

Với N node, mọi chỉ số cạnh phải thỏa:

\[
0\le source,destination<N.
\]

Node không có cạnh vẫn phải được giữ trong node table nếu nó thuộc graph. Nếu chỉ suy ra node count từ max(edge_index)+1, isolated nodes cuối danh sách có thể bị mất. Nên lưu num_nodes rõ ràng hoặc có node feature matrix xác định N.

## 5. Ma trận kề (adjacency matrix)

Adjacency matrix A ghi nhận quan hệ giữa các cặp node. Với N node:

\[
A\in\mathbb R^{N\times N}.
\]

Theo quy ước hàng là source, cột là destination:

\[
A_{ij}=
\begin{cases}
1,&\text{nếu có cạnh }i\rightarrow j,\\
0,&\text{nếu không có cạnh.}
\end{cases}
\]

Với đồ thị có trọng số, A_ij có thể chứa trọng số cạnh thay vì 1.

### 5.1. Ví dụ đồ thị có hướng

Xét ba node 0, 1, 2 với cạnh:

\[
E=\{0\rightarrow1,\;1\rightarrow2,\;2\rightarrow0\}.
\]

Adjacency matrix theo quy ước hàng-source:

\[
A=
\begin{bmatrix}
0&1&0\\
0&0&1\\
1&0&0
\end{bmatrix}.
\]

Hàng 0 có giá trị 1 ở cột 1 vì có cạnh 0 → 1. Ma trận không đối xứng vì graph có hướng.

### 5.2. Ví dụ đồ thị vô hướng

Nếu quan hệ là vô hướng với cạnh {0,1} và {1,2}, ta lưu cả hai chiều trong ma trận:

\[
A=
\begin{bmatrix}
0&1&0\\
1&0&1\\
0&1&0
\end{bmatrix}.
\]

Ma trận đối xứng. Trong edge list dạng message passing, một cạnh vô hướng thường được mở rộng thành hai directed edges u → v và v → u, trừ khi thư viện/operator xử lý cạnh vô hướng theo quy ước riêng.

### 5.3. Weighted adjacency

Ví dụ cạnh 0 → 1 có trọng số 2, cạnh 0 → 2 có trọng số 0.5:

\[
A=
\begin{bmatrix}
0&2&0.5\\
0&0&0\\
0&0&0
\end{bmatrix}.
\]

Cần định nghĩa rõ trọng số là similarity, frequency, distance hay cost. Với distance, đôi khi cần biến đổi thành affinity trước khi dùng operator giả định trọng số lớn là liên kết mạnh.

## 6. Tạo adjacency matrix từ edge list

```python
import numpy as np

num_nodes = 3
edges = [
    (0, 1),
    (1, 2),
    (2, 0),
]

adj = np.zeros((num_nodes, num_nodes), dtype=np.float32)

for src, dst in edges:
    adj[src, dst] = 1.0

print(adj)
```

Đoạn code tạo adjacency cho graph có hướng. Với graph vô hướng, có thể gán cả hai chiều:

```python
adj_undirected = np.zeros((num_nodes, num_nodes), dtype=np.float32)

for u, v in [(0, 1), (1, 2)]:
    adj_undirected[u, v] = 1.0
    adj_undirected[v, u] = 1.0
```

### 6.1. Duplicate edges

Nếu edge list chứa cùng một cặp nhiều lần, phép gán 1.0 sẽ ghi đè và làm mất số lần xuất hiện. Có thể dùng cộng dồn nếu ý nghĩa là count/weight sum:

```python
adj_counts = np.zeros((num_nodes, num_nodes), dtype=np.float32)

for src, dst in [(0, 1), (0, 1), (1, 2)]:
    adj_counts[src, dst] += 1.0
```

Nếu mỗi cạnh là một giao dịch độc lập, cộng dồn có thể không đủ vì còn cần amount, time và transaction type. Khi đó hãy giữ từng edge record.

## 7. Degree, in-degree và out-degree

Degree mô tả số cạnh kết nối với node. Với đồ thị vô hướng không trọng số:

\[
d_i=\sum_j A_{ij}.
\]

Với đồ thị có hướng và quy ước hàng là source:

\[
d_i^{out}=\sum_j A_{ij},
\qquad
d_i^{in}=\sum_j A_{ji}.
\]

Với weighted graph, tổng trọng số cạnh có thể được gọi là weighted degree/strength.

### 7.1. Degree matrix

Degree matrix D là ma trận đường chéo:

\[
D_{ii}=d_i,\qquad D_{ij}=0\;(i\ne j).
\]

Với graph vô hướng, degree vector là tổng theo hàng hoặc cột vì A đối xứng. Với directed graph, cần chọn in-degree hay out-degree theo phép toán.

### 7.2. Isolated nodes

Node không có cạnh có degree bằng 0. Khi chuẩn hóa theo D^{-1} hoặc D^{-1/2}, node degree 0 gây chia cho 0. Cần xử lý bằng epsilon, quy ước inverse degree bằng 0 hoặc thêm self-loop tùy kiến trúc.

Không xóa isolated nodes một cách tự động: node đó vẫn có thể có feature và nhãn hữu ích cho node classification.

## 8. Incidence matrix và graph Laplacian

Adjacency matrix mô tả kết nối giữa cặp node. Incidence matrix mô tả quan hệ giữa node và edge. Với graph có N node và M cạnh, incidence matrix thường có shape:

\[
B\in\mathbb R^{N\times M}.
\]

Với một hướng quy ước tùy ý cho mỗi cạnh vô hướng, cột của B có -1 ở node nguồn và +1 ở node đích, các vị trí còn lại bằng 0.

### 8.1. Graph Laplacian

Với đồ thị vô hướng có trọng số không âm:

\[
L=D-A.
\]

Laplacian mã hóa cấu trúc kết nối và được dùng trong spectral graph methods, clustering và một số GNN.

Normalized symmetric Laplacian thường được định nghĩa:

\[
L_{sym}=I-D^{-1/2}AD^{-1/2}.
\]

Với node degree 0, cần quy ước phần tử inverse degree tương ứng bằng 0 hoặc xử lý isolated nodes rõ ràng. Công thức Laplacian chuẩn trên đây dành cho graph vô hướng; directed graph có nhiều định nghĩa khác nhau.

## 9. Dense adjacency và sparse graph representation

Dense adjacency lưu N × N phần tử, kể cả phần lớn số 0. Với graph thưa, số cạnh E thường nhỏ hơn rất nhiều so với N².

| Biểu diễn | Nội dung | Ưu điểm | Hạn chế |
|---|---|---|---|
| Dense adjacency | Ma trận N × N | Dễ hình dung, thuận tiện với graph nhỏ | Tốn bộ nhớ O(N²) |
| Edge list | Danh sách source/destination | Bộ nhớ theo số cạnh, dễ giữ hướng | Cần gather/scatter khi message passing |
| COO sparse | Tọa độ hàng/cột và giá trị | Dễ tạo từ edge list | Có thể chứa duplicate coordinates tùy thao tác |
| CSR sparse | Row pointers, column indices, values | Hiệu quả cho một số phép toán theo hàng | Khó cập nhật cấu trúc động hơn |
| Incidence matrix | Node-edge relation | Hữu ích cho một số phép toán graph | Có thể lớn nếu lưu dense |

Với graph thưa, edge list/COO thường tiết kiệm hơn adjacency dense. Nếu N rất lớn, ma trận dense có thể không thể lưu trong memory.

### 9.1. Chi phí bộ nhớ

Dense adjacency có số phần tử N². Edge list cơ bản cần khoảng 2E chỉ số; nếu có edge weights/features thì lưu thêm E hoặc E × D giá trị.

Nếu graph rất dày, sparse representation không nhất thiết tiết kiệm hơn dense ở mọi thao tác. Hãy chọn theo mật độ, operator và thư viện.

## 10. Edge list và COO format

Edge list có thể lưu thành tensor shape (2,E):

\[
edge\_index=
\begin{bmatrix}
src_1&src_2&\cdots&src_E\\
dst_1&dst_2&\cdots&dst_E
\end{bmatrix}.
\]

Ví dụ:

```python
import torch

edge_index = torch.tensor(
    [
        [0, 1, 2],
        [1, 2, 0],
    ],
    dtype=torch.long,
)

print(edge_index.shape)  # (2, 3)
```

Mỗi cột là một cạnh. Cột thứ nhất mô tả 0 → 1, cột thứ hai 1 → 2 và cột thứ ba 2 → 0.

### 10.1. Edge attributes phải cùng thứ tự

Nếu mỗi cạnh có feature vector, edge_attr có shape:

\[
edge\_attr\in\mathbb R^{E\times D_e}.
\]

Hàng i của edge_attr phải ứng với cột i của edge_index. Nếu sort, filter hoặc coalesce edge_index, phải áp dụng cùng permutation/aggregation lên edge_attr.

Sai alignment có thể không gây lỗi shape nhưng khiến model gắn thuộc tính của một cạnh cho cạnh khác.

## 11. Node features

Node feature matrix thường ký hiệu:

\[
X\in\mathbb R^{N\times F},
\]

trong đó N là số node và F là số feature mỗi node.

Ví dụ với mạng người dùng, feature có thể gồm tuổi hoặc nhóm tuổi, số lần đăng nhập, số sản phẩm đã mua, tần suất hoạt động, vector biểu diễn văn bản hồ sơ và loại tài khoản. Mỗi hàng X_i mô tả node i. Hàng phải theo đúng thứ tự node ID nội bộ.

### 11.1. Numerical features

Các feature số có thể có thang đo rất khác nhau. Ví dụ tuổi trong khoảng hàng chục, số giao dịch có thể hàng nghìn và doanh thu có thể hàng triệu.

Có thể chuẩn hóa theo thống kê train:

\[
x'=\frac{x-\mu_{train}}{\sigma_{train}+\epsilon}.
\]

Không tính mean/std trên toàn bộ dữ liệu nếu validation/test được tách riêng và mục tiêu là đánh giá generalization. Với feature lệch mạnh, log transform hoặc robust scaling có thể phù hợp hơn.

### 11.2. Categorical features

Các thuộc tính như quốc gia, loại thiết bị hoặc ngành hàng cần được mã hóa bằng integer category IDs kết hợp embedding lookup, one-hot cho cardinality nhỏ, multi-hot cho nhiều nhãn, hoặc hashing/vocabulary mapping cho cardinality lớn.

Integer ID không tự mang ý nghĩa thứ tự. Không đưa category ID vào như một số liên tục nếu không có lý do.

### 11.3. Missing node features

Khi feature thiếu, có thể điền giá trị theo thống kê train, thêm missing indicator, dùng embedding riêng cho category missing, dùng learned mask/token hoặc thiết kế model xử lý feature không đầy đủ.

Không dùng giá trị 0 để biểu thị missing nếu 0 cũng là giá trị hợp lệ mà không có mask/indicator.

## 12. Edge attributes

Edge attributes mô tả quan hệ, không phải node. Ví dụ:
- Giao dịch: amount, timestamp, currency, transaction type.
- Mạng xã hội: interaction count, relation age, interaction type.
- Phân tử: bond type, bond order, aromatic flag.
- Mạng máy tính: bandwidth, latency, protocol.
- Knowledge graph: relation type, confidence, temporal validity.

Tensor edge attributes thường có shape (E, D_e). Mỗi hàng phải tương ứng đúng cạnh ở cột cùng vị trí trong edge_index.

### 12.1. Edge weight và edge feature khác nhau

Một scalar weight có thể được dùng trực tiếp để điều chỉnh message aggregation. Edge feature vector có thể chứa nhiều thuộc tính cần đưa qua một neural network trước khi tạo message.

Không phải GNN nào cũng tự động dùng edge_attr. Nếu model operator không nhận edge features, chỉ lưu tensor edge_attr không làm chúng ảnh hưởng kết quả.

### 12.2. Edge type

Với nhiều loại quan hệ, có thể dùng relation ID, one-hot relation type hoặc embedding cho relation. Heterogeneous GNN thường có operator riêng theo relation type hoặc schema.

Nếu edge type mang ý nghĩa quan trọng, gộp thành một adjacency nhị phân sẽ làm mất thông tin.

## 13. Graph-level features và labels

Graph-level features mô tả toàn bộ graph, có thể ký hiệu g. Trong graph classification, mỗi graph có nhãn y_G:

\[
G\mapsto y_G.
\]

Ví dụ dự đoán một phân tử có độc tính hay không, phân loại cấu trúc mạng là bình thường hay bất thường, hoặc dự đoán một đồ thị tương tác thuộc nhóm nào.

Graph-level feature có thể gồm nguồn dữ liệu, điều kiện thí nghiệm hoặc metadata. Cần tránh đưa vào feature những thông tin chỉ có sau thời điểm cần dự đoán.

## 14. Self-loops và duplicate edges

Self-loop là cạnh từ node đến chính nó:

\[
(i,i).
\]

Một số GNN thêm self-loop để node nhận thông tin từ chính feature của nó trong message passing. Một số operator đã tự thêm self-loop; nếu thêm hai lần, kết quả có thể thay đổi.

### 14.1. Có nên giữ self-loop trong dữ liệu gốc?

Điều đó phụ thuộc domain. Trong mạng giao dịch, giao dịch một tài khoản với chính nó có thể có ý nghĩa hoặc là dữ liệu lỗi. Trong molecular graph, self-loop có thể là thành phần kỹ thuật của GNN chứ không phải bond hóa học.

Cần phân biệt self-loop có trong dữ liệu gốc với self-loop được thêm bởi kiến trúc.

### 14.2. Duplicate edges

Duplicate edges có thể là lỗi ingestion cần deduplicate, nhiều sự kiện thực sự giữa cùng node pair hoặc cạnh song song trong multigraph.

Nếu deduplicate, cần xác định cách gộp edge attributes: sum, mean, max, giữ sự kiện mới nhất hoặc giữ tất cả. Không tự chọn phép gộp mà không xét ý nghĩa dữ liệu.

## 15. Tổ chức graph tensor cho GNN

Một graph phổ biến có các tensor:

| Thành phần | Ký hiệu | Shape thường gặp | Ý nghĩa |
|---|---|---|---|
| Node features | x / X | (N, F) | Đặc trưng từng node |
| Edge indices | edge_index | (2, E) | Source và destination |
| Edge attributes | edge_attr | (E, D_e) | Đặc trưng từng cạnh |
| Node labels | y_node | (N,) hoặc (N,C) | Nhãn node |
| Edge labels | y_edge | (E,) hoặc (E,C) | Nhãn cạnh |
| Graph labels | y_graph | (1,) hoặc (B,) | Nhãn toàn graph |
| Graph metadata | g | tùy thiết kế | Thuộc tính cấp graph |

Các shape trên là quy ước thường gặp; API và task có thể yêu cầu layout khác. Điều quan trọng là mọi tensor dùng cùng node/edge ordering.

### 15.1. Graph không có node features

Nếu node chỉ có ID, có thể dùng degree/in-degree/out-degree, structural features, positional/structural encodings, learnable node embeddings trong transductive setting hoặc feature từ dữ liệu ngoài nếu hợp lệ.

Learnable embedding theo node ID có thể không tổng quát hóa sang node mới nếu model không có cơ chế tạo representation cho unseen nodes.

### 15.2. Graph không có edge attributes

Có thể chỉ dùng cấu trúc cạnh. Không cần tạo edge_attr giả nếu operator không yêu cầu. Nếu thêm scalar weight mặc định 1, phải phân biệt nó với feature đo được từ dữ liệu.

## 16. Từ graph representation đến message passing

GNN thường cập nhật node representation bằng cách tổng hợp thông tin từ neighbor nodes. Một dạng message passing tổng quát:

\[
m_{u\rightarrow v}^{(l)}
=\phi^{(l)}(h_u^{(l)},h_v^{(l)},e_{uv}),
\]

\[
h_v^{(l+1)}
=\psi^{(l)}
\left(
h_v^{(l)},
\operatorname{AGG}_{u\in\mathcal N(v)}
m_{u\rightarrow v}^{(l)}
\right).
\]

Trong đó h_v là representation của node v tại layer l, e_uv là edge feature nếu có, AGG là phép tổng hợp như sum/mean/max, phi tạo message và psi cập nhật node state.

Adjacency/edge_index xác định neighbor set; node/edge features cung cấp nội dung cho message. Nếu edge direction bị đảo, thông tin sẽ truyền sai hướng.

### 16.1. Neighborhood và receptive field

Sau một layer message passing, node thường nhận thông tin từ 1-hop neighbors. Sau k layers, representation có thể phụ thuộc k-hop neighborhood, tùy kiến trúc và sampling.

Nếu graph có hub degree rất lớn, aggregation có thể tốn kém hoặc bị chi phối bởi hub. Sampling, normalization và edge weighting có thể được dùng tùy bài toán.

### 16.2. Adjacency normalization

Một dạng normalized adjacency thường gặp cho graph vô hướng là:

\[
\hat A=A+I,
\qquad
\hat D_{ii}=\sum_j\hat A_{ij},
\]

\[
\tilde A=\hat D^{-1/2}\hat A\hat D^{-1/2}.
\]

I thêm self-loops. Chuẩn hóa giúp kiểm soát scale khi tổng hợp neighbor features. Đây là một quy ước phổ biến trong GCN; các kiến trúc khác có thể dùng normalization khác. Với directed graph cần xác định cách chuẩn hóa theo in/out degree và operator.

## 17. Graph batching: nhiều graph trong một mini-batch

Các graph có thể có số node và edge khác nhau. Không thể đơn giản stack node feature matrices nếu N khác nhau.

Một cách phổ biến là tạo **disjoint union**: nối node tables của các graph và dịch edge indices của graph sau theo offset. Không tạo cạnh nối giữa các graph. Tensor batch đánh dấu node thuộc graph nào.

```mermaid
flowchart TD
    A["Graph A: 3 nodes"] --> C["Disjoint union batch"]
    B["Graph B: 2 nodes"] --> C
    C --> D["5 nodes, separate edge groups"]
    C --> E["batch vector: 0,0,0,1,1"]
```

### 17.1. Block diagonal adjacency

Nếu biểu diễn bằng adjacency dense, batch có thể tương ứng block diagonal matrix:

\[
A_{batch}=
\begin{bmatrix}
A_1&0\\
0&A_2
\end{bmatrix}.
\]

Các block ngoài đường chéo bằng 0 vì không có cạnh giữa graph A và graph B. Trong sparse edge representation, chỉ cần nối edge lists sau khi offset node indices.

### 17.2. Batch vector

Batch vector có shape (N_total,), mỗi phần tử là graph index của node tương ứng. Nó giúp graph pooling biết node nào thuộc graph nào.

Không trộn graph IDs hoặc quên offset edge_index khi tự viết collate function. Lỗi này có thể tạo cạnh giả giữa hai graph mà không gây lỗi shape.

## 18. PyTorch Geometric: Data object

PyTorch Geometric (PyG) cung cấp Data object cho graph đồng nhất. Ví dụ graph có ba node, ba directed edges, node features hai chiều và một scalar edge attribute cho mỗi cạnh:

```python
import torch
from torch_geometric.data import Data

x = torch.tensor(
    [
        [1.0, 0.2],
        [0.3, 1.0],
        [0.7, 0.4],
    ],
    dtype=torch.float,
)

edge_index = torch.tensor(
    [
        [0, 1, 2],
        [1, 2, 0],
    ],
    dtype=torch.long,
)

edge_attr = torch.tensor(
    [[0.5], [1.2], [0.8]],
    dtype=torch.float,
)

data = Data(
    x=x,
    edge_index=edge_index,
    edge_attr=edge_attr,
    num_nodes=3,
)

print(data)
print(data.x.shape)          # (3, 2)
print(data.edge_index.shape) # (2, 3)
print(data.edge_attr.shape)  # (3, 1)
```

num_nodes được khai báo rõ để giữ cả isolated nodes nếu có. Với graph không có x, việc suy ra số node từ edge_index có thể bỏ sót node cô lập có ID lớn nhất.

### 18.1. Kiểm tra graph

```python
def validate_graph(data):
    if data.edge_index.ndim != 2 or data.edge_index.shape[0] != 2:
        raise ValueError("edge_index phải có shape (2, E)")

    num_nodes = data.num_nodes
    if data.edge_index.numel() > 0:
        if int(data.edge_index.min()) < 0:
            raise ValueError("Node index âm")
        if int(data.edge_index.max()) >= num_nodes:
            raise ValueError("Node index vượt num_nodes")

    if data.x is not None and data.x.shape[0] != num_nodes:
        raise ValueError("Số hàng node features không khớp num_nodes")

    if data.edge_attr is not None:
        if data.edge_attr.shape[0] != data.edge_index.shape[1]:
            raise ValueError("edge_attr không khớp số cạnh")

    return True


assert validate_graph(data)
```

Đây là kiểm tra cơ bản. Pipeline thực tế nên kiểm tra dtype, finite values, label ranges, duplicate policy, relation types và alignment với original IDs.

## 19. Tạo graph vô hướng trong edge_index

Trong PyG, message passing thường dùng directed edge records. Để biểu diễn một cạnh vô hướng {u,v}, thường thêm cả u → v và v → u.

```python
def undirected_edge_index(edges):
    # edges: list of (u, v), không bao gồm self-loop
    directed = []
    for u, v in edges:
        directed.append((u, v))
        directed.append((v, u))

    return torch.tensor(directed, dtype=torch.long).t().contiguous()


edge_index = undirected_edge_index([(0, 1), (1, 2)])
print(edge_index)
```

Nếu dữ liệu đã chứa cả hai chiều, không thêm lần nữa nếu chưa deduplicate. Với edge attributes, khi tạo reverse edges cần xác định attribute có đối xứng hay phải biến đổi theo hướng. Ví dụ amount có thể giữ nguyên, còn flow direction hoặc signed feature có thể cần đổi dấu/đổi loại.

## 20. Batching graph bằng PyG DataLoader

PyG DataLoader tự tạo disjoint-union batch và cung cấp batch vector:

```python
from torch_geometric.data import Data
from torch_geometric.loader import DataLoader

graph_a = Data(
    x=torch.randn(3, 4),
    edge_index=torch.tensor([[0, 1], [1, 2]], dtype=torch.long),
    num_nodes=3,
    y=torch.tensor([0]),
)

graph_b = Data(
    x=torch.randn(2, 4),
    edge_index=torch.tensor([[0], [1]], dtype=torch.long),
    num_nodes=2,
    y=torch.tensor([1]),
)

loader = DataLoader(
    [graph_a, graph_b],
    batch_size=2,
    shuffle=True,
)

batch = next(iter(loader))

print(batch.x.shape)          # (5, 4)
print(batch.edge_index.shape) # (2, 3)
print(batch.batch)            # node-to-graph assignment
print(batch.ptr)              # graph boundaries in concatenated nodes
```

Trong ví dụ, edge indices của graph B được offset theo số node graph A. PyG không tạo cạnh nối hai graph. batch.batch cho biết graph ID của từng node; batch.ptr chỉ ranh giới node của từng graph trong tensor ghép.

### 20.1. Graph pooling

Với graph classification, cần tổng hợp node embeddings thành graph embedding. PyG có các global pooling operators như add, mean hoặc max pooling.

```python
from torch_geometric.nn import global_mean_pool

# node_embeddings: (total_nodes, hidden_dim)
# batch.batch: (total_nodes,)
graph_embeddings = global_mean_pool(
    node_embeddings,
    batch.batch,
)
```

Mean pooling làm vector ít phụ thuộc trực tiếp số node hơn sum pooling; sum pooling giữ tín hiệu quy mô; max pooling chọn phản hồi mạnh nhất theo từng chiều. Lựa chọn phải phù hợp nhãn và phân bố kích thước graph.

## 21. Heterogeneous graph với PyG

Heterogeneous graph lưu node types và edge types riêng. Một edge type thường được mô tả bằng bộ ba (source_type, relation_type, destination_type).

```python
import torch
from torch_geometric.data import HeteroData

data = HeteroData()

data["user"].x = torch.randn(4, 8)
data["product"].x = torch.randn(3, 5)

data["user", "purchases", "product"].edge_index = torch.tensor(
    [
        [0, 1, 2],
        [1, 0, 2],
    ],
    dtype=torch.long,
)

data["user", "follows", "user"].edge_index = torch.tensor(
    [
        [0, 2],
        [2, 3],
    ],
    dtype=torch.long,
)

print(data.node_types)
print(data.edge_types)
```

Node type user có 8 feature dimensions, product có 5. Quan hệ purchases đi từ user đến product; follows nối user với user. Schema lưu rõ loại node/edge và cho phép model dùng phép biến đổi riêng theo loại.

### 21.1. Type-specific feature spaces

Không nên ghép trực tiếp các feature có ý nghĩa khác nhau chỉ vì chúng cùng có dạng vector. Có thể dùng encoder riêng theo node type để ánh xạ về hidden dimension chung, sau đó message passing theo relation type.

### 21.2. Relation direction

Quan hệ purchases không tự động có cạnh product → user. Nếu model cần truyền message hai chiều, hãy tạo reverse relation rõ ràng, ví dụ rev_purchases, và xác định ý nghĩa của relation đó.

## 22. Temporal graphs và timestamped edges

Trong temporal graph, node/edge có thể xuất hiện hoặc thay đổi theo thời gian. Một edge event có thể gồm:

\[
(src,dst,timestamp,attributes).
\]

Không nên gộp mọi sự kiện thành một adjacency tĩnh nếu thời điểm và thứ tự sự kiện quan trọng. Ví dụ lịch sử giao dịch hoặc tương tác mạng xã hội cần biết cạnh xảy ra khi nào.

### 22.1. Snapshot graph và event graph

- Snapshot graph: cấu trúc tại một thời điểm hoặc một cửa sổ thời gian.
- Event graph: lưu từng sự kiện theo timestamp.
- Dynamic graph: node/edge/features thay đổi theo thời gian.

Nếu dự đoán tại thời điểm t, chỉ dùng dữ liệu đã có trước hoặc tại t theo quy ước. Dùng cạnh tương lai để xây adjacency cho train/test có thể gây temporal leakage.

## 23. Data split và graph leakage

Graph data có quan hệ phụ thuộc giữa node và edge, nên split cần theo đúng mục tiêu:

- **Transductive node split:** cấu trúc graph có thể được biết, nhưng chỉ một phần node labels dùng train.
- **Inductive node split:** node test hoặc subgraph test không xuất hiện trong train theo protocol.
- **Edge prediction split:** giữ một tập positive edges làm test; cần tránh để thông tin target edge lọt vào adjacency message passing.
- **Graph classification split:** chia theo graph, không để bản sao/biến thể cùng graph ở nhiều split.
- **Temporal split:** train dùng quá khứ, validation/test dùng tương lai.

### 23.1. Leakage qua target edges

Trong link prediction, nếu cạnh cần dự đoán vẫn còn trong edge_index của message passing, model có thể nhìn thấy đáp án trực tiếp. Cần loại target edges khỏi message-passing graph theo protocol, đồng thời xử lý reverse edges tương ứng.

### 23.2. Feature leakage

Feature tính từ toàn bộ graph hoặc toàn bộ timeline có thể chứa thông tin tương lai. Ví dụ degree tính sau khi thêm các cạnh test có thể tiết lộ cấu trúc tương lai. Tất cả preprocessing có dùng thông tin học được phải được fit theo train và áp dụng đúng quy tắc cho validation/test.

## 24. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Message truyền ngược hướng | Đảo source/destination | Vẽ graph nhỏ và kiểm tra edge_index |
| Mất isolated nodes | Suy num_nodes từ edge_index | Khai báo num_nodes hoặc kiểm tra x.shape[0] |
| Adjacency không đối xứng ngoài dự kiến | Graph vô hướng chỉ lưu một chiều | Kiểm tra quy ước và thêm reverse edges đúng cách |
| Edge attributes gắn sai cạnh | Sort/filter edge_index nhưng không đổi edge_attr | Kiểm tra alignment theo từng cột |
| Mất parallel edges | Chuyển multigraph sang adjacency nhị phân | Giữ edge records hoặc quy tắc aggregate có chủ đích |
| Degree sai | Nhầm in-degree/out-degree hoặc đếm duplicate | Kiểm tra orientation và duplicate policy |
| NaN khi normalize | Node degree bằng 0 | Xử lý isolated nodes và inverse degree |
| Batch tạo cạnh giữa graph | Offset edge_index sai | Kiểm tra graph IDs và disjoint union |
| Feature scale mất cân bằng | Chưa normalize numerical features | Fit scaler trên train và xem phân phối |
| Categorical ID bị hiểu như số liên tục | Dùng integer code trực tiếp | Dùng embedding/one-hot phù hợp |
| Model bỏ qua edge_attr | Operator không nhận edge features | Kiểm tra forward signature/message function |
| Link prediction score quá cao | Target edge hoặc reverse edge còn trong graph | Loại target edges khỏi message passing |
| Test performance lạc quan | Leakage qua node/graph/time split | Audit split theo entity, source và timestamp |
| Heterogeneous relation bị lẫn | Gộp edge types khác nghĩa | Kiểm tra schema và relation IDs |

## 25. Thiết kế thí nghiệm biểu diễn graph

Một thí nghiệm nên trả lời cách biểu diễn cấu trúc và thuộc tính ảnh hưởng đến tác vụ.

### 25.1. Câu hỏi nghiên cứu

- Node features có cải thiện so với chỉ dùng cấu trúc không?
- Edge attributes có đóng góp gì ngoài adjacency?
- Directed và undirected representation có tạo khác biệt không?
- Weighted edges có tốt hơn binary edges không?
- Self-loops ảnh hưởng node/graph prediction thế nào?
- Degree normalization có cải thiện ổn định không?
- Graph pooling sum/mean/max phù hợp hơn với graph classification?
- Heterogeneous relation types có cải thiện kết quả không?
- Temporal edge information có cần thiết không?

### 25.2. Ablation

Có thể so sánh:
1. Structure-only graph.
2. Node features với cấu trúc cạnh.
3. Node + edge attributes.
4. Binary adjacency so với weighted edges.
5. Directed so với symmetrized graph nếu domain cho phép.
6. Có/không self-loops.
7. Sum/mean/max graph pooling.
8. Homogeneous graph so với typed heterogeneous graph.

Chỉ thay đổi cách biểu diễn khi mục tiêu là cô lập đóng góp của nó. Nếu thay đồng thời feature, model depth và optimizer, khó xác định nguyên nhân cải thiện.

### 25.3. Metric

| Task | Metric gợi ý |
|---|---|
| Node classification | Accuracy, macro-F1, AUROC tùy imbalance |
| Edge/link prediction | ROC-AUC, Average Precision, Hits@K |
| Graph classification | Accuracy, macro-F1, AUROC |
| Regression | MAE, RMSE, R² nếu phù hợp |
| Scalability | Peak memory, edges/sec, nodes/sec, epoch time |
| Robustness | Metric theo degree, graph size, node/edge feature missingness |

Cần báo split protocol, số node/edge, graph density, feature dimensions, class distribution, seed và cách negative sampling cho link prediction.

## 26. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — Node và edge

Trong mạng xã hội, hãy xác định node, edge và hai thuộc tính có thể gắn với node hoặc edge.

<details>
<summary>Đáp án bài 1</summary>

Node có thể là tài khoản người dùng. Edge có thể là quan hệ follow từ tài khoản này tới tài khoản kia. Node attributes có thể gồm tuổi tài khoản hoặc số bài đăng; edge attributes có thể gồm timestamp follow hoặc loại quan hệ. Cần xác định follow là directed.

</details>

### Bài 2 — Adjacency matrix

Graph có hướng gồm các cạnh 0 → 1, 1 → 2 và 2 → 0. Viết adjacency matrix theo quy ước hàng là source, cột là destination.

<details>
<summary>Đáp án bài 2</summary>

\[
A=\begin{bmatrix}
0&1&0\\
0&0&1\\
1&0&0
\end{bmatrix}.
\]

Ma trận không đối xứng vì graph có hướng.

</details>

### Bài 3 — Degree

Với adjacency matrix ở bài 2, tính out-degree và in-degree của từng node.

<details>
<summary>Đáp án bài 3</summary>

Mỗi node có đúng một cạnh đi ra và một cạnh đi vào. Vì vậy out-degree = [1,1,1] và in-degree = [1,1,1]. Trong graph khác, hai vector này có thể khác nhau.

</details>

### Bài 4 — Edge index

Một graph có cạnh 0 → 2 và 2 → 1. Viết edge_index theo quy ước PyG.

<details>
<summary>Đáp án bài 4</summary>

\[
edge\_index=\begin{bmatrix}0&2\\2&1\end{bmatrix}.
\]

Hàng đầu là source indices [0,2], hàng thứ hai là destination indices [2,1].

</details>

### Bài 5 — Node feature shape

Graph có 12 node, mỗi node có 7 numerical features. Node feature matrix có shape nào? Hàng thứ 4 biểu diễn gì?

<details>
<summary>Đáp án bài 5</summary>

Shape là (12,7). Hàng thứ 4 theo zero-based indexing là vector feature của node có internal index 4. Cần mapping để biết original entity ID tương ứng.

</details>

### Bài 6 — Edge attribute alignment

Graph có E = 20 cạnh và mỗi cạnh có 3 thuộc tính. edge_attr có shape nào? Nếu sort edge_index theo source, cần làm gì với edge_attr?

<details>
<summary>Đáp án bài 6</summary>

edge_attr có shape (20,3). Phải áp dụng cùng permutation lên các hàng edge_attr để thuộc tính vẫn khớp với cạnh tương ứng.

</details>

### Bài 7 — Directed và undirected

Một quan hệ A follows B. Có nên tự động thêm B follows A không? Giải thích.

<details>
<summary>Đáp án bài 7</summary>

Không. Follow là quan hệ có hướng; B không nhất thiết theo dõi A. Chỉ thêm reverse edge nếu mô hình cần relation ngược được định nghĩa rõ và giữ đúng semantics.

</details>

### Bài 8 — Graph batching

Graph thứ nhất có 3 node, graph thứ hai có 2 node. Khi ghép disjoint union, edge indices của graph thứ hai cần được dịch bao nhiêu?

<details>
<summary>Đáp án bài 8</summary>

Dịch mọi node index của graph thứ hai thêm offset 3. Vì vậy node 0 và 1 của graph thứ hai trở thành node 3 và 4 trong batch. Không tạo cạnh giữa hai graph.

</details>

### Bài 9 — Link prediction leakage

Khi dự đoán cạnh u-v, vì sao phải loại cạnh u-v và có thể cả reverse edge v-u khỏi message-passing graph trong một số protocol?

<details>
<summary>Đáp án bài 9</summary>

Nếu target edge vẫn hiện diện trong graph đầu vào, model có thể quan sát trực tiếp quan hệ cần dự đoán. Với graph vô hướng được lưu thành hai directed edges, cần loại cả hai chiều tương ứng để tránh leakage.

</details>

### Bài 10 — Chọn graph representation

Một mạng giao dịch có nhiều giao dịch lặp giữa cùng cặp tài khoản, mỗi giao dịch có amount và timestamp. Vì sao adjacency nhị phân không đủ? Hãy đề xuất representation.

<details>
<summary>Gợi ý đáp án bài 10</summary>

Adjacency nhị phân chỉ cho biết có quan hệ, làm mất số lần giao dịch, amount và timestamp. Có thể lưu mỗi giao dịch thành một edge record trong multigraph với source, destination, edge attributes [amount, time features, transaction type], hoặc xây temporal event graph. Nếu tổng hợp giao dịch thành một cạnh, cần định nghĩa rõ aggregation và không làm mất thông tin quan trọng cho task.

</details>

## 27. Checklist trước khi huấn luyện GNN

- [ ] Đã định nghĩa node, edge và graph-level entities.
- [ ] Đã xác định graph có hướng/vô hướng, weighted/unweighted hay multigraph.
- [ ] Đã thống nhất source/destination convention.
- [ ] Đã lưu mapping original IDs sang internal node indices.
- [ ] Đã khai báo num_nodes để giữ isolated nodes.
- [ ] Đã kiểm tra edge_index nằm trong [0, num_nodes).
- [ ] Đã xác nhận node feature rows khớp node ordering.
- [ ] Đã xác nhận edge_attr rows khớp edge_index columns.
- [ ] Đã định nghĩa cách xử lý duplicate edges, self-loops và parallel edges.
- [ ] Đã chuẩn hóa numerical features chỉ từ train statistics.
- [ ] Đã mã hóa categorical và missing features đúng semantics.
- [ ] Đã chọn sparse/dense representation phù hợp quy mô graph.
- [ ] Đã kiểm tra graph batching không tạo cạnh giữa graph khác nhau.
- [ ] Đã định nghĩa relation schema nếu graph dị thể.
- [ ] Đã kiểm tra temporal constraints và tránh future information.
- [ ] Đã loại target edges khỏi message passing khi đánh giá link prediction.
- [ ] Đã lưu graph schema, ID mapping, feature config và split protocol.

## 28. Ghi nhớ cốt lõi

Đồ thị được mô tả bởi node và edge; node đại diện cho thực thể, edge mô tả quan hệ. Node features, edge attributes và graph-level features cung cấp nội dung số, còn adjacency matrix hoặc edge list xác định cấu trúc kết nối. Hướng cạnh, trọng số, loại quan hệ, duplicate edges và isolated nodes đều có thể làm thay đổi ý nghĩa graph.

Adjacency matrix dễ hiểu nhưng tốn O(N²) bộ nhớ khi graph lớn và thưa. Edge list/COO lưu trực tiếp source-destination pairs, phù hợp với message passing và sparse graph. Trong PyTorch Geometric, edge_index có shape (2,E), x có shape (N,F), edge_attr có shape (E,D_e); mọi tensor phải giữ đúng alignment theo node/edge ordering. Batch nhiều graph bằng disjoint union và batch vector, không tạo cạnh nối các graph độc lập.

Với **AI_DEEP_LEARNING**, hãy bắt đầu bằng schema graph rõ ràng, kiểm tra chỉ số và thuộc tính, chọn representation phù hợp và xác định protocol split theo node/edge/graph/time. Một GNN chỉ có thể học đúng nếu graph structure và feature tensors phản ánh chính xác quan hệ của dữ liệu; sai hướng cạnh, lệch edge attributes hoặc leakage qua target edges có thể làm kết quả sai dù code vẫn chạy.
