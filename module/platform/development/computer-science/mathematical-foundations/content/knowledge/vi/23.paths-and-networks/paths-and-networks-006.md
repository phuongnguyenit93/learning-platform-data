# Điểm khớp, cạnh cầu và tính bền vững của kết nối

Một mạng có thể đang liên thông nhưng vẫn rất dễ bị chia cắt nếu một nút hoặc một liên kết duy nhất bị hỏng. Trong lý thuyết đồ thị, **điểm khớp** (articulation point, cut vertex) là đỉnh mà khi loại bỏ nó, số thành phần liên thông tăng lên. **Cạnh cầu** (bridge, cut edge) là cạnh mà khi loại bỏ nó, số thành phần liên thông tăng lên.

Hai khái niệm này giúp nhận diện những vị trí quan trọng trong mạng: một bộ định tuyến mà nhiều tuyến phải đi qua, một nút giao duy nhất nối hai khu vực, hoặc một liên kết duy nhất nối hai cụm máy tính. Chúng cũng là nền tảng để đánh giá tính bền vững của kết nối và thiết kế mạng có đường dự phòng.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, bài học dùng mô hình đồ thị để định nghĩa và chứng minh các tính chất này, sau đó xây dựng thuật toán DFS với thời gian tuyến tính để tìm tất cả điểm khớp và cạnh cầu.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Định nghĩa điểm khớp và cạnh cầu thông qua số thành phần liên thông.
- Phân biệt việc xóa một đỉnh với việc xóa một cạnh.
- Chứng minh một cạnh là cầu khi và chỉ khi nó không nằm trên chu trình nào.
- Nhận biết điểm khớp bằng cách xem các thành phần còn lại sau khi bỏ đỉnh.
- Giải thích vai trò của thời gian vào thăm tin và giá trị low trong DFS.
- Phát biểu điều kiện tìm cạnh cầu và điểm khớp trong cây DFS.
- Xử lý riêng trường hợp gốc của cây DFS.
- Cài đặt thuật toán tìm điểm khớp và cạnh cầu trong \(O(V+E)\).
- Diễn giải kết quả để đánh giá điểm yếu và đề xuất tăng độ bền của mạng.

## 1. Mô hình đồ thị và thành phần liên thông

Ta xét đồ thị vô hướng, đơn và hữu hạn:

\[
G=(V,E)
\]

Trong đó V là tập đỉnh và E là tập cạnh. Đồ thị đơn không có khuyên và không có cạnh song song. Giả sử:

\[
n=|V|,\qquad m=|E|
\]

Một đường đi nối hai đỉnh là một dãy đỉnh liên tiếp mà mỗi cặp liên tiếp được nối bởi cạnh. Hai đỉnh thuộc cùng một thành phần liên thông nếu có đường đi nối chúng.

Ký hiệu \(c(G)\) là số thành phần liên thông của G. Với đồ thị liên thông, \(c(G)=1\). Với đồ thị có nhiều cụm rời nhau, c(G) lớn hơn 1.

### 1.1. Xóa đỉnh

Khi xóa một đỉnh v, ta loại bỏ:

- Đỉnh v khỏi tập đỉnh.
- Tất cả cạnh kề với v khỏi tập cạnh.

Đồ thị còn lại được ký hiệu \(G-v\).

### 1.2. Xóa cạnh

Khi xóa cạnh e, ta chỉ loại bỏ cạnh đó; hai đầu mút của cạnh vẫn tồn tại. Đồ thị còn lại được ký hiệu \(G-e\).

Phân biệt hai thao tác này rất quan trọng. Một đỉnh có thể là điểm khớp vì nhiều nhánh chỉ gặp nhau tại đỉnh đó; một cạnh có thể là cầu vì nó là liên kết duy nhất giữa hai phía.

## 2. Điểm khớp

### 2.1. Định nghĩa

Một đỉnh v của G được gọi là **điểm khớp** nếu:

\[
\boxed{c(G-v)>c(G)}
\]

Nói cách khác, xóa v cùng các cạnh kề với nó làm số thành phần liên thông tăng lên.

Với đồ thị ban đầu liên thông, nếu bỏ một điểm khớp thì phần còn lại có ít nhất hai thành phần liên thông. Nếu G đã không liên thông, định nghĩa vẫn so sánh số thành phần trước và sau khi xóa v; điểm khớp là đỉnh làm số thành phần tăng thêm.

Một đỉnh không phải điểm khớp nếu việc xóa nó không làm tăng số thành phần liên thông.

### 2.2. Ví dụ: đỉnh ở giữa một đường đi

Xét đường đi gồm ba đỉnh:

~~~mermaid
graph LR
    A((A)) --- B((B))
    B --- C((C))
~~~

Ban đầu đồ thị liên thông, nên \(c(G)=1\). Xóa B thì A và C không còn nối với nhau:

~~~mermaid
graph LR
    A((A))
    C((C))
~~~

Khi đó:

\[
c(G-B)=2>1=c(G)
\]

Vì vậy B là điểm khớp.

### 2.3. Ví dụ: đỉnh không phải điểm khớp

Xét tam giác:

~~~mermaid
graph LR
    A((A)) --- B((B))
    B --- C((C))
    C --- A
~~~

Xóa A vẫn còn cạnh nối B với C. Đồ thị còn lại liên thông:

\[
c(G-A)=1=c(G)
\]

Do đó A không phải điểm khớp. Tương tự, B và C cũng không phải điểm khớp.

