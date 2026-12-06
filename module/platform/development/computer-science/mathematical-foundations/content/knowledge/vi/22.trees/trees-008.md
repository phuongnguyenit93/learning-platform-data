# Cây khung và mối liên hệ với đồ thị gốc

## 1. Vì sao cần cây khung?

Trong một mạng liên lạc, hệ thống đường đi hoặc mạng kết nối các thiết bị, ta thường muốn giữ khả năng đi từ mọi điểm đến mọi điểm nhưng loại bỏ những kết nối dư thừa. Một mạng có chu trình vẫn liên thông nếu bỏ đi một số cạnh trên chu trình. Ta có thể tiếp tục loại cạnh cho đến khi mạng không còn chu trình mà vẫn giữ được tất cả các đỉnh kết nối với nhau.

Kết quả là một **cây khung** (*spanning tree*): một cây chứa toàn bộ đỉnh của đồ thị ban đầu và chỉ sử dụng các cạnh vốn có của đồ thị đó. Cây khung giữ lại cấu trúc kết nối cốt lõi, đồng thời loại bỏ các chu trình.

Khái niệm này có ích trong thiết kế mạng, phát hiện cấu trúc liên thông, xây dựng hệ thống định tuyến, truyền tin quảng bá và tìm cây khung nhỏ nhất khi các kết nối có chi phí khác nhau.

## 2. Định nghĩa cây khung

Xét một đồ thị vô hướng hữu hạn \(G=(V,E)\). Một đồ thị con \(T=(V,E_T)\) được gọi là **cây khung của \(G\)** nếu:

1. \(E_T\subseteq E\): mọi cạnh của \(T\) đều là cạnh của đồ thị gốc.
2. \(T\) chứa tất cả các đỉnh của \(G\), tức tập đỉnh vẫn là \(V\).
3. \(T\) liên thông.
4. \(T\) không chứa chu trình.

Vì \(T\) vừa liên thông vừa không có chu trình, nó là một cây. Cây khung có cùng tập đỉnh với đồ thị gốc, nhưng thường có ít cạnh hơn.

Một đồ thị có cây khung khi và chỉ khi nó liên thông. Nếu \(G\) liên thông, ta có thể chọn một cây khung. Nếu \(G\) không liên thông, không thể có một cây khung duy nhất chứa tất cả các đỉnh vì không có cạnh nào trong đồ thị gốc nối các thành phần liên thông với nhau.

Với đồ thị không liên thông, khái niệm tương ứng là **rừng khung** (*spanning forest*): một đồ thị con không có chu trình, chứa toàn bộ đỉnh và có cùng các thành phần liên thông với đồ thị gốc. Mỗi thành phần của rừng khung là một cây khung của thành phần liên thông tương ứng trong \(G\).

## 3. Các tính chất cơ bản

Giả sử \(G\) liên thông có \(n\) đỉnh và \(T\) là một cây khung của \(G\).

### 3.1. Cây khung có đúng \(n-1\) cạnh

Mọi cây có \(n\) đỉnh đều có đúng

\[
|E_T|=n-1
\]

cạnh. Vì vậy, mọi cây khung của cùng một đồ thị liên thông đều có cùng số cạnh, dù tập cạnh được chọn có thể khác nhau.

Có thể chứng minh bằng quy nạp theo số đỉnh. Với \(n=1\), cây chỉ có một đỉnh và không có cạnh, nên số cạnh bằng \(0=n-1\). Với cây có ít nhất hai đỉnh, luôn tồn tại một lá (đỉnh bậc 1). Bỏ lá cùng cạnh nối nó với phần còn lại, ta vẫn thu được một cây có \(n-1\) đỉnh. Theo giả thiết quy nạp, cây nhỏ hơn có \(n-2\) cạnh; thêm lại cạnh nối lá thì cây ban đầu có \(n-1\) cạnh.

### 3.2. Có đúng một đường đi đơn giữa hai đỉnh

Với hai đỉnh bất kỳ \(u,v\in V\), trong cây khung \(T\) tồn tại đúng một đường đi đơn nối \(u\) với \(v\).

