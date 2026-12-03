# BFS và DFS theo biểu diễn đồ thị

BFS (Breadth-First Search, tìm kiếm theo chiều rộng) và DFS (Depth-First Search, tìm kiếm theo chiều sâu) là hai cách duyệt đồ thị cơ bản. Cả hai đều đánh dấu đỉnh đã thăm để tránh xử lý lặp vô hạn, nhưng thứ tự khám phá và cấu trúc dữ liệu điều khiển khác nhau: BFS dùng hàng đợi để xử lý theo từng lớp khoảng cách, còn DFS dùng ngăn xếp hoặc lời gọi đệ quy để đi sâu trước khi quay lui.

Chi phí của hai thuật toán không chỉ phụ thuộc số đỉnh và số cạnh. Cách lưu đồ thị quyết định cách tìm các đỉnh kề. Với danh sách kề, thuật toán chỉ duyệt những cạnh thực sự tồn tại nên thường có chi phí \(O(V+E)\). Với ma trận kề, mỗi lần cần tìm hàng xóm phải quét cả một hàng gồm \(V\) ô, nên duyệt toàn bộ đồ thị có chi phí \(O(V^2)\).

Sau bài học, người học có thể:

- Mô tả cách BFS và DFS khám phá đỉnh, cạnh và xử lý đỉnh đã thăm.
- Viết thuật toán duyệt đồ thị bằng danh sách kề và ma trận kề.
- Giải thích chi phí \(O(V+E)\) và \(O(V^2)\) từ số thao tác thực tế.
- Phân biệt duyệt từ một đỉnh nguồn với duyệt toàn bộ đồ thị không liên thông.
- Dùng BFS để tìm đường đi ngắn nhất theo số cạnh trong đồ thị không trọng số.
- Chọn biểu diễn đồ thị phù hợp với mật độ cạnh và loại truy vấn.

## 1. Mô hình đồ thị và ký hiệu

Một đồ thị được ký hiệu \(G=(V,E)\), trong đó:

- \(V\) là tập đỉnh; số đỉnh là \(|V|=V\) khi dùng \(V\) làm ký hiệu số lượng.
- \(E\) là tập cạnh; số cạnh là \(|E|=E\).
- Hai đỉnh được gọi là kề nhau nếu có cạnh nối chúng.

Trong bài này, \(V\) và \(E\) trong công thức độ phức tạp biểu thị số lượng đỉnh và cạnh, không phải tên của tập hợp.

Đồ thị có thể có hướng hoặc vô hướng. Với đồ thị vô hướng, mỗi cạnh \(\{u,v\}\) thường được lưu trong danh sách kề của cả \(u\) và \(v\), nên tổng số phần tử trong tất cả danh sách kề bằng \(2E\). Với đồ thị có hướng, cạnh \((u,v)\) chỉ xuất hiện trong danh sách kề đi ra của \(u\), nên tổng số phần tử là \(E\).

BFS và DFS có thể áp dụng cho cả hai loại đồ thị. Cần xác định rõ ta đang duyệt theo cạnh đi ra, cạnh đi vào hay cạnh không hướng theo mô hình bài toán.

## 2. Hai cách biểu diễn đồ thị phổ biến

### Danh sách kề

Danh sách kề lưu cho mỗi đỉnh một tập các đỉnh có cạnh đi ra từ nó. Ví dụ đồ thị vô hướng:

    A -- B
    |    |
    C -- D
    |
    E

Một cách biểu diễn:

    A: B, C
    B: A, D
    C: A, D, E
    D: B, C
    E: C

Danh sách kề chỉ lưu các cạnh có thật. Bộ nhớ cần \(O(V+E)\), bao gồm vùng lưu các đỉnh và các phần tử kề.

Ưu điểm:

- Duyệt tất cả hàng xóm của một đỉnh trong \(O(\deg(u))\), với \(\deg(u)\) là bậc của đỉnh.
- Phù hợp với đồ thị thưa, nơi \(E\) nhỏ hơn nhiều so với \(V^2\).
- Dễ thêm cạnh và duyệt các cạnh hiện có.

