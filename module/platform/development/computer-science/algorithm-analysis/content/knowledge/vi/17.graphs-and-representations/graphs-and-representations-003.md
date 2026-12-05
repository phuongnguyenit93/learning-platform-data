# BFS và DFS theo biểu diễn đồ thị

Tìm kiếm theo chiều rộng (Breadth-First Search, BFS) và tìm kiếm theo chiều sâu (Depth-First Search, DFS) là hai cách duyệt cơ bản trên đồ thị. Cả hai đều đánh dấu đỉnh đã thăm để tránh xử lý lặp vô hạn khi đồ thị có chu trình. Tuy nhiên, thời gian chạy của chúng phụ thuộc mạnh vào cách biểu diễn đồ thị. Với danh sách kề, một lượt duyệt toàn bộ đồ thị thường tốn \(\Theta(V+E)\); với ma trận kề, thuật toán thường phải quét cả một hàng cho mỗi đỉnh và tốn \(\Theta(V^2)\). Bộ nhớ phụ cũng cần được tách khỏi bộ nhớ lưu đồ thị: BFS dùng hàng đợi, DFS dùng ngăn xếp hoặc ngăn xếp lời gọi đệ quy, còn cả hai thường cần cấu trúc đánh dấu đỉnh.

Bài học thuộc chương **Đồ thị và biểu diễn** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần sử dụng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất, đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài học tập trung vào việc phân tích BFS và DFS theo biểu diễn đồ thị, thay vì chỉ ghi nhớ một cận thời gian chung. Sau bài học, người học có thể:

- Mô tả cơ chế hàng đợi của BFS và ngăn xếp của DFS.
- Phân tích số lần thăm đỉnh và xét cạnh trong từng biểu diễn.
- Phân biệt chi phí trên một thành phần liên thông với chi phí duyệt toàn đồ thị.
- Tính thời gian và bộ nhớ của danh sách kề, ma trận kề, danh sách cạnh và CSR.
- Giải thích vì sao cùng một thuật toán có thể có cận \(O(V+E)\) hoặc \(O(V^2)\).
- Dùng BFS tìm khoảng cách ngắn nhất trong đồ thị không trọng số và dùng DFS cho các tác vụ cấu trúc.
- Nhận diện ảnh hưởng của thứ tự láng giềng, đồ thị có hướng, chu trình và khởi tạo mảng đánh dấu.

## 1. Mô hình đồ thị và ký hiệu

Một đồ thị được ký hiệu:

\[
G=(V,E)
\]

Trong đó:

- \(V\) là tập đỉnh, có \(|V|\) đỉnh.
- \(E\) là tập cạnh, có \(|E|\) cạnh.
- Đồ thị vô hướng có cạnh nối hai đỉnh mà không phân biệt chiều.
- Đồ thị có hướng có cạnh từ một đỉnh nguồn đến một đỉnh đích.

Với đồ thị vô hướng, tổng bậc của tất cả đỉnh bằng \(2|E|\), vì mỗi cạnh đóng góp một đơn vị bậc ở mỗi đầu. Với đồ thị có hướng, tổng bậc ra bằng \(|E|\), và tổng bậc vào cũng bằng \(|E|\).

Trong bài này, \(V\) và \(E\) được dùng làm số lượng đỉnh và cạnh. Khi cần tránh nhầm với tập hợp, ta viết rõ \(|V|\) và \(|E|\).

Một lượt duyệt có thể bắt đầu từ một đỉnh nguồn \(s\), khi đó chỉ những đỉnh đi tới được từ \(s\) mới được thăm. Nếu muốn duyệt toàn bộ đồ thị không liên thông, ta phải khởi động một lượt tìm kiếm mới từ mỗi đỉnh chưa được thăm.

## 2. Trạng thái chung của BFS và DFS

Cả BFS và DFS đều duy trì ít nhất:

- Tập hoặc mảng đánh dấu đỉnh đã thăm.
- Một cấu trúc lưu các đỉnh đang chờ xử lý.
- Có thể có mảng cha để ghi lại cây tìm kiếm.
- Có thể có mảng khoảng cách hoặc thời điểm khám phá/kết thúc.

Một đỉnh cần được đánh dấu ngay khi được đưa vào cấu trúc chờ, không phải đợi đến khi lấy ra xử lý. Cách làm này ngăn cùng một đỉnh được đưa vào hàng đợi hoặc ngăn xếp nhiều lần từ các cạnh khác nhau.

Mã giả khung:

~~~text
visited = all false
mark source as visited
put source into work structure

while work structure is not empty:
    u = remove next vertex
    for each neighbor v of u:
        if v is not visited:
            mark v as visited
            record parent[v] = u
            put v into work structure
~~~

Điểm khác nhau chủ yếu là cách lấy đỉnh kế tiếp:

- BFS dùng hàng đợi FIFO: vào trước, ra trước.
- DFS dùng ngăn xếp LIFO hoặc lời gọi đệ quy: vào sau, xử lý trước.