- Tính liên thông bảo đảm tồn tại ít nhất một đường đi.
- Nếu có hai đường đi đơn khác nhau giữa cùng hai đỉnh, hợp của chúng sẽ chứa một chu trình, trái với điều kiện \(T\) không có chu trình.

Đây là điểm khác biệt quan trọng giữa cây khung và đồ thị gốc: trong \(G\), hai đỉnh có thể có nhiều đường đi khác nhau; trong \(T\), đường đi đơn giữa chúng là duy nhất.

### 3.3. Bỏ một cạnh của cây khung sẽ làm mất liên thông

Mọi cạnh của cây đều là cầu của chính cây đó. Nếu bỏ một cạnh \(e\in E_T\), hai đầu mút của cạnh không còn đường đi thay thế trong \(T\), nên cây tách thành đúng hai thành phần liên thông.

Do đó, không thể bỏ thêm một cạnh nào khỏi \(T\) mà vẫn giữ tất cả đỉnh liên thông. Cây khung là một đồ thị con liên thông **tối tiểu theo quan hệ bao hàm cạnh**.

Điều này không có nghĩa mọi cạnh của cây khung đều là cầu trong đồ thị gốc \(G\). Một cạnh có thể là cầu trong \(T\) nhưng không phải cầu trong \(G\), vì đồ thị gốc có thể chứa đường đi thay thế qua những cạnh đã bị loại khỏi cây khung.

### 3.4. Thêm một cạnh ngoài cây sẽ tạo đúng một chu trình

Nếu \(e=uv\in E\setminus E_T\), trong \(T\) đã có đúng một đường đi đơn nối \(u\) và \(v\). Thêm cạnh \(e\) vào \(T\) sẽ khép kín đường đi đó thành một chu trình. Chu trình này là duy nhất vì đường đi trong cây là duy nhất.

Vì vậy, mỗi cạnh không thuộc cây khung tương ứng với một chu trình cơ bản khi thêm cạnh ấy vào cây. Tính chất này giúp phân tích cạnh dư thừa và các tuyến thay thế trong mạng.

### 3.5. Mọi chu trình của đồ thị gốc phải có cạnh bị loại

Vì cây khung không chứa chu trình, không thể giữ lại toàn bộ cạnh của bất kỳ chu trình nào trong \(G\). Nói cách khác, với mỗi chu trình của đồ thị gốc, ít nhất một cạnh của chu trình không nằm trong cây khung.

Ngược lại, một cạnh của \(G\) không được chọn vào \(T\) không nhất thiết là cạnh không quan trọng đối với toàn bộ mạng; nó có thể cung cấp một tuyến dự phòng mà cây khung không giữ lại.

## 4. Ví dụ xây dựng cây khung

Xét đồ thị \(G\) có

\[
V=\{A,B,C,D,E\}
\]

và

\[
E=\{AB,AC,BC,BD,CD,DE\}.
\]

Đồ thị gốc có ba chu trình đơn: tam giác \(A-B-C-A\), tam giác \(B-C-D-B\) và chu trình \(A-B-D-C-A\). Ta có thể chọn tập cạnh

\[
E_T=\{AB,AC,BD,DE\}.
\]

Đồ thị con \(T=(V,E_T)\) chứa đủ 5 đỉnh, liên thông và không có chu trình. Nó có \(5-1=4\) cạnh, nên là một cây khung.

| Cạnh | Có trong cây khung? | Vai trò |
|---|---|---|
| \(AB\) | Có | Kết nối \(A\) với \(B\) |
| \(AC\) | Có | Kết nối \(A\) với \(C\) |
| \(BC\) | Không | Cạnh dư tạo tam giác khi thêm vào \(T\) |
| \(BD\) | Có | Kết nối \(B\) với \(D\) |
| \(CD\) | Không | Thêm vào \(T\) tạo chu trình \(C-A-B-D-C\) |
| \(DE\) | Có | Kết nối đỉnh \(E\) |

Trong cây \(T\), đường đi đơn từ \(C\) đến \(D\) là \(C-A-B-D\). Trong đồ thị gốc, ngoài đường đi đó còn có cạnh trực tiếp \(CD\). Cạnh \(CD\) là một tuyến thay thế; nếu thêm nó vào cây, ta tạo chu trình.