Hạn chế:

- Kiểm tra trực tiếp xem một cạnh cụ thể \((u,v)\) có tồn tại hay không thường cần tìm \(v\) trong danh sách của \(u\), tốn \(O(\deg(u))\) nếu danh sách chưa được lập chỉ mục hoặc dùng cấu trúc tra cứu bổ sung.

### Ma trận kề

Ma trận kề là ma trận \(A\) kích thước \(V\times V\). Với đồ thị không trọng số:

\[
A[u][v]=
\begin{cases}
1, & \text{nếu có cạnh }(u,v),\\
0, & \text{nếu không có cạnh }(u,v).
\end{cases}
\]

Với đồ thị vô hướng, ma trận đối xứng: \(A[u][v]=A[v][u]\). Với đồ thị có hướng, ma trận không nhất thiết đối xứng.

Ưu điểm:

- Kiểm tra một cạnh có tồn tại hay không trong \(O(1)\).
- Cấu trúc đơn giản và truy cập trực tiếp theo hai chỉ số.
- Phù hợp với đồ thị dày hoặc bài toán thường xuyên kiểm tra quan hệ giữa hai đỉnh.

Hạn chế:

- Cần \(O(V^2)\) ô nhớ kể cả khi đồ thị chỉ có ít cạnh.
- Muốn liệt kê hàng xóm của một đỉnh phải quét \(V\) ô trong hàng tương ứng.

Với đồ thị có trọng số, ô ma trận có thể lưu trọng số cạnh. Cần quy ước riêng cho trường hợp không có cạnh; không nên dùng trọng số 0 làm dấu vắng cạnh nếu cạnh có trọng số 0 là hợp lệ.

## 3. Trạng thái đã thăm

BFS và DFS cần theo dõi đỉnh nào đã được phát hiện. Thông thường dùng mảng Boolean:

    visited[v] = false  # ban đầu chưa thăm

Khi một đỉnh được phát hiện lần đầu, đánh dấu ngay:

    visited[v] = true

Việc đánh dấu đúng thời điểm giúp mỗi đỉnh được đưa vào hàng đợi hoặc ngăn xếp có kiểm soát. Với BFS, nên đánh dấu ngay khi đưa đỉnh vào hàng đợi, không chờ đến lúc lấy ra. Nếu đánh dấu muộn, nhiều đỉnh kề có thể cùng đưa một đỉnh vào hàng đợi nhiều lần.

Mảng visited có \(V\) phần tử, nên cần \(O(V)\) bộ nhớ. Nếu muốn khôi phục đường đi hoặc khoảng cách, ta có thể bổ sung:

- parent[v]: đỉnh đã phát hiện v.
- dist[v]: số cạnh từ nguồn đến v trong BFS.

Hai mảng bổ sung cũng cần \(O(V)\) bộ nhớ.

## 4. BFS: duyệt theo chiều rộng

BFS xử lý các đỉnh theo thứ tự khoảng cách không giảm tính từ đỉnh nguồn. Thuật toán dùng hàng đợi FIFO (vào trước, ra trước):

1. Đánh dấu đỉnh nguồn đã thăm và đưa vào hàng đợi.
2. Lấy đỉnh đầu hàng đợi ra.
3. Duyệt các hàng xóm của đỉnh đó.
4. Với mỗi hàng xóm chưa thăm, đánh dấu, ghi cha hoặc khoảng cách nếu cần, rồi đưa vào cuối hàng đợi.
5. Lặp đến khi hàng đợi rỗng.

Giả mã cho danh sách kề:

    BFS(G, source):
        for each vertex v:
            visited[v] = false
            dist[v] = infinity
            parent[v] = NIL

        visited[source] = true
        dist[source] = 0
        enqueue(queue, source)

        while queue is not empty:
            u = dequeue(queue)

            for each v in Adj[u]:
                if not visited[v]:
                    visited[v] = true
                    dist[v] = dist[u] + 1
                    parent[v] = u
                    enqueue(queue, v)

