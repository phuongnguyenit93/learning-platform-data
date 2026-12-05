# Đỉnh không liên thông và vòng duyệt để bao phủ toàn bộ đồ thị

Một lần duyệt DFS hoặc BFS bắt đầu từ một đỉnh chỉ đi tới được những đỉnh có đường đi từ đỉnh xuất phát theo hướng cạnh đang xét. Với đồ thị vô hướng không liên thông, những đỉnh nằm ở thành phần khác sẽ không được thăm. Vì vậy, muốn xử lý toàn bộ đồ thị, ta cần kết hợp thủ tục duyệt với một vòng lặp bên ngoài: lần lượt xét mọi đỉnh và khởi động một lượt duyệt mới khi gặp đỉnh chưa được thăm.

Cách tổ chức này tạo thành **rừng duyệt** (*traversal forest*): mỗi lần duyệt bắt đầu từ một đỉnh gốc mới và tạo ra một cây bao phủ phần đồ thị có thể đi tới từ gốc đó. Với đồ thị vô hướng, mỗi cây trong rừng tương ứng chính xác với một thành phần liên thông. Những đỉnh cô lập cũng được xử lý: mỗi đỉnh như vậy tạo thành một cây chỉ có một đỉnh và không có cạnh.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta đánh giá thuật toán qua tính đúng đắn, thời gian, bộ nhớ, ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, cận dưới, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài học thuộc chương **Đồ thị và biểu diễn**; trọng tâm là phân biệt một lượt duyệt từ một nguồn với việc bao phủ mọi đỉnh, xây dựng rừng DFS/BFS và phân tích chi phí theo số đỉnh cùng số cạnh.

Sau bài học, bạn có thể:

- Giải thích vì sao một lượt DFS hoặc BFS có thể bỏ sót các đỉnh ở thành phần khác.
- Nhận diện thành phần liên thông và đỉnh cô lập trong đồ thị vô hướng.
- Viết vòng lặp ngoài để khởi động duyệt từ mọi đỉnh chưa được thăm.
- Xây dựng rừng DFS hoặc BFS và gán mã thành phần cho từng đỉnh.
- Chứng minh mọi đỉnh được thăm đúng một lần và không có thành phần nào bị bỏ sót.
- Phân tích thời gian \(O(V+E)\) với danh sách kề và \(O(V^2)\) với ma trận kề.
- Phân biệt thành phần liên thông của đồ thị vô hướng với tính liên thông yếu, liên thông mạnh và khả năng đạt tới trong đồ thị có hướng.
- Sử dụng rừng duyệt để đếm thành phần, thống kê kích thước và xử lý từng thành phần độc lập.

## 1. Một lượt duyệt không nhất thiết bao phủ toàn đồ thị

Một đồ thị có thể gồm nhiều nhóm đỉnh không có đường nối giữa chúng. Trong đồ thị vô hướng, hai đỉnh thuộc cùng một thành phần liên thông nếu tồn tại một đường đi nối chúng. Nếu không có đường đi, chúng thuộc hai thành phần khác nhau.

Xét đồ thị vô hướng có tập đỉnh:

\[
V=\{A,B,C,D,E,F,G,H,I,J\}
\]

và các cạnh:

\[
E=\{AB,BC,CA,CD,EF,FG,HI\}
\]

Có thể hình dung cấu trúc như sau:

    Thành phần 1       Thành phần 2       Thành phần 3      Thành phần 4

        A                   E                  H                 J
       / \                  |                  |
      B---C                 F                  I
           \                |
            D               G

Đồ thị có bốn thành phần:

- \(\{A,B,C,D\}\)
- \(\{E,F,G\}\)
- \(\{H,I\}\)
- \(\{J\}\)

Đỉnh J không có cạnh nối với đỉnh nào khác. Nó là một đỉnh cô lập và đồng thời tạo thành một thành phần liên thông có kích thước 1.

### 1.1. Điều gì xảy ra khi chỉ gọi DFS một lần?

Nếu bắt đầu DFS từ A, thuật toán chỉ thăm được A, B, C và D. Không có đường đi từ A đến E, F, G, H, I hoặc J nên các đỉnh đó vẫn chưa được thăm.

Tương tự, BFS từ A cũng chỉ thăm bốn đỉnh trong thành phần thứ nhất. Thay DFS bằng BFS không giải quyết được việc bỏ sót các thành phần khác; cả hai đều chỉ duyệt phần có thể đạt tới từ nguồn.

Điều này không phải lỗi của DFS hay BFS. Hai thuật toán đang trả lời một câu hỏi cụ thể: những đỉnh nào có thể được tiếp cận từ một nguồn đã cho? Nếu yêu cầu là bao phủ toàn bộ đồ thị, thuật toán gọi chúng phải bổ sung vòng lặp qua tập đỉnh.

### 1.2. Đỉnh cô lập vẫn phải được thăm

Một đỉnh không có cạnh kề có danh sách kề rỗng. Khi DFS hoặc BFS bắt đầu từ đỉnh đó, không có đỉnh láng giềng nào được thêm vào ngăn xếp hoặc hàng đợi. Tuy vậy, chính đỉnh gốc vẫn là một đỉnh của đồ thị và phải được đánh dấu đã thăm.

Nếu chương trình chỉ lưu các đỉnh xuất hiện trong danh sách cạnh, đỉnh cô lập có thể bị bỏ khỏi dữ liệu ngay từ đầu. Mô hình dữ liệu cần giữ tập đỉnh V riêng, kể cả những đỉnh không có cạnh.

### 1.3. Bao phủ đỉnh và bao phủ cạnh là hai yêu cầu khác nhau

Duyệt đồ thị để bao phủ mọi đỉnh có nghĩa là mỗi đỉnh trong V được thăm. Điều đó không tự động có nghĩa mọi cạnh được dùng làm cạnh cây trong rừng duyệt.

Một cạnh nối hai đỉnh đã thăm có thể được xét nhưng không làm phát sinh một đỉnh mới. Trong đồ thị vô hướng, nhiều cạnh có thể nối các đỉnh thuộc cùng một cây nhưng chỉ một tập con cạnh được chọn làm cạnh cha-con của cây DFS/BFS.

Mục tiêu của bài học là bảo đảm mọi đỉnh được thăm. Việc phân loại mọi cạnh thành cạnh cây, cạnh ngược hoặc các loại cạnh khác là một bài toán phân tích DFS riêng.

## 2. Thành phần liên thông của đồ thị vô hướng

