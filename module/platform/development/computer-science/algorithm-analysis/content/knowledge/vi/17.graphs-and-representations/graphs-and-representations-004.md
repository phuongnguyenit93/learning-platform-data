# Đỉnh không liên thông và vòng duyệt để bao phủ toàn bộ đồ thị

Một lần chạy BFS hoặc DFS từ một đỉnh chỉ thăm được những đỉnh có thể đi tới từ đỉnh bắt đầu. Nếu đồ thị không liên thông, một lần duyệt có thể bỏ sót nhiều đỉnh. Muốn bao phủ toàn bộ đồ thị, ta cần thêm một vòng lặp ngoài: lần lượt xét mọi đỉnh và khởi chạy một lượt BFS hoặc DFS mới khi gặp đỉnh chưa được thăm.

Với đồ thị vô hướng, mỗi lượt duyệt mới bao phủ trọn một thành phần liên thông. Vì vậy, vòng lặp ngoài tạo ra một rừng duyệt gồm một cây cho mỗi thành phần. Khi dùng danh sách kề và đánh dấu mỗi đỉnh ngay lúc phát hiện, toàn bộ quá trình có thời gian \(O(V+E)\), không phải \(O(V(V+E))\).

Bài học giải thích thành phần liên thông, đỉnh cô lập, vòng lặp bao phủ toàn đồ thị, chứng minh tính đầy đủ của cách duyệt và phân tích chi phí theo biểu diễn danh sách kề hoặc ma trận kề. Phần cuối phân biệt đồ thị vô hướng với đồ thị có hướng, vì các khái niệm liên thông và ý nghĩa của rừng duyệt không giống nhau.

## 1. Một lần BFS hoặc DFS không nhất thiết thăm toàn bộ đồ thị

Đồ thị được ký hiệu:

\[
G=(V,E),
\]

trong đó \(V\) là tập đỉnh, \(E\) là tập cạnh. Ta dùng \(V=|V|\) để chỉ số đỉnh và \(E=|E|\) để chỉ số cạnh trong các công thức độ phức tạp.

BFS (Breadth-First Search) duyệt theo từng lớp khoảng cách từ đỉnh bắt đầu. DFS (Depth-First Search) đi sâu theo một nhánh trước khi quay lui. Cả hai đều có thể tìm mọi đỉnh đi tới được từ một đỉnh bắt đầu.

Nếu đồ thị vô hướng có nhiều thành phần liên thông, BFS hoặc DFS từ một đỉnh chỉ bao phủ thành phần chứa đỉnh đó.

Ví dụ:

~~~text
A ----- B ----- C       D ----- E       F       G ----- H

Thành phần 1: {A, B, C}
Thành phần 2: {D, E}
Thành phần 3: {F}
Thành phần 4: {G, H}
~~~

Nếu bắt đầu BFS tại A, thuật toán chỉ thăm A, B và C. Các đỉnh D, E, F, G, H vẫn chưa được thăm. Muốn bao phủ chúng, cần khởi chạy các lượt duyệt khác.

### 1.1. Thành phần liên thông

Trong đồ thị vô hướng, hai đỉnh \(u\) và \(v\) liên thông nếu tồn tại một đường đi nối chúng.

Một thành phần liên thông là một tập đỉnh cực đại sao cho mọi cặp đỉnh trong tập đều liên thông với nhau. “Cực đại” nghĩa là không thể thêm một đỉnh khác của đồ thị vào tập mà vẫn giữ tính chất này.

Các thành phần liên thông:

- Không giao nhau.
- Hợp của chúng bằng toàn bộ tập đỉnh \(V\).
- Mỗi cạnh nối hai đỉnh thuộc cùng một thành phần.
- Không có cạnh nối hai thành phần khác nhau.

Số thành phần liên thông thường được ký hiệu là \(c\). Nếu đồ thị không có đỉnh thì \(c=0\). Nếu đồ thị không rỗng và liên thông thì \(c=1\).

### 1.2. Đỉnh cô lập