### 2.4. Điểm khớp trong mạng

Hãy tưởng tượng một mạng có hai cụm thiết bị chỉ nối với nhau thông qua một bộ định tuyến R. Nếu R hỏng, hai cụm không còn đường liên lạc. R là điểm khớp trong mô hình đồ thị của mạng.

Nếu một thiết bị chỉ là lá, tức chỉ nối với phần còn lại bằng một cạnh, việc xóa thiết bị đó thường không chia phần mạng còn lại thành nhiều cụm. Vì vậy không phải mọi đỉnh có ít kết nối đều là điểm khớp.

## 3. Cạnh cầu

### 3.1. Định nghĩa

Một cạnh e của G được gọi là **cạnh cầu** nếu:

\[
\boxed{c(G-e)>c(G)}
\]

Khi xóa cạnh cầu, hai đầu mút của cạnh không còn được nối với nhau bằng đường đi nào khác, và thành phần liên thông chứa cạnh đó bị chia thành nhiều thành phần.

Trong đồ thị liên thông, xóa một cạnh cầu làm đồ thị trở thành không liên thông.

### 3.2. Ví dụ cạnh cầu

Xét đồ thị:

~~~mermaid
graph LR
    A((A)) --- B((B))
    B --- C((C))
    C --- D((D))
    B --- E((E))
~~~

Nếu xóa cạnh BC, các đỉnh A, B, E nằm ở một phía còn C, D nằm ở phía kia. Không có đường nào khác nối hai phía, nên BC là cạnh cầu.

### 3.3. Ví dụ cạnh không phải cầu

Trong tam giác, xóa cạnh AB vẫn có đường đi thay thế A–C–B. Đồ thị vẫn liên thông:

\[
c(G-AB)=c(G)=1
\]

Do đó AB không phải cạnh cầu. Mọi cạnh của một chu trình đều không phải cầu, vì phần còn lại của chu trình cung cấp đường đi thay thế cho cạnh bị xóa.

## 4. Đặc trưng chu trình của cạnh cầu

Với một cạnh e trong đồ thị vô hướng:

\[
\boxed{e\text{ là cầu}\iff e\text{ không nằm trên bất kỳ chu trình nào}}
\]

### 4.1. Nếu cạnh nằm trên chu trình thì không phải cầu

Giả sử e = uv nằm trên một chu trình. Khi xóa e, phần còn lại của chu trình vẫn tạo một đường đi từ u đến v.

Mọi đường đi trước đó sử dụng e có thể được thay bằng đường đi vòng còn lại giữa u và v. Vì vậy việc xóa e không làm các đỉnh trước đây liên thông bị tách rời:

\[
c(G-e)=c(G)
\]

Do đó e không phải cầu.

### 4.2. Nếu cạnh không nằm trên chu trình thì là cầu

Giả sử e = uv không nằm trên chu trình. Nếu sau khi xóa e vẫn tồn tại đường đi từ u đến v, ta có thể lấy một đường đi đơn giữa u và v trong \(G-e\). Kết hợp đường đi đó với cạnh e sẽ tạo thành một chu trình chứa e.

Điều này mâu thuẫn với giả thiết e không nằm trên chu trình. Vậy sau khi xóa e, u và v không còn nối được; thành phần liên thông ban đầu bị tách ra và số thành phần tăng.

Suy ra e là cầu.

### 4.3. Hệ quả đối với cây

Trong cây, không có chu trình. Vì vậy mọi cạnh của cây đều là cạnh cầu.

Ngược lại, nếu một đồ thị liên thông có tất cả các cạnh đều là cầu thì đồ thị không thể chứa chu trình, bởi cạnh nằm trên chu trình không phải cầu. Do đó đồ thị là cây.

## 5. DFS và cây tìm kiếm theo chiều sâu

Để tìm điểm khớp và cạnh cầu hiệu quả, ta dùng duyệt theo chiều sâu (Depth-First Search, DFS). DFS xây dựng một rừng DFS: mỗi thành phần liên thông của đồ thị có một cây DFS.

Khi thăm một đỉnh u lần đầu, ta gán cho nó thời điểm vào thăm:

\[
tin[u]
\]

Giá trị này là bộ đếm tăng dần theo thứ tự DFS phát hiện các đỉnh.

### 5.1. Cạnh cây và cạnh ngược

Trong DFS trên đồ thị vô hướng:

- **Cạnh cây** nối u với một đỉnh v chưa được thăm; DFS đi từ u sang v và v trở thành con của u trong cây DFS.
- **Cạnh ngược** nối một đỉnh với một tổ tiên đã được thăm trong cây DFS, ngoài cạnh nối với cha.

Với đồ thị vô hướng, mọi cạnh không thuộc cây DFS đều nối một đỉnh với một tổ tiên của nó. Không có cạnh nối chéo giữa hai nhánh DFS khác nhau như trong cách phân loại của đồ thị có hướng tổng quát.

### 5.2. Giá trị low

Với mỗi đỉnh u, định nghĩa low[u] là thời điểm vào thăm nhỏ nhất của một tổ tiên mà u hoặc các hậu duệ của u có thể chạm tới bằng cách đi xuống các cạnh cây rồi dùng tối đa một cạnh ngược. Giá trị này bao gồm chính u.

Ta tính low theo công thức:

\[
low[u]=\min\left(
tin[u],
\min_{\text{cạnh ngược }(u,w)}tin[w],
\min_{\text{con }v}low[v]
\right)
\]

