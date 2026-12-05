# Tính duy nhất của đường đi trong cây

Cây là một cấu trúc đồ thị quan trọng vì giữa hai đỉnh bất kỳ luôn có đúng một đường đi đơn. Tính chất này làm cho cây khác với đồ thị tổng quát: khi biết điểm bắt đầu và điểm kết thúc, ta không phải lựa chọn giữa nhiều tuyến đơn khác nhau. Đường đi duy nhất còn giúp xác định quan hệ cha – con trong cây có gốc, xây dựng đường dẫn trong hệ thống tệp và khôi phục tuyến trong cấu trúc dữ liệu.

Để hiểu và sử dụng tính chất này, cần phân biệt đường đi với hành trình có lặp đỉnh, chứng minh cả sự tồn tại lẫn tính duy nhất, và biết hệ quả khi thêm hoặc bỏ một cạnh. Bài học tập trung vào lý do một cây chỉ có một đường đi đơn giữa hai đỉnh và cách vận dụng điều đó trong chứng minh, mô hình hóa và thuật toán.

Bài học thuộc chương **Cây** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Module xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; người học rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học.

Sau bài học, người học có thể:

- Phân biệt hành trình, đường đi đơn và chu trình trong đồ thị.
- Phát biểu định nghĩa cây bằng tính liên thông và không có chu trình.
- Chứng minh giữa hai đỉnh bất kỳ của cây tồn tại đường đi đơn.
- Chứng minh đường đi đơn đó là duy nhất bằng phản chứng.
- Nhận biết quan hệ giữa tính duy nhất của đường đi, tính liên thông và tính không chu trình.
- Giải thích vì sao mọi cạnh của cây là cầu và vì sao thêm một cạnh mới tạo đúng một chu trình.
- Vận dụng tính duy nhất để xác định cha, tổ tiên, hậu duệ và đường đi trong cây có gốc.
- Khôi phục đường đi bằng BFS hoặc DFS và đánh giá chi phí thực hiện.

## 1. Hành trình, đường đi đơn và chu trình

Trước khi phát biểu tính duy nhất, cần thống nhất cách gọi các dãy đỉnh và cạnh trong đồ thị vô hướng.

Cho đồ thị \(G=(V,E)\). Một **hành trình** (walk) từ \(u\) đến \(v\) là dãy:

\[
v_0,e_1,v_1,e_2,\ldots,e_k,v_k
\]

trong đó \(v_0=u\), \(v_k=v\), và cạnh \(e_i\) nối \(v_{i-1}\) với \(v_i\). Hành trình có thể đi qua một đỉnh hoặc một cạnh nhiều lần.

Một **đường đi đơn** (simple path) là hành trình không lặp đỉnh. Nếu các đỉnh của đường đi là:

\[
v_0,v_1,\ldots,v_k,
\]

thì mọi đỉnh trong dãy đều khác nhau. Độ dài đường đi là số cạnh \(k\).

Một **chu trình** (cycle) là hành trình khép kín bắt đầu và kết thúc tại cùng một đỉnh, không lặp các đỉnh khác ngoài đỉnh đầu/cuối theo quy ước chu trình đơn. Trong đồ thị đơn, chu trình có ít nhất ba cạnh.

### 1.1. Vì sao cần phân biệt hành trình và đường đi đơn?

Xét một cạnh nối \(A\) và \(B\). Ta có hành trình:

\[
A,B,A,B
\]

nhưng hành trình này lặp đỉnh \(A\) và \(B\), nên không phải đường đi đơn.

Trong một cây, giữa hai đỉnh có đúng một đường đi đơn. Tuy nhiên, nếu cho phép hành trình lặp cạnh, ta có thể tạo vô số hành trình bằng cách đi qua lại trên một cạnh trước khi tiếp tục. Vì thế, phát biểu “đường đi duy nhất” trong định lý cây luôn nói về **đường đi đơn**.

### 1.2. Đồ thị liên thông

Một đồ thị vô hướng được gọi là **liên thông** nếu với mọi cặp đỉnh \(u,v\), tồn tại một đường đi từ \(u\) đến \(v\).

Nếu đồ thị liên thông, một hành trình nối \(u\) với \(v\) luôn có thể rút gọn thành đường đi đơn bằng cách loại bỏ các đoạn đi vòng lặp lại. Vì vậy, trong đồ thị hữu hạn, tính liên thông bảo đảm tồn tại ít nhất một đường đi đơn giữa hai đỉnh bất kỳ.