Thứ tự lấy đỉnh làm thay đổi thứ tự khám phá, cây tìm kiếm và ý nghĩa của kết quả. Nhưng với một biểu diễn mà việc liệt kê láng giềng có tổng chi phí tuyến tính theo số cạnh, cả hai có thể duyệt trong \(O(V+E)\).

## 3. BFS: tìm kiếm theo chiều rộng

BFS xử lý các đỉnh theo từng lớp khoảng cách tính từ nguồn. Trước hết nó thăm nguồn, sau đó các đỉnh cách nguồn một cạnh, rồi các đỉnh cách hai cạnh, tiếp tục như vậy.

Mã giả:

~~~text
BFS(G, source):
    for each vertex v:
        visited[v] = false
        distance[v] = infinity
        parent[v] = NONE

    visited[source] = true
    distance[source] = 0
    queue = empty FIFO queue
    queue.push_back(source)

    while queue is not empty:
        u = queue.pop_front()
        for each v in neighbors(u):
            if not visited[v]:
                visited[v] = true
                distance[v] = distance[u] + 1
                parent[v] = u
                queue.push_back(v)
~~~

### 3.1. Vì sao BFS tìm được đường đi ít cạnh nhất?

Hàng đợi FIFO bảo đảm mọi đỉnh ở khoảng cách \(d\) được lấy ra trước khi một đỉnh ở khoảng cách \(d+1\) được lấy ra. Khi BFS lần đầu khám phá đỉnh \(v\) từ \(u\), ta gán:

\[
dist[v]=dist[u]+1
\]

Do các lớp được xử lý theo thứ tự tăng dần, đường đi được ghi lại qua mảng cha có số cạnh nhỏ nhất từ nguồn đến \(v\). Tính chất này đúng cho đồ thị không trọng số, hoặc khi mọi cạnh có cùng trọng số dương như nhau.

BFS không tự giải bài toán đường đi ngắn nhất với trọng số cạnh tùy ý. Khi trọng số khác nhau, cần thuật toán phù hợp như Dijkstra nếu trọng số không âm, hoặc thuật toán khác tùy điều kiện.

### 3.2. Bất biến và tính đúng đắn

Khi một đỉnh được đưa vào hàng đợi:

- Nó đã được đánh dấu visited.
- Khoảng cách của nó đã được gán.
- Nó được phát hiện từ một đỉnh có khoảng cách nhỏ hơn đúng một đơn vị.

Hàng đợi giữ thứ tự không giảm theo khoảng cách. Vì vậy, khi lấy \(u\) ra, mọi đỉnh có khoảng cách nhỏ hơn hoặc bằng \(dist[u]\) đã được xử lý hoặc đã được đưa vào hàng đợi trước các lớp lớn hơn. Không có đường đi ngắn hơn nào có thể phát hiện \(u\) sau thời điểm đó.

## 4. DFS: tìm kiếm theo chiều sâu

DFS đi sâu theo một nhánh chưa thăm cho đến khi không thể đi tiếp, sau đó quay lui để thử nhánh khác.

Phiên bản đệ quy:

~~~text
DFS(G, u):
    visited[u] = true
    process(u)

    for each v in neighbors(u):
        if not visited[v]:
            parent[v] = u
            DFS(G, v)
~~~

Để mô phỏng đúng thứ tự đệ quy, ngăn xếp tường minh cần giữ cả vị trí láng giềng kế tiếp của mỗi đỉnh:

~~~text
DFSIterative(G, source):
    visited[source] = true
    process(source)
    stack.push(frame(source, first_neighbor_position(source)))

    while stack is not empty:
        (u, position) = stack.top()
        if position has another neighbor v:
            advance top frame to next neighbor
            if not visited[v]:
                visited[v] = true
                parent[v] = u
                process(v)
                stack.push(frame(v, first_neighbor_position(v)))
        else:
            stack.pop()
~~~

Mỗi khung ghi đỉnh hiện tại và vị trí tiếp tục quét danh sách kề. Khi còn láng giềng, thuật toán xử lý một láng giềng rồi có thể đi sâu ngay; khi hết láng giềng, nó lấy khung khỏi stack để quay lui. Cách này mô phỏng thứ tự khám phá của DFS đệ quy với cùng thứ tự láng giềng. Mỗi đỉnh được đưa vào stack một lần và mỗi mục kề được xét một số lần hằng định.

### 4.1. DFS dùng để làm gì?

DFS thường được dùng để:

- Tìm các thành phần liên thông trong đồ thị vô hướng.
- Phát hiện chu trình.
- Tạo thứ tự kết thúc để sắp xếp topo trên đồ thị có hướng không chu trình.
- Tìm thành phần liên thông mạnh bằng các thuật toán dựa trên DFS.
- Phân tích cầu, khớp và các cấu trúc liên thông.
- Duyệt cây hoặc không gian trạng thái có khả năng quay lui.

DFS không bảo đảm đường đi ít cạnh nhất. Đường đi đầu tiên nó tìm thấy phụ thuộc thứ tự láng giềng và có thể dài hơn đường đi ngắn nhất.