Đỉnh cô lập là đỉnh không kề với bất kỳ đỉnh nào khác, tức bậc của nó bằng 0:

\[
\deg(v)=0.
\]

Mỗi đỉnh cô lập tự tạo thành một thành phần liên thông gồm đúng một đỉnh.

Trong vòng lặp bao phủ toàn đồ thị, khi gặp một đỉnh cô lập chưa thăm, ta vẫn phải khởi chạy BFS hoặc DFS từ nó. Lượt duyệt đó chỉ đánh dấu chính đỉnh ấy rồi kết thúc.

Không được bỏ qua đỉnh cô lập chỉ vì nó không có cạnh. Mục tiêu là bao phủ mọi đỉnh, không chỉ mọi cạnh.

## 2. Vòng lặp ngoài để bao phủ toàn bộ đồ thị

Ý tưởng tổng quát:

1. Ban đầu đánh dấu mọi đỉnh là chưa thăm.
2. Duyệt lần lượt từng đỉnh trong \(V\).
3. Nếu đỉnh hiện tại chưa thăm, khởi chạy BFS hoặc DFS từ đỉnh đó.
4. Trong lượt duyệt, đánh dấu tất cả đỉnh có thể đi tới.
5. Tiếp tục vòng ngoài cho đến khi đã xét hết mọi đỉnh.

Mã giả:

~~~text
visited[v] = false for every vertex v
components = empty list

for each vertex s in V:
    if not visited[s]:
        component = empty list
        BFS(s, component)
        append component to components
~~~

Thủ tục BFS:

~~~text
BFS(start, component):
    create an empty queue Q
    visited[start] = true
    enqueue start into Q

    while Q is not empty:
        u = dequeue Q
        append u to component

        for each v in Adj[u]:
            if not visited[v]:
                visited[v] = true
                enqueue v into Q
~~~

Ở đây, \(Adj[u]\) là danh sách các đỉnh kề với \(u\). Nếu dùng DFS, phần BFS có thể được thay bằng thủ tục DFS đệ quy hoặc ngăn xếp tường minh.

### 2.1. Vì sao đánh dấu ngay khi đưa vào hàng đợi?

Trong BFS, một đỉnh có thể kề với nhiều đỉnh đã được thăm. Nếu chỉ đánh dấu khi lấy đỉnh ra khỏi hàng đợi, cùng một đỉnh có thể được đưa vào hàng đợi nhiều lần trước khi lần đầu được lấy ra.

Để mỗi đỉnh chỉ được đưa vào hàng đợi một lần, ta đánh dấu ngay khi phát hiện và trước khi enqueue:

~~~text
if not visited[v]:
    visited[v] = true
    enqueue v
~~~

Quy tắc này giúp giới hạn số thao tác thêm vào hàng đợi ở \(O(V)\). Nó cũng áp dụng cho DFS: đánh dấu đỉnh khi phát hiện trước khi đẩy vào ngăn xếp hoặc gọi đệ quy.

### 2.2. Dùng DFS thay cho BFS

Phiên bản DFS đệ quy:

~~~text
DFS(u, component):
    visited[u] = true
    append u to component

    for each v in Adj[u]:
        if not visited[v]:
            DFS(v, component)

for each vertex s in V:
    if not visited[s]:
        component = empty list
        DFS(s, component)
        append component to components
~~~

Với đồ thị vô hướng, BFS và DFS tìm cùng một tập đỉnh trong thành phần chứa đỉnh bắt đầu. Thứ tự thăm có thể khác nhau, nhưng số thành phần và tập đỉnh của từng thành phần không phụ thuộc vào việc chọn BFS hay DFS.

DFS đệ quy có thể dùng ngăn xếp lời gọi sâu đến \(O(V)\). Với đồ thị rất sâu, có thể dùng DFS lặp với ngăn xếp tường minh để tránh giới hạn ngăn xếp của môi trường chạy.

## 3. Vòng lặp ngoài tạo ra một rừng duyệt

