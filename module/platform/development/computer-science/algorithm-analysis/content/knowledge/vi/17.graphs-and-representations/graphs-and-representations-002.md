# Danh sách kề so với ma trận kề trong phép duyệt láng giềng

Khi duyệt đồ thị, thuật toán thường cần lấy tất cả đỉnh kề với một đỉnh hiện tại. Cách lưu đồ thị quyết định công việc này phải kiểm tra bao nhiêu vị trí. Với **danh sách kề**, thuật toán đi qua đúng các láng giềng đã được lưu. Với **ma trận kề**, thuật toán thường quét cả một hàng gồm \(V\) ô để tìm các láng giềng, kể cả khi đỉnh chỉ có rất ít cạnh.

Sự khác biệt này ảnh hưởng trực tiếp đến thời gian duyệt BFS, DFS và bộ nhớ. Danh sách kề thường phù hợp với đồ thị thưa; ma trận kề có lợi khi đồ thị dày hoặc cần kiểm tra nhanh xem hai đỉnh có nối trực tiếp hay không. Không có biểu diễn nào tốt nhất cho mọi bài toán: lựa chọn phụ thuộc số đỉnh, số cạnh và những thao tác cần thực hiện thường xuyên.

## 1. Đỉnh, cạnh và láng giềng

Một đồ thị được ký hiệu:

\[
G=(V,E),
\]

trong đó:

- \(V\) là tập đỉnh.
- \(E\) là tập cạnh nối các đỉnh.
- \(n=|V|\) là số đỉnh.
- \(m=|E|\) là số cạnh.

Với đồ thị vô hướng, cạnh \(\{u,v\}\) nối hai đỉnh và quan hệ kề có tính đối xứng: nếu \(v\) là láng giềng của \(u\), thì \(u\) cũng là láng giềng của \(v\).

Với đồ thị có hướng, cạnh \((u,v)\) đi từ \(u\) đến \(v\). Khi đó cần phân biệt:

- **Láng giềng đi ra** của \(u\): các đỉnh \(v\) sao cho có cạnh \(u\to v\).
- **Láng giềng đi vào** của \(u\): các đỉnh \(v\) sao cho có cạnh \(v\to u\).

Bậc của một đỉnh trong đồ thị vô hướng là số cạnh kề với đỉnh đó, ký hiệu \(\deg(u)\). Trong đồ thị có hướng, bậc ra là \(\deg^+(u)\), bậc vào là \(\deg^-(u)\).

Phép **duyệt láng giềng** của \(u\) là thao tác liệt kê hoặc kiểm tra các đỉnh kề với \(u\). Nếu thuật toán cần xử lý mọi láng giềng, chi phí biểu diễn sẽ phụ thuộc vào số vị trí phải đọc để tìm chúng.

## 2. Danh sách kề lưu những gì?

Danh sách kề (adjacency list) lưu cho mỗi đỉnh một danh sách các đỉnh nối trực tiếp với nó.

Ví dụ đồ thị vô hướng có sáu đỉnh \(0,1,2,3,4,5\) và các cạnh:

\[
(0,1),(0,3),(1,2),(1,4),(2,3),(3,4),(4,5).
\]

Danh sách kề:

~~~text
0: 1, 3
1: 0, 2, 4
2: 1, 3
3: 0, 2, 4
4: 1, 3, 5
5: 4
~~~

Mỗi dòng chỉ chứa những đỉnh thực sự kề với đỉnh ở đầu dòng. Ví dụ, đỉnh 5 chỉ có một láng giềng là 4, nên danh sách của nó chỉ có một phần tử.

Trong đồ thị vô hướng, mỗi cạnh thường xuất hiện hai lần trong cấu trúc: một lần ở danh sách của mỗi đầu mút. Vì vậy tổng số mục láng giềng là \(2m\), nếu không tính cách xử lý khuyên riêng. Trong đồ thị có hướng, nếu chỉ lưu láng giềng đi ra, mỗi cạnh xuất hiện một lần, nên tổng số mục là \(m\).