## 5. Danh sách kề

Danh sách kề lưu với mỗi đỉnh \(u\) một danh sách các đỉnh kề của \(u\). Với đồ thị có hướng, danh sách thường chứa các đỉnh ở đầu ra từ \(u\). Với đồ thị vô hướng, mỗi cạnh \(\{u,v\}\) được lưu trong danh sách của cả \(u\) và \(v\).

Ví dụ đồ thị vô hướng có các cạnh:

\[
E=\{\{0,1\},\{0,2\},\{1,3\},\{2,3\},\{3,4\}\}
\]

Danh sách kề:

| Đỉnh | Các đỉnh kề |
|---:|---|
| 0 | 1, 2 |
| 1 | 0, 3 |
| 2 | 0, 3 |
| 3 | 1, 2, 4 |
| 4 | 3 |

Một cấu trúc điển hình là mảng gồm \(V\) danh sách. Tổng số mục trong danh sách kề:

- Đồ thị vô hướng: \(2|E|\) mục.
- Đồ thị có hướng: \(|E|\) mục.

Vì vậy, bộ nhớ biểu diễn là:

\[
M_{\text{adj}}=\Theta(V+E)
\]

### 5.1. BFS trên danh sách kề

Khi BFS lấy đỉnh \(u\) ra khỏi hàng đợi, nó duyệt danh sách kề của \(u\). Mỗi đỉnh được đưa vào hàng đợi tối đa một lần vì được đánh dấu ngay khi khám phá. Mỗi mục cạnh trong danh sách kề được kiểm tra đúng một lần trong lượt duyệt.

Với đồ thị vô hướng, tổng số mục cạnh được xét là \(2|E|\); với đồ thị có hướng là \(|E|\). Do đó, nếu khởi tạo mảng visited và các mảng kết quả trong \(O(V)\):

\[
T_{\text{BFS,adj}}=\Theta(V+E)
\]

cho lượt duyệt toàn đồ thị. Nếu chỉ duyệt phần đạt được từ nguồn và visited đã sẵn sàng, chi phí xét phần được thăm là \(O(V_r+E_r)\), với \(V_r,E_r\) là số đỉnh và cạnh trong phần đạt được. Nếu vẫn phải khởi tạo mảng kích thước \(V\), tổng chi phí còn có thêm \(O(V)\).

### 5.2. DFS trên danh sách kề

DFS cũng duyệt danh sách kề của mỗi đỉnh đã thăm. Mỗi đỉnh được khám phá tối đa một lần và mỗi mục cạnh được xét số lần hằng định:

\[
T_{\text{DFS,adj}}=\Theta(V+E)
\]

cho lượt duyệt toàn đồ thị, gồm khởi tạo visited. Ngăn xếp đệ quy hoặc stack tường minh có thể chứa đến \(O(V)\) đỉnh trong trường hợp xấu nhất.

### 5.3. Khi nào danh sách kề có lợi?

Danh sách kề đặc biệt phù hợp với đồ thị thưa, nghĩa là \(E\) nhỏ hơn nhiều so với \(V^2\). Khi đó, nó chỉ lưu các cạnh thực sự tồn tại và thuật toán chỉ quét những láng giềng thực.

Nếu đồ thị dày, số cạnh gần \(V^2\), bộ nhớ và thời gian \(O(V+E)\) cũng có thể tiến đến \(O(V^2)\). Danh sách kề vẫn có thể hữu ích, nhưng lợi thế về dung lượng giảm.

## 6. Ma trận kề

Ma trận kề là mảng hai chiều \(A\) kích thước \(V\times V\):

\[
A[u][v]=
\begin{cases}
1,&\text{nếu có cạnh từ }u\text{ đến }v\\
0,&\text{nếu không có cạnh}
\end{cases}
\]

Với đồ thị vô hướng, ma trận đối xứng. Với đồ thị có hướng, \(A[u][v]\) và \(A[v][u]\) có thể khác nhau.

Bộ nhớ ma trận:

\[
M_{\text{matrix}}=\Theta(V^2)
\]

Kiểm tra có cạnh giữa hai đỉnh cụ thể là \(O(1)\), nhưng tìm mọi láng giềng của \(u\) cần quét cả hàng gồm \(V\) ô:

\[
T_{\text{neighbors}}(u)=\Theta(V)
\]

### 6.1. BFS trên ma trận kề

Khi BFS lấy một đỉnh \(u\) ra khỏi hàng đợi, thuật toán quét \(A[u][0],A[u][1],\ldots,A[u][V-1]\) để tìm các đỉnh kề chưa thăm. Mỗi đỉnh được lấy khỏi hàng đợi tối đa một lần, nhưng mỗi lần như vậy đều quét \(V\) ô.

Nếu duyệt toàn bộ đồ thị:

\[
T_{\text{BFS,matrix}}=\Theta(V^2)
\]

