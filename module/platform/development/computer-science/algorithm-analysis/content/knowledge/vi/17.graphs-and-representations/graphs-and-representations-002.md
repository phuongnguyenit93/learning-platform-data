# Danh sách kề so với ma trận kề trong phép duyệt láng giềng

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Nội dung còn bao gồm cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Đồ thị và biểu diễn**. Khi cài đặt BFS, DFS hoặc bất kỳ thuật toán nào cần xét các đỉnh kề, cách lưu đồ thị quyết định trực tiếp chi phí của vòng duyệt bên trong. Hai cách biểu diễn phổ biến là **danh sách kề** và **ma trận kề**.

Danh sách kề lưu đúng các láng giềng hiện có của mỗi đỉnh. Ma trận kề lưu một ô cho mỗi cặp đỉnh, cho biết giữa hai đỉnh có cạnh hay không hoặc cạnh có trọng số bao nhiêu. Vì vậy, khi cần liệt kê láng giềng của một đỉnh trong đồ thị thưa, danh sách kề thường chỉ duyệt các cạnh thực sự tồn tại; ma trận kề thường phải quét cả một hàng gồm V ô.

Sự khác biệt này dẫn đến các cận quen thuộc: BFS/DFS trên danh sách kề thường có thời gian \(O(V+E)\), trong khi duyệt trên ma trận kề thường có thời gian \(O(V^2)\). Tuy nhiên, ma trận kề có lợi thế kiểm tra cạnh trực tiếp trong \(O(1)\) và có thể phù hợp với đồ thị dày hoặc bài toán cần truy vấn liên tục xem một cạnh có tồn tại hay không.

## 1. Đồ thị và các phép toán cần hỗ trợ

Một đồ thị có thể được ký hiệu:

\[
G=(V,E)
\]

Trong đó:

- V là tập đỉnh, số lượng đỉnh là \(|V|=V\) khi dùng V làm ký hiệu số lượng.
- E là tập cạnh, số lượng cạnh là \(|E|=E\).
- Đồ thị có hướng có cạnh \(u\to v\).
- Đồ thị vô hướng có cạnh \(\{u,v\}\), được xem là liên kết hai chiều.
- Đồ thị có trọng số gắn một giá trị lên mỗi cạnh.

Khi thiết kế biểu diễn, hãy xác định thuật toán sẽ thường xuyên thực hiện thao tác nào:

1. Liệt kê tất cả láng giềng đi ra của một đỉnh.
2. Kiểm tra có cạnh từ u đến v hay không.
3. Duyệt toàn bộ cạnh.
4. Thêm hoặc xóa cạnh.
5. Lấy bậc vào, bậc ra hoặc bậc của một đỉnh.
6. Chạy BFS, DFS hoặc thuật toán cần duyệt các cạnh.
7. Truy cập trọng số của một cạnh.
8. Lưu đồ thị thưa, đồ thị dày hoặc đồ thị thay đổi theo thời gian.

Không có một biểu diễn tốt nhất cho mọi phép toán. Chọn cấu trúc dữ liệu theo thao tác chiếm phần lớn workload và giới hạn bộ nhớ.

### 1.1. Bậc của đỉnh

Với đồ thị vô hướng, bậc của đỉnh u là số cạnh kề với u, ký hiệu \(\deg(u)\). Với đồ thị có hướng:

- \(\deg^+(u)\) là bậc ra: số cạnh đi từ u.
- \(\deg^-(u)\) là bậc vào: số cạnh đi đến u.

Nếu đồ thị vô hướng không có khuyên, tổng bậc bằng hai lần số cạnh:

\[
\sum_{u\in V}\deg(u)=2E
\]

Với đồ thị có hướng:

\[
\sum_{u\in V}\deg^+(u)=E,\qquad
\sum_{u\in V}\deg^-(u)=E
\]

Các đẳng thức này rất hữu ích khi cộng chi phí duyệt danh sách láng giềng của mọi đỉnh.

### 1.2. Đồ thị thưa và đồ thị dày

Đồ thị thưa có số cạnh nhỏ so với \(V^2\), chẳng hạn \(E=O(V)\) hoặc \(E=O(V\log V)\). Đồ thị dày có số cạnh cùng bậc với số cặp đỉnh có thể nối, tức \(E=\Theta(V^2)\).

Với đồ thị đơn vô hướng không có khuyên:

\[
0\leq E\leq \frac{V(V-1)}2
\]

Với đồ thị đơn có hướng không có khuyên:

\[
0\leq E\leq V(V-1)
\]

Khi E gần giới hạn trên, ma trận kề có thể là cách biểu diễn tự nhiên. Khi E nhỏ hơn V² rất nhiều, danh sách kề tránh lưu phần lớn các ô không có cạnh.

## 2. Danh sách kề

Danh sách kề lưu một danh sách láng giềng cho mỗi đỉnh. Với đồ thị có hướng, danh sách của u thường chứa các đỉnh v sao cho có cạnh \(u\to v\). Với đồ thị vô hướng, mỗi cạnh \(\{u,v\}\) được ghi vào danh sách của cả u và v.

Ví dụ đồ thị vô hướng có các cạnh:

\[
E=\{\{0,1\},\{0,2\},\{1,3\},\{2,3\}\}
\]

Danh sách kề:

| Đỉnh | Danh sách láng giềng |
|---|---|
| 0 | 1, 2 |
| 1 | 0, 3 |
| 2 | 0, 3 |
| 3 | 1, 2 |

Biểu diễn bằng mã giả:

~~~text
adj = array of V empty lists

add_undirected_edge(u, v):
    adj[u].append(v)
    adj[v].append(u)
~~~

Với đồ thị có hướng, chỉ thêm v vào adj[u]. Nếu cần duyệt cả cạnh đi vào, có thể duy trì thêm danh sách cạnh vào hoặc xây dựng biểu diễn đảo.