Khi một đỉnh \(v\) được phát hiện từ \(u\), đường đi đến \(v\) có thêm đúng một cạnh so với đường đi đến \(u\). Vì BFS xử lý theo từng lớp, lần đầu phát hiện \(v\) đã cho ta khoảng cách ngắn nhất tính theo số cạnh.

### Các lớp BFS

Nếu nguồn là \(s\), các lớp có thể được mô tả:

- Lớp 0: chỉ có \(s\).
- Lớp 1: các đỉnh đi được từ \(s\) bằng một cạnh.
- Lớp 2: các đỉnh có đường đi ngắn nhất gồm hai cạnh.
- Tiếp tục tương tự cho các khoảng cách lớn hơn.

Ví dụ:

    A -- B -- D
    |    |
    C -- E -- F

Bắt đầu tại A, thứ tự các đỉnh trong cùng một lớp có thể thay đổi theo thứ tự lưu hàng xóm, nhưng các lớp khoảng cách là:

    Khoảng cách 0: A
    Khoảng cách 1: B, C
    Khoảng cách 2: D, E
    Khoảng cách 3: F

BFS tìm được đường đi ngắn nhất theo số cạnh trong đồ thị không trọng số. Nếu cạnh có trọng số khác nhau, BFS không đảm bảo đường đi có tổng trọng số nhỏ nhất; cần thuật toán phù hợp như Dijkstra khi trọng số không âm.

## 5. DFS: duyệt theo chiều sâu

DFS đi sâu theo một nhánh chưa thăm; khi không còn hàng xóm chưa thăm, thuật toán quay lui để tiếp tục ở nhánh khác. Có thể triển khai bằng đệ quy hoặc ngăn xếp tường minh.

### DFS đệ quy

    DFS-Visit(G, u):
        visited[u] = true

        for each v in Adj[u]:
            if not visited[v]:
                parent[v] = u
                DFS-Visit(G, v)

    DFS(G):
        for each vertex u:
            visited[u] = false
            parent[u] = NIL

        for each vertex u:
            if not visited[u]:
                DFS-Visit(G, u)

Vòng lặp bên ngoài bảo đảm mọi thành phần liên thông đều được duyệt. Nếu chỉ gọi DFS-Visit(G, source), thuật toán chỉ duyệt các đỉnh có thể đi tới từ nguồn theo hướng cạnh đang xét.

### DFS dùng ngăn xếp

Có thể thay đệ quy bằng ngăn xếp:

    DFS-Iterative(G, source):
        for each vertex v:
            visited[v] = false

        push(stack, source)

        while stack is not empty:
            u = pop(stack)

            if visited[u]:
                continue

            visited[u] = true

            for each v in Adj[u]:
                if not visited[v]:
                    push(stack, v)

Trong cách viết này, một đỉnh có thể được đưa vào ngăn xếp từ nhiều đỉnh kề trước khi được lấy ra và đánh dấu. Điều đó không làm thay đổi bậc thời gian: mỗi đỉnh có thể được đẩy theo số cạnh kề của nó, nên tổng số lần đẩy vẫn \(O(V+E)\) với danh sách kề. Nếu muốn tránh các bản sao trong ngăn xếp, có thể đánh dấu ngay khi đẩy, nhưng thứ tự duyệt khi đó phụ thuộc cách cập nhật trạng thái và thứ tự hàng xóm.

DFS đệ quy thường ngắn gọn, nhưng một đường đi dài có thể tạo độ sâu đệ quy \(O(V)\). Với đồ thị lớn, ngăn xếp tường minh hoặc giới hạn ngăn xếp có thể cần thiết để tránh tràn ngăn xếp chương trình.

## 6. Chi phí BFS và DFS với danh sách kề

Xét duyệt toàn bộ đồ thị bằng danh sách kề:

- Khởi tạo visited cần \(O(V)\).
- Mỗi đỉnh được phát hiện và xử lý một số lần hằng số, nên phần xử lý đỉnh là \(O(V)\).
- Vòng lặp duyệt hàng xóm đi qua mỗi phần tử danh sách kề một lần. Tổng số phần tử kề là \(E\) với đồ thị có hướng và \(2E\) với đồ thị vô hướng.