### 1.3. Cây

Một **cây** là đồ thị vô hướng, đơn, liên thông và không có chu trình.

- Liên thông bảo đảm có đường đi giữa mọi cặp đỉnh.
- Không có chu trình bảo đảm không tồn tại một đường đi đơn thứ hai giữa cùng hai đỉnh.

Hai điều kiện này kết hợp tạo nên tính chất cốt lõi của cây.

Ví dụ:

~~~text
A --- B --- C
      |
      D
~~~

Đồ thị trên là cây. Từ \(A\) đến \(D\), đường đi đơn duy nhất là:

\[
A\to B\to D.
\]

Không có tuyến đơn khác nối hai đỉnh đó.

## 2. Định lý đường đi duy nhất trong cây

**Định lý.** Trong một cây \(T=(V,E)\), với mọi hai đỉnh \(u,v\in V\), tồn tại đúng một đường đi đơn nối \(u\) với \(v\).

Định lý có hai phần riêng biệt:

1. **Tồn tại:** có ít nhất một đường đi đơn từ \(u\) đến \(v\).
2. **Duy nhất:** không thể có hai đường đi đơn khác nhau từ \(u\) đến \(v\).

Không nên chỉ chứng minh một trong hai phần. Tính liên thông của cây cho phần tồn tại; tính không chu trình cho phần duy nhất.

### 2.1. Chứng minh sự tồn tại

Vì \(T\) liên thông, với mọi \(u,v\in V\), có một hành trình nối \(u\) với \(v\).

Nếu hành trình đó lặp một đỉnh, ta có thể bỏ đoạn đi từ lần xuất hiện đầu tiên đến lần xuất hiện tiếp theo của đỉnh ấy. Việc loại bỏ đoạn lặp vẫn giữ điểm bắt đầu và điểm kết thúc.

Lặp lại thao tác cho đến khi không còn đỉnh nào xuất hiện hai lần. Vì đồ thị hữu hạn, quá trình dừng và thu được một đường đi đơn từ \(u\) đến \(v\).

Do đó, giữa hai đỉnh bất kỳ của cây luôn tồn tại ít nhất một đường đi đơn.

### 2.2. Chứng minh tính duy nhất bằng phản chứng

Giả sử tồn tại hai đường đi đơn khác nhau từ \(u\) đến \(v\), gọi là \(P\) và \(Q\).

Hai đường đi cùng bắt đầu tại \(u\). Đi theo chúng từ \(u\), ta tìm được đỉnh chung cuối cùng trước vị trí chúng rẽ sang hai nhánh khác nhau; gọi đỉnh đó là \(x\).

Vì cả hai đường đi đều kết thúc tại \(v\), sau khi rẽ chúng phải gặp lại nhau ít nhất tại \(v\). Chọn \(y\) là đỉnh đầu tiên mà đoạn của \(P\) sau \(x\) gặp lại đường đi \(Q\).

Khi đó:

- Đoạn từ \(x\) đến \(y\) trên \(P\) và đoạn từ \(x\) đến \(y\) trên \(Q\) có hai cạnh đầu khác nhau.
- Hai đoạn không có đỉnh bên trong chung; nếu có, ta đã gặp nhau sớm hơn tại một đỉnh trước \(y\).
- Ghép đoạn thứ nhất với đoạn thứ hai đi ngược chiều sẽ tạo thành một chu trình.

Như vậy, đồ thị chứa chu trình. Điều này mâu thuẫn với giả thiết \(T\) là cây không có chu trình.

Vậy không thể có hai đường đi đơn khác nhau giữa \(u\) và \(v\). Đường đi đơn là duy nhất.

### 2.3. Kết luận từ hai phần chứng minh

Ta đã chứng minh:

- Tính liên thông tạo ra ít nhất một đường đi đơn.
- Tính không chu trình loại trừ khả năng có đường đi đơn thứ hai.

Do đó, giữa hai đỉnh bất kỳ trong cây có đúng một đường đi đơn.

## 3. Một cách nhìn khác: hai đường đi khác nhau tạo chu trình

Có thể hiểu phần duy nhất của định lý bằng cách quan sát hai tuyến khác nhau.