Mỗi lần vòng ngoài gặp một đỉnh chưa thăm, thuật toán khởi chạy một cây duyệt mới:

- Gốc là đỉnh bắt đầu lượt BFS hoặc DFS.
- Các đỉnh khác được phát hiện từ một đỉnh đã thăm.
- Các cạnh dùng để phát hiện đỉnh tạo thành cây duyệt.

Với đồ thị vô hướng, một thành phần liên thông được bao phủ bởi đúng một cây duyệt. Tập hợp các cây đó gọi là **rừng bao trùm** hoặc **rừng BFS/DFS**.

Nếu đồ thị có \(c\) thành phần liên thông, rừng có:

- \(c\) cây.
- Tổng cộng \(V\) đỉnh.
- Chính xác \(V-c\) cạnh cây, nếu mỗi đỉnh mới được thêm bằng đúng một cạnh phát hiện.

Một thành phần chỉ có một đỉnh cô lập tạo ra một cây gồm một đỉnh và không có cạnh.

### 3.1. Ví dụ tạo rừng duyệt

Xét đồ thị có các thành phần:

~~~text
A ----- B ----- C       D ----- E       F

G ----- H
~~~

Giả sử thứ tự duyệt đỉnh là A, B, C, D, E, F, G, H:

- Vòng ngoài gặp A chưa thăm, chạy BFS và thăm A, B, C.
- B và C đã thăm nên bị bỏ qua.
- Gặp D chưa thăm, chạy BFS và thăm D, E.
- E đã thăm nên bị bỏ qua.
- Gặp F chưa thăm, chạy BFS chỉ thăm F.
- Gặp G chưa thăm, chạy BFS và thăm G, H.
- H đã thăm nên bị bỏ qua.

Có bốn lần khởi chạy BFS, tương ứng với bốn thành phần liên thông. Rừng duyệt có bốn cây, trong đó cây gốc F chỉ có một đỉnh.

## 4. Chứng minh thuật toán bao phủ mọi đỉnh

Với đồ thị vô hướng, ta cần chứng minh hai điều:

1. Một lượt BFS hoặc DFS không đi ra ngoài thành phần liên thông chứa gốc.
2. Khi vòng ngoài kết thúc, mọi đỉnh đều đã được thăm.

### 4.1. Tính đúng đắn của một lượt duyệt

BFS hoặc DFS chỉ phát hiện đỉnh \(v\) khi duyệt một cạnh nối từ đỉnh đã thăm \(u\) đến \(v\). Vì vậy, \(v\) có đường đi từ đỉnh bắt đầu.

Suy ra mọi đỉnh được thăm trong một lượt đều thuộc thành phần liên thông chứa gốc.

Ngược lại, nếu \(v\) thuộc cùng thành phần với gốc \(s\), tồn tại một đường đi:

\[
s=v_0,v_1,\ldots,v_k=v.
\]

Khi BFS hoặc DFS xử lý \(v_i\), nếu \(v_{i+1}\) chưa thăm thì thuật toán phát hiện nó qua cạnh \((v_i,v_{i+1})\). Theo quy nạp dọc theo đường đi, mọi đỉnh trên đường đi, bao gồm \(v\), đều được thăm.

Do đó, một lượt BFS hoặc DFS thăm chính xác thành phần liên thông chứa gốc.

### 4.2. Tính đầy đủ của vòng ngoài

Vòng ngoài xét mọi đỉnh \(s\in V\). Nếu \(s\) đã thăm, nó thuộc một thành phần đã được bao phủ trước đó. Nếu chưa thăm, thuật toán khởi chạy một lượt mới, và lượt đó bao phủ toàn bộ thành phần chứa \(s\).

Khi vòng ngoài kết thúc, mọi đỉnh đã được xét. Mỗi đỉnh hoặc đã thăm từ một lượt trước, hoặc đã làm gốc của một lượt duyệt. Vì vậy không còn đỉnh nào chưa thăm.