Ngay cả khi đồ thị chỉ có \(O(V)\) cạnh, ma trận vẫn cần quét các ô không có cạnh. Chi phí không giảm theo \(E\).

Nếu chỉ có \(V_r\) đỉnh đạt được từ nguồn, BFS chỉ quét hàng của những đỉnh đó, tốn \(O(V\cdot V_r)\) cho bước liệt kê láng giềng, cộng chi phí khởi tạo visited nếu cần. Trong trường hợp xấu nhất \(V_r=V\), ta thu được \(\Theta(V^2)\).

### 6.2. DFS trên ma trận kề

DFS có cùng vấn đề. Mỗi khi khám phá một đỉnh \(u\), thuật toán phải quét cả hàng để tìm láng giềng. Vì vậy, duyệt toàn đồ thị có thời gian:

\[
T_{\text{DFS,matrix}}=\Theta(V^2)
\]

Ngăn xếp của DFS vẫn có tối đa \(O(V)\) đỉnh, còn ma trận là phần bộ nhớ biểu diễn chính \(O(V^2)\).

### 6.3. Khi nào ma trận kề có lợi?

Ma trận phù hợp khi:

- Đồ thị dày.
- Cần kiểm tra thường xuyên việc có cạnh giữa hai đỉnh.
- Số đỉnh tương đối nhỏ và bộ nhớ \(V^2\) chấp nhận được.
- Các phép toán đại số ma trận hoặc xử lý song song trên hàng/cột có ích.

Ma trận thường kém phù hợp với đồ thị rất thưa nếu mục tiêu là duyệt láng giềng nhanh và tiết kiệm bộ nhớ.

## 7. Danh sách cạnh

Danh sách cạnh lưu trực tiếp các cặp đầu mút:

\[
[(u_1,v_1),(u_2,v_2),\ldots,(u_E,v_E)]
\]

Bộ nhớ lưu danh sách cạnh là \(O(E)\), hoặc \(O(V+E)\) nếu cần thêm cấu trúc ánh xạ đỉnh.

Tuy nhiên, nếu muốn tìm tất cả láng giềng của một đỉnh \(u\) bằng cách quét toàn bộ danh sách cạnh, mỗi lần xử lý một đỉnh có thể tốn \(O(E)\). Nếu làm như vậy cho \(V\) đỉnh:

\[
T_{\text{traversal,edge-list}}=O(VE)
\]

trong một cách triển khai ngây thơ.

Ta có thể chuyển danh sách cạnh thành danh sách kề trong \(O(V+E)\), sau đó BFS/DFS chạy trong \(O(V+E)\). Nếu cần duyệt nhiều lần, chi phí tiền xử lý này thường đáng giá. Nếu chỉ cần một phép xử lý trực tiếp từng cạnh mà không cần tìm láng giềng theo đỉnh, danh sách cạnh có thể là biểu diễn phù hợp.

Điểm cần nhớ: chi phí của BFS/DFS không chỉ phụ thuộc tên thuật toán; nó phụ thuộc khả năng liệt kê láng giềng của biểu diễn.

## 8. CSR: danh sách kề lưu liên tục

Compressed Sparse Row (CSR) lưu đồ thị bằng hai mảng chính:

- offset có \(V+1\) phần tử, xác định đoạn láng giềng của mỗi đỉnh.
- neighbors chứa liên tiếp tất cả đầu mút kề, tổng cộng \(E\) mục với đồ thị có hướng hoặc \(2E\) với đồ thị vô hướng.

Láng giềng của đỉnh \(u\) nằm trong đoạn:

\[
neighbors[offset[u]\ldots offset[u+1])
\]

Tổng bộ nhớ là \(\Theta(V+E)\). Liệt kê láng giềng của \(u\) tốn \(O(\deg(u))\), giống danh sách kề về bậc thời gian. BFS/DFS toàn đồ thị vẫn là \(O(V+E)\).

Ưu điểm của CSR là các mục láng giềng nằm liên tục, giảm chi phí con trỏ và thường cải thiện tính cục bộ bộ nhớ. Đổi lại, việc chèn hoặc xóa cạnh riêng lẻ có thể khó và tốn kém hơn so với cấu trúc danh sách động; CSR phù hợp với đồ thị ít thay đổi sau khi xây dựng.

## 9. So sánh thời gian BFS/DFS theo biểu diễn

Giả sử thuật toán duyệt toàn bộ đồ thị, khởi tạo visited trong \(O(V)\), và xử lý mỗi đỉnh/cạnh trong thời gian hằng số:

| Biểu diễn | Liệt kê láng giềng của \(u\) | BFS toàn đồ thị | DFS toàn đồ thị |
|---|---:|---:|---:|
| Danh sách kề | \(O(\deg(u))\) | \(\Theta(V+E)\) | \(\Theta(V+E)\) |
| CSR | \(O(\deg(u))\) | \(\Theta(V+E)\) | \(\Theta(V+E)\) |
| Ma trận kề | \(\Theta(V)\) | \(\Theta(V^2)\) | \(\Theta(V^2)\) |
| Danh sách cạnh quét trực tiếp | \(O(E)\) | \(O(VE)\) ngây thơ | \(O(VE)\) ngây thơ |