Trong đó chỉ xét cạnh ngược đi đến tổ tiên; các cạnh nối cha được bỏ qua.

### 5.3. Cập nhật low khi DFS

Khi DFS từ u xử lý một láng giềng v:

- Nếu v chưa được thăm, đây là cạnh cây. Gọi DFS(v), sau đó cập nhật:

\[
low[u]=\min(low[u],low[v])
\]

- Nếu v đã được thăm và là tổ tiên của u, đây là cạnh ngược. Cập nhật:

\[
low[u]=\min(low[u],tin[v])
\]

Trong đồ thị đơn, ta bỏ qua cạnh nối u với cha của nó. Với đồ thị có cạnh song song, cần định danh cạnh bằng ID để chỉ bỏ qua đúng cạnh cha đã dùng trong DFS; một cạnh song song khác có thể là đường thay thế và ảnh hưởng đến việc nhận diện cầu.

## 6. Điều kiện nhận biết cạnh cầu bằng low

Xét cạnh cây \((u,v)\), trong đó u là cha DFS và v là con DFS.

Ta có:

\[
\boxed{(u,v)\text{ là cầu}\iff low[v]>tin[u]}
\]

### 6.1. Giải thích điều kiện

Nếu:

\[
low[v]>tin[u]
\]

thì v và mọi đỉnh trong cây con v không có cạnh ngược nào chạm tới u hoặc một tổ tiên của u. Đường nối từ cây con v ra phần còn lại của đồ thị phải đi qua cạnh \((u,v)\). Xóa cạnh này sẽ tách cây con v ra, nên đó là cầu.

Ngược lại, nếu:

\[
low[v]\leq tin[u]
\]

thì cây con v có thể đi ngược lên u hoặc một tổ tiên của u bằng một cạnh ngược. Do đó tồn tại đường đi thay thế cho cạnh \((u,v)\), nên cạnh này không phải cầu.

### 6.2. Vì sao dùng dấu lớn hơn nghiêm ngặt?

Nếu \(low[v]=tin[u]\), cây con v có thể quay lại chính u bằng cạnh ngược. Khi xóa cạnh cây \((u,v)\), đường quay lại u vẫn còn, nên phần cây con không bị tách khỏi phía chứa u.

Vì vậy điều kiện cầu phải là:

\[
low[v]>tin[u]
\]

chứ không phải \(low[v]\geq tin[u]\).

### 6.3. Ví dụ

~~~mermaid
graph TD
    A((A)) --- B((B))
    B --- C((C))
    C --- D((D))
    D --- B
    C --- E((E))
~~~

Giả sử DFS đi theo thứ tự A, B, C, D rồi E. Cạnh CD không phải cầu vì D có cạnh ngược về B, là tổ tiên của C. Trong khi đó AB là cầu nếu không có cạnh nào khác nối phần cây con chứa B về phía A.

Ví dụ cho thấy cạnh cây không tự động là cầu. Ta cần kiểm tra xem cây con phía dưới có đường quay về tổ tiên hay không.

## 7. Điều kiện nhận biết điểm khớp bằng low

Xét một đỉnh u trong cây DFS.

### 7.1. Đỉnh không phải gốc

Giả sử u không phải gốc DFS và có một con DFS v thỏa:

\[
\boxed{low[v]\geq tin[u]}
\]

Khi đó u là điểm khớp.

Lý do: cây con v không có đường ngược lên một tổ tiên đứng trước u. Nếu xóa u, cây con v không thể nối với phần chứa cha của u. Vì vậy thành phần liên thông bị tách ra.

Nếu \(low[v]<tin[u]\), cây con v có cạnh ngược đi đến một tổ tiên thực sự của u. Khi bỏ u, cây con đó vẫn có thể nối với phần phía trên qua đường vòng, nên riêng nhánh v không chứng minh u là điểm khớp.

### 7.2. Vì sao dùng dấu lớn hơn hoặc bằng?

Khác với bài toán cạnh cầu, khi xóa đỉnh u, mọi cạnh kề với u đều bị xóa. Nếu \(low[v]=tin[u]\), đường ngược từ cây con v quay về chính u cũng mất theo. Vì vậy cây con v vẫn bị tách khỏi phần phía trên.

Do đó điều kiện điểm khớp dùng:

\[
low[v]\geq tin[u]
\]

Trong khi điều kiện cạnh cầu dùng dấu lớn hơn nghiêm ngặt.

### 7.3. Trường hợp gốc DFS

Gốc r của một cây DFS được xử lý riêng:

\[
\boxed{r\text{ là điểm khớp}\iff r\text{ có ít nhất hai con DFS}}
\]

Nếu gốc chỉ có một con DFS, xóa gốc chỉ loại bỏ nó và nhánh con vẫn là một thành phần; không có hai nhánh DFS nào bị tách khỏi nhau.

Nếu gốc có ít nhất hai con DFS, các cây con đó không có cạnh nối chéo với nhau trong đồ thị vô hướng theo cấu trúc DFS. Xóa gốc làm các cây con trở thành các thành phần riêng, nên gốc là điểm khớp.

### 7.4. Ví dụ phân biệt gốc và đỉnh trong

Giả sử DFS bắt đầu tại A:

~~~mermaid
graph TD
    A((A: gốc)) --- B((B))
    A --- C((C))
    B --- D((D))
    C --- E((E))
~~~