Một đồ thị có thể có nhiều cây khung khác nhau. Chẳng hạn, ta có thể thay \(AB\) bằng \(BC\) trong ví dụ trên và vẫn thu được một cây khung. Điều kiện quan trọng là giữ tất cả đỉnh, giữ tính liên thông và không tạo chu trình.

## 5. Cách tìm cây khung bằng BFS và DFS

Với một đồ thị liên thông, cả duyệt theo chiều rộng (BFS) và duyệt theo chiều sâu (DFS) đều có thể tạo ra cây khung.

### 5.1. Ý tưởng chung

Chọn một đỉnh bắt đầu \(s\), đánh dấu đỉnh đó đã thăm. Mỗi khi thuật toán đi từ một đỉnh đã thăm \(u\) đến một đỉnh chưa thăm \(v\), ta:

1. Đánh dấu \(v\) đã thăm.
2. Thêm cạnh \(uv\) vào tập cạnh cây khung.
3. Tiếp tục duyệt từ \(v\) theo quy tắc BFS hoặc DFS.

Mỗi đỉnh khác đỉnh bắt đầu được phát hiện đúng một lần, nên đúng một cạnh được chọn để đưa đỉnh đó vào cây. Khi đồ thị liên thông, mọi đỉnh đều được thăm và cây thu được có \(n-1\) cạnh.

### 5.2. Mã giả BFS tạo cây khung

~~~text
bfsSpanningTree(G, s):
    mark every vertex as unvisited
    mark s as visited
    enqueue(s)
    treeEdges = empty set

    while queue is not empty:
        u = dequeue()
        for each neighbor v of u:
            if v is unvisited:
                mark v as visited
                add edge (u, v) to treeEdges
                enqueue(v)

    return treeEdges
~~~

BFS khám phá các đỉnh theo từng lớp khoảng cách tính từ \(s\). Vì vậy, cây BFS còn có tính chất: đường đi từ \(s\) đến một đỉnh \(v\) trong cây có số cạnh bằng khoảng cách ngắn nhất từ \(s\) đến \(v\) trong đồ thị không trọng số.

### 5.3. Mã giả DFS tạo cây khung

~~~text
dfsSpanningTree(G, s):
    mark s as visited
    treeEdges = empty set

    for each neighbor v of s:
        if v is unvisited:
            add edge (s, v) to treeEdges
            dfs(v)

    return treeEdges

dfs(v):
    mark v as visited
    for each neighbor u of v:
        if u is unvisited:
            add edge (v, u) to treeEdges
            dfs(u)
~~~

Trong triển khai thực tế, hàm DFS có thể nhận treeEdges và mảng visited như tham số hoặc lưu chúng trong ngữ cảnh chung. Với đồ thị lớn, DFS dùng ngăn xếp tường minh có thể tránh giới hạn độ sâu đệ quy.

### 5.4. Độ phức tạp

Với biểu diễn danh sách kề, BFS và DFS đều chạy trong

\[
O(|V|+|E|)
\]

thời gian và cần \(O(|V|)\) bộ nhớ phụ cho mảng đánh dấu, hàng đợi hoặc ngăn xếp và tập cạnh cây. Nếu dùng ma trận kề, việc duyệt láng giềng của mỗi đỉnh có thể khiến thời gian tăng lên \(O(|V|^2)\).

Nếu đồ thị không liên thông, chạy BFS hoặc DFS từ một đỉnh bất kỳ chỉ tạo cây khung cho thành phần chứa đỉnh đó. Để tạo rừng khung của toàn bộ đồ thị, ta lần lượt khởi động duyệt từ mỗi đỉnh chưa thăm.

## 6. Cây khung và cây khung nhỏ nhất

Khi các cạnh có trọng số, ta có thể gán chi phí \(w(e)\) cho mỗi kết nối. Một cây khung vẫn phải chứa toàn bộ đỉnh và giữ tính liên thông, nhưng có thể có tổng trọng số khác nhau.

**Cây khung nhỏ nhất** (*minimum spanning tree*, MST) là cây khung có tổng trọng số nhỏ nhất:

\[
\boxed{
T^*=\arg\min_{T\text{ là cây khung của }G}
\sum_{e\in E_T}w(e)
}.
\]