Trong đồ thị vô hướng, một **thành phần liên thông** (*connected component*) là một tập đỉnh cực đại sao cho mọi cặp đỉnh trong tập đều có đường đi nối với nhau.

Từ “cực đại” có nghĩa là không thể thêm một đỉnh bên ngoài vào tập mà vẫn giữ tính chất liên thông. Mỗi đỉnh của đồ thị thuộc đúng một thành phần liên thông.

Quan hệ “có đường đi nối hai đỉnh” là một quan hệ tương đương:

- Phản xạ: mỗi đỉnh có đường đi độ dài 0 đến chính nó.
- Đối xứng: nếu có đường đi từ u đến v trong đồ thị vô hướng thì có đường đi ngược từ v đến u.
- Bắc cầu: nếu có đường đi từ u đến v và từ v đến w thì ghép hai đường đi để có đường đi từ u đến w.

Vì vậy, các thành phần liên thông phân hoạch tập đỉnh V thành những nhóm rời nhau.

### 2.1. Thành phần liên thông và đỉnh cô lập

Một đỉnh cô lập không có cạnh kề. Không có đỉnh nào khác có thể đi tới từ nó, nên thành phần của nó chỉ gồm chính nó.

Nếu đồ thị có n đỉnh cô lập và không có cạnh, số thành phần liên thông là n. Trường hợp đồ thị rỗng, \(V=\varnothing\), có 0 thành phần liên thông.

Không nên bỏ qua đỉnh cô lập khi đếm thành phần, thống kê số đỉnh hoặc kiểm tra tính liên thông của đồ thị.

### 2.2. Đồ thị liên thông và không liên thông

Với đồ thị vô hướng không rỗng:

- Đồ thị liên thông có đúng một thành phần liên thông.
- Đồ thị không liên thông có ít nhất hai thành phần.
- Mọi đỉnh đều thuộc một thành phần, kể cả đỉnh cô lập.

Một cách kiểm tra tính liên thông là chạy DFS hoặc BFS từ một đỉnh bất kỳ rồi đếm số đỉnh đã thăm. Nếu số đỉnh được thăm bằng \(|V|\), đồ thị liên thông. Nếu nhỏ hơn, đồ thị không liên thông.

Cách kiểm tra này cần một nguồn khi đồ thị không rỗng. Với đồ thị rỗng, có thể quy ước tính liên thông tùy định nghĩa của bài toán; khi cài đặt, nên xử lý riêng trường hợp không có đỉnh thay vì gọi duyệt với một nguồn không tồn tại.

## 3. Vòng lặp ngoài để bao phủ mọi đỉnh

Ý tưởng tổng quát là duy trì một tập hoặc mảng **visited** dùng chung cho toàn bộ quá trình:

1. Khởi tạo mọi đỉnh ở trạng thái chưa thăm.
2. Duyệt lần lượt các đỉnh trong V.
3. Nếu đỉnh hiện tại đã thăm, bỏ qua.
4. Nếu chưa thăm, tạo một thành phần hoặc cây mới và chạy DFS/BFS từ đỉnh đó.
5. Tiếp tục cho đến khi vòng lặp ngoài xét hết V.

Điểm then chốt là mảng visited được chia sẻ giữa các lượt duyệt. Nếu khởi tạo lại visited cho từng nguồn, chương trình có thể thăm lặp những đỉnh đã xử lý và không nhận biết được thành phần nào đã được bao phủ.

### 3.1. Mã giả tổng quát

    function traverse_all_vertices(G):
        for each vertex v in G.V:
            visited[v] = false

        component_count = 0
        roots = empty list

        for each vertex s in G.V:
            if not visited[s]:
                component_count = component_count + 1
                roots.append(s)
                traverse_from(s, component_count)

        return component_count, roots

    function traverse_from(s, component_id):
        ...

Thủ tục **traverse_from** có thể là DFS hoặc BFS. Nó phải đánh dấu đỉnh trước khi tiếp tục mở rộng các đỉnh kề, để tránh đi vòng lặp vô hạn khi đồ thị có chu trình.

Với đồ thị vô hướng, vòng lặp ngoài khởi động đúng một lượt duyệt cho mỗi thành phần liên thông. Danh sách **roots** lưu một đỉnh đại diện cho mỗi thành phần.

### 3.2. Vì sao phải đánh dấu visited trước khi đi tiếp?

Xét một tam giác A-B-C-A. Khi DFS từ A, nếu chương trình chỉ đánh dấu đỉnh sau khi đệ quy xong các láng giềng, việc đi từ A đến B, B đến C rồi C quay lại A có thể tạo lời gọi lặp.

Cách an toàn là đánh dấu u đã thăm ngay khi bắt đầu xử lý u. Khi một cạnh dẫn về u hoặc một đỉnh đang nằm trên ngăn xếp, điều kiện visited ngăn thuật toán mở rộng đỉnh đó lần nữa.

Với BFS, phải đánh dấu đỉnh ngay khi đưa nó vào hàng đợi. Nếu chỉ đánh dấu khi lấy ra, nhiều đỉnh cha có thể cùng đưa một đỉnh vào hàng đợi, làm tăng số bản sao và gây khó khăn cho việc gán cha hoặc khoảng cách.

## 4. Bao phủ toàn đồ thị bằng DFS

DFS (*Depth-First Search*) đi sâu theo một nhánh trước khi quay lui. Khi kết hợp DFS với vòng lặp ngoài, ta thu được rừng DFS.

Mã giả đệ quy:

    function dfs(u, component_id):
        visited[u] = true
        component[u] = component_id
        preorder.append(u)

        for each v in Adj[u]:
            if not visited[v]:
                parent[v] = u
                dfs(v, component_id)

    function dfs_forest(G):
        for each vertex v in G.V:
            visited[v] = false
            parent[v] = NONE
            component[v] = NONE

        component_count = 0
        roots = empty list
        preorder = empty list

        for each vertex s in G.V:
            if not visited[s]:
                component_count = component_count + 1
                roots.append(s)
                parent[s] = NONE
                dfs(s, component_count)

        return component_count, roots, parent, component, preorder

Trong mỗi lần gọi DFS, đỉnh được đánh dấu, gán mã thành phần và thêm vào thứ tự tiền tự (*preorder*). Mỗi láng giềng chưa thăm trở thành con của u trong cây DFS.

### 4.1. Rừng DFS