Giả sử từ \(u\) đến \(v\) có hai đường đi đơn:

~~~text
       a ----- b
      /         \
u ---             --- v
      \         /
       c ----- d
~~~

Khi hai tuyến rẽ khỏi một đỉnh chung và sau đó gặp lại, ta có thể đi theo tuyến thứ nhất để đến điểm gặp, rồi quay ngược theo tuyến thứ hai để trở về điểm rẽ. Hai đoạn tạo thành chu trình.

Đây chính là chu trình. Vì cây không chứa chu trình, hai tuyến đơn như vậy không thể cùng tồn tại.

Lập luận này cũng cho biết trong một đồ thị liên thông bất kỳ:

- Nếu có hai đường đi đơn khác nhau giữa một cặp đỉnh, đồ thị có chu trình.
- Nếu đồ thị không có chu trình, không thể có hai đường đi đơn khác nhau giữa cùng một cặp đỉnh.

Kết hợp với tính liên thông, ta thu được định nghĩa tương đương của cây.

## 4. Tính chất tương đương của cây

Với đồ thị vô hướng hữu hạn, không rỗng \(G\), các phát biểu sau tương đương:

1. \(G\) liên thông và không có chu trình.
2. Giữa mỗi cặp đỉnh phân biệt có đúng một đường đi đơn.
3. \(G\) liên thông và có \(|V|-1\) cạnh.
4. \(G\) không có chu trình và có \(|V|-1\) cạnh.

Trong bài này, ta tập trung vào quan hệ giữa (1) và (2). Hai tiêu chuẩn về số cạnh là những đặc trưng tương đương hữu ích khi kiểm tra một cấu trúc có phải cây hay không.

### 4.1. Từ cây suy ra có đúng một đường đi đơn

Đây chính là định lý đã chứng minh:

- Liên thông cho sự tồn tại.
- Không chu trình cho tính duy nhất.

### 4.2. Từ tính duy nhất suy ra là cây

Giả sử giữa mọi cặp đỉnh phân biệt của \(G\) có đúng một đường đi đơn.

- Vì giữa mọi cặp đỉnh đều có đường đi, \(G\) liên thông.
- Nếu \(G\) có chu trình, chọn hai đỉnh khác nhau trên chu trình. Hai hướng đi quanh chu trình tạo ra hai đường đi đơn khác nhau giữa hai đỉnh đó, trái với giả thiết.

Do đó \(G\) không có chu trình. Vậy \(G\) là cây.

### 4.3. Lưu ý về đồ thị chỉ có một đỉnh

Nếu \(G\) chỉ có một đỉnh và không có cạnh, điều kiện “giữa mọi cặp đỉnh phân biệt có đúng một đường đi đơn” đúng một cách hiển nhiên vì không tồn tại cặp đỉnh phân biệt nào để kiểm tra.

Đồ thị này liên thông theo quy ước và không có chu trình, nên là cây. Khi phát biểu tiêu chuẩn đường đi duy nhất, cần nhớ trường hợp biên này.

## 5. Mỗi cạnh của cây là một cầu

Một cạnh \(e\) của đồ thị liên thông được gọi là **cầu** (bridge) nếu xóa cạnh đó làm đồ thị mất tính liên thông.

**Hệ quả.** Mọi cạnh của cây đều là cầu.

### 5.1. Chứng minh

Lấy một cạnh \(e=\{u,v\}\) trong cây \(T\).

Giả sử xóa \(e\) mà đồ thị vẫn liên thông. Khi đó, trong đồ thị còn lại tồn tại một đường đi từ \(u\) đến \(v\) không sử dụng \(e\).

Nhưng trước khi xóa, cạnh \(e\) chính là một đường đi đơn trực tiếp từ \(u\) đến \(v\). Ta có hai đường đi đơn khác nhau:

- Đường đi gồm riêng cạnh \(e\).
- Đường đi từ \(u\) đến \(v\) trong đồ thị đã xóa \(e\).

Điều này trái với tính duy nhất của đường đi trong cây. Vì vậy xóa \(e\) phải làm đồ thị mất liên thông; \(e\) là cầu.

### 5.2. Hệ quả khi xóa một cạnh

Nếu cây có \(n\) đỉnh và xóa một cạnh bất kỳ:

- Số đỉnh vẫn là \(n\).
- Số cạnh giảm đi 1.
- Đồ thị tách thành đúng hai thành phần liên thông.

Để thấy đồ thị tách thành đúng hai thành phần, xét một đỉnh bất kỳ \(x\). Đường đi đơn duy nhất từ \(x\) đến \(u\) hoặc không dùng \(e\), khi đó \(x\) vẫn nối được với \(u\); hoặc có dùng \(e\), khi đó đoạn từ \(x\) đến \(v\) của đường đi không dùng \(e\), nên \(x\) vẫn nối được với \(v\). Vì vậy mọi đỉnh còn nối được với \(u\) hoặc \(v\). Hai đỉnh \(u,v\) không còn nối được với nhau sau khi xóa \(e\), nên có đúng hai thành phần liên thông.

## 6. Thêm một cạnh mới tạo đúng một chu trình

Một hệ quả theo chiều ngược lại cũng rất hữu ích.

**Định lý.** Nếu thêm một cạnh mới nối hai đỉnh phân biệt \(u,v\) chưa kề nhau của cây \(T\), đồ thị thu được có đúng một chu trình đơn.

### 6.1. Chứng minh

Trước khi thêm cạnh, trong cây có đúng một đường đi đơn từ \(u\) đến \(v\), gọi là \(P\).

Thêm cạnh mới \(e=\{u,v\}\). Ghép \(e\) với đường đi \(P\) tạo thành một chu trình.

Ta chứng minh đây là chu trình duy nhất. Nếu có một chu trình khác, chu trình ấy cũng phải sử dụng cạnh mới \(e\), vì đồ thị ban đầu không có chu trình. Bỏ cạnh \(e\) khỏi chu trình đó sẽ thu được một đường đi đơn khác từ \(u\) đến \(v\) trong cây ban đầu.

Điều này mâu thuẫn với tính duy nhất của đường đi trong cây. Vậy chỉ có đúng một chu trình.

### 6.2. Ứng dụng khi kiểm tra dữ liệu

Giả sử một cấu trúc ban đầu là cây biểu diễn quan hệ phân cấp. Nếu thêm một liên kết giữa hai nút đã có đường đi nối với nhau, ta tạo ra một chu trình.

Điều đó có thể là lỗi nếu cấu trúc phải luôn là cây. Nếu ứng dụng cần biểu diễn các liên kết bổ sung, cấu trúc sau cập nhật phải được xem là đồ thị tổng quát thay vì cây.

## 7. Đường đi duy nhất trong cây có gốc

Một **cây có gốc** là cây trong đó một đỉnh được chọn làm gốc \(r\). Tính duy nhất của đường đi cho phép xác định quan hệ phân cấp.

Với mỗi đỉnh \(v\ne r\), đường đi đơn từ gốc \(r\) đến \(v\) là duy nhất. Đỉnh đứng ngay trước \(v\) trên đường đi đó được gọi là **cha** (parent) của \(v\).

Các đỉnh tiếp theo xa gốc hơn có thể là con, cháu hoặc hậu duệ của một đỉnh.

### 7.1. Mỗi đỉnh khác gốc có đúng một cha

Vì đường đi đơn từ \(r\) đến \(v\) là duy nhất, đỉnh ngay trước \(v\) trên đường đi cũng được xác định duy nhất. Do đó, mỗi đỉnh khác gốc có đúng một cha.

Nếu một đỉnh \(v\) có hai cha khác nhau \(p_1,p_2\), ta có hai đường đi từ gốc đến \(v\) kết thúc qua hai đỉnh khác nhau. Điều này mâu thuẫn với tính duy nhất của đường đi từ gốc đến \(v\).

Gốc không có cha theo định nghĩa.

### 7.2. Tổ tiên và hậu duệ

Đỉnh \(a\) là **tổ tiên** của \(v\) nếu \(a\) xuất hiện trên đường đi duy nhất từ gốc đến \(v\). Đỉnh \(v\) là **hậu duệ** của \(a\).

Thông thường, một đỉnh được xem là tổ tiên của chính nó nếu định nghĩa cho phép quan hệ phản xạ; trong nhiều ngữ cảnh, “tổ tiên thực sự” loại trừ chính đỉnh đó. Khi dùng thuật ngữ, cần nêu rõ quy ước.