Danh sách kề có thể được cài đặt bằng mảng các vector, danh sách liên kết hoặc cấu trúc tập hợp. Cấu trúc cụ thể ảnh hưởng hằng số và một số thao tác cập nhật, nhưng với danh sách các mục láng giềng thông thường, việc duyệt toàn bộ láng giềng của \(u\) cần:

\[
\boxed{\Theta(\deg(u))}
\]

thời gian với đồ thị vô hướng, hoặc \(\Theta(\deg^+(u))\) nếu duyệt láng giềng đi ra trong đồ thị có hướng.

## 3. Ma trận kề lưu những gì?

Ma trận kề (adjacency matrix) dùng một bảng \(V\times V\). Ô ở hàng \(u\), cột \(v\) cho biết có cạnh từ \(u\) đến \(v\) hay không.

Với đồ thị vô hướng ở ví dụ trên, ma trận kề là:

\[
A=
\begin{bmatrix}
0&1&0&1&0&0\\
1&0&1&0&1&0\\
0&1&0&1&0&0\\
1&0&1&0&1&0\\
0&1&0&1&0&1\\
0&0&0&0&1&0
\end{bmatrix}.
\]

Quy ước:

\[
A[u][v]=
\begin{cases}
1,&\text{nếu có cạnh }u\to v,\\
0,&\text{nếu không có cạnh }u\to v.
\end{cases}
\]

Với đồ thị vô hướng, ma trận đối xứng:

\[
A[u][v]=A[v][u].
\]

Với đồ thị có hướng, ma trận nói chung không đối xứng. Hàng \(u\) biểu diễn các cạnh đi ra từ \(u\); cột \(u\) biểu diễn các cạnh đi vào \(u\).

Ma trận có một ô cho mọi cặp đỉnh, bất kể cặp đó có cạnh hay không. Vì vậy, nó luôn cần:

\[
\boxed{\Theta(V^2)}
\]

ô nhớ theo mô hình mỗi ô chiếm một đơn vị lưu trữ. Nếu chỉ lưu giá trị Boolean dưới dạng bit, số bit vẫn là \(\Theta(V^2)\), dù số byte thực tế có thể nhỏ hơn đáng kể so với mảng số nguyên.

## 4. Duyệt láng giềng của một đỉnh: Θ(deg(u)) so với Θ(V)

Giả sử thuật toán cần xử lý tất cả láng giềng của đỉnh \(u\).

Với danh sách kề, chỉ cần đi qua các mục đã lưu:

~~~python
for v in adj[u]:
    process(v)
~~~

Nếu \(u\) có bậc \(d\), vòng lặp chạy \(d\) lần:

\[
T_{\mathrm{list}}(u)=\Theta(\deg(u)).
\]

Với ma trận kề, thuật toán phải kiểm tra từng ô trong hàng \(u\):

~~~python
for v in range(V):
    if matrix[u][v]:
        process(v)
~~~

Hàng có \(V\) ô nên chi phí quét là:

\[
T_{\mathrm{matrix}}(u)=\Theta(V).
\]

Điểm khác biệt cốt lõi là danh sách kề có số mục tỷ lệ với số láng giềng thực tế, còn ma trận kề có \(V\) vị trí cố định cho mọi đỉnh. Nếu đỉnh chỉ có hai láng giềng trong đồ thị có hàng nghìn đỉnh, danh sách kề chỉ đọc hai mục, trong khi ma trận vẫn phải kiểm tra cả hàng.

| Công việc với đỉnh \(u\) | Danh sách kề | Ma trận kề |
|---|---:|---:|
| Liệt kê toàn bộ láng giềng | \(\Theta(\deg(u))\) | \(\Theta(V)\) |
| Kiểm tra cạnh \(u\to v\) | \(O(\deg(u))\) khi tìm trong danh sách | \(\Theta(1)\) |
| Duyệt một mục láng giềng kế tiếp | \(\Theta(1)\) | Cần quét đến ô tiếp theo có cạnh; tổng hàng là \(\Theta(V)\) |
| Lưu láng giềng của một đỉnh | \(O(\deg(u))\) mục | \(V\) ô |

Với danh sách kề dùng hash set cho từng đỉnh, kiểm tra một cạnh có thể đạt \(O(1)\) kỳ vọng, nhưng phải trả thêm bộ nhớ và chi phí quản lý hash. Bảng trên mô tả danh sách kề dạng vector/list phổ biến.