Một cây DFS bắt đầu từ một gốc s và chứa các đỉnh được khám phá trong lần gọi DFS đó. Khi DFS kết thúc, mọi đỉnh có thể đạt tới từ s trong đồ thị vô hướng đều đã được thăm.

Vòng lặp ngoài tìm một đỉnh chưa thăm khác và tạo cây mới. Với đồ thị vô hướng, cây mới đó thuộc một thành phần liên thông khác với các cây đã tạo trước.

Tập hợp tất cả cây DFS là một **rừng DFS**. Rừng có thể có:

- Một cây nếu đồ thị không rỗng và liên thông.
- Nhiều cây nếu đồ thị không liên thông.
- Một cây đơn đỉnh cho mỗi đỉnh cô lập.
- Không có cây nếu đồ thị rỗng.

### 4.2. Thứ tự DFS có thể thay đổi

Thứ tự duyệt phụ thuộc vào thứ tự các láng giềng trong danh sách kề. Nếu danh sách kề được lưu theo thứ tự khác, preorder và hình dạng cây DFS có thể khác.

Tuy nhiên, với đồ thị vô hướng, các tập đỉnh thuộc từng thành phần liên thông không thay đổi. Nếu muốn kết quả thứ tự có thể tái lập, có thể sắp xếp danh sách kề trước khi duyệt hoặc dùng một thứ tự đỉnh cố định.

Việc sắp xếp danh sách kề có chi phí bổ sung và không cần thiết nếu bài toán chỉ yêu cầu phân hoạch thành phần.

### 4.3. DFS đệ quy và giới hạn ngăn xếp

DFS đệ quy dễ trình bày và thường dùng ngăn xếp lời gọi có độ sâu tối đa O(V). Với một đồ thị có đường đi rất dài, độ sâu đệ quy có thể vượt giới hạn ngăn xếp của môi trường chạy.

Khi đó, có thể dùng DFS lặp với ngăn xếp tường minh. Để giữ đúng hành vi DFS đệ quy và không đánh dấu tất cả anh em cùng lúc, ngăn xếp cần lưu trạng thái tiếp tục duyệt các láng giềng, chẳng hạn cặp đỉnh và vị trí láng giềng kế tiếp.

Mã giả dùng khung duyệt:

    function dfs_iterative(root, component_id):
        visited[root] = true
        component[root] = component_id
        parent[root] = NONE
        preorder.append(root)

        stack = empty stack
        stack.push((root, 0))

        while stack is not empty:
            u, next_index = stack.top()

            if next_index == length(Adj[u]):
                stack.pop()
                continue

            v = Adj[u][next_index]
            stack.top().next_index = next_index + 1

            if not visited[v]:
                visited[v] = true
                component[v] = component_id
                parent[v] = u
                preorder.append(v)
                stack.push((v, 0))

Mỗi khung ghi nhớ vị trí láng giềng kế tiếp của đỉnh đang xử lý. Khi một đỉnh hết láng giềng, khung được lấy ra và thuật toán quay lại khung trước đó. Cách này mô phỏng cấu trúc lời gọi đệ quy và dùng O(V) khung ngăn xếp.

Nếu chỉ đẩy tất cả láng giềng vào một ngăn xếp rồi đánh dấu chúng ngay khi đẩy, thuật toán vẫn có thể tạo một cây bao phủ, nhưng thứ tự và cấu trúc cây không còn tương đương DFS đệ quy chuẩn. Khi cần phân loại cạnh hoặc dựa vào thời điểm vào/ra đỉnh, phải dùng cách quản lý khung rõ ràng.

## 5. Bao phủ toàn đồ thị bằng BFS

BFS (*Breadth-First Search*) duyệt theo từng lớp khoảng cách từ nguồn. Khi kết hợp BFS với vòng lặp ngoài, ta thu được rừng BFS.

Mã giả:

    function bfs_from(root, component_id):
        queue = empty queue

        visited[root] = true
        component[root] = component_id
        parent[root] = NONE
        distance[root] = 0
        enqueue(queue, root)

        while queue is not empty:
            u = dequeue(queue)
            order.append(u)

            for each v in Adj[u]:
                if not visited[v]:
                    visited[v] = true
                    component[v] = component_id
                    parent[v] = u
                    distance[v] = distance[u] + 1
                    enqueue(queue, v)

    function bfs_forest(G):
        for each vertex v in G.V:
            visited[v] = false
            parent[v] = NONE
            component[v] = NONE
            distance[v] = UNDEFINED

        component_count = 0
        roots = empty list
        order = empty list

        for each vertex s in G.V:
            if not visited[s]:
                component_count = component_count + 1
                roots.append(s)
                bfs_from(s, component_count)

        return component_count, roots, parent, component, distance, order

Đỉnh được đánh dấu ngay lúc đưa vào hàng đợi. Vì vậy, mỗi đỉnh chỉ được thêm vào hàng đợi một lần và có đúng một đỉnh cha trong cây BFS, ngoại trừ gốc.

### 5.1. Ý nghĩa của khoảng cách trong từng cây BFS

Với đồ thị vô hướng không trọng số, BFS từ một gốc s tìm khoảng cách ngắn nhất theo số cạnh từ s đến mọi đỉnh trong thành phần của s.

Khi khởi động BFS mới ở thành phần khác, khoảng cách của gốc mới được đặt lại bằng 0. Khoảng cách của các đỉnh ở thành phần khác không phải khoảng cách từ gốc trước đó; giữa hai thành phần không có đường đi.

Nếu bài toán yêu cầu khoảng cách từ một nguồn cụ thể, chỉ chạy BFS từ nguồn đó và giữ các đỉnh không thể đạt tới ở trạng thái không xác định hoặc vô cực. Nếu bài toán yêu cầu khoảng cách bên trong từng thành phần, có thể chạy BFS từ mỗi gốc của rừng và lưu khoảng cách tương ứng với gốc thành phần.

### 5.2. BFS và DFS tạo rừng khác nhau

Cả hai thuật toán đều bao phủ cùng tập đỉnh và tạo cùng phân hoạch thành phần đối với đồ thị vô hướng. Tuy nhiên:

- DFS ưu tiên đi sâu và quay lui.
- BFS ưu tiên các đỉnh gần gốc trước.
- Cây DFS và cây BFS có thể có cạnh cha-con khác nhau.
- Khoảng cách theo số cạnh trong cây BFS bằng khoảng cách ngắn nhất từ gốc trong đồ thị vô hướng không trọng số.
- Độ sâu cây DFS không nhất thiết là khoảng cách ngắn nhất.

