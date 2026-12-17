# Chọn danh sách kề, ma trận kề hoặc danh sách cạnh

Cùng một đồ thị có thể được lưu bằng danh sách kề, ma trận kề hoặc danh sách cạnh. Cách lưu không đổi quan hệ giữa các đỉnh, nhưng quyết định chi phí của thao tác như duyệt hàng xóm, kiểm tra một cặp đỉnh có cạnh hay sắp xếp toàn bộ cạnh theo trọng số.

Trong lập trình thi đấu, chọn sai biểu diễn có thể khiến một thuật toán đúng vượt thời gian hoặc bộ nhớ. Chẳng hạn, BFS trên đồ thị thưa có thể chạy O(n+m) với danh sách kề nhưng phải quét O(n²) ô nếu dùng ma trận. Ngược lại, một bài thường xuyên hỏi “u có nối trực tiếp với v không?” có thể được lợi từ việc đọc một ô ma trận.

Bài học xây ba biểu diễn trên cùng một ví dụ, phân tích thông tin mỗi biểu diễn giữ được, rồi đưa ra chương trình C++17 dùng danh sách kề và mã cạnh để tìm đường đi ít cạnh nhất. Mục tiêu là chọn cách lưu từ ràng buộc và thao tác của bài, thay vì dùng một mẫu cho mọi đồ thị.

## 1. Xác định đúng mô hình trước khi cấp phát

Gọi:

~~~text
n = số đỉnh
m = số cạnh của đồ thị
~~~

Cần làm rõ ít nhất các câu hỏi:

1. Đồ thị có hướng hay vô hướng?
2. Cạnh có trọng số hay không?
3. Có thể có nhiều cạnh giữa cùng một cặp đỉnh không?
4. Có khuyên, tức cạnh từ một đỉnh về chính nó, không?
5. Có đỉnh cô lập hoặc nhiều thành phần không?
6. Cần duyệt cạnh đi ra, cạnh đi vào, hay cả hai?
7. Cấu trúc cạnh giữ nguyên hay có thêm, xóa trong khi chạy?
8. Đầu vào đánh số đỉnh từ 0 hay từ 1?

Thông tin này quyết định ý nghĩa của dữ liệu lưu, không chỉ quyết định một nhánh if.

### 1.1. Có hướng và vô hướng

Cạnh có hướng u→v chỉ cho phép đi từ u đến v. Khi lưu danh sách kề đi ra:

~~~text
adj[u] có v
adj[v] không tự động có u
~~~

Cạnh vô hướng {u, v} cho phép đi theo cả hai chiều. Với danh sách kề thông thường, lưu hai bản ghi:

~~~text
adj[u] có v
adj[v] có u
~~~

Hai bản ghi này vẫn mô tả một cạnh vô hướng. Vì vậy, cần phân biệt:

~~~text
m = số cạnh logic trong đầu vào
số bản ghi kề = 2m, với quy ước lưu hai chiều
~~~

Đối với khuyên u–u, cách thêm cả hai chiều tạo hai bản ghi trong cùng adj[u]. Quy ước này phù hợp với việc một khuyên vô hướng đóng góp 2 vào bậc đỉnh.

### 1.2. Đỉnh cô lập vẫn thuộc đồ thị

Một đồ thị có n đỉnh không có nghĩa mọi đỉnh xuất hiện trong danh sách cạnh. Nếu đỉnh 7 không có cạnh, vẫn cần một vị trí cho nó trong mảng visited, distance hoặc adj.

Không suy n từ số nhãn khác nhau xuất hiện trên các cạnh khi đề đã cho tập đỉnh đầy đủ. Nếu m = 0, đồ thị vẫn có thể có rất nhiều đỉnh.

### 1.3. Đồ thị đơn và đa đồ thị

Trong đồ thị đơn, một cặp đỉnh không có nhiều cạnh cùng loại và thường không có khuyên theo định nghĩa của bài.

Trong đa đồ thị, hai cạnh cùng nối u và v vẫn là hai đối tượng. Chúng có thể:

- Có trọng số khác nhau.
- Có cùng trọng số nhưng mã khác nhau.
- Cần được đếm riêng.
- Có trạng thái dùng/chưa dùng khác nhau trong thuật toán.

Một ma trận boolean chỉ ghi “có ít nhất một cạnh” sẽ làm mất số lượng và danh tính các cạnh song song.

### 1.4. Đánh số và kiểu số

Bài học dùng chỉ số 0..n−1 bên trong chương trình. Nếu đầu vào dùng 1..n, chuyển đúng một lần lúc đọc:

~~~cpp
--u;
--v;
~~~

Khi in nhãn theo đầu vào, cộng lại 1. Không vừa giảm trong hàm đọc vừa giảm lần nữa trong hàm thêm cạnh.

Mã đỉnh thường dùng int nếu n vừa miền int. Trọng số, khoảng cách hoặc tổng trọng số có thể cần long long dù mã đỉnh vẫn dùng int.

Cấu trúc dữ liệu có thể lưu cạnh trọng số âm hoặc 0. Việc một thuật toán có xử lý được những trọng số ấy hay không là một câu hỏi riêng.

## 2. Một đồ thị dùng chung để so sánh

Xét đồ thị vô hướng, không trọng số, có 5 đỉnh và 4 cạnh:

~~~text
e0 = {0, 1}
e1 = {0, 3}
e2 = {1, 2}
e3 = {3, 2}
~~~

Sơ đồ:

~~~text
0 ----- 1
|       |
|       |
3 ----- 2       4
~~~

Đỉnh 4 cô lập. Đồ thị có chu trình 0–1–2–3–0.

Ta sẽ giữ nguyên đồ thị này khi viết ba biểu diễn. Thứ tự hàng xóm trong danh sách kề có thể khác mà vẫn mô tả cùng đồ thị; ở đây dùng thứ tự cạnh được thêm.

## 3. Danh sách kề: tập trung vào hàng xóm của từng đỉnh

Danh sách kề lưu một danh sách cho mỗi đỉnh:

~~~text
adj[u] = các đỉnh hoặc bản ghi cạnh đi ra từ u
~~~

Với đồ thị ví dụ:

~~~text
adj[0] = [1, 3]
adj[1] = [0, 2]
adj[2] = [1, 3]
adj[3] = [0, 2]
adj[4] = []
~~~

Danh sách rỗng của đỉnh 4 thể hiện đúng việc không có cạnh đi ra từ nó.

### 3.1. Cài đặt không trọng số

~~~cpp
vector<vector<int>> adj(n);

auto addDirectedEdge = [&](int u, int v) {
    adj[u].push_back(v);
};

auto addUndirectedEdge = [&](int u, int v) {
    adj[u].push_back(v);
    adj[v].push_back(u);
};
~~~

Chỉ chọn hàm phù hợp với loại đồ thị. Không thêm chiều ngược chỉ vì một thuật toán cần “đi lại”: làm vậy sẽ thay đổi đồ thị có hướng.

Duyệt các đỉnh kề:

~~~cpp
for (int v : adj[u]) {
    // Xu ly canh u -> v.
}
~~~

Nếu d(u) là số bản ghi trong adj[u], vòng lặp có chi phí O(d(u)).

“Danh sách kề” là tên biểu diễn, không bắt buộc dùng linked list. vector thường phù hợp cho đồ thị được dựng một lần rồi duyệt nhiều lần: dữ liệu trong mỗi danh sách nằm liên tiếp và vòng lặp gọn.

### 3.2. Trọng số và dữ liệu cạnh

Nếu mỗi bản ghi cần trọng số:

~~~cpp
struct WeightedArc {
    int to;
    long long weight;
};

vector<vector<WeightedArc>> adj(n);

adj[u].push_back({v, w});

if (!directed) {
    adj[v].push_back({u, w});
}
~~~

Duyệt:

~~~cpp
for (const auto& arc : adj[u]) {
    int v = arc.to;
    long long w = arc.weight;
    // Xu ly canh u -> v co trong so w.
}
~~~

Dùng const reference giúp tránh sao chép nếu bản ghi có nhiều trường. Với một bản ghi nhỏ, sao chép có thể không đáng kể, nhưng tham chiếu vẫn thể hiện rõ ý định chỉ đọc.

### 3.3. Khi cần mã cạnh

Chỉ lưu đỉnh đến không phân biệt được hai cạnh song song cùng nối u và v. Có thể thêm edgeId:

~~~cpp
struct Arc {
    int to;
    int edgeId;
};
~~~

Với cạnh vô hướng thứ id:

~~~cpp
adj[u].push_back({v, id});
adj[v].push_back({u, id});
~~~

Hai chiều dùng cùng id vì chúng thuộc một cạnh logic.

Mã cạnh hữu ích khi:

- Cần khôi phục chính xác các cạnh trên đường.
- Cần đánh dấu một cạnh đã dùng.
- Cần phân biệt cạnh về cha với một cạnh song song khác.
- Cần liên kết dữ liệu kề với danh sách trọng số hoặc thuộc tính cạnh.

Nếu giữ trọng số trong một mảng edges[id], bản ghi kề có thể chỉ cần to và edgeId. Nếu lưu trực tiếp trọng số trong từng bản ghi kề, việc truy cập đơn giản hơn nhưng dữ liệu trọng số của cạnh vô hướng xuất hiện hai lần. Chọn theo nhu cầu và bộ nhớ.

### 3.4. Thời gian và bộ nhớ

Với đồ thị có hướng:

~~~text
tổng d_out(u) = m
~~~

Với đồ thị vô hướng và quy ước lưu hai chiều, kể cả khuyên lưu hai lần:

~~~text
tổng d(u) = 2m
~~~

Do đó:

~~~text
bộ nhớ: O(n+m)
duyệt tất cả danh sách: O(n+m)
~~~

Thành phần n tính cả các danh sách rỗng và việc đi qua tập đỉnh.

Thêm bản ghi bằng push_back có chi phí khấu hao O(1), không có nghĩa mọi lần thêm riêng lẻ đều O(1) vì vector đôi khi phải cấp lại vùng nhớ. Nếu biết trước bậc, reserve có thể giảm số lần cấp phát.

Kiểm tra một cạnh u→v trong danh sách chưa sắp xếp cần tìm trong adj[u], tốn O(d_out(u)) trong trường hợp xấu nhất. Xóa bằng tìm rồi erase cũng có thể tốn O(d_out(u)) vì phải tìm và dịch phần tử.