## 5. Ví dụ đếm công việc trên cùng một đồ thị

Dùng đồ thị sáu đỉnh ở phần 2. Bậc của các đỉnh là:

| Đỉnh | Danh sách láng giềng | Bậc |
|---:|---|---:|
| 0 | 1, 3 | 2 |
| 1 | 0, 2, 4 | 3 |
| 2 | 1, 3 | 2 |
| 3 | 0, 2, 4 | 3 |
| 4 | 1, 3, 5 | 3 |
| 5 | 4 | 1 |

Nếu cần duyệt láng giềng của đỉnh 5:

- Danh sách kề đọc đúng 1 mục: đỉnh 4.
- Ma trận kề kiểm tra 6 ô trên hàng 5 để xác định chỉ có cạnh đến đỉnh 4.

Nếu cần duyệt láng giềng của đỉnh 1:

- Danh sách kề đọc 3 mục: 0, 2, 4.
- Ma trận kề vẫn kiểm tra 6 ô trên hàng 1.

Với đồ thị nhỏ, chênh lệch tuyệt đối không lớn. Khi \(V\) tăng nhưng bậc trung bình vẫn thấp, lượng ô 0 phải quét trong ma trận tăng nhanh hơn nhiều so với số mục danh sách kề.

## 6. Ảnh hưởng đến BFS và DFS

BFS và DFS thường xử lý một đỉnh bằng cách duyệt tất cả láng giềng của nó, rồi phát hiện những đỉnh chưa thăm.

### BFS hoặc DFS với danh sách kề

Mỗi đỉnh được đánh dấu và đưa vào hàng đợi/ngăn xếp hoặc ngăn xếp lời gọi một số lần hằng số. Khi xử lý một đỉnh, thuật toán duyệt danh sách láng giềng của nó.

Trong đồ thị vô hướng, tổng số mục láng giềng là \(2m\); trong đồ thị có hướng, tổng số mục láng giềng đi ra là \(m\). Vì vậy tổng chi phí duyệt cạnh là \(O(m)\), cộng với khởi tạo và xử lý đỉnh \(O(n)\):

\[
\boxed{T_{\mathrm{BFS/DFS,list}}=\Theta(V+E).}
\]

Đây là cận chặt khi thuật toán khởi tạo và thăm toàn bộ đỉnh, đồng thời duyệt các cạnh tương ứng.

### BFS hoặc DFS với ma trận kề

Khi xử lý một đỉnh \(u\), thuật toán quét toàn bộ hàng \(u\), gồm \(V\) ô. Nếu duyệt toàn bộ đồ thị, mỗi đỉnh được xử lý một lần và mỗi lần quét một hàng:

\[
\boxed{T_{\mathrm{BFS/DFS,matrix}}=\Theta(V^2).}
\]

Kết quả này không phụ thuộc trực tiếp vào số cạnh thực tế: một hàng vẫn có \(V\) ô dù chỉ chứa một vài giá trị 1.

| Thuật toán duyệt toàn đồ thị | Danh sách kề | Ma trận kề |
|---|---:|---:|
| BFS | \(\Theta(V+E)\) | \(\Theta(V^2)\) |
| DFS | \(\Theta(V+E)\) | \(\Theta(V^2)\) |
| Bộ nhớ biểu diễn đồ thị | \(\Theta(V+E)\) | \(\Theta(V^2)\) |
| Bộ nhớ phụ visited/queue/stack | \(O(V)\) | \(O(V)\) |

Bảng giả sử mỗi đỉnh được xử lý một lần và việc duyệt một hàng hoặc một danh sách láng giềng được thực hiện theo cách thông thường.

## 7. Đồ thị thưa và đồ thị dày

Sự khác biệt giữa hai biểu diễn rõ nhất khi xét mật độ cạnh.

**Đồ thị thưa (sparse graph)** có số cạnh nhỏ so với \(V^2\), thường là \(E=O(V)\) hoặc gần tuyến tính theo \(V\). Ví dụ: mạng đường bộ có số kết nối trực tiếp tương đối ít so với số cặp thành phố có thể có.