A có hai con DFS B và C, nên A là điểm khớp. B và C là đỉnh không phải gốc; mỗi đỉnh có thể là điểm khớp nếu tồn tại con v thỏa \(low[v]\geq tin[u]\). Không được áp dụng quy tắc “ít nhất hai con” cho B hoặc C.

## 8. Thuật toán tìm tất cả điểm khớp và cạnh cầu

Ta có thể tìm cả hai loại đối tượng trong cùng một lần DFS. Mỗi đỉnh được thăm một lần và mỗi cạnh được xét một số lần hằng số.

### 8.1. Các mảng và biến

Ta duy trì:

- tin[u]: thời điểm phát hiện u; giá trị −1 nghĩa là chưa thăm.
- low[u]: thời điểm tổ tiên sớm nhất mà cây con u có thể chạm tới.
- parent[u]: cha của u trong cây DFS.
- isArticulation[u]: đánh dấu u có phải điểm khớp.
- bridges: danh sách các cạnh cầu.
- timer: bộ đếm thời điểm DFS.

### 8.2. Mã giả

~~~text
dfs(u):
    tin[u] = low[u] = timer
    timer = timer + 1
    childCount = 0

    for each neighbor v of u:
        if v == parent[u]:
            continue

        if tin[v] == -1:
            parent[v] = u
            childCount = childCount + 1
            dfs(v)

            low[u] = min(low[u], low[v])

            if low[v] > tin[u]:
                add edge (u, v) to bridges

            if parent[u] != NIL and low[v] >= tin[u]:
                isArticulation[u] = true

        else if tin[v] < tin[u]:
            low[u] = min(low[u], tin[v])

    if parent[u] == NIL and childCount >= 2:
        isArticulation[u] = true
~~~

Khởi tạo và xử lý đồ thị có thể không liên thông:

~~~text
findCriticalElements(G):
    for each vertex u:
        tin[u] = -1
        parent[u] = NIL
        isArticulation[u] = false

    timer = 0
    bridges = empty list

    for each vertex u:
        if tin[u] == -1:
            dfs(u)

    return all u with isArticulation[u],
           bridges
~~~

Vòng lặp ngoài khởi chạy DFS từ mỗi đỉnh chưa thăm, nên mọi thành phần liên thông đều được xử lý. Một đỉnh cô lập không có con DFS, vì vậy không bị đánh dấu là điểm khớp.

### 8.3. Vì sao thuật toán đúng?

Với mỗi cạnh cây \((u,v)\), DFS đã tính xong low[v] khi quay lại u. Theo đặc trưng cạnh cầu, cạnh đó là cầu đúng khi \(low[v]>tin[u]\). Thuật toán kiểm tra chính xác điều kiện này.

Với đỉnh u không phải gốc, mỗi cây con v có \(low[v]\geq tin[u]\) không thể nối qua một cạnh ngược đến tổ tiên đứng trước u. Khi bỏ u, cây con đó tách khỏi phần còn lại. Chỉ cần có một cây con như vậy là u là điểm khớp.

Với gốc DFS, các cây con khác nhau không nối với nhau bằng cạnh ngoài gốc; vì vậy gốc chỉ là điểm khớp khi có ít nhất hai con DFS. Thuật toán áp dụng riêng điều kiện này.

Do các điều kiện kiểm tra tương đương với định nghĩa, thuật toán tìm đúng tất cả điểm khớp và cạnh cầu.

### 8.4. Độ phức tạp

Với biểu diễn danh sách kề:

- Mỗi đỉnh được phát hiện đúng một lần.
- Mỗi cạnh vô hướng được xét ở hai danh sách kề, tức số lần xét là tuyến tính theo m.
- Mỗi lần cập nhật low hoặc kiểm tra điều kiện dùng thời gian hằng số.

Do đó:

\[
\boxed{T(V,E)=O(V+E)}
\]

Các mảng tin, low, parent và isArticulation cần \(O(V)\) bộ nhớ; danh sách kề chiếm \(O(V+E)\). Ngăn xếp đệ quy có thể sâu đến \(O(V)\) trong trường hợp xấu nhất.

## 9. Thành phần song liên thông và độ bền của mạng

Điểm khớp và cạnh cầu cho biết một lỗi đơn lẻ có thể làm mạng bị chia cắt hay không. Ta có thể dùng chúng để mô tả các mức độ bền vững khác nhau.

### 9.1. Liên thông hai đỉnh

Một đồ thị liên thông có ít nhất ba đỉnh được gọi là **liên thông hai đỉnh** (2-vertex-connected hoặc biconnected theo cách dùng phổ biến) nếu xóa bất kỳ một đỉnh nào vẫn giữ đồ thị còn lại liên thông.

Với đồ thị liên thông có ít nhất ba đỉnh:

\[
\boxed{\text{Không có điểm khớp}\iff\text{liên thông hai đỉnh}}
\]

Một đồ thị liên thông hai đỉnh có ít nhất hai đường đi nội bộ đỉnh rời nhau giữa mỗi cặp đỉnh phân biệt. Điều này được phát biểu chính xác hơn trong định lý Menger.

### 9.2. Liên thông hai cạnh

Một đồ thị liên thông có ít nhất hai đỉnh được gọi là **liên thông hai cạnh** (2-edge-connected) nếu xóa bất kỳ một cạnh nào cũng không làm đồ thị mất liên thông.

Do đó:

\[
\boxed{\text{Không có cạnh cầu}\iff\text{liên thông hai cạnh}}
\]

Điều kiện này đảm bảo mạng chịu được việc mất một liên kết bất kỳ mà vẫn giữ đường đi giữa mọi cặp đỉnh.

### 9.3. Điểm khớp và cạnh cầu không tương đương

Hai khái niệm đo hai kiểu lỗi khác nhau:

- Điểm khớp liên quan đến việc mất một đỉnh và tất cả liên kết kề với nó.
- Cạnh cầu liên quan đến việc mất một liên kết trong khi hai đầu mút vẫn tồn tại.

Một đồ thị có thể có điểm khớp nhưng không có cạnh cầu. Ví dụ, hai tam giác chỉ chung một đỉnh:

~~~mermaid
graph LR
    A((A)) --- B((B))
    B --- C((C))
    C --- A
    B --- D((D))
    D --- E((E))
    E --- B
~~~

Đỉnh B là điểm khớp vì xóa B tách hai tam giác. Nhưng không cạnh nào là cầu vì mỗi cạnh đều nằm trên một trong hai chu trình.

Ngược lại, một cây có ít nhất hai đỉnh có tất cả cạnh là cầu. Mọi đỉnh trong của cây có thể là điểm khớp, nhưng một lá không phải điểm khớp nếu cây có ít nhất hai đỉnh.

### 9.4. Thành phần song liên thông

Một **thành phần song liên thông** (biconnected component hoặc block, theo quy ước định nghĩa) là một phần của đồ thị không bị tách thành các phần nhỏ hơn bởi việc bỏ một đỉnh đơn lẻ. Các thành phần này có thể giao nhau tại điểm khớp.

Trong ví dụ hai tam giác chung đỉnh B, mỗi tam giác tạo thành một khối song liên thông; B là điểm khớp chung của hai khối.

Một cách biểu diễn cấu trúc phân rã là **cây khối–điểm khớp** (block-cut tree):

- Một loại nút đại diện cho mỗi khối.
- Loại nút còn lại đại diện cho mỗi điểm khớp.
- Nối một nút khối với một nút điểm khớp khi điểm khớp thuộc khối đó.

Với đồ thị liên thông, cấu trúc này là một cây theo các quy ước chuẩn về khối. Nó cho thấy mạng được ghép từ những vùng bền vững hơn tại các điểm khớp.

## 10. Độ liên thông đỉnh và độ liên thông cạnh

Điểm khớp và cạnh cầu phát hiện khả năng bị chia cắt bởi một lỗi đơn. Để đo số lỗi tối thiểu cần thiết để làm mất kết nối, ta dùng hai đại lượng tổng quát hơn.

### 10.1. Độ liên thông đỉnh

Với đồ thị liên thông có ít nhất hai đỉnh, độ liên thông đỉnh \(\kappa(G)\) là số đỉnh ít nhất cần xóa để đồ thị trở thành không liên thông hoặc còn nhiều nhất một đỉnh. Theo quy ước này, đồ thị đầy đủ \(K_n\) có \(\kappa(K_n)=n-1\).

Đồ thị liên thông có điểm khớp có thể bị chia cắt bằng cách xóa một đỉnh, nên có:

\[
\kappa(G)=1
\]

Với đồ thị liên thông có ít nhất ba đỉnh, không có điểm khớp tương đương với \(\kappa(G)\geq2\).

### 10.2. Độ liên thông cạnh

Độ liên thông cạnh \(\lambda(G)\) là số cạnh ít nhất cần xóa để làm đồ thị mất tính liên thông.

Nếu G có cạnh cầu thì:

\[
\lambda(G)=1
\]

Nếu G liên thông và không có cạnh cầu, cần xóa ít nhất hai cạnh để làm mất liên thông:

\[
\lambda(G)\geq2
\]

### 10.3. Quan hệ giữa hai đại lượng

Với đồ thị vô hướng hữu hạn, có ít nhất hai đỉnh, ta có bất đẳng thức chuẩn:

\[
\boxed{\kappa(G)\leq\lambda(G)\leq\delta(G)}
\]

Trong đó \(\delta(G)\) là bậc nhỏ nhất của một đỉnh.

Ý nghĩa:

- Số đỉnh tối thiểu cần xóa để chia mạng không lớn hơn số cạnh tối thiểu cần xóa.
- Số cạnh tối thiểu cần xóa không lớn hơn bậc của đỉnh ít kết nối nhất, vì xóa toàn bộ cạnh kề với đỉnh đó sẽ cô lập nó.

Các trường hợp đồ thị rất nhỏ hoặc đầy đủ cần diễn giải theo quy ước chuẩn về độ liên thông; bất đẳng thức là công cụ tổng quát cho mô hình đồ thị hữu hạn thông dụng.

### 10.4. Định lý Menger ở mức trực giác

Định lý Menger liên hệ số đường đi rời nhau với số phần tử cần loại bỏ để ngăn kết nối giữa hai đỉnh:

- Với hai đỉnh không kề u và v, số đường đi nội bộ đỉnh rời nhau lớn nhất giữa chúng bằng số đỉnh trung gian ít nhất cần xóa để tách u khỏi v.
- Số đường đi rời nhau về cạnh lớn nhất giữa u và v bằng số cạnh ít nhất cần xóa để tách u khỏi v.