[Open Data Structures: A Graph as a Collection of Lists](https://opendatastructures.org/ods-cpp/12_2_Graph_as_Collection_Li.html) đối chiếu chi phí duyệt hàng xóm, kiểm tra cạnh và bộ nhớ của biểu diễn này. Điểm mạnh của danh sách kề là công việc gắn với các cạnh thực sự tồn tại, đặc biệt trên đồ thị thưa.

### 3.5. Cạnh đi vào không tự có sẵn

Trong đồ thị có hướng, adj[u] thường là danh sách cạnh đi ra. Muốn duyệt mọi cạnh đi vào v mà chỉ có adj, có thể phải quét toàn bộ đồ thị.

Nếu bài thường xuyên cần cả hai hướng, dựng thêm:

~~~text
reverseAdj[v] chứa u cho mỗi cạnh u -> v
~~~

Cách này thêm O(n+m) dữ liệu và vẫn giữ tổng bộ nhớ cùng bậc O(n+m).

Dùng reverseAdj để duyệt đồ thị đảo không có nghĩa thêm ngược các cạnh vào adj gốc. Hai cấu trúc mô tả hai hướng duyệt khác nhau và phải dùng đúng chỗ.

## 4. Ma trận kề: truy cập trực tiếp theo cặp đỉnh

Ma trận boolean dùng n hàng và n cột:

~~~text
hasEdge[u][v] = 1 nếu có ít nhất một cạnh u -> v
hasEdge[u][v] = 0 nếu không có
~~~

Với đồ thị ví dụ:

| u \ v | 0 | 1 | 2 | 3 | 4 |
|---|---:|---:|---:|---:|---:|
| 0 | 0 | 1 | 0 | 1 | 0 |
| 1 | 1 | 0 | 1 | 0 | 0 |
| 2 | 0 | 1 | 0 | 1 | 0 |
| 3 | 1 | 0 | 1 | 0 | 0 |
| 4 | 0 | 0 | 0 | 0 | 0 |

Ma trận đối xứng vì đồ thị vô hướng. Đồ thị có hướng không yêu cầu đối xứng.

### 4.1. Cài đặt boolean rõ kích thước ô

~~~cpp
vector<vector<unsigned char>> hasEdge(
    n, vector<unsigned char>(n, 0)
);

hasEdge[u][v] = 1;

if (!directed) {
    hasEdge[v][u] = 1;
}
~~~

Kiểm tra cạnh:

~~~cpp
bool exists = hasEdge[u][v] != 0;
~~~

Thao tác đọc, gán hoặc xóa một ô tốn O(1). Nếu là đồ thị vô hướng, xóa cạnh phải sửa cả hai ô đối xứng.

Duyệt hàng xóm của u:

~~~cpp
for (int v = 0; v < n; ++v) {
    if (hasEdge[u][v]) {
        // Co canh u -> v.
    }
}
~~~

Vòng lặp vẫn xét n cột dù u chỉ có một hàng xóm.

### 4.2. Chi phí

Ma trận có n² ô:

~~~text
bộ nhớ: O(n²)
khởi tạo toàn bộ ma trận: O(n²)
kiểm tra một cặp: O(1)
duyệt hàng xóm một đỉnh: O(n)
quét toàn bộ quan hệ: O(n²)
~~~

Nếu duyệt đồ thị bằng BFS hoặc DFS và mỗi đỉnh được xử lý một lần, việc quét một hàng cho mỗi đỉnh tạo cận O(n²), thay vì O(n+m) của danh sách kề.

Ưu điểm truy cập cặp trực tiếp và chi phí quét hàng được trình bày trong [Open Data Structures: Representing a Graph by a Matrix](https://opendatastructures.org/ods-cpp/12_1_Representing_Graph_Mat.html). Ma trận thường đáng xét khi n đủ nhỏ, đồ thị dày hoặc thuật toán vốn thao tác trên các cặp đỉnh.

“Đồ thị dày” không xóa yêu cầu kiểm tra bộ nhớ. Một đồ thị dày nhưng n quá lớn vẫn có thể làm ma trận vượt giới hạn.

### 4.3. Không nhầm trọng số 0 với không có cạnh

Nếu dùng ma trận trọng số:

~~~text
weight[u][v] = trọng số cạnh
~~~

thì giá trị 0 có thể là một cạnh hợp lệ. Không dùng điều kiện:

~~~cpp
if (weight[u][v] != 0) {
    // ...
}
~~~

để kết luận có cạnh, trừ khi đề bảo đảm không bao giờ có trọng số 0 và quy ước ấy đã được xác định.

Hai cách thông dụng:

1. Giữ hasEdge riêng và chỉ đọc weight khi ô có cạnh.
2. Dùng một giá trị INF không thuộc miền trọng số để biểu diễn vắng cạnh, với ràng buộc và phép tính được kiểm soát.

Cách tách tồn tại và trọng số:

~~~cpp
vector<vector<unsigned char>> hasEdge(
    n, vector<unsigned char>(n, 0)
);
vector<vector<long long>> weight(
    n, vector<long long>(n, 0)
);

auto storeMinimumWeight = [&](int u, int v, long long w) {
    if (!hasEdge[u][v] || w < weight[u][v]) {
        weight[u][v] = w;
    }
    hasEdge[u][v] = 1;
};
~~~

Đoạn này có chủ đích giữ trọng số nhỏ nhất giữa hai đỉnh, không giữ mọi cạnh song song. Với cạnh vô hướng, gọi cho cả (u, v) và (v, u).

Giữ cạnh nhẹ nhất có thể phù hợp khi bài chỉ cần lựa chọn cạnh rẻ nhất trực tiếp cho một bài đường đi. Nó không bảo toàn số cạnh, mã cạnh hoặc các thuộc tính khác. Nếu bài đếm cách chọn cạnh hay yêu cầu truy vết từng cạnh, cần giữ thêm thông tin.

### 4.4. Đường chéo mang ý nghĩa nào?

Trong ma trận kề, ô [u][u] biểu diễn có khuyên hay không.

Trong một ma trận khoảng cách khởi tạo cho thuật toán đường đi, distance[u][u] thường bằng 0 vì có đường đi rỗng từ u đến chính u. Giá trị này không chứng minh đồ thị có khuyên trọng số 0.

Ma trận tồn tại cạnh và ma trận khoảng cách là hai đối tượng có ý nghĩa khác nhau. Khi có khuyên âm hoặc cạnh song song, quy tắc khởi tạo khoảng cách cũng phải theo đúng thuật toán đang dùng.

### 4.5. Đếm cạnh và bậc từ ma trận

Với đồ thị vô hướng đơn không có khuyên:

~~~text
tổng các ô 1 = 2m
bậc u = tổng hàng u
~~~

Nếu có khuyên, một ô đường chéo bằng 1 chỉ xuất hiện một lần trong hàng, trong khi khuyên đóng góp 2 vào bậc vô hướng. Công thức tổng hàng phải được điều chỉnh.

Nếu ma trận boolean đã gộp nhiều cạnh song song thành một ô 1, không thể khôi phục m hay bậc theo đa đồ thị gốc chỉ từ các ô ấy.

Có thể dùng ma trận số lượng để lưu số cạnh mỗi cặp, nhưng phải định nghĩa riêng cách lưu khuyên và cách tính bậc. Một ma trận số lượng vẫn chưa giữ trọng số hoặc mã của từng cạnh nếu chúng khác nhau.

## 5. Danh sách cạnh: tập trung vào từng cạnh

Danh sách cạnh lưu một bản ghi cho mỗi cạnh logic:

~~~cpp
struct Edge {
    int from;
    int to;
    long long weight;
};

vector<Edge> edges;
~~~

Với ví dụ không trọng số:

~~~text
edges = [(0, 1), (0, 3), (1, 2), (3, 2)]
~~~

Đối với cạnh vô hướng, cặp (u, v) ở đây chỉ là cách ghi hai đầu, không có nghĩa chỉ được đi từ u tới v.

### 5.1. Thao tác tự nhiên

Duyệt toàn bộ cạnh:

~~~cpp
for (const Edge& edge : edges) {
    int u = edge.from;
    int v = edge.to;
    long long w = edge.weight;
    // Xu ly canh.
}
~~~

Sắp xếp theo trọng số:

~~~cpp
sort(edges.begin(), edges.end(),
     [](const Edge& a, const Edge& b) {
    return a.weight < b.weight;
});
~~~

Danh sách cạnh phù hợp khi thuật toán thường xuyên làm việc với cả tập cạnh, chẳng hạn:

- Sắp cạnh để xét theo thứ tự trọng số trong Kruskal.
- Quét các cạnh để thực hiện các lượt nới lỏng trong Bellman–Ford.
- Lưu dữ liệu đầu vào trước khi xây thêm chỉ mục theo đỉnh.
- Giữ một nơi trung tâm cho trọng số và thuộc tính của từng cạnh.

Việc Bellman–Ford có thể dùng danh sách cạnh không có nghĩa đồ thị vô hướng chỉ cần nới lỏng một chiều. Nếu cần đi cả hai chiều, một lượt quét phải xét cả u→v và v→u hoặc dùng danh sách cung tương ứng.

### 5.2. Chi phí và hạn chế

Phần bản ghi cạnh tốn O(m). Nếu thuật toán cần mảng theo đỉnh, tổng dữ liệu thường là O(n+m).

Duyệt tất cả cạnh tốn O(m). Nhưng để tìm hàng xóm đi ra của một đỉnh u trong danh sách chưa có chỉ mục, cần quét các cạnh và chọn những cạnh có from = u, tốn O(m).

Với cạnh vô hướng, còn phải kiểm tra cả hai đầu để tìm đầu còn lại.

Nếu BFS xử lý từng đỉnh rồi mỗi lần lại quét toàn bộ edges để tìm hàng xóm, chi phí có thể lên tới O(nm), cộng phần khởi tạo theo đỉnh. Đây không phải cận O(n+m) thường được nhắc cho BFS với danh sách kề.

Có thể sắp cạnh theo đỉnh xuất phát và lưu biên các nhóm để duyệt hàng xóm nhanh hơn. Khi ấy đã xây thêm một chỉ mục, gần với một dạng danh sách kề nén, không còn là phép quét danh sách cạnh thô.

### 5.3. Mã cạnh và thứ tự sắp xếp

Nếu dùng vị trí trong edges làm mã cạnh, việc sort trực tiếp vector sẽ làm thay đổi vị trí các bản ghi. Những edgeId đã lưu trong adj có thể trỏ sai dữ liệu.

Hai cách giữ nhất quán:

- Mỗi Edge có trường id cố định, rồi xây lại liên kết nếu cần sau khi đổi vị trí.
- Giữ edges ở nguyên vị trí và sắp một vector các id theo trọng số của edges[id].

Ví dụ:

~~~cpp
vector<int> order(m);
iota(order.begin(), order.end(), 0);

sort(order.begin(), order.end(),
     [&](int a, int b) {
    if (edges[a].weight != edges[b].weight) {
        return edges[a].weight < edges[b].weight;
    }
    return a < b;
});
~~~

Đoạn này cần include <numeric> cho iota. Sau sắp xếp, order mô tả thứ tự xử lý, còn mã và vị trí trong edges giữ nguyên.

## 6. Bảng so sánh thao tác

Bảng dùng các biểu diễn cơ bản:

- Danh sách kề là vector chưa sắp xếp.
- Ma trận là bảng tồn tại cạnh.
- Danh sách cạnh chưa có chỉ mục theo đỉnh.
- d_out(u) tính số bản ghi đi ra, có xét bản sao.

| Thao tác | Danh sách kề | Ma trận kề | Danh sách cạnh |
|---|---|---|---|
| Bộ nhớ cấu trúc | O(n+m) | O(n²) | O(m), chưa tính dữ liệu đỉnh |
| Duyệt hàng xóm đi ra của u | O(d_out(u)) | O(n) | O(m) |
| Kiểm tra tồn tại u→v | O(d_out(u)) | O(1) | O(m) |
| Duyệt mọi bản ghi quan hệ | O(n+m) | O(n²) | O(m) |
| Thêm cạnh vào vùng động | Khấu hao O(1) mỗi bản ghi | O(1) nếu ô đã cấp phát | Khấu hao O(1) |
| Giữ cạnh song song có danh tính | Có, với mã cạnh | Cần mở rộng ô | Có |
| Sắp toàn bộ cạnh theo trọng số | Thường cần gom hoặc dùng mảng cạnh | Không phải thao tác tự nhiên | Trực tiếp |

Một đồ thị vô hướng lưu hai bản ghi kề cho mỗi cạnh vẫn có O(n+m) bộ nhớ vì hệ số 2 không đổi bậc. Hệ số ấy vẫn cần tính khi ước lượng số byte thực tế.

Nếu sắp mỗi adj[u], có thể dùng binary_search để kiểm tra cạnh trong O(log d_out(u)). Nhưng thêm, xóa để giữ thứ tự hoặc chi phí sắp ban đầu cần được tính thêm.

Nếu dùng hash set cho mỗi đỉnh, kiểm tra cạnh có thể có chi phí kỳ vọng hằng số, nhưng chi phí bộ nhớ, trường hợp xấu và cách xử lý bản sao khác với vector. Không áp nguyên bảng của vector cho một cấu trúc khác.

## 7. Chọn từ ràng buộc thời gian và bộ nhớ

### 7.1. Đồ thị thưa lớn

Ví dụ:

~~~text
n = 200 000
m = 300 000
~~~

Ma trận có:

~~~text
n² = 40 000 000 000 ô
~~~

Nếu mỗi ô 1 byte, phần ô đã khoảng 40 GB theo đơn vị thập phân, chưa có chi phí khác. Dùng ô trọng số 8 byte còn lớn hơn nhiều.

Trong khi đó, danh sách kề có hướng chỉ có 300 000 bản ghi, vô hướng có 600 000 bản ghi. Cần cộng mảng vector và dữ liệu theo đỉnh, nhưng quy mô vẫn khác hoàn toàn ma trận.

Với BFS hoặc DFS, danh sách kề là lựa chọn trực tiếp trong tình huống này.

### 7.2. Số đỉnh nhỏ và nhiều truy vấn cặp

Ví dụ:

~~~text
n = 2 000
~~~

Ma trận byte có 4 000 000 ô, khoảng 3,8 MiB cho dữ liệu ô. Ma trận long long có khoảng 30,5 MiB. Cả hai còn có dữ liệu phụ, nên cần so với giới hạn thực.

Nếu bài có hàng triệu lần kiểm tra một cặp đỉnh và n đủ nhỏ, ma trận có thể hợp lý. Tuy nhiên, nếu m rất ít và các danh sách được sắp, tìm kiếm nhị phân hoặc một cách đánh chỉ mục khác cũng có thể đủ.

Không chọn chỉ theo n nhỏ. Hãy tính cả thao tác chủ đạo và kiểu mỗi ô.

### 7.3. Đồ thị dày

Với đồ thị đơn không có khuyên:

~~~text
có hướng: m <= n*(n-1)
vô hướng: m <= n*(n-1)/2
~~~

Nếu m cùng bậc n², bộ nhớ O(n+m) của danh sách kề cũng trở thành O(n²). Khi đó, ma trận có thể có hệ số tốt hơn cho một số thao tác vì mỗi ô nhỏ và truy cập liên tục.

Những cận trên của m không áp dụng nguyên vẹn cho đa đồ thị có số cạnh song song tùy ý. Không dùng m > n² để kết luận dữ liệu chắc chắn sai nếu đề cho nhiều cạnh giữa một cặp đỉnh.

Mật độ là một gợi ý về lựa chọn biểu diễn, không thay cho phân tích thuật toán. Một thuật toán O(n³) trên ma trận vẫn có thể quá chậm dù ma trận vừa bộ nhớ.

### 7.4. Khi chỉ cần toàn bộ cạnh

Nếu bài chính là sắp xếp cạnh để xây cây khung nhỏ nhất bằng Kruskal, danh sách cạnh có thể là cấu trúc đầu vào đủ dùng cùng với DSU.

Không bắt buộc xây danh sách kề nếu thuật toán không duyệt hàng xóm. Ngược lại, nếu sau khi xây cây khung còn cần duyệt cây, có thể dựng danh sách kề riêng cho các cạnh đã chọn.

Có thể giữ đồng thời edges và adj khi mỗi cấu trúc phục vụ một thao tác rõ ràng. Cần tính bộ nhớ và mã liên kết; không lưu nhiều bản chỉ vì các mẫu code khác nhau đều có sẵn.


## 8. Chương trình C++17: lưu cạnh và duyệt bằng danh sách kề

Chương trình sau nhận đồ thị không trọng số, có thể có hướng hoặc vô hướng, rồi tìm đường đi ít cạnh nhất từ s đến t.

Việc giữ edges và adj minh họa hai vai trò:

~~~text
edges[id] lưu hai đầu của cạnh logic
adj[u] giúp duyệt các bản ghi đi ra từ u
~~~

Mỗi bản ghi kề giữ to và edgeId. Với cạnh vô hướng, hai bản ghi dùng chung mã.

### 8.1. Định dạng bài toán minh họa

Đầu vào:

~~~text
n m directed
m dòng cạnh u v
s t
~~~

Quy ước:

- 1 ≤ n ≤ 200 000; 0 ≤ m ≤ 400 000.
- directed = 1 là có hướng, directed = 0 là vô hướng.
- Đỉnh trong đầu vào đánh số 1..n.
- Cạnh đầu tiên có mã 1, cạnh tiếp theo có mã 2, …
- Có thể có cạnh song song và khuyên.
- Mỗi cạnh có chi phí một bước.
- Tìm một đường đi có số cạnh nhỏ nhất; không yêu cầu thứ tự từ điển nhỏ nhất.

Đầu ra:

- In NO PATH nếu t không đến được từ s.
- Nếu có đường, in số cạnh của đường.
- Dòng tiếp theo in các đỉnh theo thứ tự từ s đến t.
- Dòng cuối in mã các cạnh đã dùng.
- Nếu s = t, đường rỗng có 0 cạnh và dòng mã cạnh rỗng.

### 8.2. Code đầy đủ

~~~cpp
#include <algorithm>
#include <cassert>
#include <iostream>
#include <queue>
#include <vector>

using namespace std;

struct Edge {
    int from;
    int to;
};

struct Arc {
    int to;
    int edgeId;
};

struct BfsResult {
    vector<int> distance;
    vector<int> parentVertex;
    vector<int> parentEdge;
};

BfsResult bfs(const vector<vector<Arc>>& adjacency, int source) {
    int n = static_cast<int>(adjacency.size());

    BfsResult result{
        vector<int>(n, -1),
        vector<int>(n, -1),
        vector<int>(n, -1)
    };

    queue<int> pending;
    result.distance[source] = 0;
    pending.push(source);

    while (!pending.empty()) {
        int u = pending.front();
        pending.pop();

        for (const Arc& arc : adjacency[u]) {
            int v = arc.to;

            if (result.distance[v] != -1) {
                continue;
            }

            result.distance[v] = result.distance[u] + 1;
            result.parentVertex[v] = u;
            result.parentEdge[v] = arc.edgeId;
            pending.push(v);
        }
    }

    return result;
}

template <typename T>
void printLine(const vector<T>& values) {
    for (int i = 0; i < static_cast<int>(values.size()); ++i) {
        if (i > 0) {
            cout << ' ';
        }
        cout << values[i];
    }
    cout << '\n';
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, directedInput;
    if (!(cin >> n >> m >> directedInput)) {
        return 0;
    }

    assert(n >= 1);
    assert(directedInput == 0 || directedInput == 1);

    bool directed = directedInput == 1;
    vector<Edge> edges;
    edges.reserve(m);

    vector<vector<Arc>> adjacency(n);

    for (int id = 0; id < m; ++id) {
        int u, v;
        cin >> u >> v;
        --u;
        --v;

        assert(0 <= u && u < n);
        assert(0 <= v && v < n);

        edges.push_back({u, v});
        adjacency[u].push_back({v, id});

        if (!directed) {
            adjacency[v].push_back({u, id});
        }
    }

    int source, target;
    cin >> source >> target;
    --source;
    --target;

    assert(0 <= source && source < n);
    assert(0 <= target && target < n);

    BfsResult result = bfs(adjacency, source);

    if (result.distance[target] == -1) {
        cout << "NO PATH\n";
        return 0;
    }

    vector<int> vertexPath;
    vector<int> edgePath;

    for (int v = target; v != source; v = result.parentVertex[v]) {
        int u = result.parentVertex[v];
        int id = result.parentEdge[v];

        assert(u != -1 && id != -1);
        const Edge& edge = edges[id];

        bool orientationMatches = edge.from == u && edge.to == v;
        bool reverseMatches = !directed
                           && edge.from == v && edge.to == u;
        assert(orientationMatches || reverseMatches);

        vertexPath.push_back(v);
        edgePath.push_back(id);
    }

    vertexPath.push_back(source);
    reverse(vertexPath.begin(), vertexPath.end());
    reverse(edgePath.begin(), edgePath.end());

    for (int& vertex : vertexPath) {
        ++vertex;
    }
    for (int& edgeId : edgePath) {
        ++edgeId;
    }

    cout << result.distance[target] << '\n';
    printLine(vertexPath);
    printLine(edgePath);

    return 0;
}
~~~

### 8.3. Ví dụ

Đầu vào:

~~~text
5 5 0
1 2
1 4
2 3
4 3
1 2
1 3
~~~

Có hai cạnh song song giữa 1 và 2, mang mã 1 và 5. Theo thứ tự thêm cạnh và cách BFS trên, một đầu ra là:

~~~text
2
1 2 3
1 3
~~~

Đường dùng cạnh mã 1 từ 1 đến 2 và cạnh mã 3 từ 2 đến 3. Đường 1–4–3 cũng có 2 cạnh và là một lời giải ngắn nhất hợp lệ, nhưng không phải đường mà thứ tự duyệt của code này chọn trong ví dụ.

Nếu đổi truy vấn thành 1 5, đầu ra là NO PATH vì đỉnh 5 cô lập.

Nếu đổi thành 1 1, đầu ra có số cạnh 0, dòng đỉnh chứa 1 và dòng cạnh rỗng. Một đường đi rỗng không yêu cầu tồn tại khuyên tại nguồn.

### 8.4. Vì sao biểu diễn này phù hợp?

BFS chỉ cần lần lượt xét những cạnh đi ra từ đỉnh lấy khỏi hàng đợi. Danh sách kề cung cấp đúng các cạnh ấy, không phải quét những cặp không nối nhau.

Mã cạnh không cần cho khoảng cách BFS cơ bản, nhưng giúp khôi phục một cạnh cụ thể khi có nhiều cạnh nối cùng hai đỉnh. edges cho phép kiểm tra hai đầu và lấy thêm thuộc tính nếu bài được mở rộng.

Việc đánh dấu bằng distance[v] ngay lúc đưa v vào hàng đợi bảo đảm mỗi đỉnh chỉ được đưa vào một lần. Cạnh song song hoặc khuyên không làm BFS đưa cùng đỉnh vào hàng đợi nhiều lần.

Nếu đánh dấu quá muộn, nhiều cạnh có thể cùng đưa một đỉnh chưa được đánh dấu vào hàng đợi, làm tăng công việc và gây khó giữ parent nhất quán.

### 8.5. Tính đúng và chi phí

Hàng đợi BFS xử lý các đỉnh theo thứ tự khoảng cách không giảm. Khi lần đầu phát hiện v từ u, đường tới v có thêm một cạnh so với đường tới u. Không thể có đường ít cạnh hơn chưa được xử lý, vì các lớp khoảng cách nhỏ hơn đã được xét trước.

Vì vậy, distance[v] là số cạnh nhỏ nhất từ source tới v. parentVertex và parentEdge lưu đúng một bước cuối của đường ấy; lần theo chúng về nguồn khôi phục một đường ngắn nhất.

Đặc tính tìm đường ít cạnh nhất trong đồ thị không trọng số được trình bày trong [cp-algorithms: Breadth First Search](https://cp-algorithms.com/graph/breadth-first-search.html). Nếu cạnh có trọng số khác nhau, BFS thông thường vẫn tối thiểu số cạnh, nhưng không bảo đảm tối thiểu tổng trọng số.

Trong chương trình:

~~~text
dựng cấu trúc: O(n+m)
BFS: O(n+m)
khôi phục đường: O(n) trong trường hợp xấu nhất
bộ nhớ: O(n+m)
~~~

Thời gian dựng bằng push_back được hiểu theo cận khấu hao của vector. BFS có thể chỉ thăm một phần đồ thị, nhưng việc khởi tạo các mảng theo n vẫn tốn O(n).

Đối với đồ thị vô hướng, số bản ghi kề là 2m, nên quét chúng vẫn là O(m). Các cạnh không bao giờ được khôi phục quá n−1 trên đường parent tới một đỉnh khác nguồn, vì khoảng cách giảm 1 ở mỗi bước quay về.

## 9. Cùng BFS, đổi biểu diễn thì đổi chi phí

Lõi BFS vẫn dùng hàng đợi và visited hoặc distance. Sự khác biệt nằm ở cách liệt kê hàng xóm.

### 9.1. BFS với ma trận

Thay vòng duyệt danh sách bằng:

~~~cpp
for (int v = 0; v < n; ++v) {
    if (hasEdge[u][v] && distance[v] == -1) {
        distance[v] = distance[u] + 1;
        parent[v] = u;
        pending.push(v);
    }
}
~~~

Nếu r đỉnh được lấy ra khỏi hàng đợi, phần quét hàng tốn O(r*n). Khi mọi đỉnh tới được, cận là O(n²).

Đây không phải lỗi của BFS. Thuật toán phải trả chi phí để tìm hàng xóm từ biểu diễn đã chọn.

### 9.2. BFS với danh sách cạnh chưa có chỉ mục

Với đồ thị có hướng, mỗi lần xử lý u phải tìm các cạnh có from = u:

~~~cpp
for (const Edge& edge : edges) {
    if (edge.from == u) {
        int v = edge.to;
        // Xu ly v neu chua tham.
    }
}
~~~

Quét m cạnh cho mỗi đỉnh tới được tạo cận O(nm), cộng khởi tạo O(n). Với đồ thị vô hướng cần kiểm tra cả trường hợp edge.to = u.

Nếu muốn dùng edges mà vẫn duyệt hiệu quả, nên xây chỉ mục các cạnh đi ra. Danh sách kề chứa edgeId chính là một cách làm điều đó.

### 9.3. Không thể chỉ nhìn vòng lặp ngoài

Một vòng while lấy tối đa n đỉnh khỏi hàng đợi chưa đủ để kết luận O(n). Cần tính tổng số phần tử mà các vòng bên trong xét:

~~~text
danh sách kề: tổng các bậc được duyệt
ma trận: số đỉnh xử lý nhân n
danh sách cạnh thô: số đỉnh xử lý nhân m
~~~

Khi đọc một lời giải, hãy xác định chính xác phép “duyệt mọi hàng xóm” đang được thực hiện bằng cấu trúc nào.

## 10. Chuyển đổi giữa các biểu diễn

Chuyển đổi có thể hữu ích khi một thuật toán cần cách truy cập khác, nhưng phải kiểm tra thông tin bị mất.

### 10.1. Danh sách cạnh sang danh sách kề

Tạo n danh sách rỗng, rồi thêm từng cạnh:

~~~text
có hướng: thêm một bản ghi
vô hướng: thêm hai bản ghi dùng chung mã
~~~

Chi phí O(n+m), với push_back khấu hao.

Nếu cần giữ nguyên thứ tự cạnh đầu vào trong mỗi danh sách, thêm theo đúng thứ tự ấy. Nếu sau đó sort danh sách, thứ tự duyệt thay đổi nhưng đồ thị không đổi.

### 10.2. Danh sách cạnh sang ma trận

Khởi tạo ma trận O(n²), rồi xét m cạnh:

~~~text
thời gian tổng: O(n²+m)
bộ nhớ: O(n²)
~~~

Quy tắc gộp khi nhiều cạnh vào cùng một ô phải được chọn rõ:

| Ô lưu gì? | Thông tin còn giữ |
|---|---|
| Boolean tồn tại | Có ít nhất một cạnh |
| Số lượng | Số cạnh theo cặp |
| Trọng số nhỏ nhất | Lựa chọn cạnh nhẹ nhất trực tiếp |
| Tổng trọng số | Tổng theo cặp, nếu bài thật sự cần |
| Danh sách mã cạnh | Giữ từng cạnh nhưng ô không còn kích thước hằng |

Không có một quy tắc gộp duy nhất đúng cho mọi bài.

Nếu từ đầu có trọng số 0, ma trận trọng số khởi tạo bằng 0 không thể tự phân biệt ô chưa có cạnh với cạnh trọng số 0. Cần cờ tồn tại hoặc quy ước sentinel phù hợp.

### 10.3. Ma trận boolean sang danh sách kề

Quét mọi ô. Với đồ thị có hướng, thêm u→v khi ô [u][v] bằng 1. Chi phí đọc ma trận là O(n²), dù số cạnh ít.

Với đồ thị vô hướng đối xứng:

- Có thể quét toàn bộ ma trận để tạo các bản ghi đi ra của từng đỉnh.
- Nếu muốn tạo danh sách cạnh logic rồi thêm hai chiều, chỉ xét một nửa như u < v.
- Khuyên trên đường chéo cần được xử lý riêng theo quy ước lưu của cấu trúc đích.

Không quét cả [u][v] và [v][u] rồi lại gọi addUndirectedEdge cho từng ô, vì một cạnh thường sẽ bị thêm thành bốn bản ghi.

Ma trận boolean không thể khôi phục các cạnh song song đã bị gộp. Chuyển đổi về danh sách không làm thông tin ấy xuất hiện lại.

### 10.4. Danh sách kề vô hướng sang danh sách cạnh

Nếu mỗi cạnh đã có edgeId, có thể xuất mỗi mã đúng một lần bằng một mảng đánh dấu, hoặc dùng mảng edges gốc.

Nếu chỉ có các đỉnh đến, quy tắc “chỉ lấy u < v” có thể giữ đúng các cạnh không phải khuyên khi danh sách được dựng đối xứng nhất quán. Nhưng khuyên không thỏa u < v và sẽ bị bỏ. Số bản ghi lặp hoặc dữ liệu không đối xứng còn làm việc suy cạnh logic khó hơn.

Giữ edgeId ngay khi đọc thường đơn giản hơn việc đoán lại danh tính cạnh từ các cặp hàng xóm sau này.

## 11. Cạnh song song và khuyên ảnh hưởng thuật toán thế nào?

### 11.1. Với khả năng đi tới và BFS không trọng số

Nhiều cạnh cùng nối u tới v không làm thay đổi việc v có tới được từ u hay số cạnh ngắn nhất, nếu mỗi cạnh đều có cùng chi phí một bước.

Vì vậy, gộp các cạnh song song có thể không đổi đáp án của riêng bài reachability hoặc khoảng cách không trọng số. Nhưng nó đổi:

- Số cạnh.
- Bậc đỉnh.
- Số cách đi theo các lựa chọn cạnh.
- Danh tính cạnh trên lời giải.
- Một số tính chất liên quan xóa hoặc sử dụng cạnh.

Không tự loại bản sao chỉ vì BFS đơn thuần vẫn cho cùng khoảng cách.

### 11.2. Với cạnh về cha trong đồ thị vô hướng

Giả sử có hai cạnh e0 và e1 cùng nối u với v. DFS đi từ u đến v bằng e0. Tại v, cạnh e1 trở về u là một cạnh khác, không phải bản ghi ngược của e0.

Một điều kiện chỉ dựa trên đỉnh cha:

~~~cpp
if (neighbor == parentVertex) {
    continue;
}
~~~

sẽ bỏ cả hai cạnh. Với các thuật toán cần phân biệt cạnh cây và cạnh còn lại, điều này có thể làm mất thông tin quan trọng.

Cách nhận diện cạnh đi vào đúng là:

~~~cpp
if (arc.edgeId == parentEdgeId) {
    continue;
}
~~~

Khi e1 có mã khác, nó vẫn được xử lý. Đây là lý do một cấu trúc kề có mã cạnh giúp tránh lỗi ở các bài cầu, chu trình hoặc đường đi qua từng cạnh.

Không suy luận rằng mọi thuật toán DFS đều chỉ cần bỏ cạnh cha. Đồ thị có hướng và những trạng thái đánh dấu khác có quy tắc xử lý riêng.

### 11.3. Với khuyên

Trong BFS từ u, khuyên u→u dẫn đến một đỉnh đã được đánh dấu, nên không tạo khoảng cách mới.

Nhưng khuyên vẫn là một cạnh thật:

- Có thể là chu trình độ dài 1 theo định nghĩa bài.
- Đóng góp vào bậc.
- Có thể ảnh hưởng số cách đi.
- Có thể mang trọng số âm hoặc các thuộc tính cần xử lý.

Nếu đề cấm khuyên, có thể dựa vào giả thiết ấy. Nếu đề cho phép, không bỏ chúng chỉ vì chúng không giúp đi tới đỉnh mới trong BFS.

## 12. Tổ chức danh sách kề cho dữ liệu lớn

vector<vector<Arc>> dễ đọc, nhưng mỗi danh sách là một đối tượng riêng. Khi n rất lớn hoặc giới hạn bộ nhớ chặt, cần xét cả chi phí quản lý và cấp phát.

### 12.1. Reserve theo bậc

Nếu đã giữ danh sách cạnh:

1. Đếm số bản ghi cần cho từng đỉnh.
2. reserve đúng lượng dự kiến cho adj[u].
3. Thêm các bản ghi.

Với đồ thị vô hướng, tăng số bản ghi của cả hai đầu. Một khuyên tăng hai lần vào cùng đỉnh theo quy ước của bài.

Cách này cần thêm một lượt O(n+m) nhưng có thể giảm việc cấp lại vùng nhớ. Không gọi reserve(n) cho mọi đỉnh nếu thực tế mỗi đỉnh chỉ có ít cạnh; làm vậy có thể tự tạo lượng bộ nhớ gần n².

### 12.2. CSR: các đoạn kề trong một mảng liên tục

Với đồ thị tĩnh, compressed sparse row, thường viết tắt CSR, có thể lưu:

~~~text
offset có n+1 phần tử
to có số phần tử bằng số bản ghi kề
~~~

Hàng xóm của u nằm trong:

~~~text
to[offset[u] .. offset[u+1])
~~~

Ví dụ danh sách kề của đồ thị ở mục 2:

~~~text
adj[0] = [1, 3]
adj[1] = [0, 2]
adj[2] = [1, 3]
adj[3] = [0, 2]
adj[4] = []
~~~

Có thể biểu diễn:

~~~text
offset = [0, 2, 4, 6, 8, 8]
to     = [1, 3, 0, 2, 1, 3, 0, 2]
~~~

Đỉnh 4 có đoạn [8, 8), tức không có hàng xóm.

Dựng CSR bằng cách đếm bậc, lấy tổng tiền tố để có offset, rồi điền các bản ghi vào vị trí tương ứng. Tổng thời gian O(n+m).

CSR vẫn là một cách tổ chức danh sách kề. Nó giảm nhiều đối tượng vector và gom dữ liệu, nhưng thêm hoặc xóa một cạnh ở giữa không còn thuận tiện. Nếu cần trọng số hoặc mã cạnh, lưu thêm mảng song song hoặc bản ghi Arc liên tục.

### 12.3. Mảng head, to, next

Một cách khác dùng:

~~~text
head[u] = chỉ số bản ghi đầu của u
to[id] = đỉnh đến
next[id] = bản ghi tiếp theo cùng đỉnh xuất phát
~~~

Thêm bản ghi vào đầu danh sách trong O(1) nếu vùng mảng đủ chỗ. Bộ nhớ O(n+m), và không cần một vector riêng cho mỗi đỉnh.

Thứ tự duyệt thường ngược thứ tự thêm nếu luôn chèn đầu. Nếu bài yêu cầu một thứ tự cụ thể, phải xử lý điều này thay vì mặc định giống vector push_back.

Biểu diễn bằng chỉ số mảng tránh nhiều đối tượng cấp phát riêng, nhưng bản ghi có thêm trường next. Cần tính số byte và sự rõ ràng của code theo ràng buộc thực tế.

## 13. Ma trận nén bit và đồ thị ngầm

### 13.1. Nén bit không đổi số cặp đỉnh

Ma trận byte dùng khoảng n² byte cho phần ô. Nếu chỉ cần boolean, có thể đóng gói nhiều ô vào một từ máy, giảm phần dữ liệu xuống cỡ n² bit.

Với n = 200 000:

~~~text
n² bit = 40 000 000 000 bit
       = 5 000 000 000 byte
~~~

Dù giảm khoảng 8 lần so với ô byte, quy mô vẫn rất lớn. Nén bit không biến bộ nhớ bậc hai thành tuyến tính.

C++ có vector<bool> là một chuyên biệt có cách biểu diễn và kiểu tham chiếu khác vector thông thường. bitset có kích thước biết tại thời điểm biên dịch. Một mảng các uint64_t là một lựa chọn khác khi cần điều khiển bố trí bit.

Các phép giao hai tập hàng xóm có thể thực hiện bằng AND trên nhiều bit cùng lúc. Khi một thuật toán cần nhiều phép giao hoặc đếm hàng xóm chung trên đồ thị đủ nhỏ, biểu diễn bit có thể phù hợp. Cận theo số từ máy và cách đếm bit cần được phân tích cho thuật toán đó; không mặc định một phép xử lý cả hàng là O(1).

### 13.2. Không phải lúc nào cũng cần lưu mọi cạnh

Một số đồ thị được mô tả gián tiếp:

- Mỗi ô lưới nối với các ô kề hợp lệ.
- Một trạng thái trò chơi nối với các trạng thái tạo bởi các bước đi cho phép.
- Một số nối với các số nhận được sau một phép biến đổi đã cho.

Nếu sinh hàng xóm từ một đỉnh đủ rẻ, có thể duyệt bằng cách tạo chúng khi cần thay vì lưu toàn bộ danh sách kề.

Ví dụ lưới 4 hướng, mỗi ô có tối đa 4 hàng xóm. Ta lưu lưới, kiểm tra biên và chướng ngại khi duyệt. Không cần tạo nhiều bản ghi cạnh chỉ để mô tả quan hệ đã suy ra trực tiếp từ tọa độ.

Tuy nhiên, sinh hàng xóm “khi cần” vẫn có chi phí. Nếu mỗi lần phải thử mọi cặp trạng thái trong một tập lớn, chưa chắc rẻ hơn tiền xử lý. Phải đếm số ứng viên được xét, không chỉ số cạnh hợp lệ cuối cùng.

## 14. Thứ tự hàng xóm có ảnh hưởng gì?

Với cùng nguồn, thứ tự duyệt hàng xóm không đổi tập đỉnh tới được hoặc khoảng cách BFS không trọng số. Nó có thể đổi:

- Thứ tự các đỉnh được thăm.
- Cây parent.
- Đường ngắn nhất cụ thể được chọn khi có nhiều đường.
- Dãy thao tác được khôi phục.

Nếu hệ thống chấm chấp nhận bất kỳ đường hợp lệ, không cần sort adj chỉ để kết quả giống ví dụ minh họa.

Nếu đề yêu cầu quy tắc chọn đường hoặc thứ tự duyệt, phải chứng minh cách xử lý phù hợp. Sắp hàng xóm có thể là một phần của lời giải, nhưng không tự động bảo đảm mọi kiểu tối ưu từ điển trong mọi thuật toán.

Chi phí sắp tất cả danh sách là:

~~~text
tổng theo u của O(d(u) log d(u))
~~~

một cận đơn giản là O(m log m) theo số bản ghi và miền dữ liệu thích hợp. Sau sắp xếp, nếu chỉ cần kiểm tra cạnh tồn tại có thể dùng binary_search trong một danh sách.

Nếu có bản ghi Arc với nhiều trường, quy tắc so sánh phải xác định trường chính và cách phá hòa, chẳng hạn to trước rồi edgeId. Không làm mất các bản sao nếu chúng cần được giữ.

## 15. Đồ thị không liên thông và ý nghĩa kết quả duyệt

Một BFS từ s chỉ thăm những đỉnh đi tới được từ s. Đỉnh chưa thăm không nhất thiết là dữ liệu lỗi; nó có thể nằm ở thành phần khác hoặc không có đường đúng hướng từ s.

Với đồ thị vô hướng, có thể duyệt mọi thành phần bằng vòng ngoài:

~~~text
với mỗi đỉnh u:
    nếu u chưa thăm:
        bắt đầu một lượt BFS hoặc DFS từ u
~~~

Giữ nguyên visited giữa các lượt. Mỗi đỉnh và bản ghi kề vẫn chỉ được xử lý một số lần hằng, nên tổng là O(n+m) với danh sách kề.

Đối với đồ thị có hướng, chạy BFS/DFS từ các đỉnh chưa thăm theo vòng ngoài không tự tạo ra các thành phần liên thông mạnh. Những nhóm thu được có thể phụ thuộc thứ tự bắt đầu. Muốn tính liên thông yếu hoặc mạnh phải dùng đúng định nghĩa và thuật toán tương ứng.

Việc lưu đủ n danh sách, kể cả danh sách rỗng, giúp vòng ngoài không bỏ sót đỉnh cô lập. Chỉ lặp qua các đỉnh đã xuất hiện trong edges sẽ không đủ.

## 16. Tự tạo ca kiểm thử cho biểu diễn

Phần này mô tả cách người học kiểm tra code lưu và duyệt đồ thị. Nên xác minh cấu trúc trước khi quy mọi lỗi cho BFS hoặc DFS.

### 16.1. Không có cạnh

~~~text
n = 4
m = 0
~~~

Kỳ vọng:

- Có 4 danh sách kề rỗng.
- Không có bản ghi cạnh.
- Từ nguồn 0 chỉ có distance[0] = 0.
- Những đỉnh khác có khoảng cách −1 trong chương trình.
- Ma trận tồn tại toàn 0.

Ca này phát hiện việc suy tập đỉnh từ cạnh hoặc chỉ cấp phát theo số cạnh.

### 16.2. Có hướng không được đi ngược

~~~text
0 -> 1
1 -> 2
~~~

Từ 0 đến 2 có đường dài 2. Từ 2 đến 0 không có đường.

Nếu cả hai chiều đều tới được, kiểm tra xem code có thêm adj[v].push_back(u) vô điều kiện không.

Với ma trận:

~~~text
hasEdge[0][1] = 1
hasEdge[1][0] = 0
~~~

Không ép ma trận đối xứng cho đồ thị có hướng.

### 16.3. Cạnh song song

~~~text
e0 = {0, 1}
e1 = {0, 1}
~~~

Với quy ước vô hướng hai chiều:

~~~text
adj[0] có hai bản ghi tới 1
adj[1] có hai bản ghi tới 0
m = 2
số bản ghi kề = 4
~~~

BFS vẫn có khoảng cách từ 0 đến 1 bằng 1. Mã cạnh khôi phục có thể là e0 hoặc e1 tùy thứ tự duyệt.

Ma trận boolean chỉ có hai ô đối xứng bằng 1 và không cho biết có hai cạnh. Đây là sự mất thông tin dự kiến, cần phù hợp với bài.

### 16.4. Khuyên

~~~text
n = 1
m = 1
cạnh vô hướng {0, 0}
~~~

Theo cách thêm hai chiều trong bài:

~~~text
adj[0] có hai bản ghi cùng edgeId
bậc vô hướng của 0 là 2
ma trận boolean chỉ có một ô [0][0] bằng 1
~~~

BFS từ 0 đến 0 có đường ngắn nhất 0 cạnh, không phải bắt buộc dùng khuyên rồi trả 1.

### 16.5. Trọng số 0 và âm

Dùng các cạnh:

~~~text
0 -> 1, trọng số 0
1 -> 2, trọng số -3
~~~

Kiểm tra cách lưu có giữ được cả hai cạnh và phân biệt chúng với ô vắng cạnh không. Không dùng BFS thông thường để kết luận tổng trọng số ngắn nhất trên dữ liệu này.

Nếu ma trận gộp bằng min, thêm hai cạnh cùng cặp có trọng số 7 rồi 2, sau đó thêm lại 9. Ô phải giữ 2, không phụ thuộc việc cạnh nhẹ nhất xuất hiện cuối.

Nếu bài cần giữ mọi cạnh, không dùng ma trận min làm dữ liệu duy nhất.

### 16.6. Kiểm tra tổng số bản ghi

Sau khi dựng:

~~~text
có hướng:
    tổng adj[u].size() = m

vô hướng lưu hai chiều:
    tổng adj[u].size() = 2m
~~~

Đẳng thức thứ hai tính cả khuyên theo cách lưu hai bản. Nếu chọn một quy ước khác cho khuyên, phải viết lại kiểm tra theo đúng quy ước ấy.

Với mỗi cạnh vô hướng id có hai đầu u, v, kiểm tra có một bản ghi (v, id) ở u và một bản ghi (u, id) ở v. Với khuyên, đó là hai bản giống nhau trong cùng danh sách.

Kiểm tra theo edgeId giúp phân biệt cạnh song song. So sánh bằng set các cặp đỉnh sẽ bỏ mất số lần xuất hiện.

### 16.7. Đối chiếu các biểu diễn trên đồ thị nhỏ

Với n nhỏ, có thể giữ đồng thời:

- Danh sách cạnh làm dữ liệu gốc.
- Danh sách kề.
- Ma trận tồn tại.

Đối với mọi cặp u, v, so sánh:

~~~text
ma trận có cạnh
<=> có ít nhất một bản ghi phù hợp trong danh sách kề
<=> có ít nhất một cạnh logic phù hợp trong edges
~~~

Với đồ thị vô hướng, kiểm tra cả cách hoán đổi hai đầu. Với có hướng, giữ thứ tự đầu–cuối.

Sau đó chạy BFS bằng danh sách kề và bằng ma trận từ từng nguồn trên đồ thị nhỏ, so sánh khoảng cách. Thứ tự duyệt và parent có thể khác, nhưng khoảng cách phải giống nhau.

Một bộ sinh nhỏ có thể thử n từ 1 đến 8, thay đổi cờ có hướng, thêm cạnh song song và khuyên. Nếu mục tiêu kiểm tra đồ thị đơn, sinh riêng bộ không có bản sao để đúng giả thiết.

### 16.8. Kiểm tra đường được khôi phục

Nếu code trả đường:

1. Đỉnh đầu bằng s, đỉnh cuối bằng t.
2. Số đỉnh bằng số cạnh + 1.
3. Mỗi mã cạnh nằm trong miền hợp lệ.
4. Cạnh ấy nối đúng hai đỉnh liên tiếp, có xét hướng.
5. Số cạnh bằng distance[t].
6. Nếu không có đường, một phép duyệt đối chiếu cũng phải đánh dấu t không tới được.

Chỉ kiểm tra độ dài không đủ: code có thể giữ parentEdge sai sau khi sort danh sách cạnh nhưng vẫn in số cạnh đúng.

## 17. Đọc lỗi từ hệ thống chấm

| Biểu hiện | Điểm nên kiểm tra |
|---|---|
| Vượt bộ nhớ ngay khi đọc n lớn | Đã cấp phát n² ô hoặc reserve quá lớn cho từng đỉnh |
| BFS quá chậm trên đồ thị thưa | Đang quét ma trận hoặc toàn bộ danh sách cạnh cho từng đỉnh |
| Tới được theo chiều không hợp lệ | Thêm cạnh ngược cho đồ thị có hướng |
| Đồ thị vô hướng bị mất đường | Quên thêm chiều ngược |
| Sai riêng khi có cạnh song song | Dùng set, mã cạnh không riêng hoặc bỏ mọi cạnh về đỉnh cha |
| Sai với trọng số 0 | Dùng 0 làm dấu hiệu không có cạnh |
| Mã cạnh khôi phục không khớp | Đã sort hoặc thay vị trí edges sau khi gán id |
| Bỏ sót đỉnh cô lập | Suy tập đỉnh từ cạnh hoặc chỉ duyệt các khóa đang có |
| Sai ở đỉnh đầu/cuối miền nhãn | Chuyển 1-based sang 0-based không nhất quán |
| BFS đưa một đỉnh vào hàng đợi nhiều lần | Đánh dấu muộn hoặc không kiểm tra trạng thái khi thêm |
| Tổng trọng số sai dù BFS đúng số cạnh | Đã dùng thuật toán không phù hợp loại trọng số |
| Kết quả đường khác ví dụ nhưng độ dài đúng | Kiểm tra tiêu chí chấm và yêu cầu phá hòa |

Một biểu hiện có thể có nhiều nguyên nhân. Bắt đầu từ một đồ thị nhỏ và in cấu trúc đã dựng trước khi theo dõi toàn bộ quá trình duyệt.

Một dấu vết hữu ích:

~~~text
n, m và loại đồ thị
mỗi cạnh logic: id, from, to
mỗi danh sách kề: đỉnh đến và edgeId
tổng số bản ghi kề
~~~

Nếu có trọng số, in cả trọng số hoặc tra từ edgeId. Khi gỡ lỗi xong, bỏ các dòng dấu vết khỏi đầu ra nộp bài.

Với lỗi hiệu năng, đếm số bản ghi thật sự được vòng lặp trong xét. Một BFS có tối đa n lần lấy đỉnh khỏi hàng đợi nhưng lại quét m cạnh mỗi lần sẽ lộ ngay khi số lượt xét cạnh tăng gần n*m.

## 18. Bài tập tự luyện

Hãy tự giải trước khi xem phần đối chiếu. Các đỉnh trong bài tập đánh số từ 0.

### Bài 1. Viết ba biểu diễn

Đồ thị có hướng có n = 4 và các cạnh:

~~~text
0 -> 1
0 -> 2
2 -> 1
~~~

Viết danh sách kề đi ra, ma trận tồn tại và danh sách cạnh. Đỉnh nào cô lập? Từ 1 có đi tới 0 được không?

### Bài 2. Đếm cạnh và bản ghi

Đồ thị vô hướng có:

~~~text
e0 = {0, 1}
e1 = {0, 1}
e2 = {1, 1}
~~~

Dùng quy ước mỗi cạnh thêm hai bản ghi kề.

Tính m, tổng số bản ghi, bậc của 0 và 1. Nếu chỉ giữ ma trận boolean, còn biết được số cạnh song song không?

### Bài 3. Chọn cấu trúc

Chọn biểu diễn ban đầu phù hợp và giải thích:

- n = 200 000, m = 250 000, cần BFS từ một nguồn.
- n = 800, cần kiểm tra cạnh giữa các cặp đỉnh rất nhiều lần.
- Có m cạnh trọng số và thuật toán chính cần sắp chúng tăng dần.
- Đồ thị là lưới 4 hướng có chướng ngại và chỉ cần BFS.

### Bài 4. Tính bộ nhớ ma trận

Với n = 10 000, tính số ô và lượng dữ liệu nếu mỗi ô dùng:

- 1 byte.
- 8 byte.
- 1 bit được đóng gói lý tưởng.

Chưa tính chi phí đối tượng, chỉ mục hoặc dữ liệu phụ. Việc đóng gói bit có thay đổi bậc bộ nhớ theo n không?

### Bài 5. Phát hiện mất cạnh trọng số 0

Một cài đặt ma trận dùng weight[u][v] = 0 để khởi tạo, sau đó cũng cho phép cạnh có trọng số 0. Hàm hasEdge trả weight[u][v] != 0.

Dùng một đồ thị hai đỉnh để chỉ ra lỗi và nêu một cách sửa biểu diễn.

### Bài 6. Giữ mã cạnh khi sắp xếp

Một code xây adj bằng edgeId là vị trí trong edges, sau đó sort(edges.begin(), edges.end()) theo trọng số rồi dùng edges[edgeId].

Tại sao có thể lấy sai trọng số hoặc hai đầu? Nêu một cách sắp thứ tự xử lý mà không đổi vị trí edges.

## 19. Phần tự đối chiếu

### Bài 1

Danh sách kề:

~~~text
adj[0] = [1, 2]
adj[1] = []
adj[2] = [1]
adj[3] = []
~~~

Ma trận:

~~~text
0 1 1 0
0 0 0 0
0 1 0 0
0 0 0 0
~~~

Danh sách cạnh:

~~~text
[(0, 1), (0, 2), (2, 1)]
~~~

Đỉnh 3 cô lập. Đỉnh 1 không có cạnh đi ra nhưng không cô lập vì có cạnh đi vào. Từ 1 không đi tới 0 được.

### Bài 2

~~~text
m = 3
tổng số bản ghi kề = 6

bậc 0 = 2
bậc 1 = 2 + 2 = 4
~~~

Hai cạnh giữa 0 và 1 đóng góp 2 vào bậc mỗi đầu. Khuyên tại 1 đóng góp thêm 2 vào bậc 1.

Ma trận boolean chỉ thể hiện có cạnh 0–1 và có khuyên 1–1. Nó không cho biết có hai cạnh song song giữa 0 và 1.

### Bài 3

- BFS trên đồ thị thưa lớn: danh sách kề, vì duyệt theo các cạnh thật và dùng O(n+m) bộ nhớ.
- Nhiều truy vấn cặp với n = 800: ma trận tồn tại là một ứng viên trực tiếp; cần kiểm tra giới hạn bộ nhớ và ngữ nghĩa cạnh.
- Thuật toán sắp cạnh theo trọng số: danh sách cạnh.
- Lưới 4 hướng: có thể giữ lưới và sinh hàng xóm hợp lệ khi duyệt, không cần dựng tường minh mọi cạnh.

Các lựa chọn dựa trên thao tác chính. Nếu bài có thêm yêu cầu, có thể cần một biểu diễn phụ.

### Bài 4

~~~text
số ô = 10000² = 100 000 000

1 byte mỗi ô:
    100 000 000 byte
    xấp xỉ 95,4 MiB

8 byte mỗi ô:
    800 000 000 byte
    xấp xỉ 762,9 MiB

1 bit mỗi ô:
    100 000 000 bit
    = 12 500 000 byte
    xấp xỉ 11,9 MiB
~~~

Đóng gói bit giảm hệ số, nhưng vẫn cần số bit tỷ lệ n². Nếu giới hạn tính theo MiB, dùng 1 MiB = 1 048 576 byte khi so sánh.

### Bài 5

Đồ thị có cạnh 0→1 trọng số 0. Sau khi lưu:

~~~text
weight[0][1] = 0
~~~

Hàm hasEdge lại trả false, nên cạnh bị coi là không tồn tại.

Có thể dùng ma trận boolean riêng để đánh dấu tồn tại, còn weight giữ trọng số; hoặc chọn một giá trị sentinel ngoài miền dữ liệu và xử lý nó nhất quán.

### Bài 6

Trước sort, edgeId trỏ tới một cạnh theo vị trí cũ. Sau sort, cùng vị trí có thể chứa cạnh khác. Các mã đã lưu trong adj không tự đổi theo phép sắp xếp, nên tra edges[edgeId] có thể đọc sai bản ghi.

Giữ edges ở nguyên vị trí và sắp một vector order gồm các id. So sánh order theo edges[id].weight. Thuật toán xử lý các cạnh theo order nhưng các liên kết edgeId giữ nguyên.

## 20. Quy trình chọn biểu diễn trước khi viết lời giải

Hãy ghi ngắn gọn các quyết định:

1. Mỗi cạnh có hướng nào, có trọng số và có bản sao không?
2. Thuật toán chủ yếu duyệt hàng xóm, kiểm tra cặp hay quét toàn bộ cạnh?
3. Với n và m lớn nhất, số bản ghi hoặc số ô là bao nhiêu?
4. Mỗi bản ghi cần những trường nào và mỗi trường dùng kiểu gì?
5. Cần giữ mã cạnh, số lần xuất hiện hoặc cạnh đi vào không?
6. Nếu chuyển biểu diễn, quy tắc gộp có làm mất thông tin bài cần không?
7. Có thể sinh cạnh trực tiếp từ trạng thái thay vì lưu chúng không?
8. Ca nhỏ nào phân biệt được đồ thị có hướng, cạnh song song và khuyên?

Danh sách kề phù hợp với việc duyệt theo hàng xóm, ma trận kề phù hợp với truy cập trực tiếp theo cặp khi kích thước cho phép, còn danh sách cạnh phù hợp với thao tác trên cả tập cạnh. Lựa chọn hiệu quả phải giữ đủ ngữ nghĩa của đồ thị và trả đúng chi phí mà thuật toán thực sự sử dụng.