### 7.3. Đường đi giữa hai đỉnh qua tổ tiên chung thấp nhất

Trong cây có gốc, đường đi giữa hai đỉnh \(u,v\) là duy nhất. Đường đi này có thể được mô tả bằng **tổ tiên chung thấp nhất** (lowest common ancestor, LCA) của chúng.

LCA là tổ tiên chung nằm xa gốc nhất. Gọi \(w=\operatorname{LCA}(u,v)\), đường đi từ \(u\) đến \(v\) gồm:

1. Đi từ \(u\) ngược lên cha cho đến \(w\).
2. Đi từ \(w\) xuôi xuống các con trên đường đến \(v\).

Hai đoạn ghép lại tạo thành đường đi đơn duy nhất giữa \(u\) và \(v\).

Ví dụ:

~~~text
          R
        /   \
       A     B
      / \     \
     C   D     E
        /
       F
~~~

Đường đi từ \(F\) đến \(E\) là:

\[
F\to D\to A\to R\to B\to E.
\]

LCA của \(F\) và \(E\) là \(R\). Không có tuyến đơn khác nối hai đỉnh này.

## 8. Đường đi duy nhất và khoảng cách trong cây

Trong đồ thị không trọng số, khoảng cách \(d(u,v)\) là số cạnh trên đường đi ngắn nhất từ \(u\) đến \(v\).

Trong cây, chỉ có một đường đi đơn giữa hai đỉnh, nên khoảng cách chính là số cạnh trên đường đi duy nhất đó.

Nếu cây có gốc và biết độ sâu của các đỉnh:

\[
\operatorname{depth}(x)
\]

là số cạnh từ gốc đến \(x\), đồng thời \(w=\operatorname{LCA}(u,v)\), thì:

\[
\boxed{
d(u,v)=
\operatorname{depth}(u)+\operatorname{depth}(v)
-2\operatorname{depth}(w).
}
\]

### 8.1. Giải thích công thức khoảng cách

Đường đi từ \(u\) đến \(v\) đi lên từ \(u\) đến \(w\), rồi đi xuống từ \(w\) đến \(v\).

Số cạnh từ \(u\) lên \(w\) là:

\[
\operatorname{depth}(u)-\operatorname{depth}(w).
\]

Số cạnh từ \(w\) xuống \(v\) là:

\[
\operatorname{depth}(v)-\operatorname{depth}(w).
\]

Cộng hai đoạn:

\[
\begin{aligned}
d(u,v)
&=\operatorname{depth}(u)-\operatorname{depth}(w)\\
&\quad+\operatorname{depth}(v)-\operatorname{depth}(w)\\
&=\operatorname{depth}(u)+\operatorname{depth}(v)
-2\operatorname{depth}(w).
\end{aligned}
\]

Công thức đúng vì hai đoạn chỉ gặp nhau tại \(w\), nếu có một đỉnh chung khác thì \(w\) chưa phải tổ tiên chung thấp nhất.

## 9. Tìm đường đi duy nhất bằng BFS hoặc DFS

Nếu biết hai đỉnh \(s,t\) trong cây, có thể tìm đường đi duy nhất bằng tìm kiếm theo chiều rộng (BFS) hoặc chiều sâu (DFS).

Ý tưởng:

1. Bắt đầu từ \(s\).
2. Duyệt các đỉnh kề và ghi lại đỉnh đã đi từ đó đến.
3. Dừng khi đã thăm \(t\).
4. Lần ngược mảng cha từ \(t\) về \(s\).
5. Đảo ngược dãy thu được để có đường đi từ \(s\) đến \(t\).

Vì cây chỉ có một đường đi đơn giữa hai đỉnh, mảng cha được tạo từ một lần duyệt sẽ xác định chính xác đường đi đó.

### 9.1. Mã giả

~~~text
findPath(tree, source, target):
    parent = map with every vertex marked UNVISITED
    parent[source] = NONE
    queue = [source]

    while queue is not empty:
        u = removeFront(queue)

        if u == target:
            break

        for each neighbor v of u:
            if parent[v] == UNVISITED:
                parent[v] = u
                addBack(queue, v)

    if parent[target] == UNVISITED:
        return NO_PATH

    path = empty list
    current = target

    while current != NONE:
        append current to path
        current = parent[current]

    reverse(path)
    return path