Kết luận: thuật toán bao phủ toàn bộ đồ thị vô hướng và khởi chạy đúng một lượt duyệt cho mỗi thành phần liên thông.

## 5. Phân tích thời gian với danh sách kề

Giả sử đồ thị được lưu bằng danh sách kề.

### 5.1. Khởi tạo và vòng ngoài

Khởi tạo mảng visited cần \(O(V)\) thời gian. Vòng ngoài xét từng đỉnh đúng một lần, cũng cần \(O(V)\) thời gian.

Số lần BFS hoặc DFS được khởi chạy bằng \(c\), với:

\[
0\leq c\leq V.
\]

Mỗi lần khởi chạy xử lý ít nhất một đỉnh chưa thăm, nên không thể có nhiều hơn \(V\) lượt.

### 5.2. Mỗi đỉnh được xử lý một lần

Khi một đỉnh được đánh dấu visited, nó sẽ không được đưa vào hàng đợi hoặc ngăn xếp lần nữa. Vì vậy:

- Mỗi đỉnh được enqueue hoặc phát hiện tối đa một lần.
- Mỗi đỉnh được lấy khỏi hàng đợi hoặc xử lý trong DFS tối đa một lần.
- Danh sách kề của mỗi đỉnh được quét tối đa một lần.

Tổng chi phí xử lý đỉnh là \(O(V)\).

### 5.3. Mỗi cạnh được xét số lần hằng số

Trong đồ thị vô hướng, cạnh \(\{u,v\}\) xuất hiện trong danh sách kề của cả \(u\) và \(v\). Khi quét danh sách kề, mỗi cạnh được xét hai lần, một lần từ mỗi đầu mút.

Do đó tổng số lượt xét phần tử danh sách kề là:

\[
\sum_{v\in V}\deg(v)=2E.
\]

Tổng chi phí quét cạnh là \(O(E)\).

### 5.4. Tổng thời gian

Cộng các phần:

\[
T(V,E)=O(V)+O(V)+O(E).
\]

Suy ra:

\[
\boxed{T(V,E)=O(V+E)}.
\]

Điểm quan trọng: không nhân \(V\) với chi phí của một BFS. Các lượt BFS không xử lý lại những đỉnh đã thăm; tổng số đỉnh và cạnh được quét trên tất cả lượt vẫn chỉ tuyến tính theo kích thước biểu diễn đồ thị.

## 6. Vì sao không phải O(V(V+E))?

Một BFS từ một đỉnh có cận \(O(V+E)\). Nếu áp dụng cách nhân đơn giản “vòng ngoài có \(V\) lượt, mỗi lượt chạy BFS tốn \(O(V+E)\)” thì ta thu được \(O(V(V+E))\).

Cách nhân này đếm trùng công việc. Nó giả định mỗi lượt BFS có thể quét lại toàn bộ đồ thị. Nhưng thuật toán có mảng visited dùng chung cho mọi lượt:

- Lượt đầu đánh dấu toàn bộ đỉnh trong thành phần thứ nhất.
- Lượt tiếp theo bỏ qua các đỉnh đã đánh dấu.
- Một đỉnh đã thăm không được đưa vào hàng đợi hoặc xử lý lại.
- Mỗi danh sách kề chỉ được quét khi đỉnh tương ứng được xử lý lần đầu.

Vì các thành phần không giao nhau, tổng số đỉnh được xử lý qua tất cả lượt là \(V\), không phải \(cV\). Tổng số cạnh được quét cũng là \(O(E)\), không phải \(cE\).

Đây là ví dụ quan trọng về phân tích vòng lặp lồng nhau: phải cộng tổng công việc thực tế của các lượt, không nhân các cận riêng lẻ nếu trạng thái được chia sẻ và mỗi phần tử chỉ xử lý một lần.

## 7. Phân tích thời gian với ma trận kề

Nếu đồ thị được lưu bằng ma trận kề \(V\times V\), để tìm các đỉnh kề với \(u\), thuật toán phải quét cả hàng \(u\), gồm \(V\) ô.

