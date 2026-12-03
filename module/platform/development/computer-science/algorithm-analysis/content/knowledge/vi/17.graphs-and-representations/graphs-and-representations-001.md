# Đếm chi phí theo số đỉnh V và số cạnh E

Khi phân tích thuật toán trên đồ thị, chỉ dùng một biến \(n\) thường không đủ. Một đồ thị có hai đại lượng kích thước quan trọng: **số đỉnh \(V\)** và **số cạnh \(E\)**. Có thuật toán phải thăm mọi đỉnh, có thuật toán phải xét mọi cạnh, và nhiều thuật toán phải làm cả hai việc.

Chẳng hạn, duyệt BFS hoặc DFS trên biểu diễn danh sách kề thường có thời gian \(O(V+E)\). Tìm láng giềng của một đỉnh trên ma trận kề có thể cần \(O(V)\) thao tác. Quét toàn bộ ma trận kề có thể tốn \(O(V^2)\), ngay cả khi đồ thị có rất ít cạnh.

Bài học này xây dựng cách đếm thao tác theo \(V\) và \(E\), so sánh danh sách kề, ma trận kề và danh sách cạnh, rồi áp dụng vào BFS, DFS và một số thuật toán đồ thị thường gặp. Mục tiêu là xác định rõ thuật toán đang thăm đỉnh, xét cạnh hay quét cả những vị trí không có cạnh.

## 1. Hai tham số kích thước của đồ thị

Một đồ thị được mô tả bởi:

\[
G=(V_G,E_G)
\]

Để tránh nhầm tập đỉnh \(V_G\) với số lượng đỉnh, ta dùng:

- \(V=|V_G|\): số đỉnh.
- \(E=|E_G|\): số cạnh.

Ví dụ, một mạng gồm 1.000 máy tính và 4.000 kết nối có \(V=1.000\), \(E=4.000\). Một thuật toán có thể phải khởi tạo trạng thái cho 1.000 máy tính, sau đó xét 4.000 kết nối.

Số đỉnh và số cạnh mô tả hai loại công việc khác nhau:

- Công việc theo đỉnh: đánh dấu đã thăm, khởi tạo khoảng cách, xử lý nhãn, đưa đỉnh vào hàng đợi.
- Công việc theo cạnh: kiểm tra quan hệ kề, nới lỏng trọng số, xét hướng đi, cập nhật trạng thái của đỉnh lân cận.

Một thuật toán xử lý mọi đỉnh ít nhất phải dành thời gian theo \(V\). Một thuật toán cần kiểm tra mọi cạnh ít nhất phải dành thời gian theo \(E\). Vì vậy, tổng chi phí thường được biểu diễn bằng:

\[
T(V,E)=O(V+E)
\]

Không nên thay \(V+E\) bằng một biến duy nhất nếu điều đó làm mất thông tin về mật độ đồ thị hoặc số đỉnh cô lập.

## 2. Quan hệ giữa V và E

Giới hạn của \(E\) phụ thuộc loại đồ thị.

### Đồ thị vô hướng đơn

Đồ thị vô hướng đơn không có khuyên và không có nhiều cạnh song song giữa cùng một cặp đỉnh. Mỗi cạnh nối một cặp đỉnh phân biệt. Số cạnh tối đa là:

\[
E\leq \binom V2=\frac{V(V-1)}2
\]

Nếu đồ thị liên thông và \(V\geq1\), cần ít nhất \(V-1\) cạnh:

\[
V-1\leq E\leq\frac{V(V-1)}2
\]

Cận dưới này không áp dụng cho đồ thị vô hướng không liên thông.

### Đồ thị có hướng đơn

Nếu không có khuyên và không có cung song song, mỗi cặp đỉnh có thứ tự có thể có tối đa một cung:

\[
E\leq V(V-1)
\]

### Đồ thị đa cạnh hoặc có khuyên

Nếu cho phép nhiều cạnh song song hoặc khuyên, \(E\) không nhất thiết bị chặn bởi \(O(V^2)\). Khi đó, nên giữ \(V\) và \(E\) như hai tham số độc lập.

### Bậc của đỉnh

Với đồ thị vô hướng, bậc \(\deg(v)\) là số cạnh kề với đỉnh \(v\). Với đồ thị có hướng, ta phân biệt bậc ra \(\deg^+(v)\) và bậc vào \(\deg^-(v)\).

Các đẳng thức tổng bậc rất hữu ích khi đếm vòng lặp:

\[
\sum_{v\in V_G}\deg(v)=2E
\]

Mỗi cạnh vô hướng đóng góp 1 vào bậc của mỗi đầu mút, nên được đếm hai lần.

Với đồ thị có hướng:

\[
\sum_{v\in V_G}\deg^+(v)=E,
\qquad
\sum_{v\in V_G}\deg^-(v)=E
\]

Mỗi cung có đúng một đầu và một cuối, nên tổng bậc ra bằng tổng bậc vào và đều bằng \(E\).

## 3. Đồ thị thưa và đồ thị dày

Mật độ cạnh ảnh hưởng đến việc chọn biểu diễn và cách rút gọn độ phức tạp.

- **Đồ thị thưa:** số cạnh nhỏ so với \(V^2\). Một trường hợp phổ biến là \(E=O(V)\).
- **Đồ thị dày:** số cạnh có bậc \(\Theta(V^2)\) trong đồ thị đơn.

Với đồ thị thưa có \(E=O(V)\):

\[
O(V+E)=O(V)
\]

Với đồ thị dày có \(E=\Theta(V^2)\):

\[
O(V+E)=O(V^2)
\]

Tuy vậy, khi phân tích tổng quát, giữ \(O(V+E)\) thường rõ hơn. Một đồ thị có thể có nhiều đỉnh cô lập, nên \(E\) nhỏ không có nghĩa \(V\) nhỏ.

Ví dụ:

| Đồ thị | \(V\) | \(E\) | Ý nghĩa |
|---|---:|---:|---|
| Nhiều đỉnh cô lập | 1.000 | 0 | Vẫn phải xử lý 1.000 đỉnh nếu duyệt toàn bộ |
| Đường đi đơn | 1.000 | 999 | Đồ thị thưa, liên thông |
| Đồ thị đầy đủ vô hướng | 1.000 | 499.500 | Đồ thị dày |
| Đồ thị có hướng đầy đủ không khuyên | 1.000 | 999.000 | Gần đạt cận cạnh tối đa |

Không nên gọi một đồ thị là thưa chỉ dựa trên số cạnh tuyệt đối. Cần so sánh \(E\) với số cạnh tối đa có thể có hoặc với số đỉnh.

## 4. Biểu diễn danh sách kề

Danh sách kề (*adjacency list*) lưu danh sách láng giềng cho từng đỉnh. Với đồ thị có hướng, danh sách của \(u\) thường chứa các đỉnh \(v\) sao cho có cung \(u\to v\). Với đồ thị vô hướng, mỗi cạnh \(\{u,v\}\) được lưu ở cả danh sách của \(u\) và \(v\).

Ví dụ đồ thị vô hướng có:

\[
 V_G=\{0,1,2,3,4\}
\]

và các cạnh:

\[
E_G=\{\{0,1\},\{0,2\},\{1,3\},\{2,3\}\}
\]

Danh sách kề:

~~~text
0: 1, 2
1: 0, 3
2: 0, 3
3: 1, 2
4:
~~~

Đỉnh 4 không có cạnh nhưng vẫn chiếm một mục trong cấu trúc danh sách kề.

### Bộ nhớ

Ta cần một danh sách cho mỗi đỉnh và lưu các đầu mút kề:

- Mảng hoặc danh sách ngoài có \(V\) mục.
- Tổng số mục láng giềng là \(2E\) với đồ thị vô hướng.
- Tổng số mục láng giềng là \(E\) với đồ thị có hướng.

Vì vậy, bộ nhớ là:

\[
\boxed{S_{\text{adj-list}}=O(V+E)}
\]

Hệ số 2 trong \(2E\) không ảnh hưởng bậc tiệm cận.

### Duyệt láng giềng của một đỉnh

Để duyệt mọi láng giềng của \(u\), ta chỉ đi qua danh sách của \(u\):

\[
T_{\text{neighbors}}(u)=O(1+\deg(u))
\]

Với đồ thị có hướng, nếu xét cạnh đi ra thì dùng \(\deg^+(u)\). Tổng số mục láng giềng được quét là:

\[
\sum_{u\in V_G}\deg(u)=O(E)
\]

cho đồ thị có hướng, hoặc \(2E=O(E)\) cho đồ thị vô hướng. Nếu tính cả việc duyệt qua danh sách của mọi đỉnh, tổng thời gian là \(O(V+E)\), vì vẫn có thể có \(V\) danh sách rỗng.

### Ví dụ mã

~~~python
for u in range(V):
    for v in adj[u]:
        process_edge(u, v)
~~~

Vòng ngoài chạy \(V\) lần. Vòng trong chạy \(\deg(u)\) lần tại đỉnh \(u\). Tổng số lần thực hiện thân trong là:

\[
\sum_{u=0}^{V-1}\deg(u)
\]

Do tổng bậc bằng \(2E\) với đồ thị vô hướng và bằng \(E\) nếu dùng bậc ra của đồ thị có hướng, tổng thời gian là:

\[
\boxed{\Theta(V+E)}
\]

Phần \(V\) đến từ vòng ngoài, kể cả các đỉnh có danh sách rỗng.

## 5. Biểu diễn ma trận kề

Ma trận kề (*adjacency matrix*) là ma trận \(V\times V\). Với đồ thị không trọng số, ô \(A[u][v]\) cho biết có cạnh hoặc cung từ \(u\) đến \(v\) hay không. Với đồ thị có trọng số, ô có thể lưu trọng số hoặc một giá trị đặc biệt biểu thị không có cạnh.

Ví dụ với đồ thị ở phần trước:

~~~text
    0 1 2 3 4
0   0 1 1 0 0
1   1 0 0 1 0
2   1 0 0 1 0
3   0 1 1 0 0
4   0 0 0 0 0
~~~

Với đồ thị vô hướng, ma trận đối xứng qua đường chéo chính.

### Bộ nhớ

Ma trận có \(V\) hàng và \(V\) cột, nên cần:

\[
\boxed{S_{\text{matrix}}=\Theta(V^2)}
\]

Bộ nhớ này không phụ thuộc trực tiếp số cạnh thực tế. Ngay cả khi \(E=0\), ma trận vẫn có \(V^2\) ô nếu được cấp phát đầy đủ.

### Kiểm tra một cạnh

Kiểm tra có cạnh từ \(u\) đến \(v\) chỉ cần đọc một ô:

\[
T_{\text{edge-exists}}=O(1)
\]

### Duyệt láng giềng của một đỉnh

Để tìm mọi láng giềng của \(u\), phải kiểm tra cả hàng \(A[u][0],\ldots,A[u][V-1]\). Vì vậy:

\[
T_{\text{neighbors}}(u)=\Theta(V)
\]

Ngay cả khi \(u\) chỉ có một hoặc không có láng giềng, cách quét hàng đầy đủ vẫn kiểm tra \(V\) ô.

### Duyệt toàn bộ ma trận

~~~python
for u in range(V):
    for v in range(V):
        if matrix[u][v]:
            process_edge(u, v)
~~~

Hai vòng lặp chạy đủ \(V\) lần, nên số ô được kiểm tra là:

\[
V\cdot V=V^2
\]

Do đó:

\[
\boxed{T_{\text{scan-matrix}}=\Theta(V^2)}
\]

Kết quả này vẫn đúng với đồ thị rất thưa, vì thuật toán quét cả các ô không có cạnh.

## 6. Biểu diễn danh sách cạnh

Danh sách cạnh (*edge list*) lưu trực tiếp các cạnh. Mỗi mục có thể là cặp \((u,v)\) hoặc bộ \((u,v,w)\) nếu cạnh có trọng số.

Ví dụ:

~~~text
(0, 1)
(0, 2)
(1, 3)
(2, 3)
~~~

### Bộ nhớ và quét cạnh

Danh sách cần \(E\) mục cạnh, đồng thời phải có cách biểu diễn hoặc đánh chỉ số cho \(V\) đỉnh. Bộ nhớ tổng là:

\[
S_{\text{edge-list}}=O(V+E)
\]

Duyệt tất cả cạnh một lần có thời gian \(\Theta(E)\):

~~~python
for u, v in edges:
    process_edge(u, v)
~~~

### Tìm láng giềng

Nếu chỉ có danh sách cạnh và muốn tìm mọi cạnh kề với một đỉnh \(u\), cách đơn giản là quét toàn bộ \(E\) cạnh:

\[
T_{\text{neighbors}}(u)=O(E)
\]

Nếu làm việc này riêng cho từng đỉnh, tổng thời gian có thể là \(O(VE)\). Có thể xây dựng danh sách kề từ danh sách cạnh trong \(O(V+E)\), rồi dùng cấu trúc mới để duyệt hiệu quả hơn.

Danh sách cạnh thuận tiện cho các thuật toán cần sắp xếp hoặc xét từng cạnh như Kruskal, nhưng không phải biểu diễn tốt nhất cho mọi truy vấn láng giềng.

## 7. So sánh ba biểu diễn