~~~

Với cây, nếu source và target thuộc cùng cây, NO_PATH không xảy ra. Mã giả vẫn giữ kiểm tra này để có thể dùng lại cho đồ thị tổng quát.

### 9.2. Cài đặt Python

~~~python
from collections import deque


def find_tree_path(adjacency, source, target):
    parent = {source: None}
    queue = deque([source])

    while queue:
        current = queue.popleft()

        if current == target:
            break

        for neighbor in adjacency[current]:
            if neighbor not in parent:
                parent[neighbor] = current
                queue.append(neighbor)

    if target not in parent:
        return None

    path = []
    current = target

    while current is not None:
        path.append(current)
        current = parent[current]

    path.reverse()
    return path


tree = {
    "R": ["A", "B"],
    "A": ["R", "C", "D"],
    "B": ["R", "E"],
    "C": ["A"],
    "D": ["A", "F"],
    "E": ["B"],
    "F": ["D"],
}

print(find_tree_path(tree, "F", "E"))
~~~

Kết quả:

~~~text
['F', 'D', 'A', 'R', 'B', 'E']
~~~

Danh sách kề trong ví dụ lưu cạnh theo hai chiều vì cây là đồ thị vô hướng. Nếu cấu trúc đầu vào là cây có gốc chỉ lưu danh sách con, cần bổ sung thông tin cha hoặc duyệt theo hướng phù hợp.

### 9.3. Độ phức tạp

BFS hoặc DFS trên đồ thị dùng danh sách kề có thời gian:

\[
O(|V|+|E|).
\]

Với cây có \(n\) đỉnh, số cạnh là \(n-1\), nên:

\[
O(n+(n-1))=O(n).
\]

Bộ nhớ phụ cho hàng đợi/ngăn xếp và mảng cha trong trường hợp xấu nhất cũng là \(O(n)\). Nếu chỉ cần đường đi cuối cùng, danh sách kết quả có thêm \(O(\ell)\) phần tử, trong đó \(\ell\) là số cạnh trên đường đi.

## 10. Tính duy nhất giúp ích gì trong khoa học máy tính?

### 10.1. Hệ thống tệp

Có thể mô hình hóa thư mục và tệp theo cấu trúc cây có gốc. Nếu mỗi mục (trừ gốc) có đúng một thư mục cha, đường đi từ thư mục gốc đến một tệp là duy nhất.

Ví dụ, đường dẫn:

~~~text
/
└── home
    └── student
        └── notes
            └── graph.md
~~~

cho biết duy nhất chuỗi thư mục cần đi qua để đến graph.md, theo mô hình cây thư mục không có liên kết bổ sung.

Một số hệ thống tệp hỗ trợ liên kết cứng hoặc liên kết tượng trưng, khi đó mô hình có thể không còn là cây thuần túy. Không nên áp dụng tính duy nhất của cây cho cấu trúc đã có liên kết bổ sung mà chưa kiểm tra.

### 10.2. Cây cú pháp và cấu trúc phân cấp

Trong cây cú pháp, mỗi nút (trừ gốc) có một nút cha. Đường đi từ gốc đến một nút xác định duy nhất ngữ cảnh phân cấp của nút đó.

Tính duy nhất giúp thuật toán tìm nút tổ tiên, tính độ sâu, duyệt cây và xác định quan hệ bao chứa.

### 10.3. Mạng kết nối dạng cây

Nếu mạng vật lý có cấu trúc cây, giữa hai thiết bị luôn có một tuyến đơn duy nhất. Khi một cạnh bị hỏng, mạng tách thành hai phần, vì cạnh đó là cầu.

Đặc điểm này giúp dự đoán vùng bị ảnh hưởng, nhưng cũng cho thấy mạng cây không có tuyến dự phòng giữa hai vùng. Nếu cần chịu lỗi, người thiết kế có thể bổ sung kết nối; khi đó cấu trúc không còn là cây và có thể xuất hiện chu trình.

### 10.4. Cây khung của đồ thị

Một đồ thị liên thông có thể có nhiều cây khung khác nhau. Mỗi cây khung giữ toàn bộ đỉnh nhưng chọn một tập cạnh đủ để liên thông và không có chu trình.