Đối với đồ thị vô hướng đơn, \(E\leq V(V-1)/2\). Vì vậy, \(O(V+E)\) không lớn hơn \(O(V^2)\), và hai cận có thể cùng bậc khi đồ thị dày. Nhưng với đồ thị thưa, \(E=O(V)\), danh sách kề cho \(O(V)\) còn ma trận vẫn là \(O(V^2)\).

### 9.1. Ví dụ định lượng

Giả sử \(V=10\,000\).

- Đồ thị thưa có \(E=20\,000\): danh sách kề duyệt trong bậc \(O(30\,000)\) thao tác đỉnh/cạnh; ma trận cần quét khoảng \(10^8\) ô nếu duyệt đủ.
- Đồ thị dày có \(E\) gần \(V^2/2\): cả danh sách kề lẫn ma trận đều có chi phí bậc \(O(V^2)\), nhưng hằng số và cách bố trí bộ nhớ khác nhau.

Các con số này minh họa số lượng mục phải xét, không phải thời gian chạy thực tế tính bằng giây. Thời gian thực còn phụ thuộc cache, kiểu dữ liệu, cấp phát, thứ tự láng giềng và môi trường chạy.

## 10. Bộ nhớ phụ của BFS và DFS

Không nên gộp bộ nhớ biểu diễn đồ thị với bộ nhớ phụ của thuật toán.

Với cả BFS và DFS, nếu dùng mảng đánh dấu:

\[
M_{\text{visited}}=\Theta(V)
\]

Nếu lưu mảng cha và khoảng cách:

\[
M_{\text{parent}}=O(V),\qquad M_{\text{distance}}=O(V)
\]

BFS dùng hàng đợi có thể chứa đến \(O(V)\) đỉnh:

\[
M_{\text{BFS-extra}}=O(V)
\]

DFS dùng stack tường minh hoặc ngăn xếp lời gọi có thể chứa đến \(O(V)\) đỉnh trong trường hợp xấu nhất:

\[
M_{\text{DFS-extra}}=O(V)
\]

Do đó, bộ nhớ phụ tổng quát của mỗi thuật toán là \(O(V)\), nếu không tính đồ thị đầu vào. Nếu lưu cả parent, distance, color và timestamp, mỗi mảng vẫn là \(O(V)\), nên tổng vẫn \(O(V)\) với số lượng mảng hằng định.

Tổng bộ nhớ toàn chương trình còn phải cộng biểu diễn:

- Danh sách kề/CSR: \(O(V+E)\).
- Ma trận kề: \(O(V^2)\).
- Danh sách cạnh: \(O(E)\), cộng các cấu trúc phụ nếu có.

## 11. Duyệt một thành phần hay toàn bộ đồ thị?

BFS(G, source) hoặc DFS(G, source) chỉ thăm các đỉnh có đường đi từ source theo chiều cạnh. Với đồ thị vô hướng, đó là thành phần liên thông chứa source. Với đồ thị có hướng, đó là tập đỉnh đạt được theo các cạnh có hướng.

Để duyệt toàn bộ đồ thị:

~~~text
visited = all false

for each vertex v:
    if not visited[v]:
        BFS_or_DFS_from(v)
~~~

Vòng ngoài xét mỗi đỉnh một lần. Mỗi đỉnh chưa thăm trở thành gốc của một cây tìm kiếm mới. Mỗi đỉnh cuối cùng được đánh dấu đúng một lần; mỗi cạnh được xét số lần hằng định theo biểu diễn.

Với danh sách kề:

\[
T_{\text{full}}=\Theta(V+E)
\]

Với ma trận kề:

\[
T_{\text{full}}=\Theta(V^2)
\]

Nếu chỉ cần một thành phần và mảng visited kích thước \(V\) được khởi tạo từ đầu, chi phí khởi tạo vẫn là \(O(V)\), kể cả khi thành phần đạt được rất nhỏ. Nếu dùng cấu trúc đánh dấu thưa hoặc kỹ thuật timestamp để tránh xóa toàn bộ mảng, có thể giảm chi phí khởi tạo trong một số tình huống, nhưng phải tính chi phí duy trì cấu trúc đó.

## 12. Đồ thị có hướng và vô hướng

Trong danh sách kề của đồ thị có hướng, mỗi cạnh \(u\rightarrow v\) xuất hiện trong danh sách của \(u\). BFS/DFS theo cạnh đi ra chỉ đi đến những đỉnh có thể đạt được theo hướng cạnh.

Trong đồ thị vô hướng, mỗi cạnh \(\{u,v\}\) thường được lưu hai lần: \(v\) trong danh sách của \(u\), và \(u\) trong danh sách của \(v\). Vì vậy, khi duyệt, một cạnh có thể được xét từ cả hai đầu, nhưng số lần vẫn bị chặn bởi \(2E\).