Mọi MST đều là cây khung, nhưng không phải cây khung nào cũng là MST. BFS và DFS tạo cây khung theo thứ tự duyệt; chúng không đảm bảo tối thiểu hóa tổng trọng số.

### 6.1. Ví dụ

Giả sử một mạng có ba đỉnh \(A,B,C\) và ba cạnh với trọng số:

| Cạnh | Trọng số |
|---|---:|
| \(AB\) | 1 |
| \(BC\) | 2 |
| \(AC\) | 5 |

Đồ thị gốc là tam giác. Một cây khung cần chọn đúng hai cạnh:

- Chọn \(AB,BC\): tổng trọng số \(1+2=3\).
- Chọn \(AB,AC\): tổng trọng số \(1+5=6\).
- Chọn \(BC,AC\): tổng trọng số \(2+5=7\).

Do đó MST gồm \(AB\) và \(BC\), có tổng trọng số bằng 3. Cả ba lựa chọn đều là cây khung, nhưng chỉ lựa chọn đầu có chi phí nhỏ nhất.

### 6.2. Thuật toán Kruskal

Kruskal sắp xếp các cạnh theo trọng số tăng dần rồi lần lượt thêm một cạnh nếu cạnh đó nối hai thành phần liên thông khác nhau trong rừng đang xây dựng. Nếu cạnh tạo chu trình, ta bỏ qua nó. Có thể dùng cấu trúc **Disjoint Set Union (DSU)** để kiểm tra và hợp nhất các thành phần.

~~~text
kruskal(G):
    sort edges by nondecreasing weight
    make a separate DSU set for each vertex
    T = empty set

    for each edge (u, v) in sorted edges:
        if find(u) != find(v):
            add (u, v) to T
            union(u, v)
            if T has |V| - 1 edges:
                break

    return T
~~~

Nếu đồ thị liên thông, thuật toán dừng khi chọn đủ \(n-1\) cạnh. Với đồ thị không liên thông, nó tạo rừng khung nhỏ nhất. Chi phí chính thường là sắp xếp cạnh, nên độ phức tạp là \(O(|E|\log |E|)\), cộng phần thao tác DSU gần tuyến tính theo tổng số thao tác.

### 6.3. Thuật toán Prim

Prim bắt đầu từ một đỉnh và mở rộng một cây đang xây dựng. Ở mỗi bước, thuật toán chọn cạnh nhẹ nhất nối một đỉnh đã thuộc cây với một đỉnh chưa thuộc cây, rồi thêm đỉnh mới cùng cạnh đó. Với hàng đợi ưu tiên và danh sách kề, cách cài đặt phổ biến chạy trong \(O(|E|\log |V|)\).

Kruskal chọn cạnh theo thứ tự trọng số toàn cục và quản lý nhiều thành phần; Prim duy trì một cây đang lớn dần. Cả hai đều tìm MST của đồ thị vô hướng có trọng số liên thông. Nếu trọng số có thể bằng nhau, đồ thị có thể có nhiều MST cùng tổng chi phí nhỏ nhất.

## 7. Các tính chất giúp kiểm tra cây khung

Khi đã có một đồ thị con \(T=(V,E_T)\), có thể kiểm tra nó có phải cây khung của \(G\) bằng các điều kiện sau:

1. **Đúng tập đỉnh:** mọi đỉnh của \(G\) đều xuất hiện trong \(T\).
2. **Chỉ dùng cạnh gốc:** mọi cạnh trong \(E_T\) đều thuộc \(E\).
3. **Liên thông:** từ một đỉnh bất kỳ của \(T\), BFS hoặc DFS phải thăm được tất cả \(n\) đỉnh.
4. **Đủ số cạnh:** nếu \(T\) liên thông và có đúng \(n-1\) cạnh, thì \(T\) là cây. Tương đương, có thể kiểm tra \(T\) không có chu trình và có \(n-1\) cạnh.

Với một đồ thị đơn có \(n\) đỉnh, \(n-1\) cạnh là điều kiện cần của cây, nhưng chỉ riêng số cạnh chưa đủ để kết luận là cây. Ví dụ, một đồ thị gồm một tam giác và một đỉnh cô lập có 4 đỉnh, 3 cạnh nhưng không liên thông.