| Thao tác | Danh sách kề | Ma trận kề | Danh sách cạnh |
|---|---:|---:|---:|
| Bộ nhớ | \(O(V+E)\) | \(\Theta(V^2)\) | \(O(V+E)\) |
| Kiểm tra cạnh \((u,v)\) | \(O(1+\deg(u))\) nếu tìm tuyến tính | \(O(1)\) | \(O(E)\) |
| Duyệt láng giềng của \(u\) | \(O(1+\deg(u))\) | \(\Theta(V)\) | \(O(E)\) nếu quét toàn bộ |
| Duyệt mọi cạnh | \(O(V+E)\) khi đi qua mọi danh sách | \(\Theta(V^2)\) nếu quét mọi ô | \(\Theta(E)\) |
| Thêm cạnh | Thường \(O(1)\) khấu hao khi append | \(O(1)\) để gán ô | \(O(1)\) khấu hao khi append |
| Xóa cạnh | Tìm và xóa trong danh sách, phụ thuộc bậc | \(O(1)\) để xóa ô | \(O(E)\) nếu phải tìm mục |

Các cột thể hiện cách cài đặt phổ biến, không phải cam kết của mọi thư viện. Ví dụ, danh sách kề có thể dùng tập hash cho láng giềng để kiểm tra cạnh nhanh hơn với chi phí bộ nhớ và giả định hash bổ sung.

## 8. Đếm chi phí của BFS trên danh sách kề

BFS (*Breadth-First Search*) thăm đồ thị theo từng lớp khoảng cách từ đỉnh bắt đầu. Thuật toán dùng hàng đợi để quản lý các đỉnh đã phát hiện nhưng chưa xử lý.

Pseudocode:

~~~python
from collections import deque

def bfs(adj, start):
    visited = [False] * len(adj)
    queue = deque([start])
    visited[start] = True

    while queue:
        u = queue.popleft()
        process_vertex(u)

        for v in adj[u]:
            if not visited[v]:
                visited[v] = True
                queue.append(v)
~~~

Giả sử `visited` là mảng đánh dấu, truy cập một ô là \(O(1)\).

### Chi phí theo đỉnh

- Khởi tạo mảng `visited`: \(O(V)\).
- Mỗi đỉnh được đánh dấu và đưa vào hàng đợi tối đa một lần.
- Mỗi đỉnh được lấy khỏi hàng đợi tối đa một lần.
- Xử lý mỗi đỉnh trong \(O(1)\), nếu bỏ qua chi phí ứng dụng riêng.

Tổng công việc theo đỉnh là \(O(V)\).

### Chi phí theo cạnh

Khi lấy một đỉnh \(u\) khỏi hàng đợi, BFS duyệt danh sách kề của \(u\). Tổng số mục láng giềng được quét qua tất cả các đỉnh là:

\[
\sum_{u\in V_G}\deg(u)=2E
\]

với đồ thị vô hướng. Với đồ thị có hướng, nếu chỉ duyệt cung đi ra, tổng là \(E\).

Mỗi lần xét một mục láng giềng thực hiện kiểm tra `visited` và có thể thêm đỉnh vào hàng đợi, đều là \(O(1)\). Do đó, chi phí theo cạnh là \(O(E)\).

### Tổng thời gian và bộ nhớ

Kết hợp hai phần:

\[
\boxed{T_{\text{BFS}}(V,E)=O(V+E)}
\]

Mảng `visited` và hàng đợi đều có thể chứa tối đa \(O(V)\) mục:

\[
\boxed{S_{\text{BFS}}(V)=O(V)}
\]

Nếu lưu thêm mảng cha `parent` để dựng đường đi, bộ nhớ vẫn là \(O(V)\).

## 9. Đếm chi phí của DFS trên danh sách kề

DFS (*Depth-First Search*) đi sâu theo một nhánh trước khi quay lui. Có thể cài đặt bằng đệ quy hoặc ngăn xếp tường minh.

~~~python
def dfs(adj, u, visited):
    visited[u] = True
    process_vertex(u)

    for v in adj[u]:
        if not visited[v]:
            dfs(adj, v, visited)
~~~

Mỗi đỉnh được đánh dấu trước khi gọi đệ quy sang các láng giềng. Nhờ đó, mỗi đỉnh chỉ được thăm một lần, kể cả khi đồ thị có chu trình.

- Khởi tạo `visited`: \(O(V)\).
- Mỗi đỉnh được xử lý một lần: \(O(V)\).
- Mỗi mục cạnh trong danh sách kề được xét một số lần hằng số: \(O(E)\).
- Tổng thời gian: \(O(V+E)\).

Với DFS đệ quy, ngăn xếp lời gọi có thể sâu đến \(V\) trong trường hợp xấu nhất:

\[
S_{\text{stack}}=O(V)
\]

Nếu dùng stack tường minh, bộ nhớ phụ cũng có thể là \(O(V)\).

### Duyệt toàn bộ đồ thị, kể cả khi không liên thông

Gọi DFS từ một đỉnh chỉ thăm các đỉnh có thể đi tới từ đỉnh đó. Muốn thăm mọi đỉnh, kể cả khi đồ thị không liên thông, cần một vòng ngoài:

~~~python
def dfs_all(adj):
    visited = [False] * len(adj)

    for u in range(len(adj)):
        if not visited[u]:
            dfs(adj, u, visited)
~~~

Vòng ngoài kiểm tra \(V\) đỉnh. Mỗi đỉnh chỉ khởi động một lần và mỗi cạnh vẫn chỉ được xét số lần hằng số. Với đồ thị vô hướng, mỗi lần khởi động mới đi vào một thành phần liên thông chưa thăm; với đồ thị có hướng, đây là một rừng duyệt bao phủ mọi đỉnh, không đồng nghĩa với phân rã thành phần liên thông mạnh. Tổng thời gian toàn bộ vẫn là:

\[
\boxed{O(V+E)}
\]

Đỉnh cô lập cũng được tính trong \(V\), dù nó không đóng góp cạnh nào vào \(E\).

## 10. BFS và DFS trên ma trận kề

Khi dùng ma trận kề, tìm láng giềng của một đỉnh phải quét toàn bộ hàng gồm \(V\) ô.

Nếu BFS hoặc DFS thăm \(V_r\) đỉnh, tổng số ô có thể phải kiểm tra là:

\[
V\cdot V_r
\]

Với trường hợp duyệt toàn bộ \(V_r=V\):

\[
\boxed{T_{\text{BFS/DFS-matrix}}=\Theta(V^2)}
\]

Cách viết BFS trên ma trận:

~~~python
from collections import deque

def bfs_matrix(matrix, start):
    V = len(matrix)
    visited = [False] * V
    queue = deque([start])
    visited[start] = True

    while queue:
        u = queue.popleft()
        process_vertex(u)

        for v in range(V):
            if matrix[u][v] and not visited[v]:
                visited[v] = True
                queue.append(v)
~~~

Vòng trong chạy \(V\) lần cho mỗi đỉnh được lấy ra. Nếu mọi đỉnh đều được thăm, tổng là \(V^2\).

Trong cài đặt, hàng đợi cần hỗ trợ thêm cuối và lấy đầu trong \(O(1)\), chẳng hạn `collections.deque` hoặc mảng kèm chỉ số đầu. Nếu dùng thao tác dịch toàn bộ phần tử như `list.pop(0)`, chi phí hàng đợi có thể tăng lên \(O(V^2)\) và làm mất cận \(O(V+E)\) của BFS trên danh sách kề.

## 11. Duyệt một thành phần và duyệt toàn bộ đồ thị

Khi BFS hoặc DFS bắt đầu từ một nguồn \(s\), thuật toán chỉ cần thăm phần đồ thị có thể đi tới từ \(s\).

Gọi:

- \(V_r\): số đỉnh được thăm từ \(s\).
- \(E_r\): số cạnh hoặc cung được quét trong các danh sách kề của những đỉnh được thăm.

Nếu cấu trúc `visited` được tạo bằng mảng kích thước \(V\), chi phí khởi tạo vẫn là \(O(V)\). Khi đó:

\[
T_{\text{source}}=O(V+V_r+E_r)=O(V+E_r)
\]

Nếu dùng cấu trúc đánh dấu khởi tạo lười và chỉ lưu các đỉnh đã gặp, phần duyệt có thể được mô tả theo \(O(V_r+E_r)\), với giả định thao tác tra cứu đánh dấu có chi phí kỳ vọng \(O(1)\).

Nếu cần duyệt tất cả thành phần, ta phải kiểm tra mọi đỉnh để tìm một đỉnh chưa thăm. Vì vậy, cận tổng quát trở lại \(O(V+E)\) trên danh sách kề.

Phân biệt hai mục tiêu này giúp tránh báo cáo sai chi phí khi đồ thị rất lớn nhưng chỉ một vùng nhỏ được truy cập.

## 12. Các thuật toán đồ thị khác cũng cộng chi phí theo V và E

BFS và DFS là ví dụ điển hình, nhưng cùng cách đếm được dùng trong nhiều thuật toán.

| Thuật toán | Cấu trúc phổ biến | Thời gian điển hình |
|---|---|---:|
| Tìm thành phần liên thông của đồ thị vô hướng | Danh sách kề + DFS/BFS | \(O(V+E)\) |
| Phát hiện chu trình | Danh sách kề + DFS | \(O(V+E)\) |
| Sắp xếp topo của DAG | Danh sách kề + hàng đợi indegree hoặc DFS | \(O(V+E)\) |
| Đường đi ít cạnh nhất trong đồ thị không trọng số | Danh sách kề + BFS | \(O(V+E)\) |
| Dijkstra | Danh sách kề + heap nhị phân | \(O((V+E)\log V)\) |
| Dijkstra | Ma trận kề + chọn đỉnh tuyến tính | \(O(V^2)\) |
| Cây khung nhỏ nhất bằng Kruskal (đồ thị vô hướng) | Danh sách cạnh + sắp xếp + DSU | \(O(E\log E)\) |
| Cây khung nhỏ nhất bằng Prim (đồ thị vô hướng) | Ma trận kề + chọn đỉnh tuyến tính | \(O(V^2)\) |