Ma trận kề của đồ thị vô hướng đối xứng; của đồ thị có hướng không nhất thiết đối xứng. Thời gian quét hàng trong cả hai trường hợp vẫn \(O(V)\) mỗi đỉnh.

Nếu có khuyên (self-loop), danh sách kề có thể chứa chính đỉnh đó. Vì đỉnh đã được đánh dấu visited trước khi xử lý láng giềng, khuyên không gây lời gọi lặp vô hạn. Cạnh song song có thể xuất hiện nhiều lần trong danh sách; thuật toán có thể kiểm tra mỗi mục cạnh, nhưng đỉnh đầu cuối vẫn chỉ được đưa vào cấu trúc chờ một lần.

## 13. Thứ tự láng giềng và tính xác định

BFS và DFS không nhất thiết tạo cùng thứ tự thăm trên mọi cách lưu trữ. Nếu danh sách kề giữ láng giềng theo thứ tự chèn, thuật toán theo thứ tự đó. Nếu danh sách được sắp xếp tăng dần, thứ tự thăm có thể khác.

Thứ tự láng giềng thường không làm thay đổi cận \(O(V+E)\), nhưng có thể làm thay đổi:

- Cây BFS hoặc DFS được tạo.
- Mảng parent và đường đi được khôi phục.
- Thứ tự topo do DFS sinh ra.
- Đỉnh nào được phát hiện trước trong các thành phần hoặc nhánh khác nhau.
- Tính tái lập của kết quả giữa các lần chạy.

Nếu yêu cầu kết quả xác định, cần quy định thứ tự láng giềng. Sắp xếp danh sách kề trước khi duyệt có thể thêm chi phí, chẳng hạn tổng chi phí sắp xếp các danh sách là:

\[
O\left(\sum_{u\in V}\deg(u)\log\deg(u)\right)
\]

với cách sắp xếp so sánh thông thường. Không nên bỏ qua chi phí tiền xử lý này khi báo cáo tổng thời gian.

## 14. BFS và DFS với ma trận kề: ví dụ từng bước

Xét đồ thị vô hướng:

\[
0-1,\quad 0-2,\quad 1-3,\quad 2-3,\quad 3-4
\]

Ma trận kề:

| \(u\backslash v\) | 0 | 1 | 2 | 3 | 4 |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 1 | 1 | 0 | 0 |
| 1 | 1 | 0 | 0 | 1 | 0 |
| 2 | 1 | 0 | 0 | 1 | 0 |
| 3 | 0 | 1 | 1 | 0 | 1 |
| 4 | 0 | 0 | 0 | 1 | 0 |

BFS bắt đầu từ 0:

1. Đưa 0 vào hàng đợi.
2. Lấy 0 ra, quét cả hàng 0 và phát hiện 1, 2.
3. Lấy 1 ra, quét hàng 1 và phát hiện 3.
4. Lấy 2 ra, quét hàng 2; 3 đã được đánh dấu.
5. Lấy 3 ra, quét hàng 3 và phát hiện 4.
6. Lấy 4 ra, quét hàng 4; không có đỉnh mới.

Thứ tự BFS là \(0,1,2,3,4\) nếu quét chỉ số tăng dần. Có 5 đỉnh, mỗi hàng 5 ô được quét, tổng 25 ô.

DFS bắt đầu từ 0 và xét láng giềng theo chỉ số tăng dần có thể đi theo:

\[
0\rightarrow1\rightarrow3\rightarrow2
\]

sau đó quay lui và thăm 4 tùy cách quản lý thứ tự ngăn xếp hoặc đệ quy. Mỗi đỉnh được khám phá một lần, nhưng khi dùng ma trận, mỗi đỉnh được lấy ra vẫn dẫn đến một lần quét cả hàng 5 ô.

Ví dụ nhỏ cho thấy cùng một tập cạnh và cùng số đỉnh, BFS/DFS có thứ tự khác nhau nhưng chi phí quét ma trận vẫn tỷ lệ với \(V^2\).

## 15. Tối ưu bộ nhớ và trạng thái đánh dấu

Một cách cài đặt phổ biến dùng mảng Boolean visited kích thước \(V\). Khởi tạo toàn bộ mảng là \(O(V)\). Nếu thực hiện nhiều lượt tìm kiếm trên cùng đồ thị, việc xóa mảng giữa các lượt cũng có thể tốn \(O(V)\) mỗi lần.

Kỹ thuật timestamp thay Boolean:

- Mảng seenAt[v] lưu số hiệu lượt tìm kiếm gần nhất đã thăm đỉnh \(v\).
- Mỗi lượt tăng currentRun.
- Đỉnh được xem là đã thăm trong lượt hiện tại khi seenAt[v] == currentRun.
- Khi khám phá, gán seenAt[v] = currentRun.

Kỹ thuật này tránh xóa toàn bộ mảng giữa các lượt và giữ thao tác kiểm tra \(O(1)\), nhưng vẫn cần cấp phát \(O(V)\) bộ nhớ ban đầu. Phải xử lý trường hợp bộ đếm lượt tràn hoặc quay về giá trị đã dùng.