### 2.1. Chi phí bộ nhớ

Mảng ngoài có V danh sách, mỗi danh sách chứa các đầu mút của cạnh kề. Với đồ thị vô hướng, mỗi cạnh xuất hiện hai lần; với đồ thị có hướng, mỗi cạnh thường xuất hiện một lần trong danh sách đi ra.

Do đó:

\[
S_{\mathrm{adj}}=O(V+E)
\]

Hằng số lưu trữ phụ thuộc cách cài đặt: mỗi danh sách có thể là mảng động, vector, danh sách liên kết hoặc cấu trúc khác. Mảng động có thể có phần dung lượng dự phòng; danh sách liên kết có thêm con trỏ và chi phí cấp phát nút.

### 2.2. Chi phí liệt kê láng giềng

Để duyệt tất cả láng giềng đi ra của u, ta chỉ đi qua các phần tử trong adj[u]:

~~~text
for each v in adj[u]:
    process(v)
~~~

Số phần tử được duyệt là \(\deg^+(u)\) với đồ thị có hướng, hoặc \(\deg(u)\) với đồ thị vô hướng. Vì vậy:

\[
T_{\mathrm{neighbors}}(u)=\Theta(\deg(u))
\]

Nếu u không có láng giềng, vòng lặp không thực hiện lần nào. Thuật toán không phải kiểm tra các đỉnh không liên quan đến u.

### 2.3. Ưu điểm và giới hạn

Ưu điểm:

- Bộ nhớ tỷ lệ với số đỉnh và số cạnh thực tế.
- Duyệt láng giềng chỉ tốn thời gian theo bậc của đỉnh.
- Duyệt toàn bộ cạnh có thể thực hiện trong \(O(V+E)\).
- Phù hợp với BFS, DFS và nhiều thuật toán trên đồ thị thưa.
- Dễ lưu trọng số hoặc thuộc tính cạnh trong mỗi phần tử danh sách.

Giới hạn:

- Kiểm tra một cạnh cụ thể \(u\to v\) có tồn tại hay không cần tìm v trong adj[u], thường tốn \(O(\deg(u))\).
- Xóa một cạnh cần tìm phần tử trong danh sách, trừ khi cấu trúc có chỉ mục phụ.
- Dữ liệu danh sách có thể phân tán trong bộ nhớ tùy cách cấp phát.
- Trên đồ thị dày, số phần tử lưu vẫn là Θ(V²), đôi khi có overhead lớn hơn ma trận liên tục.

## 3. Ma trận kề

Ma trận kề là ma trận vuông V × V. Ô tại hàng u, cột v biểu diễn quan hệ cạnh từ u đến v.

Với đồ thị không trọng số:

\[
A[u][v]=
\begin{cases}
1,&\text{nếu có cạnh }u\to v\\
0,&\text{nếu không có cạnh }u\to v
\end{cases}
\]

Với đồ thị vô hướng, ma trận đối xứng:

\[
A[u][v]=A[v][u]
\]

Ví dụ dùng cùng đồ thị vô hướng ở phần trước:

| A | 0 | 1 | 2 | 3 |
|---|---:|---:|---:|---:|
| **0** | 0 | 1 | 1 | 0 |
| **1** | 1 | 0 | 0 | 1 |
| **2** | 1 | 0 | 0 | 1 |
| **3** | 0 | 1 | 1 | 0 |

Mã giả:

~~~text
matrix = V by V array filled with 0

add_undirected_edge(u, v):
    matrix[u][v] = 1
    matrix[v][u] = 1
~~~

Với đồ thị có hướng, chỉ gán matrix[u][v] = 1. Không tự động gán chiều ngược lại.

### 3.1. Chi phí bộ nhớ

Ma trận luôn có V² ô, kể cả khi đồ thị không có cạnh:

\[
S_{\mathrm{matrix}}=\Theta(V^2)
\]

Nếu mỗi ô dùng một bit, phần dữ liệu lý thuyết là V² bit; cài đặt thông thường có thể dùng byte hoặc số nguyên cho mỗi ô và cần thêm bộ nhớ phụ cho mảng. Dù dùng kiểu lưu nào, số ô vẫn là Θ(V²).

Đối với đồ thị thưa, phần lớn ô có giá trị 0. Các ô này vẫn chiếm chỗ trong ma trận đặc.

### 3.2. Chi phí liệt kê láng giềng

Để tìm tất cả đỉnh v kề với u, phải quét toàn bộ hàng u:

~~~text
for v = 0 to V - 1:
    if matrix[u][v] != 0:
        process(v)
~~~

Vòng lặp kiểm tra V ô, dù u chỉ có một hoặc hai láng giềng. Vì vậy:

\[
T_{\mathrm{neighbors}}(u)=\Theta(V)
\]

Chi phí này khác với danh sách kề, vốn là Θ(deg(u)).

### 3.3. Ưu điểm và giới hạn

Ưu điểm:

- Kiểm tra cạnh \(u\to v\) trực tiếp trong \(O(1)\).
- Cấu trúc đơn giản, truy cập ô theo hai chỉ số.
- Phù hợp với đồ thị dày khi phần lớn cặp đỉnh có cạnh.
- Dễ biểu diễn đồ thị có trọng số bằng cách lưu trọng số trong ô.
- Một số phép toán đại số trên ma trận có thể được áp dụng trong bài toán đặc thù.

Giới hạn:

- Luôn cần Θ(V²) bộ nhớ.
- Duyệt láng giềng của một đỉnh luôn quét V ô theo cách cài đặt chuẩn.
- Duyệt tất cả cạnh bằng cách quét ma trận tốn Θ(V²).
- Thêm một đỉnh thường đòi hỏi mở rộng nhiều hàng và cột; có thể phải cấp phát ma trận mới.
- Với đồ thị thưa, nhiều ô trống tạo ra công việc và bộ nhớ không cần thiết.