Các mức trên giả định cách cài đặt và mô hình thao tác thường dùng. Chẳng hạn, Dijkstra yêu cầu trọng số cạnh không âm; cận dùng heap nhị phân có thao tác cập nhật khóa là \(O((V+E)\log V)\), còn biến thể heap cho phép bản ghi trùng có thể được chặn bởi \(O((V+E)\log(V+E))\). Kruskal cần sắp xếp cạnh; chi phí sắp xếp là \(O(E\log E)\), còn các thao tác DSU có tổng chi phí gần tuyến tính theo \(E\).

Điều cần nhớ là chi phí theo \(V\) thường đến từ khởi tạo và xử lý đỉnh; chi phí theo \(E\) thường đến từ quét hoặc cập nhật cạnh. Một thuật toán còn có thể có hệ số logarit hoặc chi phí sắp xếp bên ngoài hai phần này.

## 13. Ví dụ tính cụ thể số lần xét đỉnh và cạnh

Xét đồ thị vô hướng:

\[
V_G=\{0,1,2,3,4,5,6,7\}
\]

với các cạnh:

\[
E_G=\{(0,1),(0,2),(1,3),(1,4),(2,5),(5,6),(5,7)\}
\]

Ta có \(V=8\), \(E=7\). Đây là một cây liên thông.

Danh sách kề có tổng số mục:

\[
2E=14
\]

Khi BFS bắt đầu từ 0:

- 8 đỉnh được đưa vào hàng đợi và lấy ra đúng một lần.
- 14 mục láng giềng được xét nếu duyệt hết danh sách kề của mọi đỉnh.
- Mỗi đỉnh được đánh dấu trước khi đưa vào hàng đợi, nên không có đỉnh nào được thêm lặp.

Nếu tính riêng các thao tác chính, số lần xử lý đỉnh là 8 và số lần xét mục kề là 14. Tổng là 22 thao tác ở hai nhóm này, chưa tính các thao tác hằng số như kiểm tra điều kiện, gán biến và quản lý hàng đợi.

Với ma trận kề \(8\times8\), BFS quét 8 ô cho mỗi đỉnh được lấy ra, tức:

\[
8\cdot8=64
\]

ô ma trận. Cả hai cách đều đúng, nhưng danh sách kề tận dụng việc đồ thị chỉ có 7 cạnh.

Ví dụ này minh họa vì sao không thể chỉ nói “đồ thị có 8 đỉnh nên BFS là \(O(8)\)”. Số cạnh cũng quyết định số lần duyệt láng giềng.

## 14. Chi phí xây dựng và chuyển đổi biểu diễn

Đôi khi đầu vào được cung cấp dưới dạng danh sách cạnh, nhưng thuật toán cần danh sách kề. Chi phí chuyển đổi phải được tính vào tổng thời gian.

### Xây dựng danh sách kề từ danh sách cạnh

Khởi tạo \(V\) danh sách rỗng tốn \(O(V)\). Sau đó, với mỗi cạnh, thêm đầu mút vào danh sách tương ứng.

- Đồ thị có hướng: thêm một mục cho mỗi cạnh.
- Đồ thị vô hướng: thêm hai mục cho mỗi cạnh.

Tổng thời gian:

\[
T_{\text{build-adj}}=O(V+E)
\]

Bộ nhớ danh sách kề:

\[
S_{\text{adj}}=O(V+E)
\]

### Xây dựng ma trận kề

Cần khởi tạo \(V^2\) ô, sau đó đánh dấu \(E\) cạnh:

\[
T_{\text{build-matrix}}=O(V^2+E)
\]

Với đồ thị đơn, \(E=O(V^2)\), nên thời gian là \(O(V^2)\). Bộ nhớ là \(\Theta(V^2)\).

### Tính tổng workload

Nếu chỉ chạy một truy vấn, chuyển đổi biểu diễn có thể không đáng giá. Nếu chạy rất nhiều truy vấn láng giềng, xây dựng danh sách kề một lần có thể giảm đáng kể chi phí lặp lại.

Tổng thời gian nên viết:

\[
T_{\text{total}}=
T_{\text{build}}+
T_{\text{algorithm}}+
T_{\text{output}}
\]