Chọn DFS hay BFS phụ thuộc thông tin cần thu thập sau khi duyệt, không phải khả năng bao phủ toàn đồ thị.

## 6. Ví dụ chạy vòng lặp ngoài

Dùng đồ thị ở mục 1 và giả sử vòng lặp xét các đỉnh theo thứ tự:

\[
A,B,C,D,E,F,G,H,I,J
\]

Ban đầu mọi đỉnh đều chưa thăm.

| Đỉnh được xét | Trạng thái trước khi xét | Hành động |
|---|---|---|
| A | Chưa thăm | Tạo thành phần 1, duyệt A, B, C, D |
| B | Đã thăm | Bỏ qua |
| C | Đã thăm | Bỏ qua |
| D | Đã thăm | Bỏ qua |
| E | Chưa thăm | Tạo thành phần 2, duyệt E, F, G |
| F | Đã thăm | Bỏ qua |
| G | Đã thăm | Bỏ qua |
| H | Chưa thăm | Tạo thành phần 3, duyệt H, I |
| I | Đã thăm | Bỏ qua |
| J | Chưa thăm | Tạo thành phần 4, chỉ thăm J |

Kết quả:

- Số thành phần: 4.
- Các gốc: A, E, H, J.
- Mọi đỉnh được thăm.
- Mỗi đỉnh có đúng một mã thành phần.
- J được xử lý dù không có cạnh kề.

Thứ tự bên trong mỗi lần DFS/BFS phụ thuộc thứ tự láng giềng. Bảng trên chỉ mô tả tập đỉnh được bao phủ bởi từng lần khởi động mới.

### 6.1. Tại sao B, C và D không tạo cây mới?

Sau khi DFS từ A kết thúc, visited của B, C và D đã là true. Khi vòng lặp ngoài đến các đỉnh này, điều kiện chưa thăm không còn đúng, nên không gọi DFS lần nữa.

Nếu bỏ mảng visited dùng chung hoặc đặt lại nó trước mỗi lượt ngoài, chương trình sẽ lặp lại các thành phần đã xử lý. Nếu không có vòng lặp ngoài, E, F, G, H, I và J sẽ bị bỏ sót.

### 6.2. Kích thước thành phần

Có thể đếm số đỉnh trong mỗi thành phần bằng cách tăng bộ đếm mỗi khi DFS/BFS thăm một đỉnh:

    size[component_id] = size[component_id] + 1

Với ví dụ trên:

| Thành phần | Gốc | Các đỉnh | Kích thước |
|---:|---|---|---:|
| 1 | A | A, B, C, D | 4 |
| 2 | E | E, F, G | 3 |
| 3 | H | H, I | 2 |
| 4 | J | J | 1 |

Tổng kích thước phải bằng \(|V|\). Đây là một kiểm tra nhất quán hữu ích cho kết quả phân hoạch.

## 7. Chứng minh rừng duyệt bao phủ mọi đỉnh

Ta chứng minh với đồ thị vô hướng và thủ tục DFS hoặc BFS chuẩn có mảng visited dùng chung.

### 7.1. Mỗi đỉnh được thăm tối đa một lần

Một đỉnh chỉ được mở rộng khi visited của nó còn false. Ngay khi bắt đầu xử lý đỉnh, thuật toán đặt visited thành true.

Mọi lần gặp lại đỉnh đó qua cạnh khác đều thấy visited là true và không mở rộng lại. Do đó, mỗi đỉnh được đưa vào quá trình mở rộng tối đa một lần.

Với BFS, đánh dấu ngay khi enqueue bảo đảm mỗi đỉnh được đưa vào hàng đợi tối đa một lần. Với DFS đệ quy, đánh dấu trước các lời gọi đệ quy bảo đảm không gọi lại một đỉnh đã nằm trên đường duyệt.

### 7.2. Một lượt duyệt chỉ thăm đỉnh trong cùng thành phần

Mỗi đỉnh được thăm từ gốc s thông qua một chuỗi cạnh. Vì đồ thị vô hướng, chuỗi cạnh đó tạo thành một đường đi từ s đến đỉnh được thăm.

Do đó, mọi đỉnh được đánh dấu trong lượt duyệt từ s đều thuộc thành phần liên thông của s.

Đây là tính **đúng hướng** của lượt duyệt: thuật toán không thể nhảy qua một khoảng không có cạnh để đánh dấu đỉnh ở thành phần khác.

### 7.3. Một lượt duyệt thăm hết thành phần của gốc

Giả sử sau khi DFS/BFS từ s kết thúc vẫn còn một đỉnh x chưa thăm nhưng x thuộc cùng thành phần với s.

Vì s và x cùng thành phần, tồn tại một đường đi:

\[
s=v_0,v_1,\ldots,v_k=x
\]

Trên đường đi này, v0=s đã thăm còn x chưa thăm. Do đó tồn tại chỉ số nhỏ nhất i sao cho \(v_i\) chưa thăm; đỉnh trước nó \(v_{i-1}\) đã thăm.

Khi xử lý \(v_{i-1}\), thuật toán xét cạnh nối đến \(v_i\). Vì \(v_i\) chưa thăm, thuật toán phải đưa nó vào quá trình duyệt. Điều này mâu thuẫn với giả thiết x hoặc một đỉnh trên đường đi vẫn chưa được thăm sau khi lượt duyệt kết thúc.

Vì vậy, lượt duyệt từ s thăm toàn bộ thành phần liên thông của s.

### 7.4. Vòng lặp ngoài không bỏ sót thành phần

Vòng lặp xét từng đỉnh trong V. Nếu đỉnh s đã thăm, nó thuộc một thành phần đã được bao phủ. Nếu s chưa thăm, nó thuộc một thành phần chưa được xử lý; thuật toán khởi động lượt duyệt mới và theo lập luận trên sẽ thăm toàn bộ thành phần đó.

Khi vòng lặp kết thúc, mọi đỉnh trong V đã được xét. Mỗi đỉnh hoặc đã thăm từ một gốc trước đó, hoặc trở thành gốc của một lượt duyệt. Vì vậy, toàn bộ đồ thị được bao phủ.

### 7.5. Mỗi thành phần có đúng một gốc

Mỗi lần bắt đầu duyệt mới, gốc là một đỉnh chưa thăm. Lượt duyệt sẽ thăm hết thành phần của gốc.