## 4. So sánh trực tiếp trong phép duyệt láng giềng

Điểm khác biệt quan trọng nhất của bài học nằm ở vòng lặp xử lý láng giềng.

Giả sử đồ thị có V đỉnh và đỉnh u có d láng giềng.

**Danh sách kề:**

~~~text
for each v in adj[u]:
    process(v)
~~~

Số lượt là d, nên thời gian Θ(d).

**Ma trận kề:**

~~~text
for v = 0 to V - 1:
    if matrix[u][v] == 1:
        process(v)
~~~

Số lượt kiểm tra luôn là V, nên thời gian Θ(V).

Nếu d rất nhỏ so với V, danh sách kề tiết kiệm đáng kể công việc. Nếu d gần V, hai cách có số lượt cùng bậc, nhưng ma trận có thể có locality bộ nhớ tốt hơn và kiểm tra cạnh trực tiếp.

### 4.1. Ví dụ đồ thị thưa

Giả sử V = 1.000.000 và một đỉnh u có 3 láng giềng.

- Danh sách kề kiểm tra 3 phần tử.
- Ma trận kề kiểm tra 1.000.000 ô.

Sự khác biệt là rất lớn. Ma trận còn cần khoảng \(10^{12}\) ô, vượt quá khả năng lưu trữ thông thường nếu mỗi ô dùng ít nhất một byte.

### 4.2. Ví dụ đồ thị dày

Giả sử V = 1.000 và mỗi đỉnh có gần 900 láng giềng.

- Danh sách kề duyệt khoảng 900 phần tử.
- Ma trận kề quét 1.000 ô.

Hai chi phí cùng bậc Θ(V). Ma trận có thể có lợi về bố trí bộ nhớ liên tục, trong khi danh sách kề chỉ lưu cạnh hiện có. Quyết định thực tế còn phụ thuộc kiểu dữ liệu, bộ nhớ cache và các thao tác khác mà ứng dụng cần.

### 4.3. Bảng so sánh các thao tác

| Thao tác | Danh sách kề | Ma trận kề |
|---|---:|---:|
| Bộ nhớ | \(O(V+E)\) | \(\Theta(V^2)\) |
| Duyệt láng giềng của u | \(\Theta(\deg(u))\) | \(\Theta(V)\) |
| Kiểm tra cạnh u → v | \(O(\deg(u))\) khi tìm trong danh sách | \(O(1)\) |
| Duyệt tất cả cạnh | \(O(V+E)\) | \(\Theta(V^2)\) |
| Lấy bậc ra của u | \(O(\deg(u))\) hoặc O(1) nếu lưu sẵn | \(\Theta(V)\) khi đếm hàng |
| Thêm cạnh có sẵn danh sách | Thường O(1) amortized khi append | O(1) khi hai chỉ số đã tồn tại |
| Xóa cạnh | Thường phải tìm phần tử | O(1) để xóa ô |
| Mở rộng thêm đỉnh | Thêm danh sách mới, thường rẻ | Cần thêm hàng và cột |

Các cận của danh sách kề khi xóa hoặc kiểm tra cạnh giả định phải tìm trong danh sách của u. Nếu có cấu trúc phụ như hash set cho từng đỉnh, chi phí có thể thay đổi nhưng bộ nhớ và overhead cũng tăng.

### 4.4. Bậc vào trong đồ thị có hướng

Nếu danh sách kề chỉ lưu cạnh đi ra, để lấy bậc vào của v ta phải kiểm tra các danh sách khác, trừ khi lưu thêm danh sách cạnh vào.

Ma trận có thể lấy bậc vào bằng cách quét cột v trong Θ(V), còn bậc ra bằng cách quét hàng v trong Θ(V).

Nếu thuật toán thường xuyên cần cả hai hướng, có thể duy trì hai danh sách: outAdj[u] và inAdj[v]. Khi đó bộ nhớ vẫn O(V+E), với mỗi cạnh được lưu trong hai cấu trúc chỉ mục.

## 5. BFS trên hai cách biểu diễn

BFS (Breadth-First Search) duyệt đồ thị theo từng lớp khoảng cách tính từ một đỉnh nguồn. Mỗi khi lấy một đỉnh u khỏi hàng đợi, thuật toán xét các láng giềng của u và đưa các đỉnh chưa thăm vào hàng đợi.

### 5.1. BFS với danh sách kề

~~~text
BFS-ADJ-LIST(adj, source):
    for each vertex v:
        visited[v] = false
        distance[v] = INF

    visited[source] = true
    distance[source] = 0
    queue.push(source)

    while queue is not empty:
        u = queue.pop_front()

        for each v in adj[u]:
            if not visited[v]:
                visited[v] = true
                distance[v] = distance[u] + 1
                queue.push_back(v)
~~~

Mỗi đỉnh được đưa vào hàng đợi tối đa một lần. Mỗi danh sách láng giềng được quét khi đỉnh tương ứng được lấy ra. Trên một lần BFS từ nguồn, nếu R là số đỉnh đạt tới và E_R là số cạnh đi ra từ các đỉnh được mở rộng, thời gian là:

\[
O(V+E_R)
\]

Biểu thức O(V) bao gồm việc khởi tạo visited và distance cho toàn bộ đỉnh. Nếu chỉ khởi tạo lười cho các đỉnh được gặp, phần khởi tạo có thể tỷ lệ với R, nhưng cài đặt mảng thường khởi tạo V phần tử.

Khi duyệt toàn bộ đồ thị bằng cách chạy BFS từ mỗi đỉnh chưa thăm, mỗi đỉnh được xử lý một lần và mỗi cạnh được xét số lần hằng số (một lần với đồ thị có hướng theo danh sách đi ra, hai lần với đồ thị vô hướng). Tổng thời gian:

\[
O(V+E)
\]

### 5.2. BFS với ma trận kề

~~~text
BFS-ADJ-MATRIX(matrix, source):
    for each vertex v:
        visited[v] = false
        distance[v] = INF

    visited[source] = true
    distance[source] = 0
    queue.push(source)

    while queue is not empty:
        u = queue.pop_front()

        for v = 0 to V - 1:
            if matrix[u][v] != 0 and not visited[v]:
                visited[v] = true
                distance[v] = distance[u] + 1
                queue.push_back(v)
~~~

Mỗi lần mở rộng một đỉnh u, thuật toán quét V ô của hàng u. Nếu BFS mở rộng R đỉnh, phần quét ma trận tốn Θ(RV). Với BFS toàn đồ thị có thể R = V, nên:

\[
T_{\mathrm{BFS,matrix}}(V)=\Theta(V^2)
\]

Đối với đồ thị có hướng, hàng u thể hiện các cạnh đi ra từ u. Nếu muốn duyệt cạnh đi vào u, cần quét cột u hoặc dùng ma trận chuyển vị.

### 5.3. Ví dụ cùng đồ thị

Với đồ thị có 5 đỉnh nhưng chỉ có 4 cạnh, danh sách kề chỉ quét tổng số phần tử bằng khoảng hai lần số cạnh nếu là đồ thị vô hướng. Ma trận kề quét 5 ô cho mỗi đỉnh được mở rộng.

Kết quả BFS giống nhau vì hai cấu trúc biểu diễn cùng tập cạnh. Khác biệt nằm ở số ô hoặc phần tử phải kiểm tra để tìm các láng giềng.

## 6. DFS trên hai cách biểu diễn

DFS (Depth-First Search) đi sâu theo một nhánh trước khi quay lui. DFS có thể cài bằng đệ quy hoặc stack tường minh. Cấu trúc vòng lặp duyệt láng giềng có cùng khác biệt như BFS.

### 6.1. DFS với danh sách kề

~~~text
DFS-LIST(adj, u):
    visited[u] = true

    for each v in adj[u]:
        if not visited[v]:
            DFS-LIST(adj, v)
~~~

Mỗi đỉnh được thăm tối đa một lần. Mỗi danh sách kề của đỉnh được thăm được quét một lần. Nếu chạy DFS trên toàn đồ thị:

\[
T_{\mathrm{DFS,list}}=O(V+E)
\]

Bộ nhớ phụ gồm mảng visited O(V) và stack đệ quy. Độ sâu stack có thể O(V) trong trường hợp đồ thị tạo thành một đường dài.

### 6.2. DFS với ma trận kề

~~~text
DFS-MATRIX(matrix, u):
    visited[u] = true

    for v = 0 to V - 1:
        if matrix[u][v] != 0 and not visited[v]:
            DFS-MATRIX(matrix, v)
~~~

Mỗi đỉnh được thăm một lần và mỗi lần thăm quét V ô. Với toàn đồ thị:

\[
T_{\mathrm{DFS,matrix}}=\Theta(V^2)
\]

Ma trận không làm thay đổi logic DFS; nó làm tăng số lần kiểm tra để liệt kê láng giềng khi đồ thị thưa.

### 6.3. Đồ thị không liên thông

Nếu chỉ gọi BFS hoặc DFS từ một nguồn, thuật toán chỉ thăm thành phần liên thông chứa nguồn. Nếu muốn duyệt mọi thành phần, cần vòng lặp ngoài:

~~~text
for each vertex v:
    if not visited[v]:
        DFS(v)
~~~

Với danh sách kề, tổng thời gian vẫn O(V+E). Với ma trận kề, vòng lặp mở rộng các đỉnh sẽ quét hàng tương ứng, tổng thời gian Θ(V²) khi duyệt đủ V đỉnh.

## 7. Đồ thị có trọng số và cách lưu cạnh

Với đồ thị có trọng số, danh sách kề lưu cặp (đỉnh kề, trọng số):

~~~text
adj[u].append((v, weight))
~~~

Khi duyệt:

~~~text
for each (v, w) in adj[u]:
    process(v, w)
~~~

Chi phí vẫn tỷ lệ với số cạnh đi ra của u, miễn là xử lý trọng số có chi phí hằng số.

Trong ma trận trọng số, ô matrix[u][v] lưu trọng số của cạnh u → v. Cần phân biệt “không có cạnh” với “cạnh có trọng số bằng 0”.

Không nên dùng 0 làm ký hiệu không có cạnh nếu đồ thị cho phép cạnh trọng số 0. Có thể dùng:

- Một giá trị sentinel không thể là trọng số hợp lệ, nếu miền dữ liệu cho phép.
- Một ma trận presence riêng để đánh dấu cạnh.
- Một kiểu dữ liệu tùy chọn có hai trạng thái: có cạnh và không có cạnh.

Ví dụ:

~~~text
hasEdge[u][v] = true
weight[u][v] = 0
~~~

biểu diễn một cạnh có trọng số 0 mà không nhầm với ô trống.

### 7.1. Cạnh song song

Trong đa đồ thị, có thể có nhiều cạnh cùng nối u và v.

- Danh sách kề có thể lưu nhiều mục (v, weight), mỗi mục tương ứng một cạnh.
- Ma trận Boolean chỉ biểu diễn có hoặc không có ít nhất một cạnh, nên làm mất thông tin số cạnh.
- Ma trận trọng số một ô chỉ giữ được một giá trị; nếu có nhiều cạnh, cần quy tắc gộp như trọng số nhỏ nhất, lớn nhất hoặc lưu một danh sách trong ô.

Cách biểu diễn phải giữ đúng ngữ nghĩa của bài toán. Nếu thuật toán cần xét từng cạnh song song, không thể gộp chúng tùy tiện.