Do đó:

\[
T_{\mathrm{BFS}}(V,E)=O(V+E),
\]

và:

\[
T_{\mathrm{DFS}}(V,E)=O(V+E).
\]

Hai thuật toán có cùng bậc thời gian trên cùng biểu diễn, dù thứ tự duyệt khác nhau.

Nếu chỉ bắt đầu từ một nguồn \(s\), gọi \(V_s\) là số đỉnh đạt được từ \(s\), \(E_s\) là số cạnh được duyệt trong vùng đạt được. Khi đó chi phí với danh sách kề là:

\[
O(V_s+E_s),
\]

ngoài chi phí khởi tạo mảng kích thước \(V\) nếu cài đặt khởi tạo toàn bộ visited trước. Trong nhiều phân tích chuẩn, thuật toán toàn đồ thị được xét nên dùng \(O(V+E)\).

### Vì sao mỗi cạnh chỉ được xét hữu hạn lần?

Với đồ thị có hướng, mỗi cạnh \((u,v)\) nằm trong danh sách kề của đúng một đỉnh \(u\), và danh sách này được duyệt khi \(u\) được xử lý. Mỗi cạnh vì thế được xét một lần.

Với đồ thị vô hướng, cạnh \(\{u,v\}\) xuất hiện hai lần: một lần trong danh sách của \(u\), một lần trong danh sách của \(v\). Mỗi cạnh bị xét hai lần, nhưng hệ số 2 không ảnh hưởng đến độ phức tạp:

\[
O(V+2E)=O(V+E).
\]

## 7. Chi phí BFS và DFS với ma trận kề

Với ma trận kề, khi xử lý một đỉnh \(u\), thuật toán phải kiểm tra các ô:

    A[u][0], A[u][1], ..., A[u][V-1]

để tìm mọi hàng xóm. Mỗi hàng có \(V\) ô, kể cả khi đỉnh chỉ có một hoặc không có cạnh.

Trong một lần duyệt toàn bộ đồ thị, mỗi đỉnh được xử lý và quét một hàng. Tổng số ô kiểm tra là:

\[
V\times V=V^2.
\]

Vì vậy:

\[
T_{\mathrm{BFS,matrix}}(V)=O(V^2),
\qquad
T_{\mathrm{DFS,matrix}}(V)=O(V^2).
\]

Khởi tạo trạng thái visited cần \(O(V)\), nhưng bị chi phối bởi chi phí quét ma trận. Bộ nhớ biểu diễn đồ thị là \(O(V^2)\).

Nếu chỉ duyệt từ một nguồn và chỉ có \(V_s\) đỉnh được phát hiện, thuật toán quét \(V\) ô cho mỗi đỉnh được xử lý, nên chi phí có thể mô tả là \(O(V\cdot V_s)\), ngoài chi phí khởi tạo. Cận trên tổng quát vẫn là \(O(V^2)\).

## 8. Bảng so sánh theo biểu diễn

| Công việc | Danh sách kề | Ma trận kề |
|---|---:|---:|
| Bộ nhớ lưu đồ thị | \(O(V+E)\) | \(O(V^2)\) |
| Kiểm tra cạnh \((u,v)\) | \(O(\deg(u))\) trong danh sách thường | \(O(1)\) |
| Liệt kê hàng xóm của \(u\) | \(O(\deg(u))\) | \(O(V)\) |
| BFS toàn đồ thị | \(O(V+E)\) | \(O(V^2)\) |
| DFS toàn đồ thị | \(O(V+E)\) | \(O(V^2)\) |
| Phù hợp điển hình | Đồ thị thưa | Đồ thị dày hoặc cần kiểm tra cạnh thường xuyên |

Nếu đồ thị đơn vô hướng có tối đa \(V(V-1)/2\) cạnh, đồ thị dày có \(E=\Theta(V^2)\). Khi đó \(O(V+E)=O(V^2)\), nên bậc thời gian BFS/DFS trên danh sách kề và ma trận kề có thể giống nhau. Tuy nhiên, ma trận vẫn có lợi thế kiểm tra cạnh \(O(1)\) và cách truy cập liên tục; danh sách kề thường tiết kiệm bộ nhớ hơn khi số cạnh thấp hơn nhiều so với \(V^2\).