Do đó, vòng lặp không thể khởi động một cây thứ hai trong cùng thành phần. Mặt khác, mỗi thành phần có ít nhất một đỉnh; khi vòng lặp gặp đỉnh chưa thăm đầu tiên của thành phần đó, nó phải khởi động một cây.

Suy ra số cây của rừng bằng số thành phần liên thông của đồ thị vô hướng.

## 8. Phân tích thời gian với danh sách kề

Gọi:

- \(V\) là tập đỉnh.
- \(E\) là tập cạnh.
- \(n=|V|\) là số đỉnh.
- \(m=|E|\) là số cạnh.

Với danh sách kề, mỗi đỉnh có một danh sách các láng giềng. Vòng lặp ngoài xét n đỉnh, tốn O(V) thời gian.

Trong toàn bộ các lượt DFS/BFS:

- Mỗi đỉnh được đánh dấu và mở rộng một lần.
- Mỗi danh sách kề được quét một lần khi xử lý đỉnh tương ứng.
- Với đồ thị vô hướng, mỗi cạnh thường xuất hiện trong danh sách kề của hai đầu mút, nên tổng số mục danh sách kề là \(2E\), ngoại trừ cách biểu diễn đặc biệt cho khuyên hoặc cạnh đa.

Vì vậy:

\[
T(V,E)=O(V+E)
\]

Đây là thời gian cho toàn bộ rừng duyệt, không phải chỉ cho một lần DFS/BFS từ một nguồn.

### 8.1. Vì sao phải có thành phần O(V)?

Nếu đồ thị có nhiều đỉnh cô lập, số cạnh có thể bằng 0 nhưng thuật toán vẫn phải xét mọi đỉnh để phát hiện chúng.

Ví dụ, với V đỉnh và E = 0, vòng lặp ngoài vẫn chạy V lần và tạo V cây đơn đỉnh. Thời gian là \(\Theta(V)\), không thể mô tả chỉ bằng O(E).

### 8.2. Vì sao phải có thành phần O(E)?

Trong đồ thị dày, mỗi đỉnh có thể có nhiều láng giềng. Thuật toán cần xét các mục danh sách kề để tìm những đỉnh chưa thăm.

Với đồ thị vô hướng, tổng số mục được quét tỷ lệ với 2E. Hệ số 2 không ảnh hưởng đến bậc tiệm cận, nên phần xử lý cạnh là O(E).

### 8.3. So sánh một lượt và toàn bộ rừng

| Công việc | Danh sách kề |
|---|---:|
| DFS/BFS từ một nguồn s | \(O(V+E)\) là cận tổng quát; thực tế chỉ quét phần đạt tới |
| Rừng DFS/BFS qua mọi đỉnh | \(O(V+E)\) |
| Khởi tạo visited cho mọi đỉnh | \(O(V)\) |
| Đếm kích thước các thành phần | Thêm O(V) |
| Gán parent và component cho mọi đỉnh | Thêm O(V) |

Với một lượt từ nguồn, nếu chỉ có \(V_s\) đỉnh và \(E_s\) cạnh trong phần đạt tới, chi phí có thể viết O(\(V_s+E_s\)). Với toàn bộ rừng, các phần đạt tới của các gốc tạo thành một phân hoạch đỉnh, nên tổng số đỉnh và mục kề được xử lý vẫn tuyến tính theo toàn đồ thị.

## 9. Phân tích với ma trận kề

Ma trận kề lưu thông tin có cạnh giữa mọi cặp đỉnh. Với n đỉnh, ma trận có \(n\times n\) ô.

Khi xử lý một đỉnh u, thuật toán phải quét cả hàng của u để kiểm tra những đỉnh v nào kề với u. Mỗi hàng có n vị trí, kể cả khi u chỉ có một hoặc không có láng giềng.

Nếu toàn bộ n đỉnh được xử lý, tổng số vị trí ma trận được kiểm tra là:

\[
n\cdot n=n^2
\]

Do đó:

\[
T(V)=O(V^2)
\]

cho DFS/BFS forest trên ma trận kề.

### 9.1. So sánh hai cách biểu diễn

| Đặc điểm | Danh sách kề | Ma trận kề |
|---|---|---|
| Bộ nhớ lưu đồ thị | \(O(V+E)\) | \(O(V^2)\) |
| Quét láng giềng của một đỉnh | Tỷ lệ số láng giềng | Quét V vị trí |
| Rừng DFS/BFS | \(O(V+E)\) | \(O(V^2)\) |
| Phù hợp với | Đồ thị thưa | Đồ thị dày hoặc cần kiểm tra cạnh nhanh |
| Đỉnh cô lập | Danh sách rỗng | Hàng không có ô cạnh |

Chọn biểu diễn theo mật độ cạnh và thao tác cần thực hiện. Với đồ thị thưa, danh sách kề thường tiết kiệm bộ nhớ và thời gian duyệt. Với đồ thị dày, ma trận kề có thể thuận tiện dù chi phí quét hàng vẫn là O(V).

## 10. Bộ nhớ và dữ liệu đầu ra

Rừng DFS/BFS cần một số cấu trúc phụ:

- **visited:** O(V) giá trị.
- **component:** O(V) mã thành phần nếu cần phân loại từng đỉnh.
- **parent:** O(V) phần tử nếu cần lưu cây.
- **roots:** tối đa O(V) gốc.
- **DFS stack hoặc ngăn xếp lời gọi:** tối đa O(V).
- **BFS queue:** tối đa O(V).
- **order:** O(V) nếu cần lưu thứ tự thăm.

Vì vậy, bộ nhớ phụ thường là:

\[
S(V)=O(V)
\]

không tính bộ nhớ đã dùng để lưu đồ thị đầu vào. Nếu không cần lưu parent, component hoặc thứ tự, có thể giảm hằng số bộ nhớ nhưng visited và cấu trúc làm việc vẫn cần O(V) trong cách triển khai phổ biến.

### 10.1. Bộ nhớ DFS

DFS đệ quy dùng ngăn xếp lời gọi. Độ sâu lớn nhất có thể là V, chẳng hạn khi đồ thị là một đường đi dài. Do đó, bộ nhớ ngăn xếp xấu nhất là O(V).

DFS lặp với khung duyệt cũng dùng O(V) khung. Nếu dùng một ngăn xếp chứa mọi cạnh ứng viên mà không kiểm soát bản sao, kích thước ngăn xếp có thể tăng theo O(E); cần chọn cách cài đặt phù hợp với giới hạn bộ nhớ.