Không nên bỏ chi phí xây dựng cấu trúc chỉ vì thuật toán chính chạy nhanh sau khi đã có biểu diễn phù hợp.

## 15. Đếm chi phí của các thao tác thường gặp

Bảng sau giúp chọn biểu diễn theo loại truy vấn:

| Truy vấn | Danh sách kề | Ma trận kề | Danh sách cạnh |
|---|---:|---:|---:|
| Kiểm tra có cạnh \(u\to v\) | \(O(\deg^+(u))\) nếu tìm tuyến tính | \(O(1)\) | \(O(E)\) |
| Liệt kê láng giềng của \(u\) | \(O(\deg^+(u))\) | \(\Theta(V)\) | \(O(E)\) nếu quét |
| Tính bậc ra của \(u\) | \(O(1)\) nếu lưu kích thước danh sách; nếu không phải đếm | \(O(V)\) | \(O(E)\) nếu quét |
| Duyệt mọi cạnh | \(O(V+E)\) | \(\Theta(V^2)\) khi quét ô | \(\Theta(E)\) |
| Thêm cạnh | \(O(1)\) khấu hao khi append | \(O(1)\) cập nhật ô | \(O(1)\) khấu hao khi append |

Với danh sách kề, nếu cần kiểm tra cạnh thường xuyên, có thể lưu thêm tập hash các láng giềng. Khi đó truy vấn có chi phí kỳ vọng \(O(1)\), nhưng cần thêm bộ nhớ \(O(V+E)\) và giả định hash phù hợp.

Với đồ thị vô hướng, thao tác thêm hoặc xóa cạnh thường phải cập nhật danh sách của cả hai đầu mút. Điều này chỉ thêm hệ số hằng số vào số lần cập nhật, nhưng tìm vị trí để xóa vẫn có thể phụ thuộc bậc đỉnh.

## 16. Cận dưới khi phải đọc hoặc xuất toàn bộ đồ thị

Nếu đầu vào được cung cấp dưới dạng danh sách đỉnh và danh sách cạnh, chỉ riêng việc đọc dữ liệu đã cần:

\[
\Omega(V+E)
\]

thao tác trong mô hình mỗi mục đầu vào được đọc bằng một thao tác.

Nếu thuật toán phải xử lý mọi đỉnh và mọi cạnh, nó không thể chạy nhanh hơn bậc tổng kích thước đầu vào trong mô hình đó. BFS/DFS trên danh sách kề đạt \(O(V+E)\), nên là tối ưu tiệm cận đối với yêu cầu phải thăm toàn bộ cấu trúc.

Ngược lại, nếu chỉ cần kiểm tra một ô ma trận để trả lời một truy vấn có cạnh hay không, chi phí \(O(1)\) là phù hợp; không cần đọc toàn bộ đồ thị.

Cận dưới phụ thuộc yêu cầu đầu ra. Thuật toán chỉ trả lời một truy vấn cục bộ không nhất thiết phải đọc hết \(V\) đỉnh và \(E\) cạnh.

## 17. Những lỗi thường gặp khi đếm theo V và E

**Chỉ dùng \(V\) mà quên \(E\).** Vòng lặp qua danh sách láng giềng có tổng số lần chạy phụ thuộc tổng bậc, tức \(E\) hoặc \(2E\).

**Chỉ dùng \(E\) mà quên \(V\).** Đồ thị có thể có rất nhiều đỉnh cô lập. Khởi tạo `visited` hoặc duyệt tất cả đỉnh vẫn tốn \(O(V)\).

**Nhầm danh sách kề với ma trận kề.** Danh sách kề duyệt láng giềng trong \(O(\deg(v))\); ma trận kề thường cần \(O(V)\).

**Cho rằng mọi thuật toán duyệt đồ thị đều là \(O(V+E)\).** Điều này phụ thuộc biểu diễn và cách cài đặt. BFS trên ma trận kề thường là \(O(V^2)\).

**Đếm mỗi cạnh vô hướng chỉ một lần trong danh sách kề.** Mỗi cạnh thường xuất hiện trong danh sách của cả hai đầu mút, nên tổng số mục được quét là \(2E\). Hệ số 2 không đổi bậc, nhưng phải giải thích đúng.

**Quên đỉnh cô lập.** Đỉnh không có cạnh vẫn phải được xét nếu yêu cầu duyệt toàn bộ đồ thị.

**Dùng danh sách cạnh để tìm láng giềng mà không tính chi phí quét.** Một lần tìm có thể tốn \(O(E)\); lặp lại cho mọi đỉnh có thể thành \(O(VE)\).

**Bỏ qua chi phí khởi tạo.** Tạo mảng `visited` hoặc ma trận có thể cần \(O(V)\) hoặc \(O(V^2)\) thời gian.