### 7.2. Khuyên và đồ thị vô hướng

Khuyên là cạnh nối một đỉnh với chính nó. Trong danh sách kề, khuyên có thể xuất hiện một lần hoặc hai lần tùy quy ước cài đặt; cần nhất quán khi tính bậc.

Trong ma trận, khuyên được biểu diễn tại ô đường chéo A[u][u]. Với đồ thị vô hướng, ma trận vẫn đối xứng.

Nếu dùng đẳng thức tổng bậc bằng 2E, cần áp dụng quy ước đếm khuyên nhất quán: khuyên đóng góp hai vào bậc của đỉnh trong định nghĩa đồ thị vô hướng chuẩn.

## 8. Đồ thị thưa và đồ thị dày: chọn biểu diễn nào?

Một quy tắc thực dụng:

- Đồ thị thưa, thường xuyên duyệt láng giềng: ưu tiên danh sách kề.
- Đồ thị dày, thường xuyên kiểm tra cạnh bất kỳ: ma trận kề có thể phù hợp.
- Đồ thị có số đỉnh thay đổi thường xuyên: danh sách kề thường dễ mở rộng hơn.
- Bài toán cần truy vấn trọng số cạnh liên tục: ma trận có thể cho truy cập trực tiếp, nếu V² ô nằm trong giới hạn bộ nhớ.

### 8.1. So sánh bộ nhớ theo mật độ

Với đồ thị đơn vô hướng, E tối đa là V(V−1)/2. Nếu E = O(V), danh sách kề dùng O(V) bộ nhớ, trong khi ma trận vẫn dùng Θ(V²).

Nếu E = Θ(V²), danh sách kề và ma trận đều dùng Θ(V²) bộ nhớ theo bậc tiệm cận. Tuy nhiên, hằng số khác nhau:

- Danh sách kề lưu đầu mút và có thể có con trỏ hoặc metadata cho từng cạnh.
- Ma trận lưu một ô cho từng cặp đỉnh; nếu dùng bitset, có thể lưu rất gọn.
- Mảng ma trận liên tục có thể có locality tốt hơn khi quét hàng.
- Danh sách kề tránh lưu các ô không có cạnh.

Không có ngưỡng mật độ duy nhất áp dụng cho mọi hệ thống. Điểm chuyển phụ thuộc kiểu lưu trữ, kích thước V, giới hạn RAM, chi phí cấp phát và thao tác chủ đạo.

### 8.2. Ví dụ ước lượng bộ nhớ

Giả sử V = 100.000 và E = 300.000 trong đồ thị vô hướng:

- Danh sách kề lưu khoảng 600.000 mục láng giềng, cộng V danh sách.
- Ma trận có \(10^{10}\) ô.

Ngay cả khi mỗi ô ma trận chỉ dùng một byte, riêng ma trận đã cần khoảng 10 GB theo đơn vị thập phân. Một mảng số nguyên 4 byte mỗi ô cần khoảng 40 GB. Danh sách kề phù hợp hơn nhiều với đồ thị thưa này.

Ngược lại, nếu V chỉ vài nghìn và phần lớn cặp đỉnh đều có cạnh, ma trận có thể vừa bộ nhớ và làm các truy vấn cạnh đơn giản hơn.

### 8.3. Ma trận bit và biểu diễn nén

Nếu chỉ cần biết cạnh có tồn tại hay không, có thể dùng bitset: mỗi ô là một bit. Bộ nhớ lý thuyết giảm xuống \(V^2\) bit, tương đương \(O(V^2/w)\) từ máy với word size w.

Khi quét một hàng bitset, có thể xử lý nhiều khả năng cạnh trong một phép toán từ máy và dùng thao tác tìm bit 1 để liệt kê láng giềng. Cận thực tế có thể tốt hơn ma trận Boolean lưu từng byte, nhưng chi phí phụ thuộc thao tác bit, căn chỉnh và cách liệt kê bit đặt.

Bitset vẫn có không gian biểu diễn bậc hai theo V; nó không biến ma trận thành biểu diễn thưa O(V+E).

## 9. Tác động đến các thuật toán đồ thị khác

Lựa chọn biểu diễn ảnh hưởng nhiều thuật toán ngoài BFS và DFS.

### 9.1. Kiểm tra cạnh và thuật toán cần truy vấn trực tiếp

Nếu thuật toán thường xuyên hỏi “có cạnh u → v không?”, ma trận kề có ưu thế \(O(1)\). Với danh sách kề, cần tìm v trong adj[u], thường O(deg(u)).

Ví dụ, một thuật toán kiểm tra mọi cặp đỉnh có thể thực hiện V² truy vấn. Nếu dùng danh sách kề và mỗi truy vấn phải tìm tuyến tính, chi phí có thể tăng rất lớn. Khi đó, ma trận hoặc một tập băm cho mỗi đỉnh có thể phù hợp hơn.

### 9.2. Duyệt tất cả cạnh

Các thuật toán như Kruskal cần xử lý danh sách cạnh. Từ danh sách kề, có thể tạo danh sách cạnh trong O(V+E), nhưng với đồ thị vô hướng cần tránh ghi mỗi cạnh hai lần, chẳng hạn chỉ lấy khi u < v.

Từ ma trận, phải quét O(V²) ô để tìm cạnh. Với đồ thị dày, điều này cùng bậc số cạnh; với đồ thị thưa, đây là lãng phí.

### 9.3. Dijkstra

Với danh sách kề, Dijkstra thường duyệt các cạnh đi ra từ đỉnh vừa được lấy khỏi hàng đợi ưu tiên. Một cận phổ biến với heap nhị phân là:

\[
O((V+E)\log V)
\]

hoặc cách viết chặt hơn tùy mô hình thao tác heap.