## 9. Đồ thị không liên thông và duyệt toàn bộ

Một lần BFS hoặc DFS bắt đầu từ nguồn chỉ thăm các đỉnh có thể đạt được từ nguồn. Nếu đồ thị vô hướng không liên thông, những thành phần khác sẽ không được chạm tới.

Muốn duyệt mọi đỉnh, dùng vòng lặp ngoài:

    for each vertex s:
        if not visited[s]:
            BFS-Component(G, s)

Hoặc thay BFS bằng DFS. Mỗi khi gặp một đỉnh chưa thăm, ta bắt đầu duyệt một thành phần mới. Với đồ thị vô hướng, cách này tìm được các thành phần liên thông. Với đồ thị có hướng, nó tạo ra các vùng đạt được theo hướng cạnh từ những nguồn chưa thăm, không đồng nghĩa trực tiếp với thành phần liên thông mạnh.

Vòng lặp ngoài kiểm tra mỗi đỉnh một lần. Tổng thời gian vẫn là \(O(V+E)\) với danh sách kề và \(O(V^2)\) với ma trận kề. Không cần chạy lại thuật toán từ mọi đỉnh đã thăm.

## 10. BFS và DFS giải quyết những bài toán nào?

### Ứng dụng của BFS

- Tìm số cạnh ít nhất từ một nguồn đến mọi đỉnh có thể đạt được trong đồ thị không trọng số.
- Khôi phục một đường đi ngắn nhất bằng mảng parent.
- Tính khoảng cách theo lớp, kiểm tra hai phía (bipartite) bằng cách tô màu theo mức.
- Tìm các thành phần liên thông trong đồ thị vô hướng khi kết hợp vòng lặp ngoài.
- Tìm khoảng cách trong mê cung hoặc lưới, nếu mỗi bước di chuyển có cùng chi phí.

Để khôi phục đường đi từ \(s\) đến \(t\), lần theo parent[t], rồi parent[parent[t]] cho đến \(s\), sau đó đảo ngược danh sách. Nếu \(t\) chưa được thăm, không có đường đi theo hướng đã duyệt.

### Ứng dụng của DFS

- Phát hiện chu trình bằng trạng thái màu hoặc thông tin cha, tùy đồ thị có hướng hay vô hướng.
- Tìm thành phần liên thông và thành phần liên thông mạnh khi kết hợp các thuật toán tương ứng.
- Sắp xếp topo trong đồ thị có hướng không chu trình (DAG), dựa trên thứ tự kết thúc DFS.
- Phân tích cầu, khớp và các cấu trúc liên thông bằng thời điểm vào và giá trị low-link.
- Duyệt không gian trạng thái, mê cung hoặc cấu trúc phân cấp.

DFS không đảm bảo đường đi tìm được có ít cạnh nhất. Nếu yêu cầu là đường đi ngắn nhất theo số cạnh, hãy dùng BFS trên đồ thị không trọng số.

## 11. Thứ tự duyệt và tính xác định

Thứ tự BFS/DFS có thể khác nhau tùy thứ tự hàng xóm trong danh sách kề hoặc cách quét ma trận. Nếu một đỉnh có nhiều hàng xóm chưa thăm, thuật toán sẽ chọn theo thứ tự được lưu hoặc quét.

Ví dụ, từ đỉnh A có hai hàng xóm B và C:

    A: B, C

BFS có thể phát hiện B trước C. Nếu danh sách được lưu thành:

    A: C, B

thì C có thể được phát hiện trước. Khoảng cách BFS vẫn không đổi, nhưng cây BFS và đường đi được chọn khi có nhiều đường ngắn nhất có thể khác.

Tương tự, DFS có thể tạo cây tìm kiếm khác nhau tùy thứ tự hàng xóm. Điều này không làm thay đổi cận \(O(V+E)\) với danh sách kề, vì tổng số đỉnh và cạnh được xét vẫn bị chặn như nhau.