Nếu đồ thị có đỉnh được đánh số rất lớn nhưng chỉ một phần nhỏ xuất hiện, có thể dùng tập băm lưu các đỉnh đã thăm. Khi đó chi phí kiểm tra là kỳ vọng \(O(1)\) theo giả định bảng băm, nhưng thêm chi phí băm và bộ nhớ theo số đỉnh thực sự được thăm.

## 16. DFS đệ quy và nguy cơ độ sâu lớn

Trong đồ thị có \(V\) đỉnh, DFS đệ quy có thể tạo độ sâu lời gọi đến \(O(V)\), chẳng hạn đồ thị là một đường dài. Điều này có thể vượt giới hạn ngăn xếp của môi trường chạy.

Phiên bản DFS dùng stack tường minh chuyển trạng thái lưu đường đi sang vùng nhớ heap hoặc cấu trúc do chương trình quản lý. Cận bộ nhớ vẫn \(O(V)\), nhưng có thể tránh giới hạn stack hệ thống và kiểm soát tốt hơn.

Nếu cần các thời điểm vào/ra của DFS, chỉ dùng stack chứa đỉnh có thể chưa đủ để mô phỏng chính xác đệ quy. Có thể lưu cặp gồm đỉnh và chỉ số láng giềng kế tiếp, để mỗi lần quay lại tiếp tục từ đúng vị trí đã dừng.

Việc lựa chọn đệ quy hay lặp thường không thay đổi cận tiệm cận, nhưng có thể thay đổi giới hạn vận hành, hằng số bộ nhớ và cách biểu diễn trạng thái.

## 17. Đo thực nghiệm theo biểu diễn

Để so sánh BFS/DFS trên danh sách kề và ma trận kề, cần tạo các đồ thị có cùng tập đỉnh và cạnh, rồi đo riêng:

- Thời gian xây dựng biểu diễn.
- Thời gian khởi tạo visited, parent và distance.
- Thời gian chạy BFS hoặc DFS.
- Số đỉnh được khám phá.
- Số mục cạnh hoặc ô ma trận được kiểm tra.
- Bộ nhớ biểu diễn và bộ nhớ phụ.

Nên thử nhiều mật độ:

- Đồ thị thưa: \(E=O(V)\).
- Đồ thị có mật độ trung bình.
- Đồ thị dày: \(E=\Theta(V^2)\).

Nếu chỉ đo thời gian BFS mà không tính thời gian chuyển danh sách cạnh sang danh sách kề, kết quả có thể không phản ánh chi phí toàn quy trình. Ngược lại, nếu đồ thị được duyệt nhiều lần, chi phí chuyển đổi có thể được phân bổ cho nhiều lượt.

Ma trận có thể có tính cục bộ bộ nhớ tốt khi quét hàng liên tiếp; danh sách kề tiết kiệm số mục trên đồ thị thưa nhưng có thể cần cấp phát nhiều danh sách hoặc con trỏ. CSR thường kết hợp ưu điểm duyệt theo số cạnh với dữ liệu liên tục.

## 18. Quy trình phân tích BFS/DFS

Khi nhận một bài toán duyệt đồ thị, hãy làm theo trình tự:

1. Xác định đồ thị có hướng hay vô hướng, có khuyên hoặc cạnh song song không.
2. Xác định \(V\), \(E\), mật độ đồ thị và phần đỉnh thực sự đạt được.
3. Ghi rõ biểu diễn: danh sách kề, ma trận, danh sách cạnh hay CSR.
4. Xác định chi phí liệt kê láng giềng của một đỉnh.
5. Đếm số lần mỗi đỉnh được đưa vào queue/stack và được xử lý.
6. Đếm tổng số mục cạnh hoặc ô biểu diễn được kiểm tra.
7. Cộng chi phí khởi tạo visited, parent, distance và cấu trúc chờ.
8. Phân biệt duyệt một thành phần với duyệt toàn đồ thị.
9. Tính bộ nhớ biểu diễn riêng với bộ nhớ phụ của thuật toán.
10. Nếu có tiền xử lý hoặc đo thực nghiệm, cộng chi phí chuyển đổi và xây dựng cấu trúc.

Một cách viết tổng quát:

\[
T_{\text{search}}
=T_{\text{init}}
+T_{\text{vertices}}
+T_{\text{neighbor enumeration}}
+T_{\text{edge checks}}
\]

Với danh sách kề, tổng chi phí liệt kê láng giềng tỷ lệ với \(E\). Với ma trận, nó tỷ lệ với \(V^2\) khi duyệt toàn đồ thị. Đây là bước quyết định để suy ra cận tổng.

## 19. Những lỗi thường gặp