### 10.2. Bộ nhớ BFS

BFS dùng hàng đợi chứa các đỉnh đã được phát hiện nhưng chưa xử lý. Trong một đồ thị hình sao, hàng đợi có thể chứa gần V-1 đỉnh cùng lúc. Vì vậy, bộ nhớ hàng đợi xấu nhất là O(V).

### 10.3. Lưu toàn bộ rừng hay chỉ đếm thành phần?

Nếu chỉ cần số thành phần, ta có thể tăng bộ đếm mỗi khi gặp gốc mới và không cần lưu danh sách parent hoặc thứ tự thăm.

Nếu cần truy vấn thành phần của một đỉnh, cần lưu component[v]. Nếu cần tái dựng đường đi trong cây duyệt, cần lưu parent[v]. Nếu cần xử lý từng thành phần sau đó, có thể lưu danh sách đỉnh theo mã thành phần.

Yêu cầu đầu ra quyết định các cấu trúc bổ sung; nó không làm thay đổi bậc thời gian duyệt.

## 11. Đồ thị có hướng: cần phân biệt các khái niệm

Với đồ thị có hướng, một cung từ u đến v không đồng nghĩa có cung từ v đến u. Vì vậy, khái niệm thành phần liên thông cần được xác định rõ.

Có ba cách nhìn thường gặp:

1. **Khả năng đạt tới:** v đạt tới từ u nếu có đường đi có hướng từ u đến v.
2. **Liên thông yếu:** bỏ hướng các cung, rồi xét các thành phần liên thông của đồ thị vô hướng thu được.
3. **Liên thông mạnh:** với mọi cặp u, v trong thành phần, có đường đi có hướng từ u đến v và từ v đến u.

Một vòng lặp ngoài kết hợp DFS/BFS theo các cung đi ra vẫn có thể bảo đảm mọi đỉnh được thăm, nhưng cây của rừng đó không nhất thiết là thành phần liên thông yếu hoặc thành phần liên thông mạnh.

### 11.1. Rừng duyệt theo cung đi ra

Trong đồ thị có hướng, DFS từ s thăm các đỉnh có thể đạt tới từ s theo hướng cung.

Ví dụ:

\[
A\rightarrow B
\]

DFS từ A thăm cả A và B. Nhưng B không thể đi ngược về A, nên A và B không thuộc cùng một thành phần liên thông mạnh.

Nếu vòng lặp ngoài xét A trước B, DFS từ A có thể thăm B và vòng lặp sẽ bỏ qua B sau đó. Rừng chỉ có một cây, nhưng cây đó không phải một thành phần liên thông mạnh.

### 11.2. Thành phần liên thông yếu

Nếu mục tiêu là tìm thành phần liên thông yếu, ta phải coi mỗi cung như một cạnh vô hướng khi xét kết nối. Có thể xây dựng danh sách kề hai chiều cho mục tiêu phân tích này, hoặc khi duyệt một đỉnh thì xét cả láng giềng đi ra và láng giềng đi vào.

Sau đó, vòng lặp ngoài với DFS/BFS sẽ tạo một cây cho mỗi thành phần liên thông yếu.

Không nên chỉ dùng danh sách cung đi ra rồi gọi các cây thu được là thành phần liên thông yếu; cách đó có thể tách các đỉnh vẫn được nối với nhau khi bỏ hướng.

### 11.3. Thành phần liên thông mạnh

Muốn tìm các thành phần liên thông mạnh, cần thuật toán chuyên biệt như Kosaraju hoặc Tarjan. Các thuật toán này dùng thêm thứ tự kết thúc DFS, đồ thị đảo cạnh hoặc cấu trúc low-link để xác định các nhóm mà mọi đỉnh đạt tới lẫn nhau.

Vòng lặp ngoài DFS/BFS thông thường chỉ bảo đảm bao phủ mọi đỉnh. Nó không thay thế thuật toán thành phần liên thông mạnh.

## 12. Đếm và thống kê thành phần

Khi đã có mã thành phần cho từng đỉnh, nhiều thống kê trở nên đơn giản.

Gọi component[v] là mã thành phần của v. Ta có thể đếm kích thước bằng mảng:

    for each vertex v in G.V:
        size[component[v]] = size[component[v]] + 1

Từ đó có thể tính:

- Số thành phần.
- Kích thước lớn nhất và nhỏ nhất.
- Số đỉnh cô lập.
- Phân bố kích thước thành phần.
- Thành phần chứa một đỉnh truy vấn.
- Thành phần có ít nhất k đỉnh.

### 12.1. Đếm đỉnh cô lập

Trong đồ thị vô hướng, đỉnh u cô lập nếu danh sách kề của nó rỗng. Có thể đếm trực tiếp:

    isolated_count = 0

    for each vertex u in G.V:
        if length(Adj[u]) == 0:
            isolated_count = isolated_count + 1

Nếu biểu diễn có khuyên tự nối, cần thống nhất rằng đỉnh có khuyên không phải đỉnh cô lập theo định nghĩa bậc hoặc láng giềng. Nếu có cạnh song song, danh sách kề có nhiều bản sao nhưng chỉ cần kiểm tra rỗng.

Mọi đỉnh cô lập là một thành phần có kích thước 1, nhưng một thành phần kích thước 1 cũng có thể được biểu diễn bằng một đỉnh có khuyên nếu định nghĩa kết nối cho phép; khi đó nó không phải đỉnh cô lập. Cần phân biệt số thành phần đơn đỉnh với số đỉnh có bậc 0.

### 12.2. Kiểm tra một đỉnh có cùng thành phần với đỉnh khác

Nếu đã có mảng component, hai đỉnh u và v thuộc cùng thành phần liên thông vô hướng khi và chỉ khi:

\[
component[u]=component[v]
\]

Sau khi xây dựng rừng một lần, mỗi truy vấn so sánh mã thành phần có thể thực hiện trong O(1).

Nếu chỉ có một vài truy vấn và đồ thị thay đổi thường xuyên, việc chạy lại toàn bộ DFS/BFS có thể không phù hợp. Khi chỉ có thao tác thêm cạnh trong đồ thị vô hướng, cấu trúc Disjoint Set Union (Union-Find) có thể duy trì các thành phần với chi phí khấu hao gần hằng số cho mỗi thao tác. Nếu có xóa cạnh, bài toán phức tạp hơn và cần cấu trúc động chuyên biệt.

## 13. Các trường hợp biên và lỗi cài đặt