Nếu ứng dụng yêu cầu thứ tự duyệt ổn định, cần quy định thứ tự hàng xóm, chẳng hạn sắp xếp danh sách kề theo mã đỉnh. Việc sắp xếp có chi phí bổ sung; với danh sách kề, tổng chi phí sắp xếp có thể là \(O(\sum_u \deg(u)\log\deg(u))\).

## 12. Ví dụ phân tích chi phí theo mật độ

Giả sử có \(V=10.000\) đỉnh.

**Trường hợp đồ thị thưa:** mỗi đỉnh có trung bình khoảng 3 cạnh đi ra, do đó \(E\) cùng bậc với \(V\). Với danh sách kề:

\[
O(V+E)=O(V).
\]

Ma trận kề vẫn phải quét khoảng \(V^2=100.000.000\) ô trong một lượt duyệt toàn đồ thị.

**Trường hợp đồ thị dày:** số cạnh có bậc \(V^2\). Khi đó:

\[
O(V+E)=O(V^2).
\]

Danh sách kề phải duyệt số cạnh rất lớn; ma trận cũng quét \(V^2\) ô. Hai biểu diễn có cùng bậc thời gian cho BFS/DFS, nhưng yêu cầu bộ nhớ và hiệu quả của thao tác kiểm tra cạnh vẫn khác nhau.

Ví dụ này cho thấy không thể chỉ nhìn \(V\) để kết luận chi phí duyệt. Cần xét cả \(E\) và cách biểu diễn.

## 13. Quy trình phân tích BFS/DFS theo biểu diễn

Khi nhận một bài toán duyệt đồ thị, hãy lần lượt:

1. **Xác định loại đồ thị.** Có hướng hay vô hướng? Có trọng số không? Có cho phép cạnh song song hoặc khuyên không?
2. **Xác định biểu diễn.** Danh sách kề, ma trận kề hay cấu trúc khác?
3. **Xác định phạm vi duyệt.** Chỉ từ một nguồn hay toàn bộ đồ thị, kể cả các thành phần không liên thông?
4. **Đếm chi phí khởi tạo.** Mảng visited, parent, dist thường cần \(O(V)\).
5. **Đếm số lần xử lý đỉnh.** Mỗi đỉnh được đánh dấu và xử lý tối đa một số lần hằng số trong cài đặt chuẩn.
6. **Đếm chi phí tìm hàng xóm.** Danh sách kề duyệt \(\deg(u)\) phần tử; ma trận kề quét \(V\) ô cho mỗi đỉnh xử lý.
7. **Cộng chi phí trên toàn đồ thị.** Với danh sách kề, tổng bậc là \(E\) hoặc \(2E\); với ma trận, có tối đa \(V\) hàng, mỗi hàng \(V\) ô.
8. **Tách bộ nhớ.** Báo riêng bộ nhớ của biểu diễn đồ thị và bộ nhớ phụ của thuật toán.
9. **Kiểm tra yêu cầu kết quả.** BFS phù hợp với đường đi ít cạnh trong đồ thị không trọng số; DFS phù hợp với các bài toán dựa trên cấu trúc khám phá và quay lui.

## 14. Những lỗi phân tích thường gặp

**Viết BFS/DFS luôn là \(O(V+E)\).** Kết quả này thường giả định danh sách kề. Với ma trận kề, việc tìm hàng xóm phải quét cả hàng và tổng chi phí là \(O(V^2)\).

**Chỉ đếm số đỉnh được lấy khỏi hàng đợi hoặc ngăn xếp.** Cần cộng cả chi phí duyệt hàng xóm. Trong đồ thị dày, phần cạnh có thể chi phối.

**Quên đánh dấu đỉnh đã thăm.** Đồ thị có chu trình có thể khiến thuật toán lặp lại hoặc không kết thúc. Đánh dấu đúng thời điểm giúp kiểm soát số lần phát hiện.

**Đánh dấu BFS khi lấy khỏi hàng đợi thay vì khi đưa vào.** Một đỉnh có thể bị nhiều đỉnh cùng lớp đưa vào hàng đợi nhiều lần. Đánh dấu khi enqueue giúp mỗi đỉnh được đưa vào một lần trong cài đặt chuẩn.