Mỗi đỉnh được xử lý một lần. Vì vậy, tổng chi phí quét hàng là:

\[
V\cdot O(V)=O(V^2).
\]

Cộng thêm khởi tạo và vòng ngoài \(O(V)\), ta có:

\[
\boxed{T(V)=O(V^2)}.
\]

Ngay cả khi đồ thị thưa, ma trận vẫn cần quét các ô không có cạnh. Đây là khác biệt lớn so với danh sách kề.

| Biểu diễn | Chi phí duyệt toàn bộ đồ thị |
|---|---:|
| Danh sách kề | \(O(V+E)\) |
| Ma trận kề | \(O(V^2)\) |

Với đồ thị vô hướng đơn, \(E\leq V(V-1)/2\), nên \(O(V+E)\) không vượt \(O(V^2)\). Nhưng khi đồ thị thưa, \(E\) gần \(O(V)\), danh sách kề có thể giảm đáng kể thời gian và bộ nhớ.

## 8. Phân tích bộ nhớ

BFS hoặc DFS toàn đồ thị thường cần:

- Mảng hoặc tập visited: \(O(V)\).
- Hàng đợi của BFS hoặc ngăn xếp của DFS: tối đa \(O(V)\).
- Mảng nhãn thành phần hoặc danh sách các thành phần nếu cần xuất kết quả: \(O(V)\).
- Rừng duyệt nếu lưu các cạnh cây: tối đa \(O(V)\), chính xác \(V-c\) cạnh trong đồ thị vô hướng.

Vì vậy, bộ nhớ phụ là:

\[
\boxed{O(V)}
\]

không tính cấu trúc lưu đồ thị đầu vào.

Nếu tính cả đồ thị:

- Danh sách kề cần \(O(V+E)\) bộ nhớ.
- Ma trận kề cần \(O(V^2)\) bộ nhớ.

DFS đệ quy còn sử dụng ngăn xếp lời gọi có độ sâu tối đa \(O(V)\). DFS lặp cũng có thể cần ngăn xếp tường minh \(O(V)\). BFS có hàng đợi tối đa \(O(V)\).

## 9. Ví dụ đếm cụ thể

Giả sử đồ thị vô hướng có:

\[
V=\{A,B,C,D,E,F,G\}
\]

và các cạnh:

\[
E=\{(A,B),(B,C),(D,E),(E,F)\}.
\]

Đỉnh G cô lập.

Các thành phần liên thông là:

\[
C_1=\{A,B,C\},
\quad
C_2=\{D,E,F\},
\quad
C_3=\{G\}.
\]

Do đó:

\[
V=7,\qquad E=4,\qquad c=3.
\]

Với danh sách kề:

- Khởi tạo visited: \(O(7)\) thao tác.
- Vòng ngoài: xét 7 đỉnh.
- BFS/DFS được khởi chạy 3 lần.
- Mỗi đỉnh được phát hiện và xử lý một lần.
- Mỗi cạnh vô hướng xuất hiện trong hai danh sách kề, tổng cộng 8 lượt xét cạnh.

Tổng công việc tỷ lệ với:

\[
V+2E=7+8=15
\]

ngoài các hằng số cho thao tác khởi tạo và điều khiển. Bậc thời gian là \(O(V+E)\).

Ba cây trong rừng duyệt có tổng số cạnh:

\[
V-c=7-3=4.
\]

Đỉnh G tạo một cây đơn đỉnh, không có cạnh cây.

## 10. Gắn nhãn thành phần liên thông

Thay vì lưu danh sách thành phần riêng, có thể gán cho mỗi đỉnh một nhãn component_id.

~~~text
component_id = 0
visited[v] = false for every vertex v

for each vertex s in V:
    if not visited[s]:
        component_id += 1
        BFS_LABEL(s, component_id)