Điều này giải thích vì sao đường đi dự phòng làm tăng khả năng chịu lỗi. Nếu hai đỉnh chỉ có một đường đi, một phần tử trên đường đó có thể trở thành điểm nghẽn. Nếu có nhiều đường đi rời nhau, cần nhiều lỗi độc lập hơn mới làm mất kết nối giữa chúng.

## 11. Đánh giá và cải thiện tính bền vững của mạng

### 11.1. Quy trình đánh giá

Với một mạng được mô hình hóa thành đồ thị:

1. Xác định các đỉnh đại diện cho thiết bị, địa điểm hoặc dịch vụ.
2. Xác định cạnh đại diện cho liên kết có thể sử dụng.
3. Kiểm tra số thành phần liên thông ban đầu.
4. Tìm tất cả điểm khớp để xác định nút mà lỗi đơn lẻ có thể chia mạng.
5. Tìm tất cả cạnh cầu để xác định liên kết mà lỗi đơn lẻ có thể chia mạng.
6. Nếu cần đánh giá nhiều lỗi đồng thời, xem xét \(\kappa(G)\), \(\lambda(G)\), đường đi rời nhau hoặc mô phỏng các tập lỗi.
7. Đề xuất liên kết hoặc nút dự phòng rồi chạy lại phân tích.

### 11.2. Cải thiện khi có cạnh cầu

Nếu cạnh uv là cầu, đồ thị sẽ tách thành hai phía khi xóa cạnh đó. Một cách cải thiện là thêm một liên kết mới nối một đỉnh ở phía u với một đỉnh ở phía v.

Liên kết mới tạo đường đi thay thế cho uv. Khi đó cạnh uv nằm trên một chu trình và không còn là cầu.

Trong mạng thực tế, đường dự phòng cần độc lập về hạ tầng. Hai liên kết cùng đi qua một ống cáp, một nguồn điện hoặc một tuyến vật lý duy nhất vẫn có thể cùng hỏng dù mô hình đồ thị cho thấy hai cạnh khác nhau.

### 11.3. Cải thiện khi có điểm khớp

Nếu v là điểm khớp, chỉ thêm một cạnh giữa hai đỉnh đã nằm trong cùng một nhánh có thể không giải quyết được vấn đề. Cần tạo đường kết nối thay thế giữa các thành phần tách ra khi bỏ v.

Tùy hệ thống, giải pháp có thể là:

- Bổ sung liên kết giữa hai nhánh đang chỉ gặp nhau tại v.
- Bổ sung một nút dự phòng có kết nối đến nhiều phía.
- Nhân bản chức năng của nút trung tâm và phân phối tải.
- Loại bỏ phụ thuộc vật lý chung giữa các tuyến.

Sau khi thay đổi, cần tính lại điểm khớp và kiểm tra đường đi rời nhau.

### 11.4. Ví dụ mạng có điểm khớp nhưng không có cạnh cầu

Hai cụm hình tam giác chung một nút trung tâm B. Mỗi cụm có đường vòng nội bộ nên mất một cạnh bất kỳ vẫn còn kết nối. Tuy nhiên, mất B sẽ chia hai cụm.

Giải pháp phù hợp là tạo kết nối giữa hai cụm mà không đi qua B hoặc bổ sung nút trung gian có đường nối đến cả hai cụm. Chỉ thêm một cạnh trong nội bộ một tam giác không loại bỏ điểm khớp B.

### 11.5. Giới hạn của mô hình

Mô hình đồ thị đơn giả định mỗi cạnh là một liên kết độc lập và mọi liên kết đều có thể sử dụng. Mạng thật có thể có:

- Liên kết song song.
- Trọng số hoặc dung lượng khác nhau.
- Hướng truyền dữ liệu.
- Xác suất lỗi và lỗi có nguyên nhân chung.
- Ràng buộc về độ trễ, băng thông hoặc chi phí.

Với liên kết song song, cần dùng mô hình đa đồ thị và thuật toán DFS phải theo dõi ID cạnh thay vì chỉ bỏ qua đỉnh cha. Với đồ thị có hướng, định nghĩa điểm khớp và cầu cần được điều chỉnh theo khả năng đi theo cung. Kết quả trên mô hình đơn là bước phân tích cấu trúc ban đầu, chưa phải toàn bộ đánh giá độ tin cậy kỹ thuật.

## 12. Ví dụ tính tin, low và xác định điểm khớp

Xét đồ thị gồm một tam giác B–C–D–B, thêm lá A nối với B và lá E nối với C:

~~~mermaid
graph LR
    A((A)) --- B((B))
    B --- C((C))
    C --- D((D))
    D --- B
    C --- E((E))
~~~

Giả sử DFS bắt đầu ở A và thăm các láng giềng theo thứ tự để có thứ tự phát hiện:

\[
A,\ B,\ C,\ D,\ E
\]

Ta có thể gán thời điểm:

| Đỉnh | tin | low | Giải thích |
|---|---:|---:|---|
| A | 0 | 0 | Không có cạnh ngược |
| B | 1 | 1 | Nhánh D quay lại B |
| C | 2 | 1 | Cây con D chạm được B |
| D | 3 | 1 | Có cạnh ngược D–B |
| E | 4 | 4 | E chỉ nối với C bằng cạnh cây |

### 12.1. Xác định cạnh cầu

Với cạnh cây A–B:

\[
low[B]=1>tin[A]=0
\]

Vì vậy AB là cầu.

Với cạnh cây B–C:

\[
low[C]=1=tin[B]
\]