**Cho rằng một lần duyệt từ nguồn bao phủ toàn đồ thị.** Đồ thị có thể không liên thông; cần vòng lặp ngoài qua tất cả đỉnh chưa thăm nếu yêu cầu duyệt toàn bộ.

**Cho rằng DFS tìm đường đi ngắn nhất.** DFS ưu tiên đi sâu, không xử lý theo lớp khoảng cách. BFS mới đảm bảo đường đi ít cạnh nhất trong đồ thị không trọng số.

**Bỏ qua chi phí lưu trữ.** Ma trận kề dùng \(O(V^2)\) bộ nhớ ngay cả khi đồ thị thưa. Độ phức tạp thời gian và bộ nhớ cần được phân tích riêng.

## 15. Bài tập tự kiểm tra

### Bài 1. Danh sách kề

Một đồ thị vô hướng có \(V=1.000\) đỉnh và \(E=2.500\) cạnh. Hãy tính tổng số phần tử trong tất cả danh sách kề và nêu bậc thời gian BFS toàn đồ thị.

**Gợi ý:** Mỗi cạnh vô hướng xuất hiện trong hai danh sách kề.

### Bài 2. Ma trận kề

Một đồ thị có \(V=2.000\) đỉnh được lưu bằng ma trận kề. Khi BFS xử lý toàn bộ đồ thị, cần kiểm tra tối đa bao nhiêu ô ma trận để tìm hàng xóm? Vì sao số cạnh thực tế không làm giảm số ô phải quét?

**Gợi ý:** Mỗi đỉnh được xử lý tương ứng với một hàng có \(V\) ô.

### Bài 3. Đường đi ngắn nhất

Một bản đồ được mô hình hóa thành đồ thị không trọng số. Cần tìm số bước ít nhất từ vị trí bắt đầu đến tất cả vị trí có thể đến. Nên dùng BFS hay DFS? Hãy giải thích vai trò của hàng đợi.

**Gợi ý:** BFS xử lý các lớp theo số cạnh từ nguồn.

### Bài 4. Đồ thị không liên thông

Một đồ thị vô hướng có 4 thành phần liên thông. Nếu chỉ gọi BFS một lần từ một đỉnh, thuật toán có thăm tất cả đỉnh không? Hãy mô tả cách duyệt toàn đồ thị và phân tích chi phí.

**Gợi ý:** Dùng mảng visited chung và vòng lặp ngoài qua mọi đỉnh chưa thăm.

### Bài 5. Chọn biểu diễn

Một hệ thống có đồ thị rất thưa, số cạnh chỉ xấp xỉ \(3V\), và thường xuyên cần liệt kê hàng xóm của một đỉnh. Nên dùng danh sách kề hay ma trận kề? So sánh bộ nhớ và chi phí duyệt hàng xóm.

**Gợi ý:** So sánh \(O(V+E)\) với \(O(V^2)\), đồng thời xét chi phí liệt kê hàng xóm.

## 16. Kết luận

BFS và DFS đều có thể duyệt toàn bộ đồ thị trong \(O(V+E)\) khi dùng danh sách kề, vì mỗi đỉnh được xử lý một số lần hằng số và mỗi cạnh được xét một số lần hằng số. Khi dùng ma trận kề, mỗi đỉnh cần quét một hàng gồm \(V\) ô, nên chi phí toàn đồ thị là \(O(V^2)\).

BFS dùng hàng đợi và khám phá theo lớp, nhờ đó tìm được đường đi ngắn nhất theo số cạnh trong đồ thị không trọng số. DFS dùng ngăn xếp hoặc đệ quy để đi sâu và quay lui, phù hợp với các bài toán về thành phần, chu trình và cấu trúc liên thông. Hãy chọn biểu diễn theo mật độ đồ thị và thao tác cần thực hiện, đồng thời nêu rõ phạm vi duyệt, chi phí thời gian và bộ nhớ trong mỗi phân tích.