Với ma trận kề và cách chọn đỉnh có khoảng cách nhỏ nhất bằng quét tuyến tính, Dijkstra có thể chạy O(V²). Trên đồ thị dày với E = Θ(V²), đây có thể là lựa chọn hợp lý; trên đồ thị thưa, danh sách kề cùng heap thường tiết kiệm hơn.

Không thể chỉ nhìn tên thuật toán mà bỏ qua cấu trúc dữ liệu: cùng một ý tưởng Dijkstra có thể có cận thời gian khác nhau tùy biểu diễn và hàng đợi ưu tiên.

### 9.4. Prim

Prim có thể cài bằng ma trận kề với phép chọn đỉnh O(V) mỗi lượt, cho tổng O(V²). Với danh sách kề và heap, một cận thường gặp là O(E log V). Vì vậy, ma trận có thể cạnh tranh trên đồ thị dày, còn danh sách kề thường phù hợp hơn với đồ thị thưa.

### 9.5. Truy vấn đường đi và ma trận kề lũy thừa

Một số bài toán dùng phép nhân ma trận để đếm số đường đi có độ dài cố định hoặc nghiên cứu tính chất đại số của đồ thị. Khi đó ma trận có ý nghĩa toán học riêng, không chỉ là một cách lưu cạnh. Tuy nhiên, phép nhân ma trận có chi phí đáng kể và chỉ phù hợp với bài toán có cấu trúc tương ứng.

## 10. Tính đúng đắn khi duyệt láng giềng

Dù dùng danh sách hay ma trận, BFS/DFS cần duy trì các nguyên tắc:

1. Mỗi đỉnh được đánh dấu đã thăm đúng thời điểm.
2. Chỉ xét các cạnh thực sự tồn tại.
3. Với đồ thị có hướng, duyệt đúng chiều cần thiết.
4. Với đồ thị vô hướng, hiểu rằng mỗi cạnh xuất hiện từ cả hai đầu trong danh sách kề.
5. Không đưa một đỉnh vào hàng đợi nhiều lần nếu thuật toán dùng visited để bảo đảm mỗi đỉnh chỉ được mở rộng một lần.
6. Xử lý các thành phần không liên thông nếu yêu cầu duyệt toàn đồ thị.

### 10.1. Đánh dấu khi đưa vào hàng đợi

Trong BFS, nên đánh dấu visited ngay khi đưa v vào hàng đợi, không chờ đến khi lấy v ra. Nếu đánh dấu quá muộn, nhiều tiền nhiệm có thể cùng đưa v vào hàng đợi, tạo bản sao và làm tăng bộ nhớ hoặc số lần xử lý.

Mã giả chuẩn:

~~~text
if not visited[v]:
    visited[v] = true
    parent[v] = u
    distance[v] = distance[u] + 1
    queue.push_back(v)
~~~

### 10.2. Ma trận đối xứng không có nghĩa là duyệt hai lần

Trong đồ thị vô hướng, A[u][v] = A[v][u]. Khi BFS mở rộng u, thuật toán quét hàng u; khi sau đó mở rộng v, nó quét hàng v. Cạnh được kiểm tra ở cả hai hướng, tương tự danh sách kề lưu hai mục cho một cạnh vô hướng.

Điều này không làm sai BFS vì visited ngăn thăm lại đỉnh đã được khám phá. Nhưng khi đếm số lần duyệt cạnh, phải nói rõ đang đếm mỗi cạnh vô hướng một lần hay mỗi hướng kề một lần.

## 11. Độ phức tạp tổng quát của phép duyệt láng giềng

Gọi \(N(u)\) là tập láng giềng mà thuật toán cần xét của đỉnh u.

Với danh sách kề, chi phí mở rộng u là:

\[
\Theta(|N(u)|)
\]

Với ma trận kề, chi phí mở rộng u theo cách quét hàng là:

\[
\Theta(V)
\]

Nếu thuật toán mở rộng tập đỉnh R, tổng chi phí quét láng giềng:

**Danh sách kề:**

\[
O\left(\sum_{u\in R}\deg(u)\right)
\]

**Ma trận kề:**

\[
\Theta(RV)
\]

Cộng chi phí khởi tạo mảng V phần tử nếu cần:

\[
T_{\mathrm{list}}=O(V+E_R),\qquad
T_{\mathrm{matrix}}=\Theta(V+RV)
\]

Nếu duyệt toàn bộ đồ thị, R = V:

\[
T_{\mathrm{list}}=O(V+E)
\]

\[
T_{\mathrm{matrix}}=\Theta(V^2)
\]

Các công thức trên giả định mỗi lần kiểm tra cạnh và xử lý một láng giềng tốn O(1). Nếu xử lý trọng số lớn, dữ liệu ngoài bộ nhớ hoặc phép tính phụ tốn D, phải nhân hoặc cộng D vào mô hình.

### 11.1. Vì sao O(V+E) là cận chặt tự nhiên cho danh sách kề?

Trong một lần duyệt toàn đồ thị, mỗi đỉnh được đánh dấu và xử lý một số lần hằng số, tạo thành O(V). Mỗi mục láng giềng được quét một số lần hằng số, tổng số mục là O(E) với đồ thị có hướng hoặc 2E với đồ thị vô hướng.

Do đó tổng công việc là O(V+E). Trong trường hợp cần đọc toàn bộ biểu diễn và có V đỉnh, E cạnh, đây cũng là cận tự nhiên theo kích thước đầu vào.

### 11.2. Đồ thị thưa và đồ thị dày làm thay đổi ý nghĩa cận

Nếu E = O(V), thời gian danh sách kề là O(V), còn ma trận vẫn O(V²). Nếu E = Θ(V²), cả hai biểu diễn có thể dẫn đến thời gian Θ(V²) khi duyệt toàn đồ thị.