### 13.1. Quên vòng lặp ngoài

Chạy DFS/BFS một lần chỉ bao phủ thành phần của nguồn. Nếu yêu cầu là toàn đồ thị, cần vòng lặp qua mọi đỉnh chưa thăm.

### 13.2. Khởi tạo lại visited ở mỗi gốc

Visited phải dùng chung cho toàn rừng. Nếu tạo mảng mới cho từng gốc, các thành phần đã xử lý có thể bị duyệt lại và số cây không còn phản ánh số thành phần.

### 13.3. Không lưu tập đỉnh riêng

Nếu một đỉnh cô lập không xuất hiện trong cạnh và chương trình suy ra V chỉ từ danh sách cạnh, đỉnh đó sẽ không được xét. Hãy lưu tập đỉnh đầy đủ từ đầu vào hoặc từ khai báo đồ thị.

### 13.4. Đánh dấu quá muộn

DFS cần đánh dấu đỉnh khi bắt đầu xử lý, trước khi đi sâu vào láng giềng. BFS cần đánh dấu khi enqueue. Đánh dấu quá muộn có thể tạo lời gọi hoặc mục hàng đợi trùng lặp, đặc biệt trong đồ thị có chu trình.

### 13.5. Nhầm thứ tự duyệt với mã thành phần

Mã thành phần thường được gán theo thứ tự vòng lặp gặp gốc. Nếu thay đổi thứ tự tập đỉnh, các số mã có thể thay đổi dù phân hoạch thành phần không đổi.

Khi so sánh kết quả giữa hai lần chạy, nên so sánh các tập đỉnh của từng thành phần hoặc chuẩn hóa mã thay vì yêu cầu số mã phải giống hệt.

### 13.6. Coi mọi cây DFS trên đồ thị có hướng là một thành phần

Trong đồ thị có hướng, DFS theo cung đi ra tạo cây các đỉnh đạt tới từ gốc. Điều đó không đồng nghĩa các đỉnh liên thông yếu hoặc liên thông mạnh. Phải xác định mục tiêu kết nối trước khi chọn thuật toán.

### 13.7. Không phân biệt cạnh và mục danh sách kề

Trong đồ thị vô hướng, mỗi cạnh thường được lưu hai lần trong danh sách kề. Khi đếm số mục được quét, có thể thấy khoảng 2E mục. Khi phân tích tiệm cận, \(O(2E)=O(E)\). Không được kết luận có 2E cạnh thực trong đồ thị chỉ vì có 2E mục kề.

### 13.8. Bỏ qua đồ thị rỗng

Nếu V rỗng, vòng lặp ngoài không chạy và số thành phần là 0. Không được truy cập một đỉnh gốc giả định khi không có đỉnh nào.

## 14. Đo thực nghiệm và kiểm tra kết quả

Phân tích lý thuyết dự đoán rừng DFS/BFS với danh sách kề có thời gian O(V+E). Có thể kiểm tra cài đặt bằng bộ đếm:

- Số đỉnh được đánh dấu.
- Số lần một đỉnh được đưa vào hàng đợi hoặc ngăn xếp.
- Số mục danh sách kề đã quét.
- Số gốc được tạo.
- Số thành phần và kích thước mỗi thành phần.

Với đồ thị vô hướng được biểu diễn đầy đủ, sau khi duyệt:

\[
\text{Số đỉnh được thăm}=|V|
\]

và:

\[
\sum_{i=1}^{k}\text{size}[i]=|V|
\]

trong đó k là số thành phần.

Nếu dùng danh sách kề và đánh dấu đúng lúc, mỗi đỉnh chỉ được mở rộng một lần. Tổng số mục kề được xét không vượt quá tổng độ dài các danh sách kề. Với biểu diễn vô hướng chuẩn, tổng độ dài này bằng \(2|E|\).

### 14.1. Tạo bộ dữ liệu thử

Nên kiểm tra nhiều dạng đồ thị:

- Một đồ thị liên thông duy nhất.
- Nhiều thành phần có kích thước khác nhau.
- Đồ thị chỉ gồm đỉnh cô lập.
- Một đường đi dài.
- Một chu trình.
- Một thành phần hình sao.
- Một đồ thị có nhiều cạnh song song hoặc khuyên nếu mô hình cho phép.
- Đồ thị rỗng và đồ thị chỉ có một đỉnh.

Các bộ dữ liệu này giúp phát hiện lỗi về vòng lặp ngoài, visited, hàng đợi, ngăn xếp và xử lý đỉnh cô lập.

### 14.2. Đo thời gian theo V và E

Để quan sát xu hướng \(O(V+E)\), có thể giữ mật độ đồ thị tương đối ổn định rồi tăng V, hoặc giữ V rồi thay đổi E. Cần ghi rõ cách sinh đồ thị, số thành phần và biểu diễn dùng trong thử nghiệm.

Với ma trận kề, thời gian quét thường tăng theo \(V^2\), ngay cả khi E nhỏ. Vì vậy, cần ghi cả biểu diễn dữ liệu chứ không chỉ số đỉnh và cạnh.

Thời gian thực tế còn chịu ảnh hưởng của cấp phát danh sách, bố trí bộ nhớ, bộ nhớ đệm CPU và chi phí đọc dữ liệu. Bộ đếm đỉnh/cạnh giúp xác nhận lượng công việc thuật toán thực hiện, còn thời gian đo cho biết chi phí trên môi trường cụ thể.

## 15. Quy trình áp dụng rừng DFS/BFS

Khi một bài toán yêu cầu xử lý toàn bộ đồ thị, có thể dùng quy trình sau:

1. **Xác định tập đỉnh đầy đủ.** Bao gồm cả đỉnh không có cạnh.
2. **Xác định hướng cạnh.** Đồ thị vô hướng hay có hướng; nếu có hướng, cần biết đang hỏi khả năng đạt tới, liên thông yếu hay liên thông mạnh.
3. **Chọn biểu diễn.** Danh sách kề thường phù hợp với đồ thị thưa; ma trận kề có thể phù hợp với đồ thị dày.
4. **Khởi tạo visited một lần.** Không đặt lại giữa các gốc.
5. **Duyệt vòng lặp ngoài qua mọi đỉnh.** Chỉ khởi động DFS/BFS nếu đỉnh chưa thăm.
6. **Gán mã thành phần khi thăm.** Nếu cần truy vấn hoặc thống kê, gán component cho mọi đỉnh.
7. **Lưu parent và thứ tự nếu cần.** Chỉ giữ dữ liệu cây khi bài toán cần tái dựng hoặc phân tích.
8. **Đếm gốc và kích thước.** Mỗi gốc mới tương ứng một thành phần trong đồ thị vô hướng.
9. **Kiểm tra tổng số đỉnh.** Tổng kích thước các thành phần phải bằng \(|V|\).
10. **Phân tích chi phí theo biểu diễn.** Danh sách kề cho O(V+E); ma trận kề cho O(V²) trong toàn bộ lượt duyệt.
11. **Kiểm tra trường hợp biên.** Đồ thị rỗng, đỉnh cô lập, nhiều thành phần và chu trình.
12. **Diễn giải đúng kết quả.** Không gọi cây DFS theo cung đi ra là thành phần liên thông mạnh.