Một tiêu chuẩn hữu ích khác: một đồ thị có \(n\) đỉnh là cây khi và chỉ khi nó liên thông và có \(n-1\) cạnh; cũng tương đương với việc nó không có chu trình và có \(n-1\) cạnh.

## 8. Vai trò của cạnh cầu và cạnh ngoài cây

Một cạnh \(e\) là **cầu** của đồ thị \(G\) nếu xóa \(e\) làm tăng số thành phần liên thông. Mọi cầu của đồ thị gốc liên thông phải xuất hiện trong mọi cây khung: nếu bỏ cầu khỏi cây khung, hai phía của phân hoạch do cầu tạo ra sẽ không còn cạnh nào của đồ thị gốc nối qua lại.

Ngược lại, một cạnh không phải cầu của \(G\) có thể được chọn hoặc không được chọn vào một cây khung cụ thể. Nếu cạnh ấy không thuộc \(T\), thêm nó vào \(T\) sẽ tạo chu trình cơ bản như đã mô tả.

Điều này cho thấy cây khung lưu một tập kết nối đủ để giữ liên thông, trong khi các cạnh ngoài cây biểu diễn những kết nối thay thế. Trong thiết kế mạng, nếu chỉ dùng cây khung thì mạng không có đường dự phòng qua các cạnh bị loại; muốn tăng khả năng chịu lỗi, cần giữ lại hoặc thiết kế thêm các kết nối ngoài cây.

## 9. Quy trình giải bài toán cây khung

Khi gặp bài toán về cây khung, hãy làm theo các bước:

1. Xác định đồ thị có vô hướng và liên thông hay không; nếu không liên thông, xét rừng khung.
2. Xác định yêu cầu là tìm một cây khung bất kỳ hay tìm cây khung nhỏ nhất theo trọng số.
3. Nếu cần một cây khung bất kỳ, dùng BFS hoặc DFS và lưu cạnh đã phát hiện đỉnh mới.
4. Nếu cần MST, chọn Kruskal hoặc Prim phù hợp với cách biểu diễn đồ thị.
5. Kiểm tra cây kết quả có đủ tất cả đỉnh, có \(n-1\) cạnh và liên thông hay không.
6. Nếu có trọng số, tính tổng trọng số và so sánh với yêu cầu tối ưu.
7. Phân biệt cạnh cầu của đồ thị gốc với cạnh chỉ là cầu trong cây khung; đánh giá các cạnh ngoài cây nếu cần đường dự phòng.

## 10. Bài tập tự kiểm tra

**Bài 1.** Một đồ thị liên thông có 12 đỉnh. Mỗi cây khung của nó có bao nhiêu cạnh?

Mọi cây có \(n\) đỉnh có đúng \(n-1\) cạnh. Do đó cây khung có

\[
12-1=11
\]

cạnh.

**Bài 2.** Một đồ thị có 8 đỉnh và 7 cạnh. Có thể kết luận nó là cây không?

Chưa thể kết luận chỉ từ số cạnh. Cần kiểm tra thêm tính liên thông hoặc tính không chu trình. Nếu đồ thị liên thông và có 7 cạnh thì nó là cây; nếu không liên thông thì có thể chứa chu trình ở một thành phần.

**Bài 3.** Nếu thêm một cạnh không thuộc cây khung \(T\) vào \(T\), điều gì xảy ra?

Hai đầu mút của cạnh mới đã có đúng một đường đi đơn trong \(T\). Cạnh mới khép đường đi ấy thành đúng một chu trình.

**Bài 4.** Vì sao BFS không đảm bảo tìm được cây khung nhỏ nhất trong đồ thị có trọng số?

BFS ưu tiên số cạnh trên đường đi và thứ tự khám phá đỉnh, không tối thiểu hóa tổng trọng số của các cạnh được chọn. Để tìm cây khung nhỏ nhất, cần dùng thuật toán như Kruskal hoặc Prim.

Các câu hỏi trên kiểm tra định nghĩa, điều kiện nhận diện cây, tính chất thêm cạnh và sự khác nhau giữa cây khung bất kỳ với cây khung nhỏ nhất.