**Bỏ qua thao tác của hàng đợi hoặc ngăn xếp.** Cần dùng cấu trúc có thêm/xóa phần tử phù hợp trong \(O(1)\), hoặc tính cả chi phí dịch chuyển nếu dùng mảng không phù hợp.

**Rút gọn \(O(V+E)\) quá sớm.** Chỉ thay bằng \(O(V)\) khi có giả định \(E=O(V)\); chỉ thay bằng \(O(E)\) khi có quan hệ phù hợp giữa \(V\) và \(E\).

## 18. Quy trình phân tích một thuật toán đồ thị

Khi gặp một thuật toán đồ thị, có thể phân tích theo thứ tự:

1. Xác định đồ thị có hướng hay vô hướng, đơn hay đa cạnh.
2. Ghi rõ số đỉnh \(V\), số cạnh \(E\), và các giả định về mật độ.
3. Xác định biểu diễn: danh sách kề, ma trận kề hay danh sách cạnh.
4. Đếm số lần khởi tạo hoặc duyệt tất cả đỉnh.
5. Đếm tổng số mục cạnh/láng giềng được quét.
6. Xác định một cạnh có được lưu một lần hay hai lần.
7. Cộng chi phí hàng đợi, ngăn xếp, heap, sắp xếp hoặc cấu trúc đánh dấu.
8. Tính bộ nhớ biểu diễn riêng với bộ nhớ phụ của thuật toán.
9. Nếu chỉ duyệt từ một nguồn, xác định kích thước phần đồ thị được thăm.
10. Cộng chi phí đọc đầu vào, xây dựng biểu diễn và xuất kết quả nếu chúng thuộc phạm vi đo.

Một mô hình tổng quát thường hữu ích là:

\[
T(V,E)=
T_{\text{vertex}}(V)+
T_{\text{edge}}(E)+
T_{\text{other}}(V,E)
\]

Với BFS/DFS trên danh sách kề, hai thành phần đầu lần lượt là \(O(V)\) và \(O(E)\), còn chi phí phụ mỗi lần là hằng số. Vì vậy:

\[
T(V,E)=O(V+E)
\]

## 19. Tự kiểm tra

**Câu 1.** Vì sao BFS trên danh sách kề có thời gian \(O(V+E)\)?

**Gợi ý:** Mỗi đỉnh được đưa vào và lấy khỏi hàng đợi tối đa một lần; tổng số mục láng giềng được quét là \(E\) với đồ thị có hướng hoặc \(2E\) với đồ thị vô hướng.

**Câu 2.** Vì sao duyệt toàn bộ ma trận kề có thời gian \(\Theta(V^2)\), kể cả khi đồ thị thưa?

**Gợi ý:** Thuật toán kiểm tra đủ \(V\) ô trên mỗi hàng và có \(V\) hàng.

**Câu 3.** Tổng bậc của đồ thị vô hướng bằng bao nhiêu?

**Gợi ý:** \(\sum_v\deg(v)=2E\), vì mỗi cạnh đóng góp vào bậc của hai đầu mút.

**Câu 4.** Đồ thị có \(V=500\), \(E=0\). Vì sao thuật toán duyệt mọi thành phần vẫn cần \(O(V)\) thời gian?

**Gợi ý:** Phải kiểm tra từng đỉnh để xác định các đỉnh cô lập; không có cạnh không có nghĩa là không có công việc theo đỉnh.

**Câu 5.** Nếu dùng danh sách cạnh và quét toàn bộ danh sách để tìm láng giềng của từng đỉnh, tổng thời gian có thể là bao nhiêu?

**Gợi ý:** Một lần quét tốn \(O(E)\); lặp lại cho \(V\) đỉnh có thể tốn \(O(VE)\).

**Câu 6.** Khi nào có thể rút gọn \(O(V+E)\) thành \(O(E)\)?

**Gợi ý:** Khi có giả định bảo đảm \(V=O(E)\), chẳng hạn đồ thị vô hướng liên thông với \(V\geq2\) có \(E\geq V-1\).

**Câu 7.** Danh sách kề của đồ thị vô hướng có bao nhiêu mục láng giềng tổng cộng?

**Gợi ý:** Thông thường là \(2E\), vì mỗi cạnh được ghi ở danh sách của cả hai đầu mút.

**Câu 8.** Vì sao cần tính riêng chi phí xây dựng danh sách kề từ danh sách cạnh?

**Gợi ý:** Việc khởi tạo \(V\) danh sách và thêm \(E\) cạnh tốn \(O(V+E)\); đây là chi phí tiền xử lý phải cộng vào nếu nằm trong phạm vi thuật toán.