BFS_LABEL(start, id):
    create queue Q
    visited[start] = true
    label[start] = id
    enqueue start

    while Q is not empty:
        u = dequeue Q
        for each v in Adj[u]:
            if not visited[v]:
                visited[v] = true
                label[v] = id
                enqueue v
~~~

Sau khi hoàn tất:

- Hai đỉnh có cùng nhãn khi và chỉ khi chúng thuộc cùng thành phần liên thông.
- Số nhãn khác nhau bằng số thành phần \(c\).
- Có thể đếm kích thước từng thành phần bằng một bộ đếm trong mỗi lượt BFS/DFS.

Thời gian vẫn là \(O(V+E)\) với danh sách kề. Mảng nhãn cần \(O(V)\) bộ nhớ.

### 10.1. Ứng dụng

Phân thành phần liên thông hữu ích trong:

- Xác định các nhóm người dùng có thể liên lạc qua mạng vô hướng.
- Tìm các cụm đỉnh được nối với nhau trong mạng đường bộ.
- Phát hiện các vùng của bản đồ không có đường nối sang vùng khác.
- Đếm các cụm ô liền kề trong bài toán lưới.
- Kiểm tra hai đỉnh có nằm trong cùng thành phần hay không sau khi đã tiền xử lý nhãn.

Trong nhiều bài toán lưới, mỗi ô được xem là một đỉnh và các cạnh nối các ô kề nhau. Vòng ngoài trên toàn bộ ô, kết hợp BFS/DFS, giúp tìm mọi vùng liên thông, kể cả vùng chỉ có một ô.

## 11. Đồ thị có hướng: cần phân biệt các loại liên thông

Các kết luận về “một lượt BFS/DFS tương ứng với một thành phần liên thông” ở trên dành cho đồ thị vô hướng.

Trong đồ thị có hướng, một lượt BFS/DFS từ \(s\) theo các cạnh đi ra chỉ tìm được những đỉnh đạt tới được từ \(s\). Điều đó không đồng nghĩa với thành phần liên thông mạnh hoặc thành phần liên thông yếu.

### 11.1. Bao phủ mọi đỉnh bằng rừng duyệt có hướng

Ta vẫn có thể dùng vòng ngoài:

~~~text
for each vertex s in V:
    if not visited[s]:
        DFS(s) using outgoing edges
~~~

Cách này bảo đảm cuối cùng mọi đỉnh đều được thăm. Tuy nhiên, các cây trong rừng phụ thuộc thứ tự duyệt và hướng cạnh. Số cây không nhất thiết bằng số thành phần liên thông yếu hoặc số thành phần liên thông mạnh.

Ví dụ, với cạnh có hướng:

~~~text
A -> B -> C
~~~

Nếu bắt đầu từ A, một DFS theo cạnh đi ra thăm cả ba đỉnh. Rừng chỉ có một cây, dù đồ thị không liên thông mạnh: từ C không thể đi ngược về A.

### 11.2. Liên thông yếu

Một đồ thị có hướng liên thông yếu nếu bỏ hướng các cạnh thì đồ thị vô hướng thu được liên thông.

Muốn tìm các thành phần liên thông yếu, có thể xem mỗi cạnh có hướng như một cạnh vô hướng khi duyệt, hoặc xây dựng danh sách kề hai chiều cho mục đích này. Sau đó dùng thuật toán thành phần liên thông của đồ thị vô hướng.

### 11.3. Liên thông mạnh

Hai đỉnh \(u\) và \(v\) thuộc cùng một thành phần liên thông mạnh (strongly connected component, SCC) nếu:

- Có đường đi có hướng từ \(u\) đến \(v\).
- Có đường đi có hướng từ \(v\) đến \(u\).

Không thể tìm SCC chỉ bằng cách coi mỗi cây DFS trong vòng lặp ngoài là một thành phần mạnh. Cần thuật toán chuyên biệt như Kosaraju hoặc Tarjan, đều có thể chạy trong:

\[
O(V+E)
\]

với danh sách kề.