Điều kiện cầu không thỏa. Cạnh BC không phải cầu vì chu trình B–C–D–B tạo đường thay thế.

Với cạnh cây C–D:

\[
low[D]=1<tin[C]=2
\]

CD không phải cầu vì D có cạnh ngược về B.

Với cạnh cây C–E:

\[
low[E]=4>tin[C]=2
\]

CE là cầu.

Do đó các cạnh cầu là AB và CE.

### 12.2. Xác định điểm khớp

B không phải gốc DFS. B có con C với:

\[
low[C]=1\geq tin[B]=1
\]

Vì vậy B là điểm khớp.

C cũng không phải gốc. C có con E với:

\[
low[E]=4\geq tin[C]=2
\]

Vì vậy C là điểm khớp.

A là gốc DFS nhưng chỉ có một con cây DFS là B, nên A không phải điểm khớp.

Kết quả cuối:

- Điểm khớp: B và C.
- Cạnh cầu: AB và CE.
- Các cạnh trong tam giác B–C–D không phải cầu vì mỗi cạnh nằm trên chu trình.

Ví dụ này minh họa vì sao phải dùng hai điều kiện khác nhau: dấu lớn hơn cho cầu, dấu lớn hơn hoặc bằng cho điểm khớp không phải gốc.

## 13. Những lỗi thường gặp

**Nhầm điểm khớp với đỉnh có bậc lớn.** Bậc cao không tự động làm một đỉnh thành điểm khớp. Một đỉnh bậc 2 có thể là điểm khớp nếu nó nối hai nhánh không có đường thay thế; một đỉnh bậc cao trong đồ thị dày đặc có thể không phải điểm khớp.

**Nhầm cạnh cầu với cạnh có trọng số lớn.** Cầu được xác định bởi vai trò kết nối, không phải chi phí hoặc độ dài của cạnh.

**Cho rằng mọi cạnh cây DFS đều là cầu.** Cạnh cây có thể có đường vòng qua một cạnh ngược từ cây con về tổ tiên. Phải kiểm tra low.

**Dùng sai dấu ở điều kiện cầu.** Cạnh \((u,v)\) là cầu khi \(low[v]>tin[u]\), không phải khi \(low[v]\geq tin[u]\).

**Dùng sai dấu ở điều kiện điểm khớp.** Với đỉnh không phải gốc, điều kiện là \(low[v]\geq tin[u]\). Trường hợp bằng nhau vẫn làm cây con tách ra khi xóa u.

**Áp dụng điều kiện của đỉnh trong cho gốc.** Gốc DFS là điểm khớp khi có ít nhất hai con DFS. Không dùng trực tiếp điều kiện low của đỉnh không phải gốc.

**Đánh dấu gốc là điểm khớp chỉ vì nó có một con.** Một gốc có đúng một cây con DFS không chia các nhánh thành nhiều phần khi bị xóa.

**Quên xử lý đồ thị không liên thông.** Cần chạy DFS từ mọi đỉnh chưa thăm; chỉ chạy từ một đỉnh sẽ bỏ sót các thành phần khác.

**Cập nhật low bằng thời điểm không phù hợp.** Với cạnh ngược đến tổ tiên, dùng tin của đỉnh tổ tiên; sau khi quay lui từ con, dùng low của con.

**Bỏ qua cạnh cha sai cách trong đa đồ thị.** Với cạnh song song, bỏ qua mọi cạnh nối đến đỉnh cha sẽ bỏ sót đường thay thế. Cần so sánh ID cạnh.

**Coi đường đi thay thế là đủ mà không xét đầu mút.** Cạnh cầu cần có đường khác nối hai đầu mút sau khi xóa cạnh. Điểm khớp cần xét các thành phần sau khi xóa đỉnh và tất cả cạnh kề.

**Kết luận mạng thực tế hoàn toàn an toàn vì không có cầu.** Không có cầu chỉ bảo đảm không bị chia cắt bởi một lỗi cạnh đơn trong mô hình. Nó không mô tả lỗi chung nguồn, lỗi nhiều cạnh đồng thời, dung lượng hay hướng truyền.

## 14. Quy trình phân tích điểm khớp và cạnh cầu

Khi giải bài toán hoặc đánh giá mạng, hãy làm theo các bước:

1. **Xác định mô hình.** Nêu rõ đồ thị vô hướng hay có hướng, đơn hay đa đồ thị, và đỉnh/cạnh đại diện cho gì.
2. **Xác định thành phần liên thông.** Tính \(c(G)\) để biết trạng thái ban đầu.
3. **Phân biệt loại lỗi.** Xóa đỉnh để tìm điểm khớp; xóa cạnh để tìm cạnh cầu.
4. **Nếu đồ thị nhỏ, thử trực tiếp.** Tính số thành phần trước và sau khi xóa từng phần tử để hiểu định nghĩa.
5. **Nếu đồ thị lớn, chạy DFS low-link.** Ghi tin, cập nhật low và kiểm tra các điều kiện.
6. **Xử lý gốc riêng.** Đếm số con DFS của mỗi gốc thành phần.
7. **Diễn giải kết quả.** Chỉ ra đỉnh hoặc cạnh nào là điểm lỗi đơn có thể chia mạng.
8. **Đề xuất dự phòng.** Tạo đường đi thay thế hoặc thành phần dự phòng độc lập rồi phân tích lại.
9. **Nêu giới hạn.** Phân biệt lỗi đơn trong mô hình đồ thị với lỗi đồng thời hoặc lỗi chung trong hệ thống thực.