Trong một cây khung cụ thể, giữa hai đỉnh có đúng một đường đi đơn. Hai cây khung khác nhau của cùng đồ thị có thể tạo ra các đường đi khác nhau. Vì thế, tính duy nhất đúng trong từng cây, không có nghĩa đồ thị ban đầu chỉ có một tuyến.

## 11. Những nhầm lẫn thường gặp

**Nhầm hành trình với đường đi đơn.** Hành trình được phép lặp đỉnh và cạnh; đường đi đơn không lặp đỉnh. Tính duy nhất trong cây nói về đường đi đơn.

**Chỉ chứng minh sự tồn tại.** Tính liên thông bảo đảm có đường đi, nhưng không tự nó bảo đảm chỉ có một đường đi. Cần dùng điều kiện không chu trình để chứng minh tính duy nhất.

**Chỉ chứng minh không có chu trình.** Một đồ thị không có chu trình có thể gồm nhiều thành phần rời nhau. Cần thêm tính liên thông để bảo đảm tồn tại đường đi giữa mọi cặp đỉnh.

**Cho rằng hai đường đi khác nhau không nhất thiết tạo chu trình.** Với hai đường đi đơn khác nhau cùng nối hai đỉnh, các đoạn giữa điểm rẽ và điểm gặp đầu tiên tạo thành một chu trình.

**Nói mọi hành trình trong cây đều duy nhất.** Nếu cho phép đi qua lại trên cạnh, có vô số hành trình. Chỉ đường đi đơn giữa hai đỉnh là duy nhất.

**Nhầm đường đi duy nhất với đường đi ngắn nhất duy nhất trong đồ thị bất kỳ.** Một đồ thị có thể có một đường đi ngắn nhất duy nhất nhưng vẫn có nhiều đường đi đơn khác dài hơn. Trong cây, đường đi đơn duy nhất đồng thời là tuyến đơn duy nhất.

**Quên rằng mỗi đỉnh khác gốc có đúng một cha.** Điều này xuất phát từ đường đi duy nhất từ gốc đến đỉnh. Nếu một nút có hai cha trong mô hình phân cấp, cấu trúc có thể là đồ thị có hướng hoặc DAG chứ không còn là cây có gốc thông thường.

**Áp dụng LCA khi chưa có gốc.** Khái niệm tổ tiên và LCA cần chọn một gốc. Cây vô hướng chưa được định gốc vẫn có đường đi duy nhất, nhưng chưa có quan hệ cha – con cố định.

**Cho rằng thêm cạnh mới vẫn giữ nguyên cây.** Thêm cạnh nối hai đỉnh đã có trong cùng cây tạo đúng một chu trình.

**Cho rằng xóa một cạnh chỉ làm mất một kết nối cục bộ.** Mọi cạnh trong cây là cầu; xóa cạnh bất kỳ làm cây tách thành hai thành phần.

**Áp dụng tính duy nhất cho đồ thị đã có liên kết bổ sung.** Một hệ thống tệp có liên kết tượng trưng hoặc mạng có đường dự phòng có thể chứa nhiều đường đi đơn. Cần kiểm tra cấu trúc thực tế trước khi dùng định lý cây.

## 12. Bài tập tự kiểm tra

**Bài 1 — Phát biểu định lý.** Nêu hai phần cần chứng minh để khẳng định giữa hai đỉnh bất kỳ của cây có đúng một đường đi đơn.

**Bài 2 — Phân biệt khái niệm.** Dãy \(A,B,A,C\) có phải đường đi đơn không? Nó có thể là hành trình không? Nêu lý do.

**Bài 3 — Chọn điều kiện.** Vì sao tính liên thông một mình chưa đủ để kết luận đường đi đơn là duy nhất?

**Bài 4 — Chứng minh phản chứng.** Giả sử có hai đường đi đơn khác nhau giữa \(u\) và \(v\). Giải thích cách tạo một chu trình từ hai đường đi đó.

**Bài 5 — Kiểm tra cây.** Một đồ thị vô hướng liên thông có chu trình. Có thể là cây không? Vì sao?

**Bài 6 — Cạnh cầu.** Chứng minh xóa một cạnh bất kỳ của cây sẽ làm đồ thị mất liên thông.

**Bài 7 — Thêm cạnh.** Một cạnh mới nối hai đỉnh phân biệt chưa kề nhau \(u,v\) của cây được thêm vào. Có bao nhiêu chu trình đơn mới được tạo ra? Giải thích.