Với danh sách kề:

\[
S_{\mathrm{list}}=O(V+E)=O(V)
\]

khi \(E=O(V)\), và duyệt toàn đồ thị có thời gian \(O(V)\). Ma trận vẫn cần \(O(V^2)\) ô và BFS/DFS vẫn quét \(O(V^2)\) ô.

**Đồ thị dày (dense graph)** có số cạnh cùng bậc với \(V^2\). Với đồ thị đơn vô hướng, số cạnh tối đa là \(V(V-1)/2\); với đồ thị đơn có hướng không có khuyên, tối đa là \(V(V-1)\).

Khi \(E=\Theta(V^2)\):

\[
V+E=\Theta(V^2).
\]

Do đó, BFS/DFS bằng danh sách kề và ma trận kề đều có thời gian \(\Theta(V^2)\). Ma trận vẫn có lợi thế truy cập trực tiếp ô và bố trí dữ liệu liên tục; danh sách kề có thể phải quản lý nhiều mục và con trỏ hơn.

Không có một ngưỡng mật độ duy nhất áp dụng cho mọi hệ thống. Điểm chuyển đổi thực tế còn phụ thuộc kích thước phần tử, cách cấp phát, cache, thao tác cần dùng và việc ma trận có được đóng gói thành bit hay không.

## 8. Đồ thị có hướng và vô hướng cần lưu danh sách khác nhau

Với đồ thị vô hướng, cạnh \(\{u,v\}\) thường được thêm vào cả hai danh sách:

~~~python
adj[u].append(v)
adj[v].append(u)
~~~

Vì thế tổng số mục danh sách là \(2E\). Ma trận kề cũng đặt cả hai ô đối xứng:

~~~python
matrix[u][v] = 1
matrix[v][u] = 1
~~~

Với đồ thị có hướng, cạnh \(u\to v\) chỉ thêm \(v\) vào danh sách đi ra của \(u\):

~~~python
adj[u].append(v)
~~~

Ma trận chỉ đặt:

~~~python
matrix[u][v] = 1
~~~

Nếu thuật toán cần duyệt láng giềng đi vào của một đỉnh, danh sách kề đi ra không đủ. Có thể lưu thêm danh sách cạnh đảo, trong đó cạnh \(u\to v\) được ghi thành \(u\) trong danh sách đi vào của \(v\). Cách này dùng thêm \(O(E)\) bộ nhớ và cho phép duyệt láng giềng đi vào trong thời gian tỷ lệ với bậc vào.

Với ma trận, muốn duyệt cạnh đi vào của \(v\), ta quét cột \(v\), cũng gồm \(V\) ô. Nếu biểu diễn ma trận lưu theo hàng và cần duyệt nhiều cột, cách bố trí bộ nhớ có thể ảnh hưởng hiệu năng thực tế.

## 9. Đồ thị có trọng số

Nếu cạnh có trọng số, danh sách kề lưu cặp (đỉnh đích, trọng số):

~~~python
adj = [
    [(1, 7), (3, 2)],
    [(0, 7), (2, 4)],
    [(1, 4), (3, 5)],
    [(0, 2), (2, 5)]
]
~~~

Khi duyệt láng giềng của \(u\), thuật toán lấy trực tiếp từng cặp và đọc được trọng số tương ứng. Chi phí vẫn là \(\Theta(\deg(u))\) mục đối với đồ thị vô hướng, hoặc theo bậc ra với đồ thị có hướng.

Ma trận có trọng số lưu trọng số tại ô \(A[u][v]\). Cần có một giá trị hoặc dấu hiệu riêng biểu diễn “không có cạnh”. Không nên mặc định trọng số 0 có nghĩa không có cạnh, vì đồ thị có thể chứa cạnh trọng số 0.

Ma trận trọng số vẫn cần \(O(V^2)\) ô. Danh sách kề vẫn cần \(O(V+E)\) mục. Nếu đồ thị thưa, danh sách thường tiết kiệm bộ nhớ; nếu đồ thị dày hoặc cần tra trọng số giữa cặp đỉnh bất kỳ, ma trận có thể thuận tiện hơn.

## 10. Cạnh song song, khuyên và các trường hợp đặc biệt