- **Ghi BFS/DFS luôn là \(O(V+E)\).** Cận này giả định biểu diễn cho phép liệt kê láng giềng với tổng chi phí \(O(E)\), như danh sách kề hoặc CSR.
- **Dùng ma trận nhưng vẫn tính theo số cạnh.** Mỗi đỉnh phải quét \(V\) ô, nên toàn đồ thị là \(O(V^2)\).
- **Quên khởi tạo visited.** Nếu dùng mảng Boolean, khởi tạo có thể tốn \(O(V)\) ngay cả khi chỉ thăm ít đỉnh.
- **Đánh dấu quá muộn.** Nếu chỉ đánh dấu khi lấy khỏi queue, cùng một đỉnh có thể được đưa vào hàng đợi nhiều lần.
- **Nhầm BFS với đường đi ngắn nhất có trọng số bất kỳ.** BFS chỉ bảo đảm số cạnh ít nhất trong đồ thị không trọng số hoặc trọng số bằng nhau.
- **Cho rằng DFS tìm đường ngắn nhất.** Thứ tự DFS phụ thuộc thứ tự láng giềng và không bảo đảm đường đi ít cạnh.
- **Chỉ duyệt từ một nguồn nhưng kết luận đã thăm toàn đồ thị.** Đồ thị có thể không liên thông hoặc có đỉnh không đạt được theo hướng cạnh.
- **Bỏ qua cạnh song song và khuyên.** Chúng làm tăng số mục cạnh cần xét nhưng không làm đỉnh được khám phá lặp nếu visited đúng.
- **Không tính tiền xử lý thứ tự láng giềng.** Sắp xếp danh sách kề để có thứ tự xác định có thêm chi phí.
- **Bỏ qua độ sâu DFS đệ quy.** Stack hệ thống có thể không đủ cho đường đi dài \(O(V)\).
- **So sánh biểu diễn mà không tính chuyển đổi.** Xây dựng danh sách kề từ danh sách cạnh cũng cần thời gian và bộ nhớ.

## 20. Bài tập tự luyện

**Bài 1.** Một đồ thị vô hướng có \(V=5\,000\), \(E=8\,000\). Hãy cho cận thời gian BFS toàn đồ thị bằng danh sách kề và bằng ma trận kề.

**Gợi ý đáp án:** Danh sách kề tốn \(\Theta(V+E)=\Theta(13\,000)\), tức tuyến tính theo kích thước đồ thị. Ma trận kề tốn \(\Theta(V^2)\), vì mỗi đỉnh quét một hàng \(V\) ô, khoảng 25 triệu ô trong ví dụ.

**Bài 2.** Một BFS bắt đầu từ nguồn chỉ đạt được \(V_r\) đỉnh và \(E_r\) cạnh. Với danh sách kề, chi phí xét phần đạt được là bao nhiêu? Cần bổ sung gì nếu visited là mảng phải khởi tạo từ đầu?

**Gợi ý đáp án:** Phần duyệt là \(O(V_r+E_r)\). Nếu phải khởi tạo mảng visited kích thước toàn bộ \(V\), tổng thêm \(O(V)\), nên cận là \(O(V+V_r+E_r)\), rút gọn thành \(O(V+E_r)\) vì \(V_r\leq V\).

**Bài 3.** Vì sao BFS dùng ma trận kề có thể tốn \(\Theta(V^2)\) ngay cả khi đồ thị chỉ có một đường đi qua tất cả đỉnh?

**Gợi ý đáp án:** Mỗi đỉnh được lấy ra đều cần quét toàn bộ \(V\) cột của hàng tương ứng để tìm láng giềng. Có \(V\) đỉnh được xử lý, nên có \(V^2\) ô được kiểm tra, kể cả phần lớn ô bằng 0.

**Bài 4.** DFS đệ quy chạy trên một đồ thị là đường thẳng gồm \(V\) đỉnh. Độ sâu lời gọi và bộ nhớ stack có thể là bao nhiêu? Nêu một cách thay thế.

**Gợi ý đáp án:** Độ sâu lời gọi có thể là \(\Theta(V)\), nên stack cũng cần \(\Theta(V)\) khung trong trường hợp này. Có thể dùng DFS lặp với stack tường minh để kiểm soát bộ nhớ và tránh giới hạn ngăn xếp hệ thống.

## Kết luận

BFS và DFS đều khám phá mỗi đỉnh tối đa một lần nếu đánh dấu đúng lúc, nhưng chi phí xét láng giềng phụ thuộc biểu diễn đồ thị. Danh sách kề và CSR cho thời gian duyệt toàn đồ thị \(\Theta(V+E)\); ma trận kề thường cần \(\Theta(V^2)\); quét danh sách cạnh riêng cho từng đỉnh có thể tốn \(O(VE)\). BFS dùng hàng đợi và tìm đường đi ít cạnh nhất trong đồ thị không trọng số; DFS dùng ngăn xếp hoặc đệ quy và hỗ trợ nhiều phép phân tích cấu trúc. Khi báo cáo độ phức tạp, cần nêu rõ biểu diễn, phạm vi duyệt, chi phí khởi tạo, bộ nhớ phụ và mọi bước tiền xử lý.