## 16. Bài tập tự kiểm tra

### Bài 1: Một nguồn không bao phủ toàn đồ thị

Một đồ thị vô hướng có ba thành phần liên thông. Nếu chạy DFS một lần từ một đỉnh thuộc thành phần thứ nhất, DFS có thăm được hai thành phần còn lại không?

**Đáp án tham khảo:** Không. DFS chỉ thăm các đỉnh có đường đi từ nguồn. Không có cạnh nối giữa các thành phần nên các đỉnh ở hai thành phần còn lại không thể được tiếp cận.

### Bài 2: Vai trò của vòng lặp ngoài

Vì sao phải duyệt qua mọi đỉnh trong V và khởi động DFS khi gặp đỉnh chưa thăm?

**Đáp án tham khảo:** Một lượt DFS chỉ xử lý thành phần của gốc. Vòng lặp ngoài tìm gốc chưa thăm đầu tiên của mỗi thành phần còn lại, nhờ đó mọi thành phần đều được bao phủ.

### Bài 3: Đỉnh cô lập

Một đồ thị có 7 đỉnh và không có cạnh. Rừng DFS có bao nhiêu cây?

**Đáp án tham khảo:** Có 7 cây, mỗi cây chỉ gồm một đỉnh. Số thành phần liên thông là 7.

### Bài 4: Đồ thị rỗng

Nếu \(V=\varnothing\), vòng lặp ngoài tạo bao nhiêu gốc và số thành phần là bao nhiêu?

**Đáp án tham khảo:** Không có gốc nào được tạo; số thành phần là 0.

### Bài 5: Đếm thời gian

Vì sao DFS forest dùng danh sách kề có thời gian O(V+E), thay vì chỉ O(E)?

**Đáp án tham khảo:** Vòng lặp ngoài và việc khởi tạo visited cần O(V), kể cả khi đồ thị không có cạnh. Quét các danh sách kề cần tổng O(E) mục đối với đồ thị vô hướng, nên tổng là O(V+E).

### Bài 6: Ma trận kề

Một đồ thị có V đỉnh và dùng ma trận kề. Vì sao DFS forest có thể cần O(V²) thời gian ngay cả khi đồ thị rất thưa?

**Đáp án tham khảo:** Mỗi khi xử lý một đỉnh, thuật toán quét toàn bộ V ô trong hàng tương ứng để tìm láng giềng. Có V đỉnh nên tổng cộng O(V²) lần kiểm tra.

### Bài 7: Tính đúng của visited

Trong BFS, vì sao cần đánh dấu đỉnh đã thăm ngay khi đưa vào hàng đợi?

**Đáp án tham khảo:** Một đỉnh có thể được phát hiện từ nhiều đỉnh cha. Đánh dấu ngay khi enqueue bảo đảm nó chỉ được đưa vào hàng đợi một lần và chỉ nhận một cha trong cây BFS.

### Bài 8: Thành phần liên thông mạnh

Trong đồ thị có hướng chỉ có cung \(A\rightarrow B\), DFS từ A thăm được B. A và B có cùng thành phần liên thông mạnh không?

**Đáp án tham khảo:** Không. Có đường từ A đến B nhưng không có đường từ B đến A. DFS theo cung đi ra chỉ cho biết B đạt tới từ A.

### Bài 9: Kiểm tra phân hoạch

Một thuật toán báo cáo ba thành phần có kích thước lần lượt 4, 2 và 5. Tổng số đỉnh của đồ thị phải là bao nhiêu nếu phân hoạch đúng?

**Đáp án tham khảo:** \(4+2+5=11\) đỉnh. Tổng kích thước các thành phần phải bằng \(|V|\).

### Bài 10: Chọn DFS hay BFS

Cần phân nhóm mọi đỉnh theo thành phần và đồng thời tìm khoảng cách ngắn nhất theo số cạnh từ gốc của từng thành phần. Nên dùng thuật toán nào?

**Đáp án tham khảo:** BFS forest. Mỗi cây BFS bao phủ một thành phần vô hướng và khoảng cách lưu được là khoảng cách ngắn nhất theo số cạnh từ gốc của thành phần đó.

## 17. Ghi nhớ

Một lượt DFS hoặc BFS từ một nguồn chỉ thăm những đỉnh có thể đạt tới từ nguồn. Để bao phủ toàn bộ đồ thị, cần một vòng lặp ngoài xét mọi đỉnh và khởi động lượt duyệt mới khi gặp đỉnh chưa thăm. Mảng visited phải được dùng chung cho toàn bộ quá trình và đỉnh phải được đánh dấu đúng thời điểm để ngăn xử lý lặp.

Với đồ thị vô hướng, mỗi lượt duyệt mới bao phủ trọn một thành phần liên thông. Tập hợp các cây thu được là rừng DFS hoặc BFS; số cây bằng số thành phần, và đỉnh cô lập tạo thành cây đơn đỉnh. Dùng danh sách kề, toàn bộ rừng được xây dựng trong \(O(V+E)\) thời gian và O(V) bộ nhớ phụ. Dùng ma trận kề, thời gian quét là \(O(V^2)\).

Với đồ thị có hướng, vòng lặp ngoài vẫn có thể bảo đảm mọi đỉnh được thăm, nhưng cây theo cung đi ra biểu diễn khả năng đạt tới từ gốc. Muốn tìm thành phần liên thông yếu hoặc mạnh, phải dùng đúng cách hiểu và thuật toán tương ứng. Luôn xác định mục tiêu kết nối, giữ đầy đủ tập đỉnh và kiểm tra tổng kích thước các nhóm bằng \(|V|\) trước khi sử dụng kết quả.