Khi đề bài nói “thành phần liên thông” mà đồ thị có hướng, cần xác định đang nói về liên thông yếu, liên thông mạnh hay chỉ các đỉnh đạt tới được từ một nguồn.

## 12. Các chi tiết triển khai ảnh hưởng đến độ phức tạp

### 12.1. Không khởi tạo lại visited cho mỗi thành phần

Nếu đặt lại toàn bộ mảng visited trước mỗi lượt BFS/DFS, việc khởi tạo có thể tốn \(O(V)\) cho mỗi thành phần. Khi có \(c\) thành phần, phần này có thể tốn \(O(cV)\).

Cách chuẩn là khởi tạo visited đúng một lần trước vòng ngoài và dùng chung cho tất cả lượt duyệt.

### 12.2. Không chạy BFS từ mọi đỉnh bất kể đã thăm

Nếu vòng ngoài gọi BFS ở mọi đỉnh mà không kiểm tra visited, nhiều thành phần có thể bị duyệt lặp lại nhiều lần. Thời gian có thể tăng rất lớn.

Điều kiện:

~~~text
if not visited[s]:
    BFS(s)
~~~

là phần quyết định để mỗi thành phần chỉ được duyệt một lần.

### 12.3. Đánh dấu trước khi thêm vào hàng đợi

Trong BFS, đánh dấu khi enqueue giúp một đỉnh chỉ được đưa vào hàng đợi một lần. Nếu đánh dấu quá muộn, nhiều đỉnh kề có thể cùng đưa một đỉnh chưa đánh dấu vào hàng đợi.

Ngay cả khi một biến thể vẫn có thể giữ cận \(O(V+E)\) nhờ bỏ qua bản sao khi dequeue, nó gây công việc và bộ nhớ hàng đợi không cần thiết. Đánh dấu ngay khi phát hiện là cách đơn giản và rõ ràng.

### 12.4. Danh sách kề phải được xây dựng phù hợp

Nếu đầu vào là danh sách cạnh và mỗi lần cần tìm hàng xóm lại quét toàn bộ \(E\) cạnh, một lượt BFS có thể tốn \(O(VE)\). Muốn đạt \(O(V+E)\), nên xây dựng danh sách kề trong \(O(V+E)\) trước khi duyệt.

### 12.5. Cạnh song song và khuyên

Nếu đồ thị cho phép cạnh song song, mỗi bản ghi cạnh vẫn chỉ được quét số lần hằng số trong danh sách kề. Cận \(O(V+E)\) vẫn đúng khi \(E\) đếm cả các cạnh song song.

Khuyên (self-loop) nối một đỉnh với chính nó. Khi quét khuyên, đỉnh đã được đánh dấu nên không được đưa vào hàng đợi lần nữa. Khuyên chỉ thêm một lượng công việc hằng số cho mỗi lần xuất hiện trong biểu diễn.

## 13. Quy trình phân tích vòng duyệt toàn đồ thị

Khi phân tích một chương trình BFS/DFS trên đồ thị có thể không liên thông, hãy kiểm tra:

1. Đồ thị có hướng hay vô hướng?
2. Khái niệm cần tìm là thành phần liên thông, liên thông yếu, liên thông mạnh hay các đỉnh đạt tới từ nguồn?
3. Vòng ngoài có xét mọi đỉnh trong \(V\) không?
4. BFS/DFS chỉ được khởi chạy khi đỉnh gốc chưa thăm không?
5. Mảng visited có được khởi tạo một lần và dùng chung không?
6. Mỗi đỉnh có được đánh dấu trước khi enqueue hoặc push không?
7. Biểu diễn là danh sách kề hay ma trận kề?
8. Mỗi đỉnh và mỗi cạnh được quét bao nhiêu lần?
9. Bộ nhớ phụ gồm visited, hàng đợi/ngăn xếp, nhãn thành phần và rừng duyệt là bao nhiêu?
10. Có tính cả chi phí xây dựng biểu diễn đồ thị từ đầu vào không?