Điều đó không có nghĩa hai biểu diễn luôn tương đương trên đồ thị dày: ma trận vẫn cho kiểm tra cạnh O(1), còn danh sách kề có thể có overhead lưu từng cạnh. Nhưng về phép duyệt toàn bộ láng giềng, số phần tử phải xử lý đều cùng bậc V² khi đồ thị dày.

## 12. Cập nhật đồ thị và lựa chọn cấu trúc phụ

Nếu đồ thị thay đổi liên tục, cần tính chi phí thêm/xóa cạnh và cập nhật chỉ mục.

### 12.1. Thêm cạnh

Với danh sách kề dùng vector động, thêm một cạnh đi ra từ u thường là O(1) amortized khi append, nhưng có thể có lần cấp phát lại O(deg(u)). Với đồ thị vô hướng, cần thêm hai mục.

Với ma trận, nếu các đỉnh đã được cấp chỉ số và ma trận đã cấp phát, gán một ô là O(1). Nhưng nếu thêm một đỉnh mới, phải mở rộng hàng và cột; với mảng đặc, có thể phải tạo ma trận mới kích thước lớn hơn.

### 12.2. Xóa cạnh

Với ma trận, xóa cạnh là gán ô thành trạng thái không có cạnh, O(1). Với danh sách kề, phải tìm mục tương ứng và xóa nó; nếu dùng vector, xóa giữa danh sách cần dịch các phần tử phía sau, hoặc có thể thay bằng phần tử cuối nếu không cần giữ thứ tự.

Nếu cần cập nhật cạnh nhanh và duyệt láng giềng nhanh, có thể kết hợp danh sách kề với hash set hoặc cấu trúc chỉ mục. Cấu trúc phụ tăng bộ nhớ nhưng giảm thời gian truy vấn.

### 12.3. Duy trì cả danh sách và ma trận

Một số ứng dụng có thể lưu cả hai biểu diễn:

- Danh sách kề để duyệt nhanh các cạnh hiện có.
- Ma trận hoặc bảng băm để kiểm tra cạnh nhanh.

Cách này có thể hữu ích khi cả hai thao tác đều xuất hiện thường xuyên, nhưng mỗi lần cập nhật cạnh phải đồng bộ hai cấu trúc. Nếu cập nhật một bên mà quên bên kia, thuật toán có thể đọc hai phiên bản đồ thị mâu thuẫn.

Chỉ duy trì hai biểu diễn khi lợi ích truy vấn bù được chi phí bộ nhớ và cập nhật.

## 13. Sai lầm thường gặp

**Cho rằng danh sách kề luôn O(V+E) cho mọi thao tác.** Duyệt toàn đồ thị có cận đó; kiểm tra một cạnh cụ thể trong danh sách tuyến tính có thể tốn O(deg(u)).

**Cho rằng ma trận kề chỉ tốn O(E).** Ma trận có V² ô dù chỉ có vài cạnh.

**Dùng ma trận nhưng phân tích duyệt láng giềng là O(deg(u)).** Nếu quét cả hàng, thuật toán thực hiện V phép kiểm tra, không phải chỉ số cạnh tồn tại.

**Dùng danh sách kề nhưng tính BFS là O(V²) mà không có lý do.** Nếu chỉ duyệt các mục cạnh hiện có, tổng thời gian chuẩn là O(V+E).

**Quên cạnh vô hướng được lưu hai lần trong danh sách.** Điều này ảnh hưởng số mục lưu và cách đếm lượt quét, dù bậc tiệm cận vẫn O(V+E).

**Quên chiều cạnh trong đồ thị có hướng.** Danh sách đi ra không tự chứa các cạnh đi vào; ma trận cần chọn đúng hàng hoặc cột.

**Dùng 0 làm ký hiệu không có cạnh trong ma trận trọng số khi có cạnh trọng số 0.** Cần sentinel riêng hoặc ma trận presence.

**Gộp cạnh song song mà không kiểm tra yêu cầu bài toán.** Một ô ma trận đơn không thể lưu mọi cạnh song song nếu thuật toán cần xét riêng từng cạnh.

**Kết luận ma trận luôn tốt hơn vì kiểm tra cạnh O(1).** Nếu thuật toán chủ yếu duyệt láng giềng trong đồ thị thưa, chi phí quét V ô có thể áp đảo.

**Kết luận danh sách kề luôn tốt hơn vì tiết kiệm bộ nhớ.** Với đồ thị dày hoặc truy vấn cạnh ngẫu nhiên liên tục, ma trận có thể phù hợp hơn.

**Bỏ qua khởi tạo và locality khi benchmark.** Khởi tạo ma trận tốn Θ(V²); quét hàng liên tục có locality tốt. Cần đo cả giai đoạn xây dựng và truy vấn theo workload.

**Duy trì hai cấu trúc nhưng cập nhật không đồng bộ.** Danh sách và ma trận có thể mô tả hai đồ thị khác nhau nếu một lần thêm/xóa cạnh chỉ cập nhật một bên.

## 14. Quy trình chọn và phân tích biểu diễn

Khi giải bài toán đồ thị, hãy đi theo trình tự:

1. **Xác định loại đồ thị:** có hướng hay vô hướng, có trọng số hay không, có cạnh song song hoặc khuyên không.
2. **Đếm quy mô:** số đỉnh V, số cạnh E và mật độ tương đối so với V².
3. **Liệt kê thao tác chủ đạo:** duyệt láng giềng, kiểm tra cạnh, thêm/xóa cạnh hay duyệt toàn bộ cạnh.
4. **Ước lượng bộ nhớ:** danh sách O(V+E), ma trận Θ(V²), có tính overhead cài đặt.
5. **Phân tích vòng duyệt:** danh sách chạy theo deg(u); ma trận quét V ô cho mỗi đỉnh mở rộng.
6. **Tính độ phức tạp thuật toán:** cộng số đỉnh, số cạnh hoặc số ô ma trận thực sự được kiểm tra.
7. **Kiểm tra ngữ nghĩa:** chiều cạnh, trọng số 0, cạnh song song, khuyên và quy ước bậc.
8. **Cân nhắc cấu trúc phụ:** hash set, danh sách vào/ra hoặc bitset nếu workload yêu cầu.
9. **Đánh giá cập nhật:** số cạnh thay đổi, chi phí đồng bộ và cấp phát lại.
10. **Benchmark theo dữ liệu thật:** đồ thị thưa/dày, phân bố bậc, kích thước và tỷ lệ truy vấn cạnh.
11. **Báo cáo cả thời gian và bộ nhớ:** không kết luận chỉ từ một phép đo.
12. **Nêu rõ giả định:** mô hình RAM, thao tác cạnh O(1), cách lưu trọng số và cách tính cạnh vô hướng.

## 15. Bài tập tự kiểm tra

**Bài 1.** Một đồ thị có V đỉnh và E cạnh. Vì sao danh sách kề cần O(V+E) bộ nhớ, còn ma trận kề cần Θ(V²)?

**Bài 2.** Đỉnh u có bậc 5 trong đồ thị có 10.000 đỉnh. Chi phí duyệt láng giềng của u theo danh sách kề và ma trận kề là bao nhiêu theo số mục cần kiểm tra?

**Bài 3.** Vì sao BFS dùng danh sách kề có thời gian O(V+E) khi duyệt toàn bộ đồ thị?

**Bài 4.** Vì sao BFS dùng ma trận kề thường có thời gian Θ(V²)?

**Bài 5.** Trong đồ thị có hướng, nếu adj[u] lưu các cạnh đi ra, làm thế nào để lấy các cạnh đi vào v hiệu quả?

**Bài 6.** Vì sao không nên dùng 0 làm ký hiệu “không có cạnh” trong ma trận trọng số nếu cạnh có thể có trọng số 0?

**Bài 7.** Một đồ thị vô hướng có E cạnh. Danh sách kề lưu bao nhiêu mục láng giềng nếu không có khuyên và mỗi cạnh được lưu ở cả hai đầu?

**Bài 8.** Khi nào ma trận kề có thể phù hợp hơn danh sách kề dù cần Θ(V²) bộ nhớ?

**Bài 9.** Nếu một thuật toán chỉ mở rộng R đỉnh bằng ma trận kề, chi phí quét hàng là bao nhiêu?

**Bài 10.** Vì sao kiểm tra cạnh O(1) của ma trận không đồng nghĩa BFS trên ma trận là O(V+E)?

**Bài 11.** Một đồ thị có V = 100.000, E = 300.000. Nên ưu tiên biểu diễn nào và vì sao?

**Bài 12.** Nếu ứng dụng duy trì cả danh sách kề và ma trận, điều kiện cập nhật nào phải được bảo đảm?

### Gợi ý đáp án

1. Danh sách kề lưu V danh sách và tổng cộng O(E) mục cạnh; ma trận cấp phát một ô cho mọi cặp đỉnh nên có V² ô.
2. Danh sách kề kiểm tra 5 mục. Ma trận quét 10.000 ô của hàng u.
3. Mỗi đỉnh được xử lý O(1) lần và mỗi mục cạnh được quét O(1) lần; tổng là O(V+E).
4. Mỗi đỉnh được mở rộng quét V ô. Có V đỉnh nên tổng là Θ(V²).
5. Lưu thêm danh sách cạnh vào inAdj[v], hoặc dùng ma trận để quét cột; danh sách vào giúp thời gian theo bậc vào.
6. Một cạnh có trọng số 0 sẽ bị nhầm với ô không có cạnh. Dùng sentinel không hợp lệ hoặc ma trận presence riêng.
7. 2E mục, vì mỗi cạnh xuất hiện trong danh sách của hai đầu mút.
8. Đồ thị dày, cần kiểm tra cạnh liên tục, V vừa đủ nhỏ hoặc cần truy cập ma trận trực tiếp.
9. Θ(RV), cộng O(V) nếu khởi tạo các mảng trạng thái trên toàn bộ đỉnh.
10. BFS còn phải liệt kê mọi láng giềng của mỗi đỉnh. Ma trận quét V ô mỗi lần mở rộng, nên tổng là Θ(V²) khi duyệt toàn đồ thị.
11. Danh sách kề, vì E nhỏ so với V²; ma trận cần 10¹⁰ ô.
12. Mọi lần thêm, xóa hoặc đổi trọng số cạnh phải cập nhật cả hai cấu trúc nhất quán.

## Kết luận

Danh sách kề và ma trận kề biểu diễn cùng một đồ thị nhưng có chi phí rất khác khi liệt kê láng giềng. Danh sách kề duyệt đúng các cạnh hiện có, nên chi phí của một đỉnh là Θ(deg(u)) và BFS/DFS toàn đồ thị thường là O(V+E). Ma trận kề quét V ô cho mỗi đỉnh được mở rộng, nên BFS/DFS toàn đồ thị thường là Θ(V²), đổi lại kiểm tra một cạnh trực tiếp trong O(1).

Hãy chọn biểu diễn dựa trên mật độ đồ thị, thao tác chủ đạo, giới hạn bộ nhớ và kiểu truy vấn. Với đồ thị thưa và thuật toán thường xuyên duyệt láng giềng, danh sách kề thường tiết kiệm cả bộ nhớ lẫn thời gian. Với đồ thị dày hoặc nhiều truy vấn kiểm tra cạnh, ma trận có thể phù hợp. Khi phân tích, luôn đếm đúng số mục hoặc số ô mà vòng lặp thực sự kiểm tra, đồng thời giữ rõ các giả định về hướng cạnh, trọng số, cạnh song song và khởi tạo dữ liệu.