## 15. Bài tập tự kiểm tra

### Bài 1: Nhận diện điểm khớp

Một đồ thị là đường đi A–B–C–D. Những đỉnh nào là điểm khớp?

**Đáp án:** B và C. Xóa một trong hai đỉnh này làm phần đồ thị còn lại tách thành nhiều thành phần; xóa A hoặc D chỉ bỏ một lá.

### Bài 2: Nhận diện cạnh cầu

Trong đường đi A–B–C–D, những cạnh nào là cầu?

**Đáp án:** Cả AB, BC và CD. Mỗi cạnh là liên kết duy nhất giữa hai phía của đường đi.

### Bài 3: Cạnh trong chu trình

Một cạnh e nằm trên một chu trình. e có thể là cầu không?

**Đáp án:** Không. Phần còn lại của chu trình tạo đường đi thay thế giữa hai đầu mút sau khi xóa e.

### Bài 4: Tam giác

Trong đồ thị tam giác, có điểm khớp hoặc cạnh cầu nào không?

**Đáp án:** Không có. Xóa một đỉnh vẫn còn một cạnh nối hai đỉnh còn lại; xóa một cạnh vẫn còn đường đi qua đỉnh thứ ba.

### Bài 5: Cây

Một cây có ít nhất hai đỉnh. Mỗi cạnh của nó có phải là cầu không?

**Đáp án:** Có. Cây không có chu trình, nên không cạnh nào có đường đi thay thế.

### Bài 6: Điều kiện cầu

Trong cây DFS, u là cha của v, \(tin[u]=3\) và \(low[v]=5\). Cạnh uv có phải cầu không?

**Đáp án:** Có, vì \(low[v]=5>3=tin[u]\).

### Bài 7: Trường hợp bằng nhau

Trong cây DFS, u là cha của v, \(tin[u]=4\) và \(low[v]=4\). Cạnh uv có phải cầu không?

**Đáp án:** Không. Cây con v có thể quay lại u bằng một cạnh ngược; điều kiện cầu dùng dấu lớn hơn nghiêm ngặt.

### Bài 8: Điều kiện điểm khớp

u không phải gốc DFS, có con v với \(tin[u]=6\) và \(low[v]=6\). u có phải điểm khớp không?

**Đáp án:** Có. \(low[v]\geq tin[u]\), nên khi xóa u, cây con v không còn đường nối lên phía cha.

### Bài 9: Gốc DFS

Một gốc DFS có một con DFS. Gốc có phải điểm khớp theo điều kiện gốc không?

**Đáp án:** Không. Gốc chỉ là điểm khớp khi có ít nhất hai con DFS.

### Bài 10: Gốc có nhiều con

Một gốc DFS có ba con DFS. Gốc có phải điểm khớp không?

**Đáp án:** Có. Xóa gốc làm ba cây con trở thành các thành phần riêng.

### Bài 11: Độ phức tạp

Thuật toán DFS tìm tất cả điểm khớp và cạnh cầu trên đồ thị có V đỉnh, E cạnh dùng thời gian bao nhiêu với danh sách kề?

**Đáp án:** \(O(V+E)\), vì mỗi đỉnh và mỗi cạnh được xử lý số lần hằng số.

### Bài 12: Phân biệt hai loại độ bền

Một đồ thị liên thông có điểm khớp nhưng không có cạnh cầu. Điều đó có thể xảy ra không? Hãy nêu cấu trúc ví dụ.

**Đáp án:** Có. Hai tam giác chung một đỉnh B có B là điểm khớp, nhưng mọi cạnh đều nằm trên chu trình nên không có cạnh cầu.

### Bài 13: Suy luận từ cây

Một đồ thị liên thông có tất cả cạnh đều là cầu. Có thể kết luận đồ thị là gì?

**Đáp án:** Là cây. Nếu có chu trình thì các cạnh trên chu trình không thể là cầu; vì vậy đồ thị không có chu trình và đã liên thông.

### Bài 14: Đề xuất dự phòng

Một liên kết uv là cầu và việc xóa nó chia mạng thành hai phía. Thêm một liên kết mới giữa hai phía có tác dụng gì?

**Đáp án:** Nó tạo đường đi thay thế giữa hai phía; cạnh uv khi đó nằm trên một chu trình và không còn là cầu, với giả thiết liên kết mới hoạt động độc lập.

## Kết luận

Điểm khớp là đỉnh mà việc xóa nó làm tăng số thành phần liên thông; cạnh cầu là cạnh có cùng tác động khi bị xóa. Một cạnh là cầu khi và chỉ khi nó không nằm trên chu trình nào. DFS tìm các phần tử này trong \(O(V+E)\) bằng thời điểm vào thăm tin và giá trị low: cạnh cây \((u,v)\) là cầu khi \(low[v]>tin[u]\); đỉnh không phải gốc u là điểm khớp nếu có con v với \(low[v]\geq tin[u]\); gốc là điểm khớp khi có ít nhất hai con DFS. Các khái niệm liên thông hai đỉnh, liên thông hai cạnh, độ liên thông và đường đi rời nhau mở rộng cách nhìn từ lỗi đơn sang khả năng chịu nhiều lỗi. Khi áp dụng vào mạng thật, cần kết hợp cấu trúc đồ thị với thông tin về dung lượng, hướng, xác suất lỗi và phụ thuộc hạ tầng chung.