Với đồ thị đơn, giữa một cặp đỉnh chỉ có tối đa một cạnh và thường không có khuyên. Nhưng một số bài toán cho phép nhiều cạnh song song hoặc cạnh nối một đỉnh với chính nó.

Danh sách kề có thể lưu nhiều mục giống nhau để biểu diễn các cạnh song song, kèm trọng số hoặc mã cạnh nếu cần phân biệt chúng. Ma trận Boolean chỉ cho biết có hay không có cạnh, nên không thể giữ số lượng hoặc danh tính của nhiều cạnh song song. Có thể thay ô Boolean bằng số đếm, danh sách trọng số hoặc một cấu trúc khác nếu bài toán cần thông tin đó.

Khuyên \(u\to u\) được lưu tại danh sách của \(u\) và tại ô \(A[u][u]\) trong ma trận. Với đồ thị vô hướng, quy ước đếm bậc của khuyên có thể tính hai đơn vị theo định nghĩa lý thuyết; khi cài đặt, cần thống nhất cách duyệt để không vô tình xử lý cạnh nhiều lần.

Những khác biệt này không thay đổi nguyên tắc chính: chi phí duyệt danh sách tỷ lệ với số mục thực lưu; chi phí quét hàng ma trận tỷ lệ với \(V\).

## 11. Thứ tự láng giềng và ảnh hưởng đến kết quả duyệt

Danh sách kề thường duyệt láng giềng theo thứ tự chúng được thêm vào. Ma trận kề khi quét cột từ 0 đến \(V-1\) thường phát hiện láng giềng theo thứ tự chỉ số đỉnh.

BFS hoặc DFS có thể tạo ra thứ tự thăm khác nhau tùy thứ tự duyệt láng giềng. Nếu bài toán chỉ yêu cầu tìm một đường đi, khoảng cách hoặc tập đỉnh liên thông, nhiều thứ tự duyệt có thể cho cùng kết quả đúng. Nếu cần thứ tự đầu ra xác định, phải quy định và chuẩn hóa thứ tự láng giềng.

Sắp xếp từng danh sách kề có thể tốn thêm chi phí. Nếu danh sách của \(u\) có \(d_u\) mục, sắp xếp bằng thuật toán so sánh thường tốn \(O(d_u\log d_u)\). Tổng chi phí chuẩn hóa thứ tự là:

\[
O\left(\sum_{u\in V}d_u\log d_u\right).
\]

Ma trận quét theo thứ tự chỉ số tự nhiên, nhưng vẫn trả chi phí \(O(V)\) cho mỗi hàng được duyệt. Việc chọn biểu diễn cần tính cả yêu cầu thứ tự đầu ra nếu có.

## 12. Ví dụ BFS bằng hai biểu diễn

Cùng một BFS có thể dùng danh sách kề hoặc ma trận kề. Khác biệt nằm ở vòng lặp lấy láng giềng.

### BFS với danh sách kề

~~~python
from collections import deque

def bfs_list(adj, start):
    visited = [False] * len(adj)
    order = []
    queue = deque([start])
    visited[start] = True

    while queue:
        u = queue.popleft()
        order.append(u)

        for v in adj[u]:
            if not visited[v]:
                visited[v] = True
                queue.append(v)

    return order
~~~

Vòng lặp trong chỉ đi qua các đỉnh kề với \(u\). Nếu duyệt toàn bộ đồ thị, tổng số mục được kiểm tra tỷ lệ với \(E\), cộng chi phí khởi tạo và xử lý đỉnh:

\[
T=\Theta(V+E).
\]

### BFS với ma trận kề

~~~python
from collections import deque

def bfs_matrix(matrix, start):
    n = len(matrix)
    visited = [False] * n
    order = []
    queue = deque([start])
    visited[start] = True

    while queue:
        u = queue.popleft()
        order.append(u)

        for v in range(n):
            if matrix[u][v]:
                if not visited[v]:
                    visited[v] = True
                    queue.append(v)

    return order
~~~

Mỗi lần lấy một đỉnh khỏi hàng đợi, vòng lặp quét toàn bộ \(n\) cột. Nếu tất cả đỉnh được duyệt, có \(n\) lần quét hàng:

\[
T=\Theta(n^2).
\]

Hai phiên bản có cùng logic BFS, nhưng chi phí của vòng lặp láng giềng khác nhau vì cấu trúc dữ liệu khác nhau.

## 13. Bộ nhớ phụ của BFS/DFS không phải bộ nhớ biểu diễn đồ thị

Khi so sánh hai biểu diễn, cần tách bộ nhớ lưu đồ thị khỏi bộ nhớ mà thuật toán duyệt cần thêm.

Bộ nhớ biểu diễn:

\[
S_{\mathrm{list}}=O(V+E),
\qquad
S_{\mathrm{matrix}}=O(V^2).
\]

BFS thường cần mảng visited và hàng đợi, mỗi cấu trúc có tối đa \(O(V)\) mục. DFS lặp cần mảng visited và stack; DFS đệ quy dùng call stack có độ sâu tối đa \(O(V)\). Đây là bộ nhớ phụ của thuật toán, không phải chi phí riêng của danh sách kề hay ma trận kề.

Tổng bộ nhớ có thể viết:

\[
S_{\mathrm{total}}
=
S_{\mathrm{representation}}
+
S_{\mathrm{traversal}}.
\]

Với danh sách kề, tổng thường là \(O(V+E)\). Với ma trận, tổng thường là \(O(V^2)\), vì phần biểu diễn chi phối khi \(V\) tăng.

## 14. Chọn biểu diễn theo thao tác thường xuyên

Có thể dùng các câu hỏi sau để lựa chọn:

- Nếu thuật toán liên tục duyệt láng giềng của nhiều đỉnh trong đồ thị thưa, danh sách kề thường tiết kiệm cả thời gian lẫn bộ nhớ.
- Nếu đồ thị dày, số cạnh đã là \(\Theta(V^2)\), nên ma trận không làm tăng bậc thời gian duyệt toàn đồ thị.
- Nếu cần kiểm tra rất nhiều lần xem cạnh \(u\to v\) có tồn tại hay không, ma trận cung cấp truy cập trực tiếp \(O(1)\).
- Nếu cần liệt kê láng giềng đi vào và đi ra trong đồ thị có hướng, có thể lưu cả danh sách thuận và danh sách đảo.
- Nếu cần lưu nhiều cạnh song song hoặc thông tin riêng cho từng cạnh, danh sách kề thường biểu diễn tự nhiên hơn.
- Nếu số đỉnh thay đổi thường xuyên, cần tính chi phí mở rộng ma trận vì thêm một đỉnh mới làm tăng số ô theo cả hàng và cột.

Một số ứng dụng điển hình:

| Tình huống | Biểu diễn thường phù hợp | Lý do |
|---|---|---|
| Mạng xã hội lớn, ít kết nối so với mọi cặp người dùng | Danh sách kề | Không lưu hàng triệu hoặc hàng tỷ ô không có cạnh |
| Mạng đường bộ thưa | Danh sách kề | Duyệt các tuyến nối trực tiếp |
| Đồ thị nhỏ và dày | Ma trận kề | Truy cập cặp đỉnh nhanh, quét hàng đơn giản |
| Bài toán cần kiểm tra cạnh liên tục | Ma trận kề hoặc hash set | Tra cứu cạnh nhanh |
| Đồ thị đa cạnh, cạnh có nhiều thuộc tính | Danh sách kề | Lưu riêng từng cạnh và dữ liệu kèm theo |

Đây là hướng lựa chọn theo đặc điểm thao tác, không phải quy tắc cứng. Cấu trúc thực tế có thể kết hợp nhiều biểu diễn nếu ứng dụng cần cả duyệt láng giềng và kiểm tra cạnh nhanh.

## 15. Quy trình phân tích chi phí duyệt láng giềng

Khi phân tích một thuật toán trên đồ thị, hãy làm theo các bước:

1. **Xác định loại đồ thị:** có hướng hay vô hướng, có trọng số hay không, có cạnh song song hay khuyên không.
2. **Đếm số đỉnh và cạnh:** ký hiệu \(V\) và \(E\); xác định đồ thị thưa hay dày.
3. **Xác định thao tác cần thực hiện:** liệt kê láng giềng, kiểm tra một cạnh, duyệt toàn đồ thị hay chỉ tìm từ một nguồn.
4. **Viết vòng lặp lấy láng giềng:** nó duyệt danh sách có \(deg(u)\) mục hay quét hàng có \(V\) ô?
5. **Cộng chi phí qua các đỉnh:** danh sách kề cho tổng bậc, ma trận cho tối đa \(V\) lần kiểm tra trên mỗi đỉnh được xử lý.
6. **Phân tích bộ nhớ biểu diễn:** \(O(V+E)\) với danh sách, \(O(V^2)\) với ma trận.
7. **Cộng bộ nhớ phụ:** visited, queue, stack và dữ liệu tạm.
8. **Kiểm tra giả định cài đặt:** danh sách có dùng hash set không, ma trận có bit-pack không, có cần duyệt cạnh vào không.
9. **Nêu rõ trường hợp phân tích:** một đỉnh, một thành phần liên thông, hay toàn bộ đồ thị.

Với một lần duyệt toàn bộ láng giềng của \(u\), có thể bắt đầu bằng:

\[
T_{\mathrm{list}}(u)=\Theta(\deg(u)),
\qquad
T_{\mathrm{matrix}}(u)=\Theta(V).
\]

Với BFS/DFS trên toàn đồ thị:

\[
T_{\mathrm{list}}=\Theta(V+E),
\qquad
T_{\mathrm{matrix}}=\Theta(V^2).
\]

Các công thức này là nền tảng để đánh giá liệu biểu diễn đồ thị có phù hợp với quy mô và kiểu truy vấn của thuật toán hay không.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Duyệt láng giềng luôn tốn \(O(V)\). | Danh sách kề chỉ duyệt các mục thực tế, tốn \(\Theta(\deg(u))\). |
| Ma trận kề chỉ kiểm tra các cạnh tồn tại. | Khi liệt kê láng giềng, cách quét hàng thông thường phải kiểm tra \(V\) ô. |
| BFS luôn có thời gian \(O(V+E)\). | Cận này áp dụng trực tiếp cho danh sách kề; với ma trận, BFS thông thường tốn \(\Theta(V^2)\). |
| Đồ thị vô hướng chỉ lưu mỗi cạnh một lần trong danh sách. | Danh sách kề thường lưu cạnh ở cả hai đầu mút, tổng \(2E\) mục. |
| Ma trận kề luôn tốn ít bộ nhớ hơn. | Ma trận dùng \(O(V^2)\) ô; danh sách dùng \(O(V+E)\), thường tốt hơn khi đồ thị thưa. |
| Đồ thị dày thì hai biểu diễn có cùng mọi chi phí. | Thời gian duyệt toàn đồ thị cùng bậc, nhưng tra cứu cạnh, hằng số và bố trí bộ nhớ vẫn khác. |
| Ma trận Boolean biểu diễn đầy đủ mọi loại cạnh. | Nó không giữ riêng nhiều cạnh song song hoặc trọng số từng cạnh nếu không mở rộng cách lưu. |
| Danh sách kề đi ra đủ để duyệt cạnh đi vào. | Đồ thị có hướng cần danh sách đảo hoặc phải quét cột ma trận để lấy láng giềng đi vào. |
| Bộ nhớ visited là bộ nhớ của danh sách kề. | visited là bộ nhớ phụ của thuật toán duyệt, cần tính riêng với bộ nhớ biểu diễn đồ thị. |

Khi chọn biểu diễn, hãy nhìn vào số mục mà vòng lặp thực sự phải đọc. Danh sách kề đọc theo bậc của đỉnh, nên phù hợp khi đồ thị thưa và thuật toán chủ yếu duyệt cạnh. Ma trận kề quét \(V\) ô cho mỗi đỉnh được xử lý, nhưng cho phép kiểm tra một cặp đỉnh trực tiếp và phù hợp với đồ thị dày. Tách riêng thời gian duyệt láng giềng, tổng thời gian BFS/DFS và bộ nhớ biểu diễn sẽ giúp kết luận đúng theo cấu trúc đồ thị và thao tác của bài toán.