Với đồ thị vô hướng lưu bằng danh sách kề, vòng ngoài kết hợp BFS/DFS chuẩn có thời gian \(O(V+E)\) và bộ nhớ phụ \(O(V)\).

## 14. Những lỗi thường gặp

- **Chỉ chạy một BFS/DFS rồi cho rằng đã thăm mọi đỉnh.** Điều này chỉ đúng nếu đồ thị liên thông và gốc nằm trong thành phần duy nhất.
- **Bỏ qua đỉnh cô lập.** Đỉnh không có cạnh vẫn là một đỉnh cần được bao phủ và tạo thành phần riêng.
- **Không dùng vòng ngoài trên toàn bộ tập đỉnh.** Cần kiểm tra mọi đỉnh chưa thăm sau mỗi lượt.
- **Khởi chạy BFS từ cả đỉnh đã thăm.** Điều này làm lặp lại công việc.
- **Khởi tạo lại visited trong mỗi lượt.** Cách làm này có thể thêm chi phí \(O(cV)\).
- **Nhân \(V\) với chi phí một BFS mà không xét visited dùng chung.** Tổng công việc thực tế chỉ quét mỗi đỉnh và cạnh số lần hằng số.
- **Dùng công thức \(O(V+E)\) cho ma trận kề.** Với ma trận, quét hàng xóm của mỗi đỉnh cần \(O(V)\), tổng là \(O(V^2)\).
- **Nhầm rừng DFS có hướng với các thành phần liên thông mạnh.** Rừng duyệt phụ thuộc thứ tự và hướng cạnh.
- **Không đánh dấu khi phát hiện đỉnh.** Điều này có thể khiến một đỉnh được thêm vào hàng đợi hoặc ngăn xếp nhiều lần.
- **Không tính chi phí tạo danh sách kề.** Nếu phải quét danh sách cạnh để tìm hàng xóm ở mỗi lượt, cận thời gian sẽ khác.
- **Chỉ đếm cạnh mà quên đếm đỉnh.** Đồ thị có nhiều đỉnh cô lập vẫn cần \(O(V)\) thời gian để bao phủ.

## 15. Câu hỏi tự kiểm tra

1. Vì sao một lần BFS từ một đỉnh không nhất thiết thăm toàn bộ đồ thị?
2. Thành phần liên thông của đồ thị vô hướng được định nghĩa như thế nào?
3. Đỉnh cô lập có tạo thành một thành phần liên thông không?
4. Vòng lặp ngoài cần kiểm tra điều kiện gì trước khi khởi chạy BFS hoặc DFS?
5. Vì sao mỗi thành phần liên thông chỉ tạo ra một cây trong rừng duyệt?
6. Vì sao số cạnh trong rừng bao trùm của đồ thị vô hướng có \(c\) thành phần là \(V-c\)?
7. Vì sao tổng thời gian BFS/DFS trên mọi thành phần với danh sách kề là \(O(V+E)\)?
8. Tại sao không được nhân \(V\) với \(O(V+E)\) cho mọi lượt BFS?
9. Nếu dùng ma trận kề, vì sao thời gian trở thành \(O(V^2)\)?
10. Vì sao cần đánh dấu đỉnh ngay khi đưa vào hàng đợi?
11. Rừng DFS của đồ thị có hướng có tương ứng với các thành phần liên thông mạnh không?
12. Cần dùng thuật toán nào để tìm các thành phần liên thông mạnh trong thời gian \(O(V+E)\)?

Để bao phủ một đồ thị có thể không liên thông, hãy duyệt toàn bộ danh sách đỉnh và chỉ khởi chạy BFS hoặc DFS từ những đỉnh chưa thăm. Với đồ thị vô hướng, mỗi lượt bao phủ đúng một thành phần liên thông, kể cả thành phần chỉ có một đỉnh cô lập. Khi dùng visited chung và danh sách kề, tổng công việc trên mọi lượt là \(O(V+E)\), vì mỗi đỉnh và mỗi cạnh chỉ được xử lý số lần hằng số.