**Bài 8 — Cây có gốc.** Vì sao mỗi đỉnh khác gốc có đúng một cha?

**Bài 9 — Tính khoảng cách.** Trong cây có gốc, độ sâu của \(u\) là 5, độ sâu của \(v\) là 4 và độ sâu LCA của chúng là 2. Tính khoảng cách giữa \(u\) và \(v\).

**Bài 10 — Khôi phục đường đi.** Cho cây có các cạnh \(RA, RB, AC, AD, BE, DF\). Viết đường đi đơn từ \(F\) đến \(E\).

**Bài 11 — Thuật toán.** Khi dùng BFS để tìm đường đi trong cây, tại sao chỉ cần lưu cha của mỗi đỉnh được thăm để khôi phục đường đi từ nguồn đến đích?

**Bài 12 — Phân biệt cây và đồ thị tổng quát.** Một đồ thị có đúng một đường đi ngắn nhất giữa hai đỉnh \(u,v\), nhưng có thêm một đường đi đơn dài hơn. Đồ thị đó có thể là cây không? Giải thích.

**Đáp án gợi ý:**

1. Chứng minh tồn tại ít nhất một đường đi đơn và chứng minh không thể có hai đường đi đơn khác nhau.
2. Dãy lặp lại \(A\), nên không phải đường đi đơn. Nó có thể là hành trình nếu các cạnh \(AB,BA,AC\) đều tồn tại.
3. Đồ thị liên thông có thể chứa chu trình; hai đỉnh trên chu trình có thể được nối bằng hai cung khác nhau của chu trình.
4. Tìm điểm rẽ chung \(x\), rồi điểm gặp lại đầu tiên \(y\). Hai đoạn từ \(x\) đến \(y\) không có đỉnh bên trong chung; ghép chúng tạo chu trình.
5. Không. Cây phải liên thông và không có chu trình.
6. Nếu xóa cạnh \(uv\) mà vẫn có đường đi nối \(u,v\), đường đi đó cùng cạnh \(uv\) tạo chu trình, trái với định nghĩa cây.
7. Đúng một chu trình đơn: cạnh mới kết hợp với đường đi đơn duy nhất cũ giữa \(u,v\). Mọi chu trình mới đều phải chứa cạnh mới.
8. Đường đi từ gốc đến đỉnh là duy nhất, nên đỉnh ngay trước nó trên đường đi cũng duy nhất.
9. \(d(u,v)=5+4-2\cdot2=5\) cạnh.
10. \(F\to D\to A\to R\to B\to E\).
11. Mảng cha ghi lại cạnh mà thuật toán dùng lần đầu để phát hiện mỗi đỉnh. Lần ngược từ đích theo các cha sẽ đi đúng cây tìm kiếm về nguồn; trong cây ban đầu, tuyến đơn đó là duy nhất.
12. Không thể là cây. Trong cây chỉ có một đường đi đơn giữa hai đỉnh, nên không thể tồn tại thêm một đường đi đơn dài hơn.

## 13. Kết luận học tập

Trong cây, giữa hai đỉnh bất kỳ có đúng một đường đi đơn. Tính liên thông bảo đảm đường đi tồn tại; tính không chu trình bảo đảm đường đi đó không thể có một phiên bản đơn khác. Đây là tính chất vừa là hệ quả của định nghĩa cây, vừa có thể dùng như một tiêu chuẩn tương đương để nhận diện cây.

Tính duy nhất kéo theo nhiều hệ quả: mỗi cạnh là cầu, thêm một cạnh mới giữa hai đỉnh của cây tạo đúng một chu trình, và trong cây có gốc mỗi đỉnh khác gốc có đúng một cha. Nó cũng cho phép xác định duy nhất đường đi giữa hai nút, tính khoảng cách qua tổ tiên chung thấp nhất và khôi phục đường đi bằng BFS hoặc DFS.

Khi áp dụng, cần xác định rõ cấu trúc đang xét có thật sự là cây hay đã có liên kết bổ sung tạo chu trình. Cũng cần phân biệt đường đi đơn với hành trình có thể lặp cạnh. Nắm chắc hai điểm đó giúp dùng đúng định lý trong chứng minh, thuật toán và mô hình hóa các cấu trúc phân cấp.
